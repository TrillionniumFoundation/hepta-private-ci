"""Archive complete K20 step journal, costs, final gradients and original lineage."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import time

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCES = (BASE / "functional_block_K20_TRAIN_continuation_v1",)
ROOT = BASE / "functional_block_K20_TRAIN_complete_v1"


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


def verify_step_journal():
    began = time.perf_counter()
    source = SOURCES[0]
    manifest = json.loads((source / "SOURCE.json").read_text())
    for name, expected in manifest["files"].items():
        if digest(source / "source" / name) != expected["sha256"]:
            raise ValueError("executed_source_pin")
    root = source / "results"
    expected = json.loads((root / "MANIFEST.json").read_text())
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and p != root / "MANIFEST.json"}
    if actual != set(expected):
        raise ValueError("complete_K20_result_roster")
    for name, entry in expected.items():
        p = root / name
        if p.stat().st_size != entry["bytes"] or digest(p) != entry["sha256"]:
            raise ValueError("complete_K20_result_bytes")
    result = json.loads((root / "RESULTS.json").read_text())
    steps, checkpoints = 0, 0
    for row in result["rows"]:
        directory = root / f"{row['seed']}__{row['model']}"
        prior = digest(directory / "initial/MANIFEST.json")
        if prior != row["initial_checkpoint"]["manifest_sha256"]:
            raise ValueError("initial_checkpoint_receipt")
        checkpoints += 1
        for event in row["steps"]:
            step = directory / f"cycle{event['cycle']:02d}_{event['block']}"
            intent = json.loads((step / "INTENT.json").read_text())
            recorded = json.loads((step / "RECORD.json").read_text())["record"]
            compare = {k: v for k, v in event.items() if k not in ("checkpoint", "cost_delta_with_seal")}
            if intent["previous_checkpoint_sha256"] != prior or recorded != compare:
                raise ValueError("durable_step_chain_or_metadata")
            prior = digest(step / "MANIFEST.json")
            if prior != event["checkpoint"]["manifest_sha256"]:
                raise ValueError("step_checkpoint_receipt")
            steps += 1
            checkpoints += 1
        final = directory / "final"
        if json.loads((final / "INTENT.json").read_text())["previous_checkpoint_sha256"] != prior:
            raise ValueError("final_checkpoint_chain")
        if digest(final / "MANIFEST.json") != row["final_checkpoint"]["manifest_sha256"]:
            raise ValueError("final_checkpoint_receipt")
        checkpoints += 1
    if len(result["rows"]) != 8:
        raise ValueError("complete_eight_configurations")
    return {"source_files": len(manifest["files"]), "result_members": len(expected), "steps": steps,
        "checkpoints": checkpoints, "seconds": time.perf_counter() - began, "new_fits": 0, "new_future_arrays": 0}


def main():
    began = time.perf_counter()
    payload = json.load(sys.stdin)
    verified = verify_step_journal()
    ROOT.mkdir(exist_ok=False)
    for name, text in payload["provenance"].items():
        if Path(name).name != name:
            raise ValueError("provenance_name")
        write(ROOT / "provenance" / name, text.encode())
    files = sorted(p for source in SOURCES for p in source.rglob("*") if p.is_file())
    files += sorted((ROOT / "provenance").iterdir())
    records = [{"name": str(p.relative_to(BASE)), "size": p.stat().st_size, "sha256": digest(p)} for p in files]
    required = {
        "functional_block_K3_complete_v1": "f61e3e4cd1327153434054eed3050b0efe83b9ce6a2c9e850d0dc2f5d6894c28",
        "functional_block_K3_final_gradient_complete_v1": "20b376ae41183c16a5a106088b4073c7ca0ef60be05f36421bdc70d84d2d6ed2",
    }
    parents = {}
    for name, expected in required.items():
        parent = BASE / name / "COMPLETE.json"
        if digest(parent) != expected:
            raise ValueError("complete_parent_receipt")
        parents[name] = json.loads(parent.read_text())
    index = {"schema": "hepta.K20-complete-step-journal-and-gradient-archive.v1", "members": records,
        "required_complete_input_archives": parents, "journal_verification": verified,
        "input_archives_not_duplicated_in_this_derived_archive": True, "new_numeric_steps": 0}
    index_path = ROOT / "INDEX.json"
    write(index_path, (json.dumps(index, indent=2) + "\n").encode())
    files.append(index_path)
    full = archive(ROOT / "FULL_ARTIFACT.tar.gz", files)
    result = {"full_derived_artifact": full, "new_numeric_steps": 0,
        "seconds": time.perf_counter() - began, "index_sha256": digest(index_path), "journal_verification": verified}
    complete = ROOT / "COMPLETE.json"
    write(complete, (json.dumps(result, indent=2) + "\n").encode())
    small = archive(ROOT / "METADATA.tar.gz", [p for p in files if p.suffix != ".npz"] + [complete])
    print(json.dumps({**result, "metadata": small}))


if __name__ == "__main__":
    main()




