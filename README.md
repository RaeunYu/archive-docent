# archive-docent

**archive-docent**는 공공데이터포털(data.go.kr)의 민원정책 질의응답과 국민신문고 공개정책제안 데이터를 활용해, 신규 질문의 확인부터 담당자 할당·AI 추천답변 생성·검색·통계 조회까지 자동화하는 **LLM 기반 업무 자동화 프로젝트**다. 공공데이터포털 OpenAPI로 수집한 실제 데이터를 기반으로 RAG, MCP, 메신저 연동을 단계적으로 구현하며, 업무 자동화 포트폴리오로 활용하는 것을 목표로 한다.

> **현재 상태 안내**
> 현재 레포에 구현되어 있는 것은 공공데이터포털 수집기(`scripts/collect_data_go_kr.py`), API 문서 정리(`data_go_kr_specified_docs/`), 로컬 SQLite 수집 데이터다. 아래에 설명하는 Nest.js 코어, FastMCP, PostgreSQL + pgvector, Jira/보드 연동, AI 추천답변, Telegram 봇, MCP Tool은 **아직 구현 전인 목표 설계**다.

## 1. 프로젝트 한눈에 보기

행정·공공기관의 민원과 정책제안은 매일 새로 등록되지만, 담당자가 이를 일일이 확인하고 분류해 답변을 작성하는 일은 반복적이다. archive-docent는 이 흐름을 다음처럼 자동화하는 것을 목표로 한다.

- 공공데이터포털에서 신규 민원·정책제안을 **증분 동기화**한다.
- 질문과 답변을 저장하고 **벡터화**해 검색·RAG 기반을 만든다.
- 신규 건수를 기준으로 **보드/태스크를 생성하고 담당자에게 할당**한다.
- 담당자가 태스크 코멘트에서 `/답변생성`처럼 요청하면 **AI 추천답변**을 생성한다.
- 쌓인 데이터를 **MCP Tool, Telegram 봇, 메일**을 통해 조회·활용할 수 있게 한다.

## 2. 현재 구현 상태 vs 목표 아키텍처

현재 레포의 자산과 앞으로 구현할 목표 시스템을 구분하면 다음과 같다.

| 구분 | 내용 | 현재 상태 |
|---|---|---|
| 데이터 수집기 | [`scripts/collect_data_go_kr.py`](scripts/collect_data_go_kr.py) — 증분 수집, 목록 백필, 상세 적재, 재개·쿼터 추적 | **구현됨** (Python 3.11+, 표준 라이브러리) |
| API 문서 | [`data_go_kr_specified_docs/`](data_go_kr_specified_docs/) — 서비스별 요청/응답 문서, 공통 오류 코드, 인수인계 문서 | **정리됨** |
| 수집 데이터 | `data/datasets.sqlite3` — 로컬 SQLite에 질문/답변·수집 상태 저장 (`data/`는 gitignore) | **수집·보관 중** (정확한 진행률은 `status` 명령으로 확인) |
| 코어 서버 | 업무 로직, 태스크 생성 오케스트레이션, 코멘트 커맨드 처리 | **목표 (미구현)** — Nest.js |
| 데이터 저장소 | 질문/답변·메타데이터·임베딩 저장 및 벡터 검색 | **목표 (미구현)** — PostgreSQL + pgvector |
| MCP 서버 | 직원용 데스크탑 AI 에이전트에 Tool 제공 | **목표 (미구현)** — FastMCP |
| 태스크 관리 연동 | 보드/태스크 생성, 담당자 할당, 코멘트 커맨드 | **목표 (미구현)** — Jira 무료 플랜 우선, monday.com 등 대안 검토 |
| AI 추천답변 | 유사 질문·답변 기반 RAG 추천답변 생성, 재생성, 마지막 생성본 벡터화 | **목표 (미구현)** |
| 메신저·알림 | Telegram 봇 커맨드, 선택적 메일 알림 | **목표 (미구현)** |

## 3. 데이터 소스와 수집 제약

### 3.1 수집 대상 API

