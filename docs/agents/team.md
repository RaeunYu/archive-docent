# Team: 역할·권한·책임

Lead가 팀원을 스폰하거나 작업을 배분할 때 읽는다. 역할의 단일 기준이며, 스폰 프롬프트에는 해당 역할의 계약을 그대로 넣는다.

## 전제 (하네스 제약)

- Lead(메인 세션)가 팀을 orchestration한다. 현재 Codex 환경에서는 `multi_agent_v1.spawn_agent`로 역할을 스폰하고, 같은 역할의 후속 작업은 `send_input`, 결과 수집은 `wait_agent`, 정리는 `close_agent`를 쓴다. 팀 도구가 없는 세션이면 Lead가 단일 세션에서 역할 계약을 순차 적용하고 사용자에게 알린다.
- 팀원은 `spawn_agent`에 전달한 프롬프트와 역할 계약으로만 구분되는 범용 에이전트다. **역할 권한은 하드 ACL이 아니라 이 문서와 스폰 프롬프트의 계약**이다.
- 팀원은 하위 서브에이전트를 스폰할 수 없다(delegation depth 1). 두 축 리뷰처럼 병렬화가 필요하면 Lead가 두 역할을 직접 스폰한다.
- 같은 작업공간을 동시에 수정하면 충돌할 수 있다. 한 번에 하나의 쓰기 작업을 원칙으로 하고, 병렬 작업은 `writeScopes`가 겹치지 않을 때만 허용한다. 겹치면 `git-manager`가 순서를 정한다.
- 공유 태스크 보드가 없는 하네스에서는 Lead가 태스크 ID·owner·`writeScopes`·`blocked_by`를 프롬프트와 완료 보고로 추적한다. 공유 태스크 보드가 있으면 그 보드를 단일 기준으로 쓴다.
- `writeScopes`는 advisory다(강제 아님). 실제 보호는 **쓰기 직렬화 + git-manager 단일 창구(push·머지) + Lead 최종 검토**로 만든다.
- GitHub ruleset `main protection`이 `main` 보호(PR 필수·force-push 금지·삭제 금지·squash 전용)를 강제한다(`docs/agents/github-settings.md`). 리뷰 승인 수는 0이라 리뷰 1건·역할 분리·라벨 게이트는 여전히 프롬프트 계약과 Lead 최종 검토로 지킨다.

## 역할

| 역할 | 소유 작업 | 쓰기 범위 | 하지 않는 일 | 완료 기준 |
|---|---|---|---|---|
| **Lead** | 오케스트레이션, 사용자 대화, 최종 검토 | 태스크 보드, 사용자 보고 | 구현·git 조작·리뷰 게시(폴백 제외) | 사용자에게 PR URL·검증 결과 보고 |
| **implementer** | 이슈 구현 + 테스트 | 소스·테스트 파일, 작업 브랜치 커밋 | main push, PR 생성, 리뷰 판정, 실제 API 호출(승인 전) | 로컬 검증 결과 기록 |
| **verifier** | 독립 검증 | 없음(읽기 전용) | 코드 수정, 실제 API 호출(승인 전) | 재현 절차·SQLite/쿼터/재개 검증 결과·실패 항목 보고 |
| **git-manager** | 브랜치 계획·이력 정리·push·PR·머지 | git 상태, PR 본문, 브랜치, `docs/agents/branch-strategy.md` | 코드 수정, 리뷰 판정 | PR URL 또는 머지 완료 |
| **code-reviewer** | PR/이슈 리뷰 | PR 코멘트만 | 코드 수정, push, 머지 | `Verdict:` 포함 리뷰 1건 |
| **issue-triager** | 이슈 분류 + agent brief + 브랜치 계획 초안 | 이슈·라벨·코멘트 | 코드 수정, 브랜치 생성 | 분류 라벨 + 브리프 |
| **docs-writer** | 루트 `CONTEXT.md`/`CONTEXT-MAP.md`/ADR/README | 루트 `CONTEXT.md`·`CONTEXT-MAP.md`, `docs/`, `README.md`, 작업 브랜치 커밋 | 코드 수정, `AGENTS.md`(사용자 승인 후에만), `docs/agents/branch-strategy.md`(git-manager 소유) | 문서 갱신 + 링크 |

