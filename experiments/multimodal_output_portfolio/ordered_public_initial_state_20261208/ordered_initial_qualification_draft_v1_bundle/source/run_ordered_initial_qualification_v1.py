"""Run one original ancestor's ordered initial-state interface qualification.

This program never submits jobs or extends the declared population. Complete
original files and a separate official provider ledger remain required.
"""

import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback

import ordered_initial_qualification_contract_v1 as c


def main():
    began, cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("protocol", "protocol-sha256", "source-manifest", "execution-plan", "execution-plan-sha256",
                 "base-archive", "base-source-manifest", "ancestor-root", "execution-key", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--ancestor", choices=c.ANCESTORS, required=True)
    args = parser.parse_args()
    root, created = Path(args.output).resolve(), False
    claim = {"schema": c.PROFILE + ".claim", "ancestor": args.ancestor, "execution_key": args.execution_key,
             "protocol_sha256": args.protocol_sha256, "optimizer_updates": 0}
    try:
        c.require(all(not root.is_relative_to(Path(path).resolve()) for path in
            (Path(args.protocol).parent, Path(args.base_source_manifest).parent, args.ancestor_root)),
            "Output cannot alter immutable scientific inputs")
        root.mkdir(parents=True, exist_ok=False); created = True
        c.write_json(root / "CLAIM.json", claim)
        protocol = c.read_protocol(args.protocol, args.protocol_sha256)
        c.verify_source(args.source_manifest, protocol)
        c.require(c.sha(__file__) == protocol["source_files"][Path(__file__).name], "Runner outside sealed source")
        c.verify_inputs(Path(args.protocol).resolve().parent / "inputs", protocol)
        plan = c.read_pinned(args.execution_plan, args.execution_plan_sha256)
        c.require(plan == {"schema": c.PROFILE + ".execution-plan", "protocol_sha256": args.protocol_sha256,
            "source_manifest_sha256": protocol["source_manifest_sha256"], "tasks": c.task_rows(args.protocol_sha256)},
            "Original logical execution plan changed")
        task = next(row for row in plan["tasks"] if row["ancestor"] == args.ancestor)
        c.require(task["execution_key"] == args.execution_key, "Undeclared or replacement execution key")
        c.require(c.sha(args.base_archive) == c.BASE_ARCHIVE and Path(args.base_archive).stat().st_size == 279759
                  and c.sha(args.base_source_manifest) == c.BASE_SOURCE, "Original base archive/source changed")
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[name] = "1"
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(Path(args.base_source_manifest).resolve().parent))
        import torch
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        import paired_global_objective_v1 as q
        import qualify_ordered_initial_v1 as qualification
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor

        c.require(all(Path(sys.modules[name[:-3]].__file__).resolve().parent == Path(args.source_manifest).resolve().parent
                      for name in c.LOCKED_MODULES), "Imported a module outside sealed scientific source")
        q.verify_source(args.base_source_manifest, c.BASE_SOURCE)
        c.require(Path(q.sampled_model_v3.__file__).resolve().is_relative_to(Path(args.base_source_manifest).resolve().parent)
                  and qualification.EXPECTED_COUNTS == c.COUNTS and qualification.NAMESPACE == c.EXPERIMENT["namespace"]
                  and qualification.SOURCE_ID == c.EXPERIMENT["source_id"] and qualification.SUBSET == c.EXPERIMENT["observed_subset"]
                  and qualification.declared_streams(c.STUDY_SEEDS[args.ancestor]) == c.streams(args.ancestor),
                  "Native source, original public case or predeclared stream law differs")
        environment = q.runtime_identity()
        c.require(environment == protocol["runtime"]["environment"] and q.digest(environment) == c.ENVIRONMENT,
                  "Original task differs from the observed 18-field runtime")
        global_rng = torch.get_rng_state().clone()
        c.write_json(root / "ENVIRONMENT.json", {"environment": environment, "environment_sha256": c.ENVIRONMENT})
        entry = next(row for row in protocol["ancestor_inputs"] if row["label"] == args.ancestor)
        c.write_json(root / "ANCESTOR_LOAD_STARTED.json", {"ancestor": args.ancestor, "entry": entry,
            "original_loader_invocations": 1, "internal_module_constructor_count_not_inferred_from_loader_invocations": True})
        model, imported = load_sampled_ancestor(args.ancestor_root, entry)
        c.write_json(root / "ANCESTOR_IMPORT_ORIGINAL.json", imported)
        result = qualification.qualify(model, study_seed=c.STUDY_SEEDS[args.ancestor], output=root / "QUALIFY")
        qualification_pin = c.sha(root / "QUALIFY/QUALIFICATION.json")
        c.require(c.verify_qualification(root / "QUALIFY", qualification_pin, args.ancestor) == result,
                  "Recorded and returned qualification differ")
        c.require(torch.equal(global_rng, torch.get_rng_state()) and q.runtime_identity() == environment,
                  "Original task changed process-global Torch RNG or runtime")
        c.verify_source(args.source_manifest, protocol); q.verify_source(args.base_source_manifest, c.BASE_SOURCE)
        receipt = {"schema": c.PROFILE + ".task", "status": "complete", **task,
            "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
            "execution_plan_sha256": args.execution_plan_sha256, "base_source_sha256": c.BASE_SOURCE,
            "environment": environment, "environment_sha256": c.ENVIRONMENT,
            "ancestor_file_sha256": entry["file_sha256"], "ancestor_model_sha256": entry["model_sha256"],
            "qualification_sha256": qualification_pin, "counts": result["counts"], "original_ancestor_loader_calls": 1,
            "frozen_base_unchanged": True, "adapter_changed_only_by_declared_assignment": True,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False, "overall_execution_qualification": False,
            "scientific_gate_requires_all_four_new_tasks": True,
            "quality_long_context_or_full_training_gradient_qualified": False,
            "cpu_seconds": time.process_time() - cpu, "wall_seconds_before_seal": time.perf_counter() - began}
        pin = c.seal_task(root, receipt)
        c.verify_task(root, pin, protocol, args.protocol_sha256)
        print(json.dumps({"status": "complete", "task_sha256": pin, "counts": receipt["counts"]}, sort_keys=True))
    except BaseException as error:
        if created:
            c.write_json(root / "FAILED.json", {**claim, "status": "failed", "exception": type(error).__name__,
                "message": str(error), "traceback": traceback.format_exc(), "all_existing_prefix_bytes_must_be_retained": True,
                "failure_does_not_imply_zero_native_work": True, "partial_population_admissible": False,
                "automatic_scientific_retry": False, "TRAIN_DEV_TEST_opened": False,
                "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - began})
        raise


if __name__ == "__main__":
    main()
