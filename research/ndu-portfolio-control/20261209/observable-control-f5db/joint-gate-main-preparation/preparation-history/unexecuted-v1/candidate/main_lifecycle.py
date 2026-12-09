"""Fixed alpha identity and final publication after complete raw readback."""

from dataclasses import asdict
from pathlib import Path

from manifest_validation import read, require, sha, verify_records
from gate_io import inventory, write


def canonical_paths(args, protocol, source):
    fixed = Path(protocol["absolute_persistent_alpha_family"])
    require(fixed.is_absolute() and fixed.resolve() == fixed and args.family_directory == fixed,
            "The single absolute persistent alpha family cannot be replaced or aliased")
    require(args.output == Path(protocol["one_shot_output_path"])
            and args.qualification_output == Path(protocol["qualification"]["original_output_path"]),
            "Use the fixed primary output and original qualification evidence")
    for name, path in vars(args).items():
        if isinstance(path, Path) and name != "output":
            require(not args.output.is_relative_to(path) and not path.is_relative_to(args.output),
                    "Output overlaps immutable sources, evidence, or alpha history")
    require(not args.output.is_relative_to(source) and not source.is_relative_to(args.output),
            "Output overlaps primary source")
    require(not fixed.is_symlink(), "Aliased persistent alpha family")
    expected = protocol["alpha_ledger_precondition"]
    observed = {}
    if fixed.exists():
        require(fixed.is_dir(), "The persistent alpha family must be a directory")
        for path in fixed.iterdir():
            require(path.is_file() and not path.is_symlink(), "Unexpected alpha family member")
            observed[path.name] = sha(path)
    require(observed == expected["files"], "Persistent alpha history changed before this candidate")
    require(f"candidate-{protocol['candidate_index']:09d}.json" not in observed,
            "The frozen candidate alpha slot was already used")


def expected_ledger(plan, proposal, issue_contract):
    from joint_gate import digest
    scientific = {key: value for key, value in asdict(proposal.bindings).items()
                  if key not in ("incumbent_model_sha256", "candidate_model_sha256")}
    return {"FAMILY.json": {"plan": plan.json(), "fixed_scientific_context": scientific,
                            "actual_issue_contract": issue_contract},
            f"candidate-{proposal.candidate_index:09d}.json": {
                "proposal": asdict(proposal), "plan_sha256": digest(plan.json()),
                "issue_contract_sha256": digest(issue_contract),
                "alpha_candidate_ndu_risk": list(map(str, plan.alpha(proposal.candidate_index))),
                "not_refunded_after_failure_or_exhaustion": True}}


def check_ledger(directory, expected, previous):
    require(directory.resolve() == directory and not directory.is_symlink(), "Persistent alpha path changed")
    hashes = {}
    for name, value in expected.items():
        path = directory / name
        require(path.is_file() and not path.is_symlink() and read(path) == value,
                "The original persistent family or unique candidate claim changed")
        hashes[name] = sha(path)
    require(not previous or hashes == previous, "Persistent alpha receipt bytes changed")
    return hashes


def publish(output, source_manifest_sha256, result, before_marker):
    """Marker is written last; RESULTS alone is never a usable model choice."""
    require(not (output / "FAILED.json").exists(), "A failed prefix cannot publish a choice")
    write(output / "RESULTS.json", result)
    records = inventory(output)
    require(verify_records(output, records["files"], excluded=("ALL_FILES.json",)) == records["file_count"],
            "Completed raw inventory failed immediate independent hash readback")
    final_checks = before_marker()
    write(output / "PUBLISHABLE_RESULT.json", {
        "schema": "hepta.complete-primary-gate-result.f5db.v1",
        "result_sha256": sha(output / "RESULTS.json"),
        "inventory_sha256": sha(output / "ALL_FILES.json"),
        "source_manifest_sha256": source_manifest_sha256,
        "outer_native_readback_and_final_checks_completed": True,
        "final_checks_after_inventory": final_checks,
        "accepted": result["decision"]["accepted"],
        "selected_immutable_model_sha256": result["selected_immutable_model_sha256"],
        "successful_authoritative_platform_exit_also_required": True,
        "FAILED_json_must_be_absent": True,
        "marker_is_intentionally_outside_the_prior_raw_inventory": True})


def admit_published(output, *, expected_marker_sha256, expected_result_sha256,
                    expected_inventory_sha256, expected_source_manifest_sha256,
                    successful_platform_exit, current_bindings):
    """The caller pins all identities from the actual execution receipt."""
    require(successful_platform_exit is True,
            "A successful authoritative platform exit is a separate required precondition")
    output = Path(output)
    require(not (output / "FAILED.json").exists() and not (output / "gate/FAILURE.json").exists(),
            "A failed or partial execution cannot expose a usable choice")
    require(sha(output / "PUBLISHABLE_RESULT.json") == expected_marker_sha256
            and sha(output / "RESULTS.json") == expected_result_sha256
            and sha(output / "ALL_FILES.json") == expected_inventory_sha256,
            "Pinned primary completion, result, or raw inventory changed")
    marker, result, records = (read(output / name) for name in
                              ("PUBLISHABLE_RESULT.json", "RESULTS.json", "ALL_FILES.json"))
    require(marker["result_sha256"] == expected_result_sha256
            and marker["inventory_sha256"] == expected_inventory_sha256
            and marker["source_manifest_sha256"] == expected_source_manifest_sha256
            and marker["outer_native_readback_and_final_checks_completed"] is True
            and result["status"] == "complete_outer_verified_primary_gate"
            and result["source_manifest_sha256"] == expected_source_manifest_sha256,
            "Completion does not bind the fully checked primary result")
    require(verify_records(output, records["files"], excluded=("ALL_FILES.json", "PUBLISHABLE_RESULT.json"))
            == records["file_count"], "Original primary raw inventory is incomplete")
    from joint_gate import selected_model_if_current
    selected = selected_model_if_current(result["decision"], current_bindings)
    require(selected == result["selected_immutable_model_sha256"] == marker["selected_immutable_model_sha256"]
            and marker["accepted"] == result["decision"]["accepted"], "Final usable choice differs")
    return {"accepted": marker["accepted"], "selected_immutable_model_sha256": selected,
            "parameters_mutated_or_deployed": False}
