"""Archive original observation bytes without replaying any numerical operation."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import time

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
ROOT = BASE / "observability_complete_evidence_v1"
TREES = ("observability_train_controlled_v2", "observability_analysis_v1",
         "observability_future_v1", "structural_migration_v1_retry/source",
         "structural_migration_v1_retry/results/base")
SINGLES = ("cold_dynamics_v1_retry/prepared/EVENTS.npz",)


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as source:
        while part := source.read(1024 * 1024):
            result.update(part)
    return result.hexdigest()


def write_new(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output:
        output.write(content)
        output.flush()
        import os
        os.fsync(output.fileno())


def main():
    began = time.perf_counter()
    payload = json.load(sys.stdin)
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_workload_artifact_appeared")
    ROOT.mkdir(exist_ok=False)
    for relative, record in payload["provenance"].items():
        name = Path(relative)
        if name.is_absolute() or ".." in name.parts:
            raise ValueError("relative_provenance_name")
        content = record["text"].encode()
        if hashlib.sha256(content).hexdigest() != record["sha256"]:
            raise ValueError("provenance_pin")
        write_new(ROOT / "provenance" / name, content)
    paths = []
    for name in TREES:
        root = BASE / name
        if not root.is_dir() or root.is_symlink():
            raise ValueError("missing_original_tree:" + name)
        paths.extend(p for p in sorted(root.rglob("*")) if p.is_file())
    paths.extend(BASE / name for name in SINGLES)
    paths.extend(p for p in sorted((ROOT / "provenance").rglob("*")) if p.is_file())
    if len(paths) != len(set(paths)):
        raise ValueError("duplicate_member_path")
    members = []
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError("nonregular_member")
        members.append({"name": str(path.relative_to(BASE)),
                        "size": path.stat().st_size, "sha256": digest(path)})
    index = {"schema": "hepta.observability.complete-raw-evidence.v1",
             "members": members, "historical_unknown_job": "1a254f84d60-e37d-1b714",
             "historical_unknown_cost": "UNKNOWN", "new_numeric_steps": 0,
             "new_training_or_prediction": False}
    index_bytes = (json.dumps(index, indent=2, sort_keys=True) + "\n").encode()
    index_path = ROOT / "ARCHIVE_INDEX.json"
    write_new(index_path, index_bytes)
    archive_path = ROOT / "FULL_ARTIFACT.tar.gz"
    with archive_path.open("xb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w|") as archive:
                for path in paths + [index_path]:
                    info = archive.gettarinfo(str(path), arcname=str(path.relative_to(BASE)))
                    info.uid = info.gid = info.mtime = 0
                    info.uname = info.gname = ""
                    with path.open("rb") as content:
                        archive.addfile(info, content)
    expected = {row["name"]: row for row in members}
    expected[str(index_path.relative_to(BASE))] = {
        "size": len(index_bytes), "sha256": hashlib.sha256(index_bytes).hexdigest()}
    observed = set()
    with tarfile.open(archive_path, "r:gz") as archive:
        for entry in archive:
            if not entry.isfile() or entry.name not in expected or entry.name in observed:
                raise ValueError("archive_member_identity")
            content = archive.extractfile(entry).read()
            row = expected[entry.name]
            if len(content) != row["size"] or hashlib.sha256(content).hexdigest() != row["sha256"]:
                raise ValueError("archive_member_bytes")
            observed.add(entry.name)
    if observed != set(expected):
        raise ValueError("incomplete_archive")
    for path, row in zip(paths, members):
        if path.stat().st_size != row["size"] or digest(path) != row["sha256"]:
            raise ValueError("original_changed_during_archive")
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_workload_artifact_appeared_after_archive")
    result = {"schema": "hepta.observability.archive-completion.v1",
              "archive": str(archive_path), "archive_bytes": archive_path.stat().st_size,
              "archive_sha256": digest(archive_path), "index_sha256": digest(index_path),
              "complete_members_verified": len(observed),
              "original_file_bytes": sum(row["size"] for row in members),
              "original_unknown_directory_absent": True,
              "historical_execution_and_cost": "UNKNOWN",
              "new_numeric_steps": 0, "new_fit_or_evaluation": False,
              "seconds": time.perf_counter() - began}
    write_new(ROOT / "COMPLETE.json", (json.dumps(result, indent=2) + "\n").encode())
    print(json.dumps(result))


if __name__ == "__main__":
    main()
