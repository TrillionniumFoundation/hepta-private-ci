#!/usr/bin/env python3
"""Run the original formatter only; no Rust test or numerical execution."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import traceback

BASE = "e6325ee1040e3ada1a5424e502e4b840edb8b941"
ROOT = Path(__file__).resolve().parents[2]
SUBJECTS = {
    "codex-rs/hepta-neuron/src/cell_edge_flat_tests.rs":
        "3f47fbb56601c35b4347559a3a2a5ea852ff3d1b",
    "codex-rs/hepta-neuron/src/cell_edge_selection_tests.rs":
        "3735443554a3072841261ee17d08e64f48c81cde",
}
SUPPORT = (
    "codex-rs/rustfmt.toml", "codex-rs/rust-toolchain.toml",
    "codex-rs/Cargo.toml", "codex-rs/hepta-neuron/Cargo.toml",
    "justfile", "scripts/format.py", "scripts/just-shell.py",
    "qualification/cell-flat-format-20261201-fadf/prepare.py",
    ".github/workflows/hepta-cell-flat-format.yml",
)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = {
        "status": "incomplete", "base": BASE, "commands": [],
        "native_tests_executed": 0, "model_executions": 0, "final_data_reads": 0,
        "scope": "original rustfmt preparation only",
    }

    def command(name, argv, required=True):
        started = time.perf_counter_ns()
        result = subprocess.run(
            argv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        (out / (name + ".log")).write_bytes(result.stdout)
        report["commands"].append({
            "name": name, "argv": argv, "exit_code": result.returncode,
            "wall_nanos": time.perf_counter_ns() - started, **identity(result.stdout),
        })
        if required and result.returncode:
            raise RuntimeError(f"{name}: exit {result.returncode}")
        return result.stdout.decode("utf-8")

    def snapshot(directory):
        identities = {}
        for relative in (*SUBJECTS, *SUPPORT):
            raw = (ROOT / relative).read_bytes()
            target = out / directory / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            identities[relative] = identity(raw)
        return identities

    try:
        report["head"] = command("head", ["git", "rev-parse", "HEAD"]).strip()
        assert report["head"] == os.environ["EXPECTED_SOURCE"]
        report["tree"] = command("tree", ["git", "rev-parse", "HEAD^{tree}"]).strip()
        command("ancestry", ["git", "merge-base", "--is-ancestor", BASE, report["head"]])
        assert not command("initial-status", ["git", "status", "--porcelain=v1"]).strip()
        for index, (relative, expected) in enumerate(SUBJECTS.items()):
            actual = command(f"before-blob-{index}", ["git", "hash-object", relative]).strip()
            assert actual == expected, f"unreviewed input: {relative}"
        report["before"] = snapshot("BEFORE")
        for name, argv in (
            ("rustc", ["rustc", "-vV"]), ("rustfmt", ["rustfmt", "--version"]),
            ("just", ["just", "--version"]),
        ):
            command(name, argv)
        formatter = command("formatter-path", ["rustup", "which", "rustfmt"]).strip()
        report["formatter"] = {"path": formatter, **identity(Path(formatter).read_bytes())}
        command("original-fmt", ["just", "fmt", "--base", BASE])
        changed = command("changed-paths", ["git", "diff", "--name-only", "HEAD"]).splitlines()
        assert set(changed).issubset(SUBJECTS), f"formatter changed other sources: {changed}"
        assert not command("untracked", ["git", "ls-files", "--others", "--exclude-standard"]).strip()
        report["after"] = snapshot("AFTER")
        report["formatted_blobs"] = {}
        for index, relative in enumerate(SUBJECTS):
            raw = (ROOT / relative).read_bytes()
            blob = command(f"after-blob-{index}", ["git", "hash-object", relative]).strip()
            report["formatted_blobs"][relative] = {"git_blob": blob, **identity(raw)}
            # Exact reviewed source bytes remain recoverable without a local
            # executor. Only these two explicit source paths are emitted.
            print("FORMATTED_SOURCE_JSON " + json.dumps({
                "path": relative, "git_blob": blob, **identity(raw),
                "base64": base64.b64encode(raw).decode("ascii"),
            }), flush=True)
        report["status"] = "formatted"
    except Exception:
        report["status"] = "failed"
        report["failure"] = traceback.format_exc()
        (out / "FAILURE.txt").write_text(report["failure"])
    finally:
        command("final-source-diff", ["git", "diff", "--binary", "HEAD"], required=False)
        command("final-status", ["git", "status", "--porcelain=v1"], required=False)
        report["final"] = snapshot("FINAL")
        (out / "RESULT.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        manifest = {
            str(p.relative_to(out)): identity(p.read_bytes())
            for p in sorted(out.rglob("*")) if p.is_file()
        }
        (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        print("FORMAT_PREPARATION_RESULT " + json.dumps(report), flush=True)
    return 0 if report["status"] == "formatted" else 1


if __name__ == "__main__":
    raise SystemExit(main())
