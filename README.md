# archive-docent — 공공데이터포털 수집기

공공데이터포털(data.go.kr) 오픈API에서 **주기적으로 갱신되는 실제 데이터**를 수집해 로컬 SQLite에 적재하는 도구입니다.
토이 프로젝트에서 더미데이터 대신 쓸 수 있는 실데이터 코퍼스를 만드는 것이 목적입니다.

- 수집기: [`scripts/collect_data_go_kr.py`](scripts/collect_data_go_kr.py) (Python 3.11+, 표준 라이브러리만 사용)
- 저장소: `data/datasets.sqlite3` (gitignore 처리)
- 인증키: `.env`의 `DATA_GO_KR_SERVICE_KEY` (원문/URL-encoded 둘 다 허용)

## 1. 수집 대상

| 서비스 | 문서 | 목록 API | 상세 API | 서비스 데이터 |
|---|---|---|---|---|
| 민원정책질의응답 (`civil`) | `data_go_kr_specified_docs/CivilPolicyQnaService` | `PolicyQnaList` | `PolicyQnaItem` (`faqNo` + `dutySctnNm`) | 2024~2026년, 19,092행 |
| 공개제안 (`proposal`) | `data_go_kr_specified_docs/OpenProposalService` | `OpenProposalList` | `OpenProposalItem` (`petiNo`) | 2002~2026년, 386,618행 (고유 제안 약 37만건) |

## 2. 실측으로 확인한 제약 (설계 근거)

> **가장 중요한 사실:** 공공데이터포털은 일일 트래픽을 **"API 오퍼레이션"별로 따로** 센다.
> 서비스당 10,000건이 아니라, **목록 API 10,000건 + 상세 API 10,000건**이 별도로 주어진다.
> (실측 확인: 같은 날 `OpenProposal` 목록 잔여 2,047 / 상세 잔여 7,846 동시 관측 가능)

| 항목 | 실측 결과 | 설계 반영 |
|---|---|---|
| 일일 쿼터 | **API 오퍼레이션(목록/상세)별 10,000건**, 자정(KST) 초기화. 응답 헤더 `X-RateLimit-Remaining`으로 확인 | 4개 카운터(서비스×목록/상세)를 각각 추적, 오퍼레이션별 목표 9,700건 + 헤더 기반 안전여유 |
| 초당 한도 | 문서상 최대 30 TPS | 서비스당 20 TPS 토큰버킷, 목록 12 / 상세 6 동시 요청 |
| 기본 조회 범위 | 두 서비스 모두 날짜 필터가 없으면 **최근 1년 롤링 윈도우**만 반환 | `regFrom`/`regTo`를 명시해 고정 윈도우로 수집(밀려나는 데이터 방지) |
| OpenProposal 목록 | `recordCountPerPage`를 키워도 **최대 50행**. 날짜 필터가 있으면 페이지네이션 정상. 매우 깊은 페이지(약 2.3만 행 부근)는 빈 응답 | 윈도우당 17,500행 이하로 제한하고 초과분은 **윈도우 절반 분할** 재귀 처리 |
| OpenProposal 목록 행 | 같은 `petiNo`가 담당기관별로 중복 노출(샘플 83행 중 69개 고유) | 목록 행은 `(peti_no, anc_name)` 기준 보존, **상세는 `petiNo`당 1회만** 호출 |
| 페이지 응답 | 간헐적으로 `S00 + 빈 resultList`가 오며 창당 2~50행이 누락될 수 있음 | **페이지 행수 검증 + 3회 재시도**, 실패한 창은 다음 실행에서 재시도 |
| 목록 count 불일치 | 창 경계에서 `resultCount`와 실제 페이지 조회 가능 행수가 몇 행 어긋남(예: 연도 창 11,852 vs 11,850) | 결손을 기록하고 재시도(최대 3회) 후 수용. 목록 행 기준 0.05% 미만 |
| 상세 API 속도 | 최근/과거 모두 ~0.15초 | 병렬 6 + 20 TPS 제한 |
| 과거 목록 API 속도 | 오래된 연도는 장당 2~6초 (캐시 없음) | 12 동시 요청으로 약 0.4초/페이지 처리량 |

## 3. 수집 과정 (핵심)