| 서비스 | 설명 | 오퍼레이션 | 주요 데이터 | 서비스 문서 |
|---|---|---|---|---|
| 민원정책 질의응답 (`civil`) | 국민권익위원회 민원정책 질의응답 조회서비스 (`CivilPolicyQnaService`) | `PolicyQnaList` (목록), `PolicyQnaItem` (상세) | `faqNo`, `title`, `qstnCntnCl`, `ansCntnCl`, `ancName`, `deptName`, `lawList`, `subjList` 등 | [`CivilPolicyQnaService_full_document.md`](data_go_kr_specified_docs/CivilPolicyQnaService/CivilPolicyQnaService_full_document.md) |
| 국민신문고 공개정책제안 (`proposal`) | 공개제안조회서비스 (`OpenProposalService`, 호출 경로 `OpenProposalService2`) | `OpenProposalList` (목록), `OpenProposalItem` (상세) | `petiNo`, `title`, `content`, `answerList`, `petiStatus`, `ancName`, `peterName`, `fileList` 등 | [`OpenProposalService2_full_document.md`](data_go_kr_specified_docs/OpenProposalService/OpenProposalService2_full_document.md) |

두 서비스 모두 공공데이터포털 문서상 데이터 갱신 주기는 1일이다.

### 3.2 `data_go_kr_specified_docs/` 구성

| 경로 | 설명 |
|---|---|
| [`data_go_kr_specified_docs/AGENTS.md`](data_go_kr_specified_docs/AGENTS.md) | 공공데이터포털 API 문서 우선순위, 실측·문서 활용 규칙 |
| [`data_go_kr_specified_docs/CivilPolicyQnaService/`](data_go_kr_specified_docs/CivilPolicyQnaService/) | 민원정책 질의응답 API 전체 문서·요청/응답 예시·대용량 원본 응답 JSON |
| [`data_go_kr_specified_docs/OpenProposalService/`](data_go_kr_specified_docs/OpenProposalService/) | 국민신문고 공개정책제안 API 전체 문서·요청/응답 예시 |
| [`data_go_kr_specified_docs/common-error-code.md`](data_go_kr_specified_docs/common-error-code.md) | 공공데이터포털 공통 오류 코드 (`01`, `04`, `22`, `23`, `29`, `30` 등) |
| [`data_go_kr_specified_docs/handoff-archive-docent-20261211.md`](data_go_kr_specified_docs/handoff-archive-docent-20261211.md) | 기존 수집기 구현·운영 인수인계 문서 (수집 계약, 제약, 자동화 시 주의사항) |

> `CivilPolicyQnaList_full_response.json`은 약 4.5MB의 원본 응답 샘플이다. 전체를 메모리로 읽지 말고, 필요하면 앞·뒤 일부만 확인한다.

### 3.3 확인된 API 제약 요약

상세한 실측 기록과 운영상 주의사항은 [인수인계 문서](data_go_kr_specified_docs/handoff-archive-docent-20261211.md)에 둔다. 설계에 직접 영향을 주는 사실만 요약하면 다음과 같다.

- **오퍼레이션별 일일 쿼터**: 공공데이터포털 개발계정 기준 일일 호출 한도는 통상 10,000건이며, 실측상 서비스 합계가 아니라 **API 오퍼레이션(목록/상세)별로 별도** 계산된다. KST 자정에 초기화된다. 수집기는 `civil.list`, `civil.item`, `proposal.list`, `proposal.item` 4개 원장을 따로 관리하고 응답 헤더 `X-RateLimit-Remaining`으로 서버 잔여량을 함께 기록한다.
- **초당 요청 한도**: 문서상 최대 30 TPS다. 수집기는 여유를 두고 서비스당 20 TPS와 제한된 동시 요청 수로 호출한다.
- **날짜 필터 기본값**: 기존 실측·인수인계 기준으로 두 서비스 모두 날짜 필터가 없으면 최근 1년 롤링 윈도우만 반환한다. 수집기는 `regFrom`/`regTo`를 명시해 과거 데이터가 밀려나는 것을 방지한다.
- **OpenProposal 목록 특성**: `recordCountPerPage`를 키워도 페이지당 최대 50행이며, 검색 기간은 최대 1년이다. 깊은 페이지에서는 빈 응답이 관측되어 수집기는 목록 윈도우를 17,500행 이하로 분할해 처리한다.
- **오류 응답**: 공공데이터포털 게이트웨이는 HTTP 200 본문에 오류 봉투(`OpenAPI_ServiceResponse`)를 반환하기도 한다. 수집기는 `22`(일일 초과), `23`(초당 초과) 등 공통 오류 코드를 구분한다. 전체 목록은 [`common-error-code.md`](data_go_kr_specified_docs/common-error-code.md) 참고.
- **상세 데이터 누락 가능성**: 일부 목록 항목은 상세 API에서 `E03`(조회 데이터 없음) 또는 오류를 반환한다. 수집기는 이를 `not_found`/`failed` 등 상태로 남기므로, 통계 해석 시 분모를 주의한다.

