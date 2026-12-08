"""Preserve complete shared-map diagnostics and their three input archives."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import time

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCES = (BASE / "shared_map_revealed_diagnostic_v1",)
ROOT = BASE / "shared_map_complete_v1"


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
        "learned_observation_complete_evidence_v1": "a1c93f78a86ab91efbf912084317a240cb49278e118d4c9999f070f0e4aa302e",
        "learned_observation_revealed_diagnostic_complete_v1": "a69c4259ea7f4dfc6895b062eaf64de93893842c9b892e483ccf653aed4e7f32",
        "conditional_cv_readout_complete_v1": "6b8145f7ac7f66a7d6245df4fb59bfecf51ce5f2d191bb1ea80c6e60d75bb81e",
    }
    parents = {}
    for name, expected in required.items():
        parent = BASE / name / "COMPLETE.json"
        if digest(parent) != expected:
            raise ValueError("complete_parent_receipt")
        parents[name] = json.loads(parent.read_text())
    index = {"schema": "hepta.shared-map-complete-archive.v1", "members": records,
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