실행 한 번은 다음 순서로 진행되며, **어디서 중단돼도 다음 실행에서 이어집니다.**

```
① 증분 목록  ─ 마지막 실행일 -2일 ~ 오늘 구간만 재조회 (최대 1주 공백 가정)
                └ 신규 행은 목록 테이블 저장 + 상세 대기열 등록
                └ 이미 받아둔 제안의 처리상태가 바뀌었으면(예: 심사→답변완료) 대기열 재등록
② 재확인     ─ OpenProposal 중 아직 답변 전 상태이고 7일 이상 지난 최근 1년 항목을
                하루 200건까지 대기열에 재등록 (답변이 나중에 붙는 구조 대응)
③ 백필 목록  ─ 과거 전체 이력을 연도 윈도우로 나눠 "새것부터" 열거 (목록 API 쿼터 사용)
                └ OpenProposal은 50행씩 페이지네이션, 큰 윈도우는 자동 분할
                └ 결과: 목록 테이블 + 상세 대기열 (상세는 아직 안 받음)
④ 상세 적재  ─ 남은 상세 API 쿼터 전부를 대기열 소진에 사용. **등록일 최신순**
                └ 성공: 상세 테이블 저장 / E03: not_found / 일시오류: 다음 실행 재시도(3회까지)
```

이 구조 덕분에:

- **목록 열거는 1회 실행으로 전체 이력이 끝납니다.** 이후 연도별 통계·검색은 상세 적재를 기다리지 않고 바로 가능합니다.
- 상세 적재는 상세 API 쿼터(하루 10,000건)만큼만 하므로, 전체 이력이 끝나기 전에도 **최신 연도 데이터부터** 쓸 수 있습니다.
- 마지막 실행 후 **최대 7일 공백**까지는 자동으로 메꿉니다(2일 겹쳐 조회 후 중복은 PK로 무시).

### 오퍼레이션별 예산 배분 (기본값)

| API | 하루 예산 | 용도 |
|---|---|---|
| 목록 API | 9,700 | 증분 목록 + 백필 목록 열거(남은 윈도우가 있을 때만, 90%까지) |
| 상세 API | 9,700 | 상세 적재 (증분 신규 → 최신순 백필) |

## 4. 사용법

```bash
# 1) 수집 현황 확인 (API 호출 없음)
python3 scripts/collect_data_go_kr.py status --detail-since 20200101

# 2) 스모크 테스트: 최근 구간만 소량 적재 (오퍼레이션당 약 120콜)
python3 scripts/collect_data_go_kr.py smoke --details 50

# 3) 일일 수집 실행 (권장 기본 명령)
python3 scripts/collect_data_go_kr.py run --detail-since 20200101

# 서비스 하나만 / 예산·동시성 조절
python3 scripts/collect_data_go_kr.py --service proposal run --detail-since 20200101
python3 scripts/collect_data_go_kr.py --service civil --list-workers 8 run

# 목록 행수 결손 윈도우를 강제로 재수집
python3 scripts/collect_data_go_kr.py run --repair --detail-since 20200101
```

> `--service`, `--list-workers`, `--detail-workers`, `--no-raw` 등 공통 옵션은
> **서브커맨드보다 앞에** 써야 합니다. (`... [공통옵션] run [run옵션]`)

### 자동 실행 (선택)

매일 자정 이후 한 번씩 돌리면 됩니다. cron 예시(저장소 경로에 맞게 수정):

```cron
40 0 * * * cd /Users/yulaeun/archive-docent && /usr/bin/python3 scripts/collect_data_go_kr.py run --detail-since 20200101 >> data/cron.log 2>&1
```

## 5. 데이터 모델

| 테이블 | 설명 |
|---|---|
| `civil_list` / `proposal_list` | 목록 API 응답 행 (연도별 통계용). `proposal_list`는 기관별 중복 행 보존 |
| `civil_item` / `proposal_item` | 상세 API 응답. 원문 텍스트(`question_text`, `answer_text`, `content_text` 등) + HTML 정제본 + `raw_gz`(원본 gzip) |
| `fetch_queue` | 상세 호출 대기열. `state`: pending / done / not_found / deferred / failed |
| `list_window` | 백필 목록 열거 윈도우와 진행 커서(pages_done), 재시도 횟수 |
| `api_usage` | 서비스·오퍼레이션·날짜별 API 호출 수 (재시작해도 당일 사용량 유지) |
| `quota_observation` | 응답 헤더의 서버 잔여 쿼터 기록 (오퍼레이션별) |
| `run_log` | 실행별 요약 |

