"""First-execution protocol for synthetic paired-law transfer diagnostics."""
import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import time
import traceback

import mpmath as mp
import numpy as np
from law_transfer import compare_laws


def high_precision(logits, rewards, eta):
    with mp.workdps(80):
        weights = [mp.exp(mp.mpf(float(v))) for v in logits]
        total = mp.fsum(weights)
        moment = mp.fsum(w*mp.exp(-mp.mpf(eta)*mp.mpf(float(r)))
                         for w, r in zip(weights, rewards))/total
        return -mp.log(moment)/eta


def toy_tree(context):
    """Only a fixed tree-law fixture; no neural model or media is loaded."""
    root_p = np.roll(np.array([4, 3, 3, 2, 4], dtype=np.float64), context)/16
    root_scores = np.array([-.7, .3, .1, -.4, .6])+context*np.array([.2, -.1, .3, -.4, .1])
    root_q = 1/16+11/16*np.exp(root_scores)/np.exp(root_scores).sum()
    p, q, local_ratios = [root_p[4]], [root_q[4]], [math.log(root_p[4]/root_q[4])]
    paths = [(4,)]
    for action in range(4):
        for sign in (-1, 1):
            child_p = np.roll(np.array([3, 4, 2, 4, 3], dtype=np.float64), action+sign+context)/16
            scores = root_scores + .09*(action+1)*sign*np.array([1., -.5, .2, -.7, .4])
            child_q = 1/16+11/16*np.exp(scores)/np.exp(scores).sum()
            p.append(root_p[action]*child_p[4]/2)
            q.append(root_q[action]*child_q[4]/2)
            local_ratios.append(math.log(root_p[action]/root_q[action])+math.log(child_p[4]/child_q[4]))
            paths.append((action, sign, 4))
            for last in range(4):
                for innovation in (-1, 1):
                    p.append(root_p[action]*child_p[last]/4)
                    q.append(root_q[action]*child_q[last]/4)
                    local_ratios.append(math.log(root_p[action]/root_q[action])+math.log(child_p[last]/child_q[last]))
                    paths.append((action, sign, last, innovation))
    p, q = np.array(p), np.array(q)
    if len(p) != 73 or sum(p) != 1 or abs(math.fsum(q)-1) > 3e-15:
        raise AssertionError("Complete positive 73-leaf fixture")
    path_error = float(np.max(np.abs(np.log(p)-np.log(q)-np.array(local_ratios))))
    if path_error > 3e-15:
        raise AssertionError("Innovation factors must cancel in paired path ratios")
    reward = np.array([.5+.2*(context-1)+.08*math.sin(j/3)-.01*(len(path)//2)
                       for j, path in enumerate(paths)])
    changed = reward + .004*np.sin(np.arange(73)+context)-.003*np.cos(np.arange(73)/3)
    return (np.log(q), reward, np.log(p), changed), path_error


def cases():
    tree = [toy_tree(c) for c in range(3)]
    pooled = tuple(np.concatenate([t[0][column]-(math.log(3) if column in (0, 2) else 0)
                                  for t in tree]) for column in range(4))
    translation = (np.log([.25, .5, .25]), np.full(3, .5),
                   np.log([.25, .5, .25]), np.full(3, .625))
    feedback = (np.log([.25, .6, .15]), np.array([.5, 1., 0.]),
                np.log([.25, .15, .6]), np.array([.5, 1., 0.]))
    mixed = (np.linspace(-.5, .5, 7), np.array([.1, .8, .4, -.1, .3, .7, .2]),
             np.array([.2, -.7, .6, -.3, .5, -.2, .1]),
             np.array([.2, .7, .5, -.15, .35, .65, .25]))
    return (translation, feedback, mixed, tree[0][0], tree[1][0], pooled), tree


def rejected_inputs():
    good = (np.zeros(2), np.zeros(2), np.zeros(2), np.zeros(2))
    invalid = {
        "zero_eta": (good, 0.), "bool_eta": (good, True),
        "nonfinite_eta": (good, float("nan")),
        "shape": ((np.zeros(3), *good[1:]), 4.),
        "empty": ((np.array([]),)*4, 4.),
        "nonfinite_reward": ((good[0], np.array([0., np.inf]), *good[2:]), 4.),
        "physical_mass_underflow": ((np.array([0., -1000.]), *good[1:]), 4.),
        "tilted_mass_underflow": ((good[0], np.array([0., 1000.]), *good[2:]), 4.),
    }
    passed = []
    for name, (values, eta) in invalid.items():
        try:
            compare_laws(*values, eta=eta)
        except (ValueError, TypeError, FloatingPointError):
            passed.append(name)
        else:
            raise AssertionError("Invalid finite law was accepted: "+name)
    return passed


def run(output):
    fixtures, trees = cases()
    arrays = {f"case_{i}_column_{j}": value for i, case in enumerate(fixtures) for j, value in enumerate(case)}
    np.savez(output/"fixed_inputs.npz", **arrays)
    rows, max_error = [], 0.
    for eta in (.25, 1., 4., 12.):
        for i, (q, r, p, s) in enumerate(fixtures):
            result = compare_laws(q, r, p, s, eta=eta)
            with mp.workdps(80):
                exact = high_precision(p, s, eta)-high_precision(q, r, eta)
                error = abs(float(exact)-result.difference)/(1+abs(float(exact)))
                max_error = max(max_error, error)
                if error > 2e-12 or abs(result.difference-result.change_of_measure_difference) > 2e-12:
                    raise AssertionError("Direct moment and change-of-measure identity differ")
                for interval in (result.pointwise_interval, result.tilted_interval,
                                 result.tv_reward_interval, result.intersection_interval):
                    if not interval[0]-2e-12 <= float(exact) <= interval[1]+2e-12:
                        raise AssertionError("Real-bound numerical evaluation misses the direct moment")
                if abs(result.law_change_at_reference_payoff+result.payoff_change_at_actual_law-result.difference) > 2e-12:
                    raise AssertionError("Anchored law/payoff decomposition does not sum")
                if i == 0 and abs(result.difference-.125) > 2e-14:
                    raise AssertionError("Cash translation changed")
                if i == 1 and not (result.maximum_payoff_change == 0 and result.difference < -.1):
                    raise AssertionError("Omitted-law negative control must fail despite zero reward error")
                row = asdict(result)
                for key, value in row.items():
                    if isinstance(value, np.ndarray):
                        row[key] = value.tolist()
                rows.append({"case": i, "eta": eta, "atoms": len(q), "scaled_error": error,
                             "difference_80dp": mp.nstr(exact, 75), **row})
    return {"status": "passed", "cases": rows, "comparisons": len(rows),
            "maximum_scaled_error": max_error, "path_ratio_max_errors": [t[1] for t in trees],
            "rejections": rejected_inputs(), "private_media_read": False,
            "benchmark_inputs_read": False, "new_optimizer_updates": 0,
            "actual_model_performance_claimed": False, "outward_rounding_claimed": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    root, started = Path(__file__).resolve().parent, time.perf_counter()
    names = ("law_transfer.py", "verify_transfer.py", "THEORY_ZH.md", "PROTOCOL.json")
    result = {"schema": "hepta.feedback-law-transfer.result.v1", "status": "running",
              "source_sha256": {name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in names},
              "numpy": np.__version__, "mpmath": mp.__version__}
    try:
        result.update(run(args.output))
    except Exception as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        result["wall_seconds"] = time.perf_counter()-started
        (args.output/"qualification.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        print(json.dumps({key: value for key, value in result.items() if key != "cases"}, indent=2), flush=True)


if __name__ == "__main__":
    main()
