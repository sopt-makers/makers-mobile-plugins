# makers-mobile-plugins

SOPT makers mobile 챕터 마켓플레이스

## 원칙

- 함께 설치할 skill을 한 플러그인으로 묶음
- PR 리뷰 기준처럼 기수마다 바뀌는 세부 기준은 이 레포에 skill로 작성
- 각 레포의 큰 틀은 그 레포의 docs에 작성
- 올리기 전에 실제 작업에 사용: `claude --plugin-dir plugins/<범위>/<이름>`

## 구조

```text
.claude-plugin/marketplace.json     플러그인 목록
.agents/plugins/marketplace.json    Codex용 플러그인 목록
plugins/<범위>/<이름>/
├── .claude-plugin/plugin.json
├── .codex-plugin/plugin.json
└── skills/<skill>/SKILL.md
scripts/validate_plugins.py         규칙 검사
scripts/update_readme.py            README 플러그인 표 생성
```

- 범위: `mobile`(And, iOS 공통), `android`, `ios`
- 새 범위는 `plugins/` 아래에 폴더 추가

## 무엇으로 만들지

| 하려는 일 | 구성 요소 | 위치 |
| --- | --- | --- |
| 기준이나 절차를 따르게 함 | skill | `skills/<skill>/SKILL.md` |
| 검사, 변환, 생성처럼 결과가 같아야 함 | skill이 실행하는 스크립트 | `skills/<skill>/scripts/` |
| 정해진 시점에 항상 실행 | hook | `hooks/hooks.json` |
| 외부 서비스 연결 | MCP 서버 | `.mcp.json` |

`bin/`, `agents/`, `commands/`는 Codex 문서에 없음

## 플러그인 추가

예: `plugins/mobile/review/`, 이름은 `<범위>-<이름>`

1. `.claude-plugin/plugin.json`

   ```json
   {
     "name": "mobile-review",
     "description": "PR 리뷰 기준",
     "version": "0.1.0",
     "author": { "name": "sopt-makers" }
   }
   ```

2. `.codex-plugin/plugin.json`: 1번 내용에 `"skills": "./skills/"` 추가, `skills/`가 없으면 1번 그대로

3. 루트 `.claude-plugin/marketplace.json`의 `plugins`

   ```json
   {
     "name": "mobile-review",
     "source": "./plugins/mobile/review",
     "description": "PR 리뷰 기준"
   }
   ```

4. 루트 `.agents/plugins/marketplace.json`의 `plugins`

   ```json
   {
     "name": "mobile-review",
     "source": { "source": "local", "path": "./plugins/mobile/review" },
     "policy": { "installation": "AVAILABLE", "authentication": "ON_INSTALL" },
     "category": "Coding"
   }
   ```

5. README 표 갱신

   ```bash
   python3 scripts/update_readme.py
   ```

README 표는 손으로 고치지 않음

## SKILL.md

`skills/pr-review/SKILL.md`

```markdown
---
name: pr-review
description: PR 리뷰 기준과 코멘트 형식. PR을 리뷰하거나 리뷰 코멘트를 작성할 때
---
```

- `name`: skill 폴더 이름과 같게
- `description`: 하는 일과 사용 시점, 두 문장 이내
- "리뷰 가이드"처럼 사용 시점이 없는 `description`은 불리지 않음
- 본문: 500줄 이하
- 다른 파일 참조: 마크다운 링크 `[기준](references/rules.md)`
- 스크립트 경로: `${CLAUDE_PLUGIN_ROOT}/skills/<skill>/scripts/<파일>`

## 버전

- 플러그인을 고치면 두 plugin.json의 `version`을 올림
- 올리지 않으면 설치한 팀원에게 반영되지 않음

## PR 전 확인

```bash
claude plugin validate .
python3 scripts/validate_plugins.py
```

skill을 추가하거나 고쳤으면 아래 결과를 PR에 첨부

```bash
claude --plugin-dir plugins/mobile/review plugin details mobile-review
claude plugin eval plugins/mobile/review
```

- `plugin details`: 토큰 비용
- `plugin eval`: 플러그인 ON/OFF 점수 비교, `evals/`가 있을 때만

## PR

- main 직접 푸시 불가, PR로 올리고 Squash merge
- 키, 토큰, 비밀번호 금지
