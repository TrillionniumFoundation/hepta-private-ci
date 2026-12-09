"""Deterministic control and publication checks; no neural or primary gate calls."""

import argparse
from dataclasses import asdict
from fractions import Fraction
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
for path in (HERE, HERE / "qualified_source", HERE / "qualified_source/frozen_gate",
             HERE / "qualified_source/frozen_math"):
    sys.path.insert(0, str(path))

from gate_io import read, require, sha, write
from gate_resources_f5db import ResourceFence
from main_lifecycle import admit_published, canonical_paths, publish

CASES = []


def refused(label, function, types=(ValueError,)):
    try:
        function()
    except types as error:
        CASES.append({"case": label, "refused": True, "exception": type(error).__name__, "message": str(error)})
    else:
        raise AssertionError("Invalid component was accepted: " + label)


def run(directory):
    family, output = directory / "family", directory / "output"
    protocol = {"absolute_persistent_alpha_family": str(family), "one_shot_output_path": str(output),
                "qualification": {"original_output_path": str(directory / "old-qualification")},
                "alpha_ledger_precondition": {"files": {}}, "candidate_index": 1}
    args = SimpleNamespace(family_directory=family, output=output,
                           qualification_output=directory / "old-qualification")
    canonical_paths(args, protocol, HERE)
    require(not family.exists(), "Preflight must not reserve any alpha")
    CASES.append({"case": "canonical_preflight_is_read_only", "passed": True})
    wrong = SimpleNamespace(**{**vars(args), "family_directory": directory / "replacement/family"})
    refused("same_basename_replacement_family", lambda: canonical_paths(wrong, protocol, HERE))
    family.mkdir()
    claim = family / "candidate-000000001.json"
    write(claim, {"synthetic_component_only": True})
    refused("unregistered_existing_history", lambda: canonical_paths(args, protocol, HERE))
    with_claim = {**protocol, "alpha_ledger_precondition": {"files": {claim.name: sha(claim)}}}
    refused("already_used_slot_even_if_history_matches", lambda: canonical_paths(args, with_claim, HERE))

    from joint_gate import Bindings, Capital, DIFFERENCE_WIDTH, CAP_BIAS, PROFILE, decision_receipt, digest
    from gate_controller import default_plan
    bindings = Bindings(**{name: digest(PROFILE.specification()) if name == "rr_profile_sha256" else str(index + 1) * 64
                           for index, name in enumerate(Bindings.__dataclass_fields__)})
    from joint_gate import Proposal
    proposed, plan = Proposal(1, bindings, "a" * 64), default_plan(2048)
    alpha = plan.alpha(1)
    ndu = Capital(DIFFERENCE_WIDTH + CAP_BIAS, plan.bet_fractions, plan.mixture_weights, plan.capital_bits)
    risk = Capital(1 + plan.uniform_QQ_upper - plan.risk_cap, plan.bet_fractions, plan.mixture_weights, plan.capital_bits)
    decision = decision_receipt(proposed, "retained_budget_exhausted", 2048, ndu, risk, alpha, "b" * 64)
    result = {"status": "complete_outer_verified_primary_gate", "source_manifest_sha256": "c" * 64,
              "decision": decision, "selected_immutable_model_sha256": bindings.incumbent_model_sha256,
              "synthetic_component_only_not_a_scientific_result": True}
    complete = directory / "complete-component"
    complete.mkdir()
    (complete / "original-raw.bin").write_bytes(b"synthetic raw for publication failure controls")
    final_calls = []
    def before_marker():
        require((complete / "ALL_FILES.json").exists() and not (complete / "PUBLISHABLE_RESULT.json").exists(),
                "Final checks must follow inventory and precede marker")
        final_calls.append(1)
        return {"synthetic_final_check": True}
    publish(complete, "c" * 64, result, before_marker)
    require(final_calls == [1], "Missing final checks after inventory")
    kwargs = {"expected_marker_sha256": sha(complete / "PUBLISHABLE_RESULT.json"),
              "expected_result_sha256": sha(complete / "RESULTS.json"),
              "expected_inventory_sha256": sha(complete / "ALL_FILES.json"),
              "expected_source_manifest_sha256": "c" * 64, "successful_platform_exit": True,
              "current_bindings": bindings}
    admitted = admit_published(complete, **kwargs)
    require(admitted == {"accepted": False, "selected_immutable_model_sha256": bindings.incumbent_model_sha256,
                         "parameters_mutated_or_deployed": False}, "Unexpected component choice")
    CASES.append({"case": "three_pinned_objects_and_final_check_order", "passed": True})
    refused("platform_exit_not_successful", lambda: admit_published(
        complete, **{**kwargs, "successful_platform_exit": False}))
    refused("changed_inventory_pin", lambda: admit_published(
        complete, **{**kwargs, "expected_inventory_sha256": "0" * 64}))
    write(complete / "FAILED.json", {"synthetic_failure_after_marker": True})
    refused("failed_even_when_all_success_files_exist", lambda: admit_published(complete, **kwargs))

    for label, failure_step in (("inventory_IO_failure_no_marker", "inventory"),
                                ("last_identity_failure_no_marker", "last_check")):
        interrupted = directory / label
        interrupted.mkdir()
        if failure_step == "inventory":
            (interrupted / "aliased-raw").symlink_to(complete / "original-raw.bin")
        def check_failure():
            if failure_step == "last_check":
                raise ValueError("Synthetic final identity changed after inventory")
            return {}
        refused(label, lambda: publish(interrupted, "c" * 64, result, check_failure))
        require((interrupted / "RESULTS.json").exists()
                and not (interrupted / "PUBLISHABLE_RESULT.json").exists(), "Partial success exposed a marker")

    policy = {"minimum_block_free_bytes": 0, "minimum_block_free_inodes": 0,
              "maximum_completed_native_bytes": 1 << 20, "maximum_wall_seconds": 60,
              "maximum_cpu_seconds": 60}
    callbacks = []
    def callback(case, where):
        callbacks.append(case["block_index"])
        (where / "native.bin").write_bytes(b"x" * 100)
        return {"synthetic_block": True}
    expired = ResourceFence(callback, policy, time.perf_counter() - 61, time.process_time())
    expired_dir = directory / "expired"
    expired_dir.mkdir()
    refused("physical_deadline_before_callback", lambda: expired({"block_index": 1}, expired_dir))
    require(callbacks == [], "Expired cutoff ran its callback")
    cap_dir = directory / "cap"
    cap_dir.mkdir()
    capped = ResourceFence(callback, {**policy, "maximum_completed_native_bytes": 1},
                           time.perf_counter(), time.process_time())
    refused("complete_callback_over_budget_keeps_raw_without_return", lambda: capped({"block_index": 1}, cap_dir))
    require(callbacks == [1] and (cap_dir / "native.bin").read_bytes() == b"x" * 100
            and (cap_dir / "RESOURCE-AFTER.json").exists() and len(capped.rows) == 1,
            "Failed complete callback was discarded or silently retried")
    class SyntheticCallbackError(RuntimeError):
        pass
    def broken(_case, _where):
        raise SyntheticCallbackError("Unknown callback error must propagate")
    broken_dir = directory / "broken"
    broken_dir.mkdir()
    fence = ResourceFence(broken, policy, time.perf_counter(), time.process_time())
    refused("unknown_callback_error_propagates", lambda: fence({"block_index": 1}, broken_dir),
            (SyntheticCallbackError,))
    require(not (broken_dir / "RESOURCE-AFTER.json").exists() and fence.rows == [],
            "An incomplete callback was marked complete")
    require("torch" not in sys.modules, "Control checks must not import or execute neural code")
    return {"status": "complete_deterministic_components_only", "cases": CASES,
            "primary_gate_calls": 0, "OS_issues": 0, "neural_forwards": 0, "alpha_reservations": 0,
            "synthetic_claim_exists_only_in_removed_temporary_fixture": True,
            "not_evidence_of_main_scientific_acceptance": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="hepta-main-components-") as temporary:
        result = run(Path(temporary))
    write(args.output, result)
    print(json.dumps({"status": result["status"], "cases": len(CASES), "result_sha256": sha(args.output)}))
