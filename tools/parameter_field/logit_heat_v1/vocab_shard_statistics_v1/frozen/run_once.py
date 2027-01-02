"""Freeze sources, then execute the declared synthetic suite at most once."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback

FILES = ("__init__.py", "core.py", "independent_oracle.py", "synthetic_suite.py",
         "run_once.py", "PROTOCOL.json", "README.md")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    temporary = path.with_suffix(path.suffix+".tmp")
    temporary.write_bytes(raw)
    temporary.replace(path)


def prepare(root):
    if (root/"FROZEN_MANIFEST.json").exists() or (root/"SCIENCE_STARTED.json").exists():
        raise FileExistsError("source already frozen or execution already started")
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    if protocol["scientific_executions"] != 1 or protocol["real_model_loads"] != 0:
        raise ValueError("declared synthetic-only protocol")
    frozen = root/"frozen"
    frozen.mkdir(exist_ok=False)
    records = []
    for name in FILES:
        raw = (root/name).read_bytes()
        if name.endswith(".py"):
            compile(raw, str(root/name), "exec")
        (frozen/name).write_bytes(raw)
        records.append({"path": name, "bytes": len(raw), "sha256": sha(raw)})
    manifest = {
        "schema": "hepta.vocab-shard.frozen.v1",
        "prepared_utc": datetime.now(timezone.utc).isoformat(),
        "scientific_executions_before_freeze": 0, "real_model_loads_before_freeze": 0,
        "files": records,
    }
    write_json(root/"FROZEN_MANIFEST.json", manifest)
    print(json.dumps(manifest, sort_keys=True))
    return 0


def verify(root):
    manifest_path = root/"FROZEN_MANIFEST.json"
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    if [record["path"] for record in manifest["files"]] != list(FILES):
        raise ValueError("exact frozen file set")
    for record in manifest["files"]:
        for path in (root/record["path"], root/"frozen"/record["path"]):
            data = path.read_bytes()
            if len(data) != record["bytes"] or sha(data) != record["sha256"]:
                raise ValueError("frozen source changed: "+str(path))
    return manifest, sha(raw)


def execute(root, frozen_commit):
    if len(frozen_commit) != 40 or any(x not in "0123456789abcdef" for x in frozen_commit):
        raise ValueError("actual published freeze commit SHA is required")
    manifest, digest = verify(root)
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    with (root/"SCIENCE_STARTED.json").open("x") as stream:
        json.dump({"frozen_git_commit": frozen_commit,
                   "started_utc": datetime.now(timezone.utc).isoformat()}, stream, sort_keys=True)
        stream.write("\n")
    output = root/"run_0001"
    output.mkdir(exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    report = {
        "schema": "hepta.vocab-shard.synthetic-result.v1", "status": "running",
        "frozen_git_commit": frozen_commit, "frozen_manifest_sha256": digest,
        "protocol_sha256": sha((root/"PROTOCOL.json").read_bytes()),
        "scientific_execution_index": 1, "real_model_loads": 0,
        "physical_jobs_executed": 0, "training_performed": False,
        "environment": {"python": sys.version, "platform": platform.platform()},
    }
    code = 2
    try:
        sys.path.insert(0, str(root))
        modules = [importlib.import_module(name) for name in ("core", "independent_oracle", "synthetic_suite")]
        if any(Path(module.__file__).resolve() != (root/(module.__name__+".py")).resolve() for module in modules):
            raise ValueError("actual imported source path")
        suite = modules[-1]
        if suite.GROUPS != protocol["groups"]:
            raise ValueError("frozen group list mismatch")
        report["suite"] = suite.run_suite()
        _, after = verify(root)
        report["frozen_source_unchanged"] = after == digest
        passed = (report["suite"]["group_count"] == len(protocol["groups"]) and
                  report["suite"]["failed"] == 0 and report["frozen_source_unchanged"])
        report["status"] = "passed_all_declared_synthetic_checks" if passed else "failed_checks_preserved"
        code = 0 if passed else 2
    except Exception as exc:
        report.update(status="failed_execution_preserved", exception=type(exc).__name__,
                      message=str(exc), traceback=traceback.format_exc())
    report["wall_seconds"] = time.perf_counter()-wall
    report["cpu_seconds"] = time.process_time()-cpu
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    report["soft_wall_limit_seconds"] = protocol["synthetic_soft_wall_limit_seconds"]
    report["soft_wall_limit_exceeded"] = report["wall_seconds"] > report["soft_wall_limit_seconds"]
    if report["soft_wall_limit_exceeded"]:
        report["status"] = "soft_wall_limit_exceeded_preserved"
        code = 2
    write_json(output/"result.json", report)
    print(json.dumps({"status": report["status"], "result": str(output/"result.json"),
                      "groups": report.get("suite", {}).get("group_count"),
                      "failed": report.get("suite", {}).get("failed"),
                      "wall_seconds": report["wall_seconds"]}, sort_keys=True))
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    command = commands.add_parser("run")
    command.add_argument("--frozen-commit", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    sys.exit(prepare(root) if args.command == "prepare" else execute(root, args.frozen_commit))
