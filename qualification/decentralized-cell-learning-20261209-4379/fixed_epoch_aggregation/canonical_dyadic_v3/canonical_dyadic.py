"""V3 exact statistics for a fixed two-episode unit fixture only.

Not a serialized StreamingRidge state. Complete input bits remain available to
check these untrusted numerical results; there is no authenticated source owner.
"""
from fractions import Fraction
import math
import struct
import time

from replay_repaired_backend import canonical, digest, ieee

RULE = b"hepta.hcsn.research.readout.v3.batch-one.dyadic-once"
GRAM = tuple((i, j) for i in range(8) for j in range(i + 1))
CROSS = tuple(range(8))
WIDTH = len(GRAM) + len(CROSS)
ZERO = tuple(Fraction() for _ in range(WIDTH))


def scalar(bits):
    if len(bits) != 16 or bytes.fromhex(bits).hex() != bits:
        raise ValueError("noncanonical binary64")
    x = struct.unpack(">d", bytes.fromhex(bits))[0]
    if not math.isfinite(x):
        raise ValueError("nonfinite binary64")
    return Fraction.from_float(x)


def add_row(totals, row):
    z = tuple(map(scalar, row["features_bits_hex"])) + (Fraction(1),)
    (y,) = map(scalar, row["targets_bits_hex"])
    if len(z) != 8:
        raise ValueError("feature count")
    terms = [z[i] * z[j] for i, j in GRAM] + [z[i] * y for i in CROSS]
    return tuple(a + b for a, b in zip(totals, terms, strict=True))


def wire(totals):
    if len(totals) != WIDTH or any(x.denominator & (x.denominator - 1) for x in totals):
        raise ValueError("not dyadic moments")
    return [[str(x.numerator), x.denominator.bit_length() - 1] for x in totals]


def decode(pairs):
    if len(pairs) != WIDTH:
        raise ValueError("moment count")
    for n, k in pairs:
        if type(k) is not int or not 0 <= k <= 2148 or type(n) is not str or len(n) > 1300:
            raise ValueError("two-product binary64 bound")
    totals = tuple(Fraction(int(n), 1 << k) for n, k in pairs)
    if wire(totals) != pairs:
        raise ValueError("noncanonical moments")
    return totals


def rounded(env, totals):
    # A single integer true division to binary64 per distinct entry.
    # Mirror symmetric entries by copying bits, not independent arithmetic.
    torch = env["torch"]
    values = [float(x) for x in totals]
    gram = torch.empty(8, 8, dtype=torch.float64)
    for (i, j), value in zip(GRAM, values[:len(GRAM)], strict=True):
        gram[i, j] = gram[j, i] = value
    cross = torch.tensor(values[len(GRAM):], dtype=torch.float64).reshape(8, 1)
    return gram, cross


class ExactPool:
    """Private single-process full-fixture reducer; no persistence claim."""

    def __init__(self, epoch, data):
        self.epoch = epoch["digest"]
        self.allowed = {f"episode-{i}": tuple(ids) for i, ids in enumerate(data["row_ids"])}
        self.seen = set()
        self.exact = ZERO
        self.accepted = []

    def state_digest(self):
        return digest(canonical([self.epoch, sorted(self.seen), wire(self.exact), self.accepted]))

    def merge(self, shard):
        if self.epoch != shard["epoch_digest"]:
            raise ValueError("epoch mismatch")
        ids = tuple(row["row_id"] for row in shard["rows"])
        if self.seen.intersection(ids) or len(set(ids)) != len(ids):
            raise ValueError("duplicate source row")
        if self.allowed.get(shard["name"]) != ids or len(ids) != shard["examples"]:
            raise ValueError("not one complete reset episode")
        exact = decode(shard["exact"])
        if exact[len(GRAM) - 1] != len(ids):
            raise ValueError("bias count")
        updated = tuple(a + b for a, b in zip(self.exact, exact, strict=True))
        self.exact, self.seen = updated, self.seen.union(ids)
        self.accepted.append(shard["name"])


class ResearchSolveView:
    """No observation, checkpoint, restore or production adoption surface."""

    __slots__ = ("gram", "cross", "examples", "ridge", "readout", "ledger", "solves")


def solve(env, epoch, out, case, ids, totals, readout):
    rec = env["tensor_record"]
    start = time.perf_counter_ns()
    gram, cross = rounded(env, totals)
    conversion_end = time.perf_counter_ns()
    ridge = struct.unpack(">d", bytes.fromhex(epoch["ridge_bits_hex"]))[0]
    env["validate_statistics"](gram, cross, len(ids), ridge)
    validation_end = time.perf_counter_ns()
    identity = digest(canonical([epoch["digest"], case, ids, wire(totals)]))
    ledger = env["CostLedger"](out / "proposal-cost.jsonl", env["Budget"](wall_seconds=300), identity)
    view = ResearchSolveView()
    view.gram, view.cross = gram, cross
    view.examples, view.ridge = len(ids), ridge
    view.readout, view.ledger, view.solves = readout, ledger, 0
    before = {key: rec(x) for key, x in readout.named_parameters()}
    proposal_start = time.perf_counter_ns()
    # Invoke the unmodified installed method on the separate, one-shot view.
    proposal = env["StreamingRidge"].propose(view)
    proposal_end = time.perf_counter_ns()
    if view.solves != 1 or before != {key: rec(x) for key, x in readout.named_parameters()}:
        raise ValueError("solve count or active readout mutation")
    return {"name": case, "epoch_digest": epoch["digest"], "examples": len(ids),
            "exact": wire(totals), "gram": rec(gram), "cross": rec(cross),
            "candidate": {"weights_bits_hex": [ieee(row, rec) for row in proposal.weight],
                          "bias_bits_hex": ieee(proposal.bias, rec)},
            "active_readout_unchanged": True, "proposal_identity": identity,
            "cost": ledger.snapshot(), "proposal_calls": view.solves,
            "round_once_ns": conversion_end - start,
            "validate_statistics_ns": validation_end - conversion_end,
            "propose_method_ns": proposal_end - proposal_start}

