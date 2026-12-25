"""Package a frozen fixed-H history probe and invoke its original HeptaRuntime requests.

Build performs no fitting or cloud action. Remote actions use the installed
hepta-compute on ROG. Plan and execute are single attempts; inspect and collect
reconcile the same request. Raw responses stay in the supplied receipt directory.
"""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import time
import zipfile

PROTOCOL_SHA = "22a73c86e8e721b16b03bc3b158d3ba28e30ddc39618b6c19f93d493b67a8673"
PILOT_PROTOCOL_SHA = "386c2f2fb3e8bf538934b9939c2c7e6c9a1c9435155b739077403ade588cce7f"
FROZEN_COMMIT = "be0f7beed3ed515a9b572953a54dc1fd088d0419"
PROFILE = "public-ml-600s-work1g-art32m-v1"
ENTRY = Path("/home/qian-qi/.local/bin/hepta-compute")
ENTRY_SHA = "280f6af8c9471d2cead40d18118d5cd56fc112d5aeb7708515cff6e36d670926"
SEEDS = (11, 29, 47, 71, 101)
ACCOUNTS = {seed: "qiqian" for seed in SEEDS}
SOURCE_FILES = (
    "tools/hcsn/fixed_upper_cost_20261222/fixed_upper.py",
    "tools/hcsn/fixed_upper_cost_20261222/coupled.py",
    "tools/hcsn/fixed_upper_temporal_20261222/temporal.py",
    "tools/hcsn/fixed_upper_closed_loop_20261222/closed_loop.py",
    "tools/hcsn/fixed_upper_pilot_20261222/prepare.py",
    "tools/hcsn/fixed_upper_pilot_20261222/readout.py",
    "tools/hcsn/fixed_upper_pilot_20261222/run_seed.py",
    "tools/hcsn/fixed_upper_pilot_20261222/PROTOCOL.json",
    "tools/hcsn/fixed_upper_history_probe_20261222/run_seed.py",
    "tools/hcsn/fixed_upper_history_probe_20261222/PROTOCOL.json",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    require(path.is_file() and not path.is_symlink(), "expected regular file: " + str(path))
    return path.read_bytes()


def new_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def build(args):
    require(not args.out.exists(), "build output must be a new directory")
    require(len(args.commit) == 40 and all(c in "0123456789abcdef" for c in args.commit),
            "use a full frozen Git commit")
    require(args.commit == FROZEN_COMMIT, "history probe requires its reviewed frozen commit")
    files = {}
    for name in SOURCE_FILES:
        raw = regular(args.repo / name)
        frozen = subprocess.run(["git", "-C", str(args.repo), "show", args.commit + ":" + name],
                                capture_output=True, check=True, timeout=90).stdout
        require(raw == frozen, "working source differs from frozen commit: " + name)
        raw.decode("utf-8")
        files[name] = raw
    require(sha(files[SOURCE_FILES[-1]]) == PROTOCOL_SHA, "scientific protocol changed")
    for name in ("DATA.npz", "DATA_MANIFEST.json"):
        files["data/" + name] = regular(args.data / name)
    data_manifest = json.loads(files["data/DATA_MANIFEST.json"])
    require(data_manifest["protocol_sha256"] == PILOT_PROTOCOL_SHA, "original data protocol changed")
    require(sha(files["data/DATA.npz"]) == "511c6e1573c8a848ebfcdda27d554e68e157d7a7344fbf02154ab9837f7ec26c",
            "frozen public data changed")
    require(sha(files["data/DATA_MANIFEST.json"]) == "5df39b22cbfdfd1cdc625d47ca1b542bdf39717770234fb8c19d917bbb8b0737",
            "frozen public data manifest changed")
    require(data_manifest["data_sha256"] == sha(files["data/DATA.npz"]), "data identity changed")
    require(set(data_manifest["arrays"]) == {
        split + "_" + kind for split in ("fit", "development") for kind in ("x", "y", "ids")
    }, "unexpected data arrays")
    metadata = {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in files.items()}
    bundle = io.BytesIO()
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (2026, 12, 22, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100600 << 16
            archive.writestr(info, files[name])
    payload = bundle.getvalue()
    template = '''"""Frozen HCSN fixed-H history probe; public UCI PenDigits data only.
Data: Alpaydin and Alimoglu (1996), DOI 10.24432/C5MG6K, CC BY 4.0.
"""
import base64, hashlib, io, json, os
from pathlib import Path
import shutil, subprocess, sys, time, traceback, zipfile
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
SEED = SEED_LITERAL
EXPECTED = METADATA_LITERAL
root = Path.cwd() / ("fixed_h_history_seed_" + str(SEED))
artifact = root / "result" / ("HISTORY_SEED_" + str(SEED) + ".zip")
target = Path.cwd() / artifact.name
captured = {"stdout": b"", "stderr": b""}
child_exit, child_status, wrapper_error = None, "not_started", None
fresh_root, retained, target_owned = False, False, False
started = time.monotonic()
try:
    RAW = base64.b64decode(PAYLOAD_LITERAL, validate=True)
    assert hashlib.sha256(RAW).hexdigest() == BUNDLE_SHA_LITERAL
    root.mkdir(mode=0o700)
    fresh_root = True
    with zipfile.ZipFile(io.BytesIO(RAW)) as archive:
        assert len(archive.infolist()) == len(EXPECTED)
        assert set(archive.namelist()) == set(EXPECTED)
        for name in sorted(EXPECTED):
            raw = archive.read(name)
            assert len(raw) == EXPECTED[name]["bytes"]
            assert hashlib.sha256(raw).hexdigest() == EXPECTED[name]["sha256"]
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
    command = [sys.executable, str(root / "tools/hcsn/fixed_upper_history_probe_20261222/run_seed.py"),
               "--seed", str(SEED), "--data", str(root / "data"), "--out", str(root / "result"),
               "--protocol-sha256", PROTOCOL_SHA_LITERAL, "--frozen-commit", FROZEN_COMMIT_LITERAL]
    child_status = "started"
    try:
        result = subprocess.run(command, check=False, capture_output=True,
                                timeout=max(1., 585. - (time.monotonic() - started)))
        captured = {"stdout": result.stdout, "stderr": result.stderr}
        child_exit = result.returncode
        child_status = "exited"
    except subprocess.TimeoutExpired as error:
        captured = {"stdout": error.stdout or b"", "stderr": error.stderr or b""}
        child_status = "wrapper_timeout_child_terminated"
        raise
except BaseException as error:
    wrapper_error = {"type": type(error).__name__, "message": str(error)[:4096],
                     "traceback": traceback.format_exc()[-16384:]}
finally:
    bounded = {name: (raw if len(raw) <= 65536 else raw[:32768] + raw[-32768:])
               for name, raw in captured.items()}
    if fresh_root and artifact.is_file() and not artifact.is_symlink():
        try:
            assert artifact.stat().st_size <= 16777216
            with artifact.open("rb") as src, target.open("xb") as dst:
                target_owned = True
                shutil.copyfileobj(src, dst)
            retained = True
        except BaseException as error:
            wrapper_error = {"type": type(error).__name__, "message": str(error)[:4096],
                             "traceback": traceback.format_exc()[-16384:]}
            if target_owned:
                target.unlink()
    if not retained:
        failure = {"schema": "hepta.hcsn.fixed-H.history-probe-wrapper-failure.v1", "seed": SEED,
                   "status": "wrapper_failure", "scientific_success": False,
                   "child_status": child_status, "child_exit_code": child_exit,
                   "wrapper_error": wrapper_error, "runner_artifact_missing": not artifact.is_file(),
                   "bundle_sha256": BUNDLE_SHA_LITERAL, "elapsed_seconds": time.monotonic() - started,
                   "logs": {name: {"total_bytes": len(raw), "retained_bytes": len(bounded[name]),
                                    "sha256": hashlib.sha256(raw).hexdigest(),
                                    "truncated": len(raw) > 65536,
                                    "retention": "whole when <=65536; otherwise first32768 and last32768"}
                            for name, raw in captured.items()}}
        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("WRAPPER_FAILURE.json", json.dumps(failure, indent=2, allow_nan=False))
            for name, raw in bounded.items():
                archive.writestr(name + ".log", raw)
    for name, stream in (("stdout", sys.stdout), ("stderr", sys.stderr)):
        stream.write(bounded[name].decode("utf-8", errors="replace"))
        stream.flush()
    print(json.dumps({"seed": SEED, "artifact": target.name, "bytes": target.stat().st_size,
                      "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                      "child_exit_code": child_exit, "child_status": child_status,
                      "runner_artifact_retained": retained, "wrapper_error": wrapper_error}), flush=True)
sys.exit(0 if retained and child_exit == 0 and wrapper_error is None else 1)
'''
    sources = {}
    for seed in SEEDS:
        source = template.replace("SEED_LITERAL", str(seed))
        source = source.replace("PROTOCOL_SHA_LITERAL", repr(PROTOCOL_SHA))
        source = source.replace("FROZEN_COMMIT_LITERAL", repr(FROZEN_COMMIT))
        source = source.replace("PAYLOAD_LITERAL", repr(base64.b64encode(payload).decode("ascii")))
        source = source.replace("BUNDLE_SHA_LITERAL", repr(sha(payload)))
        source = source.replace("METADATA_LITERAL", repr(metadata)).encode("utf-8")
        require(len(source) <= 262144, "embedded source exceeds Colab limit")
        compile(source, "seed_" + str(seed) + ".py", "exec")
        sources[seed] = source
    args.out.mkdir(mode=0o700, parents=True)
    for seed, source in sources.items():
        with (args.out / ("seed_" + str(seed) + ".py")).open("xb") as stream:
            stream.write(source)
    manifest = {"schema": "hepta.hcsn.fixed-H.history-probe-cloud-package.v1", "commit": args.commit,
                "protocol_sha256": PROTOCOL_SHA, "bundle_sha256": sha(payload),
                "bundle_bytes": len(payload), "files": metadata, "profile": PROFILE,
                "entry_sha256": ENTRY_SHA, "tasks": [
                    {"seed": seed, "request_id": "hcsn-c0011f66-fixedh-history-probe-20261222-s" + str(seed) + "-v2",
                     "account": ACCOUNTS[seed], "source": "seed_" + str(seed) + ".py",
                     "source_sha256": sha(sources[seed]), "source_bytes": len(sources[seed]),
                     "artifact": "HISTORY_SEED_" + str(seed) + ".zip"} for seed in SEEDS]}
    new_json(args.out / "CLOUD_PACKAGE.json", manifest)
    print(json.dumps({"manifest": str(args.out / "CLOUD_PACKAGE.json"),
                      "manifest_sha256": sha(regular(args.out / "CLOUD_PACKAGE.json")),
                      "bundle_bytes": len(payload), "source_bytes": len(sources[SEEDS[0]]),
                      "cloud_action_performed": False}))


def record_from(payload, request_id):
    if isinstance(payload, dict):
        if payload.get("request_id") == request_id and "state" in payload:
            return payload
        for value in payload.values():
            found = record_from(value, request_id)
            if found is not None:
                return found
    return None


def action(args):
    manifest_raw = regular(args.package / "CLOUD_PACKAGE.json")
    require(sha(manifest_raw) == args.manifest_sha256, "cloud package manifest changed")
    manifest = json.loads(manifest_raw)
    require(manifest["commit"] == FROZEN_COMMIT, "history package frozen commit differs")
    require(manifest["protocol_sha256"] == PROTOCOL_SHA and manifest["profile"] == PROFILE,
            "unexpected scientific protocol or resource profile")
    tasks = [task for task in manifest["tasks"] if task["seed"] == args.seed]
    require(len(tasks) == 1, "missing or duplicate seed")
    task = tasks[0]
    require(task["account"] == ACCOUNTS[args.seed], "fixed account assignment differs")
    require(task["request_id"] == "hcsn-c0011f66-fixedh-history-probe-20261222-s" + str(args.seed) + "-v2",
            "fixed request identity differs")
    require(sha(regular(ENTRY)) == ENTRY_SHA, "installed compute entry changed; inspect it first")
    source = args.package / task["source"]
    require(sha(regular(source)) == task["source_sha256"] and source.stat().st_size <= 262144,
            "frozen source changed")
    args.receipts.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not args.receipts.is_symlink(), "receipt directory cannot be a symlink")
    suffix = args.action if args.action in ("plan", "execute") else args.action + "-" + str(time.time_ns())
    stem = args.receipts / (task["request_id"] + "-" + suffix)
    argv = [str(ENTRY), args.action, "--request-id", task["request_id"]]
    if args.action == "plan":
        argv += ["--provider", "colab", "--account", task["account"], "--accelerator", "cpu",
                 "--timeout", "600", "--source", str(source.resolve()), "--artifact", task["artifact"],
                 "--colab-resource-profile", PROFILE, "--json"]
    elif args.action == "collect":
        argv += ["--max-bytes", "33554432"]
    new_json(stem.with_suffix(".started.json"), {
        "argv": argv, "started_unix_ns": time.time_ns(), "manifest_sha256": args.manifest_sha256,
        "automatic_retry": False, "task": task})
    timeout = {"plan": 300, "execute": 1200, "inspect": 240, "collect": 600}[args.action]
    started = time.monotonic()
    try:
        result = subprocess.run(argv, capture_output=True, timeout=timeout, check=False)
        stdout, stderr, code = result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code = error.stdout or b"", error.stderr or b"", None
    for name, raw in (("stdout", stdout), ("stderr", stderr)):
        with stem.with_suffix("." + name).open("xb") as stream:
            stream.write(raw)
    try:
        payload = json.loads(stdout)
    except (ValueError, UnicodeDecodeError):
        payload = None
    record = record_from(payload, task["request_id"]) or {}
    release = record.get("receipts", {}).get("release", {})
    summary = {"request_id": task["request_id"], "action": args.action,
               "requested_account": task["account"], "account": record.get("account"),
               "exit_code": code, "elapsed_seconds": time.monotonic() - started,
               "router_state": record.get("state"), "outcome": record.get("outcome"),
               "release_phase": release.get("phase"), "release_blocker": record.get("release_blocker"),
               "outputs": record.get("outputs", {}), "stdout_bytes": len(stdout),
               "stdout_sha256": sha(stdout), "stderr_bytes": len(stderr), "stderr_sha256": sha(stderr),
               "automatic_retry": False, "raw_response_retained_at": str(stem),
               "unknown_result": code is None or not record}
    new_json(stem.with_suffix(".result.json"), summary)
    print(json.dumps(summary, allow_nan=False))
    return 0 if code == 0 and record else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    builder = subs.add_parser("build")
    builder.add_argument("--repo", type=Path, required=True)
    builder.add_argument("--data", type=Path, required=True)
    builder.add_argument("--out", type=Path, required=True)
    builder.add_argument("--commit", required=True)
    for verb in ("plan", "execute", "inspect", "collect"):
        sub = subs.add_parser(verb)
        sub.add_argument("--package", type=Path, required=True)
        sub.add_argument("--manifest-sha256", required=True)
        sub.add_argument("--receipts", type=Path, required=True)
        sub.add_argument("--seed", type=int, choices=SEEDS, required=True)
    args = parser.parse_args()
    return build(args) if args.action == "build" else action(args)


if __name__ == "__main__":
    sys.exit(main())
