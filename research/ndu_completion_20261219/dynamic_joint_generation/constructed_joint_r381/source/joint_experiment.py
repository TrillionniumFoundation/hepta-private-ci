"""SOURCE_ONLY actual joint-process qualification; fixed model point, zero edits."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import time
import traceback
import torch
from model_data import module_types
from training_data import load, exact, unchanged
from training_models import pair, tensor_identity
from composite_checkpoint import restore_complete_context, CHECKPOINT_BYTES, CHECKPOINT_SHA256
from composite_training import JointGate
from composite_costs import CostContract
from joint_evidence import Evidence
from joint_records import Aggregate, plain, tensor_bytes
from joint_runner import run_one, failure_projection, failure_payload


def error_record(scope, error):
    return {"scope": scope, "type": type(error).__name__, "message": str(error)[:2048],
            "traceback": traceback.format_exc()[-16384:]}


def gate_identity(gate):
    return {name: tensor_identity(p) for name, p in gate.named_parameters()}


def run(args, original_before, own_before, environment, started, own_check, comparator):
    evidence = Evidence(args.output, started)
    journal = {"schema": "hepta.constructed-joint.first-point.v1", "status": "STARTED",
        "passed": False, "execution_complete": False, "contexts_started": 0,
        "contexts_completed": 0, "current_ordinal": None, "current_phase": "ADMISSION",
        "parameter_updates": 0, "new_gate_predeclared": True,
        "same_semantic_multimodal_context": False,
        "true_unpaired_copula_identified": False,
        "objective": "fixed64_mean_of_conditional_recursive_original_NDU",
        "frozen_context_sampling_weights": "64 equal weights 1/64",
        "validation_test_model_calls": 0, "H_inverse_interval_proof": False,
        "optimizer_calls": 0, "native_HIA_calls": 0, "provider_calls_by_science": 0,
        "individual_gradient_vectors_retained": False,
        "aggregate_readdition_from_individual_hashes_possible": False,
        "primary_error": None, "integrity_errors": [], "final_write_error": None}
    loaded = predictors = fence = binding = gate = gate_before = None
    checkpoint_raw = None
    restore_journal, current, completed = {}, {}, []
    aggregate = Aggregate()
    try:
        evidence.clock()
        loaded = load(args.inputs, args.input_manifest_sha256)
        private_manifest_path = Path(__file__).resolve().parent / "JOINT_PRIVATE_INPUTS.json"
        declaration_raw = private_manifest_path.read_bytes()
        if hashlib.sha256(declaration_raw).hexdigest() != args.joint_input_manifest_sha256:
            raise ValueError("externally frozen original15 inputs")
        private_manifest = json.loads(declaration_raw)
        if (private_manifest["schema"] != "hepta.constructed-joint.private-inputs.v1"
                or len(private_manifest["files"]) != 15
                or sum(v["bytes"] for v in private_manifest["files"].values()) != 6845572):
            raise ValueError("exact original14 plus complete context checkpoint")
        private_root = Path(args.joint_private_root)
        if (not private_root.is_absolute() or private_root.is_symlink()
                or {p.name for p in private_root.iterdir()} != set(private_manifest["files"])):
            raise ValueError("normal private15 namespace")
        private_before = {
            name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for name, expected in private_manifest["files"].items()
            for raw in (exact(private_root / name, expected),)
        }
        checkpoint_raw = exact(private_root / "CURRENT.context_ndu.pt",
                               {"bytes": CHECKPOINT_BYTES, "sha256": CHECKPOINT_SHA256})
        evidence.document("ENVIRONMENT.json", {
            "actual": environment, "profile": "private-ml-cpu600-as16g-art96m-v1",
            "new_context_graph_qualification_is_this_run": True,
            "separate_migration_calls": 0, "prior_model_pass_inherited": False,
            "original214_migration_note_not_overwritten": True})
        evidence.document("SOURCE_INPUT_BEFORE.json", {
            "original33": original_before, "own": own_before, "normal15": private_before,
            "normalized": loaded["normalized_identities"]})
        evidence.clock()
        pinned_types = module_types(args.repo)
        predictors, construction = pair(loaded, "context", pinned_types)
        mean_image = loaded["datasets"]["train"]["image"]["target"].mean(dim=0, keepdim=True)
        binding_raw = (Path(__file__).resolve().parent / "ORIGINAL_CONTEXT_BINDING.json").read_bytes()
        fence, binding = restore_complete_context(
            checkpoint_raw, binding_raw, predictors, loaded, mean_image,
            "constructed_joint_context_ndu_fixed_point_r381_v1", restore_journal)
        gate = JointGate(3801024)
        gate_before = gate_identity(gate)
        gate_versions = tuple((id(p), p._version, p.requires_grad) for p in gate.parameters())
        evidence.document("RESTORE.json", {"restore": restore_journal,
            "construction": construction, "new_gate_initial_identity": gate_before,
            "new_gate_seed": 3801024, "all_original48_restored": True})
        evidence.tensor_document("INITIAL_GATE.pt", tensor_bytes(dict(gate.state_dict())))
        costs = CostContract.declared_mac_proxy(include_planner_charge=True)
        rng = random.Random(3811024)
        live_words = tuple(tuple(rng.getrandbits(32) for _ in range(2)) for _ in range(64))
        evidence.document("LIVE_WORDS.json", {
            "source": "Python3.13.18 random.Random(3811024), 128 getrandbits(32) in ordinal order",
            "seed": 3811024, "words": live_words,
            "predeclared_trace_qualification_not_expectation_estimator": True})
        evidence.document("COST_CONTRACT.json", {
            "costs": plain(costs), "tick_rate": plain(Fraction(-1, 64)),
            "complete_physical_cost_established": False,
            "common_oracle_setup_uses_learned4gate5backup_reference": True,
            "counterfactual_table_is_offline_work": True,
            "fresh_live_masks_are_executed_separately": True})
        evidence.event("admission", {"all48": True, "context_count": 64,
            "gate_registry": gate_before, "zero_parameter_edits": True})
        for ordinal in range(64):
            evidence.clock()
            current.clear()
            journal.update(contexts_started=ordinal + 1, current_ordinal=ordinal,
                           current_phase="CONTEXT")
            row = run_one(ordinal, loaded, predictors, fence, mean_image, binding, gate,
                          costs, live_words[ordinal], evidence, aggregate, current, comparator)
            completed.append(row)
            journal["contexts_completed"] = len(completed)
        if aggregate.ordinals != list(range(64)):
            raise ArithmeticError("all64 conditional derivatives, no early statistical exit")
        if tuple((id(p), p._version, p.requires_grad) for p in gate.parameters()) != gate_versions:
            raise ValueError("new gate unchanged across every context")
        journal.update(status="SCIENTIFIC_COMPLETE", execution_complete=True,
                       current_ordinal=None, current_phase="FINAL_CHECKS")
    except BaseException as error:
        journal["primary_error"] = error_record("science", error)
        journal["failed_partial_work_not_inferred_zero"] = True
    finally:
        for name, fn in (
            ("original_inputs", lambda: unchanged(loaded) if loaded is not None else None),
            ("original_sources", lambda: __import__("training_environment").sources(
                Path(args.repo), args.source_freeze, args.freeze_sha256)),
            ("own_sources", own_check),
            ("fence", lambda: fence.check(content=True) if fence is not None else None),
            ("gate", lambda: gate_identity(gate) if gate is not None else None),
            ("checkpoint", lambda: exact(Path(args.joint_private_root) / "CURRENT.context_ndu.pt",
                {"bytes": CHECKPOINT_BYTES, "sha256": CHECKPOINT_SHA256})),
        ):
            try:
                observed = fn()
                if name == "original_sources" and observed != original_before:
                    raise ValueError("all33 original sources changed")
                if name == "own_sources" and observed != own_before:
                    raise ValueError("own frozen source changed")
                if name == "gate" and gate_before is not None:
                    if observed != gate_before or any(p.grad is not None for p in gate.parameters()):
                        raise ValueError("gate value or autograd buffer changed")
                if name == "checkpoint":
                    observed = {"bytes": len(observed),
                                "sha256": hashlib.sha256(observed).hexdigest()}
                journal.setdefault("after_checks", {})[name] = observed
            except BaseException as error:
                journal["integrity_errors"].append(error_record(name, error))
        if journal["primary_error"] is not None and current:
            for name, fn in (
                ("FAILED_CONTEXT.json", lambda: evidence.document(
                    "FAILED_CONTEXT.json", failure_projection(current))),
                ("FAILED_CONTEXT.pt", lambda: evidence.tensor_document(
                    "FAILED_CONTEXT.pt", tensor_bytes(failure_payload(current))))):
                try:
                    fn()
                except BaseException as error:
                    journal["integrity_errors"].append(error_record("retain:" + name, error))
        try:
            private_gradient = aggregate.private()
            if private_gradient is not None:
                journal["aggregate_gradient_file"] = evidence.tensor_document(
                    "AGGREGATE_GRADIENT.pt", tensor_bytes(private_gradient))
            journal["aggregate"] = aggregate.summary()
        except BaseException as error:
            journal["integrity_errors"].append(error_record("retain_aggregate", error))
        journal["restore_journal"] = restore_journal
        journal["completed_contexts"] = completed
        journal["last_attempt"] = None if not current else {
            "ordinal": current.get("ordinal"), "phase": current.get("phase")}
        journal["elapsed_seconds"] = time.monotonic() - started
        journal["retention_before_result"] = evidence.snapshot()
        journal["passed"] = (
            journal["execution_complete"] and journal["contexts_completed"] == 64
            and journal["primary_error"] is None and not journal["integrity_errors"]
            and not evidence.retention_errors and not evidence.io_failed
            and evidence.frame_count == 128
            and journal.get("aggregate", {}).get("complete_64_context_mean") is True)
        journal["status"] = "COMPLETE" if journal["passed"] else "FAILED"
        try:
            evidence.document("RESULT.json", journal, final=True)
        except BaseException as error:
            journal["final_write_error"] = error_record("RESULT", error)
            journal["passed"] = False
            journal["status"] = "FAILED"
    return journal
