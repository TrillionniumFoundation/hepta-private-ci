#!/usr/bin/env python3
"""Qualification of nonzero signed-Q quantization using actual retained native bytes.

Known synthetic menus and deliberately close ties verify a numerical contract.
This is not a held-out natural-media experiment or a performance benchmark.
"""
import argparse
import ctypes
import datetime
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import random
import tempfile

from signed_q16_bridge import QUANTUM, SCALE, encode_signed_q16

IMAGE_SHA256 = "31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206"


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def menus():
    rng = random.Random(64759356254)
    for index in range(128):
        values = [Fraction(rng.randrange(-5000, 5001), rng.choice((3, 7, 11, 100003)))
                  for _ in range(4)]
        yield f"rational-{index:03d}", rng.randrange(6), rng.randrange(16), values, [rng.randrange(9) for _ in range(4)], Fraction(0)
    for index in range(16):
        base = Fraction(index - 32)
        values = [base + QUANTUM / 4, base + QUANTUM / 2, base - 1, base - 2]
        yield f"subquantum-tie-{index:02d}", 2, 15, values, [1, 1, 1, 1], Fraction(0)
    for index in range(64):
        values = [Fraction(rng.randrange(-100, 101), rng.choice((3, 7, 11))) for _ in range(4)]
        yield f"critic-error-{index:02d}", 3, 15, values, [rng.randrange(5) for _ in range(4)], QUANTUM / 3
    yield "binary-float", 3, 15, [-0.1, -0.2, -0.3, -0.4], [1, 1, 1, 1], Fraction(0)
    yield "all-infeasible", 0, 15, [-3, -2, -1, 0], [1, 1, 1, 1], Fraction(0)
    yield "equal-negative-free", 0, 15, [-4, -4, -4, -4], [0, 0, 0, 0], Fraction(0)
    yield "high-value-unaffordable", 1, 15, [999, -3, -2, -4], [2, 1, 1, 1], Fraction(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    here = Path(__file__).resolve().parent
    studies = here.parent.parent
    image = studies / "hia_portfolio_kernel_20261220/originals/native_image.elf.bin"
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("The retained native artifact requires Linux x86-64")
    image_bytes = image.read_bytes()
    if hashlib.sha256(image_bytes).hexdigest() != IMAGE_SHA256:
        raise ValueError("Native image does not match the retained compiled artifact")
    input_rows = list(menus())
    rows, errors = [], []
    with tempfile.TemporaryDirectory(prefix="ndu-signed-q16-") as directory:
        snapshot = Path(directory) / "choose.so"
        snapshot.write_bytes(image_bytes)
        library = ctypes.CDLL(str(snapshot))
        choose = library.choose
        choose.argtypes = [ctypes.c_uint32, ctypes.c_uint8] + [ctypes.c_uint64] * 4
        choose.restype = ctypes.c_uint32
        for case_id, budget, mask, true_values, costs, epsilon in input_rows:
            truth = tuple(Fraction(value) for value in true_values)
            estimates = tuple(value + epsilon * ((i % 3) - 1) for i, value in enumerate(truth))
            encoded = encode_signed_q16(budget, mask, estimates, costs)
            actual = int(choose(*encoded.abi_arguments()))
            feasible = [i for i in range(4) if mask & (1 << i) and costs[i] <= budget]
            exact = min(feasible, key=lambda i: (-truth[i], i)) if feasible else 4
            # Independent reference selects directly from emitted integer words.
            integer_expected = min(feasible, key=lambda i: (-(encoded.packed_words[i] >> 32), i)) if feasible else 4
            residuals = [estimates[i] - encoded.reconstructed_values[i] for i in feasible]
            regret = max(truth[i] for i in feasible) - truth[actual] if actual in feasible else None
            positives = [truth[exact] - truth[i] for i in feasible if truth[i] < truth[exact]] if feasible else []
            optimal_count = sum(truth[i] == truth[exact] for i in feasible) if feasible else 0
            gap = min(positives) if positives else None
            guarantee = bool(feasible and optimal_count == 1 and (gap is None or gap > 2 * epsilon + QUANTUM))
            passed = actual == integer_expected and all(0 <= e < QUANTUM for e in residuals)
            passed = passed and ((not feasible and actual == 4) or (regret is not None and regret < 2 * epsilon + QUANTUM))
            passed = passed and (not guarantee or actual == exact)
            rows.append({"case_id": case_id, "budget": budget, "allowed": mask, "costs": costs,
                         "true_values": [str(x) for x in truth], "estimates": [str(x) for x in estimates],
                         "epsilon": str(epsilon), "common_offset": str(encoded.common_offset),
                         "packed_words_decimal": [str(x) for x in encoded.packed_words],
                         "rounding_errors": [str(x) for x in residuals], "native_choice": actual,
                         "integer_reference": integer_expected, "exact_true_choice": exact,
                         "true_regret": None if regret is None else str(regret),
                         "strict_regret_bound": str(2 * epsilon + QUANTUM),
                         "unique_optimum_gap": None if gap is None else str(gap),
                         "gap_guarantees_true_choice": guarantee, "passed": passed})
    rejected = []
    bad = [("nan", 1, 15, [float("nan"), 0, 0, 0], [0] * 4),
           ("infinity", 1, 15, [float("inf"), 0, 0, 0], [0] * 4),
           ("spread-overflow", 1, 15, [-100000, 100000, 0, 0], [0] * 4),
           ("negative-cost", 1, 15, [0] * 4, [-1, 0, 0, 0]),
           ("out-of-mask", 1, 16, [0] * 4, [0] * 4)]
    for name, budget, allowed, values, costs in bad:
        try:
            encode_signed_q16(budget, allowed, values, costs)
        except ValueError as error:
            rejected.append({"case_id": name, "rejected_before_native": True, "message": str(error)})
        else:
            errors.append(name)
    nonzero = sum(any(Fraction(error) != 0 for error in row["rounding_errors"]) for row in rows)
    deliberately_changed = [row for row in rows if row["case_id"].startswith("subquantum-tie") and row["native_choice"] != row["exact_true_choice"]]
    result = {"schema": "hepta.ndu.signed-q16-native-bridge.v1",
              "observed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "scope": "Known synthetic menus, finite signed-Q encoding, actual native selector ABI; no neural model execution or performance comparison.",
              "environment": {"system": platform.system(), "machine": platform.machine(), "python": platform.python_version()},
              "image": identity(image), "checker": identity(Path(__file__)),
              "adapter": identity(here / "signed_q16_bridge.py"), "plan": identity(here / "SIGNED_Q16_PLAN.json"),
              "native_calls": len(rows), "cases_with_nonzero_quantization": nonzero,
              "deliberately_suboptimal_quantized_choices": len(deliberately_changed),
              "maximum_observed_true_regret": str(max((Fraction(row["true_regret"]) for row in rows if row["true_regret"] is not None), default=Fraction(0))),
              "strict_quantum": str(QUANTUM), "rejections": rejected,
              "passed": all(row["passed"] for row in rows) and len(deliberately_changed) == 16 and nonzero > 0 and not errors,
              "rows": rows}
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, indent=2)
        file.write("\n")
    print(json.dumps({key: result[key] for key in ("native_calls", "cases_with_nonzero_quantization", "deliberately_suboptimal_quantized_choices", "maximum_observed_true_regret", "passed")}))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
