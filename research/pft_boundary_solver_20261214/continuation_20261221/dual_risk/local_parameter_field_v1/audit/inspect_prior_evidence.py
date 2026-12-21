"""Read-only inventory of prior actual evidence and inspected execution semantics.

This script hashes fixed sources and extracts already published results. It does
not import the execution helpers, load arrays, tokenize data, fit or call a model.
The recorded AST excerpts identify review locations; they are not a formal proof
that a new adapter obeys the proposed acceptance contract.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path


SOURCES = {
    "fresh64/runtime.py": (
        "ActualModel.observation", "ActualModel.teacher", "ActualModel.greedy",
        "snapshot_all", "restore_all", "installation_arrays"),
    "fresh64/evidence.py": ("panel_metrics", "path_metrics", "compact_actual", "parent_statistics"),
    "direct_nll_actual_v1/run_actual.py": ("evaluate_arm", "execute", "bootstrap"),
    "direct_nll_actual_v1/analysis/verify_results.py": ("verify_arm", "verify_parent"),
    "direct_nll_actual_v1/fp32_protection_diagnostic/diagnose.py": ("decode_word", "analyze_arm"),
}
PUBLIC_RUNS = (
    ("first_fixed_head", "fresh64/actual_v1",
     "3af3baede63192f27785f34910ab2fb9fed121c86c05f5c0106680f435658f1e"),
    ("second_fixed_head", "direct_nll_actual_v1/actual_v1",
     "60c5009aa25808d7c8de3ef6c35dbadd635d5a81e967b8afb693613715e972d5"),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_json(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def functions(tree):
    result = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            result[node.name] = node
        if isinstance(node, ast.ClassDef):
            for method in node.body:
                if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    result[node.name + "." + method.name] = method
    return result


def source_record(base, relative, names):
    raw = (base / relative).read_bytes()
    source = raw.decode("utf-8")
    nodes = functions(ast.parse(source))
    selected = {}
    for name in names:
        node = nodes[name]
        conditions = [ast.unparse(item.test) for item in ast.walk(node)
                      if isinstance(item, ast.If) and any(isinstance(child, ast.Break)
                                                       for child in ast.walk(item))]
        selected[name] = {"first_line": node.lineno, "last_line": node.end_lineno,
                          "break_conditions": conditions,
                          "source_segment_sha256": sha(ast.get_source_segment(source, node).encode())}
    return {"sha256": sha(raw), "bytes": len(raw), "review_locations": selected}


def prior_run(base, identifier, relative, expected_manifest):
    folder = base / relative
    raw_manifest = (folder / "PUBLIC_ARTIFACTS.json").read_bytes()
    if sha(raw_manifest) != expected_manifest:
        raise ValueError("prior public manifest changed: " + identifier)
    manifest = unique_json(raw_manifest)
    raw = (folder / "PUBLIC_RESULTS.json").read_bytes()
    if {"bytes": len(raw), "sha256": sha(raw)} != manifest["files"]["PUBLIC_RESULTS.json"]:
        raise ValueError("prior public result changed: " + identifier)
    result = unique_json(raw)
    arms = []
    for arm in result["arms"]:
        metrics = {}
        for panel in ("protection", "exposed96", "fresh64", "next64"):
            if panel in arm["metrics"]:
                metrics[panel] = {key: arm["metrics"][panel][key] for key in
                    ("rows", "mean_nll_change", "max_abs_nll_change", "max_logit_drift", "top1_changes")}
        arms.append({"id": arm["id"], "path_probability": arm["teacher_path"]["teacher_path_probability"],
                     "failed_gates": [name for name, value in arm["gates"].items() if value is False],
                     "scientific_success": arm["scientific_success"],
                     "parent_restored": arm["parent_restored"], "metrics": metrics})
    return {"path": relative, "public_manifest_sha256": expected_manifest,
            "public_result_sha256": sha(raw), "complete": result["complete"],
            "scientific_success": result["scientific_success"],
            "final_parent_restored": result["final_parent_restored"], "arms": arms,
            "cost_record": {key: result[key] for key in
                            ("wall_seconds", "cpu_seconds", "model_counts")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    base = args.base.resolve()
    records = {relative: source_record(base, relative, names) for relative, names in SOURCES.items()}
    runs = {name: prior_run(base, name, relative, expected) for name, relative, expected in PUBLIC_RUNS}
    result = {
        "schema": "pft.local-parameter-field.prior-evidence-review.v1",
        "status": "prior_execution_sources_and_public_results_inspected",
        "sources": records, "prior_actual_runs": runs,
        "review_observations": {
            "legacy_greedy_stops_on_first_wrong_target": True,
            "legacy_verifier_derives_greedy_from_teacher_statistics": True,
            "legacy_head_is_one_fixed_in_memory_matrix": True,
            "legacy_snapshot_checks_named_module_and_tensor_identities": True,
            "legacy_head_call_is_full_batch_before_metric_compression": True,
            "fresh64_and_next64_are_already_exposed": True,
            "new_adapter_source_reviewed": False,
        },
        "scope": "Static review observations are supported by the listed function locations; new code must be reviewed independently before freeze.",
        "models_loaded": 0, "model_calls": 0, "candidate_fits": 0,
        "npz_arrays_loaded": 0, "new_panel_source_reads": 0, "new_panel_tokenizations": 0,
        "new_adapter_execution": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"output": args.output.name, "bytes": args.output.stat().st_size,
                      "sha256": sha(args.output.read_bytes()), "prior_runs": len(runs),
                      "source_files": len(records), "new_panel_reads": 0}))


if __name__ == "__main__":
    main()