## 4. 목표 아키텍처와 구성 요소

아래 구성은 아직 구현 전인 **목표 설계**다. 포트폴리오 범위에서는 무료 또는 저비용 도구를 우선 검토하고, 실제 구현 과정에서 대안을 비교해 조정할 수 있다.

| 구성 요소 | 역할 | 검토 기술·선택지 |
|---|---|---|
| 수집·동기화 | 공공데이터포털 API에서 신규·변경 데이터를 주기적으로 수집 | 현재 Python 수집기 기반, 스케줄러와 프로세스 락 추가 |
| 코어 서버 | 증분 동기화 오케스트레이션, 트리아지, 태스크 생성, 코멘트 커맨드 처리 | **Nest.js** |
| 주 데이터베이스 | 질문·답변·수집 메타데이터·태스크 연결 정보 저장 | **PostgreSQL** (현재 SQLite에서 이관) |
| 벡터 저장·검색 | 질문·답변 및 최신 AI 추천답변 임베딩 저장과 유사도 검색 | **PostgreSQL + pgvector** |
| AI 추천답변 | 과거 질문·답변을 검색해 RAG 기반 추천답변 생성 | LLM 연동, 재생성 지원, 마지막 생성본만 벡터화 |
| MCP 서버 | 직원이 쓰는 데스크탑 AI 에이전트에 도구 제공 | **FastMCP** (ChatGPT, Claude Desktop 등) |
| 태스크 관리 | 신규 민원·제안을 보드/태스크로 만들고 담당자 할당 | **Jira**(무료 우선), 대안: monday.com, Azure DevOps Boards 등 |
| 메신저·알림 | 봇 커맨드로 조회, 신규 할당·답변 생성 알림 | **Telegram 봇**, 메일 알림은 선택 고려 |

```mermaid
flowchart LR
    API["공공데이터포털 API"] --> SYNC["일일 증분 동기화"]
    SYNC --> DB[("PostgreSQL + pgvector")]
    DB --> CORE["Nest.js 코어"]
    DB --> RAG["벡터 검색 · RAG"]
    CORE --> TASK["Jira / monday.com 보드 · 태스크"]
    TASK -->|담당자 /답변생성| CORE
    CORE --> RAG
    RAG --> LLM["AI 추천답변 생성"]
    LLM -->|마지막 생성 1건 벡터 저장| DB
    LLM --> TASK
    DB --> MCP["FastMCP 서버"]
    MCP --> DESKTOP["ChatGPT · Claude Desktop 등"]
    CORE --> TG["Telegram 봇"]
    CORE --> MAIL["메일 알림"]
```

> 현재 수집기는 목표 구성의 PostgreSQL 대신 SQLite에 저장한다. 목표 단계에서 질문·답변 원문과 정제 텍스트를 PostgreSQL + pgvector로 이관하고, 수집기는 계속 원천 데이터 적재를 담당하도록 분리하는 방안을 검토한다.

## 5. 자동화 플로우

목표 자동화 흐름은 다음과 같다. 동기화 시점에는 질문/답변을 저장하고 벡터화하며, 태스크 생성과 추천답변 생성은 그 뒤의 단계에서 이어진다.

1. **증분 동기화**
   - 스케줄러가 정해진 주기로 수집기를 실행한다. 실행 전 프로세스 락을 걸어 동시 실행을 막는다.
   - 마지막 성공 동기화 시점을 기준으로 신규·변경 질문/답변을 가져온다. 현재 수집기는 `meta`에 서비스별 마지막 증분 수집일을 저장하고, 최근 구간을 겹쳐 조회해 누락을 줄인다.
   - 이번 동기화에서 새로 확인된 건수(서비스별·일별)를 계산해 다음 단계의 트리아지 규모를 정한다.

2. **질문/답변 저장 + 벡터화**
   - 질문과 답변 원문, 정제 텍스트, 기관·부서·등록일·상태 같은 메타데이터를 저장한다.
   - 질문과 답변을 임베딩해 벡터 저장소(pgvector)에 함께 저장한다. 이후 RAG와 자연어 검색의 근거가 된다.

