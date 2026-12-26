"""Audit collected receipts and public F32 tensors without model inference."""
import argparse
import ast
import hashlib
import importlib.util
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from ast_dump_compat import dump313

FAMILIES = ["analytical_all_full", "analytical_row_full",
            "analytical_all_damped", "analytical_row_damped",
            "adam_all_capped", "adam_row_capped", "qp_full", "qp_damped"]
BUDGETS = [3, 3, 9, 9, 10, 10, 2, 5]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def same(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def gate(source, changed):
    a = np.asarray(source["recall"], dtype=np.float64)
    b = np.asarray(changed["recall"], dtype=np.float64)
    gain = round(float(np.mean(b - a)), 14)
    return gain > 0 and round(gain * 100, 10) >= 0 and round(float(max(a - b)), 14) <= .02


def check_metric(metric, count):
    cm = np.asarray(metric["confusion_matrix"], dtype=np.int64)
    assert cm.shape == (10, 10) and (cm >= 0).all() and int(cm.sum()) == count
    recall = cm.diagonal() / cm.sum(axis=1)
    assert np.allclose(recall, metric["recall"], rtol=0, atol=1e-14)
    assert abs(float(recall.mean()) - metric["balanced_accuracy"]) <= 1e-14
    assert abs(float(cm.trace() / cm.sum()) - metric["accuracy"]) <= 6e-8
    return int(cm.trace())


def main(science, protocol, report):
    report.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location("restricted_public_tensor_reader",
                                                 protocol / "inspect_public_checkpoint.py")
    reader = importlib.util.module_from_spec(spec); spec.loader.exec_module(reader)
    initial = load(protocol / "PUBLIC_CHECKPOINT_STRUCTURAL_AUDIT.json")
    expected = {case["id"]: case for case in initial["cases"]}
    completion = load(science / "COMPLETION.json")
    assert completion["science_complete"] and completion["completed_Adam_updates"] == 24000
    assert completion["selected_cases"] == 3 and completion["scored_cases"] == 3
    assert completion["source_training_updates"] == 0 and completion["new_LLM_calls"] == 0
    seal = load(science / "SELECTION_SEAL.json")
    assert seal["all24_choices_fixed"] and not seal["test_access_started"]
    assert sha(science / "SELECTION_SEAL.json") == completion["selection_seal_sha256"]
    for name, digest in seal["files"].items():
        path = Path(name)
        assert not path.is_absolute() and ".." not in path.parts
        assert sha(science / path) == digest, name
    ast_binding = load(science / "ORIGINAL_FUNCTION_AST_BINDING.json")
    for item in ast_binding["selected_nodes"]:
        relative = item["file"].split("/original/", 1)[1]
        tree = ast.parse((protocol / "original" / relative).read_text())
        matches = []
        for node in tree.body:
            name = getattr(node, "name", None)
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
            if name == item["name"]:
                matches.append(node)
        assert len(matches) == 1
        assert hashlib.sha256(dump313(matches[0]).encode()).hexdigest() == item["AST_sha256"]
    quality = load(science / "QUALITY_COMPARISON.json")
    assert {c["id"] for c in quality["cases"]} == set(expected)
    rows = []; inspections = []; costs = []; strict_validation_counts = []
    for outcome in quality["cases"]:
        case_id = outcome["id"]; folder = science / case_id
        selection = load(folder / "SELECTION.json")
        source = reader.read(folder / "source.pt")
        original_id = reader.identity(source)
        assert original_id == expected[case_id]["tensor_identity_for_Torch_crosscheck"]
        assert original_id == selection["source_tensor_identity"] == selection["source_tensor_identity_after"]
        assert selection["source_sha256"] == expected[case_id]["checkpoint_sha256"]
        assert selection["completed_Adam_updates"] == 8000 and selection["unique_changed_candidates_evaluated"] == 38
        assert set(selection["choices"]) == set(FAMILIES) and set(outcome["methods"]) == set(FAMILIES)
        validation_count = 5979 if case_id.startswith("MNIST_") else 5980
        original_repair_correct = check_metric(selection["source_repair"], 200)
        original_validation_correct = check_metric(selection["source_validation"], validation_count)
        candidates = {c["id"]: c for c in selection["candidates"]}
        assert len(candidates) == 38
        checked_candidates = 0
        for candidate in candidates.values():
            if candidate["weight_file"] is None:
                assert not candidate["valid"]
                continue
            weight_path = science / candidate["weight_file"]
            assert sha(weight_path) == candidate["weight_file_sha256"]
            weight = reader.read(weight_path)
            assert weight.shape == source["classifier.weight"].shape and weight.dtype == np.float32
            assert hashlib.sha256(weight.tobytes()).hexdigest() == candidate["weight_byte_sha256"]
            actual_norm = float(np.linalg.norm(weight.astype(np.float64) - source["classifier.weight"].astype(np.float64)))
            assert math.isclose(actual_norm, candidate["update_Frobenius"], rel_tol=1e-12, abs_tol=1e-12)
            row = candidate["editable_row"]
            if row is not None:
                mask = np.arange(10) != row
                assert same(weight[mask], source["classifier.weight"][mask])
            if "repair" in candidate:
                nr = check_metric(candidate["repair"], 200)
                nv = check_metric(candidate["validation"], validation_count)
                for key, delta in [("repair_paired", nr-original_repair_correct),
                                   ("validation_paired", nv-original_validation_correct)]:
                    pair = candidate[key]
                    assert pair["newly_correct"] >= 0 and pair["previously_correct_lost"] >= 0
                    assert pair["newly_correct"] - pair["previously_correct_lost"] == delta
                passed = bool(candidate["valid"] and gate(selection["source_validation"], candidate["validation"]))
                assert passed == candidate["validation_admissible"]
            checked_candidates += 1
        for family, budget in zip(FAMILIES, BUDGETS):
            if family.startswith("analytical_"):
                mode = "row" if family.startswith("analytical_row_") else "all"
                strengths = [1.] if family.endswith("_full") else [.25, .5, .75, 1.]
                menu = [f"analytical_{mode}_{method}_{alpha:.2f}"
                        for method in ["ridge", "pinv"] for alpha in strengths]
            elif family.startswith("adam_"):
                mode = "row" if family.startswith("adam_row_") else "all"
                menu = [f"adam_{mode}_epoch_{epoch:04}"
                        for epoch in [1, 2, 5, 10, 20, 50, 100, 300, 1000]]
            else:
                strengths = [1.] if family == "qp_full" else [.25, .5, .75, 1.]
                menu = [f"qp_{alpha:.2f}" for alpha in strengths]
            assert len(menu) + 1 == budget and set(menu).issubset(candidates)
            stricter = [key for key in menu if candidates[key].get("valid")
                        and "validation" in candidates[key]
                        and round(candidates[key]["validation"]["balanced_accuracy"] - selection["source_validation"]["balanced_accuracy"], 14) > 0
                        and candidates[key]["validation_paired"]["previously_correct_lost"] == 0]
            strict_validation_counts.append({"case": case_id, "family": family,
                "existing_candidates_with_positive_gain_and_zero_original_correct_loss": len(stricter),
                "menu_size": len(menu), "not_used_to_select_or_test_new_candidates": True})
            eligible = [(round(float(candidates[key]["validation"]["balanced_accuracy"]), 14),
                         -candidates[key]["update_Frobenius"], -index, key)
                        for index, key in enumerate(menu) if candidates[key].get("validation_admissible")]
            expected_selection = max(eligible)[3] if eligible else "source"
            choice = selection["choices"][family]
            assert choice["selected"] == expected_selection, "RANKING_RECOMPUTATION"
            assert choice["actual_full_model_validation_verified"] is True
            observed = outcome["methods"][family]
            assert choice["selected"] == observed["selected"]
            assert choice["logical_validation_budget_including_source"] == budget
            state_path = science / choice["selected_file"]
            assert sha(state_path) == choice["selected_file_sha256"]
            changed = reader.read(state_path)
            assert reader.identity(changed) == choice["selected_tensor_identity"]
            assert all(same(source[k], changed[k]) for k in source if k != "classifier.weight")
            if choice["selected"] == "source":
                assert reader.identity(changed) == original_id and not choice["accepted"]
            else:
                assert candidates[choice["selected"]]["validation_admissible"] and choice["accepted"]
                assert same(changed["classifier.weight"], reader.read(science / candidates[choice["selected"]]["weight_file"]))
            source_correct = check_metric(observed["source_test"], 10000)
            changed_correct = check_metric(observed["deployed_test"], 10000)
            paired = observed["test_paired"]
            assert paired["newly_correct"] - paired["previously_correct_lost"] == changed_correct - source_correct
            gain = 100 * (observed["deployed_test"]["balanced_accuracy"] - observed["source_test"]["balanced_accuracy"])
            assert abs(gain-observed["test_gain_pp"]) < 1e-12
            loss = 100 * max(a-b for a,b in zip(observed["source_test"]["recall"], observed["deployed_test"]["recall"]))
            assert abs(loss-observed["worst_class_recall_loss_pp"]) < 1e-12
            assert bool(choice["accepted"] and gate(observed["source_test"], observed["deployed_test"])) == observed["heldout_success"]
            rows.append({"case": case_id, "family": family, "selected": choice["selected"],
                         "accepted_validation": choice["accepted"], "heldout_success": observed["heldout_success"],
                         "source_test_BA": observed["source_test"]["balanced_accuracy"],
                         "test_BA": observed["deployed_test"]["balanced_accuracy"], "test_gain_pp": gain,
                         "test_worst_class_loss_pp": observed["worst_class_recall_loss_pp"],
                         "test_newly_correct": paired["newly_correct"],
                         "test_previously_correct_lost": paired["previously_correct_lost"],
                         "update_Frobenius": 0. if choice["selected"] == "source" else candidates[choice["selected"]]["update_Frobenius"],
                         "logical_validation_budget_including_source": budget})
        inspections.append({"case": case_id, "source_tensor_identity": original_id,
                            "static_reader_matches_actual_Torch_load": True,
                            "candidate_weight_files_checked": checked_candidates,
                            "selected_states": len({x["selected_tensor_identity"] for x in selection["choices"].values()}),
                            "diagnosed_row": selection["diagnosed_row"], "QP_audit": selection["QP_audit"]})
        costs.append({"case": case_id, **selection["costs"]})
    aggregate = []
    for family in FAMILIES:
        part = [x for x in rows if x["family"] == family]
        aggregate.append({"family": family, "cases": len(part),
                          "validation_acceptances": sum(x["accepted_validation"] for x in part),
                          "heldout_successes": sum(x["heldout_success"] for x in part),
                          "mean_test_gain_pp": float(np.mean([x["test_gain_pp"] for x in part])),
                          "total_newly_correct": sum(x["test_newly_correct"] for x in part),
                          "total_previously_correct_lost": sum(x["test_previously_correct_lost"] for x in part)})
    result = {"schema": "heptatrader.wsp.diagnosis_repair.independent_audit.v1",
              "at_utc": datetime.now(timezone.utc).isoformat(), "audit_source_sha256": sha(Path(__file__)),
              "completion_sha256": sha(science / "COMPLETION.json"),
              "quality_sha256": sha(science / "QUALITY_COMPARISON.json"),
              "seal_sha256": sha(science / "SELECTION_SEAL.json"),
              "qualified": True, "model_calls_in_this_audit": 0, "optimizer_updates_in_this_audit": 0,
              "scope": "Independent artifact/tensor/AST/metric-algebra and fixed-menu selection audit; no new image/model evaluation. Original prediction vectors are not replayed here.",
              "AST_dump_format": "CPython3.13 defaults show_empty=False, matched exactly with independent formatter on local3.12",
              "original_AST_nodes_verified": len(ast_binding["selected_nodes"]),
              "selected_file_hashes_verified": len(seal["files"]), "inspection": inspections,
              "comparison_rows": rows, "method_aggregates": aggregate, "costs": costs,
              "stricter_validation_gate_counts": strict_validation_counts,
              "scientific_completion": completion}
    (report / "INDEPENDENT_AUDIT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"qualified": True, "cases": len(inspections), "rows": len(rows),
                      "audit_sha256": sha(report / "INDEPENDENT_AUDIT.json"), "method_aggregates": aggregate}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--science", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    main(args.science, args.protocol, args.report)

