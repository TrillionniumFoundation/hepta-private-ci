"""Fixed fresh-stream diagnostic contract; no adoption or old-run recovery."""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random

FAMILIES = (("markov_iid", 8), ("markov_high_hazard", 4))
METHODS = ("rho_1_128", "rho_0")
PAIRS, LENGTH, SEED_BASE = 64, 64, 20261231050100
ARTIFACTS = (
    ("regime_rho_1_128.npz", "e4ec15b17cbf6d7bcb3faf75b98c696e8ce8c916ed06bd8762e12d278f21c4fd", "ee218ed3b6e446a3fbe01cb81e78d32b629785e012e0adfe596476fa07055630"),
    ("zero_reset_control.npz", "31d4d2fd20fe24928562aeed4f61c537e48df5657b5e09442c5ded56e336c877", "019133f85985f0b9b4095eba0c79855ea2edbe33d83fe8691e33df87a33b3b61"),
)
SHAPES = {
    "log_joint": (2, 256, 65, 12, 2),
    "forecast": (2, 256, 64),
    "outputs": (2, 256, 64, 2),
    "decomposition": (2, 256, 64, 10),
    "oracle_posterior": (256, 65),
    "oracle_forecast": (256, 64),
}
DECOMPOSITION_COLUMNS = (
    "latent_mean", "weighted_gamma", "weighted_gamma_mu", "covariance",
    "redraw_gamma", "effective_gain", "marginal_term", "covariance_term",
    "observation_mean", "forecast_residual",
)
MAX_OUTPUT = 64 * 1024 * 1024
MAX_JSON_BYTES = 4 * 1024 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError("bounded JSON exceeded")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        import os
        os.fsync(stream.fileno())


def inventories(root):
    return {str(p.relative_to(root)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
            for p in sorted(Path(root).rglob("*")) if p.is_file()}


def check_output(root):
    total = sum(p.stat().st_size for p in Path(root).rglob("*") if p.is_file())
    if total > MAX_OUTPUT:
        raise ValueError("total output quota exceeded")
    return total


def fresh_inputs():
    """Integer categorical draws; both mirrors share one complete latent path."""
    rows = []
    for family_index, (family, denominator) in enumerate(FAMILIES):
        for pair in range(PAIRS):
            seed = SEED_BASE + 100_000 * family_index + pair
            rng = random.Random(seed)
            latent = 1 if rng.randrange(2) else -1
            observations, truths = [], []
            for cursor in range(LENGTH):
                if cursor and rng.randrange(denominator) == 0:
                    latent = -latent
                observation = latent if rng.randrange(5) != 0 else -latent
                truths.append(latent)
                observations.append(observation)
            for mirror in (1, -1):
                rows.append(dict(family=family, pair=pair, seed=seed, mirror=mirror,
                                 hazard_denominator=denominator,
                                 observations=[mirror*x for x in observations],
                                 latent_truth=[mirror*x for x in truths]))
    return rows


def oracle_step(q, observation, cursor, hazard):
    prior = q if cursor == 0 else hazard + (1-2*hazard)*q
    forecast = Fraction(1, 5) + Fraction(3, 5)*prior
    q = (Fraction(4, 5)*prior/forecast if observation == 1
         else Fraction(1, 5)*prior/(1-forecast))
    if not Fraction(1, 29) <= q <= Fraction(28, 29) or q.denominator.bit_length() > 342:
        raise ValueError("exact oracle bound")
    return forecast, q


def proper_losses(probability, truth):
    if not math.isfinite(probability) or not 0 < probability < 1:
        raise ValueError("interior diagnostic probability required; never clip")
    positive = truth == 1
    return (-math.log(probability) if positive else -math.log1p(-probability),
            (probability-int(positive))**2)


def summarize(records):
    """Pair first, then equal pair weighting; descriptive means only."""
    summaries = {}
    for family, _ in FAMILIES:
        current = [r for r in records if r["family"] == family]
        if len(current) != 2*PAIRS:
            raise ValueError("missing complete family")
        pairs = []
        for pair in range(PAIRS):
            twins = [r for r in current if r["pair"] == pair]
            if [r["mirror"] for r in twins] != [1, -1]:
                raise ValueError("mirror pair mismatch")
            values = {}
            for method in (*METHODS, "oracle"):
                values[method] = {k: math.fsum(r["metrics"][method][k] for r in twins)/2
                                  for k in twins[0]["metrics"][method]}
            values["rho_1_128_minus_rho_0"] = {
                k: values[METHODS[0]][k]-values[METHODS[1]][k]
                for k in values[METHODS[0]]}
            pairs.append(dict(pair=pair, values=values))
        means = {method: {k: math.fsum(p["values"][method][k] for p in pairs)/PAIRS
                           for k in pairs[0]["values"][method]}
                 for method in pairs[0]["values"]}
        summaries[family] = dict(pairs=pairs, means=means)
    return summaries
