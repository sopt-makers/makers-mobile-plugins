#!/usr/bin/env python3
"""README의 플러그인 표를 .claude-plugin/marketplace.json에서 다시 만든다."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
START = "<!-- plugins:start -->"
END = "<!-- plugins:end -->"
OTHER_SCOPE = "기타"


def scope_folder(source) -> str:
    if not isinstance(source, str):
        return OTHER_SCOPE
    parts = source.removeprefix("./").split("/")
    if len(parts) >= 3 and parts[0] == "plugins":
        return parts[1]
    return OTHER_SCOPE


def skill_names(source) -> str:
    if not isinstance(source, str):
        return "-"
    skills_dir = ROOT / source / "skills"
    names = sorted(path.parent.name for path in skills_dir.glob("*/SKILL.md"))
    return ", ".join(names) or "-"


def table_row(plugin: dict) -> str:
    source = plugin["source"]
    name = plugin["name"]
    linked_name = f"[{name}]({source.removeprefix('./')})" if isinstance(source, str) else name
    description = " ".join(plugin.get("description", "").split()).replace("|", "\\|")
    return f"| {linked_name} | {description} | {skill_names(source)} |"


def plugin_section() -> str:
    plugins = json.loads(MARKETPLACE.read_text(encoding="utf-8")).get("plugins", [])
    if not plugins:
        return ""
    lines = ["## 플러그인"]
    scopes = sorted({scope_folder(plugin["source"]) for plugin in plugins}, key=lambda scope: (scope == OTHER_SCOPE, scope))
    for scope in scopes:
        rows = sorted(table_row(plugin) for plugin in plugins if scope_folder(plugin["source"]) == scope)
        lines += ["", f"### {scope}", "", "| 플러그인 | 설명 | skill |", "| --- | --- | --- |", *rows]
    return "\n".join(lines)


def updated_readme(readme: str) -> str:
    before, marker, rest = readme.partition(START)
    _, end_marker, after = rest.partition(END)
    if not (marker and end_marker):
        sys.exit(f"README.md에 {START}, {END} 표시가 없음")
    section = plugin_section()
    middle = f"\n\n{section}\n\n" if section else "\n"
    return f"{before}{START}{middle}{END}{after}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="고치지 않고, 표가 낡았으면 실패")
    args = parser.parse_args()

    current = README.read_text(encoding="utf-8")
    updated = updated_readme(current)
    if current == updated:
        print("README 플러그인 표가 최신임")
        return 0
    if args.check:
        print("ERROR: README 플러그인 표가 낡음. python3 scripts/update_readme.py 실행", file=sys.stderr)
        return 1
    README.write_text(updated, encoding="utf-8")
    print("README 플러그인 표를 고침")
    return 0


if __name__ == "__main__":
    sys.exit(main())
