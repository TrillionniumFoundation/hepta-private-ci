"""Focused full-vocabulary stream equivalence; no Torch import or model calls."""
import ast
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import sys

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    source = Path(__file__).resolve().parent
    root = source.parent
    old_dir, cov = root / "probability_boundary", root / "covariance_margin"
    old = load("frozen_probability_metrics_review", old_dir / "run_model_experiment.py")
    streamed = load("streamed_probability_metrics_review", source / "bounded_metrics.py")
    numerical = load("probability_numeric_review", source / "probability_boundary.py")
    cov_reference = load("vectorized_covariance_metrics_review", cov / "compare_vectorized_reference.py")
    cov_tree = ast.parse((cov / "run_covariance_experiment.py").read_text())
    node = next(node for node in ast.walk(cov_tree) if isinstance(node, ast.FunctionDef) and node.name == "compare")
    scope = {"np": np, "logsumexp": cov_reference.logsumexp}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), "covariance-compare-only", "exec"), scope)
    cov_streamed = scope["compare"]
    records = []
    sources = [source / name for name in ["bounded_metrics.py", "run_model_experiment.py", "execute_registered.py",
        "probability_boundary.py", "PROTOCOL.json", "INPUT_SELECTION.json", "check_stream_equivalence_independent.py"]]
    sources += [cov / name for name in ["run_covariance_experiment.py", "execute_registered.py", "compare_vectorized_reference.py"]]
    sources += [old_dir / "run_model_experiment.py", old_dir / "SOURCE_FREEZE.json"]
    initial_hashes = {str(path.relative_to(root)): sha(path) for path in sources}

    def check(name, condition, **detail):
        assert bool(condition), name
        records.append({"name": name, "passed": True, **detail})

    def compare(a, b):
        assert a.keys() == b.keys()
        maximum, exact = 0.0, True
        def visit(x, y):
            nonlocal maximum, exact
            if isinstance(x, list):
                assert len(x) == len(y)
                for left, right in zip(x, y):
                    visit(left, right)
            elif isinstance(x, float):
                assert math.isfinite(x) and math.isfinite(y)
                delta = abs(x-y)
                maximum, exact = max(maximum, delta), exact and x == y
                assert delta <= 2e-14 * max(1., abs(x), abs(y)), (x, y)
            else:
                assert x == y
        for key in a:
            visit(a[key], b[key])
        return {"maximum_absolute_field_difference": maximum, "all_fields_exact": exact, "field_count": len(a)}

    rng = np.random.default_rng(6001220)
    selected = json.loads((source / "INPUT_SELECTION.json").read_text())
    case = next(case for case in selected["cases"] if case["id"] == "case_03")
    targets = np.asarray(case["target_tokens"], dtype=np.int64)
    writable = np.unique(targets)
    rows, vocabulary = len(targets), 50304
    parent = rng.standard_normal((rows, vocabulary), dtype=np.float32)
    parent *= np.float32(3)
    probabilities = np.full(rows, math.exp(math.log(0.95)/rows))
    boundary = np.concatenate([numerical.token_probability_boundary(parent[i:i+1], targets[i:i+1],
        writable, probabilities[i:i+1]).logit_target for i in range(rows)])
    candidate = parent.copy()
    candidate[:, writable] = (candidate[:, writable].astype(np.float64)+boundary).astype(np.float32)
    for name, perturbation in [("F32_installation", 0.), ("nonwritable_change", .25)]:
        candidate[:, -1] += np.float32(perturbation)
        check("probability_target_33x50304_"+name, True, **compare(
            old.target_metrics(parent, candidate, targets, probabilities, writable, boundary),
            streamed.target_metrics(parent, candidate, targets, probabilities, writable, boundary)))
    del parent, candidate, boundary

    for name, rows, reference, bounded in [
        ("probability_panel_64x50304", 64, old.panel_metrics, streamed.panel_metrics),
        ("covariance_panel_128x50304", 128, cov_reference.compare, cov_streamed)]:
        parent = rng.standard_normal((rows, vocabulary), dtype=np.float32)
        candidate = parent.copy()
        candidate[:, 17] += np.float32(.3)
        labels = rng.integers(0, vocabulary, size=rows)
        check(name, True, **compare(reference(parent, candidate, labels), bounded(parent, candidate, labels)))
        del parent, candidate
    parent = np.full((4, 11), float(2**60), dtype=np.float32)
    check("covariance_large_common_gauge", True, **compare(
        cov_reference.compare(parent, parent, np.zeros(4, dtype=np.int64)),
        cov_streamed(parent, parent, np.zeros(4, dtype=np.int64))))

    previous = json.loads((old_dir / "PROTOCOL.json").read_text())
    current = json.loads((source / "PROTOCOL.json").read_text())
    allowed = {"schema", "id", "case_ids", "case_roles", "total_target_lengths_including_eos", "execution_policy", "recovery"}
    differences = {key for key in previous.keys() | current.keys() if previous.get(key) != current.get(key)}
    check("scientific_protocol_unchanged", differences <= allowed, changed_fields=sorted(differences))
    old_selection = json.loads((old_dir / "INPUT_SELECTION.json").read_text())
    check("remaining_cases_and_algorithm_unchanged", selected["cases"] == old_selection["cases"][1:]
          and selected["arrays"] == old_selection["arrays"]
          and sha(source / "probability_boundary.py") == sha(old_dir / "probability_boundary.py"))
    old_freeze = json.loads((old_dir / "SOURCE_FREEZE.json").read_text())
    check("original_frozen_sources_unchanged", all(sha(old_dir / name) == expected for name, expected in old_freeze["files"].items()))
    attempt = old_dir / "model_results_v1"
    receipt = json.loads((attempt / "EXECUTION_RECEIPT.json").read_text())
    arm_hashes = {}
    for method in previous["methods"]:
        path = attempt / ("case_00_"+method+".json")
        arm = json.loads(path.read_text())
        assert arm["evaluated"] and arm["parent_restored"]
        arm_hashes[path.name] = sha(path)
    check("interrupted_attempt_and_completed_arms_preserved", receipt["returncode"] == -9 and not receipt["timed_out"]
          and not (attempt / "RESULTS.json").exists(), preserved_case00_sha256=arm_hashes)
    check("sources_stable_and_no_Torch_import", "torch" not in sys.modules
          and initial_hashes == {str(path.relative_to(root)): sha(path) for path in sources})
    result = {"schema": "pft.focused-stream-equivalence-review.v1", "passed": True, "record_count": len(records),
              "records": records, "source_sha256": initial_hashes, "torch_imported": "torch" in sys.modules,
              "real_model_forwards": 0, "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "scope": "Finite full-vocabulary array comparisons and frozen-evidence checks; no model resume, no claim about SIGKILL cause."}
    (source / "STREAM_EQUIVALENCE_INDEPENDENT.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    cov_result = {**result, "records": [record for record in records if record["name"].startswith("covariance_")],
                  "record_count": 2, "paired_probability_record": "../probability_resume_v2/STREAM_EQUIVALENCE_INDEPENDENT.json"}
    (cov / "COVARIANCE_STREAM_EQUIVALENCE.json").write_text(json.dumps(cov_result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"passed": True, "records": len(records), "maximum_field_difference": max(
        record.get("maximum_absolute_field_difference", 0) for record in records), "torch_imported": "torch" in sys.modules,
        "real_model_forwards": 0, "max_rss_kib": result["max_rss_kib"]}))


if __name__ == "__main__":
    main()
