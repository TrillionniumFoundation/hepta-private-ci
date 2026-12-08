"""Read-only archive of one complete original eight-endpoint QR bound pass."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import time

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCE = BASE / "functional_K20_QR_bound_components_v1"
ROOT = BASE / "functional_K20_QR_bound_components_complete_v1"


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


def verify_original():
    began = time.perf_counter()
    source = json.loads((SOURCE / "SOURCE.json").read_text())
    for name, expected in source["files"].items():
        if digest(SOURCE / "source" / name) != expected["sha256"]:
            raise ValueError("executed_source_pin")
    result = json.loads((SOURCE / "results/RESULTS.json").read_text())
    expected_files = {"SOURCE_AND_INPUTS.json", "RESULTS.json"}
    previous, arrays = None, 0
    for row in result["rows"]:
        name = f"{row['seed']}__{row['model']}"
        step = SOURCE / "results" / name
        if digest(step / "MANIFEST.json") != row["checkpoint"]["manifest_sha256"]:
            raise ValueError("original_checkpoint_receipt")
        manifest = json.loads((step / "MANIFEST.json").read_text())
        intent = json.loads((step / "INTENT.json").read_text())
        record = json.loads((step / "RECORD.json").read_text())
        if intent["previous_bound_checkpoint"] != previous:
            raise ValueError("original_checkpoint_chain")
        compare = {k: v for k, v in row.items() if k not in ("checkpoint", "cost_including_checkpoint", "seconds_including_checkpoint")}
        if record["record"] != compare:
            raise ValueError("complete_original_member_metadata")
        for leaf, expected in manifest["members"].items():
            if leaf not in ("INTENT.json", "RECORD.json", "ARRAYS.npz"):
                raise ValueError("registered_checkpoint_member")
            file = step / leaf
            if file.stat().st_size != expected["bytes"] or digest(file) != expected["sha256"]:
                raise ValueError("complete_original_member_bytes")
            expected_files.add(name + "/" + leaf)
        expected_files.add(name + "/MANIFEST.json")
        arrays += len(record["array_index"])
        previous = row["checkpoint"]["manifest_sha256"]
    observed_files = {str(p.relative_to(SOURCE / "results")) for p in (SOURCE / "results").rglob("*") if p.is_file()}
    if len(result["rows"]) != 8 or observed_files != expected_files:
        raise ValueError("full_eight_endpoint_result_roster")
    return {"source_files": len(source["files"]), "result_members": len(expected_files), "checkpoints": 8,
        "recorded_primary_arrays": arrays, "new_numeric_steps": 0, "seconds": time.perf_counter() - began}


def main():
    began = time.perf_counter()
    payload = json.load(sys.stdin)
    verified = verify_original()
    ROOT.mkdir(exist_ok=False)
    for name, text in payload["provenance"].items():
        if Path(name).name != name:
            raise ValueError("provenance_name")
        write(ROOT / "provenance" / name, text.encode())
    parent = BASE / "functional_K20_reduced_curvature_complete_v1/COMPLETE.json"
    if digest(parent) != payload["curvature_complete_sha256"]:
        raise ValueError("original_complete_curvature_parent")
    files = sorted(p for p in SOURCE.rglob("*") if p.is_file()) + sorted((ROOT / "provenance").iterdir())
    index = {"schema": "hepta.K20-QR-bound-components-complete-archive.v1",
        "members": [{"name": str(p.relative_to(BASE)), "size": p.stat().st_size, "sha256": digest(p)} for p in files],
        "required_complete_curvature": json.loads(parent.read_text()), "curvature_complete_sha256": digest(parent),
        "journal_verification": verified, "input_archives_not_duplicated": True, "new_numeric_steps": 0}
    index_path = ROOT / "INDEX.json"
    write(index_path, (json.dumps(index, indent=2) + "\n").encode())
    files.append(index_path)
    full = archive(ROOT / "FULL_ARTIFACT.tar.gz", files)
    result = {"full_derived_artifact": full, "new_numeric_steps": 0, "seconds": time.perf_counter() - began,
        "index_sha256": digest(index_path), "journal_verification": verified}
    complete = ROOT / "COMPLETE.json"
    write(complete, (json.dumps(result, indent=2) + "\n").encode())
    small = archive(ROOT / "METADATA.tar.gz", [p for p in files if p.suffix != ".npz"] + [complete])
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(fd)
    os.close(fd)
    print(json.dumps({**result, "metadata": small}))


if __name__ == "__main__":
    main()
