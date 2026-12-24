"""Actual row reward and exact q+ means; all targets are post-witness audit inputs."""
from fractions import Fraction as F
import numpy as np
from forward_ledger import need
from exact_law import (DENOMINATOR, registry_from_arrays, history_law, compare_laws,
                       fraction_hex, limbs)
from interval_math import Interval as I, exp, ce, ceil_div
from row_evidence import atom_layout, pushforward


def bump(work, key, amount=1):
    work[key] = work.get(key, 0) + amount


def score_row(arrays, target, label, work):
    need(target.shape == (64,) and target.dtype == np.float64 and np.isfinite(target).all()
         and ((target >= 0) & (target <= 1)).all() and type(label) is int and 0 <= label < 10, "score_target")
    expected_cost = np.asarray([6080] * 10 + [9568] * 100 + [14496] * 100
                               + [11296] * 10 + [14496] * 100, dtype=np.int64)
    expected_token = np.asarray(list(range(10)) + list(range(10)) * 20
                                + list(range(10)) + list(range(10)) * 10, dtype=np.int64)
    need(np.array_equal(arrays["leaf_macs"], expected_cost)
         and np.array_equal(arrays["leaf_token"], expected_token), "shared_leaf_semantics")
    for key in ("quality", "reward", "correct", "pixel_error"):
        arrays[key] = np.full(320, np.nan, dtype=np.float64)
    weight = 1.0 + 3.0 * target
    denominator = weight.sum()
    for k in range(320):
        bump(work, "reward_score_attempts")
        image = arrays["images"][int(arrays["leaf_image_index"][k])]
        error = float(((image - target) ** 2 * weight).sum() / denominator)
        correct = float(arrays["leaf_token"][k] == label)
        quality = correct * (1.0 - error)
        reward = float(np.float64(quality) - np.float64(5e-6) * np.float64(arrays["leaf_macs"][k]))
        need(np.isfinite((error, quality, reward)).all() and 0 <= error <= 1 and 0 <= quality <= 1, "row_score")
        for key, value in (("quality", quality), ("reward", reward), ("correct", correct), ("pixel_error", error)):
            arrays[key][k] = value
        bump(work, "new_reward_evaluations")


def expectation(numerators, values, integral=False):
    exact = tuple(F(int(v)) if integral else F.from_float(float(v)) for v in values)
    return sum((n * v for n, v in zip(numerators, exact)), F(0)) / DENOMINATOR