3. **보드/태스크 생성·담당자 할당**
   - 일일 신규 건수 규모에 따라 아래 6절의 3단계 전략을 적용한다.
   - Jira 등 태스크 관리 도구에 보드/태스크를 만들고 담당자를 할당한다. 필요하면 초기 추천답변을 함께 생성해 태스크에 첨부할 수 있다.

4. **담당자 코멘트 커맨드**
   - 담당자는 태스크 코멘트(또는 이후 제공할 Telegram 명령)에서 `/답변생성`을 실행한다.
   - 코어 서버는 해당 질문 ID와 요청 컨텍스트를 받아 추천답변 생성 작업을 시작한다.

5. **AI 추천답변 생성**
   - 질문과 유사한 과거 질문/답변, 관련 정책·법령 자료를 벡터 검색해 RAG 컨텍스트를 구성하고 추천답변을 생성한다.
   - 담당자는 같은 질문에 대해 추천답변을 **여러 번 재생성**할 수 있다.
   - **벡터 저장 대상은 질문당 마지막에 생성된 AI 추천답변 1건만 유지한다.** 이전 생성본은 이후 검색의 근거로 사용하지 않는다.
   - 수집된 공식 질문/답변과 달리, AI 추천답변은 사람이 검토·확정하기 전 초안이라는 상태를 명시한다.

6. **MCP · Telegram · 메일 노출**
   - **MCP**: FastMCP 서버가 질문 검색, 추세/통계, 추천답변 생성, 전담부서 목록 조회 Tool을 제공한다. 직원은 ChatGPT, Claude Desktop 등 데스크탑 AI 에이전트에서 MCP Tool을 호출해 조회한다.
   - **Telegram**: `/신문고`, `/민원질의` 커맨드로 같은 Tool을 호출한다.
   - **메일**: 신규 할당, 추천답변 생성 완료 같은 이벤트를 메일로 통지하는 방안을 선택 기능으로 검토한다.

## 6. 트리아지·태스크 생성 전략

동기화 시점에는 질문/답변만 저장하고, 하루 단위 신규 건수를 확인해 태스크 생성 방식을 달리한다. 정확한 임계값은 실제 일일 유입량을 측정한 뒤 확정한다.

| 단계 | 동기화 건수 규모 | 태스크 구성 | 예시 |
|---|---|---|---|
| 1단계 | **적음** | 질문 1건당 티켓 1개 생성 | 질문별 개별 티켓 → 담당자 할당 → 필요 시 추천답변 생성 |
| 2단계 | **많음** | 서비스별 보드(프로젝트)를 만들고, 보드 하위에 질문별 태스크 생성 + 담당자 할당 + 추천답변 생성 | `[민원질의]`, `[신문고]` 보드 아래 질문별 카드 |
| 3단계 | **과하게 많음** | 서비스별 보드 하위에서 전담부서 또는 날짜 범위로 그룹핑한 뒤 태스크 생성 | 교육청/지자체 등 부서별 묶음, 또는 `2026-12-23` 일별 묶음 |

- **도구 선택**: Jira를 우선 예시로 두되, 무료 우선 원칙에서 monday.com, Azure DevOps Boards 등 다른 태스크 관리 도구도 비교 검토한다.
- **중복 방지**: 동기화 재시도나 재개 시 같은 질문으로 태스크가 중복 생성되지 않도록 `faqNo`/`petiNo` 기준 멱등 키를 둔다.
- **담당자 할당**: 초기에는 부서·기관명 기반 규칙으로 시작하고, 이후 담당자별 처리 이력을 활용한 추천 할당을 검토한다.

## 7. MCP Tool 설계 방향

직원이 데스크탑 UI 에이전트(ChatGPT, Claude Desktop 등)에서 archive-docent 데이터를 자연어로 조회할 수 있도록 FastMCP 서버가 Tool을 노출한다. 아래는 목표 설계안이다.

### 7.1 공통 원칙

- **날짜 파라미터 필수**: 데이터 조회·통계·부서 목록 Tool은 모두 `from_date`, `to_date`를 필수로 받는다. 날짜를 생략하거나 전체 기간을 조회하는 호출은 허용하지 않는다.
- **전체기간 검색 금지**: 서버는 날짜 누락 시 명시적 검증 오류를 반환하고, 임의로 전체 기간을 기본값으로 삼지 않는다. 한 호출의 최대 조회 기간도 제한(예: 1년)하고 초과 시 기간 분할을 안내하는 방안을 제안한다.
- **스킬 프롬프트에 명시**: 데스크탑 에이전트용 스킬 프롬프트에 “모든 검색·통계 Tool 호출에는 KST 기준 명시적 날짜 범위가 필수이며 전체기간 검색은 금지한다”는 규칙을 반드시 포함한다.
- **부서 필터 정규화**: 부서명이 불확실하면 먼저 `list_departments`로 기간 내 전담부서 목록을 확인한 뒤 검색·통계에 `department`를 전달한다.
- **응답 투명성**: 결과에 조회 기간, 적용 필터, 수집 기준 시점, 상세 미수집·데이터 없음 가능성 같은 한계를 함께 반환한다.
- **개인정보 보호**: `peterName` 등 신청인 식별 정보는 MCP 응답에서 제외하거나 마스킹한다.

