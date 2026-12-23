"""하울수프 27 공식 부스 리스트(TSV) → howlsoup27.html 안의 BOOTHS 줄로 변환하는 스크립트.

자료: 하울수프 홈페이지 "부스 리스트" 표 (https://howlsoup.creatorlink.net/부스-리스트, 2026-12-23 공개)를
      그대로 옮긴 data/howlsoup27_booths.tsv
      열: 부스번호(A-1) / 구분(일반·일반(대형)·카페·엘더스페이스) / 부스명 / 팀장 / 팀원(여러 명은 | 로 구분)

- 부스 번호는 Furst Class 와 같은 형식으로 바꿈: "A-1" → id "A01", block "A", num "01"
- 엘더스페이스(배치도의 빨간 구역, 따로 입·퇴장) 부스는 성인 부스(adult: true)로 봄
- kind: "general" | "large"(일반(대형)) | "cafe" | "elder"
- 공식 리스트에는 X 아이디가 없어서 twitter 는 모두 null. 아이디를 알게 되면 HANDLES 에 적고 다시 실행
- cut: booth-cuts/howlsoup27/<id>.webp 파일이 있으면 true

사용법 (저장소 루트에서):
    python3 tools/build_booths_howlsoup27.py          # howlsoup27.html 의 BOOTHS 줄을 갱신
    python3 tools/build_booths_howlsoup27.py --check  # 파일은 건드리지 않고 결과만 출력
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TSV_PATH = ROOT / "data" / "howlsoup27_booths.tsv"
HTML_PATH = ROOT / "howlsoup27.html"
CUT_DIR = ROOT / "booth-cuts" / "howlsoup27"

KIND = {"일반": "general", "일반(대형)": "large", "카페": "cafe", "엘더스페이스": "elder"}

# 공식 리스트 칸을 손볼 때: 원문 → 표시할 이름 (2026-12-23)
NAME_FIX = {
    "류아/트위터": "류아",   # 내부도/부스컷 페이지에는 "류아"
}

# 알게 된 X 아이디: 이름 → 아이디 (지금은 비어 있음)
HANDLES = {}


def person(name, role):
    name = NAME_FIX.get(name, name).strip()
    return {"name": name, "twitter": HANDLES.get(name), "role": role}


def main():
    check = "--check" in sys.argv
    booths = []
    with TSV_PATH.open(encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter="\t"))
    for row in rows[1:]:
        if not row or not row[0].strip():
            continue
        row += [""] * (5 - len(row))
        code, kind, name, leader, members = [c.strip() for c in row[:5]]
        m = re.fullmatch(r"([A-Z])-(\d+)", code)
        if not m:
            raise SystemExit(f"부스 번호 형식이 이상함: {code}")
        block, num = m.group(1), f"{int(m.group(2)):02d}"
        bid = block + num
        people = []
        if leader:
            people.append(person(leader, "leader"))
        for mem in members.split("|"):
            if mem.strip():
                people.append(person(mem, "member"))
        first_handle = next((p["twitter"] for p in people if p["twitter"]), None)
        booths.append({
            "id": bid, "block": block, "num": num,
            "adult": kind == "엘더스페이스",
            "kind": KIND.get(kind, "general"),
            # 부스명이 두 줄로 적힌 칸은 한 줄로
            "name": " ".join(name.replace("|", " ").split()),
            "rep": people[0]["name"] if people else "",
            "twitter": first_handle,
            "members": people,
            "cut": (CUT_DIR / f"{bid}.webp").exists(),
            "nums": [num],
        })
    ids = [b["id"] for b in booths]
    if len(ids) != len(set(ids)):
        raise SystemExit("부스 번호가 겹침")
    print(f"부스 {len(booths)}개, 부스컷 {sum(b['cut'] for b in booths)}개, 성인(엘더스페이스) {sum(b['adult'] for b in booths)}개")
    if check:
        for b in booths[:3]:
            print(b)
        return
    html = HTML_PATH.read_text(encoding="utf-8")
    line = "const BOOTHS = " + json.dumps(booths, ensure_ascii=False) + ";"
    new, n = re.subn(r"^const BOOTHS = .*;$", lambda _: line, html, count=1, flags=re.M)
    if n != 1:
        raise SystemExit("howlsoup27.html 에서 BOOTHS 줄을 못 찾음")
    HTML_PATH.write_text(new, encoding="utf-8")
    print("howlsoup27.html 갱신")


if __name__ == "__main__":
    main()
