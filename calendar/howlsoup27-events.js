/* 하울수프 27 캘린더 탭 일정 (2026-12-07 시작)
   howlsoup27.html 의 "캘린더" 탭이 이 목록을 그림. 일정을 더하거나 고칠 때는 이 파일만 고치면 됨.
   - date: 시작(또는 그날) "YYYY-MM-DD" (한국 날짜)
   - end: 기간 일정이면 마지막 날 "YYYY-MM-DD" (없으면 하루 일정)
   - time: 표시할 시각 (자유 형식, 예 "10:00", "00:00 ~ 23:00"). 없으면 안 보임
   - cat: 분류 — "event"(행사) | "ticket"(티켓) | "print"(인쇄·제작 마감) | "booth"(부스 참가자 안내) | "recruit"(모집·신청)
          부스 선입금("preorder")은 관리 화면에서 반영한 작가 선입금 글 기간으로 자동으로 들어가므로 여기 적지 않음
   - title / note: { ko, en, jp } (en·jp 가 없으면 ko 로 보임)
   - src: 근거가 되는 공식 X 글 id (있으면 "공지 보기" 링크), url: 다른 링크(신청서 등)
   내용 출처: @HowlSoup 공지 글과 이미지(2026-11-05 협력 인쇄소, 11-23 부스 모집, 11-24 티켓·행사 일정, 12-04·12-05 퍼슈트·자원봉사자, 12-06 부스 정보 변경). */