### 7.2 Tool 목록(안)

| Tool | 필수 입력 | 선택 입력 | 동작 | 제약 |
|---|---|---|---|---|
| `search_questions` | `from_date`, `to_date` | `query`, `service` (`civil`/`proposal`), `department`, `top_k` | 지정 기간의 질문·답변을 키워드 + 벡터 하이브리드로 검색해 질문 ID, 제목, 부서, 등록일, 요약을 반환 | 날짜 범위 필수, 전체기간 금지, 최대 조회 기간 제한(권장), 개인정보 마스킹 |
| `get_question_trend` | `from_date`, `to_date` | `service`, `department`, `granularity` (`day`/`week`/`month`) | 지정 기간의 신규 질문 수 추이와 상위 부서·주제를 집계해 반환 | 날짜 범위 필수, 전체기간 금지, 조회 기간·필터를 응답에 명시 |
| `get_question_stats` | `from_date`, `to_date` | `service`, `department`, `group_by` (`department`/`status`/`topic`) | 지정 기간의 건수, 부서별 분포, 답변 상태 등 통계를 반환 | 날짜 범위 필수, 전체기간 금지, 상세 미수집·`not_found` 가능성 표시 |
| `list_departments` | `from_date`, `to_date` | `service`, `query` | 지정 기간에 등장한 전담부서·기관 목록과 건수를 반환해 부서 필터를 정규화 | 날짜 범위 필수, 전체기간 금지. MCP Tool 목록(도구 리스트)에 포함하며, 필요 시 기간 제한 없는 별도 정적 부서 마스터 Tool을 추가하는 방안을 제안 |
| `generate_recommended_answer` | `question_id`, `from_date`, `to_date` | `tone`, `instruction`, `top_k` | 대상 질문과 지정 기간의 유사 질문/답변을 검색해 RAG 기반 추천답변을 생성·반환하고, 해당 질문의 최신 AI 추천답변으로 기록 | 날짜 범위는 RAG 참조 기간으로 필수, 전체기간 검색 금지, 재생성 가능, **마지막 생성본 1건만 벡터 저장**, 공식 답변으로 자동 확정하지 않음 |

### 7.3 사용 시나리오: “이번주 교육청 민원 추세는 어때?”

오늘을 2026-12-23(수, KST)이라고 가정하면 다음과 같이 동작한다.

1. 사용자가 데스크탑 AI 에이전트에 “이번주 교육청 민원 추세는 어때?”라고 질문한다.
2. 스킬 프롬프트에 따라 “이번주”를 KST 기준 명시 날짜로 변환한다. 예: `from_date=2026-12-21`, `to_date=2026-12-23`.
3. 에이전트가 `list_departments(from_date=2026-12-21, to_date=2026-12-23, service="civil", query="교육청")`으로 기간 내 해당 부서명을 확인한다.
4. 확인한 부서명(예: `부산광역시교육청`)을 필터로 `get_question_trend(from_date=2026-12-21, to_date=2026-12-23, service="civil", department="부산광역시교육청", granularity="day")`를 호출한다.
5. 필요하면 같은 날짜 범위로 `search_questions`를 호출해 대표 질문을 찾는다.
6. 에이전트는 조회 기간·부서 필터를 밝히고, 일별 건수 추이와 대표 질문을 요약한다. 날짜가 없거나 범위가 모호하면 전체기간을 조회하지 않고 사용자에게 기간을 확인한다.

### 7.4 스킬 프롬프트 예시 규칙

```text
- search_questions, get_question_trend, get_question_stats, list_departments,
  generate_recommended_answer 호출 시 from_date와 to_date를 반드시 포함한다.
- 전체기간 검색은 금지한다. 사용자가 "전체", "전체기간"을 요청해도 기간을 좁히도록 안내한다.
- "이번 주", "지난달" 같은 상대 날짜는 KST 기준 시작일·종료일로 변환한다.
- 부서명이 모호하면 list_departments로 해당 기간의 부서 목록을 먼저 확인한다.
```

