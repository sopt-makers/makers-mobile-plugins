#!/usr/bin/env python3
"""마켓플레이스 목록, plugin.json, SKILL.md가 AGENTS.md 규칙과 맞는지 검사한다."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLAUDE_MARKETPLACE = ".claude-plugin/marketplace.json"
CODEX_MARKETPLACE = ".agents/plugins/marketplace.json"
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)

errors: list[str] = []


def read_json(relative_path: str):
    path = ROOT / relative_path
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        errors.append(f"{relative_path}: JSON 형식 오류 ({e})")
        return None


def read_json_at(ref: str, relative_path: str):
    shown = subprocess.run(
        ["git", "show", f"{ref}:{relative_path}"], cwd=ROOT, capture_output=True, text=True
    )
    if shown.returncode != 0:
        return None
    return json.loads(shown.stdout)


def normalize_source(source: str) -> str:
    return "./" + source.removeprefix("./").rstrip("/")


def check_marketplaces() -> dict[str, str]:
    claude = read_json(CLAUDE_MARKETPLACE)
    if claude is None:
        errors.append(f"{CLAUDE_MARKETPLACE}: 파일이 없음")
        return {}
    source_by_name = {
        entry["name"]: normalize_source(entry["source"]) for entry in claude.get("plugins", [])
    }

    codex = read_json(CODEX_MARKETPLACE)
    if codex is None:
        errors.append(f"{CODEX_MARKETPLACE}: 파일이 없음")
        return source_by_name
    if codex.get("name") != claude.get("name"):
        errors.append("두 목록 파일의 name이 다름")
    codex_entries = {entry["name"]: entry for entry in codex.get("plugins", [])}
    for name in sorted(source_by_name.keys() - codex_entries.keys()):
        errors.append(f"{CODEX_MARKETPLACE}: {name} 항목이 없음")
    for name in sorted(codex_entries.keys() - source_by_name.keys()):
        errors.append(f"{CLAUDE_MARKETPLACE}: {name} 항목이 없음")
    for name, entry in codex_entries.items():
        codex_source = normalize_source(entry.get("source", {}).get("path", ""))
        if name in source_by_name and codex_source != source_by_name[name]:
            errors.append(f"{name}: 두 목록 파일의 source 경로가 다름")
        policy = entry.get("policy", {})
        if not (policy.get("installation") and policy.get("authentication") and entry.get("category")):
            errors.append(f"{CODEX_MARKETPLACE}: {name} 항목에 policy.installation, policy.authentication, category 필요")
    return source_by_name


def plugin_dirs() -> list[Path]:
    return sorted(path for path in ROOT.glob("plugins/*/*") if path.is_dir())


def check_plugins(source_by_name: dict[str, str]) -> None:
    name_by_source = {source: name for name, source in source_by_name.items()}
    for source in sorted(name_by_source):
        if not (ROOT / source).is_dir():
            errors.append(f"{name_by_source[source]}: source 폴더가 없음 ({source})")

    for plugin_dir in plugin_dirs():
        relative = plugin_dir.relative_to(ROOT).as_posix()
        expected_name = f"{plugin_dir.parent.name}-{plugin_dir.name}"
        listed_name = name_by_source.get("./" + relative)
        if listed_name is None:
            errors.append(f"{relative}: 목록 파일에 등록되지 않음")
        elif listed_name != expected_name:
            errors.append(f"{relative}: 목록의 이름이 폴더와 맞지 않음 (기대 {expected_name}, 지금 {listed_name})")

        claude_manifest = read_json(f"{relative}/.claude-plugin/plugin.json")
        codex_manifest = read_json(f"{relative}/.codex-plugin/plugin.json")
        if claude_manifest is None:
            errors.append(f"{relative}: .claude-plugin/plugin.json이 없음")
            continue
        if claude_manifest.get("name") != expected_name:
            errors.append(f"{relative}/.claude-plugin/plugin.json: name이 폴더와 맞지 않음 (기대 {expected_name})")
        if codex_manifest is None:
            errors.append(f"{relative}: .codex-plugin/plugin.json이 없음")
            continue
        for key in ("name", "version"):
            if codex_manifest.get(key) != claude_manifest.get(key):
                errors.append(f"{relative}: 두 plugin.json의 {key} 값이 다름")
        if (plugin_dir / "skills").is_dir() and codex_manifest.get("skills") != "./skills/":
            errors.append(f'{relative}/.codex-plugin/plugin.json: "skills": "./skills/" 필요')


def check_skills() -> int:
    skill_dirs = sorted(path for path in ROOT.glob("plugins/*/*/skills/*") if path.is_dir())
    for skill_dir in skill_dirs:
        relative = skill_dir.relative_to(ROOT).as_posix()
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.exists():
            errors.append(f"{relative}: SKILL.md가 없음")
            continue
        frontmatter = FRONTMATTER.match(skill_file.read_text(encoding="utf-8"))
        if frontmatter is None:
            errors.append(f"{relative}/SKILL.md: frontmatter가 없음")
            continue
        fields = frontmatter.group(1)
        name = re.search(r"^name:\s*['\"]?(.+?)['\"]?\s*$", fields, re.MULTILINE)
        if name is None or name.group(1) != skill_dir.name:
            errors.append(f"{relative}/SKILL.md: name이 폴더 이름과 다름 (기대 {skill_dir.name})")
        description = re.search(r"^description:[ \t]*(.*)$\n?((?:[ \t]+.+\n?)*)", fields, re.MULTILINE)
        if description is None or not (description.group(1).strip(" >|-'\"") or description.group(2).strip()):
            errors.append(f"{relative}/SKILL.md: description이 비어 있음")
    return len(skill_dirs)


def check_version_bumps(base_ref: str) -> None:
    changed = subprocess.run(
        ["git", "diff", "--name-only", "-z", f"{base_ref}...HEAD", "--", "plugins"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.split("\0")
    changed_plugins = {"/".join(path.split("/")[:3]) for path in changed if path.count("/") >= 3}
    for relative in sorted(changed_plugins):
        manifest = f"{relative}/.claude-plugin/plugin.json"
        before = read_json_at(base_ref, manifest)
        after = read_json(manifest)
        if before is None or after is None:
            continue
        if before.get("version") == after.get("version"):
            errors.append(f"{relative}: 플러그인을 고쳤는데 version이 그대로임 ({after.get('version')})")


def check_json_files() -> None:
    tracked = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "*.json"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.split("\0")
    for relative_path in filter(None, tracked):
        read_json(relative_path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ref", help="PR의 base 커밋. 주면 version 올림도 검사")
    args = parser.parse_args()

    check_json_files()
    source_by_name = check_marketplaces()
    check_plugins(source_by_name)
    skill_count = check_skills()
    if args.base_ref:
        check_version_bumps(args.base_ref)

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"플러그인 {len(plugin_dirs())}개, skill {skill_count}개 검사 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
