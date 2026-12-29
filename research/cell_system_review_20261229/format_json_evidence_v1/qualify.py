#!/usr/bin/env python3
"""Qualify JSON/Starlark routing with the repository-pinned real buildifier."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

JSON_PATHS = (
    "research/hcsn_continuation_20261228/editing/native_bridge/build_2/BUILD.json",
    "tools/hcsn/reflected_normalized_bp_20261222/qualification/BUILD.json",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def file_record(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": digest(raw)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    source = root / "source"
    manifest_bytes = (source / "tools/buildifier").read_bytes()
    manifest = json.loads(manifest_bytes.decode().split("\n", 1)[1])
    pinned = manifest["platforms"]["linux-x86_64"]
    require(pinned["digest"] == "887377fc64d23a850f4d18a077b5db05b19913f4b99b270d193f3c7334b5a9a7",
            "unexpected pinned buildifier")
    require(shutil.which("dotslash") is not None, "real dotslash required")
    records = []
    originals = {path: (source / path).read_bytes() for path in JSON_PATHS}
    for raw in originals.values():
        require(isinstance(json.loads(raw), dict), "retained input must be JSON object")
    with tempfile.TemporaryDirectory(prefix="hepta buildifier language ") as tmp:
        fixture = Path(tmp)
        (fixture / "scripts").mkdir()
        (fixture / "tools").mkdir()
        (fixture / "tools/buildifier").write_bytes(manifest_bytes)
        (fixture / "scripts/original.py").write_bytes((root / "base/scripts/format.py").read_bytes())
        (fixture / "scripts/format.py").write_bytes((source / "scripts/format.py").read_bytes())
        for path, raw in originals.items():
            target = fixture / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        build = fixture / "checked/BUILD"
        build.parent.mkdir()
        build.write_text("value = 1\n")
        subprocess.run(["git", "init", "-q"], cwd=fixture, check=True)
        original = load_module("original_formatter_real_buildifier", fixture / "scripts/original.py")
        patched = load_module("patched_formatter_real_buildifier", fixture / "scripts/format.py")

        version = subprocess.run(
            ["dotslash", str(fixture / "tools/buildifier"), "-version"],
            cwd=fixture, capture_output=True, text=True, timeout=120,
        )
        require(version.returncode == 0, "real buildifier version failed")
        records.append({"case": "pinned_buildifier_version", "argv": version.args,
                        "returncode": version.returncode, "stdout": version.stdout,
                        "stderr": version.stderr})

        def run(label, module, *, check=True, paths=None):
            group = module.buildifier_formatter_group(check=check, paths=paths)
            result = module.run_formatter_group(group)
            records.append({
                "case": label,
                "commands": [{"argv": list(c.args), "cwd": str(c.cwd)} for c in group.commands],
                "returncode": result.returncode, "output": result.output,
            })
            return result, group

        before, before_group = run("original_full_scope_misroutes_retained_json", original)
        require(before.returncode != 0, "original JSON misclassification not reproduced")
        require(all(path in before.output for path in JSON_PATHS),
                "both retained JSON inputs must appear in original diagnostics")
        require(all((fixture / path).read_bytes() == raw for path, raw in originals.items()),
                "check mode changed original JSON")

        after, after_group = run("patched_full_scope_preserves_json_and_checks_starlark", patched)
        require(after.returncode == 0, after.output)
        require(after_group.commands[0].args[4:] == ("checked/BUILD",),
                "full scope omitted source or kept JSON")
        paths = [*JSON_PATHS, "checked/BUILD"]
        (scoped,) = patched.scoped_formatter_groups(paths, check=True)
        require(scoped == after_group, "full/scoped selection differs")
        require(patched.scoped_formatter_groups(list(JSON_PATHS), check=True) == (),
                "JSON-only changes should retain ordinary JSON treatment")
        scoped_result = patched.run_formatter_group(scoped)
        require(scoped_result.returncode == 0, scoped_result.output)
        records.append({"case": "patched_changed_scope_real_buildifier",
                        "returncode": scoped_result.returncode,
                        "commands": [{"argv": list(c.args), "cwd": str(c.cwd)} for c in scoped.commands],
                        "output": scoped_result.output})

        malformed_layout = b"value=1\n"
        build.write_bytes(malformed_layout)
        bad_layout, _ = run("patched_bad_starlark_layout_still_fails", patched)
        require(bad_layout.returncode != 0 and "checked/BUILD" in bad_layout.output,
                "bad Starlark formatting was not rejected")
        require(build.read_bytes() == malformed_layout, "check mode rewrote bad Starlark")
        fixed, _ = run("patched_fix_changes_only_starlark", patched, check=False)
        require(fixed.returncode == 0, fixed.output)
        require(build.read_bytes() == b"value = 1\n", "real formatter did not fix Starlark")
        rechecked, _ = run("patched_starlark_recheck_passes", patched)
        require(rechecked.returncode == 0, rechecked.output)

        syntax = fixture / "checked/defs.bzl"
        syntax.write_bytes(b"value = (\n")
        bad_syntax, _ = run("patched_bad_starlark_syntax_still_fails", patched)
        require(bad_syntax.returncode != 0 and "checked/defs.bzl" in bad_syntax.output,
                "bad Starlark syntax was not rejected")
        require(syntax.read_bytes() == b"value = (\n", "syntax check changed source")
        require(all((fixture / path).read_bytes() == raw for path, raw in originals.items()),
                "patched check/fix changed retained JSON")
        json_after = {path: file_record(fixture / path) for path in JSON_PATHS}

    unit = subprocess.run(
        [sys.executable, str(source / "scripts/test_hepta_format_scope.py"), "-v"],
        cwd=source, capture_output=True, text=True, timeout=120,
    )
    (output / "UNIT_STDOUT.log").write_text(unit.stdout)
    (output / "UNIT_STDERR.log").write_text(unit.stderr)
    require(unit.returncode == 0, "formatter scope regression failed:\n" + unit.stderr)
    count = re.search(r"Ran ([0-9]+) tests?", unit.stderr)
    require(count is not None, "unit count missing")
    sources = {
        path: file_record(root / path)
        for path in (
            "base/scripts/format.py",
            "source/scripts/format.py",
            "source/scripts/test_hepta_format_scope.py",
            "source/tools/buildifier",
            "qualify.py",
        )
    }
    cache = Path.home() / ".cache/dotslash"
    binaries = []
    if cache.is_dir():
        for candidate in cache.rglob("buildifier"):
            if candidate.is_file() and candidate.stat().st_size == pinned["size"]:
                identity = file_record(candidate)
                if identity["sha256"] == pinned["digest"]:
                    binaries.append({"path": str(candidate), **identity})
    result = {
        "schema": "hepta.format-json-language-routing.actual-validation.v1",
        "baseline_commit": "42631e502f14914c168ea9a65a7c648100cc93d4",
        "status": "passed",
        "real_buildifier": True,
        "pinned_buildifier_platform": "linux-x86_64",
        "pinned_buildifier": pinned,
        "observed_matching_cached_binaries": binaries,
        "cases": records,
        "unit_test_count": int(count.group(1)),
        "unit_test_returncode": unit.returncode,
        "json_originals": {path: {"bytes": len(raw), "sha256": digest(raw)}
                           for path, raw in originals.items()},
        "json_after_all_check_and_fix_cases": json_after,
        "source_manifest": sources,
        "frozen_repository_evidence_modified": False,
        "global_ignore_or_gate_policy_modified": False,
        "full_repository_fmt_check_rerun": False,
        "codespell_or_architecture_pin_changed": False,
        "wall_elapsed_ns": time.perf_counter_ns() - started,
    }
    (output / "RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": result["status"], "unit_test_count": result["unit_test_count"],
        "real_buildifier": True, "wall_elapsed_ns": result["wall_elapsed_ns"],
        "cases": [{"case": c["case"], "returncode": c["returncode"]} for c in records],
        "matching_pinned_binary_count": len(binaries),
        "json_bytes_unchanged": result["json_originals"] == json_after,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
