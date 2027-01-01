"""Bounded post-owner opaque-byte delivery; no process, model or ELF execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time

NAMESPACE = "pft971240-runtime-indexed152-actions-v1r2"
CAP = 160 << 20

def need(ok, code):
    if not ok: raise RuntimeError(code)

def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("interfaces", "model"), required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15: os.nice(15 - os.nice(0))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    need(re.fullmatch("[0-9]{1,20}", run_id) is not None, "RUN_ID")
    root = Path(os.environ["RUNNER_TEMP"]).resolve() / (NAMESPACE + "-" + run_id + "-" + args.mode)
    seal = {"schema": "pft.indexed152-actions.delivery.v1", "mode": args.mode,
            "run_id": run_id, "artifact_ready": False, "owner_completed": False,
            "members": [], "partial_downloads": [], "errors": [],
            "scientific_or_interface_calls": 0, "automatic_retry": False,
            "upload_terminal_still_required": True, "io": {"read_bytes": 0, "files_hashed": 0}}

    def identity(path, cap):
        need(time.monotonic() - start < 50, "DELIVERY_WALL")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "DELIVERY_TYPE_SIZE")
            h, count = hashlib.sha256(), 0
            while True:
                need(time.monotonic() - start < 50, "DELIVERY_WALL")
                block = os.read(fd, min(65536, cap + 1 - count))
                seal["io"]["read_bytes"] += len(block)
                if not block: break
                count += len(block); need(count <= cap, "DELIVERY_CAP")
                h.update(block)
            after = os.fstat(fd)
            key = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
            need(key(before) == key(after) and count == before.st_size, "DELIVERY_CHANGED")
            seal["io"]["files_hashed"] += 1
            return {"bytes": count, "sha256": h.hexdigest()}
        finally: os.close(fd)

    try:
        source = Path(__file__).resolve().parent
        fp = identity(source / "SOURCE_FREEZE_ACTIONS_V1.json", 65536)
        need(fp["sha256"] == args.freeze_sha256, "DELIVERY_SOURCE_FREEZE_PIN")
        freeze = json.loads((source / "SOURCE_FREEZE_ACTIONS_V1.json").read_bytes())
        need(freeze["schema"] == "pft.indexed152-actions.source-freeze.v1" and
             len(freeze["files"]) == 12, "DELIVERY_SOURCE_SCHEMA")
        for name, pin in freeze["files"].items():
            relative = Path(name)
            need(not relative.is_absolute() and ".." not in relative.parts, "DELIVERY_SOURCE_PATH")
            need(identity(source / relative, 1 << 20) == pin, "DELIVERY_SOURCE_IDENTITY")
        seal["source_freeze"] = fp
        need(root.is_dir() and not root.is_symlink() and root.resolve(strict=True) == root, "DELIVERY_ROOT")
        artifacts = root / "artifacts"
        receipt = artifacts / "RUN_RECEIPT.json"
        rp = identity(receipt, 512 << 10)
        doc = json.loads(receipt.read_bytes())
        need(doc["mode"] == args.mode and doc["actions_context"]["run_id"] == run_id and
             doc["terminal_unknown"] is False, "DELIVERY_KNOWN_OWNER")
        seal["owner_completed"] = doc.get("completed") is True
        seal["owner_status"] = doc.get("status")
        seal["receipt_identity"] = rp
        total = 0
        def walk_error(error): raise error
        for current, dirs, files in os.walk(artifacts, followlinks=False, onerror=walk_error):
            need(all(not (Path(current) / name).is_symlink() for name in dirs), "DELIVERY_DIRECTORY_LINK")
            for name in sorted(files):
                path = Path(current) / name
                need(len(seal["members"]) < 64 and not path.is_symlink(), "DELIVERY_ROSTER")
                pin = identity(path, CAP)
                total += pin["bytes"]
                # Reserve the duplicated bounded receipt and failure note in the
                # independent delivery artifact as well as this delivery seal.
                need(total + (512 << 10) + 131072 <= CAP, "DELIVERY_TOTAL")
                seal["members"].append({"path": path.relative_to(artifacts).as_posix(), **pin})
        seal["artifact_bytes"] = total
        seal["artifact_ready"] = True
        seal["full_scientific_archive"] = doc.get("archive", {}).get("promoted_fsynced") is True
    except BaseException as error:
        seal["errors"].append({"stage": "main_artifact", "type": type(error).__name__,
                               "code": str(error)[:128] if isinstance(error, RuntimeError) else None})
    try:
        parts = []
        env = root / "environment/pft971240-indexed152-exact-env-v1"
        for name in ("downloads", "wheelhouse", "assets"):
            folder = env / name
            if folder.is_dir() and not folder.is_symlink(): parts.extend(folder.glob("*.part"))
        need(len(parts) <= 1, "ONE_DOWNLOAD_PREFIX")
        for path in parts:
            need(not path.is_symlink(), "PART_LINK")
            pin = identity(path, 200 << 20)
            seal["partial_downloads"].append({"path": path.relative_to(root).as_posix(), **pin})
    except BaseException as error:
        seal["errors"].append({"stage": "environment_prefix", "type": type(error).__name__})
        seal["partial_downloads"] = []
    ru = resource.getrusage(resource.RUSAGE_SELF)
    seal["cost_before_encoding"] = {"wall_seconds": time.monotonic() - start,
        "user_seconds": ru.ru_utime, "system_seconds": ru.ru_stime, "peak_rss_kib": ru.ru_maxrss}
    seal["scope"] = "Byte hashes after the owning Actions process exited; no interface rerun or model execution. Failed known-terminal prefixes may be delivered without scientific success. UNKNOWN main archive is not accepted."
    raw = (json.dumps(seal, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 65536, "SEAL_CAP")
    if not root.exists(): root.mkdir(mode=0o700)
    need(root.is_dir() and not root.is_symlink(), "SEAL_ROOT")
    with (root / "DELIVERY_SEAL.json").open("xb") as f:
        need(f.write(raw) == len(raw), "SEAL_SHORT_WRITE")
        f.flush(); os.fsync(f.fileno())
    sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write("artifact_ready=" + str(seal["artifact_ready"]).lower() + "\n")
        f.write("owner_completed=" + str(seal["owner_completed"]).lower() + "\n")
        f.write("partials_ready=" + str(bool(seal["partial_downloads"])).lower() + "\n")
    return 0 if seal["artifact_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
