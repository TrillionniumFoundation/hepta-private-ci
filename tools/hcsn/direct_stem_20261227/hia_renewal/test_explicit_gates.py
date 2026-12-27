"""Exactly two regressions: optimized qualification and existing outputs reject."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def snapshot(directory):
    return {p.name: {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                     "size": p.stat().st_size, "mtime_ns": p.stat().st_mtime_ns}
            for p in directory.iterdir() if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True)
    parser.add_argument("--runtime", default=str(Path(__file__).with_name("native_renewal.py")))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    require(sys.flags.optimize == 0, "gate regression driver must be unoptimized")
    artifacts, output = Path(args.directory), Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    report = dict(schema="hepta.hcsn.native-affine-renewal.gate-regression.v2",
                  passed=False, tests_run=0, python_optimize=sys.flags.optimize, cases=[],
                  runtime_source_sha256=hashlib.sha256(Path(args.runtime).read_bytes()).hexdigest())
    before = {n: hashlib.sha256((artifacts/n).read_bytes()).hexdigest()
              for n in ("renewal.core.json", "renewal.so.base64", "profile.json", "workload.json")}
    try:
        optimized_target = output/"optimized_must_not_exist"
        command = [sys.executable, "-O", args.runtime, "--directory", str(artifacts),
                   "--output", str(optimized_target)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30,
                                env=dict(os.environ, PYTHONOPTIMIZE="0"))
        case = dict(name="reject_python_O", command=command, returncode=result.returncode,
                    stdout=result.stdout, stderr=result.stderr,
                    output_absent=not optimized_target.exists())
        report["cases"].append(case); report["tests_run"] += 1
        require(result.returncode != 0 and "optimization disabled" in result.stderr,
                "-O qualification was not explicitly rejected")
        require(not optimized_target.exists(), "-O qualification created output artifacts")

        existing = output/"existing_output"
        existing.mkdir()
        (existing/"QUALIFICATION.json").write_bytes(b"historical qualification receipt\n")
        (existing/"TRAJECTORIES.json").write_bytes(b"historical trajectories\n")
        old = snapshot(existing)
        command = [sys.executable, args.runtime, "--directory", str(artifacts), "--output", str(existing)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30,
                                env=dict(os.environ, PYTHONOPTIMIZE="0"))
        after = snapshot(existing)
        case = dict(name="reject_existing_output", command=command, returncode=result.returncode,
                    stdout=result.stdout, stderr=result.stderr, before=old, after=after)
        report["cases"].append(case); report["tests_run"] += 1
        require(result.returncode != 0 and "FileExistsError" in result.stderr,
                "existing output was not rejected")
        require(after == old, "existing output bytes, names or mtimes changed")
        after_artifacts = {n: hashlib.sha256((artifacts/n).read_bytes()).hexdigest() for n in before}
        require(after_artifacts == before, "native input artifacts changed")
        report["input_artifacts_unchanged"] = True
        report["input_artifact_sha256"] = before
        report["passed"] = True
    except BaseException as error:
        report["error_type"], report["error_message"] = type(error).__name__, str(error)
        report["traceback"] = traceback.format_exc()
        raise
    finally:
        with (output/"GATE_REGRESSION.json").open("x") as handle:
            handle.write(json.dumps(report, indent=2, allow_nan=False)+"\n")
        for index, case in enumerate(report["cases"]):
            for stream in ("stdout", "stderr"):
                with (output/f"case_{index}_{stream}.log").open("x") as handle:
                    handle.write(case[stream])
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
