"""Rebuild the already-frozen cloud source bytes; never choose a new date or run configuration."""
from pathlib import Path
import argparse
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
PREV = ROOT.parent / "wsp_scan_backprop_comparison_20261221_a467"


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def reconstruct(output=None):
    protocol = json.loads((ROOT / "FROZEN_PROTOCOL.json").read_text())
    original = ROOT / "freeze.py"
    assert pin(original.read_bytes()) == protocol["freeze_source"]
    tree = ast.parse(original.read_text())
    dictionaries = {node.targets[0].id: node.value for node in ast.walk(tree)
                    if isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Dict)}
    common_order = [ast.literal_eval(k) for k in dictionaries["common"].keys]
    extra_order = [ast.literal_eval(k) for k in dictionaries["frozen"].keys if k is not None]
    common = {k: protocol["common"][k] for k in common_order}
    source_raw = (PREV / "SOURCE_MANIFEST.json").read_bytes()
    patch_raw = (PREV / "training_evidence/WSP_FIXED_PATCH.json").read_bytes()
    assert pin(source_raw) == common["source_manifest"]
    assert pin(patch_raw) == common["wsp_materialized_patch"]
    source, materialized = json.loads(source_raw), json.loads(patch_raw)
    patch = {"base_params_sha256": materialized["base_params_sha256"],
             "changed_tensors": [{k: item[k] for k in ("name", "indices", "before_hex", "after_hex")}
                                 for item in materialized["changed_tensors"]]}
    support, worker = (ROOT / "cloud_support.py").read_bytes(), (ROOT / "cloud_worker.py").read_bytes()
    assert pin(support) == common["support_source"] and pin(worker) == common["worker_source"]
    if output is not None:
        output.mkdir(exist_ok=False)
    results = []
    for row in protocol["trajectories"]:
        frozen = {**common, **{k: row[k] for k in extra_order}}
        raw = ("FROZEN = " + repr(frozen) + "\nSOURCE_MANIFEST = " + repr(source)
               + "\nWSP_PATCH = " + repr(patch) + "\n").encode() + support + b"\n" + worker
        assert pin(raw) == {k: row["source"][k] for k in ("bytes", "sha256")}
        ast.parse(raw)
        if output is not None:
            (output / Path(row["source"]["path"]).name).write_bytes(raw)
        results.append({"request_id": row["request_id"], **pin(raw)})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    print(json.dumps({"byte_exact_reconstructions": reconstruct(args.out)}, sort_keys=True))
