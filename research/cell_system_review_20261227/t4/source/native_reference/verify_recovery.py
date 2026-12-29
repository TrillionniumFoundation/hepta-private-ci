"""Verify the additive source restoration and replay the original native workload."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
RECOVERY = ROOT / "recovery_20261228"
PINS = {
    "../SOURCE_LOCK.json": "fb8cea776573099c62637b3a7350159ab8ebb8fbce4a7ad756a91045d140575d",
    "kernel.hiaasm": "e18fc0e6fd7a068e556eed8a10db67a82705880eb37b2671d4d13ffc3f85fa27",
    "recovery_20261228/UPSTREAM_ARTIFACTS.json": "af72b77b2f5b7fc894451a51a9dad7daddc6b14f3543303c4530fdc84f036364",
    "recovery_20261228/UPSTREAM_PROTOCOL.json": "caa538fc91d1ebda7b71c9f07adb3e817a2027d0b435b2cb2cbaf950e3c3b68f",
    "recovery_20261228/UPSTREAM_WORKLOAD.json": "9d0fa86e38178817b6b62e31f30ee16970f90dc3a1cf4a470fcaa4886980b780",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new evidence directory")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    report = {
        "schema": "hepta.cell.T4.native-reference-recovery-regression.v1",
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "running",
        "upstream_commit": "ba07f07097de1d64331057398fdab0dce1e9a08f",
        "historical_source_lock_modified": False,
        "native_image_rebuilt": False,
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "checked_files": {},
        "invocations": [],
    }
    try:
        for name, expected in PINS.items():
            actual = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            if actual != expected:
                raise ValueError(f"retained provenance differs: {name}")
            report["checked_files"][name] = actual
        source_lock = json.loads((ROOT.parent / "SOURCE_LOCK.json").read_bytes())
        for name, expected in source_lock["files"].items():
            data = (ROOT.parent / name).read_bytes()
            actual = hashlib.sha256(data).hexdigest()
            if len(data) != expected["bytes"] or actual != expected["sha256"]:
                raise ValueError(f"historical T4 source differs: {name}")
        report["original_source_lock_members_verified"] = len(source_lock["files"])
        artifacts = json.loads((RECOVERY / "UPSTREAM_ARTIFACTS.json").read_bytes())
        if artifacts["source_sha256"] != PINS["kernel.hiaasm"]:
            raise ValueError("upstream source binding differs")
        original_image = next(x for x in artifacts["retained"] if x["path"] == "native/program.elf")
        image = (ROOT / "program.elf").read_bytes()
        if len(image) != original_image["bytes"] or hashlib.sha256(image).hexdigest() != original_image["sha256"]:
            raise ValueError("retained ELF differs from original source/ELF binding")
        commands = [
            [sys.executable, "-B", str(ROOT / "prepare.py"), "--out", str(args.out / "frozen")],
            [sys.executable, "-B", str(ROOT / "qualify_native.py"),
             "--image", str(ROOT / "program.elf"), "--expected-sha256", original_image["sha256"],
             "--workload", str(args.out / "frozen" / "WORKLOAD.json"),
             "--out", str(args.out / "NATIVE_QUALIFICATION.json")],
        ]
        for index, command in enumerate(commands):
            invocation = {"argv": command, "timeout_seconds": (15, 100)[index]}
            report["invocations"].append(invocation)
            call_start = time.monotonic()
            try:
                result = subprocess.run(command, capture_output=True, timeout=invocation["timeout_seconds"], check=False)
                invocation["returncode"] = result.returncode
                for stream in ("stdout", "stderr"):
                    path = args.out / f"stage_{index}_{stream}.txt"
                    path.write_bytes(getattr(result, stream))
                    invocation[stream] = path.name
                if result.returncode:
                    raise RuntimeError(f"stage {index} failed with exit {result.returncode}")
            finally:
                invocation["wall_seconds"] = time.monotonic() - call_start
            if index == 0:
                for name in ("PROTOCOL.json", "WORKLOAD.json"):
                    generated = (args.out / "frozen" / name).read_bytes()
                    if generated != (RECOVERY / f"UPSTREAM_{name}").read_bytes():
                        raise ValueError(f"regenerated {name} differs from original frozen bytes")
                report["frozen_protocol_and_workload_byte_identical"] = True
        native = json.loads((args.out / "NATIVE_QUALIFICATION.json").read_bytes())
        if native["status"] != "passed" or native["complete"] is not True:
            raise RuntimeError("native qualification did not complete")
        report.update(status="passed", native_code_executed=native["native_code_executed"],
                      exact_native_returns=native["returned"]["calls"],
                      expected_native_traps=native["trap_cases_passed"],
                      native_mismatches=native["returned"]["mismatches"])
    except Exception as error:
        report.update(status="failed", error=repr(error))
    finally:
        report["wall_seconds"] = time.monotonic() - started
        report["finished_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        (args.out / "REGRESSION.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "out": str(args.out)}, sort_keys=True))
    if report["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
