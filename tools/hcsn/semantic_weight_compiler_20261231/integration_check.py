"""Recovery admission/mutability audit against a newly generated numerical run."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import time

import numpy as np

from .compiler import Compiler, Compiled, CellSlot, RejectedTarget, StaleState, canonical, DEFAULT_REPO


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--qualification", type=Path, default=here/"artifacts"/"recovery_run02")
    parser.add_argument("--provenance", type=Path, default=here/"artifacts"/"recovery_manifest.json")
    parser.add_argument("--output", type=Path, default=here/"artifacts"/"recovery_integration_check.json")
    args = parser.parse_args()
    started = time.perf_counter()
    archive = args.qualification
    provenance = json.loads(args.provenance.read_text())
    copied_files = 0
    for name, expected in provenance["files_sha256"].items():
        assert hashlib.sha256((archive/name).read_bytes()).hexdigest() == expected
        copied_files += 1
    compiler, admitted = Compiler(repo_root=args.repo_root), []
    qualification = json.loads((archive/"results.json").read_text())
    for row in qualification["cases"]:
        loaded = compiler.load_bundle(archive/row["name"])
        assert loaded.artifact_id == row["artifact_id"]
        assert len(loaded.checks) == len(row["post_load_interval_checks"])
        admitted.append(row["name"])
    slot = CellSlot(compiler)
    old = slot.activate(archive/"fixed_negative_drift")
    active = slot.current.compiled
    original_id = active.artifact_id
    initial = (active.weights.tobytes(), active.spec, active.checks, compiler.budget)
    mutable_weights, mutable_spec, mutable_checks = active.weights.copy(), active.spec, active.checks
    copied = Compiled(mutable_weights, mutable_spec, mutable_checks)
    mutable_weights[1] = 0
    mutable_spec["budget"]["absolute"] = "1"
    mutable_checks[0]["error_upper"] = "0"
    assert (copied.weights.tobytes(), copied.spec, copied.checks) == initial[:3]
    active.spec["budget"]["absolute"] = "1"
    active.spec["targets"][0]["p"] = "0.9"
    active.checks[0]["error_upper"] = "0"
    compiler.budget["absolute"] = "1"
    assert (active.weights.tobytes(), active.spec, active.checks, compiler.budget) == initial
    blocked_assignments = {
        "array_write": lambda: active.weights.__setitem__(1, 0),
        "array_reenable_write": lambda: active.weights.setflags(write=True),
        "compiled_weights_replaced": lambda: setattr(active, "weights", mutable_weights),
        "compiled_spec_replaced": lambda: setattr(active, "spec", mutable_spec),
        "compiler_budget_replaced": lambda: setattr(compiler, "budget", {"absolute": "1"}),
        "compiler_gauge_replaced": lambda: setattr(compiler, "x", 1.25),
        "installed_payload_replaced": lambda: setattr(slot.current, "compiled", copied),
        "installation_generation_replaced": lambda: setattr(slot.current, "installation", "old"),
        "slot_current_replaced": lambda: setattr(slot, "current", None),
        "slot_private_current_replaced": lambda: setattr(slot, "_current", None),
    }
    for name, action in blocked_assignments.items():
        try:
            action()
        except (ValueError, AttributeError, TypeError):
            pass
        else:
            raise AssertionError("Ordinary mutation bypassed admitted payload: " + name)
    assert active.artifact_id == original_id
    mutations = {
        "artifact_budget_widened": lambda s: s["budget"].update(absolute="1"),
        "target_list_emptied": lambda s: s.update(targets=[]),
        "fixed_sigma_removed": lambda s: s["contract"].pop("fixed_sigma"),
        "units_changed": lambda s: s["contract"].update(time_unit="ms"),
        "distance_gauge_changed": lambda s: s["contract"].update(x=1.25),
        "boolean_distance": lambda s: s["contract"].update(x=True),
        "invalid_probability": lambda s: s["targets"][0].update(p="1"),
        "nonpositive_discount": lambda s: s["targets"][0].update(q="0"),
        "q_zero_p_one": lambda s: s["targets"][0].update(q="0", p="1"),
        "precision_target_unmet": lambda s: s["targets"][0].update(p="0.9"),
        "loaded_pair_duplicate_q": lambda s: s["targets"][1].update(q=s["targets"][0]["q"]),
    }
    rejects = []
    with tempfile.TemporaryDirectory(prefix=".integration-", dir=here) as temporary:
        for name, mutate in mutations.items():
            candidate = Path(temporary)/name
            source = "two_laplace_targets" if name == "loaded_pair_duplicate_q" else "fixed_negative_drift"
            shutil.copytree(archive/source, candidate)
            manifest = json.loads((candidate/"manifest.json").read_text())
            mutate(manifest["spec"])
            with np.load(candidate/"weights.npz", allow_pickle=False) as npz:
                # Recompute the ordinary unkeyed identity to test admission,
                # not just an old metadata mismatch or source authentication.
                manifest["artifact_id"] = hashlib.sha256(canonical(manifest["spec"]) + npz["weights"].tobytes()).hexdigest()
            (candidate/"manifest.json").write_text(json.dumps(manifest))
            try:
                slot.activate(candidate)
            except RejectedTarget as error:
                assert slot.current.compiled.artifact_id == original_id
                rejects.append({"case": name, "reason": str(error)})
            else:
                raise AssertionError("Mutated contract accepted: " + name)
        corrupt = Path(temporary)/"corrupt"
        shutil.copytree(archive/"fixed_positive_drift", corrupt)
        data = bytearray((corrupt/"weights.npz").read_bytes())
        data[-1] ^= 1
        (corrupt/"weights.npz").write_bytes(data)
        try:
            slot.activate(corrupt)
        except RejectedTarget as error:
            assert slot.current.compiled.artifact_id == original_id
            rejects.append({"case": "corrupt_npz", "reason": str(error)})
        else:
            raise AssertionError("Corrupt candidate accepted")
    compiled = compiler.fixed_sigma_laplace(q=".2", p=".6", sigma=.75)
    assert compiled.artifact_id == original_id
    current = slot.activate(archive/"fixed_positive_drift")
    try:
        slot.previous.compiled.weights.setflags(write=True)
    except ValueError:
        pass
    else:
        raise AssertionError("Previous admitted weights became mutable")
    slot.previous.compiled.spec["targets"][0]["p"] = "0.9"
    assert slot.previous.compiled.artifact_id == original_id
    restored = slot.rollback()
    assert slot.current.compiled.artifact_id == original_id
    for state in (old, current, replace(restored, elapsed_seconds=1.), replace(restored, event_count=1)):
        try:
            slot.current.evaluate(state, 1.)
        except StaleState:
            pass
        else:
            raise AssertionError("Prior or carried state accepted")
    assert slot.current.evaluate(restored, 1.)["status"] == "accepted"
    report = {
        "status": "passed", "run_label": "environment_recovery_admission_validation",
        "qualification_run": str(archive), "qualification_admitted": admitted,
        "qualification_file_hashes_verified": copied_files,
        "qualification_repeated_after_environment_loss": True,
        "qualification_panel_id": qualification.get("qualification_panel_id", "analytic_first_passage_six_cases_v1"),
        "panel_repetitions_are_independent_samples": False,
        "historical_results_recreated": False,
        "qualification_accepted_cases": qualification["accepted_cases"],
        "qualification_rejected_target_cases": qualification["rejected_target_cases"],
        "rejected_artifact_mutations": rejects,
        "ordinary_assignments_blocked": list(blocked_assignments),
        "detached_dicts_and_constructor_inputs": "passed",
        "previous_payload_mutation_before_rollback": "blocked_or_detached",
        "rollback_and_state_generation": "passed", "f32_means_storage_only": True,
        "evaluation": "Frozen interval algorithms, binary64 outputs",
        "repo_root_used": str(args.repo_root), "elapsed_seconds": time.perf_counter()-started,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "qualification_admitted": len(admitted),
                      "rejected_artifact_mutations": len(rejects), "ordinary_assignments_blocked": len(blocked_assignments),
                      "elapsed_seconds": report["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
