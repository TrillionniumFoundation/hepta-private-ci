"""Check adapter-version rejection after complete original native validation."""

import argparse
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import traceback

from native_memory_operations import encode, sha

HISTORICAL_ADAPTER_SHA256 = (
    "3debeea187655058c679af1e512f9b899a3fa932dd485e492e45166824e58cf1"
)


def snapshot(root):
    root_mode = root.lstat().st_mode
    if not stat.S_ISDIR(root_mode):
        raise ValueError("store root must be a directory")
    result = {"./": {"mode": stat.S_IMODE(root_mode)}}
    for path in sorted(root.rglob("*")):
        mode = path.lstat().st_mode
        name = path.relative_to(root).as_posix()
        if stat.S_ISDIR(mode):
            result[name + "/"] = {"mode": stat.S_IMODE(mode)}
        elif stat.S_ISREG(mode) and path.stat().st_nlink == 1:
            raw = path.read_bytes()
            result[name] = {
                "bytes": len(raw),
                "mode": stat.S_IMODE(mode),
                "sha256": sha(raw),
            }
        else:
            raise ValueError("store must contain independent regular files")
    return result


def run(args):
    original = args.operation_validation.resolve(strict=True)
    output = args.output.resolve()
    if output == original or output.is_relative_to(original):
        raise ValueError("output must be outside the original validation")
    original_raw = (original / "RESULT.json").read_bytes()
    original_report = json.loads(original_raw)
    if (
        original_report.get("schema") != "hepta.memory.operation-validation.v1"
        or original_report.get("passed") is not True
    ):
        raise ValueError("complete original operation validation must pass first")
    source = original / "completed-owner"
    source_before = snapshot(source)
    identity = json.loads((source / "identity.json").read_bytes())
    script = Path(__file__).with_name("native_memory_operations.py")
    adapter_sha256 = sha(script.read_bytes())
    if (
        identity["native"]["adapter_sha256"] != adapter_sha256
        or identity["native_component_digest"]
        != original_report["native_component_digest"]
        or identity["native_component_digest"] != sha(encode(identity["native"]))
        or adapter_sha256 == HISTORICAL_ADAPTER_SHA256
    ):
        raise ValueError("original validation must bind the current adapter")
    expected = original_report["retained_receipts"][0]
    assert expected["state"] == "completed"
    request = expected["receipt"]["request"]
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    report = {
        "schema": "hepta.memory.adapter-identity-validation.v1",
        "passed": False,
        "original_result_sha256": sha(original_raw),
        "adapter_sha256": adapter_sha256,
        "historical_adapter_sha256": HISTORICAL_ADAPTER_SHA256,
        "mutation_scope": "historical adapter binding on current store copies",
        "original_cases_replaced": False,
        "serving_admission": False,
        "processes": [],
        "checks": [],
    }

    def call(label, store, command, reject):
        process = subprocess.run(
            [sys.executable, "-B", str(script), "--store", str(store), *command],
            capture_output=True,
            timeout=45,
        )
        (output / (label + ".stdout")).write_bytes(process.stdout)
        (output / (label + ".stderr")).write_bytes(process.stderr)
        report["processes"].append(
            {
                "label": label,
                "exit_code": process.returncode,
                "stdout_sha256": sha(process.stdout),
                "stderr_sha256": sha(process.stderr),
            }
        )
        if reject:
            assert process.returncode == 1, process.stderr.decode()
            assert process.stdout == b"", process.stdout.decode()
            assert b"adapter or enrolled identity changed" in process.stderr, (
                process.stderr.decode()
            )
            return None
        assert process.returncode == 0, process.stderr.decode()
        return json.loads(process.stdout)

    try:
        request_path = output / "original-request.json"
        request_path.write_bytes(encode(request))
        commands = [
            ("readback", ["readback", "--operation-id", request["operation_id"]]),
            ("execute", ["execute", "--request", str(request_path)]),
        ]
        current = output / "current-owner"
        shutil.copytree(source, current)
        before = snapshot(current)
        for name, command in commands:
            assert call("current-" + name, current, command, False) == expected
            assert snapshot(current) == before
        report["checks"].append(
            "current cold readback and equal execute retain receipt and store bytes"
        )
        for name, command in commands:
            historical = output / ("historical-binding-" + name)
            shutil.copytree(source, historical)
            changed = json.loads((historical / "identity.json").read_bytes())
            changed["native"]["adapter_sha256"] = HISTORICAL_ADAPTER_SHA256
            changed["native_component_digest"] = sha(encode(changed["native"]))
            (historical / "identity.json").write_bytes(encode(changed))
            before = snapshot(historical)
            call("historical-" + name, historical, command, True)
            assert snapshot(historical) == before
        report["checks"].append(
            "both entry points reject historical adapter with valid self-digest and unchanged store"
        )
        assert snapshot(source) == source_before
        assert (original / "RESULT.json").read_bytes() == original_raw
        report["checks"].append("original owner and original report remain unchanged")
        report["passed"] = True
    except Exception:
        report["error"] = traceback.format_exc()
    (output / "RESULT.json").write_bytes(encode(report))
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "checks": len(report["checks"]),
                "adapter_processes": len(report["processes"]),
                "error": report.get("error"),
            }
        ),
        flush=True,
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operation-validation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
