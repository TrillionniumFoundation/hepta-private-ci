"""Verify the frozen v2-to-v3 source change and bounds without model execution."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
from derive_candidate import BASIS_FREEZE_SHA, FREEZE_SCHEMA, MODIFICATIONS, PREFIX, identity


def read_tree(path):
    raw = (path / "SOURCE_FREEZE.json").read_bytes()
    freeze = json.loads(raw)
    contents = {}
    for row in freeze["files"]:
        source = path / row["relative_path"]
        if source.is_symlink() or not source.is_file():
            raise ValueError("regular frozen source required")
        data = source.read_bytes()
        if identity(data) != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("source identity mismatch")
        contents[row["relative_path"]] = data
    return raw, freeze, contents


def assignment(raw, name):
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return node.value
    raise ValueError("missing assignment: " + name)


def verify(basis, candidate):
    old_raw, old_freeze, old = read_tree(basis)
    new_raw, new_freeze, new = read_tree(candidate)
    checks = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(dict(name=name, passed=True))

    check("exact_actually_run_v2_freeze", hashlib.sha256(old_raw).hexdigest() == BASIS_FREEZE_SHA)
    check("complete_v2_source_identity", len(old) == 34 and sum(map(len, old.values())) == 217834)
    check("complete_v3_source_identity", len(new) == 34 and sum(map(len, new.values())) == 217833)
    check("new_schema_same_path_inventory", new_freeze["schema"] == FREEZE_SCHEMA and set(old) == set(new))
    expected = dict(old)
    for name, replacements in MODIFICATIONS.items():
        text = old[PREFIX + name].decode()
        for before, after in replacements:
            if text.count(before) != 1:
                raise ValueError("single explicit patch anchor required")
            text = text.replace(before, after, 1)
        expected[PREFIX + name] = text.encode()
    check("only_predeclared_minimal_derivation", new == expected)
    changed = [key for key in old if old[key] != new[key]]
    check("five_modified_files", len(changed) == 5)
    for name, raw in new.items():
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
    check("all_candidate_ast_parse", True)
    check("two_updates", ast.literal_eval(assignment(new[PREFIX + "training_runner.py"], "MAX_UPDATES")) == 2)
    per = ast.literal_eval(assignment(new[PREFIX + "training_models.py"], "PER_EXAMPLE"))
    passes = 4 + 2 * (2 + 9 * 2)
    bound = dict(prediction_attempts=4 * passes * 16, prediction_completed=4 * passes * 16,
                 model_backward_attempts=4 * 2 * 16, model_backward_completed=4 * 2 * 16)
    for i, field in enumerate(("dense_macs", "block_events", "output_bytes")):
        bound[field] = sum(2 * passes * 64 * sum(per[architecture][kind][i] for kind in ("image", "speech"))
                           for architecture in ("original", "structured_context_v1"))
    receipt = json.loads((candidate / "ASSEMBLY_RECEIPT.json").read_bytes())
    check("independently_derived_work_matches_receipt", bound == receipt["worst_case_actual_work"])
    caps = {row.arg: ast.literal_eval(row.value) for row in assignment(new[PREFIX + "training_meter.py"], "CAPS").keywords}
    check("all_neural_channels_inside_original_caps", all(value <= caps[key] for key, value in bound.items()))
    check("scalar_roots_inside_original_cap", 39 + 8 * 10 == receipt["scalar_roots_bound"] == 119 <= 207)
    check("scalar_backwards_inside_original_cap", 4 + 8 == receipt["scalar_backwards_bound"] == 12 <= 28)
    return dict(schema="hepta.structured-retention-v3-readonly-derivation-check.v1",
        passed=True, source_freeze=identity(new_raw), basis_source_freeze_sha256=BASIS_FREEZE_SHA,
        checks=checks, check_count=len(checks), derived_neural_bound=bound,
        new_model_calls=0, new_training_calls=0, new_root_calls=0, private_tensor_reads=0,
        no_quality_or_execution_claim=True, production_adoption_authorized=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--basis", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.basis, args.candidate)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key != "checks"}, indent=2))
