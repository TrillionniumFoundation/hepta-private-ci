"""One independent original-law 8-root qualification; no capital or alpha claim."""

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True

from manifest_validation import read, require, sha, verify_manifest, verify_records


HERE = Path(__file__).resolve().parent


def arguments():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "rr-source", "training-source", "study-source", "ancestors",
                 "data", "rr-qualification", "study-root", "claim-path", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        if isinstance(value, Path):
            setattr(args, name, value.resolve())
    args.gate_math_source = HERE / "frozen_math"
    return args


def install_paths(args):
    for location in (args.cv_source, args.source, args.rr_source / "numeric", args.rr_source / "rr",
                     args.rr_source, args.study_source, args.gate_math_source, HERE / "frozen_gate"):
        sys.path.insert(0, str(location))


def admit(args, protocol):
    own = verify_manifest(HERE, "SOURCE_MANIFEST.json", args.source_manifest_sha256, schema="hash_map")
    original = read(HERE / "ORIGINAL_DEPENDENCIES.json")
    dependencies = {name: verify_records(HERE / name, row["files"]) for name, row in original.items()}
    math = verify_manifest(args.gate_math_source, "MANIFEST.json", protocol["gate_math_manifest_sha256"],
                           schema="size_hash_list")
    fork = read(HERE / "NATIVE_READBACK_FORK.json")
    original_text = (HERE / fork["original_file"]).read_text()
    before, after = fork["literal_replacements"][0]
    require(original_text.count(before) == 1 and original_text.replace(before, after) == (HERE / fork["fork_file"]).read_text(),
            "Native readback fork contains more than the declared local-variable correction")
    verify_manifest(args.study_source, "SOURCE_MANIFEST.json", protocol["study_source_manifest_sha256"], schema="hash_map")
    from study_admission import admit as admit_study
    from study_plan import jobs, protocol as study_protocol
    from plan import identity
    study = study_protocol()
    pins = admit_study(args, args.study_source, study, identity(jobs(study)))
    actual_environment = {**pins["environment"], "pillow": pins["pillow"]}
    require(actual_environment == {key: protocol["expected_backend"][key] for key in actual_environment},
            "The registered actual numerical environment changed")
    require(sha(args.rr_source / "rr/positive_rr.py") == sha(args.gate_math_source / "positive_rr.py"),
            "The actual RR recursion and pinned mathematical profile differ")
    require(read(HERE / "PROTOCOL.json") == protocol, "Qualification protocol changed")
    return study, {"source_manifest_sha256": own["manifest_sha256"], "protocol_sha256": sha(HERE / "PROTOCOL.json"),
                   "gate_math_manifest_sha256": math["manifest_sha256"], "study_source_pins": pins,
                   "explicit_manifest_schemas": {"own": own, "math": math}, "original_dependency_files": dependencies}


def resources(output, protocol):
    memory = {line.split(":", 1)[0]: line.split(":", 1)[1].strip()
              for line in Path("/proc/meminfo").read_text().splitlines()}
    disk = os.statvfs(output)
    actual = {"available_memory_bytes": int(memory["MemAvailable"].split()[0]) * 1024,
              "free_bytes": disk.f_bavail * disk.f_frsize, "free_inodes": disk.f_favail,
              "logical_cpus": os.cpu_count()}
    for key in ("available_memory_bytes", "free_bytes", "free_inodes"):
        require(actual[key] >= protocol["minimum_start_" + key], "Qualification resources are below the frozen reserve")
    return actual


def one_shot_claim(args, protocol, pins, history):
    from gate_io import write
    require(args.claim_path == Path(protocol["one_shot_claim_path"]), "Do not create a replacement qualification claim")
    args.claim_path.parent.mkdir(parents=True, exist_ok=True)
    write(args.claim_path, {"schema": "hepta.joint-gate.noncapital-qualification-claim.v1",
          "qualification_id": protocol["qualification_id"], "source_pins": pins,
          "original_FIT_history": history, "candidate": protocol["candidate"],
          "new_neural_calls_before_claim": 0, "new_qualification_OS_issues_before_claim": 0,
          "maximum_qualification_OS_issues": 1, "alpha_reserved": False,
          "primary_gate_inputs_allowed": 0, "no_retry_rekey_or_seed_replacement": True})
    return sha(args.claim_path)


def source_negative_controls(args, protocol):
    failures = []
    for label, function in (
        ("original_list_rejected_as_map", lambda: verify_manifest(args.gate_math_source, "MANIFEST.json",
          protocol["gate_math_manifest_sha256"], schema="hash_map")),
        ("original_map_rejected_as_list", lambda: verify_manifest(args.study_source, "SOURCE_MANIFEST.json",
          protocol["study_source_manifest_sha256"], schema="size_hash_list")),
        ("changed_math_source_binding", lambda: verify_manifest(args.gate_math_source, "MANIFEST.json",
          "0" * 64, schema="size_hash_list"))):
        try:
            function()
        except ValueError as error:
            failures.append({"case": label, "exception": type(error).__name__, "message": str(error)})
        else:
            raise ValueError("A source negative control was admitted: " + label)
    return failures


