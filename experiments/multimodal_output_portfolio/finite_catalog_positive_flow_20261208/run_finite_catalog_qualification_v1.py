"""One immutable ancestor: complete catalog and two bounded global samples.

Scientific execution requires a separately sealed protocol and original key.
There is no provider submission, optimization, adaptive population extension
or inheritance of another study's successful/UNKNOWN result.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback

import finite_catalog_qualification_contract_v1 as c


def _qualify(args, root, protocol, q, actor, catalogs, qualification, torch):
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor

    law = q.data_law("QUALIFICATION", c.CASES)
    c.require(law == c.data_law(), "Immutable finite constructor law differs")
    catalog = catalogs.freeze_catalog(law, source_manifest=args.base_source_manifest, output=root/"CATALOG")
    with torch.no_grad():
        catalog_audit = qualification.inspect_catalog(catalog)
    catalog_audit_pin = c.write_json(root/"CATALOG_AUDIT.json", catalog_audit)
    content_identity = c.verify_catalog(root/"CATALOG", catalog.result_sha256, catalog_audit)
    entry = next(row for row in protocol["ancestor_inputs"] if row["label"] == args.ancestor)
    c.write_json(root/"ANCESTOR_LOAD_STARTED.json", {"ancestor": args.ancestor, "entry": entry,
        "original_loader_calls": 1, "internal_module_constructor_count_not_inferred_from_loader_calls": True})
    model, imported = load_sampled_ancestor(args.ancestor_root, entry)
    c.write_json(root/"ANCESTOR_IMPORT_ORIGINAL.json", imported)
    actor.configure_last_layer_actor(model)
    before = actor.model_identity(model)
    model_packet = q.save_packet(root/"MODEL_BEFORE.pt", {"state_dict": model.state_dict(),
        "all_named_buffers": dict(model.named_buffers()), "config": model.config,
        "requires_grad": {name: parameter.requires_grad for name,parameter in model.named_parameters()},
        "module_training": {name: module.training for name,module in model.named_modules()}, "identity": before})
    c.write_json(root/"ACTOR_INITIALIZATION.json", {
        "original_import_receipt_sha256": c.sha(root/"ANCESTOR_IMPORT_ORIGINAL.json"), "model_packet": model_packet,
        "original_loader_heads_used_for_branch_actions_false_is_prior_scope": True,
        "this_study_uses_new_seed_zero_initialized_actor": True, "old_actor_head_weights_transferred": False,
        "generator_transferred_from_exact_ancestor": True, "first_actor_layer_and_generator_frozen": True,
        "trainable_scope_for_gradient_only": list(actor.ACTOR_PARAMETERS), "optimizer_updates": 0})
    ambient_before = torch.is_grad_enabled()
    estimates, all_seeds = [], []
    for declared in c.ESTIMATES:
        index = declared["index"]; directory = root/f"ESTIMATE-{index:02d}"
        c.write_json(root/f"ESTIMATE-{index:02d}-STARTED.json", {**declared,
            "study_seed": c.STUDY_SEEDS[args.ancestor], "catalog_result_sha256": catalog.result_sha256,
            "horizon": c.HORIZON, "primitive_cap": c.PRIMITIVE_CAP,
            "independent_estimate_not_same_seed_replay": True, "no_extra_queries_for_coverage": True})
        result = qualification.qualify_estimate(model, catalog, source_manifest=args.base_source_manifest,
            expected_environment_sha256=c.ENVIRONMENT, study_seed=c.STUDY_SEEDS[args.ancestor], estimate_index=index,
            horizon=c.HORIZON, primitive_cap=c.PRIMITIVE_CAP, ambient_grad_enabled=declared["ambient_grad_enabled"],
            output=directory)
        c.require(torch.is_grad_enabled() == ambient_before, "Native entry leaked ambient grad mode")
        callback = c.read_pinned(directory/"NATIVE/CALLBACKS.json", result["callbacks_sha256"])
        all_seeds.extend(row["seed"] for row in callback["owned_streams"])
        row = {**declared, "qualification_sha256": c.sha(directory/"QUALIFICATION.json"),
            "native_counts": result["native_counts"], "primitives": result["audit"]["primitives"],
            "outcome_status": result["outcome_status"], "gradient_L2": result["gradient_L2"],
            "outer_autograd_observed": result["native_counts"]["outer_score_autograd_calls"] > 0,
            "leaf_query_observed": result["native_counts"]["leaf_queries"] > 0,
            "mixed_posterior_leaf_queries_observed": result["audit"]["actual_mixed_posterior_leaf_queries"],
            "cap_observed": result["outcome_status"] == "primitive_cap_zero_gradient",
            "ordinary_no_grad_entry_is_independent_not_a_parity_replay": True,
            "unobserved_branch_not_claimed_qualified": True}
        c.verify_estimate(directory,declared,row,args.ancestor,catalog.result_sha256)
        estimates.append(row)
        c.write_json(root/f"ESTIMATE-{index:02d}-AUDIT.json", row)
    after = actor.model_identity(model)
    c.require(before == after and all(parameter.grad is None for parameter in model.parameters())
              and len(all_seeds) == len(set(all_seeds)), "Model/gradient scope changed or innovation stream reused")
    catalog.verify()
    coverage = [{key: row[key] for key in ("index", "ambient_grad_enabled", "outer_autograd_observed",
        "leaf_query_observed", "mixed_posterior_leaf_queries_observed", "cap_observed")} for row in estimates]
    counts = c.total_counts([row["native_counts"] for row in estimates])
    result = {"schema": c.PROFILE+".recorded-interface-qualification",
        "status": "qualified_recorded_interfaces_with_observed_coverage", "ancestor": args.ancestor,
        "model_before": before, "model_after": after, "model_packet": model_packet,
        "catalog_result_sha256": catalog.result_sha256, "catalog_audit_sha256": catalog_audit_pin,
        "catalog_content_identity": content_identity, "estimates": estimates, "observed_coverage": coverage,
        "native_counts": counts, "catalog_source_constructor_calls": 240, "public_tensor_constructor_calls": 240,
        "original_ancestor_loader_calls": 1, "new_actor_initialized_by_original_loader_seed": 0,
        "all_rejected_root_inner_outer_query_costs_and_bytes_included": True,
        "full_240_case_catalog_inspected_without_selection": True,
        "fresh_leaf_targets_condition_only_on_complete_actual_public_bytes": True,
        "target_causal_intervention_or_same_seed_grad_parity_experiment_claimed": False,
        "actual_single_text_sample_and_complete_canonical_media_used": True,
        "finite_catalog_is_not_a_claim_about_real_world_posterior": True,
        "general_primitive_cap_is_not_a_proved_scalar_objective_or_same_optimum_rule": True,
        "missing_mixed_posterior_cap_or_outer_autograd_coverage_not_replaced": True,
        "critic_STOP_generator_training_or_strictly_proper_learning_claimed": False,
        "additional_native_calls": 0, "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False,
        "finite_PRNG_independence_binary64_unbiasedness_variance_or_benefit_claimed": False}
    pin = c.write_json(root/"QUALIFICATION.json", result)
    return {"qualification_sha256": pin, "native_counts": counts, "observed_coverage": coverage,
        "catalog_content_identity": content_identity, "catalog_source_constructor_calls": 240,
        "public_tensor_constructor_calls": 240, "used_stream_seeds": all_seeds, "model_unchanged": True,
        "ancestor_file_sha256": entry["file_sha256"], "ancestor_model_sha256": entry["model_sha256"]}


def main():
    began, cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("protocol", "protocol-sha256", "source-manifest", "execution-plan", "execution-plan-sha256",
                 "base-archive", "base-source-manifest", "ancestor-root", "execution-key", "output"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--ancestor", choices=c.ANCESTORS, required=True)
    args = parser.parse_args(); root = Path(args.output).resolve()
    c.require(root != Path("/tmp") and root.is_relative_to(Path("/tmp")), "Raw output must be a new task-owned /tmp tree")
    for immutable in (Path(args.source_manifest).resolve().parent, Path(args.base_source_manifest).resolve().parent,
                      Path(args.ancestor_root).resolve(), Path(args.protocol).resolve().parent):
        c.require(not root.is_relative_to(immutable), "Output cannot alter immutable input")
    created = False
    claim = {"schema": c.PROFILE+".claim", "ancestor": args.ancestor, "protocol_sha256": args.protocol_sha256,
        "execution_key": args.execution_key, "optimizer_updates": 0, "automatic_scientific_retry": False}
    try:
        root.mkdir(parents=True,exist_ok=False); created = True
        c.fsync_directory(root.parent); c.fsync_directory(root); c.write_json(root/"CLAIM.json", claim)
        protocol = c.read_protocol(args.protocol,args.protocol_sha256)
        c.verify_source(args.source_manifest,protocol)
        c.require(Path(__file__).resolve().parent == Path(args.source_manifest).resolve().parent
                  and c.sha(__file__) == protocol["source_files"][Path(__file__).name], "Runner outside sealed source")
        c.verify_inputs(Path(args.protocol).resolve().parent/"inputs", protocol)
        plan = c.read_pinned(args.execution_plan,args.execution_plan_sha256)
        c.require(plan == {"schema": c.PROFILE+".execution-plan", "protocol_sha256": args.protocol_sha256,
            "source_manifest_sha256": protocol["source_manifest_sha256"], "tasks": c.task_rows(args.protocol_sha256)},
            "Original logical execution plan changed")
        task = next(row for row in plan["tasks"] if row["ancestor"] == args.ancestor)
        c.require(task["execution_key"] == args.execution_key, "Undeclared or replacement original execution key")
        c.require(c.sha(args.base_archive) == c.BASE_ARCHIVE and Path(args.base_archive).stat().st_size == 279759
                  and c.sha(args.base_source_manifest) == c.BASE_SOURCE, "Original base archive/source changed")
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[name] = "1"
        sys.dont_write_bytecode = True
        sys.path.insert(0,str(Path(args.base_source_manifest).resolve().parent))
        import torch
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        import paired_global_objective_v1 as q
        import dynamic_pair_actor_root_v1 as actor
        import finite_public_catalog_v1 as catalogs
        import qualify_native_catalog_v1 as qualification
        c.require(all(Path(sys.modules[name[:-3]].__file__).resolve().parent == Path(args.source_manifest).resolve().parent
                      for name in c.LOCKED_MODULES), "Candidate imported a module outside its sealed source")
        q.verify_source(args.base_source_manifest,c.BASE_SOURCE)
        environment = q.runtime_identity()
        c.require(environment == protocol["runtime"]["environment"] and q.digest(environment) == c.ENVIRONMENT,
                  "This original task differs from the observed 18-field runtime")
        global_rng = torch.get_rng_state().clone()
        c.write_json(root/"ENVIRONMENT.json", {"environment": environment, "environment_sha256": c.ENVIRONMENT})
        scientific = _qualify(args,root,protocol,q,actor,catalogs,qualification,torch)
        c.require(torch.equal(global_rng,torch.get_rng_state()) and q.runtime_identity() == environment,
                  "Original task changed process-global Torch RNG or runtime")
        c.verify_source(args.source_manifest,protocol); q.verify_source(args.base_source_manifest,c.BASE_SOURCE)
        receipt = {"schema": c.PROFILE+".task", "status": "complete", **task, **scientific,
            "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
            "execution_plan_sha256": args.execution_plan_sha256, "base_source_sha256": c.BASE_SOURCE,
            "environment": environment, "environment_sha256": c.ENVIRONMENT,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False, "overall_execution_qualification": False,
            "scientific_gate_requires_all_four_new_tasks": True,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_seal": time.perf_counter()-began}
        pin = c.seal_task(root,receipt)
        c.verify_task(root,pin,protocol,args.protocol_sha256)
        print(json.dumps({"status": "complete", "task_sha256": pin, "native_counts": receipt["native_counts"]},sort_keys=True))
    except BaseException as error:
        if created:
            c.write_json(root/"FAILED.json", {**claim, "status": "failed", "exception": type(error).__name__,
                "message": str(error), "traceback": traceback.format_exc(), "all_existing_prefix_bytes_must_be_retained": True,
                "failure_is_not_a_declared_cap": True, "partial_population_admissible": False,
                "TRAIN_DEV_TEST_opened": False, "cpu_seconds": time.process_time()-cpu,
                "wall_seconds": time.perf_counter()-began})
        raise


if __name__ == "__main__":
    main()
