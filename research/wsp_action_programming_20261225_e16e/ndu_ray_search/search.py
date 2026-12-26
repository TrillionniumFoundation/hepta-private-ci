import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import resource
import signal
import time
import traceback
import zipfile

import numpy as np
from ray_math import action_events, action_identity, meets_budget, policy_distribution, pooled, replace_distribution
from reference_data import load_reference, load_cases, pinned


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    content = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(content)
    return identity(content)


def integer_words(values):
    ratios = [float(value).as_integer_ratio() for value in values.ravel()]
    power = max(denominator.bit_length() - 1 for _, denominator in ratios)
    numerators = [numerator << (power - denominator.bit_length() + 1) for numerator, denominator in ratios]
    return np.array(numerators, dtype=object).reshape(values.shape), power


def compile_events(cases, direction, counts):
    integers, direction_power = integer_words(direction)
    events = []
    for world_index, case in enumerate(cases):
        feature_integers, feature_power = integer_words(case["features"])
        products = feature_integers @ integers.T
        denominator = 1 << (feature_power + direction_power)
        for position, (scores, mask, numerators) in enumerate(zip(case["scores"], case["masks"], products, strict=True)):
            fixed = max((selected for selected in (0, 4, 5) if mask[selected]), key=lambda selected: (scores[selected], -selected))
            lines = [(Fraction(), Fraction(float(scores[fixed])), fixed)]
            for selected in (1, 2, 3):
                if mask[selected]:
                    lines.append((Fraction(int(numerators[selected - 1]), denominator), Fraction(float(scores[selected])), selected))
            initial, state_events = action_events(lines)
            assert initial == case["zero_actions"][position]
            events.extend((point, world_index, position, exact, after) for point, exact, after in state_events)
            counts["compiled_states"] += 1
    events.sort()
    counts["state_switch_events"] += len(events)
    return events


def load_directions(fit_path, protocol):
    radius = Fraction(protocol["radius"])
    with zipfile.ZipFile(fit_path) as archive:
        members = archive.infolist()
        assert len(members) <= 32 and len({entry.filename for entry in members}) == len(members)
        assert sum(entry.file_size for entry in members) <= 8 << 20
        fitted = json.loads(archive.read("RESULT.json"))
        contract = json.loads(archive.read("PROTOCOL.json"))
        assert fitted["completed"] and fitted["source_sha256"] == protocol["source_action_fit_sha256"]
        assert contract["input_sha256"] == protocol["source_constraint_sha256"]
        directions = {}
        for label in protocol["directions"]:
            content = archive.read(label + ".f64le")
            assert hashlib.sha256(content).hexdigest() == fitted["arms"][label]["sha256"]
            direction = np.frombuffer(content, dtype="<f8").reshape(3, 53)
            assert np.isfinite(direction).all()
            assert sum((Fraction(float(value)) ** 2 for value in direction.ravel()), Fraction()) <= radius ** 2
            directions[label] = direction
    return directions


def sweep(cases, direction, baselines, reference, counts):
    events = compile_events(cases, direction, counts)
    actions = [bytearray(case["zero_actions"]) for case in cases]
    distributions = [policy_distribution(case, selected) for case, selected in zip(cases, actions, strict=True)]
    pool, calls = pooled(distributions)
    metrics = reference["summary"].metrics(pool, calls, reference["eta"])
    candidates, theoretical = {}, None
    curve_digest = hashlib.sha256()

    def consider(position, kind, lower=None, upper=None):
        nonlocal theoretical
        counts["evaluated_" + kind] += 1
        curve_digest.update(str(position).encode() + b":" + kind.encode() + b":" + str(metrics["J"]).encode() + b"\n")
        current = {"position": position, "kind": kind, "metrics": metrics.copy(), "lower": lower, "upper": upper}
        if theoretical is None or (metrics["J"], -position) > (theoretical["metrics"]["J"], -theoretical["position"]):
            theoretical = current
        if kind == "internal_point":
            return
        allowed = {"maximum_NDU": True, "E6_budgets": meets_budget(metrics, baselines["e6"]),
                   "zero159_parent_budgets": meets_budget(metrics, baselines["zero159"])}
        allowed["both_budgets"] = allowed["E6_budgets"] and allowed["zero159_parent_budgets"]
        for rule, accepted in allowed.items():
            previous = candidates.get(rule)
            if accepted and (previous is None or (metrics["J"], -position) > (previous["metrics"]["J"], -previous["position"])):
                candidates[rule] = dict(current, actions=b"".join(bytes(value) for value in actions),
                                        action_sha256=action_identity(actions))

    def apply(group, which):
        nonlocal calls, metrics
        affected = set()
        for _, world_index, position, exact, after in group:
            selected = exact if which == "point" else after
            if actions[world_index][position] != selected:
                if position in distributions[world_index]["reachable"]:
                    affected.add(world_index)
                actions[world_index][position] = selected
        for world_index in sorted(affected):
            replacement = policy_distribution(cases[world_index], actions[world_index])
            previous = distributions[world_index]
            replace_distribution(pool, previous, replacement, len(cases))
            calls += (replacement["calls"] - previous["calls"]) / len(cases)
            distributions[world_index] = replacement
            counts["affected_world_recomputations"] += 1
        if affected:
            metrics = reference["summary"].metrics(pool, calls, reference["eta"])

    consider(Fraction(), "endpoint")
    previous_point = Fraction()
    grouped = [(point, list(group)) for point, group in itertools.groupby(events, key=lambda event: event[0])]
    for point, group in grouped:
        if previous_point < point:
            consider((previous_point + point) / 2, "open_cell", previous_point, point)
        apply(group, "point")
        consider(point, "endpoint" if point in (0, 1) else "internal_point")
        apply(group, "after")
        previous_point = point
    if previous_point < 1:
        consider((previous_point + 1) / 2, "open_cell", previous_point, Fraction(1))
        consider(Fraction(1), "endpoint")
    counts["unique_event_positions"] += len(grouped)
    return candidates, theoretical, curve_digest.hexdigest()


