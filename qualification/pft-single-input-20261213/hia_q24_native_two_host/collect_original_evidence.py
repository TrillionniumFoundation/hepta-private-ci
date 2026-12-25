"""Read completed original evidence, package bytes; never import/load native code."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import os
import stat
import sys
import tarfile
import time

FREEZE = "a3cd756418fdf2485d2cddfb8dfe976ec2c281ecc4d67e1a9fc310013b3d2072"
PREFIX = "/run/user/1000/pft-hia-native-twohost-a3cd756418fd-91d79-"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read_stable(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        start = os.fstat(fd)
        if not stat.S_ISREG(start.st_mode) or start.st_nlink != 1:
            raise ValueError("not a singly linked regular file")
        parts = []
        while True:
            part = os.read(fd, 65536)
            if not part:
                break
            parts.append(part)
        end = os.fstat(fd)
    finally:
        os.close(fd)
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(start) != identity(end):
        raise ValueError("file changed while reading")
    raw = b"".join(parts)
    if len(raw) != start.st_size:
        raise ValueError("short read")
    return raw, ":".join(map(str, identity(start)))


def write_new(path, data):
    with path.open("xb", buffering=0) as stream:
        view = memoryview(data)
        while view:
            count = stream.write(view)
            if not count:
                raise OSError("zero-length write")
            view = view[count:]
        os.fsync(stream.fileno())


def main():
    host = sys.argv[1]
    if host not in ("rog", "ai395"):
        raise ValueError("unknown host role")
    declared_source_sha256 = sys.argv[2]
    phases = ["left", "aggregate"] if host == "rog" else ["right"]
    started = time.perf_counter_ns()
    files = {}
    data = {}
    checks = {}
    errors = []
    for phase in phases:
        root = Path(PREFIX + phase)
        freeze_raw, _ = read_stable(root / "freeze.json")
        freeze = json.loads(freeze_raw)
        checks[phase] = {"freeze_sha256": sha(freeze_raw), "freeze_matches": sha(freeze_raw) == FREEZE,
                         "files": {}, "driver_summary": None}
        if sha(freeze_raw) != FREEZE:
            raise ValueError("scientific freeze changed")
        for name in freeze["phase_files"][phase]:
            raw, version = read_stable(root / name)
            expected = freeze["files"][name]
            checks[phase]["files"][name] = {
                "bytes": len(raw), "sha256": sha(raw), "version": version,
                "matches": len(raw) == expected["bytes"] and sha(raw) == expected["sha256"]}
        selected = [root / name for name in
                    ("freeze.json", "native.so", "DEPLOY_INTENT.json", "DEPLOYMENT.json")]
        selected += [p for p in sorted((root / "run").rglob("*")) if p.is_file()]
        if phase == "aggregate":
            selected.append(root / "incoming_receipt_right.json")
        for path in selected:
            name = phase + "/" + path.relative_to(root).as_posix()
            try:
                raw, version = read_stable(path)
                data[name] = raw
                files[name] = {"bytes": len(raw), "sha256": sha(raw), "version": version}
            except Exception as exc:
                errors.append({"path": name, "type": type(exc).__name__, "message": str(exc)})
        summary = data.get(phase + "/run/driver_summary.json")
        if summary is not None:
            checks[phase]["driver_summary"] = json.loads(summary)
    manifest = {
        "schema": "pft-native-twohost-original-evidence-v1",
        "configured_host": host, "phases": phases, "scientific_freeze_sha256": FREEZE,
        "collector_source_sha256_declared": declared_source_sha256,
        "command_identity_bound_by_operator_request": True,
        "files": files, "post_run_frozen_file_checks": checks, "collection_errors": errors,
        "complete": not errors and all(c["freeze_matches"] and
                    all(v["matches"] for v in c["files"].values()) for c in checks.values()),
        "finished_unix_ns": str(time.time_ns()),
        "post_import_read_and_manifest_ns": time.perf_counter_ns() - started,
        "new_native_calls": 0, "scientific_jobs_restarted": 0,
    }
    manifest_raw = canonical(manifest) + b"\n"
    output = Path(PREFIX + "evidence-" + host)
    output.mkdir(exist_ok=False)
    write_new(output / "EVIDENCE_MANIFEST.json", manifest_raw)
    data["EVIDENCE_MANIFEST.json"] = manifest_raw
    memory = io.BytesIO()
    with tarfile.open(fileobj=memory, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, raw in sorted(data.items()):
            entry = tarfile.TarInfo(name)
            entry.size = len(raw)
            entry.mode = 0o600
            entry.mtime = 0
            entry.uid = entry.gid = 0
            entry.uname = entry.gname = ""
            archive.addfile(entry, io.BytesIO(raw))
    packed = gzip.compress(memory.getvalue(), compresslevel=9, mtime=0)
    write_new(output / "original_evidence.tar.gz", packed)
    print(canonical({
        "phase": "evidence_packaging_only", "configured_host": host,
        "archive_path": str(output / "original_evidence.tar.gz"),
        "archive_bytes": len(packed), "archive_sha256": sha(packed),
        "manifest_path": str(output / "EVIDENCE_MANIFEST.json"),
        "manifest_bytes": len(manifest_raw), "manifest_sha256": sha(manifest_raw),
        "files": len(files), "phases": phases, "complete": manifest["complete"],
        "new_native_calls": 0, "scientific_jobs_restarted": 0,
        "post_import_total_ns": time.perf_counter_ns() - started}).decode(), flush=True)
    return 0 if manifest["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
