"""부스장·부스원 X 계정의 새 글 중 "상품 글 같아 보이는 글"과 공식 계정(@FURSTCLASS_KR)의 새 글을 모아
후보 목록(candidates.json)을 만드는 스크립트.

GitHub Actions(.github/workflows/collect-booth-posts.yml)가 1시간마다 전체를, 15분마다 공식·RT 계정만(--quick) 실행함.
후보는 사이트에 바로 나가지 않고, 관리 화면(admin.html)에서 운영자가 "반영"을 눌러야
부스 상세(상품 글) 또는 행사 안내 탭(공식 글)에 보임.

후보 파일은 공개 저장소에 있어서 글 본문·이미지는 넣지 않고 글 id·아이디·시각·판단 근거만 둠.
X 약관상 X 밖에 글 사본을 두지 않는 편이 안전해서 (2026-10-05). 관리 화면은 X 공식 임베드로 글을 보여줌.

사용법 (저장소 루트에서):
    python3 tools/collect_booth_posts.py <후보 폴더>            # <후보 폴더>/candidates.json 갱신
    python3 tools/collect_booth_posts.py <후보 폴더> --dry-run  # 파일은 건드리지 않고 결과만 출력
    python3 tools/collect_booth_posts.py <후보 폴더> --quick    # 부스 계정은 건너뛰고 공식·RT 계정만 (몇 초면 끝남)
    python3 tools/collect_booth_posts.py <후보 폴더> --check=<글 주소나 id,...>  # 그 글이 왜 후보에 없는지만 확인
    python3 tools/collect_booth_posts.py <후보 폴더> --audit=<부스 번호,...>     # 그 부스 계정의 지난 글을 끝까지 훑어 빠진 글 찾기 (--write 면 후보에 추가)
    python3 tools/collect_booth_posts.py <후보 폴더> --embeds                    # 반영된 글이 X 임베드로 보이는지 확인 (--write 면 결과를 후보 파일에 기록)
    행사는 하울수프 27(howlsoup27.html)만 남음(--event=howlsoup27, 없어도 같음). Furst Class 는 2027-01-01 삭제.

행사별 차이 (EVENTS, 2026-12-23 하울수프 27 추가):
- 후보 파일: Furst Class 는 candidates.json, 하울수프 27 은 candidates-howlsoup27.json (같은 x-post-feed 브랜치)
- 하울수프 27 은 공식 계정 글을 모으지 않음(사이트가 @HowlSoup 글을 직접 받음). RT 계정은 @HowlSoup_RT
- 하울수프 27 은 자동 반영(auto_approve): 부스가 하나로 정해진 후보를 Firestore boothPosts/howlsoup27 의 approved 에 바로 넣음.
  운영자는 관리 화면에서 부스 글이 아닌 것만 내림(제외). 비밀값 FIREBASE_SA_KEY(헬스체크와 같은 서비스 계정)가 있어야 씀.
  RT 계정이 리트윗한 글의 글쓴이가 부스 명단에 없으면 본문의 부스 번호(예: C-13)·부스 이름으로 부스를 찾고(infer_booths),
  못 찾거나 여러 부스가 걸리면 반영하지 않고 관리 화면 대기 탭에 남겨 운영자가 부스를 고름.

동작:
1. index.html 의 BOOTHS 줄에서 부스장·부스원 X 아이디를 읽음
2. 아이디마다 FxTwitter 공개 JSON(무료·키 없음)으로 최근 글 약 20개를 받음
   (클라우드 개발 환경에서는 FxTwitter 가 막혀 있어 GitHub Actions 에서만 동작함)
3. 리트윗·다른 사람에게 단 답글·POST_SINCE 이전 글은 거르고(자기 글에 이어 쓴 답글은 일반 글처럼 판단), judge() 로 점수를 매겨(키워드 + 위치폼·구글폼 링크 + 이미지) MIN_SCORE 이상이면 후보로 추가
4. 이미 후보에 있는 글은 다시 넣지 않음. 후보는 지우지 않고 계속 쌓임(반영/제외 여부는 Firestore 에 저장됨)
5. 공식 계정은 키워드 판단 없이 리트윗·답글(번역 글)만 거르고 모두 후보로 넣음(official 목록).
   처음엔 OFFICIAL_SINCE 까지 페이지를 넘겨 가며 받고, 그 뒤로는 이미 아는 글이 나오면 멈춤
6. 리트윗 전용 계정(@furstclassrt)이 리트윗한 글은 운영 쪽에서 이미 고른 상품 글이라 키워드 판단 없이 모두 후보로 넣음
   (posts 목록, "via": "furstclassrt"). 글쓴이가 부스장·부스원이면 그 부스로, 아니면 부스 미지정으로 넣고 관리 화면에서 고름

AI 판단을 붙일 때는 judge() 안에서 키워드 점수가 애매한 글만 Claude API 로 다시 물어보도록 바꾸면 됨.
"""
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT / "index.html"
PROTECTED_PATH = ROOT / "data" / "x-protected-handles.txt"
# 부스 명단에는 없지만 수집만 하는 계정(부계정 등). "아이디 부스번호[,부스번호]" (2026-11-03 C-11 @Goyangeg)
EXTRA_HANDLES_PATH = ROOT / "data" / "x-extra-handles.txt"

# 이 시각 이전 글은 후보로 보지 않음. 부스 작가 상당수가 2026-09-20 케모켓에도 나가서,
# 그 행사 인포 글이 섞이지 않도록 케모켓 다음 날부터 봄 (2026-10-04 첫 시험 결과)
POST_SINCE = datetime(2026, 9, 21, tzinfo=timezone.utc)
# 공식 계정 글은 이 시각 이후 글만 후보로 봄(예전 사이트가 행사 안내 탭에 보여주던 범위와 같음)
OFFICIAL_HANDLE = "FURSTCLASS_KR"
OFFICIAL_SINCE = datetime(2026, 6, 15, 15, tzinfo=timezone.utc)   # 2026-06-16 00:00 KST
OFFICIAL_MAX_PAGES = 8   # 페이지당 약 20개
# 후보로도 넣지 않을 공식 글 (2026-10-02 사용자 요청: 8/21 게스트 관련 글)
OFFICIAL_SKIP_IDS = {"2090723233784099271"}
# 리트윗 전용 계정. 이 계정이 리트윗한 글은 부스 상품 글 후보로 넣음 (2026-10-24 사용자 요청)
RT_HANDLE = "furstclassrt"
RT_REASON = "RT 계정"
RT_FIRST_PAGES = 8   # 처음 실행(이 계정 후보가 하나도 없을 때)에 넘겨 볼 페이지 수
RT_MAX_PAGES = 3     # 그 뒤로는 새 글이 없는 페이지가 나오거나 이만큼 보면 멈춤
# 리트윗 계정 후보도 이 시각 이전 글은 넣지 않고, 이미 후보 파일에 있던 이전 글도 지움.
# 9월 이전 글은 이전 행사 글이라서 (2026-10-25 사용자 요청: 3~4월 리트윗 글 126개가 대기에 쌓였음)
RT_SINCE = datetime(2026, 8, 31, 15, tzinfo=timezone.utc)   # 2026-09-01 00:00 KST
# 후보 파일에 남기지 않는 값. 예전 후보 파일에 들어 있던 본문·이미지도 다음 실행 때 지움
DROP_KEYS = ("text", "images", "quote")
MIN_SCORE = 2
REQUEST_GAP_SECONDS = 1.0
# 최근 이 시간 안에 올라온 글인데 후보에서 빠진 글은 실행 로그에 이유를 남김.
# "글이 수집 안 됐다"는 제보가 오면 Actions 로그만 보고 답글이라 빠졌는지, 키워드 점수가 모자랐는지 알 수 있게 (2026-11-03)
SKIP_LOG_HOURS = 24
SELF_REPLY_REASON = "타래(자기 글 답글)"
AUDIT_REASON = "빠진 글 점검"
EDITED_REASON = "수정된 글"
# X 는 글을 올리고 1시간 안에만 수정할 수 있음. 수집이 늦게 도는 날도 있어서 넉넉히 이 시간 안의 후보만 수정 여부를 봄
EDIT_CHECK_HOURS_FULL = 36
EDIT_CHECK_HOURS_QUICK = 3
EDIT_CHECK_GAP_SECONDS = 0.3
USER_AGENT = "FurryBoothList booth post collector (+https://github.com/mononono97/FurryBoothList)"
CANDIDATES_FILE = "candidates.json"
BOOTH_POSTS_DOC_ID = "main"   # Firestore boothPosts/<이 값>. 사이트가 읽는 반영 목록
AUTO_APPROVE = False
EVENT_ID = "furstclass"
# 선입금 기간 추정에 쓰는 범위: 이 날짜 이상, 행사 첫날 미만인 날짜만 선입금 기간으로 봄
PREORDER_FROM = datetime(2026, 9, 1)

