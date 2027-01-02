"""Minimal v3 step-window derivation from the immutable, actually-run v2 tree."""
import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path

PREFIX = "research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/"
BASIS_FREEZE_SHA = "fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1"
FREEZE_SCHEMA = "hepta.structured-retention-training-source-freeze.v3"
RESULT_SCHEMA = "hepta.structured-retention-training.v3"
MODIFICATIONS = {
    "training_updates.py": [("for j in range(6):", "for j in range(9):"),
                            ("eta = 2. ** (-6 - j)", "eta = 2. ** (-12 - j)")],
    "training_runner.py": [("at most three updates", "at most two updates"),
                           ("MAX_UPDATES = 3", "MAX_UPDATES = 2"),
                           ("maximum_trials_per_update=6", "maximum_trials_per_update=9")],
    "training_experiment.py": [("hepta.structured-retention-training.v2", RESULT_SCHEMA)],
    "training_environment.py": [("hepta.structured-retention-training-source-freeze.v2", FREEZE_SCHEMA)],
    "qualify_training.py": [("hepta.structured-retention-training-bootstrap-failure.v2",
                             "hepta.structured-retention-training-bootstrap-failure.v3")],
}


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def derive(basis, destination):
    freeze_raw = (basis / "SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(freeze_raw).hexdigest() != BASIS_FREEZE_SHA:
        raise ValueError("the exact actually-run v2 source freeze is required")
    freeze = json.loads(freeze_raw)
    original = {}
    for row in freeze["files"]:
        path = basis / row["relative_path"]
        if path.is_symlink() or not path.is_file():
            raise ValueError("exact regular basis source required")
        raw = path.read_bytes()
        if identity(raw) != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("basis source identity mismatch: " + row["relative_path"])
        original[row["relative_path"]] = raw
    if len(original) != 34 or sum(map(len, original.values())) != 217834:
        raise ValueError("complete v2 basis required")
    if destination.exists() or destination.is_symlink() or destination.resolve().is_relative_to(basis.resolve()):
        raise ValueError("new independent destination required")
    candidate = dict(original)
    for name, replacements in MODIFICATIONS.items():
        text = original[PREFIX + name].decode()
        for old, new in replacements:
            if text.count(old) != 1:
                raise ValueError("exact single patch anchor required: " + old)
            text = text.replace(old, new, 1)
        candidate[PREFIX + name] = text.encode()
    changed = [name for name in sorted(candidate) if candidate[name] != original[name]]
    if changed != sorted(PREFIX + name for name in MODIFICATIONS):
        raise ValueError("only the five declared source files may change")
    for name, raw in candidate.items():
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
    destination.mkdir(mode=0o700, parents=False)
    diff = []
    for name, raw in sorted(candidate.items()):
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        if name in changed:
            diff.extend(difflib.unified_diff(original[name].decode().splitlines(True),
                raw.decode().splitlines(True), "v2/" + name, "v3/" + name))
    new_freeze = dict(schema=FREEZE_SCHEMA, files=[dict(relative_path=name, **identity(raw))
                       for name, raw in sorted(candidate.items())])
    new_raw = (json.dumps(new_freeze, sort_keys=True, indent=2) + "\n").encode()
    (destination / "SOURCE_FREEZE.json").write_bytes(new_raw)
    (destination / "CHANGES.diff").write_text("".join(diff))
    passes_per_arm = 4 + 2 * (2 + 2 * 9)
    bound = dict(prediction_attempts=4 * passes_per_arm * 16,
                 prediction_completed=4 * passes_per_arm * 16,
                 dense_macs=2 * passes_per_arm * (79265792 + 85295104),
                 block_events=4 * passes_per_arm * 11776,
                 output_bytes=4 * passes_per_arm * 2498560,
                 model_backward_attempts=4 * 2 * 16, model_backward_completed=4 * 2 * 16)
    receipt = dict(schema="hepta.structured-retention-step-window-candidate.v3",
        basis_source_freeze_sha256=BASIS_FREEZE_SHA,
        source_freeze=identity(new_raw), source_files=len(candidate),
        source_bytes=sum(map(len, candidate.values())), modified_files=changed,
        entry=PREFIX + "qualify_training.py", freeze_schema=FREEZE_SCHEMA,
        result_schema=RESULT_SCHEMA,
        final_quality_field="structured_ndu_final_quality_gates_passed",
        maximum_updates_per_arm=2, maximum_trials_per_update=9,
        eta_expression="2**(-12-j), j=0..8", eta_maximum=2.**-12, eta_minimum=2.**-20,
        worst_case_actual_work=bound, scalar_roots_bound=39 + 8 * (1 + 9),
        scalar_backwards_bound=4 + 8,
        original_model_data_initialization_gates_caps_unchanged=True,
        test_used_to_choose_step_window=False,
        step_window_informed_by_v2_train_direction_and_trial_records=True,
        new_experiment_not_v2_retry=True, no_automatic_scientific_retry=True,
        scientific_execution=False, ast_parse_only=True, new_model_calls=0,
        input_manifest_sha256="c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b",
        production_adoption_authorized=False)
    (destination / "ASSEMBLY_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--basis", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(derive(args.basis, args.destination), indent=2))
