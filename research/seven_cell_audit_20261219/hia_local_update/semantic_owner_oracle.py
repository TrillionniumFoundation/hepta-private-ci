"""Read actual native buffers with an independent exact-arithmetic oracle."""

import json
import struct
from fractions import Fraction

import numpy as np
from build import require
from generate_source import Q, S
from hepta_cells.semantic import LocalObjective


def oracle(trace, expected_rows, candidate):
    """Fraction is authoritative; float comparison covers only this dyadic fixture."""
    records = [json.loads(line) for line in trace.read_text().splitlines()]
    require(len(records) == 2 * len(expected_rows), "complete original native trace")
    previous, coordinates = [0] * len(candidate), 0
    for i, row in enumerate(expected_rows):
        before, after = records[2 * i : 2 * i + 2]
        require(
            before["event"] == "before"
            and after["event"] == "after"
            and before["call"] == after["call"] == i + 1,
            "ordered native attempts",
        )
        raw = [bytes.fromhex(v) for v in before["buffers_hex"]]
        k, d = struct.unpack("<QQ", raw[2][:16])
        old = list(struct.unpack("<" + "i" * d, raw[0]))
        sample = list(struct.unpack("<" + "h" * (2 * d), raw[2][16:]))
        got = list(struct.unpack("<" + "i" * d, bytes.fromhex(after["buffers_hex"][1])))
        require(
            old == previous and k == row["k"] and sample == row["xq"] + row["yq"],
            "native trace is the declared trajectory",
        )
        exact = []
        for wq, xq, yq in zip(old, row["xq"], row["yq"], strict=True):
            w, x, y = Fraction(wq, S), Fraction(xq, Q), Fraction(yq, Q)
            value = max(
                Fraction(-1), min(Fraction(1), w - Fraction(1, 2**k) * x * (w * x - y))
            )
            rounded = value * S + Fraction(1, 2)
            exact.append(rounded.numerator // rounded.denominator)
        x, y, w = (
            np.asarray(row["xq"]) / Q,
            np.asarray(row["yq"]) / Q,
            np.asarray(old) / S,
        )
        _, gradient = LocalObjective("mse", d, "reference-only").loss_and_gradient(
            (x * w)[None], y[None]
        )
        projected = np.clip(w - (d / (2 * 2**k)) * x * gradient[0], -1, 1)
        mse_reference = np.floor(projected * S + 0.5).astype(np.int64).tolist()
        require(
            got == exact == mse_reference,
            "native = exact Fraction = masked one-row mean-MSE reference",
        )
        previous, coordinates = got, coordinates + d
    require(previous == candidate, "published native endpoint")
    return {
        "native_calls_checked": len(expected_rows),
        "coordinates_checked": coordinates,
        "fraction_equal": True,
        "mean_mse_scaled_masked_reference_equal": True,
        "reference_scope": "validation only; d=8 dyadic fixture; no reference gradient submitted to f0",
    }
