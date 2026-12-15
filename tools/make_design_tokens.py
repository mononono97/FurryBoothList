"""하울수프 27 화면의 최종 디자인 토큰(CSS 변수)을 한 파일로 뽑는 스크립트 (2026-12-15).

howlsoup27.html 의 :root / :root[data-theme="dark"] 위에 howlsoup.css 의 html[data-hs] 덮어쓰기를 합쳐
docs/spec/design-tokens.css 를 만든다. 사이트는 이 결과 파일을 읽지 않음(새 사이트로 옮길 때 참고용).

    python3 tools/make_design_tokens.py > docs/spec/design-tokens.css
"""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
html = (ROOT / 'howlsoup27.html').read_text(encoding='utf-8')
css = (ROOT / 'howlsoup.css').read_text(encoding='utf-8')
def block(src,sel):
    i=src.index(sel); j=src.index('}',i)
    body=src[i+len(sel):j]
    out={}
    for m in re.finditer(r'(--[\w-]+)\s*:\s*([^;]+);(?:[ \t]*/\*\s*(.*?)\s*\*/)?',body):
        out[m.group(1)]=(m.group(2).strip(),m.group(3) or '')
    return out
light=block(html,':root{'); dark=block(html,':root[data-theme="dark"]{')
hs=block(css,'html[data-hs]{'); a=block(css,'html[data-hs="a"]{'); ad=block(css,'html[data-hs="a"][data-theme="dark"]{')
L={}
for d in (hs,a):
    for k,v in d.items():
        if k.startswith('--hs-'): L[k]=v
L.update({k:v for k,v in light.items() if k not in L})

for d in (hs,a): 
    for k,(v,c) in d.items(): L[k]=(v,c)
D={**dark}
for d in (ad,):
    for k,(v,c) in d.items(): D[k]=(v,c)
# howlsoup.css 다크가 정하지 않은 변수는 howlsoup27.html 의 다크 값이 이김(:root[data-theme] 가 더 구체적)
def emit(sel,d,ref=None):
    print(sel+'{')
    for k,(v,c) in d.items():
        if ref is not None and ref.get(k,(None,))[0]==v: continue
        print(f'  {k}:{v};'+(f' /* {c} */' if c else ''))
    print('}')
print(r'''/* 하울수프 27(/howlsoup27) 화면이 실제로 쓰는 디자인 토큰 모음 — 자동 생성(2026-12-15)
   howlsoup27.html 의 :root(기본값) 위에 howlsoup.css 의 html[data-hs] / html[data-hs="a"] 덮어쓰기를 합친 최종 값.
   새 사이트에서는 이 파일을 그대로 가져가 쓰되, 바깥 사이트와 겹치지 않게 이름 앞에 접두사(예: --fb-)를 붙이는 것을 권장.
   원본이 바뀌면 다시 만들어야 함 (python3 tools/make_design_tokens.py > docs/spec/design-tokens.css). 이 파일은 사이트가 읽지 않음. */''')
emit(':root',L)
print()
print('/* 다크 테마: <html data-theme="dark"> 일 때. 위 라이트 값과 다른 것만 적음 */')
emit(':root[data-theme="dark"]',D,L)
