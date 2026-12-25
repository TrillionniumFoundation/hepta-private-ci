import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import io
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ndu_ray_search"))
from reference_data import load_module, load_reference, load_cases, pinned
from ray_math import policy_distribution, pooled
from search import identity, sweep, describe
constraints = load_module(ROOT / "constraints.py", "regret_constraints")
solver = load_module(ROOT.parent / "action_repair" / "fit_actions.py", "regret_frozen_solver")


def save(path, value, binary=False):
    content = value if binary else (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if path.suffix == ".gz":
        content = gzip.compress(content, mtime=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(file=str(path.name), **identity(content))


def evaluate(cases, parameters, reference, output, counts):
    labels = ["e6", "zero159", *parameters]
    frozen_actions = []
    for case in cases:
        actions = {"e6": case["e6_actions"], "zero159": case["zero_actions"]}
        for label, delta in parameters.items():
            selected = bytearray(len(case["keys"]))
            for position in range(len(selected)):
                selected[position], _ = reference["policy"].action(np, case["parent"][position], 0.0,
                    case["features"][position], case["posterior"][position], case["masks"][position], "direct159", delta)
                counts["original_F64_residual_forwards"] += 1
            actions[label] = bytes(selected)
        pin = save(output / "actions" / (case["name"] + ".json.gz"),
                   {"name": case["name"], "actions": {key: value.hex() for key, value in actions.items()}})
        frozen_actions.append((actions, pin))
    save(output / "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", {"complete": True, "actions": [value[1] for value in frozen_actions],
         "independent_used_for_selection": False})
    pools = {law: {label: {} for label in labels} for law in ("learned", "independent")}
    call_totals = {law: {label: Fraction() for label in labels} for law in pools}
    pmf_pins = []
    for case, (actions, _) in zip(cases, frozen_actions, strict=True):
        recorded = {"name": case["name"], "laws": {}}
        for law_name in pools:
            law = case["law"] if law_name == "learned" else reference["original"].parse_law(
                case["world"]["raw_laws"][law_name], case["world"]["states"], case["world"]["masks"])
            rebound = reference["risk"].rebind(law, case["keys"], case["augmented"]["index"])
            for learned_row, selected_row in zip(case["edges"], rebound, strict=True):
                for action in (1, 2, 3):
                    assert (learned_row[action] is None) == (selected_row[action] is None)
                    if learned_row[action] is not None:
                        assert [(child, fee) for _, child, fee in learned_row[action]] == [(child, fee) for _, child, fee in selected_row[action]]
            posterior = [Fraction(value) for value in case["world"]["raw_laws"][law_name]["posterior"]]
            cache, recorded["laws"][law_name] = {}, {}
            for label, action in actions.items():
                if action not in cache:
                    cache[action] = reference["risk"].policy_pmf(law, posterior, case["augmented"], action, counts)
                distribution = cache[action]
                for reward, mass in distribution["payoff"].items():
                    pools[law_name][label][reward] = pools[law_name][label].get(reward, Fraction()) + mass / len(cases)
                call_totals[law_name][label] += distribution["calls"] / len(cases)
                recorded["laws"][law_name][label] = {"payoff": [[str(value), str(mass)] for value, mass in sorted(distribution["payoff"].items())],
                    **{key: str(distribution[key]) for key in ("mean", "calls", "fees", "completion")}}
        pmf_pins.append(save(output / "pmfs" / (case["name"] + ".json.gz"), recorded))
    save(output / "ALL_PMFS.json", {"complete": True, "records": pmf_pins})
    metrics = {law: {label: reference["summary"].metrics(pool, call_totals[law][label], reference["eta"])
                     for label, pool in selected.items()} for law, selected in pools.items()}
    def budget(candidate, baseline):
        return {"mean": candidate["mean"] >= baseline["mean"], "risk": candidate["pooled_CVaR95"] <= baseline["pooled_CVaR95"],
                "calls": candidate["calls"] <= baseline["calls"], "NDU_strict": candidate["J"] > baseline["J"]}
    return {"metrics": {law: {label: reference["summary"].display(value) for label, value in selected.items()} for law, selected in metrics.items()},
            "budgets": {law: {baseline: {label: budget(value, selected[baseline]) for label, value in selected.items()}
                              for baseline in ("e6", "zero159")} for law, selected in metrics.items()},
            "labels": labels}


def execute(options, protocol, progress):
    started = time.process_time()
    reference = load_reference(options.reference, protocol)
    cases = load_cases(reference)
    assert hashlib.sha256((ROOT.parent / "action_repair" / "fit_actions.py").read_bytes()).hexdigest() == protocol["solver_source_sha256"]
    counts, stage_costs = Counter(), {}
    progress["phase"] = "regret_constraint_compilation"
    phase_started = time.process_time()
    arrays, audit = constraints.compile_constraints(cases, reference, protocol)
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    constraints_pin = save(options.output / "CONSTRAINTS.private.npz", buffer.getvalue(), binary=True)
    stage_costs["constraint_compilation"] = time.process_time() - phase_started
    audit_pin = save(options.output / "CONSTRAINT_AUDIT.json", audit)
    radius_exact = Fraction(protocol["radius"])
    radius = float(radius_exact) * (1 - 2.0 ** -40)
    parameters, fits, frozen = {}, {}, {"parameters": {}, "candidate_reselection": False, "production_adoption": False}
    for scope in protocol["scopes"]:
        for method in protocol["methods"]:
            label = scope + "_" + method
            progress.update(phase="fit", label=label)
            phase_started = time.process_time()
            fit_function = solver.direct if method == "direct" else solver.adam
            limit = {"maximum_iterations": protocol["direct_maximum_iterations"]} if method == "direct" else {"steps": protocol["adam_steps"]}
            parameter, detail = fit_function(arrays[scope + "_matrix"], arrays[scope + "_rhs"], arrays[scope + "_weights"], radius, **limit)
            detail["CPU_seconds"] = time.process_time() - phase_started
            assert np.isfinite(parameter).all() and sum((Fraction(float(value)) ** 2 for value in parameter), Fraction()) <= radius_exact ** 2
            parameter = parameter.reshape(3, 53).astype("<f8")
            parameters[label + "__endpoint"] = parameter
            entry = save(options.output / (label + "__endpoint.f64le"), parameter.tobytes(), binary=True)
            frozen["parameters"][label + "__endpoint"] = entry
            fits[label] = dict(detail, parameters=entry, fixed_constant=audit["fixed_constant"][scope], exact_radius_pass=True)
            save(options.output / (label + "__fit.json"), fits[label])
            print(json.dumps({"phase": "fit", "label": label, "CPU_seconds": detail["CPU_seconds"], "loss": detail["loss"]}), flush=True)
    del arrays
    baseline_metrics = {}
    for label in ("e6", "zero159"):
        distributions = [policy_distribution(case, case[label + "_actions" if label == "e6" else "zero_actions"]) for case in cases]
        pool, calls = pooled(distributions)
        baseline_metrics[label] = reference["summary"].metrics(pool, calls, reference["eta"])
    searches = {}
    for direction in protocol["directions"]:
        progress.update(phase="full_path_ray", label=direction)
        phase_started = time.process_time()
        candidates, theoretical, digest = sweep(cases, parameters[direction + "__endpoint"], baseline_metrics, reference, counts)
        chosen = candidates["maximum_NDU"]
        values = np.array([float(Fraction(float(value)) * chosen["position"]) for value in parameters[direction + "__endpoint"].ravel()], dtype="<f8").reshape(3, 53)
        assert sum((Fraction(float(value)) ** 2 for value in values.ravel()), Fraction()) <= radius_exact ** 2
        label = direction + "__ray"
        parameters[label] = values
        frozen["parameters"][label] = save(options.output / (label + ".f64le"), values.tobytes(), binary=True)
        expected = save(options.output / (label + ".expected_actions.bin"), chosen["actions"], binary=True)
        searches[direction] = {"chosen": describe(chosen, reference["summary"]), "theoretical_best": describe(theoretical, reference["summary"]),
            "expected_actions": expected, "all_rule_metrics": {key: describe(value, reference["summary"]) for key, value in candidates.items()},
            "curve_sha256": digest, "CPU_seconds": time.process_time() - phase_started}
        save(options.output / (direction + "__search.json"), searches[direction])
        print(json.dumps({"phase": "ray", "label": direction, "CPU_seconds": searches[direction]["CPU_seconds"]}), flush=True)
    frozen["constraints"] = constraints_pin
    family_pin = save(options.output / "FAMILY_BEFORE_EVALUATION.json", frozen)
    progress["phase"] = "original_forward_and_full_PMFS"
    phase_started = time.process_time()
    evaluation = evaluate(cases, parameters, reference, options.output, counts)
    stage_costs["original_forward_and_PMFS"] = time.process_time() - phase_started
    mismatches = {}
    for direction, search_result in searches.items():
        expected = pinned(options.output / search_result["expected_actions"]["file"], search_result["expected_actions"])
        actual = b"".join(bytes.fromhex(json.loads(gzip.decompress((options.output / "actions" / (case["name"] + ".json.gz")).read_bytes()))["actions"][direction + "__ray"]) for case in cases)
        assert len(expected) == len(actual) == 80425
        mismatches[direction] = sum(left != right for left, right in zip(expected, actual, strict=True))
    return {"completed": True, "constraints": constraints_pin, "constraint_audit": audit_pin, "family": family_pin,
            "fits": fits, "searches": searches, "evaluation": evaluation, "real_affine_action_mismatches": mismatches,
            "counts": dict(counts), "stage_CPU_seconds": stage_costs, "CPU_seconds": time.process_time() - started,
            "new_worlds": 0, "new_model_backward_calls": 0, "production_adoption": False}


def interrupted(signum, frame):
    raise TimeoutError("fixed regret-program resource boundary")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    sources = [ROOT / "run.py", ROOT / "constraints.py", ROOT / "PROTOCOL.json", ROOT / "THEORY.zh.md", ROOT / "test_regret.py", ROOT.parent / "action_repair" / "fit_actions.py",
               *[ROOT.parent / "ndu_ray_search" / name for name in ("search.py", "ray_math.py", "reference_data.py")]]
    save(options.output / "INTENT.json", {"protocol": protocol, "protocol_identity": identity(protocol_raw),
        "sources": {str(path.relative_to(ROOT.parent)): identity(path.read_bytes()) for path in sources},
        "provider": "local single-thread CPU following preserved HeptaRuntime cloud staging failure"})
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["CPU_soft_seconds"], protocol["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["address_space_bytes"], protocol["address_space_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(protocol["wall_seconds"])
    progress, started = {"phase": "validation"}, time.monotonic()
    try:
        result = execute(options, protocol, progress)
    except BaseException as error:
        result = {"completed": False, "progress": progress, "error": repr(error), "traceback": traceback.format_exc(), "production_adoption": False}
    finally:
        signal.alarm(0)
    result.update(wall_seconds=time.monotonic() - started, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(options.output / "RESULT.private.json", result)
    print(json.dumps({key: value for key, value in result.items() if key in ("completed", "error", "progress", "CPU_seconds", "wall_seconds", "counts")}), flush=True)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
