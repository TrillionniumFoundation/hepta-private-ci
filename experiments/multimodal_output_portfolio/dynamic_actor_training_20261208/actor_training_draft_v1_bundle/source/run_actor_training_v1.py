"""One sealed original actor update or readout; no provider calls or retries."""
import argparse
import gzip
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

import actor_training_admission_v1 as a
import actor_training_contract_v1 as c


def copy_original(source, destination, pin):
    c.require(c.sha(source) == pin, "Original small input changed before retention")
    data = Path(source).read_bytes()
    with Path(destination).open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    c.fsync_directory(Path(destination).parent)
    c.require(c.sha(destination) == pin, "Original small-input copy did not complete")


def verify_base(manifest_path):
    manifest = a.read_pinned(manifest_path, c.BASE_SOURCE_SHA)
    root = Path(manifest_path).resolve().parent
    actual = a.inventory(root, (Path(manifest_path).name,))
    c.require({row["path"]: row["sha256"] for row in actual} == manifest["files"], "Full base-source population/bytes changed")
    return {"manifest_sha256": c.BASE_SOURCE_SHA, "files": len(actual), "source_root": str(root)}


def prepare_input(args, protocol, planned, root):
    """All data-role/cohort/checkpoint admission precedes any Torch import."""
    first = planned["mode"] == "update" and planned["step"] == 1
    gate = None
    if planned["mode"] == "readout":
        c.require(args.cohort_ready is not None and args.cohort_ready_sha256 is not None, "Readout needs the complete original cohort")
        gate = c.validate_cohort_gate(a.read_pinned(args.cohort_ready, args.cohort_ready_sha256),
                                     args.protocol_sha256, protocol["source_manifest_sha256"])
        copy_original(args.cohort_ready, root / "COHORT_READY.json", args.cohort_ready_sha256)
    else:
        c.require(args.cohort_ready is None and args.cohort_ready_sha256 is None, "TRAIN cannot acquire a validation receipt")
    if first:
        c.require(args.ancestor_root is not None and args.input_task_root is None
                  and args.input_admission is None and args.input_admission_sha256 is None,
                  "First update uses only its pinned public original ancestor")
        entry = next(row for row in protocol["ancestor_inputs"] if row["label"] == planned["ancestor"])
        sources = json.loads((Path(args.inputs) / "PUBLIC_SOURCES.json").read_bytes())
        source = next(row for row in sources["checkpoints"] if row["label"] == planned["ancestor"])
        path = a.regular(args.ancestor_root, entry["path"])
        c.require(c.sha(path) == entry["file_sha256"] == source["file_sha256"]
                  and path.stat().st_size == source["bytes"], "Original ancestor bytes changed")
        sidecar = Path(str(path) + ".manifest.json.gz")
        c.require(c.sha(sidecar) == source["compressed_sidecar_sha256"]
                  and sidecar.stat().st_size <= sources["bounds"]["compressed_sidecar_bytes"], "Original ancestor sidecar changed")
        with gzip.open(sidecar, "rb") as stream:
            data = stream.read(sources["bounds"]["decompressed_sidecar_bytes"]+1)
        c.require(len(data) <= sources["bounds"]["decompressed_sidecar_bytes"], "Sidecar expansion exceeds its frozen bound")
        metadata = json.loads(data)
        c.require(metadata["file_sha256"] == entry["file_sha256"] and metadata["model_sha256"] == entry["model_sha256"],
                  "Original ancestor/model sidecar binding differs")
        record = {"type": "public_original_ancestor", "ancestor": entry, "file_bytes": path.stat().st_size,
            "compressed_sidecar_sha256": c.sha(sidecar), "checkpoint_transport_or_TRAIN_executed_here": False}
        c.write_json(root / "INPUT_ADMISSION.json", record)
        return {"entry": entry, "checkpoint": None, "checkpoint_receipt": None, "predecessor": None, "gate": gate}
    c.require(args.ancestor_root is None and args.input_task_root is not None
              and args.input_admission is not None and args.input_admission_sha256 is not None,
              "Continuation/readout requires one fully admitted original checkpoint")
    admitted = a.read_pinned(args.input_admission, args.input_admission_sha256)
    arm = planned["arm"] if planned["mode"] == "update" else (c.ARMS[0] if planned["state"] == "initial" else planned["state"])
    step = planned["step"]-1 if planned["mode"] == "update" else (1 if planned["state"] == "initial" else c.STEPS)
    parent_plan = next(row for row in c.task_rows(args.protocol_sha256)
                       if row["mode"] == "update" and row["ancestor"] == planned["ancestor"] and row["arm"] == arm and row["step"] == step)
    c.require(admitted["schema"] == c.PROFILE + ".original-task-admitted"
              and admitted["status"] == "complete_original_task_admitted"
              and admitted["official_original_task_admitted"] is True and admitted["complete_retention_verified"] is True
              and admitted["scientific_files_qualified"] is True and admitted["original_scientific_attempts"] == 1
              and admitted["unresolved_or_failed_original_attempts"] == []
              and admitted["protocol_sha256"] == args.protocol_sha256
              and admitted["source_manifest_sha256"] == protocol["source_manifest_sha256"]
              and admitted["environment_sha256"] == c.ENVIRONMENT_SHA
              and all(admitted[key] == value for key, value in parent_plan.items()), "Wrong or incomplete original predecessor admission")
    provider = admitted["provider_binding"]
    c.require(provider["provider"] == "kaggle" and provider["account"] == "qiqian" and provider["identity_verified"] is True
              and provider["remote_effect_unknown"] is False and provider["remote_state"] == "COMPLETE"
              and provider["notebook_version"] == 1 and provider["router_request_id"] == parent_plan["execution_key"],
              "Parent provider identity is unknown, incomplete, or substituted")
    task, result = a.verify_task(args.input_task_root, admitted["scientific_task_sha256"], protocol, args.protocol_sha256)
    c.require(all(task[key] == value for key, value in parent_plan.items()) and admitted["counts"] == task["counts"],
              "Mounted parent scientific bytes differ from their admitted original task")
    initial_readout = planned["mode"] == "readout" and planned["state"] == "initial"
    filename = "INITIAL_CHECKPOINT.pt" if initial_readout else "COMPLETE_CHECKPOINT.pt"
    receipt = result["before_checkpoint" if initial_readout else "after_checkpoint"]
    checkpoint = Path(args.input_task_root) / "UPDATE" / filename
    a.verify_checkpoint(checkpoint, receipt, receipt["binding"], 0 if initial_readout else step)
    if gate is not None:
        target = next(row for row in gate["readout_inputs"] if row["ancestor"] == planned["ancestor"] and row["state"] == planned["state"])
        c.require(target["source_admitted_task_sha256"] == args.input_admission_sha256
                  and target["source_scientific_task_sha256"] == admitted["scientific_task_sha256"]
                  and all(target[key] == receipt[key] for key in ("file_sha256", "payload_sha256", "numerical_state_sha256", "initial_numerical_sha256")),
                  "Readout checkpoint is outside the predeclared completed cohort")
    copy_original(args.input_admission, root / "ORIGINAL_INPUT_ADMISSION.json", args.input_admission_sha256)
    predecessor = {"overall_original_task_admitted": True, "admitted_task_sha256": args.input_admission_sha256,
        "scientific_task_sha256": admitted["scientific_task_sha256"], "execution_key": parent_plan["execution_key"],
        "checkpoint_file_sha256": receipt["file_sha256"], "checkpoint_payload_sha256": receipt["payload_sha256"]}
    c.write_json(root / "INPUT_ADMISSION.json", {"type": "cold_original_checkpoint", **predecessor,
        "checkpoint_relative_path": "UPDATE/" + filename, "checkpoint_receipt": receipt,
        "full_original_scientific_tree_reverified": True, "full_source_provider_mount_inventory_verified_here": False,
        "full_mount_transport_and_extra_system_files_require_separate_original_operational_gate": True,
        "parent_full_tree_retained_by_reference_not_recursively_exported": True})
    return {"entry": None, "checkpoint": checkpoint, "checkpoint_receipt": receipt, "predecessor": predecessor, "gate": gate}


