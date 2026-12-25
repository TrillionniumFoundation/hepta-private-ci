"""Rebuild every omitted terminal law from the delivered archive, once."""
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import signal
import stat
import subprocess
import sys
import time
import zipfile

ROOT = Path("/tmp/hepta-ndu-joint-cache-rebuild-f6da4ddb")
ARCHIVE = Path("/tmp/hepta-ndu-joint-f6da4ddb/delivery_v1/hepta-ndu-joint-20261220.zip")
EXPECTED_ZIP_SHA = "e94679e38ff2466fda46510e945f8756dac5a7e0fa6f51b9259a9f2f60498872"
EXPECTED_ZIP_BLOB = "0ab786b4f782a385646f0baaee7d4f11bb43c36e"
EXPECTED_MANIFEST_SHA = "8a06368ef22540f1817e9979ab40129091a89fa4fa17caf294afbcb725830469"
PREFIX = "hepta-ndu-joint-20261220"
PYTHON = Path("/tmp/hepta-ndu-joint-f6da4ddb-venv/bin/python")
SCRATCH = ROOT / "scratch"
WORK = SCRATCH / PREFIX
LOGS = ROOT / "logs"
RECEIPT = ROOT / "CACHE_REBUILD_RECEIPT.json"
CHUNK = 1024 * 1024

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def digest(path):
    n = path.stat().st_size
    sha = hashlib.sha256()
    blob = hashlib.sha1(("blob " + str(n) + "\0").encode("ascii"))
    count = 0
    with path.open("rb") as handle:
        for data in iter(lambda: handle.read(CHUNK), b""):
            sha.update(data); blob.update(data); count += len(data)
    if count != n:
        raise RuntimeError("file size changed while hashing")
    return {"bytes": count, "sha256": sha.hexdigest(), "git_blob_sha1": blob.hexdigest()}

def save():
    raw = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    temp = ROOT / "CACHE_REBUILD_RECEIPT.json.next"
    with temp.open("xb") as handle:
        handle.write(raw)
    os.replace(temp, RECEIPT)

def relative(value):
    parts = PurePosixPath(value).parts
    if not parts or PurePosixPath(value).is_absolute() or "/".join(parts) != value:
        raise ValueError("invalid archive relative path")
    if any(p in (".", "..") or p.startswith(".") for p in parts):
        raise ValueError("escaping or hidden archive path")
    return parts

