#!/usr/bin/env python3
"""Fail closed on new callers of the legacy NDU evaluator."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGACY_CALL = re.compile(r"\bevaluate_candidates\s*\(")
ALLOWED = {
    Path("codex-rs/hepta-ndu/src/evaluator.rs"),
    Path("codex-rs/hepta-ndu/src/evaluator_tests.rs"),
}


def main() -> None:
    try:
        inventory = subprocess.run(
            ["git", "ls-files", "--cached", "--full-name", "-z", "--", "codex-rs/"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(
            "FAIL_NDU_LEGACY_CALLER_POLICY: cannot inventory tracked Rust sources"
        ) from exc
    tracked = {
        Path(os.fsdecode(name))
        for name in inventory.stdout.split(b"\0")
        if name.endswith(b".rs")
    }
    if not tracked:
        raise SystemExit(
            "FAIL_NDU_LEGACY_CALLER_POLICY: no tracked Rust sources to scan"
        )
    missing = sorted(path for path in tracked if not (ROOT / path).is_file())
    if missing:
        raise SystemExit(
            "FAIL_NDU_LEGACY_CALLER_POLICY: incomplete Rust checkout; missing "
            + ", ".join(str(path) for path in missing[:10])
            + f" ({len(missing)} total)"
        )
    violations: list[str] = []
    for path in sorted((ROOT / "codex-rs").glob("**/*.rs")):
        rel = path.relative_to(ROOT)
        if rel in ALLOWED:
            continue
        text = path.read_text(encoding="utf-8")
        for match in LEGACY_CALL.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            violations.append(f"{rel}:{line}")
    if violations:
        raise SystemExit(
            "FAIL_NDU_LEGACY_CALLER_POLICY: "
            + ", ".join(violations)
            + "; use evaluate_candidates_with_policy"
        )
    print("PASS_NDU_LEGACY_CALLER_POLICY")


if __name__ == "__main__":
    main()
