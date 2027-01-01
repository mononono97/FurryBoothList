# 부스컷 이미지 폴더

- 하울수프 27 부스컷은 `booth-cuts/howlsoup27/부스번호.webp`, 목록 카드용 썸네일은 `booth-cuts/howlsoup27/thumbs/부스번호.webp` 입니다.
- 원본에서 만드는 방법: `python3 tools/make_booth_cuts_howlsoup27.py` → `python3 tools/make_booth_thumbs.py --src booth-cuts/howlsoup27`
- 같은 파일명으로 이미지를 교체할 때는 `sw.js` 의 `CACHE_VERSION` 값을 올려주세요(이미 사이트를 연 사람의 캐시 때문).
- Furst Class 부스컷(이 폴더 바로 아래 `A01.webp` … 와 `thumbs/`)은 2027-01-01 행사 정보 삭제 때 지웠습니다. 필요하면 git 기록(커밋 b5b1317)에서 꺼낼 수 있습니다.
