"""Independent outer CLI for one frozen diagnostic update or fixed readout.

No provider is called. The complete native qualification, new sealed source,
exact runtime, one original key and any complete predecessor are admitted
before model work. Every exception after creation of the task-owned raw root
is recorded, including initialization, checkpoint creation and CLAIM errors.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback

from paired_diagnostic_contract_v1 import (
    ANCESTORS, ANCESTOR_MANIFEST, ARMS, BASE_ARCHIVE, BASE_SOURCE, ENVIRONMENT, PROFILE,
    READOUT_COUNTS, STEP_COUNTS, TRAIN_TOTALS, fsync_directory, identity, read_pinned,
    read_protocol, regular, require, run_binding, sha, task_rows, write_json,
)
from paired_diagnostic_admission_v1 import (
    admit_cold_transport, admit_predecessor, admit_qualification, seal_task, verify_frozen_estimator, verify_source,
)


def copy_input(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Path(source).open("rb") as input_stream, destination.open("xb") as output:
        shutil.copyfileobj(input_stream, output, 1048576); output.flush(); os.fsync(output.fileno())
    fsync_directory(destination.parent)
    require(sha(source) == sha(destination) and Path(source).stat().st_size == destination.stat().st_size,
            "Consumed input changed while retaining its complete bytes")


def retain_admission_inputs(args, root):
    target = root / "ADMISSION_INPUTS"; target.mkdir()
    for source, name in ((args.protocol, "PROTOCOL.json"), (args.source_manifest, "SOURCE_MANIFEST.json"),
                         (args.ancestor_manifest, "CHECKPOINTS.json"), (args.cold_input_admission, "COLD_INPUT_ADMISSION.json")):
        copy_input(Path(source), target / name)
    for name in ("QUALIFIED.json", "OFFICIAL_ATTEMPTED_LEDGER.json", "scientific_files/SCIENTIFIC_FILES_QUALIFIED.json"):
        copy_input(regular(args.qualification_gate_root, name), target / "qualification" / name)
    if args.predecessor_root:
        for name in ("ADMITTED_TASK.json", "TASK.json", "STEP.json", "COMPLETE_CHECKPOINT.pt", "COMPLETE_CHECKPOINT.pt.json"):
            copy_input(regular(args.predecessor_root, name), root / "INPUT_PREDECESSOR" / name)
    if args.cohort_gate:
        copy_input(Path(args.cohort_gate), root / "COHORT_READY.json")


def read_cohort_gate(path, pin, protocol, protocol_pin):
    gate = read_pinned(path, pin)
    require(gate["schema"] == PROFILE + ".all-updates-admitted" and gate["status"] == "complete_original_update_cohort"
            and gate["protocol_sha256"] == protocol_pin and gate["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and gate["environment_sha256"] == ENVIRONMENT and gate["counts"] == TRAIN_TOTALS
            and gate["all_18_original_updates_complete_and_admitted"] is True
            and gate["all_immediate_cold_checkpoint_chains_verified"] is True
            and gate["actual_three_arm_initial_tensor_and_Adam_equality_checked"] is True
            and gate["actual_D_baseline_complete_data_draw_matching_checked"] is True
            and gate["actual_baseline_generation_stream_separation_checked"] is True
            and len(gate["tasks"]) == 18 and set(gate["initial_numerical_by_ancestor"]) == set(ANCESTORS)
            and len(gate["endpoints"]) == 6 and {(r["ancestor"], r["arm"]) for r in gate["endpoints"]}
                == {(ancestor, arm) for ancestor in ANCESTORS for arm in ARMS},
            "Readout cannot choose an endpoint or start from an incomplete training population")
    return gate


def execute_science(args, root, protocol, task):
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(args.base_source_manifest).resolve().parent))
    sys.path.insert(0, str(Path(args.qualification_source_root).resolve()))
    import torch
    torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
    import paired_global_objective_v1 as q
    import run_paired_global_qualification_v1 as frozen_outer
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure, optimizer_for
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    from paired_diagnostic_checkpoint_v1 import numerical_identity, restore_checkpoint
    from paired_diagnostic_step_v1 import run_step
    from paired_diagnostic_readout_v1 import run_readout

    require(Path(q.__file__).resolve() == Path(args.qualification_source_root).resolve() / "paired_global_objective_v1.py",
            "Imported estimator is outside the immutable qualified source")
    q.verify_source(args.base_source_manifest, BASE_SOURCE)
    environment = q.runtime_identity()
    require(environment == protocol["runtime"]["environment"] and identity(environment) == ENVIRONMENT,
            "The single registered numerical execution profile changed")
    global_rng = torch.get_rng_state().clone()
    write_json(root / "ENVIRONMENT.json", {"environment": environment, "environment_sha256": ENVIRONMENT})
    binding = None if args.arm is None else run_binding(protocol, args.protocol_sha256, args.ancestor, args.arm)
    completed = args.step - 1 if args.mode == "step" else args.step
    predecessor, before_checkpoint, history = None, None, []
    gate = None if args.mode == "step" else read_cohort_gate(root / "COHORT_READY.json", args.cohort_gate_sha256,
                                                           protocol, args.protocol_sha256)
    if completed:
        predecessor, path, before_checkpoint = admit_predecessor(root / "INPUT_PREDECESSOR", args.predecessor_admission_sha256,
            protocol, args.protocol_sha256, args.ancestor, args.arm, completed)
        model, optimizer, history, initial = restore_checkpoint(path, before_checkpoint, binding=binding, completed=completed)
    else:
        entries = read_pinned(args.ancestor_manifest, ANCESTOR_MANIFEST)["checkpoints"]
        entry = next(row for row in entries if row["label"] == args.ancestor)
        require(entry == next(row for row in protocol["ancestor_inputs"] if row["label"] == args.ancestor), "Original ancestor entry changed")
        model, imported = load_sampled_ancestor(args.ancestor_root, entry); configure(model)
        optimizer = optimizer_for(model); initial = numerical_identity(model, optimizer)
        anchor = protocol["initial_transport_anchors"][args.ancestor]
        require(q.digest(q.validate_model(model)) == anchor["model_execution_sha256"],
                "Initial generator differs from its actually qualified and privately transported ancestor model")
        write_json(root / "ANCESTOR_IMPORT.json", imported)
    if args.mode == "step":
        result = run_step(model, optimizer, history, binding=binding, initial_identity=initial,
            base_source_manifest=args.base_source_manifest, original_execution_key=args.execution_key,
            predecessor=predecessor, before_checkpoint=before_checkpoint, output=root / "UPDATE")
        expected, result_path = STEP_COUNTS, root / "UPDATE/STEP.json"
    else:
        require(initial == gate["initial_numerical_by_ancestor"][args.ancestor], "Readout initialization differs from actual matched runs")
        if completed:
            endpoint = next(row for row in gate["endpoints"] if (row["ancestor"], row["arm"]) == (args.ancestor, args.arm))
            require(endpoint["checkpoint_file_sha256"] == before_checkpoint["file_sha256"]
                    and endpoint["checkpoint_payload_sha256"] == before_checkpoint["payload_sha256"]
                    and endpoint["task_sha256"] == predecessor["scientific_task_sha256"], "Readout selected a different endpoint")
        model_identity = {"ancestor": args.ancestor, "arm": args.arm, "completed_updates": completed,
            "initial_numerical_sha256": initial, "current_numerical_sha256": numerical_identity(model, optimizer),
            "checkpoint": before_checkpoint, "admitted_predecessor": predecessor}
        result = run_readout(model, base_source_manifest=args.base_source_manifest, model_identity=model_identity,
            global_completion_gate={"all_18_original_updates_complete_and_admitted": True,
                                   "cohort_ready_sha256": args.cohort_gate_sha256},
            original_execution_key=args.execution_key, output=root / "READOUT")
        expected, result_path = READOUT_COUNTS, root / "READOUT/READOUT.json"
    trace = frozen_outer._trace_counts(root)
    require(result["counts"] == expected and trace["step_trace_files"] == expected["core_transitions"]
            and trace["training_representation_layer_records"] == expected["gradient_graphs"] * 3 * model.config["depth"]
            and trace["inference_representation_layer_records"]
                == (expected["generator_particles"]-expected["gradient_graphs"]) * 3 * model.config["depth"],
            "Native active/no-grad transition population differs")
    require(torch.equal(torch.get_rng_state(), global_rng) and q.runtime_identity() == environment,
            "Task changed its exact runtime or polluted process-global RNG")
    q.verify_source(args.base_source_manifest, BASE_SOURCE)
    return {**task, "counts": expected, "scientific_result_sha256": sha(result_path), "trace_coverage": trace,
        "environment": environment, "environment_sha256": ENVIRONMENT,
        "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
        "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
        "initial_numerical_sha256": initial, "predecessor": predecessor,
        "new_DIAGNOSTIC_TRAIN_opened": args.mode == "step", "new_DIAGNOSTIC_VALIDATION_opened": args.mode == "readout",
        "original_studies_TRAIN_DEV_TEST_opened": False, "TEST_opened": False}


def main():
    began, cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("step", "readout"), required=True)
    parser.add_argument("--ancestor", choices=ANCESTORS, required=True)
    parser.add_argument("--arm", choices=ARMS); parser.add_argument("--step", type=int, required=True)
    for name in ("protocol", "protocol-sha256", "source-manifest", "qualification-source-root", "qualification-gate-root",
                 "cold-input-admission", "cold-input-admission-sha256", "base-archive", "base-source-manifest",
                 "ancestor-manifest", "execution-key", "output"):
        parser.add_argument("--" + name, required=True)
    for name in ("ancestor-root", "predecessor-root", "predecessor-admission-sha256", "cohort-gate", "cohort-gate-sha256"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    root = Path(args.output).resolve()
    require(root != Path("/tmp") and root.is_relative_to(Path("/tmp")), "New task raw output must be an owned /tmp path")
    for source in (Path(args.source_manifest).resolve().parent, Path(args.base_source_manifest).resolve().parent,
                   Path(args.qualification_source_root).resolve(), Path(args.qualification_gate_root).resolve(),
                   *([Path(args.predecessor_root).resolve()] if args.predecessor_root else []),
                   *([Path(args.ancestor_root).resolve()] if args.ancestor_root else [])):
        require(not root.is_relative_to(source), "Output cannot modify an immutable source or original input")
    root.mkdir(parents=True, exist_ok=False)
    try:
        fsync_directory(root.parent); fsync_directory(root)
        write_json(root / "CLAIM.json", {"schema": PROFILE + ".claim", "execution_key": args.execution_key,
            "protocol_sha256": args.protocol_sha256, "mode": args.mode, "ancestor": args.ancestor, "arm": args.arm,
            "step": args.step, "automatic_retry": False, "scientific_process_started": False})
        protocol = read_protocol(args.protocol, args.protocol_sha256); verify_source(args.source_manifest, protocol)
        task = next(row for row in task_rows(args.protocol_sha256) if row["execution_key"] == args.execution_key)
        require(all(task[key] == getattr(args, key) for key in ("mode", "ancestor", "arm", "step")), "Changed original logical task")
        completed = args.step-1 if args.mode == "step" else args.step
        require(bool(args.predecessor_root) == bool(args.predecessor_admission_sha256) == bool(completed)
                and bool(args.cohort_gate) == bool(args.cohort_gate_sha256) == (args.mode == "readout")
                and (bool(completed) or args.ancestor_root), "Missing or extra complete predecessor/readout inputs")
        verify_frozen_estimator(args.qualification_source_root)
        qualification = admit_qualification(args.qualification_gate_root, protocol)
        if completed:
            previous, _, _ = admit_predecessor(args.predecessor_root, args.predecessor_admission_sha256,
                protocol, args.protocol_sha256, args.ancestor, args.arm, completed)
            transport_parent = previous["transport_parent"]
        else:
            transport_parent = protocol["initial_transport_anchors"][args.ancestor]
        cold_transport = admit_cold_transport(args.cold_input_admission, args.cold_input_admission_sha256,
                                              protocol, args.protocol_sha256, task, transport_parent)
        require(sha(args.base_archive) == BASE_ARCHIVE and Path(args.base_archive).stat().st_size == 279759
                and sha(args.base_source_manifest) == BASE_SOURCE and sha(args.ancestor_manifest) == ANCESTOR_MANIFEST,
                "Original generator/ancestor input bytes differ")
        retain_admission_inputs(args, root)
        require(sha(root / "ADMISSION_INPUTS/PROTOCOL.json") == args.protocol_sha256
                and sha(root / "ADMISSION_INPUTS/SOURCE_MANIFEST.json") == protocol["source_manifest_sha256"]
                and sha(root / "ADMISSION_INPUTS/CHECKPOINTS.json") == ANCESTOR_MANIFEST
                and admit_qualification(root / "ADMISSION_INPUTS/qualification", protocol) == qualification
                and admit_cold_transport(root / "ADMISSION_INPUTS/COLD_INPUT_ADMISSION.json", args.cold_input_admission_sha256,
                    protocol, args.protocol_sha256, task, transport_parent) == cold_transport,
                "Retained admission input copies differ from their independently pinned original bytes")
        scientific = execute_science(args, root, protocol, task)
        verify_source(args.source_manifest, protocol); verify_frozen_estimator(args.qualification_source_root)
        receipt = {"schema": PROFILE + ".task", "status": "complete", **scientific,
            "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
            "base_source_manifest_sha256": BASE_SOURCE, "base_archive_sha256": BASE_ARCHIVE,
            "qualification_admission": qualification, "cold_transport_admission": cold_transport,
            "automatic_retry_or_resample": False,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_seal": time.perf_counter()-began,
            "training_superiority_or_dynamic_controller_benefit_claimed": False}
        pin = seal_task(root, receipt)
        print(json.dumps({"status": "complete", "execution_key": args.execution_key,
                          "task_sha256": pin, "counts": receipt["counts"]}, sort_keys=True))
    except BaseException as error:
        observed = None
        for name in ("UPDATE/STEP.json", "UPDATE/FAILED.json"):
            if (root / name).is_file():
                value = json.loads((root / name).read_bytes())
                observed = {"source": name, "sha256": sha(root / name),
                    "optimizer_step_returned": value.get("optimizer_step_returned", value.get("status") == "complete"),
                    "complete_checkpoint_written": value.get("complete_checkpoint_written", value.get("status") == "complete")}
                break
        write_json(root / "FAILED.json", {"schema": PROFILE + ".failed-task", "execution_key": args.execution_key,
            "mode": args.mode, "ancestor": args.ancestor, "arm": args.arm, "step": args.step,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "observed_optimizer_progress": observed, "no_zero_optimizer_claim_from_missing_final_receipt": True,
            "all_existing_failure_prefix_files_retained": True, "partial_checkpoint_admissible": False,
            "automatic_retry_or_resample": False, "cpu_seconds": time.process_time()-cpu,
            "wall_seconds": time.perf_counter()-began})
        raise


if __name__ == "__main__":
    main()