def main(args):
    started, cpu = time.perf_counter(), time.process_time()
    for name, path in vars(args).items():
        if isinstance(path, Path) and name not in ("output", "claim_path"):
            require(not args.output.is_relative_to(path) and not path.is_relative_to(args.output),
                    "Output overlaps an immutable source/input/study directory")
    require(not args.output.is_relative_to(HERE) and not HERE.is_relative_to(args.output), "Output overlaps qualifier source")
    args.output.mkdir(parents=True, exist_ok=False)
    install_paths(args)
    from gate_io import inventory, write
    phase, pins, operations, callback, experiment, optimizer = "source_admission", None, None, None, None, None
    context = {"phase": phase, "adapter": None}
    try:
        protocol = read(HERE / "PROTOCOL.json")
        require(args.output == Path(protocol["one_shot_output_path"]), "Use the one registered qualification output")
        import torch
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        require(torch.is_grad_enabled(), "Keep the original qualified gradient-enabled numerical forward")
        study, pins = admit(args, protocol)
        admitted_resources = resources(args.output, protocol)
        source_controls = source_negative_controls(args, protocol)
        from gate_admission import completed_study, restore_pair, proposal
        frozen, chosen, history = completed_study(args, study, pins)
        require(chosen == protocol["candidate"]["run_id"]
                and frozen["endpoints"][chosen]["model_sha256"] == protocol["candidate"]["model_sha256"]
                and frozen["endpoints"][chosen]["checkpoint_sha256"] == protocol["candidate"]["checkpoint_sha256"]
                and frozen["endpoints"]["ancestor"]["model_sha256"] == protocol["incumbent_model_sha256"],
                "The original FIT-only fixed proposal changed")
        for name, expected in protocol["completed_study_artifacts"].items():
            require(sha(args.study_root / name) == expected, "A fixed complete study artifact changed: " + name)
        claim_sha = one_shot_claim(args, protocol, pins, history)
        write(args.output / "ADMISSION.json", {"source_pins": pins, "resources": admitted_resources,
              "source_negative_controls": source_controls, "one_shot_claim_sha256": claim_sha,
              "fixed_original_FIT_candidate": chosen, "history": history, "alpha_reserved": False})
        phase = "restore_original_actual_pair"
        experiment, models, optimizer, restored, rng_before = restore_pair(args, study, pins, frozen, chosen, args.output)
        operations = experiment.log_class(args.output)
        from gate_parity import verify
        phase = "original_three_mask_complete_path_parity"
        parity = verify(experiment, models["incumbent"], study, protocol,
                        args.output / "seed-map-parity", operations, context)
        require(parity["status"] == "complete_actual_seed_map_fork_parity"
                and [row["mask"] for row in parity["controls"]] == protocol["parity_masks"], "Incomplete original path parity")
        qualified_proposal, proposed_history = proposal(protocol, pins, restored, history,
                                                        sha(args.output / "seed-map-parity/RESULTS.json"))
        from gate_controller import default_plan
        from gate_streams import issue_case, validate_case, specification
        from gate_callback import NativeCallback
        from joint_gate import digest, evaluate_block
        from proper_kernel import parent_native_kernel
        from qualification_readback import block_summary, negative_controls, readback_block, require_population, target_order
        plan = default_plan(protocol["primary_gate_reference_maximum_blocks"])
        require(plan.json() == protocol["primary_gate_reference_plan"], "Reference algebra/thresholds changed")
        phase = "durable_noncapital_freeze_before_one_OS_qualification_issue"
        freeze = {"schema": protocol["schema"], "proposal": asdict(qualified_proposal), "history": proposed_history,
                  "source_pins": pins, "claim_sha256": claim_sha, "issue_contract": specification(),
                  "primary_gate_reference_plan": plan.json(), "new_qualification_OS_issues": 0,
                  "alpha_reserved": False, "capital_updates_allowed": 0, "primary_gate_inputs_allowed": 0}
        write(args.output / "QUALIFICATION_FREEZE.json", freeze)
        block_dir = args.output / "actual-eight-root-block"
        block_dir.mkdir()
        case = issue_case(digest(freeze), 1)
        counts = validate_case(case, digest(freeze), 1, require_fresh=True)
        write(block_dir / "ISSUED.json", case)
        issue_sha = sha(block_dir / "ISSUED.json")
        start_row = len(operations.path.read_text().splitlines())
        phase = "one_actual_original_law_eight_root_callback"
        callback = NativeCallback(experiment, models, qualified_proposal, protocol, study, operations)
        block = callback(case, block_dir)
        require(sha(block_dir / "ISSUED.json") == issue_sha and read(block_dir / "ISSUED.json") == case,
                "The callback changed its preissued input/innovation law")
        require_population(case, block)
        rows = [json.loads(line) for line in operations.path.read_text().splitlines()[start_row:]]
        timing = target_order(rows, case)
        phase = "full_QQ_without_capital_or_alpha"
        difference, risk, arithmetic = evaluate_block(plan, qualified_proposal, case, block, parent_native_kernel)
        write(block_dir / "QUALIFICATION_ARITHMETIC.json", {"arithmetic": arithmetic,
              "difference": difference.json(), "risk": risk.json(), "not_a_statistical_acceptance_observation": True})
        write(block_dir / "COMPLETE_BLOCK.json", block_summary(block))
        phase = "independent_original_native_readback"
        reconstructed, readback = readback_block(block_dir, case, qualified_proposal, plan, experiment.table, arithmetic)
        require(block_summary(reconstructed) == block_summary(block), "Readback changed the complete typed Block")
        negative = negative_controls(case, block, plan, qualified_proposal, rows)
        write(args.output / "READBACK.json", {"native": readback, "original_target_order": timing,
              "negative_controls": negative, "source_negative_controls": source_controls})
        phase = "final_unchanged_model_optimizer_rng_and_source_checks"
        expected_counts = {"encode": 8, "shared": 36 + counts["two_model_actual_core_calls"],
            **{name: 12 + counts["two_model_actual_outputs"] for name in ("stop", "decoder", "emission", "delivery")},
            "target_readback": 1, "autograd": 0, "optimizer_step": 0}
        for operation, count in expected_counts.items():
            require([operations.counts.get(operation + "_" + event, 0) for event in ("attempt", "returned")]
                    == [count, count], "Original complete operation counts changed: " + operation)
        for arm, model in models.items():
            require(experiment.digest(model.state_dict()) == getattr(qualified_proposal.bindings, arm + "_model_sha256")
                    and experiment.frozen_identity(model) == restored["frozen_identity"]
                    and all(parameter.grad is None for parameter in model.parameters()), "Frozen model changed")
        require(experiment.digest(optimizer.state_dict()) == restored["candidate_optimizer_sha256"]
                and experiment.random_identity() == rng_before and admit(args, protocol)[1] == pins,
                "Optimizer, global RNG, backend, or exact sources changed")
        require(sha(args.claim_path) == claim_sha, "The one-shot qualification claim changed")
        result = {"schema": protocol["schema"], "status": "complete_actual_noncapital_eight_root_full_QQ_qualification",
                  "source_pins": pins, "proposal": asdict(qualified_proposal), "actual_restore_sha256": sha(args.output / "ACTUAL_RESTORE.json"),
                  "original_path_parity_sha256": sha(args.output / "seed-map-parity/RESULTS.json"),
                  "readback_sha256": sha(args.output / "READBACK.json"), "actual_block_sha256": sha(block_dir / "ACTUAL_BLOCK.json"),
                  "qualification_freeze_sha256": sha(args.output / "QUALIFICATION_FREEZE.json"), "issued_file_sha256": issue_sha,
                  "actual_operations": expected_counts, "actual_roots": {"parity": 6, "callback": 8},
                  "native_media_files": 4 * expected_counts["delivery"], "readback": readback,
                  "qualifying_fresh_OS_input_blocks": 1, "primary_gate_inputs": 0, "alpha_reserved": False,
                  "capital_updates": 0, "optimizer_updates": 0, "new_autograd_calls": 0,
                  "candidate_chosen_or_replaced_using_qualification": False, "candidate_accepted_or_deployed": False,
                  "original_grad_enabled_forward_kept": True, "numerical_totality_or_independence_proved": False,
                  "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu}
        write(args.output / "RESULTS.json", result)
        print(json.dumps({"qualification_complete": True, "result_sha256": sha(args.output / "RESULTS.json"),
                          "alpha_reserved": False, "primary_gate_inputs": 0, "optimizer_updates": 0}))
    except BaseException as error:
        adapter = context.pop("adapter", None)
        actual_context = None
        if callback is not None:
            actual_context = dict(callback.context)
            adapter = actual_context.pop("adapter", None) or adapter
        write(args.output / "FAILED.json", {"phase": phase, "parity_context": context, "callback_context": actual_context,
              "last_operation": None if adapter is None else adapter.last, "source_pins": pins,
              "actual_operations": None if operations is None else dict(operations.counts),
              "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
              "automatic_retry_or_redraw": False, "alpha_reserved": False, "primary_gate_inputs": 0})
        raise
    finally:
        inventory(args.output)


if __name__ == "__main__":
    def interrupted(_signal, _frame):
        raise TimeoutError("The registered qualification process was interrupted; retained prefix is final")

    signal.signal(signal.SIGTERM, interrupted)
    main(arguments())
