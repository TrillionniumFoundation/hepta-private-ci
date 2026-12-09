"""Restore all eight original full endpoints and freeze nine models before FIT."""

import argparse
from pathlib import Path
import sys
import traceback

sys.dont_write_bytecode = True

from admission import inventory, read, require, sha, write
from study_admission import admit, load_experiment, paths


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "rr-source", "training-source", "ancestors", "data", "rr-qualification",
                 "blocks", "bridge-qualification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        setattr(args, name, value.resolve())
    root = Path(__file__).resolve().parent
    paths(args)
    from plan import identity
    from study_plan import jobs, prefix, protocol, runs
    from study_runner import bridge_admission
    from train_state import restore
    import torch
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    p = protocol()
    pins = admit(args, root, p, identity(jobs(p)))
    registration = read(root / "REGISTRATION.json")
    require(registration["population_sha256"] == pins["population_sha256"]
            and registration["protocol_sha256"] == pins["protocol_sha256"], "The original study registration changed")
    qualification = bridge_admission(args.bridge_qualification, pins)
    mapping = read(args.blocks)
    training_jobs = [row for row in jobs(p) if row["role"] == "TRAIN"]
    require(set(mapping) == {row["job_id"] for row in training_jobs}, "All64 original training blocks must finish before freeze")
    immutable = [root, *[value for name, value in vars(args).items() if name != "output"], *[Path(value).resolve() for value in mapping.values()]]
    require(all(not args.output.is_relative_to(path) and not path.is_relative_to(args.output) for path in immutable),
            "Freeze output overlaps immutable source or original study evidence")
    args.output.mkdir(parents=True, exist_ok=False)
    completed, endpoints = [], {}
    try:
        experiment = load_experiment(args, p)
        rng_before = experiment.random_identity()
        for run in runs(p):
            previous = None
            for block in range(8):
                key = f"TRAIN/{run['run_id']}/{block}"
                directory = Path(mapping[key]).resolve()
                require(not (directory / "FAILED.json").exists(), "A failed training block cannot become an endpoint")
                result, initial, final, restored = [read(directory / name) for name in ("RESULTS.json", "INITIAL.json", "FINAL.json", "RESTORED.json")]
                require(result["status"] == "complete_registered_NDU_training_block" and result["job_id"] == key
                        and result["source_pins"] == pins and result["run"] == run
                        and result["completed_updates"] == final["completed_updates"] == 15 * (block + 1)
                        and result["actual_optimizer_updates"] == result["actual_autograd_calls"] == 15
                        and len(result["cases"]) == 15
                        and [row["case_id"] for row in result["cases"]] == prefix(p, run, 15*(block+1))[15*block:],
                        "An original training block has incomplete state or case population")
                require(sha(directory / "FINAL.pt") == final["sha256"] == result["final_checkpoint_sha256"]
                        and sha(directory / "INITIAL.pt") == initial["sha256"] == result["initial_checkpoint_sha256"]
                        and sha(directory / "FINAL.json") == result["final_receipt_sha256"]
                        and sha(directory / "RESTORED.json") == result["restored_receipt_sha256"]
                        and restored["model_sha256"] == final["model_sha256"]
                        and restored["optimizer_sha256"] == final["optimizer_sha256"]
                        and restored["dual_state"] == final["dual_state"] == result["final_dual_state"]
                        and restored["completed_case_ids"] == prefix(p, run, 15*(block+1))
                        and len(restored["optimizer_step_counts"]) == 55
                        and set(restored["optimizer_step_counts"].values()) == {15*(block+1)},
                        "The original complete model/Adam/dual restore or byte binding differs")
                require(read(directory / "ADMISSION.json")["bridge_qualification_sha256"] == qualification,
                        "A training block did not use the original bridge gate")
                if previous is not None:
                    require(initial["tensor_tree_sha256"] == previous["tensor_tree_sha256"], "A resumed block changed its complete predecessor state")
                previous = final
                completed.append({"job_id": key, "directory": str(directory), "result_sha256": sha(directory / "RESULTS.json"),
                                  "final_checkpoint_sha256": final["sha256"], "final_receipt_sha256": sha(directory / "FINAL.json")})
            model, optimizer, cases, dual = restore(experiment, directory / "FINAL.pt", final["sha256"], run, 120, pins, p)
            endpoints[run["run_id"]] = {"model_sha256": experiment.digest(model.state_dict()), "checkpoint_sha256": final["sha256"],
                "checkpoint_bytes": (directory / "FINAL.pt").stat().st_size, "optimizer_sha256": experiment.digest(optimizer.state_dict()),
                "frozen_identity": experiment.frozen_identity(model), "dual_state": dual,
                "predecessor_directory": str(directory), "completed_case_ids": cases,
                "actual_complete_original_restore": True, "run": run}
            del model, optimizer
        ancestor, imported = experiment.fresh()
        require(experiment.digest(ancestor.state_dict()) == p["imported_model_sha256"], "Wrong original fixed ancestor")
        endpoints = {"ancestor": {"model_sha256": experiment.digest(ancestor.state_dict()), "import_receipt": imported,
                                  "frozen_identity": experiment.frozen_identity(ancestor), "predecessor_directory": None}, **endpoints}
        require(len(endpoints) == 9 and len({row["frozen_identity"] for row in endpoints.values()}) == 1,
                "A candidate changed the frozen actor/critic/buffers or an endpoint is missing")
        require(experiment.random_identity() == rng_before and admit(args, root, p, pins["population_sha256"]) == pins,
                "Global RNG, original source or exact environment changed")
        write(args.output / "FROZEN.json", {"status": "all_nine_original_endpoints_frozen_before_FIT", "source_pins": pins,
              "bridge_qualification_sha256": qualification, "all_training_blocks": completed, "endpoints": endpoints,
              "actual_full_training_model_Adam_dual_restores": 8, "training_updates": 960,
              "new_forward_paths": 0, "new_autograd_calls": 0, "new_optimizer_updates": 0,
              "FIT_or_confirmation_results_read": False, "all_endpoints_must_be_reported": True})
        inventory(args.output)
    except BaseException as error:
        write(args.output / "FAILED.json", {"completed_training_blocks_checked": completed,
              "restored_endpoints": endpoints, "source_pins": pins, "exception": type(error).__name__,
              "message": str(error), "traceback": traceback.format_exc(), "no_partial_endpoint_freeze": True})
        inventory(args.output)
        raise


if __name__ == "__main__":
    main()