def run(args):
    began, cpu = time.perf_counter(), time.process_time()
    root = Path(args.output).resolve()
    c.require(all(not root.is_relative_to(Path(path).resolve().parent)
                  for path in (args.protocol, args.source_manifest, args.base_source_manifest)), "Output may not modify a source snapshot")
    if args.input_task_root:
        c.require(not root.is_relative_to(Path(args.input_task_root).resolve()), "Output may not modify an original predecessor")
    root.mkdir(parents=True, exist_ok=False); c.fsync_directory(root.parent); c.fsync_directory(root)
    stage, model, optimizer, checkpoint_module = "attempt", None, None, None
    construction_attempted = False
    try:
        c.write_json(root / "ATTEMPT.json", {"schema": c.PROFILE + ".attempt", "arguments": vars(args),
            "execution_key": args.execution_key, "automatic_retry_or_replacement": False})
        stage = "sealed_source_and_inputs"
        protocol = a.read_protocol(args.protocol, args.protocol_sha256)
        a.verify_source(args.source_manifest, protocol); a.verify_inputs(args.inputs, protocol)
        source_root = Path(args.source_manifest).resolve().parent
        c.require(all(Path(path).resolve().parent == source_root for path in (__file__, a.__file__, c.__file__)),
                  "The running outer/contract/admission are outside the sealed source")
        base = verify_base(args.base_source_manifest)
        c.write_json(root / "BASE_SOURCE_VERIFIED.json", base)
        selector = {"mode": args.mode, "ancestor": args.ancestor}
        if args.mode == "update":
            c.require(args.arm in c.ARMS and args.step in range(1, c.STEPS+1) and args.state is None,
                      "An update needs one exact arm/step and no readout state")
            selector.update(arm=args.arm, step=args.step)
        else:
            c.require(args.state in ("initial", *c.ARMS) and args.arm is None and args.step is None,
                      "A readout needs one fixed state and no update selector")
            selector["state"] = args.state
        planned = next(row for row in c.task_rows(args.protocol_sha256) if all(row.get(key) == value for key, value in selector.items()))
        c.require(args.execution_key == planned["execution_key"], "Wrong original execution key")
        plan = a.read_pinned(args.execution_plan, args.execution_plan_sha256)
        c.require(plan == {"schema": c.PROFILE + ".execution-plan", "protocol_sha256": args.protocol_sha256,
            "source_manifest_sha256": protocol["source_manifest_sha256"], "tasks": c.task_rows(args.protocol_sha256)},
            "The complete original 22-task plan differs")
        c.write_json(root / "CLAIM.json", {**planned, "protocol_sha256": args.protocol_sha256,
            "source_manifest_sha256": protocol["source_manifest_sha256"], "execution_plan_sha256": args.execution_plan_sha256,
            "prior_qualification_is_dependency_not_claim_of_new_TRAIN_execution": True})
        stage = "pre_neural_original_input_and_cohort_admission"
        prepared = prepare_input(args, protocol, planned, root)
        c.require("torch" not in sys.modules, "Pre-neural source/input/cohort admission unexpectedly imported Torch")
        sys.dont_write_bytecode = True; sys.path.insert(0, base["source_root"])
        stage = "runtime_admission"
        import torch
        torch.set_num_threads(1); torch.set_num_interop_threads(1)
        torch.set_default_dtype(torch.float64); torch.use_deterministic_algorithms(True)
        import actor_training_checkpoint_v1 as checkpoint_module
        import actor_training_estimator_v1 as estimator
        import dynamic_pair_actor_root_v1 as actor
        import paired_global_objective_v1 as q
        environment = estimator.verify_dependencies(args.base_source_manifest)
        c.require(environment == protocol["environment"], "Actual exact 18-field runtime differs")
        c.write_json(root / "ENVIRONMENT.json", {"environment": environment, "environment_sha256": c.ENVIRONMENT_SHA})
        global_rng = torch.get_rng_state().clone()
        arm = args.arm if args.mode == "update" else (c.ARMS[0] if args.state == "initial" else args.state)
        binding = c.binding(args.ancestor, arm, protocol_sha256=args.protocol_sha256,
                            source_manifest_sha256=protocol["source_manifest_sha256"])
        stage = "model_initialization_or_complete_cold_restore"; construction_attempted = True
        if prepared["entry"] is not None:
            from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
            model, imported = load_sampled_ancestor(args.ancestor_root, prepared["entry"])
            c.write_json(root / "ANCESTOR_IMPORT_ORIGINAL.json", imported)
            actor.configure_last_layer_actor(model); optimizer = checkpoint_module.optimizer_for(model); history = []
            initial_identity = checkpoint_module.numerical_identity(model, optimizer)
            frozen_sha256 = checkpoint_module.frozen_identity(model)
            c.require(actor.model_identity(model)["parameters_sha256"] == c.QUALIFIED_INITIAL_PARAMETER_SHA[args.ancestor],
                      "New initialization differs from the actually qualified original model")
            c.write_json(root / "INITIALIZATION.json", {"original_loader_head_scope_receipt_preserved": True,
                "new_seed_zero_actor_is_used_in_this_study": True, "old_trained_actor_is_not_transferred": True,
                "initial_numerical_sha256": initial_identity, "frozen_parameters_and_buffers_sha256": frozen_sha256,
                "complete_model_identity": actor.model_identity(model), "optimizer_definition": c.OPTIMIZER})
        else:
            receipt = prepared["checkpoint_receipt"]
            model, optimizer, history, initial_identity, frozen_sha256 = checkpoint_module.restore_checkpoint(
                prepared["checkpoint"], receipt, binding=binding, completed=receipt["completed_updates"])
        c.require(torch.equal(global_rng, torch.get_rng_state()), "Initialization/cold restoration polluted process-global RNG")
        if args.mode == "update":
            stage = "native_update"
            from actor_training_step_v1 import run_step
            result = run_step(model, optimizer, history, binding=binding, initial_identity=initial_identity,
                frozen_sha256=frozen_sha256, source_manifest=args.base_source_manifest, execution_key=args.execution_key,
                predecessor=prepared["predecessor"], before_checkpoint=prepared["checkpoint_receipt"], output=root / "UPDATE")
            result_file = root / "UPDATE/STEP.json"
        else:
            stage = "independent_readout"
            from actor_training_readout_v1 import run_readout
            result = run_readout(model, optimizer, history, checkpoint_receipt=prepared["checkpoint_receipt"],
                binding=binding, state=args.state, cohort_gate_path=root / "COHORT_READY.json",
                cohort_gate_sha256=args.cohort_ready_sha256, source_manifest=args.base_source_manifest,
                execution_key=args.execution_key, output=root / "READOUT")
            result_file = root / "READOUT/READOUT.json"
        c.require(torch.equal(global_rng, torch.get_rng_state()), "Original task used global Torch RNG as a scientific stream")
        stage = "complete_scientific_file_seal"
        c.write_json(root / "ALL_FILES.json", {"schema": c.PROFILE + ".all-files", "files": a.inventory(root)})
        task = {"schema": c.PROFILE + ".task", "status": "scientific_files_complete_pending_official_ledger", **planned,
            "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
            "execution_plan_sha256": args.execution_plan_sha256, "environment": environment,
            "environment_sha256": c.ENVIRONMENT_SHA, "base_source_sha256": c.BASE_SOURCE_SHA,
            "scientific_result_sha256": c.sha(result_file), "all_files_sha256": c.sha(root / "ALL_FILES.json"),
            "counts": result["counts"], "model_construction_calls": 1,
            "TEST_opened": False, "overall_execution_qualification": False,
            "cpu_seconds_before_seal": time.process_time()-cpu, "wall_seconds_before_seal": time.perf_counter()-began,
            "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        c.write_json(root / "TASK.json", task)
        a.verify_task(root, c.sha(root / "TASK.json"), protocol, args.protocol_sha256)
        print(json.dumps({"execution_key": args.execution_key, "task_sha256": c.sha(root / "TASK.json"),
                          "status": task["status"], "counts": task["counts"]}, sort_keys=True))
        return task
    except BaseException as error:
        failed_state, capture_error = None, None
        if model is not None and checkpoint_module is not None:
            try:
                failed_state = checkpoint_module.durable_packet(root / "FAILED_OUTER_LIVE_STATE.pt",
                    {"model": model.state_dict(), "buffers": dict(model.named_buffers()),
                     "gradients": {name: parameter.grad for name, parameter in model.named_parameters()},
                     "optimizer": None if optimizer is None else optimizer.state_dict()})
            except BaseException as capture:
                capture_error = {"exception": type(capture).__name__, "message": str(capture)}
        c.write_json(root / "FAILED_OUTER.json", {"schema": c.PROFILE + ".failed-original-task", "stage": stage,
            "execution_key": args.execution_key, "exception": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc(), "model_construction_attempted": construction_attempted,
            "model_construction_completed": model is not None, "failed_live_state": failed_state,
            "failed_state_capture_error": capture_error, "optimizer_may_have_run_if_native_update_started": stage == "native_update",
            "all_existing_prefix_bytes_retained": True, "partial_task_admissible": False,
            "automatic_retry_or_replacement": False})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("update", "readout"))
    parser.add_argument("--ancestor", choices=c.ANCESTORS, required=True)
    parser.add_argument("--arm", choices=c.ARMS); parser.add_argument("--step", type=int)
    parser.add_argument("--state", choices=("initial", *c.ARMS))
    for name in ("protocol", "protocol-sha256", "source-manifest", "inputs", "base-source-manifest",
                 "execution-plan", "execution-plan-sha256", "execution-key", "output"):
        parser.add_argument("--" + name, required=True)
    for name in ("ancestor-root", "input-task-root", "input-admission", "input-admission-sha256", "cohort-ready", "cohort-ready-sha256"):
        parser.add_argument("--" + name)
    run(parser.parse_args())