## 8. Telegram 봇 사용 가이드 (목표)

> 아래는 목표 사용자 경험이다. 현재 레포에는 Telegram 봇 코드가 없다.

### 8.1 봇 커맨드

| 커맨드 | 대상 | 예시 | 동작 |
|---|---|---|---|
| `/민원질의` | 민원정책 질의응답 | `/민원질의 이번 주 교육청 민원 추세 알려줘` | 상대 날짜를 KST 명시 날짜로 변환한 뒤 MCP Tool을 호출해 요약 반환 |
| `/신문고` | 국민신문고 공개정책제안 | `/신문고 최근 한 달 교통 분야 제안 찾아줘` | 같은 방식으로 정책제안 검색·통계 조회 |
| `/도움말` | 공통 | `/도움말` | 사용 가능한 커맨드와 날짜 지정 예시 안내 |

날짜가 생략되거나 기간이 너무 넓으면 봇은 전체기간을 조회하지 않고 기간을 되묻는다. `run`·`smoke` 같은 수집 명령은 봇에서 실행하지 않는다.

### 8.2 개인 기기에서 텔레그램을 에이전트처럼 활용하기

1. 개인 기기(스마트폰·데스크탑)에 Telegram을 설치하고 로그인한다.
2. Telegram의 **BotFather**에서 `/newbot`으로 봇을 만들고 발급받은 토큰을 안전한 비밀 저장소나 `.env`에 보관한다. 토큰은 README·로그·커밋에 남기지 않는다.
3. 목표 시스템의 Telegram 어댑터에 토큰과 허용 사용자/채팅 ID를 등록하고 봇을 실행한다(미구현).
4. 봇과 대화를 시작해 `/도움말`로 사용법을 확인하고, 자주 쓰는 봇을 대화 목록 상단에 고정하거나 바로가기를 만든다.
5. `/민원질의`, `/신문고` 뒤에 자연어 질문을 붙여 보낸다. 봇은 내부적으로 MCP Tool을 호출하고, 조회 기간과 결과 요약을 함께 반환한다.
6. 신규 태스크 할당이나 추천답변 생성 완료 알림도 Telegram 또는 메일로 받도록 확장하는 방안을 제안한다.

## 9. 포트폴리오 확장 아이디어

### 9.1 목표 기능으로 정리한 아이디어

- 공공데이터포털 신규 질문에 대한 **담당자 자동 할당**
- 수집된 질문·답변을 근거로 한 **AI 추천답변 생성**과 재생성
- 쌓여 있는 질문·답변 기반의 **간단한 통계 조회**
- 자연어 질의를 통한 **벡터 검색**
- 현재 수집 데이터 구조(목록/상세, 기관·부서, 처리 상태)를 활용한 업무 화면과 API

### 9.2 추가 구성·기능 제안

아래는 구현 전 검토를 제안하는 항목이다. 우선순위는 사용자와 함께 정한다.

- **검색 품질**: 키워드 + 벡터 하이브리드 검색, 부서·기간 메타데이터 필터, 답변에 출처 질문 ID 표시, 추천답변 평가 세트와 피드백(채택/수정) 수집.
- **태스크 도구 비교**: Jira 무료 플랜을 먼저 검토하고, monday.com·Azure DevOps Boards 등은 무료 범위와 운영 편의성을 비교한 뒤 선택.
- **운영 안정성**: 수집 스케줄러 락, 수집 누락·쿼터 소진·지연 반영 모니터링, `status` 기반 운영 대시보드.
- **업무 인사이트**: 유사 질문 클러스터링, 반복 민원·급증 주제 탐지, 미답변 장기화(SLA) 알림, 주간 요약 리포트.
- **보안·거버넌스**: MCP/Telegram 접근 권한, 감사 로그, 신청인명 등 개인정보 마스킹, 비밀키 관리.
- **답변 워크플로**: 태스크 생성 시 자동 초안 생성과 담당자 요청 시 `/답변생성`을 모두 지원하고, 사람이 최종 답변을 확정하는 승인 게이트를 둔다.
- **MCP 활용 확장**: 직원용 스킬 프롬프트 패키지와 날짜 범위 가드레일을 함께 배포해 데스크탑 AI 에이전트에서 일관되게 사용하도록 한다.

