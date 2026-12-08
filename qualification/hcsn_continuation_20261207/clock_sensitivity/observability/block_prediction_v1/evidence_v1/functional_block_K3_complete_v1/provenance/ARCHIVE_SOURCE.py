"""Preserve the failed K3 metadata, complete numerical arrays and no-fit recovery."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import time

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCES = (BASE / "functional_block_K3_TRAIN_v1", BASE / "functional_block_K3_metadata_recovery_v1")
ROOT = BASE / "functional_block_K3_complete_v1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())


def archive(path, files):
    records = {str(p.relative_to(BASE)): {"size": p.stat().st_size, "sha256": digest(p)} for p in files}
    with path.open("xb") as raw:
        with tarfile.open(fileobj=raw, mode="w:gz") as target:
            for p in files:
                if p.is_symlink() or not p.is_file():
                    raise ValueError("nonregular_original")
                target.add(p, arcname=str(p.relative_to(BASE)), recursive=False)
        raw.flush()
        os.fsync(raw.fileno())
    with tarfile.open(path, "r:gz") as check:
        if len(check.getmembers()) != len(records):
            raise ValueError("complete_member_count")
        for member in check:
            content = check.extractfile(member).read()
            expected = records.pop(member.name)
            if len(content) != expected["size"] or hashlib.sha256(content).hexdigest() != expected["sha256"]:
                raise ValueError("member_bytes")
    if records:
        raise ValueError("missing_member")
    return {"path": str(path), "size": path.stat().st_size, "sha256": digest(path), "members": len(files)}


def main():
    began = time.perf_counter()
    payload = json.load(sys.stdin)
    ROOT.mkdir(exist_ok=False)
    for name, text in payload["provenance"].items():
        if Path(name).name != name:
            raise ValueError("provenance_name")
        write(ROOT / "provenance" / name, text.encode())
    files = sorted(p for source in SOURCES for p in source.rglob("*") if p.is_file())
    files += sorted((ROOT / "provenance").iterdir())
    records = [{"name": str(p.relative_to(BASE)), "size": p.stat().st_size, "sha256": digest(p)} for p in files]
    required = {
        "supervised_coefficient_basis_complete_v1": "fd204a613753b0b86e759a228e31c1084354e52c4571d2923d9ba63ab531b427",
        "supervised_coefficient_TRAIN_diagnostic_complete_v1": "548713d561b37a01b471dc5eee52684f33e67a1c10c97ec8e1406a6d104d9917",
    }
    parents = {}
    for name, expected in required.items():
        parent = BASE / name / "COMPLETE.json"
        if digest(parent) != expected:
            raise ValueError("complete_parent_receipt")
        parents[name] = json.loads(parent.read_text())
    index = {"schema": "hepta.K3-failed-metadata-and-complete-array-recovery-archive.v1", "members": records,
        "required_complete_input_archives": parents,
        "input_archives_not_duplicated_in_this_derived_archive": True, "new_numeric_steps": 0}
    index_path = ROOT / "INDEX.json"
    write(index_path, (json.dumps(index, indent=2) + "\n").encode())
    files.append(index_path)
    full = archive(ROOT / "FULL_ARTIFACT.tar.gz", files)
    result = {"full_derived_artifact": full, "new_numeric_steps": 0,
        "seconds": time.perf_counter() - began, "index_sha256": digest(index_path)}
    complete = ROOT / "COMPLETE.json"
    write(complete, (json.dumps(result, indent=2) + "\n").encode())
    small = archive(ROOT / "METADATA.tar.gz", [p for p in files if p.suffix != ".npz"] + [complete])
    print(json.dumps({**result, "metadata": small}))


if __name__ == "__main__":
    main()




