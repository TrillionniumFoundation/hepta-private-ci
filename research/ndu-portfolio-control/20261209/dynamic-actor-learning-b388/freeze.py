"""Validate the entire FIT family and all actor endpoints before confirmation."""

import argparse
from pathlib import Path

from common import read, require, sha, verify_source, write
from evidence import block
from fixed_family import select_complete_fit, words
from plan import case, identity, jobs, population, protocol, runs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blocks", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    own = verify_source(source, "SOURCE_MANIFEST.json")
    mapping = read(args.blocks)
    expected = [j for j in jobs() if j["role"] != "CONFIRMATION"]
    require(set(mapping) == {j["job_id"] for j in expected} and len(mapping) == 94,
            "All 62 fixed-family and 32 actor training shards must precede the freeze")
    for root in (source, *[Path(path).resolve() for path in mapping.values()]):
        require(not args.output.resolve().is_relative_to(root) and not root.is_relative_to(args.output.resolve()),
                "The global freeze output overlaps immutable source or evidence")
    args.output.mkdir(parents=True, exist_ok=False)
    pins, frozen_generators, retained, fit_rows = None, set(), {}, []
    for job in expected:
        directory = Path(mapping[job["job_id"]])
        result, tasks, inventory_hash = block(directory, job, pins)
        if pins is None:
            pins = result["source_pins"]
            require(pins["source_manifest_sha256"] == own and pins["population_sha256"] == identity(population()),
                    "The executing source or original population differs")
        frozen_generators.add(result["ancestor_frozen_generator_sha256"])
        retained[job["job_id"]] = {"result_sha256": sha(directory / "RESULTS.json"),
                                   "inventory_sha256": inventory_hash}
        if job["role"] == "FIT":
            require(result["model_sha256"] == protocol()["ancestor_full_imported_state_sha256"],
                    "A fixed baseline used a different generator/actor ancestor")
            for row in tasks:
                fit_rows.append({"actions": row["fixed_actions"], "case_id": row["case_id"], "role": row["role"],
                                 "complete_particle_paths": row["complete_paths"], "complete_media_files": row["media_files"],
                                 "joint_risk": row["joint"]})
        elif job["block"] == 0:
            require(read(directory / "ADMISSION.json")["initial_model_sha256"] == protocol()["ancestor_full_imported_state_sha256"],
                    "Actor profiles or replicas did not share exact common initialization")
        else:
            previous = Path(mapping[job["previous"]])
            require(read(directory / "INITIAL.json")["tensor_tree_sha256"] == read(previous / "FINAL.json")["tensor_tree_sha256"]
                    and read(directory / "PREDECESSOR.json")["checkpoint_sha256"] == read(previous / "FINAL.json")["sha256"],
                    "Complete model/Adam payload was not restored across the registered shard boundary")
    require(len(frozen_generators) == 1, "Any arm changed the common non-actor generator or buffers")
    selection = select_complete_fit(fit_rows, 190, [case("FIT", i)["case_id"] for i in range(30)], 3)
    write(args.output / "FIT_SELECTION.json", selection)
    endpoints = []
    for run in runs():
        directory = Path(mapping[f"TRAIN/{run['run_id']}/7"])
        final, restored = read(directory / "FINAL.json"), read(directory / "RESTORED.json")
        require(final["completed_updates"] == 120 and set(final["optimizer_step_counts"].values()) == {120},
                "A selected actor endpoint is not exactly 120 complete updates")
        endpoints.append({"run_id": run["run_id"], "final_checkpoint_sha256": final["sha256"],
                          "final_receipt_sha256": sha(directory / "FINAL.json"),
                          "result_sha256": sha(directory / "RESULTS.json"), "model_sha256": restored["model_sha256"]})
    write(args.output / "FROZEN.json", {"status": "all_fixed_candidates_and_actor_endpoints_frozen", "source_pins": pins,
          "complete_fixed_candidates": 247, "complete_fixed_FIT_cases": 7410, "fixed_FIT_paths": 29640,
          "trained_endpoints": endpoints, "actual_optimizer_updates": 480,
          "ancestor_frozen_generator_sha256": next(iter(frozen_generators)),
          "fit_selection_sha256": sha(args.output / "FIT_SELECTION.json"), "all_preconfirmation_shards": retained,
          "selection_used_confirmation": False, "before_any_confirmation": True,
          "actual_dispatch_order_requires_the_platform_journal": True,
          "fixed_family_population_optimality_claimed": False})


if __name__ == "__main__":
    main()