def describe(record, summary):
    return {"position": str(record["position"]), "position_display": float(record["position"]), "kind": record["kind"],
            "cell": None if record["lower"] is None else [str(record["lower"]), str(record["upper"])],
            "metrics": summary.display(record["metrics"])}


def execute(options, protocol, progress):
    started = time.process_time()
    reference = load_reference(options.reference, protocol)
    directions = load_directions(options.fit, protocol)
    cases = load_cases(reference)
    counts = Counter()
    baselines = {}
    for label in ("zero159", "e6"):
        distributions = []
        for case in cases:
            selected = case["zero_actions" if label == "zero159" else "e6_actions"]
            distribution = policy_distribution(case, selected)
            original = reference["risk"].policy_pmf(case["law"], case["posterior_physical"], case["augmented"], selected, reference["counts"])
            assert distribution["payoff"] == original["payoff"] and distribution["calls"] == original["calls"]
            distributions.append(distribution)
        pool, calls = pooled(distributions)
        baselines[label] = reference["summary"].metrics(pool, calls, reference["eta"])
    result = {"completed": False, "rays": {}, "counts": {}, "new_model_backward_calls": 0,
              "selection_law": "learned", "production_adoption": False, "new_worlds": 0,
              "world_JSON_contains_both_laws": True, "finite_exposed_development_only": True}
    frozen = {"candidates": {}, "world_order": [case["name"] for case in cases],
              "world_states": [len(case["keys"]) for case in cases], "source": identity(Path(__file__).read_bytes()),
              "protocol": identity(Path(__file__).with_name("PROTOCOL.json").read_bytes()),
              "fit_archive": identity(options.fit.read_bytes()), "production_adoption": False}
    radius = Fraction(protocol["radius"])
    for label, direction in directions.items():
        progress.update(phase="ray_sweep", direction=label)
        ray_start = time.process_time()
        candidates, theoretical, digest = sweep(cases, direction, baselines, reference, counts)
        result["rays"][label] = {"theoretical_best": describe(theoretical, reference["summary"]), "candidates": {},
                                 "curve_sha256": digest, "CPU_seconds": time.process_time() - ray_start}
        for rule, record in candidates.items():
            name = label + "__" + rule
            parameters = np.array([float(Fraction(float(value)) * record["position"]) for value in direction.ravel()], dtype="<f8").reshape(3, 53)
            exact_norm_squared = sum((Fraction(float(value)) ** 2 for value in parameters.ravel()), Fraction())
            assert exact_norm_squared <= radius ** 2
            content = parameters.tobytes()
            (options.output / (name + ".f64le")).write_bytes(content)
            (options.output / (name + ".actions.private.bin")).write_bytes(record["actions"])
            details = describe(record, reference["summary"])
            details.update(parameters=identity(content), real_affine_actions=identity(record["actions"]),
                           exact_norm_squared=str(exact_norm_squared), exact_radius_pass=True)
            frozen["candidates"][name] = details
            result["rays"][label]["candidates"][rule] = details
        result["counts"] = dict(counts)
        save(options.output / (label + ".json"), result["rays"][label])
        print(json.dumps({"direction": label, "CPU_seconds": result["rays"][label]["CPU_seconds"],
                          "candidate_rules": list(candidates), "counts": dict(counts)}), flush=True)
    assert len(frozen["candidates"]) <= protocol["maximum_candidates"]
    frozen["candidate_count"] = len(frozen["candidates"])
    result["frozen_candidates"] = save(options.output / "FROZEN_PARAMETERS.private.json", frozen)
    result.update(completed=True, baseline_metrics={label: reference["summary"].display(value) for label, value in baselines.items()},
                  CPU_seconds=time.process_time() - started, original_baseline_distribution_comparisons=354,
                  counts=dict(counts), full_original_Actor_calls=0)
    return result


def interrupted(signum, frame):
    raise TimeoutError("frozen ray search resource limit")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(Path(__file__).with_name("PROTOCOL.json").read_bytes())
    save(options.output / "INTENT.json", {"protocol": protocol, "sources": {
        name: identity(Path(__file__).with_name(name).read_bytes())
        for name in ("search.py", "ray_math.py", "reference_data.py", "PROTOCOL.json")},
        "input_fit": identity(options.fit.read_bytes()), "provider": "local single-thread CPU after preserved cloud failure"})
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["CPU_soft_seconds"], protocol["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["address_space_bytes"], protocol["address_space_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(protocol["wall_seconds"])
    progress = {"phase": "validation"}
    started = time.monotonic()
    try:
        result = execute(options, protocol, progress)
    except BaseException as error:
        result = {"completed": False, "progress": progress, "error": repr(error), "traceback": traceback.format_exc(), "production_adoption": False}
    finally:
        signal.alarm(0)
    result.update(wall_seconds=time.monotonic() - started, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(options.output / "RESULT.private.json", result)
    print(json.dumps({name: value for name, value in result.items() if name in ("completed", "error", "counts", "CPU_seconds", "wall_seconds", "progress")}), flush=True)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
