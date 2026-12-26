"""Score saved bytes independently with rational costs and rigorous exp intervals.

The only inputs to this verifier are the fixed, read-only E64 bank, already
emitted files and the report. No training, action sampling or fitting.
"""

import argparse
import hashlib
import itertools
import json
from fractions import Fraction as Q
from pathlib import Path

import memory_codec
import neural_media_codecs as codec
from memory_inputs import Bank

PIN = "8b1999586168c316acb10fd72b3aa5bcb7d147924a663e09194a899a56b8dba4"
MODES = range(4)
STATIC = list(
    itertools.chain.from_iterable(itertools.combinations(MODES, k) for k in range(5))
)
ACTIONS = list(
    itertools.chain.from_iterable(itertools.permutations(MODES, k) for k in range(3))
)


def exponent(r):
    """Bracket exp(4*(1-r)), so 0 <= x <= 8 for all admitted net rewards."""
    x = 4 * (1 - r)
    if not isinstance(x, Q) or not 0 <= x <= 8:
        raise ValueError("expected exact reward in [-1,1]")
    term = Q(1)
    val = term
    for k in range(1, 49):
        term *= x / k
        val += term
    return val, val + term * x / 49 / (1 - x / 50)


def moment(rows):
    if not rows:
        raise ValueError("empty distribution")
    bounds = [exponent(v) for v in rows]
    return tuple(sum(s, Q()) / len(rows) for s in zip(*bounds, strict=True))


def prove(rows, estimate):
    lower, upper = moment(rows)
    center = Q(str(estimate))
    eps = Q(1, 10**11)
    if not (exponent(center + eps)[1] < lower and upper < exponent(center - eps)[0]):
        raise ArithmeticError("reported CE outside certificate")
    return lower, upper


def qualities(pair, targets):
    scores = []
    for a in MODES:
        raw = pair[a]
        v = codec.decode(a, raw)
        if not v[0]:
            raise ValueError("invalid saved payload")
        scores.append(codec.quality(a, v, targets[a]))
    return scores


def value_and_fee(obs, path, both, is_dynamic):
    selected = [both[int(k in path)][k] for k in MODES]
    g = codec.joint_quality(selected)
    units = sum(
        len(m.values) - len(m.missing) if k in path else len(m.raw)
        for k, m in enumerate(obs.memories)
    )
    cost = Q(1, 1024) + Q(units, 16777216)
    if path or is_dynamic:
        cost += Q(1, 8)
    if is_dynamic and path:
        cost += Q(1, 32)
    cost += (
        Q((1, 2, 2, 4)[path[-1]], 64) if is_dynamic and len(path) == 2 else Q(1, 256)
    )
    return g, cost


def read_panel(bank, folder, split):
    obs = bank.observations(split)
    saved = [
        [(folder / f"sample{o.index}_{a}.bin").read_bytes() for a in MODES] for o in obs
    ]
    targets = bank.reward_targets(split)
    static = []
    dynamic = []
    for row, repaired, t in zip(obs, saved, targets, strict=True):
        memory_codec.reward_corruption_check(row.memories, t)
        for k, mem in enumerate(row.memories):
            memory_codec.assert_visible(mem, codec.decode(k, repaired[k]))
        both = (qualities([m.raw for m in row.memories], t), qualities(repaired, t))
        static.append([value_and_fee(row, p, both, False) for p in STATIC])
        dynamic.append([value_and_fee(row, p, both, True) for p in ACTIONS])
    return static, dynamic


def numeric_ce(rewards):
    import math

    return (
        1
        - math.log(
            math.fsum(math.exp(4 * (1 - float(r))) for r in rewards) / len(rewards)
        )
        / 4
    )


def check_split(bank, root, split, report):
    fixed, paid = read_panel(bank, root / split, split)
    for p, rows in zip(STATIC, zip(*fixed, strict=True), strict=True):
        key = "".join(map(str, p)) or "copy"
        prove([g - c for g, c in rows], report["static"][key]["ce"])
    copy = [r[0][0] - r[0][1] for r in fixed]
    oracle = [max(g - f for g, f in row) for row in paid]
    bypass = [max(c, b) for c, b in zip(copy, oracle, strict=True)]
    best_static = [max(g - f for g, f in row) for row in fixed]
    lo_copy, hi_copy = moment(copy)
    lo_oracle, _ = prove(oracle, report["upper"]["clairvoyant_ce"])
    _, hi_bypass = prove(bypass, report["upper"]["clairvoyant_with_free_bypass_ce"])
    if not hi_bypass < lo_copy or not hi_copy < lo_oracle:
        raise ArithmeticError("could not prove strict ordering")
    if any(b < a for a, b in zip(bypass, best_static, strict=True)):
        raise ArithmeticError("static envelope inconclusive")
    # Every paid path has an equivalent visible subset in the static menu.
    dominance = 0
    minimum = None
    for s, d in zip(fixed, paid, strict=True):
        for p, (gd, fd) in zip(ACTIONS, d, strict=True):
            gs, fs = s[STATIC.index(tuple(sorted(p)))]
            if gs != gd or fd <= fs:
                raise ArithmeticError("same output domination failed")
            dominance += 1
            minimum = fd - fs if minimum is None else min(minimum, fd - fs)
    center = Q(str(report["upper"]["break_even_vs_fixed_original_copy_price"][0]))
    l, r = center - Q(1, 10**10), center + Q(1, 10**10)
    if (
        moment([max(g - l * c for g, c in row) for row in paid])[1] >= lo_copy
        or moment([max(g - r * c for g, c in row) for row in paid])[0] <= hi_copy
    ):
        raise ArithmeticError("price interval failed")
    # Upper bound available even to any adaptive policy using these exact bytes.
    static_ce = numeric_ce(best_static)
    prove(best_static, static_ce)
    greedy_hits = sum(
        1 for row in paid if row[1][0] - row[1][1] == max(g - c for g, c in row)
    )
    return {
        "verified_static_menu": len(STATIC),
        "equivalent_output_strict_dominance": dominance,
        "least_exact_price_gap": str(minimum),
        "paid_ce_below_copy_below_free_bypass": True,
        "price_bracket": [str(l), str(r)],
        "static_context_oracle_ce": static_ce,
        "first_text_then_stop_is_optimal_count": greedy_hits,
        "max_admissible_context_gate_cost_vs_copy": static_ce - numeric_ce(copy),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("bank", type=Path)
    p.add_argument("archive", type=Path)
    p.add_argument("result", type=Path)
    args = p.parse_args()
    source = (args.archive / "result.json").read_bytes()
    if hashlib.sha256(source).hexdigest() != PIN:
        raise ValueError("unexpected run")
    result = json.loads(source)
    bank = Bank(args.bank)
    output = {
        s: check_split(bank, args.archive, s, result[s]) for s in ("train", "eval")
    }
    bank.postcheck()
    output.update(
        source_sha256=PIN,
        verified_ce_absolute_radius="1e-11",
        method="exact fractions with 48th degree exponential and geometric tail",
    )
    with args.result.open("x") as f:
        json.dump(output, f, sort_keys=True, indent=2)
        f.write("\n")
    print(hashlib.sha256(args.result.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
