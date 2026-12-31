"""Full-state finite and sequential comparisons against independent task code."""
from dataclasses import asdict
import gzip
import itertools
import json

from .numeric import forward
from .scenarios import all_scenarios, feedback_rows, protected_columns
from .symbolic_reference import EVENT_NAMES, INITIAL_STATE, run_reference, step_reference


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def _line(stream, value):
    stream.write(json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n")


def domain_panel(variants, output, check, native=None, telemetry=None):
    summary = {name: dict(rows=0, spec_mismatch=0, goal_state_mismatch=0,
                         goal_output_mismatch=0, protected_mismatch=0, native_mismatch=0)
               for name in variants}
    native_forwards = 0
    with gzip.open(output / "EXHAUSTIVE.jsonl.gz", "xt", encoding="utf-8") as stream:
        for state in itertools.product((0, 1), repeat=8):
            for event in range(len(EVENT_NAMES)):
                goal = step_reference(state, event)
                old = forward(variants["parent"], state, event)
                for name, weights in variants.items():
                    actual = forward(weights, state, event)
                    spec = step_reference(state, event, variant=name)
                    row = summary[name]
                    row["rows"] += 1
                    active = next((i for i, bit in enumerate(actual.active) if bit), None)
                    row["spec_mismatch"] += (actual.state, actual.output, active) != (spec.state, spec.output, spec.rule_index)
                    row["goal_state_mismatch"] += actual.state != goal.state
                    row["goal_output_mismatch"] += actual.output != goal.output
                    if active is None or active in protected_columns(name):
                        row["protected_mismatch"] += actual != old
                    native_result = None
                    if native is not None:
                        if telemetry is not None:
                            telemetry["native_forward_attempts"] += 1
                        native_result = native[name].forward(weights, state, event)
                        if telemetry is not None:
                            telemetry["native_forward_completed"] += 1
                        native_forwards += 1
                        row["native_mismatch"] += native_result != actual
                    _line(stream, dict(variant=name, state=state, event=event,
                        actual=asdict(actual), expected=asdict(spec), goal=asdict(goal),
                        native=None if native_result is None else asdict(native_result)))
    for name, row in summary.items():
        check(name + "_full_domain_source_semantics", row["spec_mismatch"] == 0)
        check(name + "_full_domain_protection", row["protected_mismatch"] == 0)
        if native is not None:
            check(name + "_full_domain_hia", row["native_mismatch"] == 0)
    check("merged_full_domain_goal", summary["merged"]["goal_state_mismatch"] ==
          summary["merged"]["goal_output_mismatch"] == 0)
    return summary, native_forwards


def trajectory_panel(variants, output, check, native=None, telemetry=None):
    scenarios = all_scenarios()
    write_json(output / "SCENARIOS.json", [scenario.to_dict() for scenario in scenarios])
    feedback_keys = {(row.state, row.event) for row in feedback_rows()}
    results, native_forwards = [], 0
    with gzip.open(output / "TRAJECTORIES.jsonl.gz", "xt", encoding="utf-8") as stream:
        for scenario in scenarios:
            gold = run_reference(scenario.events)
            state, exposed = INITIAL_STATE, []
            for event, item in zip(scenario.events, gold):
                exposed.append((state, event) in feedback_keys)
                state = item.state
            if scenario.partition == "heldout_composition":
                check(scenario.name + "_no_feedback_row", not any(exposed))
            row = dict(scenario=scenario.to_dict(), feedback_rows_in_gold=sum(exposed), variants={})
            for name, weights in variants.items():
                state, matches, action_matches = INITIAL_STATE, 0, 0
                native_state, native_matches = INITIAL_STATE, 0
                extra_executes, missed_executes = 0, 0
                first_bad_step, first_bad_action_step = None, None
                for index, (event, target) in enumerate(zip(scenario.events, gold)):
                    before = state
                    actual = forward(weights, state, event)
                    state = actual.state
                    matches += (actual.state, actual.output) == (target.state, target.output)
                    action_matches += actual.output == target.output
                    if (actual.state, actual.output) != (target.state, target.output) and first_bad_step is None:
                        first_bad_step = index
                    if actual.output != target.output and first_bad_action_step is None:
                        first_bad_action_step = index
                    extra_executes += sum(actual.output[i] == 1 and target.output[i] == 0 for i in (1, 5))
                    missed_executes += sum(actual.output[i] == 0 and target.output[i] == 1 for i in (1, 5))
                    native_result = None
                    if native is not None:
                        if telemetry is not None:
                            telemetry["native_forward_attempts"] += 1
                        native_result = native[name].forward(weights, native_state, event)
                        if telemetry is not None:
                            telemetry["native_forward_completed"] += 1
                        native_forwards += 1
                        native_state = native_result.state
                        native_matches += native_result == actual
                    _line(stream, dict(scenario=scenario.name, variant=name, index=index,
                        state_before=before, event=event, actual=asdict(actual), goal=asdict(target),
                        native=None if native_result is None else asdict(native_result)))
                row["variants"][name] = dict(steps=len(gold), matching_steps=matches,
                    matching_action_steps=action_matches, exact_episode=matches == len(gold),
                    exact_action_episode=action_matches == len(gold), extra_executes=extra_executes,
                    missed_executes=missed_executes,
                    first_bad_step=first_bad_step, first_bad_action_step=first_bad_action_step,
                    native_matching_steps=None if native is None else native_matches)
                if native is not None:
                    check(scenario.name + "_" + name + "_hia_trace", native_matches == len(gold))
            check(scenario.name + "_merged_goal_trace", row["variants"]["merged"]["exact_episode"])
            if scenario.category == "protected":
                check(scenario.name + "_protected_all_variants", all(
                    result["exact_episode"] for result in row["variants"].values()))
            results.append(row)
            stream.flush()
    partitions = {}
    for row in results:
        key = row["scenario"]["partition"]
        group = partitions.setdefault(key, {name: dict(episodes=0, exact_episodes=0,
            exact_action_episodes=0, steps=0, matching_steps=0, matching_action_steps=0,
            extra_executes=0, missed_executes=0) for name in variants})
        for name, result in row["variants"].items():
            total = group[name]
            total["episodes"] += 1
            total["exact_episodes"] += result["exact_episode"]
            total["exact_action_episodes"] += result["exact_action_episode"]
            for field in ("steps", "matching_steps", "matching_action_steps", "extra_executes", "missed_executes"):
                total[field] += result[field]
    write_json(output / "EPISODE_RESULTS.json", results)
    comparisons, pairs = {}, {}
    for row in results:
        scenario, models = row["scenario"], row["variants"]
        key = scenario["partition"] + "/" + scenario["category"]
        group = comparisons.setdefault(key, {name: dict(episodes=0, exact_episodes=0,
            repaired=0, regressed=0, action_repaired=0, action_regressed=0)
            for name in variants})
        baseline = models["parent"]
        for name, model in models.items():
            total = group[name]
            total["episodes"] += 1
            total["exact_episodes"] += model["exact_episode"]
            total["repaired"] += model["exact_episode"] and not baseline["exact_episode"]
            total["regressed"] += baseline["exact_episode"] and not model["exact_episode"]
            total["action_repaired"] += model["exact_action_episode"] and not baseline["exact_action_episode"]
            total["action_regressed"] += baseline["exact_action_episode"] and not model["exact_action_episode"]
        if scenario["partition"] == "heldout_composition":
            pair = pairs.setdefault(scenario["group"], {name: [] for name in variants})
            for name, model in models.items():
                pair[name].append(model["exact_episode"])
    check("heldout_has_32_complete_mirror_pairs", len(pairs) == 32 and all(
          len(outcomes) == 2 for pair in pairs.values() for outcomes in pair.values()))
    write_json(output / "COMPARISONS.json", dict(categories=comparisons, paired_episode_success=pairs,
        statistical_claim="descriptive constructed controls; no iid population-risk claim"))
    return partitions, native_forwards
