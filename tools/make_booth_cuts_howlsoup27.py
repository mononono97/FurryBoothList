"""하울수프 27 공식 부스컷(홈페이지 "내부도/부스컷" 페이지 원본, 1417x945 PNG)을 사이트용 webp 로 바꾼다.

- 공식 부스컷에는 이미 부스 번호가 들어 있어서 그림은 건드리지 않고 크기만 줄인다(가로 960px).
- 입력 폴더의 파일 이름은 공식 번호 그대로 "A-1", "A-1.png" 등. 출력은 booth-cuts/howlsoup27/A01.webp
- 목록 카드용 썸네일은 이어서: python3 tools/make_booth_thumbs.py --src booth-cuts/howlsoup27

사용법: python3 tools/make_booth_cuts_howlsoup27.py <원본 폴더> [--out booth-cuts/howlsoup27] [--width 960] [--quality 80]
필요: pip install pillow
"""
import argparse
import os
import re

from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out", default="booth-cuts/howlsoup27")
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--quality", type=int, default=80)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    n = total = 0
    for fn in sorted(os.listdir(args.src)):
        m = re.match(r"([A-Z])-(\d+)(\.\w+)?$", fn)
        if not m:
            continue
        bid = f"{m.group(1)}{int(m.group(2)):02d}"
        with Image.open(os.path.join(args.src, fn)) as im:
            im = im.convert("RGB")
            if im.width > args.width:
                im = im.resize((args.width, round(im.height * args.width / im.width)), Image.LANCZOS)
            out = os.path.join(args.out, f"{bid}.webp")
            im.save(out, "WEBP", quality=args.quality, method=6)
        n += 1
        total += os.path.getsize(out)
    print(f"부스컷 {n}장 → {args.out} ({total / 1e6:.1f}MB)")


if __name__ == "__main__":
    main()
