# 인수인계 문서 — archive-docent

> 이 세션(수집 전용) → **프로젝트 구현 세션(새 에이전트)** 으로의 인수인계.
> 대상 독자: 공공데이터 수집 결과를 받아 **실제 업무자동화 툴(archive-docent)** 을 만드는 새 에이전트.
> 작성 시각: 2026-12-11 13:30 KST

---

## 0. 한 눈에

- 이 세션은 **데이터 수집만** 수행했다. 프로젝트 기능 구현은 아직 시작 전이다.
- 수집 기반은 이미 동작 중이고, **2026-12-11 기준 CivilPolicy 상세는 완료, OpenProposal 상세는 32.5%** 진행 중이다.
- 다음 세션은 **(1) 수집 자동화(cron/외부 배치)를 프로젝트 코드에 연결**하고 **(2) 수집된 SQLite 위에 프로젝트 기능을 구현**하면 된다.
- 수집 기준/명령/스키마/알려진 이슈의 **상세 내용은 저장소의 `README.md`에 이미 정리되어 있다.** 이 문서는 중복하지 않고, 새 세션이 바로 행동할 수 있는 정보·계약·주의사항만 담는다.

---

## 1. 저장소와 핵심 파일

- 작업 경로: `/Users/yulaeun/archive-docent`
- git: 수집기 구현 커밋 `25ba270`까지 존재.
  - ⚠️ **현재 미커밋 변경**: `README.md`, `scripts/collect_data_go_kr.py` (12/11 수정분), `?? .env.example`, `?? data_go_kr_specified_docs/`
  - 다음 세션에서 변경 내용 확인 후 커밋 권장.
- 핵심 파일 (내용은 링크 참조 — 중복 기술 생략):
  - [`scripts/collect_data_go_kr.py`](/Users/yulaeun/archive-docent/scripts/collect_data_go_kr.py) — 수집기 본체 (Python 3.11+, 표준 라이브러리만 사용)
  - [`README.md`](/Users/yulaeun/archive-docent/README.md) — **반드시 먼저 읽을 것.** 수집 제약(쿼터), 수집 과정, window 산정 기준, 명령어, 스키마, 알려진 이슈, 진행 현황
  - `data_go_kr_specified_docs/` — 공공데이터포털 원본 문서/예시 (서비스 키는 `{SERVICE_KEY}`로 마스킹되어 있음)
  - `data/datasets.sqlite3` — 수집 데이터 (gitignore, 약 512MB)
  - `.env` — 서비스 키 (`DATA_GO_KR_SERVICE_KEY`, gitignore). **이 문서/저장소에 키 값을 옮겨 적지 말 것.**

---

## 2. 현재 수집 상태 (2026-12-11 13:27 KST)

| 서비스 | 목록 행 | 상세 행 | 진행률 | 상태 |
|---|---:|---:|---|---|
| CivilPolicy (`civil`) | 19,111 | 19,051 | 99.7% | **사실상 완료** (E03 59건 + 영구오류 1건만 남음) |
| OpenProposal (`proposal`) | 386,910 | 27,533 | 2020년 이후 기준 32.5% | **남은 상세 55,976건 ≈ 6회 실행** |
| DB | — | — | — | 512MB, `run_log` 10회분 |

- OpenProposal 상세 미수집 범위: 2019년 이하 약 28.6만 건 (사용자가 **2020년 이후로 확정**한 상태. 원하면 플래그 제거로 확장 가능)
- 목록 행 결손: 4개 창 / 약 47행 (전체의 0.01%, API count·페이지 불일치)

---

## 3. 수집 계약 (새 세션이 반드시 지켜야 하는 것)

상세 근거는 [`README.md`](/Users/yulaeun/archive-docent/README.md) 2~4절 참조. 요약:

1. **쿼터는 "API 오퍼레이션"별로 별개**: `civil.list` / `civil.item` / `proposal.list` / `proposal.item` 각 10,000건/일. KST 자정 초기화. (실측으로 확인됨. 서비스당 합계 10,000으로 오해하면 안 됨)
2. **수집 범위 확정**: 목록 = 전체 연도(2002~), 상세 = **2020-01-01 이후**.
   → 실행 명령: `python3 scripts/collect_data_go_kr.py run --detail-since 20200101`
