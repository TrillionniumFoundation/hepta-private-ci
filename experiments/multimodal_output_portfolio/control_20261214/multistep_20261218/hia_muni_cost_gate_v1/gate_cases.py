"""Independent natural-integer oracle and result-independent input corpus."""
import hashlib
import itertools
import json

I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1
U32_MAX = (1 << 32) - 1
INVALID = U32_MAX
PREFIXES = (0, 1, 7, 25)
INVALID_PREFIXES = (I32_MIN, -1, 2, 6, 8, 24, 26, I32_MAX)
HORIZONS = (0, 1, 2, U32_MAX)
BUDGETS = (I32_MIN, *range(-2, 53), I32_MAX)
PROBE = (I32_MIN, -1, 0, I32_MAX)
PROBES = tuple(tuple(PROBE[(i + shift) % 4] for i in range(4)) for shift in range(4))
WITNESSES = ((0, 0, 2), (0, 2, 2), (0, 4, 2), (0, 16, 2),
             (0, 50, 2), (1, 14, 2), (1, 48, 2), (7, 36, 2), (0, 50, 1))


def reference(arguments):
    if type(arguments) not in (list, tuple) or len(arguments) != 7:
        raise ValueError("exactly seven scalar arguments required")
    for index, value in enumerate(arguments):
        lower, upper = (0, U32_MAX) if index == 2 else (I32_MIN, I32_MAX)
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError("argument outside its exact C ABI scalar domain")
    k, budget, horizon, *scores = arguments
    if k not in PREFIXES or not 0 <= budget <= 50 - 2 * k or horizon == 0:
        return INVALID
    finish_cost = 0 if k == 25 else 2
    feasible = [0] if finish_cost <= budget else []
    for action, target in enumerate((1, 7, 25), 1):
        if target <= k or (target != 25 and horizon < 2):
            continue
        cost = 2 * (target - k)
        reserve = 0 if target == 25 else 2
        if cost + reserve <= budget:
            feasible.append(action)
    return max(feasible, key=lambda action: scores[action]) if feasible else INVALID


def cases():
    for label, alphabet in (("feasible_mask_ternary", (-1, 0, 1)),
                            ("feasible_mask_signed_extrema", (I32_MIN, I32_MAX))):
        for state in WITNESSES:
            for scores in itertools.product(alphabet, repeat=4):
                yield label, [*state, *scores]
    for state in WITNESSES:
        for scores in itertools.permutations(PROBE):
            yield "strict_score_orders", [*state, *scores]
    for k, budget, horizon, scores in itertools.product(PREFIXES, BUDGETS, HORIZONS, PROBES):
        yield "all_physical_budget_edges", [k, budget, horizon, *scores]
    for k, budget, horizon, scores in itertools.product(
            INVALID_PREFIXES, (I32_MIN, -1, 0, 1, 2, 49, 50, I32_MAX), HORIZONS, PROBES):
        yield "invalid_prefix_domain", [k, budget, horizon, *scores]
    all_prefixes = PREFIXES + INVALID_PREFIXES
    for index in range(1024):
        digest = hashlib.sha256(b"muni-dynamic-nfe-gate-20261218/v1/" + str(index).encode()).digest()
        scores = [int.from_bytes(digest[4*i:4*i+4], "little", signed=True) for i in range(4)]
        k = all_prefixes[int.from_bytes(digest[16:20], "little") % len(all_prefixes)]
        budget = BUDGETS[int.from_bytes(digest[20:24], "little") % len(BUDGETS)]
        horizon = HORIZONS[int.from_bytes(digest[24:28], "little") % len(HORIZONS)]
        yield "sha256_full_width_scores", [k, budget, horizon, *scores]


def encode(value):
    return (json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n").encode()


def corpus_identity():
    count, digest = 0, hashlib.sha256()
    for group, arguments in cases():
        digest.update(encode({"group": group, "arguments": arguments}))
        count += 1
    return {"count": count, "sha256": digest.hexdigest()}

