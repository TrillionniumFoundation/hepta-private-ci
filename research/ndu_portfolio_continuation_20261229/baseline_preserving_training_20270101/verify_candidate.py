"""Source/budget checks and public historical scalar replay; no model execution."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
from assemble_candidate import HERE, PREFIX, FREEZE_SCHEMA, patches, identity, read_exact
from retention_gate import ATOL, RTOL, compare, measured, initial_preservation, adoption_records

ACTUAL_RESULT_SHA = "d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080"


def assignment(raw, name):
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name
                                               for t in node.targets):
            return node.value
    raise ValueError("missing exact assignment: " + name)


def verify(basis, candidate, actual_result):
    checks = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(dict(name=name, passed=True))

    pins = json.loads((HERE / "BASIS_PINS.json").read_bytes())
    original = {row["path"]: read_exact(basis / row["path"], row)
                for row in pins["training_snapshot"]["files"]}
    check("complete_immutable_historical_basis", len(original) == 33 and
          sum(map(len, original.values())) == 201926)
    freeze_raw = (candidate / "SOURCE_FREEZE.json").read_bytes()
    freeze = json.loads(freeze_raw)
    check("new_freeze_schema_and_exact_source_count", freeze["schema"] == FREEZE_SCHEMA and
          len(freeze["files"]) == 34)
    current = {row["relative_path"]: read_exact(candidate / row["relative_path"], row)
               for row in freeze["files"]}
    check("unique_frozen_paths", len(current) == len(freeze["files"]))
    for name, raw in current.items():
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
    check("all_candidate_python_ast_parse", True)
    context = current[PREFIX + "context_stream.py"]
    check("exact_qualified_zero_context_source", identity(context) ==
          {key: pins["structured_stream"][key] for key in ("bytes", "sha256")})
    check("deterministic_rebuild_matches_every_frozen_source",
          patches(original, context, (HERE / "retention_gate.py").read_bytes()) == current)
    for name in ("training_evidence.py", "training_law.py", "training_data.py",
                 "training_passes.py", "training_implicit_ndu.py", "training_cotangents.py"):
        check("unchanged_contract_" + name, original[PREFIX + name] == current[PREFIX + name])
    for name, field in (("training_meter.py", "CAPS"), ("training_environment.py", "AS_BYTES")):
        check("unchanged_" + field, ast.dump(assignment(original[PREFIX + name], field)) ==
              ast.dump(assignment(current[PREFIX + name], field)))
    old_models = original[PREFIX + "training_models.py"]
    new_models = current[PREFIX + "training_models.py"].replace(b'"structured_context_v1"', b'"context"')
    for field in ("ACTIVE_COUNTS", "PER_EXAMPLE", "HEAD_SEEDS"):
        check("same_model_accounting_" + field, ast.dump(assignment(old_models, field)) ==
              ast.dump(assignment(new_models, field)))
    check("three_updates_frozen", ast.literal_eval(assignment(
          current[PREFIX + "training_runner.py"], "MAX_UPDATES")) == 3)
    per_example = ast.literal_eval(assignment(new_models, "PER_EXAMPLE"))
    per_arm_passes = 4 + 3 * (2 + 2 * 6)
    actual_bound = dict(prediction_attempts=4 * per_arm_passes * 16,
                       prediction_completed=4 * per_arm_passes * 16,
                       model_backward_attempts=4 * 3 * 16,
                       model_backward_completed=4 * 3 * 16)
    for index, name in enumerate(("dense_macs", "block_events", "output_bytes")):
        actual_bound[name] = sum(2 * per_arm_passes * 64 * sum(
            per_example[architecture][kind][index] for kind in ("image", "speech"))
            for architecture in ("original", "context"))
    caps_node = assignment(current[PREFIX + "training_meter.py"], "CAPS")
    caps = {row.arg: ast.literal_eval(row.value) for row in caps_node.keywords}
    receipt = json.loads((candidate / "ASSEMBLY_RECEIPT.json").read_bytes())
    check("derived_worst_case_matches_assembly_receipt", actual_bound == receipt["worst_case_actual_work"])
    check("all_worst_case_neural_channels_fit_original_caps", all(
        value <= caps[name] for name, value in actual_bound.items()))
    scalar_roots = 4 + 7 + 24 + 2 + 2 + 12 * (1 + 6)
    scalar_backwards = 4 + 12
    check("scalar_work_fits_unchanged_caps", scalar_roots == 123 and scalar_roots <= 207
          and scalar_backwards == 16 and scalar_backwards <= 28)

    historical_raw = actual_result.read_bytes()
    check("public_historical_result_identity", hashlib.sha256(historical_raw).hexdigest() == ACTUAL_RESULT_SHA)
    historical = json.loads(historical_raw)
    by_name = {arm["arm"]: arm for arm in historical["arms"]}
    cache = {}
    for name in ("original_mean", "original_ndu"):
        check(name + "_initial_continuation_preserved", initial_preservation(by_name[name], cache)["passed"])
    try:
        initial_preservation(by_name["context_mean"], cache)
    except ValueError as error:
        rejected_random_context = str(error) == "zero-context initial function preservation failed"
    else:
        rejected_random_context = False
    check("historical_random_context_initial_mismatch_is_rejected", rejected_random_context)
    quality = adoption_records(historical["arms"], historical["baselines"])
    check("all_four_historical_arms_fail_frozen_final_quality_gates", len(quality) == 4 and
          all(not row["passed"] for row in quality.values()))
    regressions = []
    for name in ("original_mean", "original_ndu"):
        arm = by_name[name]
        for split in ("validation", "test"):
            before, after = arm["initial"][split], arm["final"][split]
            gate = compare(measured(after["content"]), {"initial": measured(before["content"])})
            gain = after["common_ndu_objective"]["value"] - before["common_ndu_objective"]["value"]
            check(name + "_" + split + "_common_gain_does_not_mask_speech_regression",
                  gain > 0 and not gate["passed"] and not gate["modalities"]["speech"]["passed"])
            regressions.append(dict(arm=name, split=split, common_ndu_gain=gain,
                                    per_modality_retention=gate))
    for value in (float("nan"), float("inf"), -1.0, True):
        try:
            compare(dict(image=value, speech=0.0), {"initial": dict(image=1.0, speech=1.0)})
        except ValueError:
            rejected = True
        else:
            rejected = False
        check("invalid_mse_rejected_" + repr(value), rejected)
    return dict(schema="hepta.structured-retention-readonly-verification.v2", passed=True,
        scope="Source identity, AST, bounds, and gates on already-public actual scalar results",
        source_freeze=identity(freeze_raw), historical_actual_result_sha256=ACTUAL_RESULT_SHA,
        fixed_atol=ATOL, fixed_rtol=RTOL, checks=checks, check_count=len(checks),
        derived_neural_bound=actual_bound, scalar_roots_bound=scalar_roots,
        scalar_backwards_bound=scalar_backwards, historical_regressions=regressions,
        historical_final_quality_gates=quality, torch_imports=0, new_model_calls=0,
        new_training_calls=0, new_root_calls=0, private_tensor_reads=0,
        candidate_natural_quality_verified=False, production_adoption_authorized=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--basis", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--actual-result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.basis, args.candidate, args.actual_result)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("passed", "check_count", "source_freeze",
          "derived_neural_bound", "scalar_roots_bound", "new_model_calls",
          "candidate_natural_quality_verified")}, indent=2))