window.HS27_EVENTS = [
  {
    date: "2027-01-16", time: "10:00 ~ 17:00", cat: "event",
    title: { ko: "하울수프 27 행사 당일 (수원메쎄 2홀)", en: "Howl Soup 27 event day (Suwon Messe Hall 2)", jp: "ハウルスープ27 開催日（水原メッセ2ホール）" },
    note: {
      ko: "부스 참가자 08:00 · 얼리+ 10:00 · 얼리 11:00 · 기본 12:00 · 현장 13:00 입장, 17:00 종료 (퍼슈터 탈의실·짐보관소 17:30까지)",
      en: "Booth staff 08:00 · Early+ 10:00 · Early 11:00 · Regular 12:00 · On-site 13:00 entry, ends 17:00 (fursuiter room & cloakroom until 17:30)",
      jp: "ブース参加者 08:00・アーリー+ 10:00・アーリー 11:00・一般 12:00・当日券 13:00 入場、17:00 終了（ファースーツ更衣室・荷物預かり 17:30まで）",
    },
    src: "2125152441775612381",
  },
  {
    date: "2026-12-19", end: "2027-01-05", time: "12/19 00:00 ~ 1/5 23:00", cat: "ticket",
    title: { ko: "티켓 판매 (윗치폼)", en: "Ticket sales (Witchform)", jp: "チケット販売（Witchform）" },
    note: { ko: "얼리+ 25,000원 · 얼리 23,000원 · 기본 20,000원 · 현장 25,000원, 퍼슈터 옵션 +10,000원", en: "Early+ ₩25,000 · Early ₩23,000 · Regular ₩20,000 · On-site ₩25,000, fursuiter option +₩10,000", jp: "アーリー+ 25,000ウォン・アーリー 23,000ウォン・一般 20,000ウォン・当日 25,000ウォン、ファースーター +10,000ウォン" },
    src: "2125152441775612381",
  },

  { date: "2026-11-29", time: "23:59", cat: "booth", title: { ko: "부스 모집 마감", en: "Booth applications close", jp: "ブース募集締切" }, src: "2124811106871120152" },
  { date: "2026-12-06", time: "24:00", cat: "booth", title: { ko: "부스 정보 변경 마감 (부스컷·부스명·팀원)", en: "Last day to change booth info (cut, name, members)", jp: "ブース情報変更締切（カット・ブース名・メンバー）" }, src: "2129514447438037222" },

  { date: "2026-12-05", time: "12:00", cat: "recruit", title: { ko: "퍼슈트 캐릭터 모집 마감", en: "Fursuit character applications close", jp: "ファースーツキャラクター募集締切" }, src: "2129128328833761467" },
  { date: "2026-12-05", end: "2026-12-12", cat: "recruit", title: { ko: "자원봉사자 모집", en: "Volunteer applications", jp: "ボランティア募集" }, src: "2129219581143294004", url: "https://forms.gle/D89kmLN48fLNkGWX8" },
  { date: "2026-12-15", cat: "recruit", title: { ko: "자원봉사자 결과 발표 (메일 개별 발송)", en: "Volunteer results (sent by email)", jp: "ボランティア結果発表（メールで個別送付）" }, src: "2129219581143294004" },

  { date: "2026-12-24", time: "10:00", cat: "print", title: { ko: "아이코믹스 10% 할인 마감 (전체항목)", en: "iComics 10% discount deadline (all items)", jp: "アイコミックス 10%割引締切（全項目）" }, note: { ko: "1/15 행사장 본품 도착 기준", en: "For delivery to the venue on 1/15", jp: "1/15 会場着の場合" }, src: "2118315189225558099" },
  { date: "2026-12-29", time: "10:00", cat: "print", title: { ko: "아이코믹스 8% 할인 마감 (전체항목)", en: "iComics 8% discount deadline (all items)", jp: "アイコミックス 8%割引締切（全項目）" }, note: { ko: "1/15 행사장 본품 도착 기준", en: "For delivery to the venue on 1/15", jp: "1/15 会場着の場合" }, src: "2118315189225558099" },
  { date: "2026-12-31", time: "10:00", cat: "print", title: { ko: "아이코믹스 6% 할인 마감 (전체항목)", en: "iComics 6% discount deadline (all items)", jp: "アイコミックス 6%割引締切（全項目）" }, note: { ko: "1/15 행사장 본품 도착 기준", en: "For delivery to the venue on 1/15", jp: "1/15 会場着の場合" }, src: "2118315189225558099" },
  { date: "2027-01-02", time: "11:59", cat: "print", title: { ko: "윗치폼 15% 할인 마감 (책자 5% + 창작자 10%)", en: "Witchform 15% discount deadline", jp: "Witchform 15%割引締切" }, src: "2118315189225558099" },
  { date: "2027-01-04", time: "12:00", cat: "print", title: { ko: "아카굿즈 택배 수령 마감", en: "Akagoods deadline (delivery pickup)", jp: "アカグッズ 宅配受取締切" }, src: "2118315189225558099" },
  { date: "2027-01-07", time: "11:59", cat: "print", title: { ko: "윗치폼 10% 할인 마감 (책자 5% + 창작자 5%)", en: "Witchform 10% discount deadline", jp: "Witchform 10%割引締切" }, src: "2118315189225558099" },
  { date: "2027-01-08", time: "12:00", cat: "print", title: { ko: "프린트매니아 15% 할인 마감 (전체항목)", en: "Printmania 15% discount deadline (all items)", jp: "プリントマニア 15%割引締切（全項目）" }, src: "2118315189225558099" },
  { date: "2027-01-08", time: "12:00", cat: "print", title: { ko: "아카굿즈 행사장 직배송 마감", en: "Akagoods deadline (direct delivery to venue)", jp: "アカグッズ 会場直送締切" }, src: "2118315189225558099" },
  { date: "2027-01-12", time: "00:00", cat: "print", title: { ko: "아이앤비출력 10% 할인 마감 (떡제본)", en: "I&B Print 10% discount deadline (perfect binding)", jp: "アイエンビ出力 10%割引締切（無線綴じ）" }, note: { ko: "공지 표기: 1월 12일(화) 오전 12시", en: "Notice says: Jan 12 (Tue) 12 AM", jp: "告知の表記: 1月12日(火) 午前12時" }, src: "2118315189225558099" },
  { date: "2027-01-13", time: "00:00", cat: "print", title: { ko: "프린트매니아 10% 할인 마감 (떡제본)", en: "Printmania 10% discount deadline (perfect binding)", jp: "プリントマニア 10%割引締切（無線綴じ）" }, note: { ko: "공지 표기: 1월 13일(수) 오전 12시", en: "Notice says: Jan 13 (Wed) 12 AM", jp: "告知の表記: 1月13日(水) 午前12時" }, src: "2118315189225558099" },
  { date: "2027-01-14", time: "08:00", cat: "print", title: { ko: "아이앤비출력 10% 할인 마감 (중철제본/옵션O)", en: "I&B Print 10% discount deadline (saddle stitch, with options)", jp: "アイエンビ出力 10%割引締切（中綴じ・オプションあり）" }, src: "2118315189225558099" },
  { date: "2027-01-15", time: "08:00", cat: "print", title: { ko: "아이앤비출력 10% 할인 마감 (중철제본/옵션X)", en: "I&B Print 10% discount deadline (saddle stitch, no options)", jp: "アイエンビ出力 10%割引締切（中綴じ・オプションなし）" }, src: "2118315189225558099" },
  { date: "2027-01-15", time: "09:00", cat: "print", title: { ko: "프린트매니아 10% 할인 마감 (중철제본)", en: "Printmania 10% discount deadline (saddle stitch)", jp: "プリントマニア 10%割引締切（中綴じ）" }, src: "2118315189225558099" },
];
