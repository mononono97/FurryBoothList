"""하울수프 27 공식 부스 리스트(TSV) → howlsoup27.html 안의 BOOTHS 줄로 변환하는 스크립트.

자료: 하울수프 홈페이지 "부스 리스트" 표 (https://howlsoup.creatorlink.net/부스-리스트, 2026-12-23 공개)를
      그대로 옮긴 data/howlsoup27_booths.tsv
      열: 부스번호(A-1) / 구분(일반·일반(대형)·카페·엘더스페이스) / 부스명 / 팀장 / 팀원(여러 명은 | 로 구분)

- 부스 번호는 Furst Class 와 같은 형식으로 바꿈: "A-1" → id "A01", block "A", num "01"
- 엘더스페이스(배치도의 빨간 구역, 따로 입·퇴장) 부스는 성인 부스(adult: true)로 봄
- kind: "general" | "large"(일반(대형)) | "cafe" | "elder"
- X 아이디는 HANDLES(부스 번호별 이름 → 아이디)에서. 없는 사람은 null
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

# 부스원 X 아이디: 부스 번호 → {이름: 아이디}. 공식 "내부도/부스컷" 페이지에서 부스명 아래 이름에 걸린 X 링크(2026-12-23 기준)를 옮김.
# 그 페이지에는 글자 없이 다른 사람 계정으로 걸린 링크와, 이름은 있지만 다른 부스 사람의 계정으로 걸린 링크
# (D-8 한라봉·G-4 뻐꾹 → @syukapong, I-6 크림 → @kongzorim, I-7 김꾸룩 → @KKULLOOK, J-1 쏘셰 → @Ruvan_uwu)가 섞여 있어서 뺐음.
# A-9 플룸은 X 대신 Bluesky(plume-art-0629.bsky.social) 링크라 비워 둠.
HANDLES = {
    "A01": {
  "Ruvan": "Ruvan_uwu"
 },
    "A02": {
  "콩조림": "kongzorim"
 },
    "A03": {
  "껄룩": "KKULLOOK",
  "켄트": "RAHTMIR"
 },
    "A04": {
  "슈까퐁": "syukapong",
  "막스": "M_A_K_X_"
 },
    "A05": {
  "오스카": "oscar_vfy",
  "구마": "go9uma"
 },
    "A06": {
  "칸닙": "kannip_3",
  "소류": "lokatgo"
 },
    "A07": {
  "닥터매드": "DrMad_fursuit"
 },
    "A08": {
  "루도": "SubRudo",
  "하레레": "RaK17171771"
 },
    "A09": {
  "호랑고양": "horang091"
 },
    "A10": {
  "하콘이": "yewonlee1999",
  "마노": "mano_4171"
 },
    "A11": {
  "푸퓨푸": "nsy6228",
  "AwO": "SimSim_A_O"
 },
    "A12": {
  "블랙치이": "BKCHI_shelter"
 },
    "B01": {
  "개만두": "Dog_dumplings"
 },
    "B02": {
  "구구": "fursuiter_99"
 },
    "B03": {
  "테라플루": "emergency_thera",
  "칠리": "ChiliChili_0"
 },
    "B04": {
  "개산": "ROTKS_",
  "이플": "yfflexarts"
 },
    "B05": {
  "류아": "RyuA0229",
  "하이렐": "hyrell_"
 },
    "B06": {
  "폴라": "Polariche_",
  "뉼도리": "Nyuldori"
 },
    "B07": {
  "해룡": "tlzn01"
 },
    "B08": {
  "견": "DOGdog_bow"
 },
    "B09": {
  "들소": "bison_pang",
  "프냐": "Punya__j"
 },
    "B10": {
  "WE 위": "WE_5104"
 },
    "B11": {
  "반범": "_ArkYak"
 },
    "B12": {
  "진": "noway_jin"
 },
    "B13": {
  "TOFU": "36tofu",
  "더푸": "Lycaon_husband"
 },
    "B14": {
  "두부": "110110011a"
 },
    "B15": {
  "하누": "lol_hanu"
 },
    "C01": {
  "점멸": "DXFFlash"
 },
    "C02": {
  "빵용": "Breadragon",
  "리뉴": "Renew_fur"
 },
    "C03": {
  "지미": "jike1215"
 },
    "C04": {
  "에피": "efi_arts",
  "치룡": "chiryong_home"
 },
    "C05": {
  "노노스": "nonos103"
 },
    "C07": {
  "두빛": "dubit_sparkle",
  "Noa Himesaka": "noahimesaka1873"
 },
    "C08": {
  "에코": "Ehqo_Zuma"
 },
    "C09": {
  "보이드웍스": "voydworks"
 },
    "C11": {
  "홍복실": "hongboksil"
 },
    "C12": {
  "냥냥": "nyangny60320750",
  "KEN": "K3N0205"
 },
    "C13": {
  "차이": "chai_fur"
 },
    "C14": {
  "두야머조자기": "twuyamecwocaki",
  "가나하카": "klonoa9577"
 },
    "C15": {
  "수상한 털뭉치": "sus_mungchi_ck"
 }
}


# 공식 페이지에 링크가 없는 부스원: 다른 출처에서 찾은 아이디 (2026-12-23, 사용자가 모두 반영하라고 함)
#  - Furst Class 사이트 부스원 중 이름이 같은 사람(index.html BOOTHS), 구글 검색(site:x.com)의 하울수프 27 부스 공지
#  - 확인이 덜 된 것: G10 홍설넴 → tpy1016(테이피 계정이 홍설넴 선입금 글을 올림), 이름만 같은 Furst Class 부스원
HANDLES_EXTRA = {
    # X 검색(사용자 X 계정으로 로그인한 PC 브라우저, 2026-12-23): 본인이 올린 하울수프 27 부스 공지
    "D09": {"김녹용": "KNY1234124"},
    "D11": {"삼해(Samhae)": "huk2852_hukhuk2"},
    "F07": {"퍼슈트도서관": "Fursuit_Library"},
    "M01": {"JECK": "jeck_kr"},
    "A13": {"하벨": "havelXP"},
    "A14": {"벅벅": "furrybuckbuck"},
    "A15": {"SBST": "SIRBST"},
    "D01": {"Dodari": "FurPlus_Studio"},
    "D08": {"한라봉": "hanlabong03"},
    "D13": {"TITANIA": "Warningblackdog"},
    "E01": {"이데아": "ideatami"},
    "E14": {"콜리": "Colibri_1825"},
    "F01": {"삼구": "39SAMGU"},
    "F06": {"코치": "_K0CH1", "하치": "Hachi_duchi"},
    "F08": {"largo": "largo_furry", "봉산": "Bongsan_furry"},
    "F13": {"치폰": "chiffonpaw"},
    "G04": {"뻐꾹": "pu_couck_"},
    "G08": {"파라엘": "perel_fur"},
    "G10": {"홍설넴": "tpy1016", "설피": "seolpi2"},
    "H01": {"해견": "seadogwal"},
    "H02": {"드펜": "Furriverse"},
    "H06": {"쏘셰": "pangpayaaaak"},
    "H07": {"PHINY": "Yell0whale", "BLAEDIC": "blaedic"},
    "I01": {"빵용": "breadragon"},
    "I08": {"한라봉": "hanlabong03"},
    "J01": {"쏘셰": "pangpayaaaak", "부들": "suinduckhu"},
    "J09": {"sum": "ssums12"},
    "K01": {"UZA": "art_uza"},
    "K02": {"큰뿔양": "bighornsheeppic"},
    "K04": {"해태": "ringo2ALS"},
    "K06": {"QP": "qyesp"},
    "K09": {"날랜돌이": "COOKEDMOCHI", "도로롱": "__Dororong__"},
    "K10": {"날랜돌이": "COOKEDMOCHI"},
    "M04": {"아차쿠라": "ACHAKOORA"},
    "M06": {"퍼디": "Fuddyblog", "말콤": "Malcom508"},
    "M07": {"Horung": "horung0226", "현록": "Tighnari_55", "청교": "connecting_Y"},
    "M08": {"너울바다": "ED_in_FF14"},
    "M09": {"개잉여": "J_ip721"},
    "M10": {"wasp": "anthyutena"},
}
# X 검색 2차(사용자 X 계정으로 로그인한 PC 브라우저, 2026-12-23): "하울수프 (부스명 OR 부스원 이름)"으로
# 부스마다 한 번 검색해, 부스원 이름과 같은 이름의 계정이 하울수프 부스 글(이번 부스명·지난 하울수프 부스)을
# 직접 올렸거나 같은 부스 사람이 @로 걸어 준 경우만 넣음. 이름만 같은 계정은 넣지 않음.
HANDLES_XSEARCH = {
    "A14": {"BEY": "BEY_293821"},
    "C06": {"밤비": "vamvi_"},
    "D03": {"카까시": "KGS701"},
    "D04": {"래팝": "RaPOP2340", "로게": "ROG_______33"},
    "D05": {"달구": "kohanyang"},
    "D07": {"yuumi": "ccyuumi"},
    "D08": {"룡태": "YS_MANTIS", "감토": "Gamto_Artwork"},
    "D14": {"영도씨": "Mr_YoungDo"},
    "E03": {"멈머냥": "Wowmeow_house"},
    "E04": {"몽달": "monglevxv"},
    "E05": {"생록마을": "gre2ntown"},
    "E10": {"엄팩": "UMFactorius"},
    "E14": {"뽀르시": "Roundnuts"},
    "F02": {"Shadowy Fursuit Studio™": "SFS_maker"},
    "F05": {"치빌트": "chivilt_k"},
    "F08": {"릴리": "bitterliesweet_"},
    "F09": {"곽두": "Gwakdu_rem"},
    "F10": {"리보": "ribo_geumsu"},
    "F12": {"가날이": "Ganari_FUR"},
    "F14": {"블로섬": "RoeDeer_Blossom"},
    # G01 RYU: @RYUVX017 은 2025-10 BLACKMOON 글에 걸린 아이디였지만 지금 X에 없는 계정이라 뺌(2026-12-24)
    "G02": {"Teddy": "TEDDY_FUR"},
    "G03": {"트립즈": "the_tripz730"},
    "G07": {"세레스": "Seres_Frosty"},
    "G09": {"야행성": "_NIGHT_PLANET", "말랑곰": "mojjibread"},
    "G10": {"이즈": "iz_furry", "Dindin(딘딘)": "dndndam"},
    "G11": {"나비": "fxnabi_", "루이": "Furry_Rui"},
    "G12": {"오리": "Br_eaduck"},
    "G13": {"레쿠": "reku_the_cat"},
    "H03": {"즈세": "drawingfffiesta"},
    "H05": {"아랑": "Arangfurry"},
    "I02": {"캄보": "ArtistJanjin192"},
    "I05": {"룡태": "YS_MANTIS"},
    "I08": {"호야": "hoya__s", "룡태": "YS_MANTIS", "감토": "Gamto_Artwork"},
    "I09": {"작은별": "ONLY_LOVETHEME"},
    "I10": {"구들": "gudlmok99", "리코더방문판매원": "hufy926_2"},
    "J01": {"돈돈": "DonDon_Fur"},
    "J03": {"페러": "vpfj423423"},
    "J05": {"엔아찌": "n_ozisan", "암리스": "amliseu"},
    "J07": {"스바루": "its_cape"},
    "K03": {"RANN": "RANN_AC"},
    "K04": {"비화": "onion_y3"},
    "K05": {"HolySpirit": "Spirit_Kimm"},
    "K07": {"죵죵": "jjongjjongmk2"},
    "K08": {"마요벌레": "mayobug_"},
    "K10": {"작은개": "Smoldog_k"},
    "K11": {"PAPAYA": "papayafurry", "Aguila": "aguila_photo"},
    "M02": {"로글로": "rogulo_5554"},
    "M11": {"로그": "macro_sergal"},
}
# 사용자가 직접 준 아이디(2026-12-24). 부스 공용 계정이면 계정이 없는 부스원에 붙임.
HANDLES_USER = {
    "J06": {"과자밀크sy": "Cookie_sy", "하랑": "HarangE_G"},
    "M09": {"레오": "snow_meatball"},
    "G01": {"HEART": "BLACKON000"},
    "G03": {"서방": "Dreamfur_000"},
    "G05": {"그니": "guni1636", "퍼:레이드": "furraid_kr"},
    "G07": {"하볼": "KemoStar_"},
    "H04": {"단양": "FLUFFY_Brand"},
    "H05": {"치에": "Chiech1_E", "Ju_E": "jyuri_8"},
    "A16": {"레비벅스": "Levy_comet"},
    "A13": {"Adoketa": "ADKT0448"},
    "A17": {"하모니아": "hamonia_ppn"},
    "D06": {"Art_gato": "Rlat_Katze"},
    "D10": {"manatails": "manatails"},
    "D12": {"하낌": "HAKKIM_ANI"},
    "E02": {"퍼깍소": "furccaso"},
    "E07": {"그냥케익": "_normalcake", "시야와": "SIYAWA2293"},
    "E08": {"산길": "snwdmt"},
    "E11": {"에우스": "eous_81"},
    "E15": {"플로라(Flora)": "Flobe_doll"},
    "F03": {"묘룽": "my0r00ng"},
    "F04": {"QOONZ": "Qoon90"},
    "F11": {"팅구": "ting9ku"},
    "G06": {"펀즈파누": "funzinnu", "F치킨": "FurryJoa"},
    "I04": {"HiGaTsu Ryu": "HigatsuRyu_0"},
    "I06": {"크림": "mohu_cms"},
    "I07": {"김꾸룩": "ThunderPlatypus"},
    "J02": {"KOKOBALL": "Kokoball2025"},
    "J04": {"퍼렁개": "BlueDog_BL"},
    "J08": {"YUIO": "YUIO58ok"},
    "K12": {"SNACK": "kemoshonen"},
    "M03": {"Tcho": "t__cho"},
    "M05": {"orangetaming": "amorian8811"},
}
# 공식 리스트에 팀장 칸이 비어 있는 부스(카페): 사용자가 준 계정을 보여 주려고 이름을 채움
LEADER_FILL = {"A16": "레비벅스", "A17": "하모니아"}
# 주최 측 부스 신청자 목록(2026-12-24, 사용자 제공)에서 X 아이디가 비어 있던 부스원만 채움.
# 신청자 목록의 이메일 등은 저장소에 넣지 않음. 잠금 계정은 PROTECTED_HS27 에서 링크·사진을 뺌.
HANDLES_CSV = {
    "A14": {"다루쥐": "DRG_vtuber", "포로": "poroporo_08"},
    "B08": {"굗": "_letddo"},
    # B10 이서형 @seo_hyeong_lee: 신청자 목록에 있지만 X에 없는 계정(2026-12-24 확인)이라 뺌
    # C10 차도크 @coldcitysteakx: 신청자 목록에 있지만 X에 없는 계정(2026-12-24 확인)이라 뺌
    "D01": {"타쟈도르": "pj_02012"},
    "D02": {"허니밀크": "honeymilk413", "낙타표": "camelmark3121"},
    "D06": {"Naru": "naru_goya", "P. Gecko72 서코태쉬": "Pepper_Gecko72", "한벌옷": "hanbarot"},
    "D08": {"자귤": "zagyul87"},
    "D09": {"늑범": "neukbeom"},
    "D13": {"커피새": "_CoffeeBird_"},
    "E08": {"꼼쥐": "kom_jis"},
    "E12": {"까악": "Cabinet_animals"},
    "E13": {"KREN": "kren_berry", "라즈베리": "1Raspberry0"},
    "F01": {"비로르": "beeror_SOWA"},
    "F07": {"눈새": "1Il1lI1lIl1lIlI"},
    "F09": {"나비": "naabe_1106"},
    "F12": {"스키로스": "furryskiros", "능비": "noonbi_fur", "백반": "Lamp_sOul"},
    "F13": {"MU": "MUDOSA_3_1"},
    "G01": {"RYU": "RYUDEJVKEIRU"},
    "G08": {"고나": "gona_cat"},
    "G12": {"냥타냥": "nyangtanyang"},
    "G13": {"민시": "Minc_yy", "냐옹이": "nyaongee828", "우뮤": "umu_youmu"},
    "H04": {"앨리스": "bunnythevicious"},
    "H05": {"시아상": "siasang_", "37": "sonoaru_"},
    "H06": {"온": "Onho_ryuuiiso", "천산갑": "sangap_art", "몽복치": "monbak_mola", "누떼": "NuDdee_", "부숭": "Voo_soong"},
    "H07": {"호털": "hoteory_"},
    "I01": {"김사과": "Notapp1e", "바타오": "Bataonity", "꿀룡": "honeydora_", "민트": "softwhitemint", "에인루프": "aynrruf"},
    "I03": {"Yain": "yainsida"},
    "I04": {"ro（にゃんこね)": "kemonono"},
    "I05": {"도지": "gae_chu", "힛붐": "heatboom1", "서비나": "cervina7", "메리웨더": "meriueza", "롤리팝콘": "LollipopconArt", "RTR": "kissXmaker", "소피아": "SophiatheDragon", "헌트리스": "see_is_see2"},
    "J01": {"하소": "HA_jabduck_SO", "앨랠래": "aellaellae5", "몽복치": "monbak_mola"},
    "J02": {"MIN": "Min_furry"},
    "J04": {"소래": "SORAE_tanuki"},
    "J07": {"유파": "Lucky_Pupa"},
    "J08": {"파송": "Pasong__", "나츠": "O3oNatsu"},
    "J09": {"하누보": "hanuvo_SFW"},
    "K01": {"ホキ호끼": "HOKIpong"},
    "K02": {"Takanuri": "takanuri"},
    "K05": {"베오": "beo7657"},
    "K07": {"다비": "DABI_OvO_"},
    "K08": {"KIMDOG": "kimdogART"},
    "M01": {"엔비": "NB_myong"},
    "M03": {"누비": "Nuhbi_"},
    "M04": {"카퍼": "manyu_fursuit"},
    "M11": {"青": "chung0u0", "Rang": "rang294"},
}
# 전에 부스 공용 계정을 붙였던 부스원은 신청자 목록의 개인 계정으로 바꿈
HANDLES_CSV_OVERRIDE = {
    "G01": {"HEART": "bora88809"},
    "G03": {"서방": "go_onRensha"},
    "G06": {"F치킨": "Fchicken0621"},
    "G07": {"하볼": "habol_"},
    "H04": {"단양": "danang1751"},
    "K12": {"SNACK": "furry_sb"},
}
# 공식 부스 리스트에는 없고 신청자 목록에만 있는 부스원 (이름, X 아이디)
MEMBERS_CSV = {
    "E10": [("티미스", None)],
    "F07": [("호이번", "Hoyvern")],
    "F13": [("섯", "St41nn_")],
    "G13": [("목새", "moksae__")],
    "K03": [("Takanuri", "takanuri"), ("BUrnBUCKie", "BUrnBUCKie")],
}
# X 잠금(비공개) 계정: 링크와 프로필 사진을 보이지 않게 함 (사용자 요청 2026-12-24)
PROTECTED_HS27 = {"_letddo", "ha_jabduck_so", "sonoaru_", "st41nn_"}  # FxTwitter user.protected 로 확인(2026-12-24)
for _bid, _names in list(HANDLES_USER.items()) + list(HANDLES_EXTRA.items()) + list(HANDLES_XSEARCH.items()) + list(HANDLES_CSV.items()):
    for _n, _h in _names.items():
        HANDLES.setdefault(_bid, {}).setdefault(_n, _h)
for _bid, _names in HANDLES_CSV_OVERRIDE.items():
    HANDLES.setdefault(_bid, {}).update(_names)


# X 아이디는 대소문자를 가리지 않지만 사이트의 사진 경로(avatars/<아이디>.jpg)는 가림.
# 이미 받아 둔 사진이 대소문자만 다르면(예: Furst Class 때 받은 breadragon.jpg) 그 표기로 맞춤 (2026-12-24)
AVATAR_CASE = {p.stem.lower(): p.stem for p in (ROOT / "avatars").glob("*.jpg")}


def person(bid, name, role):
    name = NAME_FIX.get(name, name).strip()
    handle = HANDLES.get(bid, {}).get(name)
    if handle and handle.lower() in PROTECTED_HS27:
        handle = None
    if handle:
        handle = AVATAR_CASE.get(handle.lower(), handle)
    return {"name": name, "twitter": handle, "role": role}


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
        leader = leader or LEADER_FILL.get(bid, "")
        if leader:
            people.append(person(bid, leader, "leader"))
        for mem in members.split("|"):
            if mem.strip():
                people.append(person(bid, mem, "member"))
        for _n, _h in MEMBERS_CSV.get(bid, []):
            if _h:
                HANDLES.setdefault(bid, {}).setdefault(_n, _h)
            people.append(person(bid, _n, "member"))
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
    used = {(b["id"], m["name"]) for b in booths for m in b["members"] if m["twitter"] or (HANDLES.get(b["id"], {}).get(m["name"]) or "").lower() in PROTECTED_HS27}
    for bid, names in HANDLES.items():
        for nm in names:
            if (bid, nm) not in used:
                print(f"경고: HANDLES 의 {bid} {nm} 이(가) 부스원 이름과 안 맞음")
    ids = [b["id"] for b in booths]
    if len(ids) != len(set(ids)):
        raise SystemExit("부스 번호가 겹침")
    print(f"X 아이디 있는 부스 {sum(1 for b in booths if b['twitter'])}개 / 사람 {len(used)}명")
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
