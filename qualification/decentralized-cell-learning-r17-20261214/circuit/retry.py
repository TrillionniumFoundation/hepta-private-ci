"""Exact historical retry envelopes; no agent calls and no production changes."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path

PANEL_SHA = "ea9b1a0a899c99fe90b2fc356685d443634158889e5d6f8d8882d0a76a721102"
PROTOCOL_SHA = "f3b4ad4c40a78c4187efd90e3705dcd4421404b67a77fb3bd7dc38d197230b30"
CONFIGS = tuple("cfmo")
POLICIES = [(a,) for a in CONFIGS] + list(itertools.product(CONFIGS, repeat=2))
PERMS = tuple(itertools.permutations(range(4)))
RHO = (0, 4, 16)  # Units of 1/256 throughout the overhead grids.
GATE = (0, 1, 4, 16)
METHODS = {
    "single": (POLICIES[:4], "lo"),
    "repeat_robust": ([p for p in POLICIES if len(p) == 1 or p[0] == p[1]], "lo"),
    "robust": (POLICIES, "lo"),
    "independent": (POLICIES, "ind"),
    "identity": (POLICIES, "id"),
}


def average(values):
    values = list(values)
    return sum(values, F(0)) / len(values)


def group_key(task_id, task):
    return task["domain"] + ":" + (task["group"] or task_id)


def units(atoms):
    return [256 * y - min(turns, 64) for y, turns in atoms]


def envelope(task, policy, rho=0, gate=0):
    first = task["results"][policy[0]]
    base = F(sum(units(first)), 1024)
    if len(policy) == 1:
        return {"lo": base, "hi": base, "ind": base, "id": base, "calls": F(1)}
    second = units(task["results"][policy[1]])
    failed = [i for i, (y, _) in enumerate(first) if not y]
    k, ordered = len(failed), sorted(second)
    offset = base - F(k * rho, 1024) - F(gate, 256)
    return {
        "lo": offset + F(sum(ordered[:k]), 1024),
        "hi": offset + F(sum(ordered[4 - k:]), 1024),
        "ind": offset + F(k * sum(second), 4096),
        "id": offset + F(sum(second[i] for i in failed), 1024),
        "calls": F(4 + k, 4),
    }


def permuted_utility(task, policy, permutation, rho=0, gate=0):
    first = task["results"][policy[0]]
    if len(policy) == 1:
        return F(sum(units(first)), 1024)
    second = task["results"][policy[1]]
    total = 0
    for i, (success_a, turns_a) in enumerate(first):
        success, turns_b = success_a, 0
        if not success_a:
            success, turns_b = second[permutation[i]]
        total += 256 * success - min(turns_a, 64)
        if not success_a:
            total -= min(turns_b, 64) + rho
    return F(total, 1024) - F(gate, 256)


def load_panel(path):
    raw = Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PANEL_SHA
    panel = json.loads(raw)
    tasks = panel["tasks"]
    assert len(tasks) == 278
    for task in tasks.values():
        assert sorted(task["results"]) == list(CONFIGS)
        assert task["domain"] in ("airline", "retail", "telecom")
        assert (task["group"] is None) == (task["domain"] == "telecom")
        for atoms in task["results"].values():
            assert len(atoms) == 4
            assert all(y in (0, 1) and isinstance(t, int) and t >= 0 for y, t in atoms)
    return panel


def build_groups(tasks):
    groups = defaultdict(list)
    for task_id, task in sorted(tasks.items()):
        groups[group_key(task_id, task)].append(task_id)
    return dict(groups)


def fit_choices(tasks, groups, rho, gate):
    # Task equal within owner, then owner equal within domain.
    scores = {
        g: {p: {s: average(envelope(tasks[t], p, rho, gate)[s] for t in ids)
                for s in ("lo", "ind", "id")} for p in POLICIES}
        for g, ids in groups.items()
    }
    by_domain = defaultdict(list)
    for g, ids in groups.items():
        by_domain[tasks[ids[0]]["domain"]].append(g)
    sums = {
        d: {p: {s: sum(scores[g][p][s] for g in gs) for s in ("lo", "ind", "id")}
            for p in POLICIES} for d, gs in by_domain.items()
    }
    choices = {}
    for g, ids in groups.items():
        domain = tasks[ids[0]]["domain"]
        assert len(by_domain[domain]) > 1
        choices[g] = {}
        for method, (candidates, score) in METHODS.items():
            # Candidate order implements the frozen fewer-calls/lexicographic tie break.
            choices[g][method] = max(
                candidates, key=lambda p: sums[domain][p][score] - scores[g][p][score]
            )
    return choices


def cohort_weights(tasks, groups, domains, weighting):
    chosen = {g: ids for g, ids in groups.items() if tasks[ids[0]]["domain"] in domains}
    count = sum(map(len, chosen.values()))
    return {t: F(1, count) if weighting == "task" else F(1, len(chosen) * len(ids))
            for ids in chosen.values() for t in ids}


def summarize(tasks, groups, choices, weights, method, rho, gate):
    metrics = defaultdict(F)
    common = [F(0) for _ in PERMS]
    frequency = Counter()
    group_deltas = defaultdict(list)
    selected_groups = set()
    for task_id, weight in weights.items():
        task = tasks[task_id]
        group = group_key(task_id, task)
        policy = choices[group][method]
        baseline = envelope(task, choices[group]["single"], rho, gate)["lo"]
        record = envelope(task, policy, rho, gate)
        for key, value in record.items():
            metrics[key] += weight * value
        metrics["baseline"] += weight * baseline
        metrics["pair_fraction"] += weight * (len(policy) == 2)
        group_deltas[group].append(record["lo"] - baseline)
        selected_groups.add(group)
        frequency[">".join(policy)] += 1
        for index, permutation in enumerate(PERMS):
            common[index] += weight * permuted_utility(task, policy, permutation, rho, gate)
    metrics["shared_lo"], metrics["shared_hi"] = min(common), max(common)
    metrics["delta_lo"] = metrics["lo"] - metrics["baseline"]
    metrics["delta_hi"] = metrics["hi"] - metrics["baseline"]
    assert metrics["lo"] <= metrics["shared_lo"] <= metrics["shared_hi"] <= metrics["hi"]
    assert metrics["lo"] <= metrics["ind"] <= metrics["hi"]
    assert metrics["lo"] <= metrics["id"] <= metrics["hi"]
    # If conditional gate error <= epsilon on selected pair tasks, the lower
    # advantage loses no more than this coefficient * epsilon.
    metrics["gate_error_coefficient"] = metrics["pair_fraction"] * (F(5, 4) + F(rho, 256))
    if metrics["pair_fraction"]:
        metrics["extra_gate_cost_allowance"] = metrics["delta_lo"] / metrics["pair_fraction"]
        metrics["conditional_gate_error_allowance"] = (
            metrics["delta_lo"] / metrics["gate_error_coefficient"]
        )
    signs = Counter((average(v) > 0) - (average(v) < 0) for v in group_deltas.values())
    return {
        "groups": len(selected_groups), "tasks": len(weights), "metrics": dict(metrics),
        "task_policy_counts": dict(sorted(frequency.items())),
        "group_lower_difference_signs": {"positive": signs[1], "zero": signs[0], "negative": signs[-1]},
        "common_permutation_scores": common,
    }


def encode(value):
    if isinstance(value, F):
        return {"exact": str(value), "value": float(value)}
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def analyze(panel):
    tasks, groups = panel["tasks"], build_groups(panel["tasks"])
    assert len(groups) == 201
    cohorts = {
        "owner_task_weighted": (("airline", "retail"), "task"),
        "owner_equal": (("airline", "retail"), "group"),
        "airline_owner_equal": (("airline",), "group"),
        "retail_owner_equal": (("retail",), "group"),
        "telecom_task_holdout_only": (("telecom",), "task"),
        "all_task_weighted": (("airline", "retail", "telecom"), "task"),
    }
    result = {
        "input_sha256": PANEL_SHA, "protocol_sha256": PROTOCOL_SHA,
        "uncertainty": "empirical marginals; rectangular primary; shared role permutation conditional",
        "status": "previously exposed historical development panel; no executed retry",
        "source_sha256": panel["source_sha256"],
        "permutation_order": PERMS, "settings": {},
    }
    for rho, gate in itertools.product(RHO, GATE):
        choices = fit_choices(tasks, groups, rho, gate)
        setting = {"rho": F(rho, 256), "gate_cost": F(gate, 256), "cohorts": {}}
        for name, (domains, weighting) in cohorts.items():
            weights = cohort_weights(tasks, groups, domains, weighting)
            setting["cohorts"][name] = {
                m: summarize(tasks, groups, choices, weights, m, rho, gate) for m in METHODS
            }
        setting["choices"] = {
            g: {m: ">".join(p) for m, p in ms.items()} for g, ms in choices.items()
        }
        result["settings"][f"rho_{rho}_gate_{gate}"] = setting
    return encode(result)


def main():
    if not __debug__:
        raise SystemExit("Run without -O: assertions enforce input and certificate boundaries.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=Path(__file__).parent / "inputs/panel.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol = Path(__file__).with_name("PROTOCOL.md").read_bytes()
    assert hashlib.sha256(protocol).hexdigest() == PROTOCOL_SHA
    result = analyze(load_panel(args.panel))
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(args.output), "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
