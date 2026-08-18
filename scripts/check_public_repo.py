from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IGNORED_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache"}
FORBIDDEN_NAMES = {".env", "seed_5_books.csv", "evaluation.db"}
FORBIDDEN_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".parquet", ".xlsx"}
PRIVATE_DIR_WORDS = {"evaluation", "questionnaire", "survey", "participant", "responses"}
TEXT_SUFFIXES = {".py", ".md", ".toml", ".json", ".js", ".css", ".html", ".yml", ".yaml"}


def files_to_check():
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in IGNORED_DIRS for part in path.parts):
            continue
        yield path


def main() -> int:
    problems: list[str] = []
    token_prefixes = ("sk" + "-", "gh" + "p_", "github" + "_pat_")
    assignment = re.compile(r"(?i)(api[_-]?key|secret|password)\s*=\s*([^\s#]+)")

    for path in files_to_check():
        relative = path.relative_to(ROOT)
        lowered_parts = {part.lower() for part in relative.parts[:-1]}
        if path.name in FORBIDDEN_NAMES or path.suffix.lower() in FORBIDDEN_SUFFIXES:
            problems.append(f"forbidden artifact: {relative}")
        if lowered_parts & PRIVATE_DIR_WORDS:
            problems.append(f"private-data directory: {relative}")

        if path.suffix.lower() not in TEXT_SUFFIXES or path.name == Path(__file__).name:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(prefix in text for prefix in token_prefixes):
            problems.append(f"possible access token: {relative}")
        for match in assignment.finditer(text):
            value = match.group(2).strip('"\'')
            if value and not any(
                placeholder in value.lower()
                for placeholder in (
                    "replace",
                    "example",
                    "your-",
                    "你的",
                    "${",
                    "os.getenv",
                )
            ):
                problems.append(f"possible hard-coded secret: {relative}")

    if problems:
        print("Public-repo check failed:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("Public-repo check passed: no catalog, evaluation database, or obvious secret found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
