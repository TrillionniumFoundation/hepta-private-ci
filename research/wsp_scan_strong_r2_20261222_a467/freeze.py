"""Freeze all public trajectories before any execution; no outcome-dependent configuration."""
from pathlib import Path
from datetime import datetime, timezone
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
PREV = ROOT.parent / "wsp_scan_backprop_comparison_20261221_a467"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, raw):
    with path.open("xb") as f:
        f.write(raw)
    return identity(raw)


def main():
    previous = json.loads((PREV / "FROZEN_PROTOCOL.json").read_text())
    source_raw = (PREV / "SOURCE_MANIFEST.json").read_bytes()
    patch_raw = (PREV / "training_evidence/WSP_FIXED_PATCH.json").read_bytes()
    source, original_patch = json.loads(source_raw), json.loads(patch_raw)
    assert identity(source_raw) == previous["source_manifest"]
    old_driver = (PREV / "run_public_scan_bp.py").read_bytes()
    assignments = [node for node in ast.parse(old_driver).body if isinstance(node, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "WSP_PATCH" for t in node.targets)]
    assert len(assignments) == 1 and original_patch == ast.literal_eval(assignments[0].value)
    assert original_patch["child_params_sha256"] == previous["published_wsp_child_params_sha256"]
    patch = {"base_params_sha256": original_patch["base_params_sha256"],
             "changed_tensors": [{k: item[k] for k in ("name", "indices", "before_hex", "after_hex")}
                                 for item in original_patch["changed_tensors"]]}
    support = (ROOT / "cloud_support.py").read_bytes()
    worker = (ROOT / "cloud_worker.py").read_bytes()
    common = {"schema": "hepta-scan-original-check-selector-r2-v1",
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": previous["source_commit"], "source_manifest": identity(source_raw),
        "parent_sha256": previous["parent_params_sha256"],
        "experience_sha256": previous["experience_sha256"],
        "forward_sha256": previous["original_forward_sha256"],
        "sealed_sha256": previous["historical_sealed_content_sha256"],
        "wsp_child_sha256": previous["published_wsp_child_params_sha256"],
        "wsp_materialized_patch": identity(patch_raw),
        "wsp_previous_input_record": previous["published_wsp_sparse_values"],
        "wsp_semantically_equal_previous_driver": identity(old_driver), "hf_revision": previous["HF_revision"],
        "hf_manifest_sha256": previous["HF_manifest_sha256"], "scan_commit": previous["SCAN_commit"],
        "checkpoints": [10, 30, 100, 300], "seed": 0,
        "compute_wall_seconds": 570, "controller_timeout_seconds": 600,
        "artifact_bytes_limit": 33554432, "work_directory_bytes_limit": 1073741824,
        "profile": "public-ml-600s-work1g-art32m-v1", "provider": "colab", "account": "qiqian",
        "accelerator": "T4", "public_inputs_only": True, "evaluation_batch": 128,
        "support_source": identity(support), "worker_source": identity(worker),
        "selector": "official JointPatchCheckOracle and choose_final; max S_joint, min changes, earliest query",
        "global_selector": "combine all eight check entries with lr_index*4+query_index; include unchanged base",
        "selection_information": "V_check and old_check only; original fixed 8-query budget per family",
        "checkpoint_serialization": "exact child values; differs from rounded-delta original CLI executor",
        "historical_evaluation": "previously exposed fixed test; no prospective holdout claim; no test-based selection",
        "source_metadata": "never rewrite archived schema or active index; independent driver",
        "planned_optimizer_updates": 3600, "planned_check_queries": 48,
        "failure_policy": "preserve partial snapshots and exact counters; reconcile original request identity before any next event",
        "cost_scope": "training, grammar labels, check queries, WSP previous discovery and this replay are separate"}
    families = [("seq_grad_full", [1e-3, 1e-2], 803975, 65),
                ("seq_grad_emb_head", [1e-3, 1e-2], 3079, 65),
                ("seq_grad_new_row", [1e-3, 1e-2], 128, 65),
                ("same257", [1e-3, 1e-2], 257, 65),
                ("f1_full", [1e-5, 1e-4], 803975, 65),
                ("rulegen_grad_full", [1e-3, 1e-2], 803975, 2065)]
    output = ROOT / "frozen"
    output.mkdir(exist_ok=False)
    records = []
    for family, rates, coordinates, rows in families:
        for index, lr in enumerate(rates):
            stem = family + "_lr" + str(index)
            frozen = {**common, "method": family, "lr": lr, "lr_index": index,
                      "permitted_coordinates": coordinates, "fit_rows": rows,
                      "score_fixed_wsp": family == "seq_grad_full" and index == 0,
                      "request_id": "wsp-scan-r2-a467-20261222-" + stem.replace("_", "-")}
            raw = ("FROZEN = " + repr(frozen) + "\nSOURCE_MANIFEST = " + repr(source)
                   + "\nWSP_PATCH = " + repr(patch) + "\n").encode() + support + b"\n" + worker
            ast.parse(raw)
            assert len(raw) <= 262144
            records.append({**frozen, "source": {"path": "frozen/" + stem + ".py",
                            **write(output / (stem + ".py"), raw)}})
    protocol = {"common": common, "trajectories": records,
                "freeze_source": identity(Path(__file__).read_bytes())}
    raw = (json.dumps(protocol, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    result = write(ROOT / "FROZEN_PROTOCOL.json", raw)
    print(json.dumps({"protocol": result, "requests": len(records),
                      "largest_source_bytes": max(x["source"]["bytes"] for x in records)}, sort_keys=True))


if __name__ == "__main__":
    main()