def interval_score(numerators, rewards, cache, work):
    values = []
    for reward in rewards:
        if reward not in cache:
            cache[reward] = exp(I.fraction(reward).times(-5))
            bump(work, "new_reward_exp_keys")
        values.append(cache[reward])
    low = sum(n * e.lo for n, e in zip(numerators, values))
    high = sum(n * e.hi for n, e in zip(numerators, values))
    answer = ce(I(low // DENOMINATOR, ceil_div(high, DENOMINATOR)))
    bump(work, "new_qplus_CE_interval_calls")
    return answer


def evaluate(arrays, new_registry, saved, saved_row, target, label, record, checkpoint):
    work = record.setdefault("proof_work", {})
    checkpoint()
    old_registry = registry_from_arrays(saved, saved_row)
    bump(work, "old_fraction_node_checks", sum(len(v) for v in old_registry.values()))
    score_row(arrays, target, label, work)
    mapping, representatives = atom_layout(arrays)
    arrays["old_quality"] = saved["quality"][saved_row].copy()
    arrays["old_reward"] = saved["reward"][saved_row].copy()
    new_reward = tuple(F.from_float(float(v)) for v in arrays["reward"])
    old_reward = tuple(F.from_float(float(v)) for v in arrays["old_reward"])
    need(5 * (max(old_reward) - min(old_reward)) < 6, "old_full_leaf_reward_span")
    need(5 * (max(new_reward) - min(new_reward)) < 6, "new_full_leaf_reward_span")
    differences = []
    for a, b in zip(new_reward, old_reward):
        differences.append(abs(a - b))
        bump(work, "reward_fraction_difference_evaluations")
    epsilon = max(differences)
    record["reward_drift"] = dict(sup_norm_exact=fraction_hex(epsilon),
        attaining_leaf_indices=[k for k, v in enumerate(differences) if v == epsilon],
        old_range=[fraction_hex(min(old_reward)), fraction_hex(max(old_reward))],
        new_range=[fraction_hex(min(new_reward)), fraction_hex(max(new_reward))],
        scope="Shared 320 history labels; physical and scoring binary64 changes both included.")
    arrays["old_qplus_numerators_u64"] = np.empty((2, 320, 4), dtype=np.uint64)
    arrays["new_qplus_numerators_u64"] = np.empty((2, 320, 4), dtype=np.uint64)
    result, cache, transferred_error = {}, {}, F(0)
    record["law_audit"], record["endpoint_metrics"] = {}, {}
    for a, arm in enumerate(("baseline", "edited")):
        checkpoint()
        old_law = history_law(old_registry, arm)
        bump(work, "qplus_laws_old_and_new")
        bump(work, "qplus_leaf_numerators", len(old_law[1]))
        new_law = history_law(new_registry, arm)
        bump(work, "qplus_laws_old_and_new")
        bump(work, "qplus_leaf_numerators", len(new_law[1]))
        drift = compare_laws(old_law, new_law)
        bump(work, "corresponding_leaf_law_comparisons", len(old_law[1]))
        debit = epsilon + F(728, 5) * drift["qplus_tv"]
        transferred_error += debit
        record["law_audit"][arm] = dict(
            old_Pstar_history=[fraction_hex(p) for p in old_law[0]],
            new_Pstar_history=[fraction_hex(p) for p in new_law[0]],
            old_and_new_exact_total="1", within_each_domain_Pstar_qplus_support_equal=True,
            qplus_denominator_power=208, pstar_tv=fraction_hex(drift["pstar_tv"]),
            qplus_tv=fraction_hex(drift["qplus_tv"]), changed_qplus_leaves=drift["changed_qplus_leaves"],
            changed_pstar_leaves=drift["changed_pstar_leaves"], endpoint_CE_debit=fraction_hex(debit),
            new_output_pushforward=pushforward(arrays, a, new_law, mapping, representatives))
        arrays["old_qplus_numerators_u64"][a] = np.asarray([limbs(n) for n in old_law[1]], dtype=np.uint64)
        arrays["new_qplus_numerators_u64"][a] = np.asarray([limbs(n) for n in new_law[1]], dtype=np.uint64)
        interval = interval_score(new_law[1], new_reward, cache, work)
        current = {key: expectation(new_law[1], arrays[key]) for key in ("quality", "reward", "correct", "pixel_error")}
        current["macs"] = expectation(new_law[1], arrays["leaf_macs"], True)
        previous = {key: expectation(old_law[1], arrays["old_" + key]) for key in ("quality", "reward")}
        previous["macs"] = expectation(old_law[1], arrays["leaf_macs"], True)
        record["endpoint_metrics"][arm] = dict(new_qplus_CE=interval.record(),
            new_expected={k: fraction_hex(v) for k, v in current.items()},
            old_expected={k: fraction_hex(v) for k, v in previous.items()})
        result[arm] = dict(interval=interval, new=current, old=previous, drift=drift)
    gain = result["edited"]["interval"] - result["baseline"]["interval"]
    deltas = {k: result["edited"]["new"][k] - result["baseline"]["new"][k] for k in result["baseline"]["new"]}
    old_deltas = {k: result["edited"]["old"][k] - result["baseline"]["old"][k] for k in result["baseline"]["old"]}
    record["paired"] = dict(new_qplus_CE=gain.record(), paired_CE_debit=fraction_hex(transferred_error),
        new_expected_deltas={k: fraction_hex(v) for k, v in deltas.items()},
        old_expected_deltas={k: fraction_hex(v) for k, v in old_deltas.items()},
        negative_or_unresolved=dict(CE_upper_negative=gain.hi < 0, CE_lower_nonpositive=gain.lo <= 0,
            quality_decreases=deltas["quality"] < 0, reward_decreases=deltas["reward"] < 0,
            MAC_increases=deltas["macs"] > 0, correctness_decreases=deltas["correct"] < 0,
            pixel_error_increases=deltas["pixel_error"] > 0))
    checkpoint()
    return dict(gain=gain, debit=transferred_error, deltas=deltas, old_deltas=old_deltas,
                pstar_TV_upper={arm: I.fraction(r["drift"]["pstar_tv"]) for arm, r in result.items()},
                qplus_TV={arm: r["drift"]["qplus_tv"] for arm, r in result.items()}, reward_sup=epsilon)