started = time.perf_counter()
receipt = {
    "schema": "hepta.ndu.joint-digits.cache-rebuild-receipt.v1",
    "status": "started", "started_at_utc": timestamp(), "scope": "24 omitted terminal laws, one reconstruction attempt each",
    "verification_root": str(ROOT), "archive_input": str(ARCHIVE),
    "original_terminal_law_inputs_read": False, "training_or_tuning_performed": False,
    "interpreter_substitution": {"recipe_python": "python", "actual_python": str(PYTHON)},
    "execution_policy": {"sequential_cases": True, "intraop_threads": 2, "cpu_quota_percent": 200,
                         "per_case_timeout_seconds": 180, "source_modifications": False},
    "cases": [], "cleanup": {"attempted": False, "scratch_removed": False},
}
save()
exit_code = 1
try:
    if str(Path(sys.executable)) != str(PYTHON):
        raise RuntimeError("unexpected interpreter")
    import torch
    import numpy
    import scipy
    import sklearn
    import PIL
    receipt["environment"] = {
        "python": sys.version, "platform": platform.platform(), "machine": platform.machine(),
        "torch": str(torch.__version__), "numpy": numpy.__version__, "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__, "pillow": PIL.__version__,
        "joblib": importlib.metadata.version("joblib"),
        "threadpoolctl": importlib.metadata.version("threadpoolctl"),
        "torch_intraop_threads_on_driver_start": torch.get_num_threads(),
        "torch_interop_threads_on_driver_start": torch.get_num_interop_threads(),
        "cuda_available": torch.cuda.is_available(),
        "thread_environment": {k: os.environ.get(k) for k in (
            "OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")},
        "export_thread_control": "The archived evaluate.py calls torch.set_num_threads(2).",
    }
    identity = digest(ARCHIVE)
    if identity["sha256"] != EXPECTED_ZIP_SHA or identity["git_blob_sha1"] != EXPECTED_ZIP_BLOB:
        raise RuntimeError("delivery archive identity mismatch")
    receipt["archive_identity"] = identity
    SCRATCH.mkdir(mode=0o700)
    LOGS.mkdir(mode=0o700)
    with zipfile.ZipFile(ARCHIVE, "r") as archive:
        infos = archive.infolist()
        if len(infos) != 584 or len({i.filename for i in infos}) != len(infos):
            raise RuntimeError("archive member count or uniqueness mismatch")
        for item in infos:
            parts = relative(item.filename)
            if parts[0] != PREFIX or not stat.S_ISREG(item.external_attr >> 16):
                raise RuntimeError("unexpected archive member type or prefix")
            if parts[-1] == "terminal_law.npz":
                raise RuntimeError("omitted terminal law unexpectedly present as an input")
            destination = SCRATCH.joinpath(*parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as source, destination.open("xb") as target:
                shutil.copyfileobj(source, target, CHUNK)
    manifest_raw = (WORK / "ARCHIVE_MANIFEST.json").read_bytes()
    if hashlib.sha256(manifest_raw).hexdigest() != EXPECTED_MANIFEST_SHA:
        raise RuntimeError("archive manifest identity mismatch")
    manifest = json.loads(manifest_raw)
    checks = dict(manifest["files"])
    checks.update(manifest["generated_files"])
    for name, expected in checks.items():
        if digest(WORK.joinpath(*relative(name))) != expected:
            raise RuntimeError("extracted payload identity mismatch: " + name)
    receipt["extraction_verified_members"] = len(checks) + 1
    receipt["declared_source_commit"] = manifest["declared_source_commit"]
    omissions = json.loads((WORK / "OMITTED_FILES.json").read_bytes())["files"]
    if len(omissions) != 24 or omissions != manifest["omitted_terminal_laws"]:
        raise RuntimeError("omission list identity or count mismatch")
    evaluator_path = WORK / "run/external_evaluator.npz"
    evaluator_identity = digest(evaluator_path)
    receipt["saved_evaluator_identity"] = evaluator_identity
    receipt["source_identity"] = {name: value for name, value in checks.items() if name.startswith("src/")}
    receipt["status"] = "running"
    save()
    seen = set()
    child_env = dict(os.environ)
    for key in ("PYTHONPATH", "PYTHONHOME"):
        child_env.pop(key, None)
    child_env.update({"OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2",
                      "OPENBLAS_NUM_THREADS": "2", "NUMEXPR_NUM_THREADS": "2",
                      "PYTHONDONTWRITEBYTECODE": "1"})
    receipt["child_environment_policy"] = {
        "removed_names": ["PYTHONPATH", "PYTHONHOME"],
        "set_values": {k: child_env[k] for k in (
            "OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "PYTHONDONTWRITEBYTECODE")}}
    for index, entry in enumerate(omissions):
        pieces = relative(entry["omitted_path"])
        if len(pieces) != 6 or pieces[:2] != ("run", "exports") or pieces[-1] != "terminal_law.npz":
            raise RuntimeError("unexpected omission path")
        _, _, split, seed, arm, _ = pieces
        if split not in ("validation", "test") or seed not in ("1103", "2207", "3301") or arm not in (
                "controller_only", "supervised_controller", "joint", "joint_frozen_encoder"):
            raise RuntimeError("unexpected reconstruction case")
        if (split, seed, arm) in seen:
            raise RuntimeError("duplicate reconstruction case")
        seen.add((split, seed, arm))
        output = "rebuilt_terminal_laws/" + split + "/" + seed + "/" + arm
        expected_argv = [
            "python", "src/evaluate.py", "export",
            "--checkpoint", "run/training/seed_" + seed + "/" + arm + ".npz",
            "--inputs", "data/" + split + "_inputs.npz", "--train", "data/train.npz",
            "--evaluator", "run/external_evaluator.npz", "--seed", seed, "--output-dir", output]
        if entry["command_argv_from_archive_root"] != expected_argv or entry["rebuilt_path"] != output + "/terminal_law.npz":
            raise RuntimeError("recipe differs from the fixed omission command")
        command = [str(PYTHON)] + expected_argv[1:]
        record = {"index": index, "omitted_path": entry["omitted_path"],
                  "recipe_argv": expected_argv, "executed_argv": command,
                  "working_directory": str(WORK), "started_at_utc": timestamp(),
                  "expected": {k: entry[k] for k in ("bytes", "sha256", "git_blob_sha1")},
                  "passed": False, "timed_out": False}
        before = time.perf_counter()
        stdout_path = LOGS / ("%02d.stdout" % index)
        stderr_path = LOGS / ("%02d.stderr" % index)
        try:
            if not evaluator_path.is_file() or digest(evaluator_path) != evaluator_identity:
                raise RuntimeError("saved evaluator missing or changed; refusing a fitting fallback")
            with stdout_path.open("xb") as out, stderr_path.open("xb") as err:
                process = subprocess.Popen(command, cwd=WORK, env=child_env,
                                           stdout=out, stderr=err, start_new_session=True)
                try:
                    record["exit_code"] = process.wait(timeout=180)
                except subprocess.TimeoutExpired:
                    record["timed_out"] = True
                    os.killpg(process.pid, signal.SIGKILL)
                    record["exit_code"] = process.wait()
            new_law = WORK / entry["rebuilt_path"]
            if record["exit_code"] == 0 and new_law.is_file():
                record["observed"] = digest(new_law)
                record["comparisons"] = {key: record["observed"][key] == record["expected"][key]
                                          for key in ("bytes", "sha256", "git_blob_sha1")}
                original = json.loads((WORK.joinpath(*pieces[:-1]) / "manifest.json").read_bytes())
                rebuilt = json.loads((WORK / output / "manifest.json").read_bytes())
                record["input_identity_comparisons"] = {
                    key: original[key] == rebuilt[key] for key in (
                        "inputs_sha256", "checkpoint_sha256", "train_sha256",
                        "evaluator_sha256", "source_sha256")}
                record["saved_evaluator_bytes_unchanged"] = digest(evaluator_path) == evaluator_identity
                record["passed"] = (all(record["comparisons"].values()) and
                    all(record["input_identity_comparisons"].values()) and
                    record["saved_evaluator_bytes_unchanged"] and not record["timed_out"])
            else:
                record["error"] = "export failed or reconstructed terminal law is absent"
        except Exception as error:
            record["error"] = type(error).__name__ + ": " + str(error)
        record["wall_seconds"] = time.perf_counter() - before
        record["finished_at_utc"] = timestamp()
        record["logs"] = {name: {"path": str(path.relative_to(ROOT)), **digest(path)}
                          for name, path in (("stdout", stdout_path), ("stderr", stderr_path)) if path.exists()}
        receipt["cases"].append(record)
        save()
        print(json.dumps({"case": index, "split": split, "seed": seed, "arm": arm,
                          "exit_code": record.get("exit_code"), "passed": record["passed"],
                          "wall_seconds": record["wall_seconds"]}, sort_keys=True), flush=True)
    receipt["case_count"] = len(receipt["cases"])
    receipt["passed_cases"] = sum(case["passed"] for case in receipt["cases"])
    receipt["failed_cases"] = [case["omitted_path"] for case in receipt["cases"] if not case["passed"]]
    success = len(seen) == 24 and receipt["passed_cases"] == 24
    receipt["status"] = "passed" if success else "failed"
    if success:
        receipt["cleanup"]["attempted"] = True
        receipt["cleanup"]["new_scratch_file_count_before_removal"] = sum(p.is_file() for p in SCRATCH.rglob("*"))
        if ROOT.resolve() != ROOT or SCRATCH.parent != ROOT or SCRATCH.is_symlink():
            raise RuntimeError("cleanup ownership boundary mismatch")
        shutil.rmtree(SCRATCH)
        receipt["cleanup"]["scratch_removed"] = not SCRATCH.exists()
        receipt["cleanup"]["scope"] = "Only this verification's newly created scratch directory and regenerated caches."
        exit_code = 0
    else:
        receipt["cleanup"]["reason"] = "Failed reconstruction evidence is retained for inspection."
except BaseException as error:
    receipt["status"] = "failed"
    receipt["fatal_error"] = type(error).__name__ + ": " + str(error)
    exit_code = 1
finally:
    receipt["finished_at_utc"] = timestamp()
    receipt["wall_seconds"] = time.perf_counter() - started
    receipt["driver_identity"] = digest(Path(__file__))
    receipt["driver_exit_code"] = exit_code
    save()
print(json.dumps({"status": receipt["status"], "case_count": len(receipt["cases"]),
                  "passed_cases": sum(case["passed"] for case in receipt["cases"]),
                  "scratch_removed": receipt["cleanup"]["scratch_removed"],
                  "receipt_path": str(RECEIPT), "receipt_identity": digest(RECEIPT)}, sort_keys=True), flush=True)
raise SystemExit(exit_code)
