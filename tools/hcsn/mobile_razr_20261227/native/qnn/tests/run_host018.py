#!/usr/bin/env python3
"""Compile the actual dual-mode C control/JNI HOST fixtures; no QNN runtime loads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def pinned(path, expected):
    path = Path(path).resolve(strict=True)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("SHA256 differs: " + str(path))
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qnn-include", type=Path, required=True)
    parser.add_argument("--jni-header", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    mobile = here.parents[2]
    config = json.loads((mobile / "NATIVE_INPUTS_018.json").read_text())
    source = json.loads((mobile / "PUBLIC_SOURCE_MANIFEST.json").read_text())
    for row in source["source_records"]:
        if row["path"].startswith("native/qnn/"):
            pinned(mobile / row["path"], row["sha256"])
    for row in config["qnn_headers"]:
        pinned(args.qnn_include / row["path"], row["sha256"])
    jni = pinned(args.jni_header, config["jni_header_sha256"])
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    include = out / "include"
    include.mkdir()
    (include / "jni.h").write_bytes(jni.read_bytes())
    compiler_tmp = out / "compiler-tmp"
    compiler_tmp.mkdir()
    compiler_env = dict(os.environ)
    compiler_env["TMPDIR"] = str(compiler_tmp)
    results = {}
    for name in ["host_control_test", "host_jni_lifetime_test", "retire_control_test"]:
        executable = out / name
        command = [args.cc, "-std=c11", "-O2", "-Wall", "-Wextra",
                   "-Wno-unused-function", "-Wno-unused-variable", "-Wno-misleading-indentation",
                   "-I" + str(include), "-I" + str(args.qnn_include.resolve()),
                   str(here / (name + ".c")), "-pthread", "-ldl", "-lm", "-o", str(executable)]
        compiled = subprocess.run(command, env=compiler_env, capture_output=True,
                                  timeout=60, check=False)
        (out / (name + ".compile.stdout")).write_bytes(compiled.stdout)
        (out / (name + ".compile.stderr")).write_bytes(compiled.stderr)
        if compiled.returncode:
            raise RuntimeError(name + " compile failed: " + compiled.stderr.decode(errors="replace")[-3000:])
        run = subprocess.run([str(executable)], capture_output=True, timeout=20, check=False)
        (out / (name + ".stdout")).write_bytes(run.stdout)
        (out / (name + ".stderr")).write_bytes(run.stderr)
        if run.returncode:
            raise RuntimeError(name + " failed: " + run.stderr.decode(errors="replace")[-3000:])
        lines = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
        expected_lines = 2 if name == "host_jni_lifetime_test" else 1
        if len(lines) != expected_lines:
            raise ValueError(name + " output framing changed")
        if name == "host_jni_lifetime_test":
            receipt = lines[0]
            if (receipt.get("case") != "actual_close_entry_synthetic_free"
                    or receipt.get("native_receipt", {}).get("kind") != "close"
                    or receipt["native_receipt"].get("passed") is not True):
                raise ValueError("original synthetic close fixture failed")
        value = lines[-1]
        expected = {"host_control_test": 101, "host_jni_lifetime_test": 24}.get(name)
        count = value.get("assertions")
        if (value.get("passed") is not True or not isinstance(count, int)
                or count <= 0 or (expected is not None and count != expected)):
            raise ValueError(name + " did not pass")
        results[name] = value
    report = {"schema": "hepta018.public-dual-native-host-tests.v1", "passed": True,
              "results": results, "host_c_functions_executed": True,
              "qnn_runtime_loaded": False, "phone_calls": 0,
              "app_runtime_qualified": False, "business_success_claimed": False}
    (out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
