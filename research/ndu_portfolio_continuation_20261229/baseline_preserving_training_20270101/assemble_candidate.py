"""Build a new, pinned experiment tree; never edit or execute the historical tree."""
import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREFIX = "research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/"
FREEZE_SCHEMA = "hepta.structured-retention-training-source-freeze.v2"


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_exact(path, pin):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != pin["bytes"]:
        raise ValueError("missing or changed exact source: " + str(path))
    raw = path.read_bytes()
    if identity(raw) != {key: pin[key] for key in ("bytes", "sha256")}:
        raise ValueError("source identity mismatch: " + str(path))
    return raw


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("patch anchor must occur exactly once: " + repr(old))
    return text.replace(old, new, 1)


def patches(original, structured, gate):
    changed = dict(original)

    def edit(name, replacements):
        key = PREFIX + name
        text = changed[key].decode()
        for old, new in replacements:
            text = once(text, old, new)
        changed[key] = text.encode()

    changed[PREFIX + "context_stream.py"] = structured
    changed[PREFIX + "retention_gate.py"] = gate
    key = PREFIX + "training_models.py"
    text = changed[key].decode()
    if text.count('"context"') != 4:
        raise ValueError("four original context architecture tags required")
    changed[key] = text.replace('"context"', '"structured_context_v1"').encode()
    edit("training_models.py", [
        ("self.model.eval()", "self.last_stream = None\n        self.model.eval()"),
        ("stream = ContextStream(self.model, self.head, self.kind, generation)",
         "stream = ContextStream(self.model, self.head, self.kind, generation)\n            self.last_stream = stream"),
        ("kind=p.head.kind, seed=p.head.seed, steps=p.head.steps)",
         "kind=p.head.kind, seed=p.head.seed, steps=p.head.steps,\n                            initialization=p.head.initialization)"),
    ])
    edit("training_update_utils.py", [
        ('"context_mean": ("context", 0.),', '"structured_mean": ("structured_context_v1", 0.),'),
        ('"context_ndu": ("context", .1),', '"structured_ndu": ("structured_context_v1", .1),'),
    ])
    for name in ("training_updates.py", "training_runner.py", "training_evaluate.py"):
        changed[PREFIX + name] = (HERE / ("candidate_" + name)).read_bytes()
    edit("training_experiment.py", [
        ("import torch\n", "import torch\nfrom retention_gate import adoption_records\n"),
        ('schema="hepta.global-ndu-training-round.v1"', 'schema="hepta.structured-retention-training.v2"'),
        ('heldout_kind="development_heldout"',
         'heldout_kind="selected_validation_and_previously_exposed_final_test"'),
        ('        report["baselines"] = baselines(loaded["datasets"], trace, evidence)\n', ''),
        ('        report["active_computation_seconds"] =',
         '        report["baselines"] = baselines(loaded["datasets"], trace, evidence)\n'
         '        report["per_modality_final_quality"] = adoption_records(report["arms"], report["baselines"])\n'
         '        report["structured_ndu_final_quality_gates_passed"] = report["per_modality_final_quality"].get(\n'
         '            "structured_ndu", {}).get("passed", False)\n'
         '        report["production_adoption_authorized"] = False\n'
         '        report["active_computation_seconds"] ='),
        ('report["execution_complete"] and report["all_arms_obtained_update"]',
         'report["execution_complete"]'),
        ('"PASSED_FUNCTIONAL_UPDATE" if report["passed"] else',
         '"COMPLETED_FUNCTIONAL_NO_PRODUCTION_ADOPTION" if report["passed"] else'),
    ])
    edit("training_environment.py", [
        ('"hepta.global-ndu-training-source-freeze.v1"', repr(FREEZE_SCHEMA)),
    ])
    edit("qualify_training.py", [
        ('"hepta.global-ndu-training-bootstrap-failure.v1"',
         '"hepta.structured-retention-training-bootstrap-failure.v2"'),
        ('        quality_is_separate_from_functional_update=True), sort_keys=True))',
         '        structured_ndu_final_quality_gates_passed=result.get("structured_ndu_final_quality_gates_passed", False),\n'
         '        production_adoption_authorized=False,\n'
         '        quality_is_separate_from_functional_update=True), sort_keys=True))'),
    ])
    edit("training_meter.py", [
        ("        began = time.monotonic()", "        predictor.last_stream = None\n        began = time.monotonic()"),
        ('            self.current["host_seconds"] = time.monotonic() - began',
         '            if predictor.last_stream is not None:\n'
         '                events = predictor.last_stream.events\n'
         '                complete = [row for row in events if row["status"] == "SUCCEEDED"]\n'
         '                self.current["structured_context_work"] = dict(\n'
         '                    successful_residual_add_elements=sum(row.get("residual_add_elements", 0) for row in complete),\n'
         '                    retained_encoder_memory_bytes_at_encode=max((row.get("retained_encoder_memory_bytes", 0) for row in complete), default=0),\n'
         '                    stream_attempts=len(events), stream_completed=len(complete),\n'
         '                    failed_stream_work_unknown=any(row["status"] != "SUCCEEDED" for row in events),\n'
         '                    aggregate_autograd_and_host_memory_not_measured=True)\n'
         '            self.current["host_seconds"] = time.monotonic() - began'),
    ])
    return changed