3. **window 기준**: 백필은 연 단위 고정 창, 증분은 `min(마지막 성공 실행일−2일, 오늘−30일) ~ 오늘`(KST 날짜 단위). **PK 커서가 아님.** 이유와 상세는 README 3절 "window 구간 산정 기준".
4. **멱등/재개**: 같은 날 여러 번 실행해도 안전(일일 예산 내에서만 수행). 중단 후 재개 가능(모든 커서·대기열이 DB에 저장됨).
5. **동시 실행 금지**: 파일 락이 없다. 수집 프로세스를 2개 이상 동시에 돌리면 쿼터 카운터/SQLite 쓰기가 충돌한다. **프로젝트에서 자동화할 때는 반드시 락(예: `flock`)으로 감쌀 것.**
6. **실행 시간**: 보통 10~25분. 백필 목록 열거가 남아 있는 날은 40~60분. 외부 서비스의 타임아웃을 넉넉히(≥1시간) 잡을 것.
7. **결과 확인 방법** (stdout 파싱보다 권장):
   - 종료 코드 0 = 정상 실행 완료(중단 사유가 있어도 0)
   - `run_log` 테이블의 `summary` JSON에 실행별 성공/중단 사유
   - `python3 scripts/collect_data_go_kr.py status --detail-since 20200101` 로 진행률/잔여 확인
   - `api_usage`(오퍼레이션별 오늘 호출 수), `quota_observation`(서버 헤더 잔여량), `fetch_queue`(상세 대기열), `list_window`(백필 창 상태)

---

## 4. 자동화 연결 가이드 (프로젝트 코드에서 cron/배치로 돌리기)

### 방식 A. OS 스케줄러 (가장 단순, 권장)
- macOS: `launchd` 또는 `cron`. Linux: `cron`/`systemd timer`.
- 실행 예시(경로·시각은 프로젝트에서 결정):
  ```
  40 0 * * * cd /Users/yulaeun/archive-docent && /usr/bin/python3 scripts/collect_data_go_kr.py run --detail-since 20200101 >> data/cron.log 2>&1
  ```
- 전제조건: `.env` 존재, 작업 디렉터리 고정(`cd`), 로그 경로(`data/`) gitignore 유지, Python 3.11+.
- **자정 직후 실행을 권장**(쿼터 리셋 후 전량 사용 가능). 실행 시각이 늦어지면 그날 사용 가능한 쿼터가 줄어들 뿐 데이터 유실은 없음.

### 방식 B. 프로젝트 애플리케이션 내부 스케줄러
- 프로젝트 코드(예: Node/Python 서버)에서 subprocess로 위 명령을 호출.
- 결과 판단은 **종료 코드 + `run_log`/`status`** 로. stdout 텍스트 파싱은 비권장(로그 형식 변경에 취약).
- **반드시 프로세스 락**(파일 락 또는 앱 레벨 단일 실행 보장)을 먼저 구현할 것. 수집기는 락을 제공하지 않음.
- 장시간 실행이므로 앱의 요청 타임아웃과 분리된 배치/워커에서 실행 권장.

### 방식 C. 외부 배치 서비스(클라우드 cron 등)
- `.env`(키)와 SQLite DB(512MB+, 계속 증가)를 함께 옮겨야 하므로 **이전 비용/동기화 복잡도**가 큼.
- 공공데이터포털은 호출 IP 차단 정책(에러 29)이 있으므로 고정 IP/네트워크 확인 필요.
- 로컬 DB와 외부 배치가 동시에 같은 DB를 쓰면 충돌. **외부로 옮길 경우 DB를 단일 소스로 유지**할 것.

### 수집과 프로젝트 런타임의 DB 공존
- SQLite WAL 모드. 수집 중에도 **읽기**는 가능(WAL). 단, 장시간 쓰기 트랜잭션/대량 읽기는 피할 것.
- 프로젝트에서 읽기 전용 커넥션(`mode=ro`) 사용을 권장.

---

## 5. 데이터 모델/개인정보 주의

- 테이블 요약: `civil_list`, `civil_item`, `proposal_list`, `proposal_item`, `fetch_queue`, `list_window`, `api_usage`, `quota_observation`, `run_log`. 상세 컬럼은 README 5절.
- 원문 텍스트는 정제본 컬럼(`question_text`, `answer_text`, `content_text` 등) + `raw_gz`(원본 gzip)로 보관. ID는 API 원본(`faq_no`, `peti_no`)이 PK.
- ⚠️ **개인정보/민감정보**: `proposal_item.peter_name`(신청인명) 등 공개 API에도 개인 식별 정보가 포함된다. UI/외부 API/로그로 노출할 때는 마스킹 정책을 정할 것. 민원·제안 본문에도 개인정보가 포함될 수 있다.
- 향후 **벡터 DB 이관 계획**이 있음(사용자 결정). ID·정제 텍스트 컬럼 기준으로 매핑하면 됨.

