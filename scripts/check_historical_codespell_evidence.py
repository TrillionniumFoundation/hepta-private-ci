#!/usr/bin/env python3
"""Verify the original spelling evidence with its frozen scanner profile.

The normal repository scan retains the current spelling policy. This check also
binds the original 42 evidence files to their exact bytes and 107 diagnostics.
"""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import check_codespell_evidence as gate

CHECKER = "scripts/check_codespell_evidence.py"
LEDGER = "scripts/codespell_evidence_ledger.json"
PROFILE = "scripts/fixtures/codespell_evidence"


def main():
    root = Path(__file__).resolve().parents[1]
    try:
        files, _, _ = gate.load_ledger((root / LEDGER).read_bytes(), gate.LEDGER_DIGEST)
        pinned = {
            **files,
            f"{PROFILE}/.codespellrc": gate.CONFIG_BLOB,
            f"{PROFILE}/.codespellignore": gate.IGNORE_BLOB,
            CHECKER: gate.actual_blob(root, CHECKER),
            LEDGER: gate.actual_blob(root, LEDGER),
        }
        gate.verify_files(root, pinned)
        with tempfile.TemporaryDirectory(prefix="codespell-evidence-") as temp:
            snapshot = Path(temp).resolve()
            copies = {
                **{path: path for path in files},
                CHECKER: CHECKER,
                LEDGER: LEDGER,
                f"{PROFILE}/.codespellrc": ".codespellrc",
                f"{PROFILE}/.codespellignore": ".codespellignore",
            }
            if len(set(copies.values())) != len(copies):
                raise ValueError("historical scanner input paths overlap")
            for source, target in copies.items():
                destination = snapshot / target
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / source, destination)
            subprocess.run(["git", "init", "-q"], cwd=snapshot, check=True)
            subprocess.run(
                ["git", "-c", "core.autocrlf=false", "add", "--all"],
                cwd=snapshot,
                check=True,
            )
            snapshot_pins = {
                target: pinned[source] for source, target in copies.items()
            }
            try:
                gate.verify_files(snapshot, snapshot_pins)
                subprocess.run(
                    [sys.executable, "-I", "-B", str(snapshot / CHECKER)],
                    cwd=snapshot,
                    check=True,
                )
                gate.verify_files(snapshot, snapshot_pins)
            finally:
                gate.verify_files(root, pinned)
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Historical spelling evidence check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