# (정규식, 점수, 설명). 한국어·일본어·영어 작가가 섞여 있어서 세 언어를 다 봄.
KEYWORDS = [
    (r"인포|お品書き|おしながき|品書き|\binfo\b", 3, "인포"),
    (r"신간|新刊|既刊|구간|new release", 3, "신간"),
    (r"통판|通販|선입금|입금|송금|振込|振り込み|先入金|예약 ?판매|사전 ?예약|予約|pre-?order|"
     r"구글 ?폼|네이버 ?폼|폼 ?링크|주문서|신청서|현장 ?수령|배송비", 2, "통판·선입금·예약"),
    (r"굿즈|グッズ|상품|頒布|판매|販売|merch|goods", 2, "굿즈·판매"),
    (r"아크릴|アクリル|acryl|스티커|ステッカー|sticker|엽서|ポストカード|postcard|키링|キーホルダー|keychain|"
     r"뱃지|배지|缶バッジ|badge|회지|동인지|同人誌|일러스트북|イラスト集|artbook|포카|태피스트리|タペストリー|"
     r"마우스패드|머그|티셔츠|tシャツ|t-shirt|포스터|ポスター|print", 1, "품목"),
    (r"\d[\d,]*\s?원|₩\s?\d|\d[\d,]*\s?円|¥\s?\d|\d[\d,]*\s?(?:krw|jpy)", 2, "가격"),
    (r"퍼스트\s?클래스|퍼클|furst\s?class|ファーストクラス|부스|ブース|booth|(?<![A-Za-z0-9])[A-C]-?\d{1,2}(?!\d)", 1, "행사·부스"),
]
KEYWORD_RES = [(re.compile(p, re.I), s, label) for p, s, label in KEYWORDS]

# 행사별 설정. configure() 가 위 전역 값을 이 값으로 바꿈
KST = timezone(timedelta(hours=9))
EVENTS = {
    # Furst Class 설정("furstclass")은 2027-01-01 행사 정보 삭제 때 뺌. 위 전역 기본값은 예전 Furst Class 값이 남아 있지만
    # 하울수프 27 설정이 필요한 값을 모두 덮어씀
    # 하울수프 27 (2027-01-16, 2026-12-23 사용자 요청으로 수집 시작). 2026-12-12 00:00 KST 이후 글만 봄(사용자 지정)
    "howlsoup27": {
        "HTML_PATH": ROOT / "howlsoup27.html",
        "CANDIDATES_FILE": "candidates-howlsoup27.json",
        "BOOTH_POSTS_DOC_ID": "howlsoup27",
        "OFFICIAL_HANDLE": None,          # 사이트 행사 안내 탭이 @HowlSoup 글을 직접 받아서 모으지 않음
        "RT_HANDLE": "howlsoup_rt",       # @HowlSoup_RT (하울수프27 리트윗 계정)
        "POST_SINCE": datetime(2026, 12, 12, tzinfo=KST),
        "RT_SINCE": datetime(2026, 12, 12, tzinfo=KST),
        "AUTO_APPROVE": True,
        # 수집 전용 계정은 행사마다 따로 (2026-12-31: Furst Class 파일을 같이 읽어서 @Goyangeg 글이 하울수프 C11 로 잘못 들어갔음)
        "EXTRA_HANDLES_PATH": ROOT / "data" / "x-extra-handles-howlsoup27.txt",
        "PREORDER_FROM": datetime(2026, 12, 1),
        "EVENT_START": (2027, 1, 16),
        "EVENT_KEYWORD": r"하울\s?수프|하숲|howl\s?soup|ハウルスープ|부스|ブース|booth|(?<![A-Za-z0-9])[A-M]-?\d{1,2}(?!\d)",
    },
}


def configure(event):
    """행사 설정을 전역 값에 적용. 모르는 행사 이름이면 끝냄."""
    global KEYWORD_RES, EVENT_ID
    if event not in EVENTS:
        sys.exit(f"모르는 행사: {event} (가능: {', '.join(EVENTS)})")
    EVENT_ID = event
    cfg = dict(EVENTS[event])
    kw = cfg.pop("EVENT_KEYWORD", None)
    globals().update(cfg)
    if kw:
        KEYWORD_RES = [(re.compile(kw if label == "행사·부스" else p, re.I), s, label) for p, s, label in KEYWORDS]
# 선입금·통판 주문서 링크(2026-10-06 사용자 요청). 본문의 t.co 링크는 판단 전에 지우므로
# post_links() 가 모은 원래 주소(FxTwitter raw_text.facets)에서 따로 찾음
FORM_LINK_RE = re.compile(r"witchform\.com|forms\.gle|docs\.google\.com/forms", re.I)
FORM_LINK_POINTS = 2
# 잡담·푸념 말투. 이런 단어가 있는 글은 후보에는 넣되 자동 반영하지 않고 관리 화면 대기 탭에 남김 (2026-12-23 사용자 요청:
# 하울수프 27 자동 반영 글 중 내린 글 4개가 모두 "배송비 … 뒤지려고", "좃만한", "혼절", "ㅁㅊ" 같은 잡담이었음.
# 반영된 다른 글 84개에는 이 단어가 하나도 없었음). RT 계정 글은 운영 쪽이 고른 글이라 이 판단을 하지 않음
CHAT_RE = re.compile(r"씨발|시발|ㅅㅂ|ㅆㅂ|존나|졸라|ㅈㄴ|좆|좃|개같|병신|ㅂㅅ|미친|ㅁ\s?ㅊ|뒤지|뒤질|죽고\s?싶|고로시|변태|지랄|ㅈㄹ|"
                     r"빡치|빡쳐|개떵|혼절|통장이\s?아파|fuck|shit", re.I)
CHAT_REASON = "잡담 말투"
# 자동 반영은 RT 계정 글 전부 + 작가(부스장·부스원) 글 중 이 점수 이상만. 나머지 작가 글은 관리 화면 대기 탭에서 운영자가 검수
# (2026-12-23 사용자 요청. 6점 = 보통 선입금·통판 + 굿즈 + 주문서 링크/가격 + 이미지가 함께 있는 글)
AUTO_MIN_SCORE = 6

# ---------- 선입금 추천값 (2026-11-15 사용자 요청) ----------
# 선입금 글로 보이는 후보(통판·선입금 키워드 또는 주문서 링크)는 글에서 선입금 링크와 기간을 뽑아
# candidates.json 의 preorderHint {link, start, end} 로 남김. 관리 화면이 이 값을 미리 채우고 운영자가 확인해 저장함.
# 본문은 저장하지 않고 링크 주소와 날짜만 남김.
PREORDER_REASONS = ("통판·선입금·예약", "통판·예약", "주문서 링크")
ORDER_LINK_RE = re.compile(
    r"witchform\.com|forms\.gle|docs\.google\.com/forms|form\.naver\.com|naver\.me|smartstore\.naver\.com|"
    r"postype\.com|booth\.pm|tumblbug\.com|formtory|typeform\.com|tally\.so|linktr\.ee|lit\.link|potofu\.me", re.I)
PREORDER_YEAR = 2026
# 행사 날짜(11/28~29)는 "행사 당일 수령" 같은 말로 자주 나와서 선입금 기간으로 보지 않음
EVENT_START = (11, 28)
_MD = r"(\d{1,2})\s*(?:[/.]|월\s*|月)\s*(\d{1,2})\s*(?:일|日)?"
RANGE_RE = re.compile(_MD + r"[^0-9~〜～\n]{0,14}[~〜～\-–]\s*(?:" + r"(\d{1,2})\s*(?:[/.]|월\s*|月)\s*)?(\d{1,2})\s*(?:일|日)?")
DATE_RE = re.compile(_MD)
END_AFTER_RE = re.compile(r"^[^0-9\n]{0,16}(까지|마감|締切|締め切り|〆|まで|until|deadline)", re.I)
END_BEFORE_RE = re.compile(r"(마감|締切|締め切り|〆切|deadline|until|~|〜|～)\s*[:：]?\s*$", re.I)
START_AFTER_RE = re.compile(r"^[^0-9\n]{0,16}(부터|시작|오픈|open|から|開始)", re.I)
START_BEFORE_RE = re.compile(r"(시작|오픈|open|開始)\s*[:：]?\s*$", re.I)


def _event_start():
    # Furst Class 는 (월, 일), 하울수프 27 처럼 해를 넘기는 행사는 (년, 월, 일)
    return datetime(*EVENT_START) if len(EVENT_START) == 3 else datetime(PREORDER_YEAR, *EVENT_START)


def _ymd(month, day):
    """월·일만 적힌 날짜를 PREORDER_FROM 이상, 행사 첫날 미만인 날짜로 바꿈. 그 범위에 없으면 빈 문자열."""
    try:
        m, d = int(month), int(day)
    except (TypeError, ValueError):
        return ""
    for year in (PREORDER_FROM.year, PREORDER_FROM.year + 1):
        try:
            date = datetime(year, m, d)
        except ValueError:
            continue
        if PREORDER_FROM <= date < _event_start():
            return date.strftime("%Y-%m-%d")
    return ""


