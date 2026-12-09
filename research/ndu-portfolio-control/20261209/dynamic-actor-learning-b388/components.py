"""Deterministic pure information, role, budget and complete-population checks."""

from copy import deepcopy
from types import SimpleNamespace

from common import module_from, require, write
from fixed_family import select_complete_fit, words
from information_contract import history_clock_values, history_codes
from plan import case, endpoints, jobs, population, protocol, runs


def run(destination, dynamic_source):
    prior = module_from(dynamic_source / "components.py", "qualified_exact_stopped_policy_components")
    prior_result = destination.with_name("ORIGINAL_EXACT_COMPONENTS.json")
    prior.run(prior_result)
    p = protocol()
    registered = jobs()
    require(len(registered) == 108 and len({j["job_id"] for j in registered}) == 108,
            "The complete platform-bounded shard population differs")
    grouped = {role: [j for j in registered if j["role"] == role] for role in ("FIT", "TRAIN", "CONFIRMATION")}
    require([len(grouped[k]) for k in ("FIT", "TRAIN", "CONFIRMATION")] == [62, 32, 14], "Role counts differ")
    require([i for j in grouped["FIT"] for i in j["word_indices"]] == list(range(247)), "The fixed family is incomplete")
    require(sum(4 * len(j["word_indices"]) * len(j["case_indices"]) for j in grouped["FIT"]) == 29640
            and sum(4 * len(j["case_indices"]) for j in grouped["TRAIN"]) == 1920
            and sum(4 * len(j["case_indices"]) for j in grouped["CONFIRMATION"]) == 3360,
            "The unchanged scientific path denominator differs")
    for run_row in runs():
        selected = [j for j in grouped["TRAIN"] if j["run"]["run_id"] == run_row["run_id"]]
        require([i for j in selected for i in j["case_indices"]] == list(range(120)), "A training prefix is missing")
    for index in range(120):
        a = case("TRAIN", index, p["training_replicates"][0])
        fit = case("FIT", index % 30)
        require(a["input_seed"] == fit["input_seed"] and a["mask"] == fit["mask"], "Shared FIT input changed")
        require(a["particles"] != fit["particles"] and a["input_seed"] != case("CONFIRMATION", index)["input_seed"],
                "New training/confirmation innovations were reused")
    registered_population = population()
    random_cases = registered_population["FIT_cases"] + registered_population["confirmation_cases"] \
        + registered_population["qualification_cases"] \
        + [row for rows in registered_population["training_streams"].values() for row in rows]
    innovations = []
    input_seeds = set()
    for row in random_cases:
        input_seeds.add(row["input_seed"])
        innovations.extend(row["target_seeds"])
        for particle in row["particles"]:
            innovations.extend(particle["actor_seeds"] + particle["core_seeds"] + [particle["emission_seed"]])
    require(len(innovations) == len(set(innovations)) and not input_seeds.intersection(innovations),
            "Distinct owned innovation addresses collided")
    state = SimpleNamespace(steps=2, content_revision=1, core_transition_count=1, verified_revision=1,
                            verified_step=2, verify_fresh=True, stopped=False, feedback_external=False,
                            feedback=[.4, .3, .2], shared=[99], core={"event": 1}, slots=[17])
    control = SimpleNamespace(remaining=110 * .0001, initial=190 * .0001, horizon=3, elapsed_cpu_seconds=0,
                              elapsed_wall_seconds=0, cpu_limit_seconds=None, wall_limit_seconds=None,
                              remaining_steps=lambda value: max(0, 3 - value.steps))
    original = history_clock_values(state, control)
    require(history_codes(("shared", "verify"), state, control) == [1 / 8, 6 / 8, 0], "Full action-history encoding differs")
    changed = deepcopy(state)
    changed.feedback, changed.shared, changed.core, changed.slots = [-999, 888, 777], [-88], {"event": 0}, [-3]
    require(history_clock_values(changed, control) == original and len(original) == 17,
            "Intermediate numerical/verification state leaked into allowed coarse metadata")
    require(history_codes(("shared", "verify"), changed, control) == [1 / 8, 6 / 8, 0], "Continuous state leaked into action labels")
    ambiguous = SimpleNamespace(steps=2, content_revision=2, core_transition_count=2, verified_revision=-1,
                                verified_step=-1, verify_fresh=False, stopped=False)
    same_cost = deepcopy(control)
    same_cost.remaining = 130 * .0001
    require(history_codes(("image", "audio"), ambiguous, same_cost)
            != history_codes(("audio", "image"), ambiguous, same_cost),
            "Equal-cost histories with different action order were aliased")
    changed.steps = 3
    require(history_clock_values(changed, control) != original, "A legitimate discrete history update disappeared")
    negative = 0
    for change in ("physical_clock", "external_feedback"):
        s, c = deepcopy(state), deepcopy(control)
        if change == "physical_clock":
            c.elapsed_cpu_seconds = .01
        else:
            s.feedback_external = True
        try:
            history_clock_values(s, c)
        except ValueError:
            negative += 1
    require(negative == 2, "An undeclared information channel was admitted")
    cases = [case("FIT", i)["case_id"] for i in range(30)]
    family = words(190, 3)
    rows = [{"actions": word["actions"], "case_id": address, "role": "FIT", "complete_particle_paths": 4,
             "complete_media_files": 16, "joint_risk": float(index)}
            for index, word in enumerate(family) for address in cases]
    selected = select_complete_fit(rows, 190, cases, 3)
    require(selected["selected_index"] == 0 and len(selected["all_fit_mean_joint_risks"]) == 247,
            "Complete fixed selection changed")
    for altered in (rows[:-1], [{**row, "role": "CONFIRMATION"} if i == 0 else row for i, row in enumerate(rows)]):
        try:
            select_complete_fit(altered, 190, cases, 3)
        except ValueError:
            negative += 1
    require(negative == 4, "Incomplete or confirmation-fed selection was admitted")
    result = {"status": "passed", "actual_neural_calls": 0, "actual_random_draws": 0, "optimizer_updates": 0,
              "original_exact_stopped_policy_worlds": 1250, "complete_fixed_words": 247,
              "complete_main_shards": 108, "main_paths": 34920, "main_media_files": 139680,
              "optimized_actor_endpoints": 4, "all_confirmation_endpoints": len(endpoints()),
              "information_and_selection_negative_controls": negative,
              "equal_cost_action_order_distinguished": True,
              "distinct_owned_innovation_addresses": len(innovations),
              "distinct_public_input_seeds": len(input_seeds),
              "actual_new_path_or_gradient_interface_qualified": False}
    write(destination, result)
    return result


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("--dynamic-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.output, args.dynamic_source)