## 10. 현재 수집기 사용법

현재 레포에서 실제로 동작하는 부분은 `scripts/collect_data_go_kr.py` 수집기다. Python 3.11 이상과 표준 라이브러리만 사용한다.

### 10.1 환경 변수와 저장 경로

- 서비스 키: `.env`의 `DATA_GO_KR_SERVICE_KEY` (원문과 URL-encoded 형식 모두 허용). `.env.example` 참고. `.env`는 gitignore 대상이다.
- SQLite 경로: 기본값 `data/datasets.sqlite3` (`--db`로 변경 가능). `data/`는 gitignore 대상이므로 DB·로그를 커밋하지 않는다.
- 기타 공통 옵션: `--service {all,civil,proposal}`, `--list-workers`, `--detail-workers`, `--batch-size`, `--no-raw`. 공통 옵션은 서브커맨드보다 앞에 둔다.

### 10.2 명령 예시

```bash
# 1) 수집 현황 확인 (실제 API 호출 없음)
python3 scripts/collect_data_go_kr.py status --detail-since 20200101

# 2) 스모크 테스트 — 실제 data.go.kr API 호출 (사용자 승인 후에만)
python3 scripts/collect_data_go_kr.py smoke --details 50

# 3) 일일 수집 실행 — 실제 data.go.kr API 호출 (사용자 승인 후에만)
python3 scripts/collect_data_go_kr.py run --detail-since 20200101

# 서비스 하나만 지정 (공통 옵션은 서브커맨드 앞에)
python3 scripts/collect_data_go_kr.py --service proposal run --detail-since 20200101
```

> **주의**
> - `smoke`, `run`, `run --repair`는 실제 공공데이터포털 API를 호출한다. [`AGENTS.md`](AGENTS.md)에 따라 **사용자 승인 없이 실행하지 않는다.**
> - `status`는 API를 호출하지 않지만, CLI가 서비스 키 존재를 먼저 확인하므로 키가 비어 있으면 종료한다.
> - 현재 수집기는 별도 프로세스 락을 제공하지 않는다. 동시 실행을 피하고, 자동화할 때는 외부 락(예: `flock`)으로 단일 실행을 보장한다.
> - 상세 API 제약, 실패·누락 처리, 자동 실행 주의사항은 [인수인계 문서](data_go_kr_specified_docs/handoff-archive-docent-20261211.md)를 참고한다.

### 10.3 현재 수집 데이터

SQLite에는 다음 성격의 테이블이 있다. 상세 스키마는 [`scripts/collect_data_go_kr.py`](scripts/collect_data_go_kr.py)와 인수인계 문서를 참고한다.

- `civil_list` / `proposal_list`: 목록 API 행 (연도별 통계·ID 확보)
- `civil_item` / `proposal_item`: 상세 API의 질문·답변 원문, 정제 텍스트, 원본 gzip 등
- `fetch_queue`, `list_window`: 상세 호출 대기열, 목록 백필 윈도우와 재개 커서
- `api_usage`, `quota_observation`: 오퍼레이션별 일일 호출 수와 서버 잔여 쿼터 기록
- `run_log`, `meta`: 실행 요약, 서비스별 마지막 증분 수집일 등

인수인계 문서(2026-12-11) 기준으로 민원정책 질의응답 상세는 사실상 완료, 공개정책제안 상세는 2020년 이후 범위를 중심으로 수집이 진행 중이었다. 최신 진행률·오늘 사용량·남은 대기열은 `status` 명령으로 확인한다.

## 11. 디렉토리 구조

현재 레포 기준 구조는 다음과 같다. `data/`와 `.env`는 로컬 전용이며 gitignore 대상이라 저장소에 포함되지 않는다.

```text
archive-docent/
├── .env.example
├── .github/
│   └── pull_request_template.md
├── .gitignore
├── AGENTS.md
├── LICENSE
├── README.md
├── data/                              # 로컬 SQLite DB·로그 (gitignore)
├── data_go_kr_specified_docs/
│   ├── AGENTS.md
│   ├── common-error-code.md
│   ├── handoff-archive-docent-20261211.md
│   ├── CivilPolicyQnaService/
│   │   ├── CivilPolicyQnaList_full_response.json
│   │   ├── CivilPolicyQnaService_example.md
│   │   └── CivilPolicyQnaService_full_document.md
│   └── OpenProposalService/
│       ├── OpenProposalService2_example.md
│       └── OpenProposalService2_full_document.md
├── docs/
│   └── agents/
│       ├── branch-strategy.md
│       ├── domain.md
│       ├── github-settings.md
│       ├── issue-tracker.md
│       ├── pr-workflow.md
│       ├── quality.md
│       ├── team.md
│       └── triage-labels.md
└── scripts/
    └── collect_data_go_kr.py
```

