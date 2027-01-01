"""Explicit new endpoint consumer; copied original pure functions only.
Old ARRAYS identify saved baseline roles, never the newly materialized candidate.
No bootstrap, generator, posterior reference or optimization entrypoint exists.
"""
from fractions import Fraction
from hashlib import sha256
import gzip, io, json, math, struct
import numpy as np
PAIRS=128
REPRESENTATIONS = ("hcsn", "ewma")
FAMILIES = ("static_iid", "markov_iid", "forced_iid", "static_long_shift",
            "markov_high_hazard", "double_switch")
MAX_FILE = 32 * 1024 * 1024
GAMMA99 = Fraction(99, 2**53 - 99)
UNDERFLOW = Fraction(196, 2**1074)
ARRAYS = {
    "hcsn_parent": ("old_fields", "hcsn_prior", "e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5"),
    "ewma_parent": ("old_fields", "ewma_prior", "34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c"),
    "hcsn_mixed_sign_control": ("old_fields", "hcsn_posterior_probe", "d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd"),
    "ewma_mixed_sign_control": ("old_fields", "ewma_posterior_probe", "0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7"),
    "hcsn_nonnegative_residual": ("hcsn_fields", "hcsn_joint_candidate", "3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff"),
    "ewma_nonnegative_residual": ("ewma_fields", "ewma_joint_candidate", "8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e"),
}
class ContractError(RuntimeError):
    pass

def need(condition, message):
    if not condition:
        raise ContractError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def strict_json(raw):
    def constant(value):
        raise ContractError("Nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def saved_rows(raw):
    """Consume only admitted saved rows, never reconstruct a state or a seed."""
    rows, total = [], 0
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        while True:
            line = stream.readline(131073)
            if not line:
                break
            total += len(line)
            need(len(line) <= 131072 and total <= MAX_FILE and len(rows) < 1536,
                 "Saved-row stream exceeds fixed bounds")
            row = strict_json(line)
            k = len(rows)
            g, pair, mirror = k // 256, (k % 256) // 2, (1 if k % 2 == 0 else -1)
            seed = 2026123100 + 100000 * g + pair
            need((row["scenario"], row["scenario_index"], row["pair"], row["seed"], row["mirror"], row["row_id"])
                 == (FAMILIES[g], g, pair, seed, mirror, 2 * seed + int(mirror == -1)),
                 "Only the fixed ordered saved mirror rows may be consumed")
            need(type(row["row_id"]) is int and type(row["label"]) is int and row["label"] in (-1, 1),
                 "Integer row identity and signed latent label required")
            need(set(row["features"]) == set(REPRESENTATIONS), "Both fixed representations required")
            for values in [row["joint"], *row["features"].values()]:
                need(type(values) is list and len(values) == 24
                     and all(type(x) in (int, float) and math.isfinite(float(x)) for x in values),
                     "Finite stored F64 design, exactly 24+24 coordinates required")
            need(all(x > 0 for x in row["joint"]) and abs(sum(row["joint"]) - 1) <= 1e-12,
                 "Stored interior joint posterior is invalid")
            for role in ARRAYS:
                value = row["scores"][role]
                need(type(value) in (int, float) and math.isfinite(float(value)),
                     "Finite saved role score required")
            if mirror == -1:
                need(row["label"] == -rows[-1]["label"], "Mirror pair labels disagree")
            rows.append(row)
    need(len(rows) == 1536, "All 1536 fixed rows are required")
    return rows


def exact_readout(field, design):
    """Read the same target-backed field; no full Core/state enclosure claimed."""
    h = [Fraction.from_float(float(x)) for x in design]
    w = [[Fraction.from_float(float(x)) for x in line] for line in field]
    score = sum((x * (b - a) for x, a, b in zip(h, w[0], w[1])), Fraction())
    bound = GAMMA99 * sum((abs(x) * (abs(a) + abs(b)) for x, a, b in zip(h, w[0], w[1])), Fraction()) + UNDERFLOW
    return score, bound


def score(field, h):
    values = np.asarray(h, dtype=np.float64) @ field.astype(np.float64).T
    return float(values[1]-values[0])


def gate_pass(scenario,comparison):
    difference=comparison["repairs"]-comparison["regressions"]
    if comparison["mean_accuracy_change"]!=difference/(2*PAIRS):
        raise ValueError("Finite repair/regression counts do not match the paired mean")
    required=13 if scenario in ("static_iid","static_long_shift") else -5
    decision=difference>=required
    original=comparison["mean_accuracy_change"]>=(.05 if required==13 else -.02)
    if decision!=original:
        raise ValueError("The integer gate must equal the original +5pp/-2pp gate")
    return decision

