"""Run one frozen Circuit control process and retain its complete original outputs."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import zipfile

MAX_RETAINED = 3 << 20
WALL_SECONDS = 90

def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")

def limits():
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    repo = Path(os.environ["GITHUB_WORKSPACE"]).resolve()
    if (os.environ.get("GITHUB_REPOSITORY") != "TrillionniumFoundation/hepta-private-ci"
        or os.environ.get("GITHUB_REF") != "refs/heads/research/decentralized-cell-continual-20261229-b949"
        or os.environ.get("GITHUB_EVENT_NAME") != "push"
        or args.source_commit != os.environ["GITHUB_SHA"]
        or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip() != args.source_commit):
        raise ValueError("actual source checkout identity differs")
    if not args.output.is_absolute() or repo in args.output.resolve().parents:
        raise ValueError("fresh absolute evidence directory outside checkout required")
    args.output.mkdir(parents=True, exist_ok=False)
    launcher = {
        "schema": "hepta.async-circuit-frozen-launch.v1",
        "source_commit": args.source_commit,
        "workflow_run": os.environ["GITHUB_RUN_ID"],
        "workflow_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "source_manifest_sha256": hashlib.sha256((here / "SOURCE_MANIFEST.json").read_bytes()).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "wall_seconds": WALL_SECONDS, "cpu_seconds": 60,
        "address_space_bytes": 512 << 20, "new_control_processes": 1,
        "new_native_runs": 0, "new_model_forwards": 0, "new_training_runs": 0,
    }
    write_json(args.output / "LAUNCH.json", launcher)
    command = [sys.executable, "-B", str(here / "controls.py"), "--output",
               str(args.output / "controls"), "--source-commit", args.source_commit]
    began = time.monotonic()
    timed_out = False
    with (args.output / "control.stdout.log").open("xb") as stdout, (args.output / "control.stderr.log").open("xb") as stderr:
        try:
            process = subprocess.run(command, cwd=repo, stdout=stdout, stderr=stderr,
                                     timeout=WALL_SECONDS, check=False, preexec_fn=limits())
            exit_code = process.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            exit_code = None
    elapsed = time.monotonic() - began
    receipt = {"schema": "hepta.async-circuit-control-process.v1", "source_commit": args.source_commit,
               "command": command, "exit_code": exit_code, "timed_out": timed_out,
               "elapsed_seconds": elapsed, "new_control_processes": 1,
               "new_native_runs": 0, "new_model_forwards": 0, "new_training_runs": 0}
    for kind in ("stdout", "stderr"):
        raw = (args.output / ("control." + kind + ".log")).read_bytes()
        receipt[kind + "_bytes"] = len(raw)
        receipt[kind + "_sha256"] = hashlib.sha256(raw).hexdigest()
    write_json(args.output / "PROCESS.json", receipt)
    result_path = args.output / "controls" / "RESULT.json"
    result = json.loads(result_path.read_bytes()) if result_path.is_file() else None
    entered_path = args.output / "controls" / "ENTERED.json"
    entered = json.loads(entered_path.read_bytes()) if entered_path.is_file() else None
    paths = sorted(path for path in args.output.rglob("*") if path.is_file())
    if any(path.is_symlink() for path in paths):
        raise ValueError("unexpected evidence symlink")
    members = []
    total = 0
    for path in paths:
        raw = path.read_bytes()
        total += len(raw)
        if total > MAX_RETAINED:
            raise ValueError("original retained byte budget exceeded")
        members.append({"path": path.relative_to(args.output).as_posix(),
                        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    archive_path = args.output / "CIRCUIT_EXECUTION.zip"
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            info = zipfile.ZipInfo(path.relative_to(args.output).as_posix(), (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())
    archive_raw = archive_path.read_bytes()
    with zipfile.ZipFile(archive_path) as checked:
        if checked.namelist() != [member["path"] for member in members]:
            raise ValueError("original ZIP roster differs")
        for member in members:
            raw = checked.read(member["path"])
            if len(raw) != member["bytes"] or hashlib.sha256(raw).hexdigest() != member["sha256"]:
                raise ValueError("original ZIP member bytes differ")
    archive_manifest = {
        "schema": "hepta.async-circuit-original-output-archive.v1",
        "source_commit": args.source_commit, "workflow_run": os.environ["GITHUB_RUN_ID"],
        "zip_bytes": len(archive_raw), "zip_sha256": hashlib.sha256(archive_raw).hexdigest(),
        "expanded_bytes": total, "member_count": len(members), "members": members,
        "all_original_member_crcs_and_sha256_checked": True,
        "original_control_processes": 1,
        "new_candidate_or_reference_reexecutions_for_archive": 0,
        "new_native_runs": 0, "new_model_forwards": 0, "new_training_runs": 0,
    }
    write_json(args.output / "ARCHIVE_MANIFEST.json", archive_manifest)
    print("HEPTA_CIRCUIT_LAUNCH_JSON=" + json.dumps(launcher, sort_keys=True), flush=True)
    print("HEPTA_CIRCUIT_PROCESS_JSON=" + json.dumps(receipt, sort_keys=True), flush=True)
    print("HEPTA_CIRCUIT_ENTERED_JSON=" + json.dumps(entered, sort_keys=True), flush=True)
    print("HEPTA_CIRCUIT_RESULT_JSON=" + json.dumps(result, sort_keys=True), flush=True)
    print("HEPTA_CIRCUIT_ARCHIVE_MANIFEST_JSON=" + json.dumps(archive_manifest, sort_keys=True), flush=True)
    encoded = base64.b64encode(archive_raw).decode("ascii")
    for index, start in enumerate(range(0, len(encoded), 8192)):
        print(f"HEPTA_CIRCUIT_ZIP_BASE64_{index:04d}=" + encoded[start:start + 8192], flush=True)
    print("HEPTA_CIRCUIT_ZIP_BASE64_END=" + str(len(encoded)), flush=True)
    return 0 if exit_code == 0 and not timed_out and result is not None and result.get("passed") is True else 1

if __name__ == "__main__":
    raise SystemExit(main())
