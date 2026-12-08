"""Preserve complete PCA evidence and its original raw-state dependency, without fit."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import time

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
ROOT = BASE / "learned_observation_complete_evidence_v1"
TREES = ("learned_observation_basis_v1", "learned_observation_heads_v1",
         "learned_observation_fresh_future_v1")
DEPENDENCY = "observability_complete_evidence_v1/FULL_ARTIFACT.tar.gz"
DEPENDENCY_SHA = "c3a20a2c9bb026b929e8dee7e51701add9a77c93f6dd8cd7955bddc600470a89"


def digest_stream(source):
    hashed = hashlib.sha256()
    while part := source.read(1024 * 1024):
        hashed.update(part)
    return hashed.hexdigest()


def digest(path):
    with path.open("rb") as source:
        return digest_stream(source)


def write_new(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output:
        output.write(content)
        output.flush()
        os.fsync(output.fileno())


def main():
    began = time.perf_counter()
    payload = json.load(sys.stdin)
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")
    dependency = BASE / DEPENDENCY
    if dependency.stat().st_size != 56451437 or digest(dependency) != DEPENDENCY_SHA:
        raise ValueError("original_complete_dependency_pin")
    ROOT.mkdir(exist_ok=False)
    for relative, text in payload["provenance"].items():
        name = Path(relative)
        if name.is_absolute() or ".." in name.parts:
            raise ValueError("relative_provenance_path")
        write_new(ROOT / "provenance" / name, text.encode("utf-8"))
    paths = []
    for name in TREES:
        root = BASE / name
        if not root.is_dir() or root.is_symlink():
            raise ValueError("missing_original_tree:" + name)
        paths.extend(path for path in sorted(root.rglob("*")) if path.is_file())
    paths.extend(BASE / ("observability_complete_evidence_v1/" + name)
                 for name in ("FULL_ARTIFACT.tar.gz", "ARCHIVE_INDEX.json", "COMPLETE.json"))
    paths.extend(path for path in sorted((ROOT / "provenance").rglob("*")) if path.is_file())
    if len(paths) != len(set(paths)):
        raise ValueError("duplicate_member")
    members = []
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError("nonregular_member")
        members.append({"name": str(path.relative_to(BASE)), "size": path.stat().st_size,
                        "sha256": digest(path)})
    index = {"schema": "hepta.pca-observation.complete-raw-evidence.v1",
             "members": members, "archive_source_commit": payload["source_commit"],
             "nested_original_complete_archive": DEPENDENCY,
             "nested_archive_sha256": DEPENDENCY_SHA,
             "unknown_original_execution_cost": "UNKNOWN",
             "new_model_steps": 0, "new_training_or_evaluation": False}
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
        raw.flush()
        os.fsync(raw.fileno())
    expected = {row["name"]: row for row in members}
    expected[str(index_path.relative_to(BASE))] = {
        "size": len(index_bytes), "sha256": hashlib.sha256(index_bytes).hexdigest()}
    observed = set()
    with tarfile.open(archive_path, "r:gz") as archive:
        for entry in archive:
            if not entry.isfile() or entry.name not in expected or entry.name in observed:
                raise ValueError("archive_member_identity")
            row = expected[entry.name]
            if entry.size != row["size"] or digest_stream(archive.extractfile(entry)) != row["sha256"]:
                raise ValueError("archive_member_bytes")
            observed.add(entry.name)
    if observed != set(expected):
        raise ValueError("incomplete_archive")
    for path, row in zip(paths, members):
        if path.stat().st_size != row["size"] or digest(path) != row["sha256"]:
            raise ValueError("original_changed_during_archive")
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("unknown_original_artifact_appeared_after_archive")
    result = {"schema": "hepta.pca-observation.archive-completion.v1",
              "archive": str(archive_path), "archive_bytes": archive_path.stat().st_size,
              "archive_sha256": digest(archive_path), "index_sha256": digest(index_path),
              "complete_members_verified": len(observed),
              "original_file_bytes": sum(row["size"] for row in members),
              "nested_original_archive_fully_preserved": True,
              "original_unknown_directory_absent": True,
              "historical_execution_and_cost": "UNKNOWN",
              "new_model_steps": 0, "new_fit_or_evaluation": False,
              "seconds": time.perf_counter() - began}
    write_new(ROOT / "COMPLETE.json", (json.dumps(result, indent=2) + "\n").encode())
    directory_fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
