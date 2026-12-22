# Quality: Definition of Done

## Definition of Done

- [ ] 이슈 브리프의 수용 기준을 모두 충족
- [ ] 변경에 맞는 검증 추가·갱신 + 실행 명령과 결과를 PR 본문에 기록
- [ ] 최신 커밋 기준 `Verdict: APPROVE`
- [ ] 관련 문서 갱신(`README.md`, `CONTEXT.md`, `docs/adr/`, API 문서 우선순위)
- [ ] CI 도입 후: 필수 상태 체크 그린

## 검증

- 코드 변경에는 검증이 필요하다. 변경이 문서·설정뿐이면 PR에 사유를 적는다.
- `implementer` Codex 워커가 이슈 워크트리에서 로컬 검증을 실행해 결과를 남기고, 같은 이슈 워크트리의 fresh `verifier` Codex 워커가 같은 시나리오를 독립적으로 재실행한다.
- 테스트는 구현 세부가 아니라 행동을 검증한다. 실패 케이스와 엣지 케이스를 포함한다.
- **실제 API 호출 금지**: 사용자 승인 없이 `run`, `smoke`, `--repair`를 실행하지 않는다. 검증은 `--help`, `py_compile`, `status`, 격리된 임시 SQLite DB, 로컬 픽스처·목으로 수행한다.

### 현재 레포의 기본 검증 명령

```bash
python3 -m py_compile scripts/collect_data_go_kr.py
python3 scripts/collect_data_go_kr.py --help

# 실제 DB를 건드리지 않는 상태 확인 (임시 DB 사용)
tmp_db="$(mktemp -t archive-docent-check).sqlite3"
python3 scripts/collect_data_go_kr.py --db "$tmp_db" --service-key dummy status --detail-since 20200101
rm -f "$tmp_db"
```

수집기 변경 시 추가로 확인할 항목:

- **SQLite 무결성**: 스키마 초기화·마이그레이션 후 `PRAGMA integrity_check`, PK/중복 방지, `fetch_queue` 상태 전이(pending/done/not_found/deferred/failed), `list_window` 커서·재시도.
- **API 쿼터 원장**: `api_usage`(service×kind×day)와 `quota_observation` 기록, 오퍼레이션별(목록/상세) 예산·안전 여유분, KST 자정 경계.
- **재개·중복**: 실행 중단 후 재실행 시 이미 받은 행을 다시 호출하지 않는지, 목록 윈도우 재개(`pages_done`), 상세 대기열 우선순위, `--repair` 동작.
- **비밀 관리**: `.env`/`DATA_GO_KR_SERVICE_KEY`가 로그·문서·커밋에 노출되지 않는지.
- **워커 환경**: 독립 검증은 이슈 워크트리에서 실행되는 `verifier`가 수행한다. 역할·스폰·selector 기준은 `docs/agents/team.md`를 따른다.

## CI

- 아직 테스트 스위트와 CI가 없다. 현재는 로컬 검증이 기준이다.
- 테스트·CI를 도입하면 GitHub Actions에서 `py_compile`과 단위 테스트를 실행하고, `main` ruleset에 필수 상태 체크를 추가한다(`docs/agents/github-settings.md`).
- 실패 로그는 PR 코멘트가 아니라 CI 로그로 확인해 PR 히스토리를 가볍게 유지한다.

## 커밋·PR 위생

- Conventional Commits, squash 머지.
- 1 PR = 1 이슈(코드). PR 크기는 400줄/20파일 이하 권장. 문서 전용 변경은 400줄 초과 시에도 분할 의무가 없다(권고).
- 비밀·토큰·`.env`·서비스 키·`data/`의 로컬 DB/로그는 커밋하지 않는다. 루트 `.gitignore`가 `.env`/`.env.*`(단 `!.env.example`)와 `data/`, Python 캐시를 차단한다. 유출 의심 시 사용자에게 즉시 보고한다.