def preorder_hint(text, links):
    """글에서 선입금 링크와 기간(YYYY-MM-DD)을 추정. 못 찾은 값은 빈 문자열. 운영자가 확인하는 추천값일 뿐임."""
    # 한 글에 주문서 링크가 여러 개일 수 있어서(2026-11-15) 모두 모음. link 는 첫 링크(예전 관리 화면용)
    found = list(dict.fromkeys(u for u in links.split() if u.lower().startswith("http") and ORDER_LINK_RE.search(u)))[:10]
    link = found[0] if found else ""
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"\d{1,2}\s*:\s*\d{2}", " ", text)   # 23:59 같은 시각이 날짜로 잡히지 않게
    start = end = ""
    m = RANGE_RE.search(text)
    if m:
        s_ = _ymd(m.group(1), m.group(2))
        e_ = _ymd(m.group(3) or m.group(1), m.group(4))
        if s_ and e_ and s_ <= e_:
            start, end = s_, e_
    if not end:
        for m in DATE_RE.finditer(text):
            ymd = _ymd(m.group(1), m.group(2))
            if not ymd:
                continue
            before, after = text[max(0, m.start() - 12):m.start()], text[m.end():m.end() + 20]
            if not end and (END_AFTER_RE.search(after) or END_BEFORE_RE.search(before)):
                end = ymd
            elif not start and (START_AFTER_RE.search(after) or START_BEFORE_RE.search(before)):
                start = ymd
        if start and end and start > end:
            start = ""
    return {"link": link, "links": found, "start": start, "end": end}


def is_preorder_candidate(reasons):
    return any(r in PREORDER_REASONS for r in reasons or [])


# 예전 후보(이 기능 전에 모은 글)의 추천값을 전체 실행 한 번에 이만큼씩 채움
PREORDER_BACKFILL_MAX = 80


def load_booths():
    html = HTML_PATH.read_text(encoding="utf-8")
    m = re.search(r"^const BOOTHS = (.*);$", html, re.M)
    if not m:
        sys.exit(f"{HTML_PATH.name} 에서 'const BOOTHS = ...;' 줄을 찾지 못했습니다.")
    return json.loads(m.group(1))


def load_protected():
    if not PROTECTED_PATH.exists():
        return set()
    lines = PROTECTED_PATH.read_text(encoding="utf-8").splitlines()
    return {l.strip().lstrip("@").lower() for l in lines if l.strip() and not l.startswith("#")}


def handle_map(booths):
    """소문자 X 아이디 → (표기 그대로의 아이디, [부스 id...])"""
    protected = load_protected()
    result = {}
    for booth in booths:
        # 부스장(booth.twitter)과 부스원(members[].twitter) 계정 글을 모두 봄.
        # 2026-10-04 에는 후보가 너무 많아 부스장만 봤지만, 빠지는 글이 많아 다시 부스원까지 넓힘 (2026-10-24 사용자 요청)
        member_handles = [m.get("twitter") for m in booth.get("members") or []]
        for h in filter(None, [booth.get("twitter"), *member_handles]):
            if h.lower() in protected:
                continue
            entry = result.setdefault(h.lower(), (h, []))
            if booth["id"] not in entry[1]:
                entry[1].append(booth["id"])
    for key, (h, ids) in load_extra_handles().items():
        if key in protected:
            continue
        entry = result.setdefault(key, (h, []))
        for b in ids:
            if b not in entry[1]:
                entry[1].append(b)
    return result


def load_extra_handles():
    """수집 전용 계정 파일(EXTRA_HANDLES_PATH): 소문자 아이디 → (표기 그대로의 아이디, [부스 id...])"""
    result = {}
    if EXTRA_HANDLES_PATH.exists():
        for line in EXTRA_HANDLES_PATH.read_text(encoding="utf-8").splitlines():
            parts = line.split("#", 1)[0].split()
            if len(parts) < 2:
                continue
            h = parts[0].lstrip("@")
            entry = result.setdefault(h.lower(), (h, []))
            for b in parts[1].split(","):
                if b and b not in entry[1]:
                    entry[1].append(b)
    return result


def fetch_page(handle, cursor=None):
    """프로필 글 목록 한 페이지의 원본 JSON. cursor 를 주면 그 다음 페이지."""
    # FxTwitter 는 같은 계정이라도 가끔 빈 결과(404)를 줌(대문자 아이디일 때 특히 자주).
    # 소문자 → 표기 그대로 순서로, 잠깐 쉬었다가 한 번씩 더 시도함
    last_error = None
    query = f"?cursor={urllib.parse.quote(cursor)}" if cursor else ""
    for name in dict.fromkeys([handle.lower(), handle]):
        for attempt in range(2):
            url = f"https://api.fxtwitter.com/2/profile/{name}/statuses{query}"
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(req, timeout=20) as res:
                    return json.load(res)
            except urllib.error.HTTPError as e:
                last_error = e
                time.sleep(2)
    raise last_error


def fetch_statuses(handle):
    return fetch_page(handle).get("results") or []


def created_at(p):
    return datetime.fromtimestamp(p.get("created_timestamp") or 0, tz=timezone.utc)