추후 벡터 DB로 이관할 때를 대비해 **ID(`faq_no`/`peti_no`)는 API 원본 값을 그대로 PK**로 쓰고,
본문 텍스트는 정제본 컬럼에 담아 둡니다(`raw_gz`는 재처리/검증용).

## 6. 규모와 예상 일정

| 대상 | 건수 | 예상 |
|---|---|---|
| 목록 전체 (양 서비스 2002~2026) | 405,710행 | **1회 실행으로 완료** (현재 완료) |
| CivilPolicy 상세 (2024~2026) | 19,092건 | 2회 실행 (1회 완료, 1회 남음) |
| OpenProposal 상세 (2020~2026) | 약 84,600건 | 약 9회 실행 (1회 완료, 약 8회 남음) |
| OpenProposal 상세 (2002~2019, 선택) | 약 285,700건 | 추가 약 30회 (현재 범위에서 제외) |

`--detail-since`로 상세 범위를 조절할 수 있습니다. 목록은 항상 전체 연도를 수집하므로 연도별 통계는 즉시 가능합니다.

## 7. 진행 현황 (2026-12-09 기준, 1일차 완료)

| 서비스 | 목록 행 | 상세 행 | 상세 진행률 | 오늘 소모한 쿼터(목록/상세) |
|---|---|---|---|---|
| CivilPolicy | 19,092 | 9,882 | 51.8% | 39 / 9,946 |
| OpenProposal | 386,618 | 9,515 | 2.5% (최신 연도 우선) | 9,140 / 9,946 |

- OpenProposal 2020년 이후 남은 상세: **75,070건** (약 8회 실행)
- CivilPolicy 남은 상세: **9,167건** (1회 실행)
- DB 크기: 약 304MB

## 8. 알려진 API 특이사항

1. `OpenProposalService/OpenProposalService2_example.md`의 Request/Response 예시는
   **CivilPolicy 문서를 복붙한 것**입니다(URL·필드가 CivilPolicy). 4~6번 항목(50행 캡 설명)은
   OpenProposal 내용이 맞아, 구현은 `OpenProposalService2_full_document.md`와 실측을 기준으로 했습니다.
2. 일부 CivilPolicy 항목은 상세 API가 **지속적으로 `HTTP_ERROR`(코드 04)** 를 반환합니다
   (예: `faqNo=6917797`). 목록에는 존재하지만 상세를 받을 수 없어 3회 시도 후 `failed`로 남깁니다.
3. OpenProposal 상세는 목록 행의 약 **4%가 `E03`(데이터 없음)** 입니다(비공개/삭제 추정). `not_found`로 기록합니다.
4. 목록 API는 간헐적으로 빈 페이지를 반환합니다. 수집기는 페이지 행수를 검증해 재시도하며,
   끝까지 복구되지 않은 창(현재 6개, 약 157행)은 `list_window`에 기록해 다음 실행에서 재시도합니다.
5. `data.go.kr` 게이트웨이는 HTTP 응답 본문에 `{"OpenAPI_ServiceResponse": {...}}` 오류 봉투를
   HTTP 200으로 돌려주기도 합니다. 수집기는 이를 파싱해 22(일일 초과)·23(초당 초과) 등을 구분합니다.
6. 서비스 키가 문서(.md)에 평문으로 적혀 있던 것을 `{SERVICE_KEY}`로 마스킹하고 `.env`로 옮겼습니다.
   `.env`는 gitignore 대상입니다.

## 9. 디렉토리

```
archive-docent/
├── data/                       # SQLite DB, 실행 로그 (gitignore)
├── data_go_kr_specified_docs/  # 공공데이터포털 공개 문서/예시 (원본)
├── scripts/
│   └── collect_data_go_kr.py   # 수집기 본체
├── .env                        # 서비스 키 (gitignore)
├── .env.example
└── README.md
```