## 12. 문서 지도

| 문서 | 내용 |
|---|---|
| [`AGENTS.md`](AGENTS.md) | 레포 최상위 개발 워크플로 정책 (PR, 워커, API 호출 제한) |
| [`data_go_kr_specified_docs/AGENTS.md`](data_go_kr_specified_docs/AGENTS.md) | 공공데이터포털 API 문서 우선순위와 제약 |
| [`data_go_kr_specified_docs/handoff-archive-docent-20261211.md`](data_go_kr_specified_docs/handoff-archive-docent-20261211.md) | 현재 수집기 인수인계, 수집 계약·쿼터·자동화 주의사항 |
| [`data_go_kr_specified_docs/common-error-code.md`](data_go_kr_specified_docs/common-error-code.md) | 공공데이터포털 공통 오류 코드 |
| [`data_go_kr_specified_docs/CivilPolicyQnaService/`](data_go_kr_specified_docs/CivilPolicyQnaService/) | 민원정책 질의응답 API 전체 문서·예시·원본 응답 |
| [`data_go_kr_specified_docs/OpenProposalService/`](data_go_kr_specified_docs/OpenProposalService/) | 국민신문고 공개정책제안 API 전체 문서·예시 |
| [`docs/agents/team.md`](docs/agents/team.md) | Orca 오케스트레이터·Codex 워커 역할과 실행 규칙 |
| [`docs/agents/quality.md`](docs/agents/quality.md) | Definition of Done, 검증 원칙, 현재 레포 검증 명령 |
| [`docs/agents/pr-workflow.md`](docs/agents/pr-workflow.md) | PR 초안 승인, 리뷰, 머지 절차 |
| [`docs/agents/branch-strategy.md`](docs/agents/branch-strategy.md) | 브랜치 모델·네이밍·커밋·머지 방식 |
| [`docs/agents/issue-tracker.md`](docs/agents/issue-tracker.md) | GitHub Issues 운용 규칙 |
| [`docs/agents/triage-labels.md`](docs/agents/triage-labels.md) | 트리아지 라벨 문자열과 의미 |
| [`docs/agents/domain.md`](docs/agents/domain.md) | 도메인 용어·ADR 소비 규칙 |
| [`docs/agents/github-settings.md`](docs/agents/github-settings.md) | GitHub 설정 스냅샷·재현 명령 |
| [`scripts/collect_data_go_kr.py`](scripts/collect_data_go_kr.py) | 현재 구현된 공공데이터포털 수집기 |
| [`.github/pull_request_template.md`](.github/pull_request_template.md) | PR 작성 템플릿 |

## 13. 로드맵과 다음 단계

현재 구현에서 목표 시스템까지는 다음 순서를 제안한다. 세부 우선순위·기간·도구 선택은 구현 전 사용자와 확정한다.

| 단계 | 내용 | 상태 |
|---|---|---|
| 0. 현재 | 수집기(`status`/`smoke`/`run`), API 문서, SQLite 수집 데이터 | **구현됨** (상세 수집·검증은 `status`로 확인) |
| 1. 수집 자동화 고도화 | 스케줄러 + 프로세스 락, PostgreSQL + pgvector 스키마 설계·이관, 수집 품질·쿼터 모니터링 | 다음 단계 |
| 2. 코어·태스크 자동화 | Nest.js 코어, 3단계 트리아지·태스크 생성·담당자 할당, `/답변생성` 코멘트 커맨드, 추천답변 RAG·재생성·마지막 생성본 벡터화 | 다음 단계 |
| 3. 노출 채널 | FastMCP Tool과 스킬 프롬프트(날짜 필수 규칙), Telegram 봇, 선택적 메일 알림 | 다음 단계 |
| 4. 확장 | 통계 대시보드, 자연어 벡터검색, 추천답변 평가·피드백, 권한·감사·개인정보 마스킹 | 이후 |

각 단계는 이슈와 PR 단위로 나누어 진행하고, 실제 공공데이터포털 API 호출(`run`, `smoke`, `--repair`)은 사용자 승인 후에만 실행한다.