def assemble(basis, structured_path, destination):
    pins = json.loads((HERE / "BASIS_PINS.json").read_bytes())
    snapshot = pins["training_snapshot"]
    if destination.exists() or destination.is_symlink():
        raise ValueError("new destination required")
    if destination.resolve().is_relative_to(basis.resolve()):
        raise ValueError("candidate must be outside the historical basis tree")
    original = {row["path"]: read_exact(basis / row["path"], row) for row in snapshot["files"]}
    if len(original) != 33 or sum(map(len, original.values())) != 201926:
        raise ValueError("complete fixed 33-source training basis required")
    structured = read_exact(structured_path, pins["structured_stream"])
    gate = (HERE / "retention_gate.py").read_bytes()
    candidate = patches(original, structured, gate)
    for name, raw in candidate.items():
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
    destination.mkdir(mode=0o700, parents=False)
    diff = []
    for name, raw in sorted(candidate.items()):
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        if raw != original.get(name):
            diff.extend(difflib.unified_diff(original.get(name, b"").decode().splitlines(True),
                                            raw.decode().splitlines(True), "basis/" + name, "candidate/" + name))
    freeze = dict(schema=FREEZE_SCHEMA, files=[dict(relative_path=name, **identity(raw))
                  for name, raw in sorted(candidate.items())])
    freeze_raw = (json.dumps(freeze, sort_keys=True, indent=2) + "\n").encode()
    (destination / "SOURCE_FREEZE.json").write_bytes(freeze_raw)
    (destination / "CHANGES.diff").write_text("".join(diff))
    receipt = dict(schema="hepta.structured-retention-candidate.v2", scientific_execution=False,
        basis_main=pins["main"], basis_source_commit=snapshot["source_commit"],
        basis_files=33, candidate_files=len(candidate), candidate_bytes=sum(map(len, candidate.values())),
        modified_files=[name for name in sorted(candidate) if candidate[name] != original.get(name)],
        entry=PREFIX + "qualify_training.py", source_freeze=identity(freeze_raw),
        input_manifest_sha256="c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b",
        authority="DENY_ALL", source_compilation="ast_parse_only", torch_execution=False,
        historical_sources_changed=False, original_caps_unchanged=True,
        original_objective_units_unchanged=True, natural_quality_verified=False,
        maximum_updates_per_arm=3, maximum_trials_per_update=6,
        worst_case_actual_work=dict(prediction_attempts=2944, prediction_completed=2944,
            dense_macs=15139602432, block_events=2166784, output_bytes=459735040,
            model_backward_attempts=192, model_backward_completed=192),
        validation_gate="full_128_atom_measured_mse_current_and_initial",
        validation_gate_new_scalar_roots=0, test_used_for_step_selection=False,
        no_automatic_scientific_retry=True)
    (destination / "ASSEMBLY_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--basis", type=Path, required=True)
    parser.add_argument("--structured-source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(assemble(args.basis, args.structured_source, args.destination), indent=2))
