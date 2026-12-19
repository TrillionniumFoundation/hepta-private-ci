#!/usr/bin/env python3
"""Compile each public bridge feature independently with the selected Rust compiler."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
import tomllib
import traceback


def require(value, message):
    if not value:
        raise ValueError(message)


def record(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def sources(repo, bridge):
    paths = [repo / "Cargo.toml", bridge / "Cargo.toml", Path(__file__).resolve()]
    paths += sorted((bridge / "src").rglob("*.rs"))
    require(all(path.is_file() and not path.is_symlink() for path in paths),
            "bridge source must contain regular files")
    return {str(path.relative_to(repo.parent)): record(path) for path in paths}


def closure(features, selected):
    pending, enabled = list(selected), set()
    while pending:
        name = pending.pop()
        require(name in features and re.fullmatch(r"[A-Za-z0-9_-]+", name),
                "unsupported bridge feature dependency: " + name)
        if name not in enabled:
            enabled.add(name)
            require(isinstance(features[name], list) and
                    all(isinstance(value, str) for value in features[name]),
                    "invalid bridge feature declaration")
            pending.extend(features[name])
    return sorted(enabled)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    repo = root / "codex-rs"
    bridge = repo / "utils/hia-native"
    report = args.report.absolute()
    output = report.parent / (report.stem + ".artifacts")
    require(not report.exists() and not output.exists(), "preserve the prior gate attempt")
    require(not output.resolve().is_relative_to(root), "gate outputs must be outside source")
    report.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir(mode=0o700)
    result = {"schema": "codex.hia.bridge-feature-routes.v1", "status": "failed",
              "passed": False, "checks": [], "skipped": 0, "automatic_retries": 0,
              "native_execution": False, "cargo_build_script_executed": False,
              "scope": "Rust metadata compilation of each isolated Cargo feature closure"}
    def save():
        report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    save()
    try:
        before = sources(repo, bridge)
        compiler = args.rustc.resolve(strict=True)
        compiler_before = record(compiler)
        version = subprocess.check_output([str(compiler), "-Vv"], text=True, timeout=30)
        result["compiler"] = {"path": str(compiler), **compiler_before, "version": version}
        result["inputs"] = before
        manifest = tomllib.loads((bridge / "Cargo.toml").read_text())
        workspace = tomllib.loads((repo / "Cargo.toml").read_text())
        features = manifest["features"]
        edition = manifest["package"]["edition"]
        if isinstance(edition, dict):
            require(edition == {"workspace": True}, "unsupported workspace edition")
            edition = workspace["workspace"]["package"]["edition"]
        require(str(edition) in ("2018", "2021", "2024"), "unsupported Rust edition")
        require(manifest["lib"]["path"] == "src/lib.rs", "bridge library entry changed")
        selections = [("no-features", [])] + [(name, [name]) for name in sorted(features)]
        result["feature_count"] = len(features)
        result["expected_checks"] = len(selections)
        for index, (label, selected) in enumerate(selections):
            enabled = closure(features, selected)
            stem = f"{index:03d}-{label}"
            metadata = output / (stem + ".rmeta")
            stdout, stderr = output / (stem + ".stdout"), output / (stem + ".stderr")
            argv = [str(compiler), "--crate-name", "codex_utils_hia_native",
                    "--edition", str(edition), "--crate-type", "lib", "--emit", "metadata",
                    str(bridge / "src/lib.rs"), "-o", str(metadata)]
            for feature in enabled:
                argv += ["--cfg", f'feature="{feature}"']
            row = {"feature": label, "enabled_features": enabled, "argv": argv,
                   "cwd": str(repo), "timeout_seconds": 60, "status": "running"}
            result["checks"].append(row)
            save()
            started = time.monotonic()
            try:
                with stdout.open("xb") as out, stderr.open("xb") as err:
                    command = subprocess.run(argv, cwd=repo, stdout=out, stderr=err, timeout=60)
                row["returncode"] = command.returncode
                row["status"] = "passed" if command.returncode == 0 else "failed"
            except subprocess.TimeoutExpired:
                row.update(status="failed", timed_out=True, returncode=None)
            row["seconds"] = time.monotonic() - started
            row["stdout"] = {"path": str(stdout), **record(stdout)}
            row["stderr"] = {"path": str(stderr), **record(stderr)}
            if row["status"] == "passed":
                require(metadata.is_file() and metadata.stat().st_size > 0,
                        "successful compilation omitted metadata")
                row["metadata"] = {"path": str(metadata), **record(metadata)}
            save()
        require(sources(repo, bridge) == before and record(compiler) == compiler_before,
                "source or selected compiler changed during feature checks")
        result["inputs_unchanged"] = True
        require(len(result["checks"]) == result["expected_checks"] and
                all(row["status"] == "passed" for row in result["checks"]),
                "one or more isolated bridge features failed")
        result.update(status="passed", passed=True)
    except Exception as error:
        result["error"] = type(error).__name__ + ": " + str(error)
        (output / "failure.traceback").write_text(traceback.format_exc())
    save()
    print(json.dumps({"status": result["status"], "checks": len(result["checks"]),
                      "report": str(report), **record(report)}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
