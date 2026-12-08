"""Read the exact existing cold archive; extract metadata, never decode a model."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tarfile
import time
import traceback

ARCHIVE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/cold_dynamics_complete_v1.tar.gz")
SIZE = 2_718_841
SHA = "9ba674a71afddc185bb6e75305aff025e6d58f57d31e6b562c0d1a8c655ec715"
OUTPUT = ARCHIVE.parent / "native_kinetics_original_cold_inspection_v1"
MAX_METADATA = 16 * 1024 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def encoded(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"


def run(cost):
    memory = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        fields = line.split()
        if fields[0] in ("MemTotal:", "MemAvailable:"):
            memory[fields[0].rstrip(":")] = int(fields[1]) * 1024
    capacity = {"memory_bytes": memory, "load_average": list(os.getloadavg()),
        "cpu_quota_percent": 25, "process_memory_max_bytes": 256 * 1024 * 1024,
        "known_parallel_parent_job": "1a256fb4923-e37d-1d916", "new_science_jobs": 0}
    write(OUTPUT / "CAPACITY.json", encoded(capacity))
    if memory.get("MemAvailable", 0) < 512 * 1024 * 1024:
        raise RuntimeError("insufficient observed capacity for the bounded metadata inspection")
    fd = os.open(ARCHIVE, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as source:
        before = os.fstat(source.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size != SIZE:
            raise ValueError("original complete archive file type/size differs")
        raw = source.read(SIZE + 1)
        after = os.fstat(source.fileno())
    cost["archive_bytes_read"] = len(raw)
    if len(raw) != SIZE or digest(raw) != SHA:
        raise ValueError("original complete archive SHA differs")
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError("original archive changed during the single-FD read")
    members, metadata, contexts = [], [], []
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        roster = archive.getmembers()
        if len(roster) > 4096 or sum(m.size for m in roster) > 128 * 1024 * 1024:
            raise ValueError("original tar expanded bounds")
        names = set()
        for member in roster:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or member.name in names or not (member.isfile() or member.isdir()):
                raise ValueError("original tar member identity/type")
            names.add(member.name)
            members.append({"name": member.name, "bytes": member.size, "regular": member.isfile()})
            if not member.isfile() or path.suffix != ".json":
                continue
            if member.size > MAX_METADATA or cost["metadata_bytes_read"] + member.size > MAX_METADATA:
                raise ValueError("original JSON metadata total exceeds fixed bound")
            handle = archive.extractfile(member)
            if handle is None:
                raise ValueError("missing original metadata stream")
            body = handle.read(member.size + 1)
            if len(body) != member.size:
                raise ValueError("original metadata extent")
            cost["metadata_bytes_read"] += len(body)
            write(OUTPUT / "original-json" / path, body)
            metadata.append({"member": member.name, "bytes": len(body), "sha256": digest(body)})
            value = json.loads(body)
            if isinstance(value, dict) and isinstance(value.get("models"), list):
                models = value["models"]
                selected = [model for model in models if isinstance(model, dict)
                            and model.get("backend") in ("tanh", "ordinary_tanh")]
                if selected:
                    contexts.append({"original_contract_member": member.name, "original_contract_sha256": digest(body),
                        "schema": value.get("schema"), "checkpoint_seconds": value.get("checkpoint_seconds"),
                        "all_model_ids": [model.get("id") if isinstance(model, dict) else model for model in models],
                        "complete_tanh_models": selected})
    write(OUTPUT / "MEMBER_INDEX.json", encoded({"original_archive": str(ARCHIVE), "bytes": SIZE,
        "sha256": SHA, "all_members": members, "original_json": metadata}))
    write(OUTPUT / "TANH_CONTEXTS.json", encoded({"contracts": contexts,
        "permission": "HISTORICAL_METADATA_ONLY", "model_array_decodes": 0,
        "note": "All contracts retained; no damaged/fault variant is silently selected as the valid base."}))
    packet = OUTPUT / "METADATA.tar.xz"
    selected_files = sorted(p for p in OUTPUT.rglob("*") if p.is_file())
    with packet.open("xb") as target:
        with tarfile.open(fileobj=target, mode="w:xz", preset=3) as archive:
            for path in selected_files:
                archive.add(path, arcname=path.relative_to(OUTPUT).as_posix(), recursive=False)
        target.flush()
        os.fsync(target.fileno())
    packed = packet.read_bytes()
    return {"original_archive": str(ARCHIVE), "archive_size": SIZE, "archive_sha256": SHA,
        "tar_members": len(members), "json_members": len(metadata),
        "tanh_contracts": [{"member": row["original_contract_member"], "sha256": row["original_contract_sha256"],
            "checkpoint_seconds": row["checkpoint_seconds"], "models": [{key: model.get(key)
                for key in ("id", "backend", "dt", "tick", "state_size", "tracks")}
                for model in row["complete_tanh_models"]]} for row in contexts],
        "metadata_packet": {"path": str(packet), "bytes": len(packed), "sha256": digest(packed)},
        "cost": cost, "numpy_imports": 0, "model_array_decodes": 0, "kernel_calls": 0,
        "head_fits": 0, "prefix_replays": 0, "adoption": "NO_ADOPTION"}


if __name__ == "__main__":
    began, cpu = time.perf_counter(), time.process_time()
    created = False
    cost = {"archive_bytes_read": 0, "metadata_bytes_read": 0}
    try:
        OUTPUT.mkdir(exist_ok=False)
        created = True
        write(OUTPUT / "INSPECTION_SOURCE.py", ORIGINAL_SOURCE)
        result = run(cost)
        result.update(status="COMPLETE_METADATA_INSPECTION", wall_seconds=time.perf_counter() - began,
                      cpu_seconds=time.process_time() - cpu)
        write(OUTPUT / "REPORT.json", encoded(result))
        print(json.dumps(result, allow_nan=False), flush=True)
    except BaseException:
        failure = {"traceback": traceback.format_exc(), "cost": cost,
            "wall_seconds": time.perf_counter() - began, "cpu_seconds": time.process_time() - cpu,
            "status": "FAILED_METADATA_ONLY", "model_array_decodes": 0, "kernel_calls": 0}
        if created:
            try:
                write(OUTPUT / "FAILURE.json", encoded(failure))
            except BaseException:
                failure["failure_archive_error"] = traceback.format_exc()
        print(json.dumps(failure), flush=True)
        raise
