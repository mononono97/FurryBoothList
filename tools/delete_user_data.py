"""행사가 끝난 뒤 사용자 데이터를 한꺼번에 지우는 스크립트 (Furst Class, 2026-12-31 예약).

지우는 것
  1. Firestore `users/*` 문서 전체 (메모·방문 상태·예산·쓴 돈·우선순위·선입금·입금자명 등 동기화된 앱 데이터)
  2. Firebase Authentication 사용자 계정 전체 (Google 로그인으로 남은 이름·이메일·사진)
  3. 다른 행사 페이지의 기록 `events/{행사}/users/{uid}` 중 위 2에서 계정이 지워지는 사람의 문서
     (단, KEEP_EVENTS 에 적힌 진행 중인 행사는 제외. 아래 "지우지 않는 것" 참고)
     (하울수프 27 등. 2026-12-15부터 Furst Class 와 다른 문서에 저장함. 계정이 지워지면 UID가 바뀌어
      다시 쓸 수 없는 기록이 되므로 함께 지움. 남기는 계정(운영자·헬스체크)의 문서는 남김)

지우지 않는 것
  - 헬스체크 전용 계정 `healthcheck-bot` (계정·문서 모두. 매시간 다시 만들어지므로 지워도 의미 없음)
  - 운영자 로그인 계정: Firestore 규칙의 `request.auth.uid == "..."`에 적힌 UID를 자동으로 찾아 계정만 남김
    (Google 계정을 지웠다가 다시 로그인하면 UID가 새로 생겨 관리 화면 권한이 끊기기 때문).
    운영자의 users/ 문서(앱 데이터)는 다른 사람과 똑같이 지움. 환경 변수 KEEP_UIDS(쉼표 구분)로 더 남길 수 있음.
  - 진행 중인 행사(KEEP_EVENTS, 지금은 하울수프 27)의 기록 `events/{행사}/users/*` 전체와,
    그 기록이 있는 사람의 로그인 계정 (2026-12-24 추가). 하울수프 27 페이지는 로그인할 때
    "2027-01-30 일괄 삭제"라고 안내하고 동의를 받으므로, 12/31에 지우면 행사(2027-01-16) 전에 기록이 사라짐.
    이 계정들의 Furst Class 기록(users/{uid} 문서)은 다른 사람과 똑같이 지움.
  - boothPosts/* (상품 글 반영·선입금 정보 같은 운영 데이터), 기기에 남은 localStorage

안전장치
  - 기본은 dry-run: 건수만 세고 아무것도 지우지 않음.
  - 실제 삭제(--delete)는 한국 시간 오늘이 DELETE_DATE ~ DELETE_DATE+6일일 때만 진행.
  - 수동 실행은 --confirm 에 CONFIRM_TEXT 를 정확히 넣어야 진행.
  - 한 번 끝나면 boothPosts/dataDeletion 에 완료 기록을 남기고, 예약 실행(--scheduled)은 기록이 있으면 건너뜀
    (다음 행사 사용자를 실수로 지우지 않도록).
  - 로그에는 건수만 남기고 이름·이메일·UID 전체는 찍지 않음(Actions 로그가 공개될 수 있음).

필요한 비밀값: FIREBASE_SA_KEY (헬스체크와 같은 서비스 계정 키. Firebase Admin SDK 서비스 계정이면 권한 충분)

사용:
  python tools/delete_user_data.py                       # dry-run (건수만)
  python tools/delete_user_data.py --delete --scheduled  # 예약 실행 (날짜·완료 기록 확인 후 삭제)
  python tools/delete_user_data.py --delete --confirm "삭제 2026-12-31"   # 수동 실행
  python tools/delete_user_data.py --round howlsoup27 ...                # 하울수프 27 차례(2027-01-30, 확인 문구 "삭제 2027-01-30")
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

PROJECT_ID = "boothlist-4589c"
DELETE_DATE = "2026-12-31"                 # index.html 의 DATA_DELETE_DATE 와 맞출 것
CONFIRM_TEXT = f"삭제 {DELETE_DATE}"
WINDOW_DAYS = 7                            # 예약이 밀려도 이 기간 안에서만 삭제
TEST_UID = "healthcheck-bot"
KEEP_EVENTS = {"howlsoup27"}               # 아직 진행 중인 행사: 이 행사 기록과 그 계정은 지우지 않음(따로 일괄 삭제)
FIRESTORE = f"https://firestore.googleapis.com/v1/projects/{PROJECT_ID}/databases/(default)/documents"
AUTH = f"https://identitytoolkit.googleapis.com/v1/projects/{PROJECT_ID}"
RULES = f"https://firebaserules.googleapis.com/v1/projects/{PROJECT_ID}"
MARKER = f"{FIRESTORE}/boothPosts/dataDeletion"

# 삭제 차례(--round). 2026-12-24 추가: 하울수프 27 기록은 개인정보 처리방침·로그인 안내대로 2027-01-30 에 지움.
#   furstclass(기본): 위 상수 그대로 (2026-12-31, 하울수프 27 기록·계정은 남김)
#   howlsoup27: 2027-01-30, 남기는 행사 없음 = 운영자·헬스체크를 뺀 모든 계정과 users/*, events/*/users/* 문서를 지움.
#               완료 기록은 boothPosts/dataDeletion-howlsoup27 (12/31 기록과 따로)
ROUNDS = {
    "furstclass": {"date": DELETE_DATE, "keep_events": set(KEEP_EVENTS), "marker": "dataDeletion"},
    "howlsoup27": {"date": "2027-01-30", "keep_events": set(), "marker": "dataDeletion-howlsoup27"},
}


def configure(name):
    global DELETE_DATE, CONFIRM_TEXT, KEEP_EVENTS, MARKER
    r = ROUNDS[name]
    DELETE_DATE = r["date"]
    CONFIRM_TEXT = f"삭제 {DELETE_DATE}"
    KEEP_EVENTS = r["keep_events"]
    MARKER = f"{FIRESTORE}/boothPosts/{r['marker']}"
KST = ZoneInfo("Asia/Seoul")


def log(msg=""):
    print(msg, flush=True)


def mask(uid):
    return uid[:4] + "…" if len(uid) > 6 else uid


def session(sa):
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    creds = service_account.Credentials.from_service_account_info(
        sa, scopes=["https://www.googleapis.com/auth/cloud-platform",
                    "https://www.googleapis.com/auth/datastore",
                    "https://www.googleapis.com/auth/firebase"])
    return AuthorizedSession(creds)


def check(r, what):
    if not r.ok:
        raise SystemExit(f"{what} 실패: HTTP {r.status_code} {r.text[:300]}")
    return r.json() if r.content else {}


# ---------------------------------------------------------------- 조회
def list_user_docs(s):
    """users 컬렉션의 문서 이름 전체 (하위 컬렉션만 있는 빈 문서도 포함)."""
    names, token = [], None
    while True:
        params = {"pageSize": 300, "showMissing": "true", "mask.fieldPaths": "__name__"}
        if token:
            params["pageToken"] = token
        d = check(s.get(f"{FIRESTORE}/users", params=params, timeout=30), "Firestore users 목록")
        names += [x["name"] for x in d.get("documents", [])]
        token = d.get("nextPageToken")
        if not token:
            return names


def list_event_user_docs(s):
    """events/{행사}/users/* 문서 이름 전체 (행사 문서 자체는 없어도 됨)."""
    def list_names(path, what):
        names, token = [], None
        while True:
            params = {"pageSize": 300, "showMissing": "true", "mask.fieldPaths": "__name__"}
            if token:
                params["pageToken"] = token
            r = s.get(f"{FIRESTORE}/{path}", params=params, timeout=30)
            if r.status_code == 404:
                return names
            d = check(r, what)
            names += [x["name"] for x in d.get("documents", [])]
            token = d.get("nextPageToken")
            if not token:
                return names

    names = []
    for ev in list_names("events", "Firestore events 목록"):
        ev_id = ev.rsplit("/", 1)[-1]
        names += list_names(f"events/{ev_id}/users", f"Firestore events/{ev_id}/users 목록")
    return names


def event_of(name):
    """.../documents/events/{행사}/users/{uid} 에서 행사 id."""
    parts = name.split("/")
    return parts[-3] if len(parts) >= 3 else ""


def list_auth_users(s):
    users, token = [], None
    while True:
        params = {"maxResults": 1000}
        if token:
            params["nextPageToken"] = token
        d = check(s.get(f"{AUTH}/accounts:batchGet", params=params, timeout=30), "로그인 계정 목록")
        users += d.get("users", [])
        token = d.get("nextPageToken")
        if not token or not d.get("users"):
            return users


def admin_uids_from_rules(s):
    """지금 적용 중인 Firestore 규칙에서 `request.auth.uid == "..."` UID를 찾음 (관리 화면 운영자)."""
    try:
        rel = check(s.get(f"{RULES}/releases/cloud.firestore", timeout=20), "규칙 조회")
        rs = check(s.get(f"https://firebaserules.googleapis.com/v1/{rel['rulesetName']}", timeout=20), "규칙 내용")
        src = "\n".join(f.get("content", "") for f in rs.get("source", {}).get("files", []))
    except SystemExit as e:
        log(f"  ! 운영자 UID 자동 확인 못 함 ({e}). KEEP_UIDS 로 직접 넣지 않으면 운영자 계정도 지워집니다.")
        return set(), False
    return set(re.findall(r'request\.auth\.uid\s*==\s*["\']([^"\']+)["\']', src)), True


def read_marker(s):
    r = s.get(MARKER, timeout=20)
    if r.status_code == 404:
        return None
    d = check(r, "완료 기록 조회")
    return d.get("fields", {}).get("doneAt", {}).get("timestampValue")


# ---------------------------------------------------------------- 삭제
def delete_docs(s, names):
    done = 0
    for i in range(0, len(names), 400):
        chunk = names[i:i + 400]
        check(s.post(f"{FIRESTORE}:commit",
                     json={"writes": [{"delete": n} for n in chunk]}, timeout=60), "Firestore 삭제")
        done += len(chunk)
        log(f"  Firestore 문서 {done}/{len(names)} 삭제")
    return done


def delete_auth(s, uids):
    done, errors = 0, 0
    for i in range(0, len(uids), 1000):
        chunk = uids[i:i + 1000]
        d = check(s.post(f"{AUTH}/accounts:batchDelete", json={"localIds": chunk, "force": True}, timeout=60),
                  "로그인 계정 삭제")
        err = len(d.get("errors", []))
        errors += err
        done += len(chunk) - err
        log(f"  로그인 계정 {done}/{len(uids)} 삭제" + (f" (실패 {errors})" if errors else ""))
    return done, errors


def write_marker(s, n_docs, n_auth, kept):
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    body = {"fields": {
        "doneAt": {"timestampValue": now},
        "deleteDate": {"stringValue": DELETE_DATE},
        "deletedDocs": {"integerValue": str(n_docs)},
        "deletedAccounts": {"integerValue": str(n_auth)},
        "keptAccounts": {"integerValue": str(kept)},
    }}
    check(s.patch(MARKER, json=body, timeout=20), "완료 기록 저장")


# ---------------------------------------------------------------- 실행
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--delete", action="store_true", help="실제로 삭제 (없으면 dry-run)")
    ap.add_argument("--scheduled", action="store_true", help="예약 실행: 완료 기록이 있으면 건너뜀")
    ap.add_argument("--confirm", default="", help="수동 삭제 확인 문구: 삭제 <삭제일>")
    ap.add_argument("--round", choices=sorted(ROUNDS), default="furstclass", help="삭제 차례 (기본 furstclass = 2026-12-31)")
    args = ap.parse_args()
    configure(args.round)

    raw = os.environ.get("FIREBASE_SA_KEY", "").strip()
    if not raw:
        raise SystemExit("비밀값 FIREBASE_SA_KEY 가 없습니다.")
    sa = json.loads(raw)
    s = session(sa)

    today = dt.datetime.now(KST).date()
    start = dt.date.fromisoformat(DELETE_DATE)
    in_window = start <= today < start + dt.timedelta(days=WINDOW_DAYS)
    log(f"삭제 차례: {args.round} / 오늘(한국 시간): {today} / 예약 삭제일: {DELETE_DATE} / 모드: {'삭제' if args.delete else 'dry-run(건수만)'}")

    marker = read_marker(s)
    if marker:
        log(f"완료 기록 있음: {marker} (boothPosts/dataDeletion)")

    keep = {TEST_UID}
    admins, ok = admin_uids_from_rules(s)
    keep |= admins
    keep |= {u.strip() for u in os.environ.get("KEEP_UIDS", "").split(",") if u.strip()}

    docs = list_user_docs(s)
    docs_del = [n for n in docs if n.rsplit("/", 1)[-1] != TEST_UID]
    users = list_auth_users(s)
    auth_del = [u["localId"] for u in users if u["localId"] not in keep]
    kept = [u["localId"] for u in users if u["localId"] in keep]
    ev_docs = list_event_user_docs(s)
    ev_kept_uids = {n.rsplit("/", 1)[-1] for n in ev_docs if event_of(n) in KEEP_EVENTS}
    auth_del = [u for u in auth_del if u not in ev_kept_uids]
    kept_ev = [u["localId"] for u in users if u["localId"] in ev_kept_uids and u["localId"] not in keep]
    ev_del = [n for n in ev_docs if event_of(n) not in KEEP_EVENTS and n.rsplit("/", 1)[-1] not in keep]

    log("")
    log("== 삭제 전 건수 ==")
    log(f"Firestore users/ 문서: 전체 {len(docs)}개 → 삭제 대상 {len(docs_del)}개 (헬스체크 문서 {len(docs) - len(docs_del)}개 남김)")
    log(f"다른 행사 events/*/users/ 문서: 전체 {len(ev_docs)}개 → 삭제 대상 {len(ev_del)}개 (남기는 계정의 문서 {len(ev_docs) - len(ev_del)}개 남김)")
    log(f"로그인 계정: 전체 {len(users)}개 → 삭제 대상 {len(auth_del)}개, 남김 {len(kept) + len(kept_ev)}개"
        f" (운영·헬스체크 {len(kept)}개, 진행 중인 행사 {', '.join(sorted(KEEP_EVENTS))} 기록이 있는 계정 {len(kept_ev)}개)")
    if ok:
        log(f"  운영자 UID(규칙에서 찾음): {len(admins)}개 " + ", ".join(mask(u) for u in sorted(admins)))
    for u in kept:
        log(f"  남기는 계정: {mask(u)}" + (" (헬스체크)" if u == TEST_UID else " (운영자/KEEP_UIDS)"))

    if not args.delete:
        log("\ndry-run 이라 아무것도 지우지 않았습니다.")
        return

    if not in_window:
        raise SystemExit(f"\n삭제 중단: 오늘({today})은 삭제 기간({DELETE_DATE}부터 {WINDOW_DAYS}일) 이 아닙니다.")
    if args.scheduled:
        if marker:
            log("\n이미 삭제를 마쳐서 예약 실행은 건너뜁니다.")
            return
    elif args.confirm.strip() != CONFIRM_TEXT:
        raise SystemExit(f"\n삭제 중단: 확인 문구가 다릅니다. \"{CONFIRM_TEXT}\" 를 정확히 입력하세요.")

    log("\n== 삭제 시작 ==")
    n_docs = delete_docs(s, docs_del + ev_del)
    n_auth, errors = delete_auth(s, auth_del)
    write_marker(s, n_docs, n_auth, len(kept) + len(kept_ev))

    left_docs = [n for n in list_user_docs(s) if n.rsplit("/", 1)[-1] != TEST_UID]
    left_docs += [n for n in list_event_user_docs(s) if event_of(n) not in KEEP_EVENTS and n.rsplit("/", 1)[-1] not in keep]
    left_auth = [u for u in list_auth_users(s) if u["localId"] not in keep and u["localId"] not in ev_kept_uids]
    log("\n== 결과 ==")
    log(f"지운 Firestore 문서 {n_docs}개, 지운 로그인 계정 {n_auth}개, 남긴 계정 {len(kept) + len(kept_ev)}개")
    log(f"삭제 후 남은 대상: 문서 {len(left_docs)}개, 계정 {len(left_auth)}개 (그 사이 새로 로그인한 사람이 있으면 0이 아닐 수 있음)")
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