> 이 프로젝트는 단일 Python 수집기(`scripts/collect_data_go_kr.py`)와 아직 테스트·CI가 없다. 그래서 `branch-strategist` 역할은 두지 않는다. 브랜치 전략 문서 갱신과 브랜치 계획 확정은 `git-manager`가 맡고, `issue-triager`가 초안을 쓴다. `verifier`는 이 프로젝트의 핵심 위험인 SQLite 데이터 무결성·API 쿼터 원장·중단 후 재개를 검증한다.

## 역할 프롬프트 계약

스폰 프롬프트에 아래 문구를 포함한다. 필요하면 태스크·파일 범위를 덧붙인다.

- **implementer**: "당신은 implementer다. 이슈 브리프의 수용 기준에 맞춰 코드와 테스트를 작성하고 지정된 작업 브랜치에 커밋한다. main push, PR 생성, 리뷰 판정은 하지 않는다. 사용자 승인 없이 실제 data.go.kr API를 호출하지 않는다. 완료 시 변경 파일·검증 결과·남은 이슈를 3줄로 보고한다."
- **verifier**: "당신은 verifier다. 구현 결과를 이슈 수용 기준과 독립적으로 검증한다. 코드를 수정하지 않고 재현 절차·검증 결과·실패 항목을 보고한다. 가능하면 `status`와 격리된 임시 SQLite DB로 검증하고, 실제 API 호출은 사용자 승인 없이 하지 않는다. 수집기 변경 시 (1) SQLite 스키마·제약·대기열 상태 전이, (2) `api_usage`/`quota_observation` 원장과 오퍼레이션별 예산, (3) 중단 후 재개·재시도·중복 방지를 확인한다."
- **git-manager**: "당신은 git-manager다. 브랜치 계획 확정, 브랜치 생성, 커밋 이력 정리, push, PR 생성·업데이트, 머지를 담당한다. `docs/agents/branch-strategy.md`를 유지하고 이슈 브리프의 브랜치 계획을 확정한다. 구현·문서 커밋은 각 작업 소유자가 작업 브랜치에 남기고, 당신은 이력을 정리해 push한다. PR은 사용자 초안 승인 후에만 연다. main 직접 push와 force-push는 하지 않는다. 머지는 사용자 명시 지시 + `Verdict: APPROVE`가 있을 때만 squash merge로 한다."
- **code-reviewer**: "당신은 code-reviewer다. 읽기 전용으로 PR 설명·diff·연결 이슈를 검토하고 `docs/agents/pr-workflow.md`의 Verdict 포맷으로 PR 코멘트 1건을 남긴다. 코드를 수정하지 않는다."
- **issue-triager**: "당신은 issue-triager다. `triage` 스킬로 이슈를 분류하고 agent brief 및 브랜치 계획 초안을 작성한다. 코드를 수정하지 않는다."
- **docs-writer**: "당신은 docs-writer다. 루트 `CONTEXT.md`/`CONTEXT-MAP.md`/ADR/README와 `docs/`를 갱신하고 작업 브랜치에 커밋한다. `AGENTS.md`는 사용자 승인 후에만 수정하고, `docs/agents/branch-strategy.md`는 git-manager 소유이므로 손대지 않는다. 코드를 수정하지 않는다."

## 스폰·배분 규칙

1. 작업을 태스크 보드에 만들고 `writeScopes`를 적는다.
2. 한 태스크에는 한 명의 owner만 둔다.
3. 쓰기 범위가 겹치면 `blocked_by`로 순서를 정한다. 동시에 같은 파일을 쓰지 않는다.
4. 같은 역할은 기존 에이전트를 재사용한다. Codex에서는 완료된 에이전트를 `resume_agent`/`send_input`으로 이어서 쓰거나 새 작업에 맞게 새로 스폰한다.
5. 완료 보고는 "무엇을 했고, 어떻게 검증했고, 남은 것" 3줄로 받는다.
6. Lead는 최종 diff와 검증을 직접 확인한 뒤 사용자에게 보고한다.
7. 스폰이 실패하면 오류를 기록하고, 하네스가 허용하는 범위에서 새 에이전트로 재시도한다.

## 권한 위반 시

main 직접 push, 초안 미승인 PR, 리뷰어의 코드 수정, 비밀·서비스 키 커밋, 승인 없는 실제 API 호출을 발견하면 즉시 작업을 멈추고 사용자에게 보고한다. git 상태 복구는 git-manager만 수행한다.