def collect_official(known):
    """공식 계정의 새 글 후보 목록. known 은 이미 후보에 있는 글 id 집합."""
    added, cursor = [], None
    if not OFFICIAL_HANDLE:   # 하울수프 27: 공식 글은 사이트가 직접 받음
        return added
    for page_no in range(OFFICIAL_MAX_PAGES):
        page = fetch_page(OFFICIAL_HANDLE, cursor)
        results = page.get("results") or []
        if page_no == 0 and not results:
            # 공식 계정 첫 페이지가 비어 있을 리는 없으니 FxTwitter 쪽 일시 오류로 보고 한 번 더 받음.
            # 그래도 비면 "새 글 없음"으로 넘어가지 않고 실패로 기록해 로그에서 보이게 함
            time.sleep(5)
            page = fetch_page(OFFICIAL_HANDLE, cursor)
            results = page.get("results") or []
            if not results:
                raise RuntimeError("첫 페이지가 비어 있음(FxTwitter 일시 오류로 보임)")
        stop = not results
        for p in results:
            pid = str(p.get("id") or "")
            if not pid:
                continue
            if created_at(p) < OFFICIAL_SINCE or pid in known:
                stop = True   # 목록은 최신순이라 오래된 글·이미 아는 글이 나오면 그 뒤는 볼 필요 없음
                continue
            author = ((p.get("author") or {}).get("screen_name") or "").lower()
            if p.get("reposted_by") or p.get("replying_to") or author != OFFICIAL_HANDLE.lower() or pid in OFFICIAL_SKIP_IDS:
                continue
            known.add(pid)
            added.append({
                "id": pid,
                "handle": (p.get("author") or {}).get("screen_name") or OFFICIAL_HANDLE,
                "created": created_at(p).isoformat(),
                "sensitive": bool(p.get("possibly_sensitive")),
                "foundAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })
        cursor = (page.get("cursor") or {}).get("bottom")
        if stop or not cursor:
            break
        time.sleep(REQUEST_GAP_SECONDS)
    return added


def booth_lookup(booths):
    """소문자 X 아이디 → [부스 id...]. 부스장 아이디를 먼저, 부스원 아이디는 그다음에 찾음."""
    leaders, members = {}, {}
    for booth in booths:
        if booth.get("twitter"):
            leaders.setdefault(booth["twitter"].lower(), []).append(booth["id"])
        for m in booth.get("members") or []:
            if m.get("twitter"):
                ids = members.setdefault(m["twitter"].lower(), [])
                if booth["id"] not in ids:
                    ids.append(booth["id"])
    # 수집 전용 계정(부스 공용 계정·부계정)도 그 부스 글로 봄. RT 계정이 리트윗한 글이 본문 이름으로 엉뚱한 부스에
    # 같이 걸리던 문제(2026-12-31: G13 공용 계정 @__hairballs 글이 이름에 "털뭉치"가 같은 C15 에도 걸림)
    extras = {k: ids for k, (_, ids) in load_extra_handles().items()}
    return lambda handle: leaders.get(handle.lower()) or members.get(handle.lower()) or extras.get(handle.lower()) or []


def collect_retweets(known, booths_for, names, first_run, booths_list=None):
    """리트윗 전용 계정이 리트윗한 글 후보 목록과, 이미 후보에 있던 글 id 목록.
    리트윗 순서(최신 리트윗이 위)로 오므로 원래 글의 작성 시각으로 멈추지 않고, 새 글이 없는 페이지에서 멈춤."""
    added, already, cursor = [], [], None
    for _ in range(RT_FIRST_PAGES if first_run else RT_MAX_PAGES):
        page = fetch_page(RT_HANDLE, cursor)
        results = page.get("results") or []
        new_in_page = 0
        for p in results:
            pid = str(p.get("id") or "")
            remember_preview(p)
            author = (p.get("author") or {}).get("screen_name") or ""
            # 이 계정이 직접 쓴 글(공지·인용 글)은 넣지 않고 리트윗한 남의 글만 봄
            if not pid or not author or author.lower() == RT_HANDLE.lower():
                continue
            if pid in known:
                already.append(pid)
                continue
            if created_at(p) < RT_SINCE:
                continue
            new_in_page += 1
            known.add(pid)
            booth_ids = booths_for(author)
            text, links = post_text(p), post_links(p)
            guess = []
            if not booth_ids and booths_list is not None:
                # 글쓴이가 부스 명단(X 아이디)에 없으면 본문의 부스 번호·이름으로 찾음 (2026-12-23 하울수프 27)
                booth_ids, guess = infer_booths(text, booths_list)
            # 키워드 판단은 거르는 데 쓰지 않고 이유 표시(부스 인포 추천·선입금 추천값)에만 씀
            _, kw_reasons = judge(text, post_images(p), links)
            reasons = [RT_REASON] + kw_reasons + guess
            added.append({
                "id": pid,
                "handle": author,
                "booths": booth_ids,
                "boothNames": [names.get(b, b) for b in booth_ids],
                "created": created_at(p).isoformat(),
                "via": RT_HANDLE,
                "sensitive": bool(p.get("possibly_sensitive")),
                **quoted_ref(p),
                "reasons": reasons,
                **({"preorderHint": preorder_hint(text, links)} if is_preorder_candidate(reasons) else {}),
                "foundAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })
        cursor = (page.get("cursor") or {}).get("bottom")
        if not results or not new_in_page or not cursor:
            break
        time.sleep(REQUEST_GAP_SECONDS)
    return added, already


def reply_target(p):
    """답글이 가리키는 계정 아이디. FxTwitter 는 문자열 또는 {screen_name} 객체로 줌."""
    target = p.get("replying_to")
    if isinstance(target, dict):
        return target.get("screen_name") or ""
    return target if isinstance(target, str) else ""


def post_text(p):
    # X 는 본문의 < > & 를 &lt; &gt; &amp; 로 줌. 그대로 저장하면 사이트 성인 글 미리보기가 "&lt;K-8 …&gt;"처럼 깨져 보여서
    # 원래 글자로 돌려 둠 (2026-12-24 사용자 제보). 사이트도 예전에 저장된 값을 화면에서 돌려 보여 줌(decodeXEntities)
    return html.unescape((p.get("raw_text") or {}).get("text") or p.get("text") or "")


def post_links(p):
    """글에 붙은 링크의 원래 주소들(공백으로 이음). t.co 단축 주소 대신 펼친 주소를 씀."""
    raw = p.get("raw_text") or {}
    urls = []
    for facet in raw.get("facets") or []:
        if facet.get("type") == "url":
            urls += [facet.get("replacement") or "", facet.get("display") or ""]
    # facets 가 없을 때를 대비해 펼친 주소가 들어 있는 text 의 링크도 봄
    urls += re.findall(r"\S*(?:\.com|\.gle)/\S*", p.get("text") or "")
    return " ".join(u for u in urls if u)


# 성인(민감한 내용) 표시 글 미리보기 (2026-12-23 사용자 요청: 성인 글도 그림 없이 글 요약은 보이게).
# FxTwitter 는 성인 글 하나를 따로 달라고 하면 404 를 줘서 방문자 브라우저가 본문을 못 받음.
# 대신 이 수집기가 받는 계정 글 목록에는 본문이 들어 있어서, 여기서 앞부분만 잘라 반영 목록(approved)에 같이 넣음.
# 그림·영상은 넣지 않고 개수만. 이번 실행에서 본 성인 글만 담아 둠: 글 id → {"text", "photos", "videos"}
PREVIEW_LEN = 120
SENSITIVE_PREVIEWS = {}


def remember_preview(p):
    """성인 표시 글이면 본문 앞부분(주소 빼고)과 첨부 개수를 SENSITIVE_PREVIEWS 에 적어 둠."""
    pid = str(p.get("id") or "")
    if not pid or not p.get("possibly_sensitive") or pid in SENSITIVE_PREVIEWS:
        return
    plain = re.sub(r"\s+", " ", re.sub(r"https?://\S+", "", post_text(p))).strip()
    media = p.get("media") or {}
    SENSITIVE_PREVIEWS[pid] = {
        "text": plain[:PREVIEW_LEN] + ("…" if len(plain) > PREVIEW_LEN else ""),
        "photos": len(media.get("photos") or []),
        "videos": len(media.get("videos") or []),
    }


def quoted_ref(p):
    """인용 글이면 인용한 글의 id·아이디만 {"quoted": {...}} 로 돌려줌(본문·이미지는 넣지 않음).
    X 임베드가 인용한 글을 빼고 그리는 경우가 있어서(2026-11-03 C-11: 본문만 보이고 링크·이미지가 안 보임)
    사이트가 "인용한 글 보기"를 따로 달 수 있게 함. 관리 화면이 FxTwitter 를 못 읽을 때도 이 값을 씀"""
    q = p.get("quote") or {}
    qid = str(q.get("id") or "")
    if not qid:
        return {}
    # sensitive: 인용한 글이 성인(민감한 내용) 설정 글이면 로그인하지 않은 임베드에 "찾을 수 없음"만 나옴 (2026-11-04)
    return {"quoted": {"id": qid, "handle": (q.get("author") or {}).get("screen_name") or "",
                       "sensitive": bool(q.get("possibly_sensitive"))}}


def post_images(p):
    media = p.get("media") or {}
    urls = []
    for photo in media.get("photos") or []:
        if photo.get("url"):
            urls.append(photo["url"])
    for video in media.get("videos") or []:
        if video.get("thumbnail_url"):
            urls.append(video["thumbnail_url"])
    return urls[:4]


def judge(text, images, links=""):
    """(점수, 걸린 키워드 설명 목록). 키워드가 하나라도 걸리고 이미지가 있으면 +1.
    위치폼·구글폼 링크가 있으면 +2."""
    text = re.sub(r"https?://\S+", " ", text)  # t.co 링크 안의 글자가 키워드로 잡히지 않게
    score, reasons = 0, []
    for regex, points, label in KEYWORD_RES:
        if regex.search(text):
            score += points
            reasons.append(label)
    if FORM_LINK_RE.search(links):
        score += FORM_LINK_POINTS
        reasons.append("주문서 링크")
    if images and score:
        score += 1
        reasons.append("이미지")
    return score, reasons


def collect(feed_dir, dry_run=False, quick=False):
    booths = load_booths()
    names = {b["id"]: b["name"] for b in booths}
    handles = handle_map(booths)
    path = Path(feed_dir) / CANDIDATES_FILE
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"posts": []}
    data.setdefault("official", [])
    # 예전 후보에 들어 있던 본문·이미지를 지움
    stripped = 0
    for c in data["posts"] + data["official"]:
        if any(k in c for k in DROP_KEYS):
            stripped += 1
            for k in DROP_KEYS:
                c.pop(k, None)
    # 지금 보는 계정(부스장·부스원)이 아닌 글은 후보에서 뺌. 부스 명단에서 빠진 계정의 후보 정리용
    before = len(data["posts"])
    # 리트윗 계정에서 온 후보(via)는 부스원·다른 사람 글이어도 남김
    data["posts"] = [p for p in data["posts"] if p.get("handle", "").lower() in handles or p.get("via") == RT_HANDLE]
    removed = before - len(data["posts"])
    before = len(data["posts"])
    data["posts"] = [p for p in data["posts"]
                     if not p.get("created") or datetime.fromisoformat(p["created"]) >= RT_SINCE]
    removed_old = before - len(data["posts"])
    # 아직 결정하지 않은 RT 계정 후보 중 본문으로 부스를 짐작했던 글은, 글쓴이가 이제 부스 명단·수집 전용 계정에 있으면
    # 그 부스로 고침 (2026-12-31 G13·C15). 부스가 하나로 정해지면 아래 자동 반영이 처리함
    lookup = booth_lookup(booths)
    regrouped = []
    for c in data["posts"]:
        if c.get("via") != RT_HANDLE or c.get("autoApproved"):
            continue
        ids = lookup(c.get("handle") or "")
        # 글쓴이 부스가 하나로 정해지고, 지금 후보 부스가 비었거나 여러 개일 때만 (본문으로 하나를 잘 찾은 글은 그대로)
        if len(ids) == 1 and len(c.get("booths") or []) != 1:
            regrouped.append((c.get("booths"), c))
            c["booths"] = ids
            c["boothNames"] = [names.get(b, b) for b in ids]
            c["reasons"] = [r for r in c.get("reasons", []) if r not in ("부스 번호로 찾음", "부스 이름으로 찾음")]
    # 예전 판 id → 최신 판 id. 예전 판이 RT 계정 등으로 다시 후보에 들어오지 않게 known 에도 넣음
    edits = data.get("edits") or {}
    known = {p["id"] for p in data["posts"]} | set(edits)

    added, failed, skipped = [], [], []
    now = datetime.now(timezone.utc)
    # quick: 공식·RT 계정만 봄. 부스 계정 160여 개를 도는 전체 실행은 10분쯤 걸리고
    # GitHub 예약 실행이 몇 시간씩 밀려서, 공식 글이 늦게 들어오던 문제(2026-10-30) 때문에 따로 자주 돌림
    for key, (handle, booth_ids) in ([] if quick else sorted(handles.items())):
        try:
            results = fetch_statuses(handle)
        except Exception as e:  # 계정 하나가 실패해도 나머지는 계속 모음
            failed.append(f"{handle}: {e}")
            results = []
        for p in results:
            pid = str(p.get("id") or "")
            remember_preview(p)
            author = ((p.get("author") or {}).get("screen_name") or "").lower()
            if not pid or pid in known:
                continue
            created = created_at(p)
            recent = created >= now - timedelta(hours=SKIP_LOG_HOURS)
            link = f"https://x.com/{handle}/status/{pid}"
            if p.get("reposted_by") or author != key:
                continue   # 리트윗·다른 사람 글은 부스 글이 아니라서 로그에도 남기지 않음
            # 자기 글에 이어 쓴 답글(타래)은 다른 글처럼 점수로 판단함. 인포·선입금 안내를 첫 글의 답글로 잇는 작가가 많아서
            # (2026-11-03 빠진 글 점검: B22 @GomTang_P 10/31 선입금 글 점수 8이 답글이라 빠졌음). 다른 사람에게 단 답글은 계속 뺌
            target = reply_target(p)
            if p.get("replying_to") and target.lower() != key:
                if recent:
                    skipped.append(f"{booth_ids} @{handle} 다른 사람에게 단 답글이라 뺌(답글 대상 {target or '?'}) {link}")
                continue
            if created < POST_SINCE:
                continue
            text = post_text(p)
            images = post_images(p)
            score, reasons = judge(text, images, post_links(p))
            if score < MIN_SCORE:
                if recent:
                    skipped.append(f"{booth_ids} @{handle} 점수 {score} 미달 {reasons} {link}")
                continue
            if target:
                reasons = reasons + [SELF_REPLY_REASON]
            chat = bool(CHAT_RE.search(text))
            if chat:
                reasons = reasons + [CHAT_REASON]
            known.add(pid)
            added.append({
                "id": pid,
                "handle": (p.get("author") or {}).get("screen_name") or handle,
                "booths": booth_ids,
                "boothNames": [names.get(b, b) for b in booth_ids],
                "created": created.isoformat(),
                "score": score,
                # X 는 민감한 글로 표시된 글을 로그인하지 않은 방문자에게 임베드해 주지 않음("Not found").
                # 이런 글은 사이트에서 임베드 대신 아이디와 "X에서 보기" 링크만 보여줌
                "sensitive": bool(p.get("possibly_sensitive")),
                **quoted_ref(p),
                "reasons": reasons,
                **({"preorderHint": preorder_hint(text, post_links(p))} if is_preorder_candidate(reasons) else {}),
                **({"noAuto": True} if chat else {}),
                "foundAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })
        time.sleep(REQUEST_GAP_SECONDS)

    try:
        official_added = collect_official({c["id"] for c in data["official"]})
    except Exception as e:
        failed.append(f"{OFFICIAL_HANDLE}(공식): {e}")
        official_added = []

    try:
        first_run = not any(p.get("via") == RT_HANDLE for p in data["posts"])
        rt_added, rt_already = collect_retweets(known, booth_lookup(booths), names, first_run,
                                                booths if AUTO_APPROVE else None)
    except Exception as e:
        failed.append(f"{RT_HANDLE}(RT): {e}")
        rt_added, rt_already = [], []
    # 부스장 글로 이미 후보에 있던 글을 리트윗했으면 그 후보에 "RT 계정" 표시를 붙임
    rt_marked = 0
    for c in data["posts"] + added:
        if c["id"] in rt_already and RT_REASON not in c.get("reasons", []):
            c["reasons"] = c.get("reasons", []) + [RT_REASON]
            c["via"] = RT_HANDLE
            rt_marked += 1
    added += rt_added
    edited = apply_edits(data, added, edits, now, quick, failed)
    hinted = [] if quick else backfill_preorder_hints(data["posts"] + added, failed)

    print(f"{'공식·RT 계정만 확인' if quick else f'계정 {len(handles)}개 확인'}, 새 후보 {len(added)}개(RT 계정 {len(rt_added)}개), 공식 글 새 후보 {len(official_added)}개, 실패 {len(failed)}개")
    for c in added:
        print(f"  + {c['booths'] or '부스 미지정'} @{c['handle']} 점수 {c.get('score', '-')} {c['reasons']} https://x.com/{c['handle']}/status/{c['id']}")
    for c in official_added:
        print(f"  + 공식 https://x.com/{c['handle']}/status/{c['id']}")
    for f in failed:
        print(f"  ! {f}")
    if skipped:
        print(f"최근 {SKIP_LOG_HOURS}시간 글 중 후보에서 뺀 글 {len(skipped)}개")
        for line in skipped:
            print(f"  - {line}")
    for before_ids, c in regrouped:
        print(f"  부스 고침: @{c['handle']} {before_ids} → {c['booths']} https://x.com/{c['handle']}/status/{c['id']}")
    if rt_marked:
        print(f"  이미 후보에 있던 글 {rt_marked}개에 '{RT_REASON}' 표시")
    if removed:
        print(f"  부스 명단에 없는 계정의 후보 {removed}개 정리")
    if removed_old:
        print(f"  {RT_SINCE.astimezone(KST):%Y-%m-%d}(KST) 이전 글 후보 {removed_old}개 정리")
    if stripped:
        print(f"  후보 {stripped}개에서 본문·이미지 지움")
    if hinted:
        print(f"  선입금 추천값 채움 {len(hinted)}개 (링크 {sum(1 for c in hinted if c['preorderHint']['link'])}, 마감일 {sum(1 for c in hinted if c['preorderHint']['end'])})")
    for old, new, c in edited:
        print(f"  ~ 수정된 글: {c['booths'] or '부스 미지정'} @{c['handle']} 예전 판 {old} → 최신 판 https://x.com/{c['handle']}/status/{new}")
    approved_now = []
    if AUTO_APPROVE and not dry_run:
        try:
            approved_now = auto_approve(data["posts"] + added)
        except Exception as e:   # 반영에 실패해도 후보는 저장함. 다음 실행 때 다시 시도
            print(f"  ! 자동 반영 실패: {e}")
    elif AUTO_APPROVE:
        ready = [c for c in data["posts"] + added if auto_ready(c)]
        print(f"  (시험 실행) 자동 반영 대상 {len(ready)}개")
    if dry_run or not (added or official_added or removed or removed_old or stripped or rt_marked or edited or hinted or approved_now or regrouped):
        return  # 새 후보가 없으면 파일을 그대로 둬서 쓸데없는 커밋이 생기지 않게 함

    # 최신 글이 위로 오도록 id(시간순으로 커지는 숫자) 기준 내림차순
    newest = lambda items: sorted(items, key=lambda c: int(c["id"]), reverse=True)
    out = {
        "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "posts": newest(data["posts"] + added),
        "official": newest(data["official"] + official_added),
        # 관리 화면(admin.html)이 열릴 때 예전 판으로 반영·제외된 글을 최신 판으로 옮기는 데 씀
        "edits": edits,
    }
    # 임베드 점검 결과(check_embeds)는 그대로 둠. 관리 화면이 이 값으로 "찾을 수 없음" 글을 링크 카드로 바꿈
    if data.get("embedStatus"):
        out["embedStatus"] = data["embedStatus"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


BOOTH_CODE_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z])\s?-\s?(\d{1,2})(?!\d)")
BRACKETED_RE = re.compile(r"[\[<〈《「『【(（'\"“‘]\s*([^\]>〉》」』】)）'\"”’\n]{1,40}?)\s*[\]>〉》」』】)）'\"”’]")


def _norm(s):
    return re.sub(r"[\s°·._\-~!?]+", "", s or "").lower()


def infer_booths(text, booths):
    """본문에서 부스를 찾음. 반환: (부스 id 목록, 이유 목록).
    1) "C-13", "K - 8" 같은 부스 번호(대시 필수, 행사·날짜 숫자와 헷갈리지 않게) 2) 부스 이름.
    이름은 4글자 이상이면 본문 어디에 있어도, 그보다 짧으면 [ ]·< >·따옴표로 감쌌을 때만 봄."""
    by_code = {}
    for b in booths:
        for n in b.get("nums") or [b.get("num")]:
            if n:
                by_code[f"{b['block'].upper()}{int(n)}"] = b["id"]
    text = re.sub(r"https?://\S+", " ", text or "")
    found = []
    for m in BOOTH_CODE_RE.finditer(text):
        bid = by_code.get(f"{m.group(1).upper()}{int(m.group(2))}")
        if bid and bid not in found:
            found.append(bid)
    if found:
        return found, ["부스 번호로 찾음"]
    norm_text = _norm(text)
    bracketed = {_norm(x) for x in BRACKETED_RE.findall(text)}
    for b in booths:
        name = _norm(b.get("name"))
        if not name:
            continue
        if (len(name) >= 4 and name in norm_text) or name in bracketed:
            found.append(b["id"])
    return found, (["부스 이름으로 찾음"] if found else [])


def looks_like_booth_info(reasons):
    """관리 화면 looksLikeBoothInfo() 와 같은 기준. 자동 반영 때 "부스 인포" 상단 고정 여부에 씀"""
    r = reasons or []
    return "인포" in r or ("가격" in r and "품목" in r)


def auto_ready(c):
    """자동 반영할 수 있는 후보: RT 계정 글이거나 점수 AUTO_MIN_SCORE 이상인 작가 글이고, 부스가 하나로 정해졌고, 잡담 말투(noAuto)가 아니고, 아직 자동 반영을 시도하지 않았고, 기준 날짜 이후 글"""
    created = c.get("created")
    if c.get("via") != RT_HANDLE and (c.get("score") or 0) < AUTO_MIN_SCORE:
        return False   # 작가 글은 점수가 아주 높은 글만 자동 반영
    return (not c.get("autoApproved") and not c.get("noAuto") and len(c.get("booths") or []) == 1
            and (not created or datetime.fromisoformat(created) >= min(POST_SINCE, RT_SINCE)))


def firestore_session():
    raw = os.environ.get("FIREBASE_SA_KEY", "").strip()
    if not raw:
        raise RuntimeError("비밀값 FIREBASE_SA_KEY 없음")
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    creds = service_account.Credentials.from_service_account_info(
        json.loads(raw), scopes=["https://www.googleapis.com/auth/datastore"])
    return AuthorizedSession(creds)


def to_firestore(v):
    if v is None:
        return {"nullValue": None}
    if isinstance(v, bool):
        return {"booleanValue": v}
    if isinstance(v, int):
        return {"integerValue": str(v)}
    if isinstance(v, dict):
        return {"mapValue": {"fields": {k: to_firestore(x) for k, x in v.items()}}}
    return {"stringValue": str(v)}


def auto_approve(posts):
    """부스가 하나로 정해진 새 후보를 사이트에 바로 반영 (2026-12-23 사용자 요청: 하울수프 27 은 후보를 자동으로 올리고
    부스 글이 아닌 것만 운영자가 내림). 관리 화면에서 반영하는 것과 같은 모양으로 approved.{id} 에 씀.
    이미 반영·제외된 글은 건드리지 않음. 한 번 시도한 후보에는 autoApproved 를 붙여서, 운영자가 "대기로 되돌리기"나
    "제외"를 한 글이 다음 실행 때 다시 올라오지 않게 함. 반환: 이번에 반영한 후보 목록."""
    ready = [c for c in posts if auto_ready(c)]
    if not ready and not SENSITIVE_PREVIEWS:
        return []
    s = firestore_session()
    url = f"https://firestore.googleapis.com/v1/projects/boothlist-4589c/databases/(default)/documents/boothPosts/{BOOTH_POSTS_DOC_ID}"
    r = s.get(url, timeout=30)
    if r.status_code == 404:
        fields = {}
    elif r.ok:
        fields = r.json().get("fields") or {}
    else:
        raise RuntimeError(f"반영 목록 읽기 HTTP {r.status_code} {r.text[:200]}")
    approved = firestore_value(fields.get("approved") or {"mapValue": {}}) or {}
    excluded = firestore_value(fields.get("excluded") or {"mapValue": {}}) or {}
    now = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    entries, done = {}, []
    for c in ready:
        if c["id"] in approved or c["id"] in excluded:
            c["autoApproved"] = "skip"   # 운영자가 이미 정한 글
            continue
        entry = {"booth": c["booths"][0], "handle": c.get("handle") or "", "at": now,
                 "sensitive": bool(c.get("sensitive")), "quoted": c.get("quoted") or None, "auto": True}
        if c["id"] in SENSITIVE_PREVIEWS:
            entry["preview"] = SENSITIVE_PREVIEWS[c["id"]]
        if looks_like_booth_info(c.get("reasons")):
            entry["pinned"] = True
        entries[c["id"]] = entry
        done.append(c)
    # 이미 반영된 성인 글 중 미리보기가 없는 글에 이번에 본 미리보기를 채움(운영자가 직접 추가한 글, 이 기능 전에 반영된 글)
    backfill = {pid: SENSITIVE_PREVIEWS[pid] for pid, e in approved.items()
                if isinstance(e, dict) and pid in SENSITIVE_PREVIEWS and not e.get("preview")}
    for i in range(0, len(backfill), 100):
        chunk = list(backfill)[i:i + 100]
        params = [("updateMask.fieldPaths", f"approved.`{pid}`.preview") for pid in chunk]
        body = {"fields": {"approved": to_firestore({pid: {"preview": backfill[pid]} for pid in chunk})}}
        w = s.patch(url, params=params, json=body, timeout=30)
        if not w.ok:
            raise RuntimeError(f"미리보기 쓰기 HTTP {w.status_code} {w.text[:200]}")
    if backfill:
        print(f"성인 글 미리보기 채움 {len(backfill)}개")
    ids = list(entries)
    for i in range(0, len(ids), 100):   # 한 번에 너무 많은 필드를 쓰지 않게 나눔
        chunk = ids[i:i + 100]
        params = [("updateMask.fieldPaths", f"approved.`{pid}`") for pid in chunk]
        body = {"fields": {"approved": to_firestore({pid: entries[pid] for pid in chunk})}}
        w = s.patch(url, params=params, json=body, timeout=30)
        if not w.ok:
            raise RuntimeError(f"반영 쓰기 HTTP {w.status_code} {w.text[:200]}")
        for c in done:
            if c["id"] in chunk:
                c["autoApproved"] = now
    print(f"자동 반영 {len(done)}개 (boothPosts/{BOOTH_POSTS_DOC_ID})")
    for c in done:
        print(f"  ✓ {c['booths'][0]} @{c.get('handle')} {c.get('reasons')}{' · 부스 인포 고정' if 'pinned' in entries[c['id']] else ''} https://x.com/{c.get('handle') or 'i'}/status/{c['id']}")
    return done


def syndication_token(pid):
    """X 임베드가 쓰는 cdn.syndication.twimg.com 의 token 값 (임베드 스크립트와 같은 계산)."""
    x = (int(pid) / 1e15) * 3.141592653589793
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    whole, frac = int(x), x - int(x)
    out = ""
    while True:
        out = digits[whole % 36] + out
        whole //= 36
        if not whole:
            break
    out += "."
    for _ in range(12):
        frac *= 36
        out += digits[int(frac)]
        frac -= int(frac)
    return re.sub(r"(0+|\.)", "", out)


def edit_info(pid):
    """X 임베드 서버가 보는 이 글의 수정 기록. 글을 수정하면 X 는 새 글 id 를 만들고, 예전 id 의 임베드는 예전 내용을 그대로 보여줌
    (2026-11-12 B14). 반환: (가장 최근 판 id, 모든 판 id 목록). 수정 기록이 없거나 못 받으면 (None, [])."""
    url = f"https://cdn.syndication.twimg.com/tweet-result?id={pid}&lang=ko&token={syndication_token(pid)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as res:
        data = json.load(res)
    ids = [str(x) for x in ((data.get("edit_control") or {}).get("edit_tweet_ids") or [])]
    if not ids and (data.get("edit_control") or {}).get("initial_tweet_id"):
        ids = [str(data["edit_control"]["initial_tweet_id"])]
    return (ids[-1] if ids else None), ids


def snowflake_time(pid):
    """X 글 id 에 들어 있는 작성 시각."""
    return datetime.fromtimestamp(((int(pid) >> 22) + 1288834974657) / 1000, timezone.utc)


def apply_edits(data, added, edits, now, quick, failed):
    """최근 후보 중 X 에서 수정된 글을 최신 판 id 로 바꿈 (2026-11-12 B14).
    X 는 글을 수정하면 새 id 를 만들고, 예전 id 의 임베드는 수정 전 내용을 그대로 보여줌.
    이 계정처럼 프로필 목록에 최근 글이 안 떠서 RT 계정 경로로만 들어온 글은 수집기가 새 판을 따로 볼 길이 없어서 여기서 확인함.
    edits(예전 → 최신)에 기록하면 관리 화면이 반영·제외 결정을 최신 판으로 옮김. 반환: [(예전 id, 최신 id, 후보)]"""
    since = now - timedelta(hours=EDIT_CHECK_HOURS_QUICK if quick else EDIT_CHECK_HOURS_FULL)
    pool = data["posts"] + added
    by_id = {c["id"]: c for c in pool}
    changed = []
    for c in list(pool):
        if c["id"] not in by_id or snowflake_time(c["id"]) < since:
            continue
        try:
            latest, _ = edit_info(c["id"])
        except Exception as e:
            failed.append(f"수정 기록 {c['id']}: {e}")
            continue
        finally:
            time.sleep(EDIT_CHECK_GAP_SECONDS)
        if not latest or latest == c["id"] or int(latest) < int(c["id"]):
            continue
        old = c["id"]
        edits[old] = latest
        for lst in (data["posts"], added):
            if c in lst:
                lst.remove(c)
        del by_id[old]
        if latest in by_id:   # 최신 판이 이미 후보에 있으면 예전 판만 뺌
            target = by_id[latest]
        else:
            target = dict(c, id=latest, created=snowflake_time(latest).isoformat(timespec="seconds"))
            data["posts"].append(target)
            by_id[latest] = target
        target["editedFrom"] = old
        if EDITED_REASON not in target.get("reasons", []):
            target["reasons"] = target.get("reasons", []) + [EDITED_REASON]
        changed.append((old, latest, target))
    # 오래된 기록은 더 쓸 일이 없음(관리 화면이 이미 옮겼거나 옮길 게 없음)
    for old in [k for k in edits if snowflake_time(k) < now - timedelta(days=30)]:
        del edits[old]
    return changed


def backfill_preorder_hints(posts, failed):
    """선입금 글로 보이는데 추천값(preorderHint)이 아직 없는 후보의 글을 다시 받아 추천값을 채움.
    RT 계정으로 들어온 후보는 키워드 판단을 안 해서 여기서 키워드로 한 번 봄. 채운 후보 목록을 돌려줌."""
    done = []
    todo = [c for c in posts if "preorderHint" not in c and (is_preorder_candidate(c.get("reasons")) or c.get("via") == RT_HANDLE)]
    for c in todo[:PREORDER_BACKFILL_MAX]:
        try:
            req = urllib.request.Request(f"https://api.fxtwitter.com/2/status/{c['id']}", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=20) as res:
                p = json.load(res).get("status") or {}
        except Exception as e:
            failed.append(f"선입금 추천값 {c['id']}: {e}")
            continue
        finally:
            time.sleep(REQUEST_GAP_SECONDS)
        text, links = post_text(p), post_links(p)
        if not is_preorder_candidate(c.get("reasons")):
            _, reasons = judge(text, post_images(p), links)
            if not is_preorder_candidate(reasons):
                c["preorderHint"] = None   # RT 글인데 선입금 글이 아님. 다시 받지 않게 표시만
                continue
        c["preorderHint"] = preorder_hint(text, links)
        done.append(c)
    return done


def check_posts(feed_dir, refs):
    """글 주소·id 마다 수집기가 그 글을 어떻게 보는지 출력. "이 글이 왜 안 들어왔나" 제보 확인용 (2026-11-03).
    글 본문은 공개 로그에 남기지 않고 판단에 쓰인 값만 보여줌."""
    handles = handle_map(load_booths())
    path = Path(feed_dir) / CANDIDATES_FILE
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    known = {c["id"] for c in (data.get("posts") or []) + (data.get("official") or [])}
    for ref in filter(None, (r.strip() for r in refs.split(","))):
        m = re.search(r"(\d{10,})", ref)
        if not m:
            print(f"? {ref}: 글 id 를 찾지 못함")
            continue
        pid = m.group(1)
        print(f"=== {pid}")
        print(f"  후보 파일에 있음: {pid in known}")
        try:
            req = urllib.request.Request(f"https://api.fxtwitter.com/2/status/{pid}", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=20) as res:
                p = json.load(res).get("status") or {}
        except Exception as e:
            print(f"  글 받기 실패: {e}")
            continue
        handle = (p.get("author") or {}).get("screen_name") or ""
        score, reasons = judge(post_text(p), post_images(p), post_links(p))
        print(f"  글쓴이 @{handle} (수집 대상 계정: {handle.lower() in handles}, 부스 {handles.get(handle.lower(), ('', []))[1]})")
        print(f"  작성 {created_at(p).isoformat()}, 답글 대상: {reply_target(p) or '없음'}, 인용 글: {bool(p.get('quote'))}, "
              f"민감한 글 표시: {bool(p.get('possibly_sensitive'))}")
        print(f"  키워드 점수 {score} (기준 {MIN_SCORE}) {reasons}, 이미지 {len(post_images(p))}장")
        if is_preorder_candidate(reasons):
            print(f"  선입금 추천값: {preorder_hint(post_text(p), post_links(p))}")
        try:
            latest, versions = edit_info(pid)
            print(f"  X 수정 기록: {versions or '없음'}"
                  + (f" → 가장 최근 판 {latest} (이 글은 예전 판)" if latest and latest != pid else ""))
        except Exception as e:
            print(f"  X 수정 기록 받기 실패: {e}")
        q = p.get("quote") or {}
        if q:
            # 인용한 글은 임베드 안에 따로 그려짐. 그 글이 민감한 글이면 X 가 로그인 안 한 방문자에게 빼고 보여줌 (2026-11-03 C-11)
            print(f"  인용한 글: @{(q.get('author') or {}).get('screen_name') or '?'} {q.get('id')}, "
                  f"민감한 글 표시: {bool(q.get('possibly_sensitive'))}, 이미지 {len(post_images(q))}장")
        if handle:
            try:
                page = fetch_page(handle)
                ids = [str(x.get("id")) for x in page.get("results") or []]
                print(f"  @{handle} 프로필 최근 글 {len(ids)}개 중에 있음: {pid in ids}"
                      + (f" (가장 최근 {ids[0]}, 가장 오래된 {ids[-1]})" if ids else ""))
                cursor = (page.get("cursor") or {}).get("bottom")
                if cursor and pid not in ids:
                    more = [str(x.get("id")) for x in fetch_page(handle, cursor).get("results") or []]
                    print(f"  다음 페이지 {len(more)}개 중에 있음: {pid in more}")
            except Exception as e:
                print(f"  프로필 글 목록 받기 실패: {e}")


BOOTH_POSTS_DOC = "https://firestore.googleapis.com/v1/projects/boothlist-4589c/databases/(default)/documents/boothPosts/{doc}"
EMBED_CHECK_GAP_SECONDS = 0.3
EMBED_CHECK_EVERY_HOURS = 3   # 전체 수집(1시간마다) 때 이만큼 지났으면 임베드 점검도 함. 반영된 글 300개쯤이면 2~3분 걸림


def firestore_value(v):
    """Firestore REST 응답의 타입 붙은 값({"stringValue": ...} 등)을 파이썬 값으로 바꿈."""
    if "mapValue" in v:
        return {k: firestore_value(x) for k, x in (v["mapValue"].get("fields") or {}).items()}
    if "arrayValue" in v:
        return [firestore_value(x) for x in v["arrayValue"].get("values") or []]
    if "nullValue" in v:
        return None
    if "integerValue" in v:
        return int(v["integerValue"])
    return next(iter(v.values()), None)


def load_approved():
    """사이트에 반영된 상품 글 목록(boothPosts/main 의 approved). 이 문서는 누구나 읽을 수 있음."""
    req = urllib.request.Request(BOOTH_POSTS_DOC.format(doc=BOOTH_POSTS_DOC_ID), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as res:
        doc = json.load(res)
    return firestore_value((doc.get("fields") or {}).get("approved") or {"mapValue": {}}) or {}


def embed_status(pid):
    """X 임베드 서버(cdn.syndication.twimg.com)가 이 글을 어떻게 주는지. 사이트의 X 임베드도 같은 곳에서 받음.
    반환: "ok"(임베드 됨) / "sensitive"(성인·민감한 글이라 로그인 안 한 방문자에게 "찾을 수 없음") /
    "gone"(지워졌거나 비공개·정지된 계정의 글) / "error: ..."(확인 실패, 다음에 다시 봄)."""
    url = f"https://cdn.syndication.twimg.com/tweet-result?id={pid}&lang=ko&token={syndication_token(pid)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            body = res.read()
    except urllib.error.HTTPError as e:
        return "gone" if e.code == 404 else f"error: HTTP {e.code}"
    except Exception as e:
        return f"error: {e}"
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        return "error: JSON 아님"
    kind = data.get("__typename")
    if kind == "TweetTombstone":
        return "sensitive"
    if kind == "Tweet" and data.get("id_str"):
        # 민감한 글 표시가 있어도 X 가 내용을 주면 임베드는 그려짐. 몇 개나 되는지 보려고 따로 셈
        return "ok-flagged" if data.get("possibly_sensitive") else "ok"
    if not data:
        return "gone"
    return f"error: {kind or '알 수 없는 응답'}"


def check_embeds(feed_dir, write=False, auto=False):
    """반영된 상품 글(과 그 글이 인용한 글)이 사이트에서 X 임베드로 보이는지 하나씩 확인 (2026-11-21 사용자 요청).
    X 는 글이 나중에 민감한 글로 표시되거나 지워지면 임베드 자리에 "찾을 수 없음(Not found)"만 보여줌.
    반영할 때 저장한 민감한 글 여부(sensitive)는 그 순간 값이라, 그 뒤에 바뀐 글을 여기서 찾음.
    write 이면 결과를 후보 파일의 embedStatus 에 적고, 관리 화면이 열릴 때 반영함(링크 카드로 전환 등).
    auto 이면 지난 점검 뒤 EMBED_CHECK_EVERY_HOURS 시간이 안 지났을 때 건너뜀(전체 수집 뒤에 붙여 돌릴 때).
    본문은 로그에 남기지 않음."""
    path = Path(feed_dir) / CANDIDATES_FILE
    if auto and path.exists():
        last = (json.loads(path.read_text(encoding="utf-8")).get("embedStatus") or {}).get("checkedAt")
        if last and datetime.fromisoformat(last) > datetime.now(timezone.utc) - timedelta(hours=EMBED_CHECK_EVERY_HOURS):
            print(f"임베드 점검: 지난 점검({last}) 뒤 {EMBED_CHECK_EVERY_HOURS}시간이 안 지나 건너뜀")
            return
    approved = load_approved()
    status, counts, lines = {}, {}, []
    for pid in sorted(approved, key=int, reverse=True):
        e = approved[pid] or {}
        targets = [("글", pid, e.get("handle") or "i", bool(e.get("sensitive")))]
        q = e.get("quoted") or {}
        if q.get("id"):
            targets.append(("인용한 글", str(q["id"]), q.get("handle") or "i", bool(q.get("sensitive"))))
        for kind, tid, handle, marked in targets:
            st = embed_status(tid)
            time.sleep(EMBED_CHECK_GAP_SECONDS)
            key = f"{kind} {st if not st.startswith('error') else '확인 실패'}" + (" (이미 링크 카드)" if marked and st == "sensitive" else "")
            counts[key] = counts.get(key, 0) + 1
            if st.startswith("error"):
                lines.append(f"  ! {e.get('booth')} {kind} {st} https://x.com/{handle}/status/{tid}")
                continue
            if kind == "글":
                status[pid] = st
            else:
                status.setdefault(pid, "ok")
                status[f"{pid}:quoted"] = st
            if st == "ok-flagged":
                st = "ok"
            if st != "ok" and not (marked and st == "sensitive"):
                label = {"sensitive": "민감한 글(찾을 수 없음)", "gone": "지워진 글"}[st]
                lines.append(f"  - {e.get('booth')} {kind} {label}{', 아직 임베드로 표시 중' if not marked else ''} https://x.com/{handle}/status/{tid}"
                             + (f" (반영된 글 {pid})" if kind != "글" else ""))
    print(f"반영된 글 {len(approved)}개 확인")
    for k in sorted(counts):
        print(f"  {k}: {counts[k]}개")
    print("손볼 글:" if lines else "손볼 글 없음")
    for line in lines:
        print(line)
    if not write:
        return
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"posts": [], "official": []}
    problems = {k: v for k, v in status.items() if v != "ok"}
    data["embedStatus"] = {"checkedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "posts": problems}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"후보 파일 embedStatus 에 {len(problems)}개 기록")


AUDIT_MAX_PAGES = 20   # 계정마다 넘겨 볼 최대 페이지(약 400개). 그 전에 POST_SINCE 이전 글이 나오면 멈춤


def audit_booths(feed_dir, booth_refs, write=False):
    """부스 번호마다 부스장·부스원 계정의 POST_SINCE 이후 글을 페이지를 넘겨 가며 모두 보고,
    후보 파일에 없는 글 중 상품 글일 수 있는 글을 이유와 함께 출력 (2026-11-03 사용자 요청: 상품 글이 0건인 부스 점검).
    평소 수집은 계정마다 첫 페이지(약 20개)만 봐서, 수집을 시작한 2026-10-04(부스원 계정은 2026-10-24) 전에
    첫 페이지 밖으로 밀려난 글은 한 번도 후보가 되지 못함. write 이면 기준 점수를 넘는 글을 후보 파일에 넣어
    관리 화면 대기 탭에서 보고 고를 수 있게 함("빠진 글 점검" 표시). 본문은 로그에 남기지 않음."""
    booths = load_booths()
    names = {b["id"]: b["name"] for b in booths}
    wanted = {r.strip().upper() for r in booth_refs.split(",") if r.strip()}
    protected = load_protected()
    path = Path(feed_dir) / CANDIDATES_FILE
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"posts": [], "official": []}
    known = {c["id"] for c in (data.get("posts") or []) + (data.get("official") or [])}
    seen_handles, to_add, check_by_hand = {}, [], 0
    for booth in booths:
        if booth["id"].upper() not in wanted and "ALL" not in wanted:
            continue
        handles = list(dict.fromkeys(h for h in [booth.get("twitter"), *[m.get("twitter") for m in booth.get("members") or []]] if h))
        print(f"=== {booth['id']} {booth['name']}")
        if not handles:
            print("  X 계정 없음")
        for handle in handles:
            key = handle.lower()
            if key in protected:
                print(f"  @{handle}: 비공개 계정이라 볼 수 없음")
                continue
            if key in seen_handles:
                print(f"  @{handle}: {seen_handles[key]} 에서 이미 봄")
                continue
            seen_handles[key] = booth["id"]
            posts, cursor, pages, error, reached = {}, None, 0, None, False
            try:
                while pages < AUDIT_MAX_PAGES:
                    page = fetch_page(handle, cursor)
                    pages += 1
                    results = page.get("results") or []
                    for p in results:   # 고정한 글은 페이지마다 다시 나올 수 있어 id 로 한 번만 셈
                        posts.setdefault(str(p.get("id") or ""), p)
                    own = [p for p in results if not p.get("reposted_by")]
                    if any(created_at(p) < POST_SINCE for p in own if not p.get("pinned")):
                        reached = True
                        break
                    cursor = (page.get("cursor") or {}).get("bottom")
                    if not results or not cursor:
                        reached = True
                        break
                    time.sleep(REQUEST_GAP_SECONDS)
            except Exception as e:
                error = e
            found, own_count, known_count = [], 0, 0
            for pid, p in posts.items():
                author = ((p.get("author") or {}).get("screen_name") or "").lower()
                if not pid or p.get("reposted_by") or author != key or created_at(p) < POST_SINCE:
                    continue
                own_count += 1
                if pid in known:
                    known_count += 1
                    continue
                images = post_images(p)
                score, reasons = judge(post_text(p), images, post_links(p))
                target = reply_target(p)
                add = False
                if target and target.lower() == key:
                    why = "자기 글에 이어 쓴 답글(타래)"
                    show, add = score >= 1 or images, score >= MIN_SCORE
                    reasons = reasons + [SELF_REPLY_REASON]
                elif target:
                    why = f"다른 사람(@{target})에게 단 답글"
                    show = score >= MIN_SCORE + 1
                elif score >= MIN_SCORE:
                    why = "기준 점수를 넘는데 후보에 없음(첫 페이지에 잡힌 적이 없거나 X가 목록에서 뺐던 글)"
                    show = add = True
                else:
                    why = "키워드 점수 미달"
                    show = images and score >= 1
                if not show:
                    continue
                check_by_hand += not add
                found.append(f"    {'+' if add else '?'} {created_at(p).astimezone(timezone(timedelta(hours=9))):%m/%d} 점수 {score} {reasons} 이미지 {len(images)}장, "
                             f"{why}{', 민감한 글' if p.get('possibly_sensitive') else ''} https://x.com/{handle}/status/{pid}")
                if add:
                    known.add(pid)
                    to_add.append({
                        "id": pid,
                        "handle": (p.get("author") or {}).get("screen_name") or handle,
                        "booths": [booth["id"]],
                        "boothNames": [names.get(booth["id"], booth["id"])],
                        "created": created_at(p).isoformat(),
                        "score": score,
                        "sensitive": bool(p.get("possibly_sensitive")),
                        **quoted_ref(p),
                        "reasons": reasons + [AUDIT_REASON],
                        "foundAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    })
            oldest = min((created_at(p) for p in posts.values() if not p.get("reposted_by") and not p.get("pinned")), default=None)
            print(f"  @{handle}: {pages}페이지, {POST_SINCE:%m/%d} 이후 본인 글 {own_count}개(이미 후보 {known_count}개)"
                  + ("" if reached else f", 끝까지 못 봄(가장 오래된 글 {oldest:%m/%d})" if oldest else ", 본인 글을 못 받음")
                  + (f", 오류: {error}" if error else ""))
            print("\n".join(found) if found else "    (빠진 상품 글 후보 없음)")
            time.sleep(REQUEST_GAP_SECONDS)
    print(f"합계: 후보로 넣을 글(+) {len(to_add)}개, 직접 보고 판단할 글(?) {check_by_hand}개"
          + ("" if write else " (후보 파일은 바꾸지 않음)"))
    if not (write and to_add):
        return
    newest = lambda items: sorted(items, key=lambda c: int(c["id"]), reverse=True)
    data["posts"] = newest((data.get("posts") or []) + to_add)
    data["updatedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"후보 파일에 {len(to_add)}개 추가")


if __name__ == "__main__":
    configure(next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--event=")), "") or "howlsoup27")
    audit = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--audit=")), "")
    if audit:
        args = [a for a in sys.argv[1:] if not a.startswith("--")]
        audit_booths(args[0], audit, write="--write" in sys.argv)
        sys.exit(0)
    if "--embeds" in sys.argv:
        args = [a for a in sys.argv[1:] if not a.startswith("--")]
        check_embeds(args[0], write="--write" in sys.argv, auto="--auto" in sys.argv)
        sys.exit(0)
    check = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--check=")), "")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    if check:
        check_posts(args[0], check)
        sys.exit(0)
    collect(args[0], dry_run="--dry-run" in sys.argv, quick="--quick" in sys.argv)
