"""Exact interval audit of stored generator/table coherence; no model execution.

Every stored binary64 number is interpreted as its exact real dyadic value.
Integer matrix balls certify exp(t Q), independently of a floating expm library.
This audits a cached mathematical object, not physical-law validity or returns.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import time

BITS = 192
SCALE = 1 << BITS
DEGREE = 32
TOLERANCE = F(1, 1 << 36)
MODEL_SHA = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
WORK = {"matrix_products": 0, "integer_products": 0, "matrix_divisions": 0,
        "exponential_base_calls": 0, "model_forwards": 0, "policy_DP": 0,
        "neural_backpropagations": 0, "parameter_edits": 0}
START = (0.0, 0.0)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def clock():
    return time.process_time(), time.monotonic()


def guard():
    require(time.process_time() - START[0] < 60 and time.monotonic() - START[1] < 90,
            "fixed 60 CPU / 90 wall second budget exhausted")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(value):
    require(type(value) in (float, int) and math.isfinite(value), "finite real input scalar")
    return F.from_float(float(value))


def encode(value):
    return {"numerator_hex": format(value.numerator, "x"),
            "denominator_hex": format(value.denominator, "x")}


def ceil_fraction(value):
    return -((-value.numerator) // value.denominator)


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
    require(path.read_bytes() == raw, "serialized evidence readback")
    return {"bytes": len(raw), "sha256": sha(raw)}


@dataclass(frozen=True)
class Ball:
    # The exact represented matrix E obeys ||E-m/SCALE||_infinity <= error/SCALE.
    m: tuple[tuple[int, ...], ...]
    error: int

    def __post_init__(self):
        n = len(self.m)
        require(n > 0 and all(len(r) == n for r in self.m), "square matrix")
        require(type(self.error) is int and self.error >= 0, "nonnegative integer radius")
        require(all(type(v) is int for row in self.m for v in row), "integer centers")

    @property
    def n(self):
        return len(self.m)

    def norm_units(self):
        return max(sum(abs(v) for v in row) for row in self.m)


def from_fractions(matrix):
    n = len(matrix)
    require(n > 0 and all(len(row) == n for row in matrix), "input square matrix")
    center = tuple(tuple((v.numerator * SCALE) // v.denominator for v in row) for row in matrix)
    error = max(sum((abs(v - F(m, SCALE)) for v, m in zip(row, cr)), F())
                for row, cr in zip(matrix, center))
    return Ball(center, ceil_fraction(error * SCALE))


def identity(n):
    return Ball(tuple(tuple(SCALE if i == j else 0 for j in range(n)) for i in range(n)), 0)


def add(a, b):
    require(a.n == b.n, "addition dimensions")
    return Ball(tuple(tuple(x + y for x, y in zip(ar, br)) for ar, br in zip(a.m, b.m)),
                a.error + b.error)


def multiply(a, b):
    guard()
    require(a.n == b.n, "multiplication dimensions")
    n = a.n
    cols = tuple(zip(*b.m))
    matrix = []
    maximum_row_remainder = 0
    for ar in a.m:
        row, row_remainder = [], 0
        for bc in cols:
            dot = sum(x * y for x, y in zip(ar, bc))
            quotient, remainder = divmod(dot, SCALE)
            row.append(quotient)
            row_remainder += remainder
        maximum_row_remainder = max(maximum_row_remainder, row_remainder)
        matrix.append(tuple(row))
    # This includes signed floor rounding; divmod gives 0 <= remainder < SCALE.
    numerator = (a.norm_units() * b.error + b.norm_units() * a.error
                 + a.error * b.error + maximum_row_remainder)
    err = (numerator + SCALE - 1) // SCALE
    WORK["matrix_products"] += 1
    WORK["integer_products"] += n ** 3
    return Ball(tuple(matrix), err)


def divide(a, k):
    require(type(k) is int and k > 0, "positive integer divisor")
    matrix, maximum_row_remainder = [], 0
    for ar in a.m:
        row, remainders = [], 0
        for value in ar:
            q, r = divmod(value, k)
            row.append(q)
            remainders += r
        matrix.append(tuple(row))
        maximum_row_remainder = max(maximum_row_remainder, remainders)
    err = (a.error + maximum_row_remainder + k - 1) // k
    WORK["matrix_divisions"] += 1
    return Ball(tuple(matrix), err)


def exponential_quarter(q):
    n = len(q)
    norm = max(sum((abs(v) for v in row), F()) for row in q) / 4
    scaling, r = 0, norm
    while r > F(1, 2):
        scaling += 1
        r /= 2
    require(scaling <= 64, "predeclared scaling cap")
    a = from_fractions([[v / (4 * (1 << scaling)) for v in row] for row in q])
    term = total = identity(n)
    for k in range(1, DEGREE + 1):
        term = divide(multiply(term, a), k)
        total = add(total, term)
    # sum_{k=N+1}^infinity r^k/k! <= exp(r) r^(N+1)/(N+1)! <= 2 r^(N+1)/(N+1)!.
    tail = 2 * r ** (DEGREE + 1) / math.factorial(DEGREE + 1)
    total = Ball(total.m, total.error + ceil_fraction(tail * SCALE))
    pre_square_error = total.error
    for _ in range(scaling):
        total = multiply(total, total)
    WORK["exponential_base_calls"] += 1
    return total, {"scaling_squares": scaling, "scaled_exact_norm": encode(r),
                   "taylor_degree": DEGREE, "exact_tail_bound": encode(tail),
                   "input_rounding_error": encode(F(a.error, SCALE)),
                   "pre_square_error_bound": encode(F(pre_square_error, SCALE)),
                   "final_error_bound": encode(F(total.error, SCALE))}


def contains(a, matrix):
    error = max(sum((abs(v - F(c, SCALE)) for v, c in zip(row, cr)), F())
                for row, cr in zip(matrix, a.m))
    return error <= F(a.error, SCALE)


def qualification():
    before = dict(WORK)
    checks = []
    # Exact rational products with signed centers and deliberately nonzero input radii.
    aa = [[F(-1, 3), F(2, 7)], [F(5, 9), F(-7, 11)]]
    bb = [[F(3, 13), F(-4, 5)], [F(-8, 17), F(9, 19)]]
    true_product = [[sum((aa[i][k] * bb[k][j] for k in range(2)), F())
                     for j in range(2)] for i in range(2)]
    ap, bp = from_fractions(aa), from_fractions(bb)
    require(contains(multiply(ap, bp), true_product), "signed multiplication containment")
    require(contains(divide(ap, 7), [[v / 7 for v in row] for row in aa]), "signed division containment")
    checks.extend(["SIGNED_MATRIX_PRODUCT", "SIGNED_MATRIX_DIVISION"])
    nil = [[F(), F(5, 3), F()], [F(), F(), F(-7, 5)], [F(), F(), F()]]
    ex, _ = exponential_quarter(nil)
    nil2 = [[sum((nil[i][k] * nil[k][j] for k in range(3)), F())
             for j in range(3)] for i in range(3)]
    closed = [[F(int(i == j)) + nil[i][j] / 4 + nil2[i][j] / 32
               for j in range(3)] for i in range(3)]
    require(contains(ex, closed), "nilpotent exact exponential containment")
    checks.append("NILPOTENT_CLOSED_FORM")
    q = [[F(-1), F(1)], [F(), F()]]
    eb, _ = exponential_quarter(q)
    # Independent alternating-series enclosure for exp(-1/4), not this matrix algorithm.
    scalar_hi = sum((F(-1, 4) ** j / math.factorial(j) for j in range(81)), F())
    scalar_lo = scalar_hi - F(1, 4) ** 81 / math.factorial(81)
    ee = F(eb.error, SCALE)
    require(F(eb.m[0][0], SCALE) - ee <= scalar_lo <= scalar_hi <= F(eb.m[0][0], SCALE) + ee,
            "independent scalar exponential enclosure")
    require(F(eb.m[0][1], SCALE) - ee <= 1 - scalar_hi <= 1 - scalar_lo <= F(eb.m[0][1], SCALE) + ee,
            "complement exponential enclosure")
    checks.append("ALTERNATING_SCALAR_REFERENCE")
    require(not contains(eb, [[F(2), F()], [F(), F(1)]]), "deliberate incorrect transition rejected")
    checks.append("INCORRECT_TRANSITION_REJECTED")
    return {"status": "PASS", "checks": checks,
            "work": {k: WORK[k] - before[k] for k in WORK}}


def discrepancy(ball, table):
    distances = [[abs(v - F(c, SCALE)) for v, c in zip(row, cr)] for row, cr in zip(table, ball.m)]
    center_max = max(v for row in distances for v in row)
    center_norm = max(sum(row, F()) for row in distances)
    radius = F(ball.error, SCALE)
    lower, upper = max(F(), center_norm - radius), center_norm + radius
    entry_lower, entry_upper = max(F(), center_max - radius), center_max + radius
    disposition = ("CERTIFIED_WITHIN_DECLARED_TOLERANCE" if upper <= TOLERANCE else
                   "CERTIFIED_EXCEEDS_DECLARED_TOLERANCE" if lower > TOLERANCE else
                   "UNRESOLVED_AT_DECLARED_TOLERANCE")
    return {"status": disposition, "matrix_infinity_residual_interval": [encode(lower), encode(upper)],
            "matrix_infinity_residual_display": [float(lower), float(upper)],
            "maximum_entry_residual_interval": [encode(entry_lower), encode(entry_upper)],
            "maximum_entry_residual_display": [float(entry_lower), float(entry_upper)],
            "exponential_certificate_radius": encode(radius),
            "negative_entries": sum(v < 0 for row in table for v in row),
            "largest_entry": encode(max(v for row in table for v in row)),
            "smallest_entry": encode(min(v for row in table for v in row)),
            "maximum_exact_row_mass_error": encode(max(abs(sum(row, F()) - 1) for row in table))}


def main():
    global START
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--protocol", required=True)
    ap.add_argument("--protocol-sha256", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    START = clock()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    p_raw = Path(args.protocol).read_bytes()
    require(sha(p_raw) == args.protocol_sha256, "frozen protocol")
    p = json.loads(p_raw)
    require(sha(Path(__file__).read_bytes()) == p["source_sha256"], "frozen implementation")
    require(p["fixed_point_bits"] == BITS and p["taylor_degree"] == DEGREE
            and p["tolerance_power_two"] == -36, "fixed numerical method")
    model_raw = Path(args.model).read_bytes()
    require(sha(model_raw) == MODEL_SHA == p["model_sha256"], "original full checkpoint bytes")
    model = json.loads(model_raw)
    save(out / "CLAIM.json", {"source_sha256": p["source_sha256"], "protocol_sha256": sha(p_raw),
                             "model_sha256": MODEL_SHA, "one_execution_no_retuning": True})
    def timeout(signum, frame):
        raise TimeoutError("fixed owner wall budget")
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 90)
    try:
        qual_start = clock()
        qual = qualification()
        qual["cost"] = {"CPU_seconds": time.process_time() - qual_start[0], "wall_seconds": time.monotonic() - qual_start[1]}
        save(out / "QUALIFICATION.json", qual)
        actual_work_start = dict(WORK)
        core = model["core"]
        require(set(core["generators"]) == {"-1", "0", "1"}, "exact three drives")
        table_map = {(exact(t["dt"]), t["drive"]): [[exact(v) for v in row] for row in t["matrix"]]
                     for t in core["tables"]}
        require(len(core["tables"]) == len(table_map) == 12 and set(table_map) == {
            (dt, drive) for dt in (F(1, 4), F(1, 2), F(3, 4), F(3, 2)) for drive in (-1, 0, 1)}, "all twelve exact table identities")
        reports = []
        for drive in (-1, 0, 1):
            guard()
            q = [[exact(v) for v in row] for row in core["generators"][str(drive)]]
            require(len(q) == 33 and all(len(row) == 33 for row in q), "actual generator dimensions")
            base, exp_report = exponential_quarter(q)
            half = multiply(base, base)
            three_quarters = multiply(half, base)
            one_and_half = multiply(three_quarters, three_quarters)
            matrices = {F(1, 4): base, F(1, 2): half, F(3, 4): three_quarters, F(3, 2): one_and_half}
            q_report = {"drive": drive, "negative_off_diagonal_entries": sum(q[i][j] < 0 for i in range(33) for j in range(33) if i != j),
                        "positive_diagonal_entries": sum(q[i][i] > 0 for i in range(33)),
                        "maximum_exact_row_sum_magnitude": encode(max(abs(sum(row, F())) for row in q)),
                        "nonzero_exact_row_sums": sum(sum(row, F()) != 0 for row in q),
                        "base_exponential_method": exp_report, "tables": []}
            for dt in (F(1, 4), F(1, 2), F(3, 4), F(3, 2)):
                t = table_map[(dt, drive)]
                require(len(t) == 33 and all(len(row) == 33 for row in t), "actual table dimensions")
                ball = matrices[dt]
                q_report["tables"].append({"dt": encode(dt), **discrepancy(ball, t)})
                # Private complete centers make every bound independently inspectable.
                save(out / ("EXP_DRIVE_" + str(drive) + "_T_" + str(dt.numerator) + "_" + str(dt.denominator) + ".private.json"),
                     {"drive": drive, "dt": encode(dt), "scale_bits": BITS,
                      "center_integer_rows": [[format(v, "x") for v in row] for row in ball.m],
                      "radius_integer": format(ball.error, "x")})
            reports.append(q_report)
            save(out / ("DRIVE_" + str(drive) + ".json"), q_report)
            print(json.dumps({"drive": drive, "table_statuses": [t["status"] for t in q_report["tables"]]}), flush=True)
        guard()
        statuses = [t["status"] for r in reports for t in r["tables"]]
        result = {"schema": "hepta.exact_generator_table_coherence.v1", "status": "COMPLETE",
                  "source_sha256": p["source_sha256"], "protocol_sha256": sha(p_raw), "model_sha256": MODEL_SHA,
                  "qualification": qual, "fixed_point_bits": BITS, "exact_tolerance": encode(TOLERANCE),
                  "all_twelve_within_declared_tolerance": all(v == "CERTIFIED_WITHIN_DECLARED_TOLERANCE" for v in statuses),
                  "generators": reports, "actual_work": {k: WORK[k] - actual_work_start[k] for k in WORK}, "whole_work": WORK,
                  "scope": ["Exact real interpretation of stored binary64 Q and transition tables.",
                            "No invocation of floating expm, no parameter edit, model forward, value evaluation or new world.",
                            "Does not certify raw-to-physical or physical-to-generator compiler, true environment law, Markov sufficiency, finite-backend expm or end-to-end profit.",
                            "Nonzero exact generator row sums are reported and not silently normalized.",
                            "Display floats are explanatory only; exact rational endpoints are the certificate."]}
        result["cost_before_result_serialization"] = {"CPU_seconds": time.process_time() - START[0], "wall_seconds": time.monotonic() - START[1]}
        save(out / "RESULT.json", result)
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out / "FAILURE.json", {"type": type(exc).__name__, "message": str(exc), "work": WORK,
                                  "status": "INCOMPLETE_RETAINED_NO_AUTOMATIC_RETRY"})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out / "COMPLETE_COST.json", {"CPU_seconds": time.process_time() - START[0],
              "wall_seconds": time.monotonic() - START[1], "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "scope": "whole owner including qualification and completed/failed serialization; external wait receipt separate"})


if __name__ == "__main__":
    main()