---

## 6. 알려진 이슈·한계 (통계/기능 구현 시 참고)

1. **목록 행 결손**: 4개 창/약 47행(0.01%). API의 `resultCount`와 실제 페이지 조회 가능 행수가 창 경계에서 어긋나는 케이스. `--repair`로 재시도 가능하나 대부분 미해결. 연도별 통계는 "수집된 행 기준"과 "API count 기준"이 소수 차이날 수 있음.
2. **상세 not_found 비율**: OpenProposal 목록 행의 약 4~5%는 상세 API가 `E03`(데이터 없음, 비공개/삭제 추정) → 상세 테이블에 없음. 답변률 등 통계에서 분모 주의.
3. **CivilPolicy 1건**은 상세 API가 영구 `HTTP_ERROR(04)`.
4. **live 구간 꼬리 페이지**: 오늘을 포함하는 증분 창은 페이지 경계가 흔들릴 수 있어 수집기가 "부분 수용"으로 처리. 다음 실행의 30일 재스캔이 보완.
5. **문서 버그**: `data_go_kr_specified_docs/OpenProposalService/OpenProposalService2_example.md`의 Request/Response 예시는 CivilPolicy 문서 복붙. 구현은 `..._full_document.md`와 실측 기준.
6. 데이터 유지: 수집 상태(마지막 실행일, 예산, 커서)가 **DB 안에** 있다. DB를 새로 만들거나 옮기면 백필이 처음부터 다시 시작된다(수집기 자체는 무상태 파일 + DB).

---

## 7. 다음 세션에서 할 일 (제안 순서)

1. `README.md` + `scripts/collect_data_go_kr.py`를 먼저 읽고 `status --detail-since 20200101`로 현재 상태 확인.
2. 미커밋 변경(`README.md`, `scripts/collect_data_go_kr.py`) 확인 후 커밋.
3. 수집 자동화 방식 결정(4절) → 락 + 스케줄 + 로그/모니터링 구성. 남은 6회 백필이 자동으로 소진되고, 완료 후에도 증분 수집은 **매일 계속** 필요.
4. 프로젝트 기능(업무자동화 툴) 요구사항 확정 → 수집 데이터 기반 기능 구현.
5. (선택) 2019년 이하 상세 백필 여부 결정: `--detail-since` 제거 시 약 28.6만 건/약 30회 추가 실행.

### 이 세션에서 이미 확정된 결정 (재논의 불필요)
- 대상: 두 서비스 모두, **목록 전체 + 2020년 이후 상세**.
- 저장: SQLite(향후 벡터 DB 이관), `petiNo` 중복 행은 목록에 보존 / 상세는 1회만.
- 서비스 키: `.env`의 `DATA_GO_KR_SERVICE_KEY` (원문/URL-encoded 모두 허용).
- 스케줄 등록은 프로젝트 세션에서 결정(이 세션에서는 등록하지 않음).

---

## 8. Suggested skills (다음 에이전트가 Skill 도구로 호출)

우선순위 순:

1. **`ship-it-mvp`** — "업무자동화 툴"의 요구사항·스코프·수용 기준을 MVP 청사진으로 정리할 때. 프로젝트 착수 첫 단계로 권장.
2. **`grilling`** — 요구사항/범위가 모호하면 결정할 때까지 질문을 반복해 확정. (사용자는 이전 세션에서도 grilling을 선호했음)
3. **`domain-modeling`** — 수집 데이터의 의미(목록/상세, 상태 코드, not_found, 결손)와 프로젝트 용어·CONTEXT.md/ADR 정리.
4. **`ship-it-backend`** — 스케줄러/수집 연동/DB 조회 계층/API 등 백엔드 수직 슬라이스 구현.
5. **`tdd`** — 기능 구현 시 테스트 우선.
6. (UI가 있는 경우) **`make-ui-not-ai`** — 화면을 만들 때 AI 티 제거/제품화.

---

## 9. 이 세션의 변경 이력 (짧게)

- 12/09: API 실측 조사(쿼터 오퍼레이션 분리 발견, 페이지 특성), 수집기 구현, 스모크 테스트, 1일차 적재.
- 12/10: CivilPolicy 상세 완료. 버그 수정(연도 창 중복 생성, live 구간 surplus 수용, 결손 회계).
- 12/11: 최근 30일 재스캔 추가(late-arriving 대응), 증분 꼬리 페이지 부분 수용. 3일차 적재(OpenProposal 상세 27,533건까지).
- 상세한 설계·제약·이슈는 모두 `README.md`에 반영되어 있음.
