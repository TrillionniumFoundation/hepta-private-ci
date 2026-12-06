"""Exact interval certificate for fixed reconstructed FP32 HCSN tables.

The input bits are exact reals. This is NOT a proof of the FP32 runtime.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import struct
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
N, PRECISION, ARGUMENT_CAP, INTEGER_BITS = 24, 512, F(256), 262144
COUNTS = {"bernoulli_requests": 0, "exp_requests": 0, "exp_unique": 0,
          "taylor_terms": 0, "squarings": 0, "rational_C_products": 0,
          "rational_C_accumulations": 0, "maximum_integer_bits": 0}
EXP_CACHE, EXP_RECORDS = {}, []


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def make_output(path):
    Path(path).mkdir(parents=True, exist_ok=False)
    descriptor = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def checked(value):
    value = F(value)
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    COUNTS["maximum_integer_bits"] = max(COUNTS["maximum_integer_bits"], bits)
    if bits > INTEGER_BITS:
        raise ArithmeticError("predeclared exact-integer size bound exceeded")
    return value


def enc(value):
    value = checked(value)
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}


def log2_bracket(value):
    value = checked(value)
    if value <= 0:
        return None
    n, d = value.numerator, value.denominator
    k = n.bit_length() - d.bit_length()
    below = n < (d << k) if k >= 0 else (n << -k) < d
    k -= int(below)
    return [k, k + 1]


def down(value):
    value = checked(value)
    return checked(F((value.numerator << PRECISION) // value.denominator, 1 << PRECISION))


def up(value):
    value = checked(value)
    scaled = value.numerator << PRECISION
    return checked(F(-((-scaled) // value.denominator), 1 << PRECISION))


def verify_sources(expected):
    path = HERE / "SOURCE_MANIFEST.json"
    if re.fullmatch(r"[0-9a-f]{64}", expected) is None or sha(path) != expected:
        raise ValueError("source manifest pin differs")
    manifest = json.loads(path.read_text())
    required = {"bounds.py", "export_tables.py", "outer.py", "PINS.json", "PROTOCOL.md"}
    if manifest["schema"] != "hepta.hcsn.interval-source.v1" or set(manifest["files"]) != required:
        raise ValueError("source closure differs")
    for name, expected_sha in manifest["files"].items():
        if sha(HERE / name) != expected_sha:
            raise ValueError("source member changed: " + name)
    return json.loads((HERE / "PINS.json").read_text())


def exp_interval(x):
    x = checked(x)
    COUNTS["exp_requests"] += 1
    if x in EXP_CACHE:
        return EXP_CACHE[x]
    if abs(x) > ARGUMENT_CAP:
        raise ArithmeticError("predeclared exp argument domain exceeded: " + str(enc(x)))
    if x == 0:
        interval, detail = (F(1), F(1)), {"kind": "zero"}
    elif x < 0:
        lo, hi = exp_interval(-x)
        interval = (down(1 / hi), up(1 / lo))
        detail = {"kind": "reciprocal", "positive_argument": enc(-x)}
    else:
        reduced, power = x, 0
        while reduced > F(1, 2):
            reduced /= 2
            power += 1
        term, total = F(1), F(1)
        for k in range(1, N + 1):
            term = checked(term * reduced / k)
            total = checked(total + term)
            COUNTS["taylor_terms"] += 1
        next_term = checked(term * reduced / (N + 1))
        tail = checked(next_term / (1 - reduced / (N + 2)))
        lo, hi = down(total), up(total + tail)
        stages = [[enc(lo), enc(hi)]]
        for _ in range(power):
            lo, hi = down(lo * lo), up(hi * hi)
            stages.append([enc(lo), enc(hi)])
            COUNTS["squarings"] += 1
        interval = (lo, hi)
        detail = {"kind": "scaled_taylor", "reduced": enc(reduced), "scale_power": power,
                  "partial_sum": enc(total), "tail_upper": enc(tail), "dyadic_stages": stages}
    if not (0 < interval[0] <= interval[1]):
        raise ArithmeticError("nonpositive or unordered exp enclosure")
    EXP_CACHE[x] = interval
    EXP_RECORDS.append({"argument": enc(x), "lower": enc(interval[0]),
                        "upper": enc(interval[1]), **detail})
    COUNTS["exp_unique"] += 1
    return interval


def bernoulli_interval(z):
    z = checked(z)
    COUNTS["bernoulli_requests"] += 1
    if z == 0:
        return F(1), F(1)
    lo, hi = exp_interval(z)
    if z > 0:
        if lo <= 1:
            if z >= 1:
                raise ArithmeticError("exp enclosure cannot resolve positive denominator")
            interval = (1 - z, F(1))
        else:
            interval = (z / (hi - 1), z / (lo - 1))
    elif hi >= 1:
        interval = (F(1), 1 - z)
    else:
        interval = ((-z) / (1 - lo), (-z) / (1 - hi))
    lo, hi = map(checked, interval)
    if not 0 < lo <= hi:
        raise ArithmeticError("invalid Bernoulli enclosure")
    return lo, hi


def f32_array(document, shape):
    if document["shape"] != list(shape) or document["dtype"] != "ieee754-binary32-le":
        raise ValueError("table dtype/shape differs")
    count = 1
    for size in shape:
        count *= size
    data = document["hex"]
    if len(data) != count * 8 or re.fullmatch(r"[0-9a-f]+", data) is None:
        raise ValueError("invalid exact binary32 encoding")
    values = []
    for (word,) in struct.iter_unpack("<I", bytes.fromhex(data)):
        sign, exponent, fraction = (-1 if word >> 31 else 1), (word >> 23) & 255, word & ((1 << 23) - 1)
        if exponent == 255:
            raise ValueError("nonfinite table entry")
        mantissa = fraction if exponent == 0 else fraction + (1 << 23)
        power = -149 if exponent == 0 else exponent - 127 - 23
        value = F(sign * mantissa * (1 << power)) if power >= 0 else F(sign * mantissa, 1 << -power)
        values.append(value)
    return values


def matrix(flat, rows, columns):
    if len(flat) != rows * columns:
        raise ValueError("wrong matrix size")
    return [flat[i * columns:(i + 1) * columns] for i in range(rows)]


def coupling(features, recurrent):
    result = [[F(0) for _ in range(8)] for _ in range(8)]
    for i in range(8):
        for j in range(8):
            scores = []
            for feature in features:
                score = F(0)
                for k in range(3):
                    score += feature[k] * recurrent[i][3 * j + k]
                    COUNTS["rational_C_products"] += 1
                    COUNTS["rational_C_accumulations"] += 1
                scores.append(checked(score))
            result[i][j] = checked(max(scores) - min(scores))
    return result


def certificate(C, beta, epsilon):
    diagonal = max(C[i][i] for i in range(8))
    rows = [sum(row, F(0)) for row in C]
    row_max = max(rows)
    lower = checked(2 * beta * diagonal + beta * beta * diagonal * diagonal)
    upper = checked(2 * beta * row_max + beta * beta * row_max * row_max)
    lower_triangular = all(C[i][j] == 0 for i in range(8) for j in range(i + 1, 8))
    value = {"diagonal_lower": enc(diagonal), "row_sum_upper": enc(row_max),
             "coupling_lower": enc(lower), "coupling_upper": enc(upper),
             "lower_triangular": lower_triangular, "v": None, "q": None,
             "v_condition": None}
    if lower >= epsilon:
        value["status"] = "not_schur_for_this_conservative_M2"
        value["diagonal_witness_cells"] = [i for i in range(8) if C[i][i] == diagonal]
        return value
    if upper < epsilon:
        v, q = [F(1)] * 8, checked(1 - epsilon + upper)
    elif lower_triangular:
        M = [[checked((1 - epsilon if i == j else 0) + 2 * beta * C[i][j]
                       + beta * beta * sum((C[i][k] * C[k][j] for k in range(8)), F(0)))
              for j in range(8)] for i in range(8)]
        q, v = checked(1 - (epsilon - lower) / 2), []
        for i in range(8):
            v.append(checked((1 + sum((M[i][j] * v[j] for j in range(i)), F(0))) / (q - M[i][i])))
        if not all(v[i] > 0 and sum((M[i][j] * v[j] for j in range(8)), F(0)) <= q * v[i] for i in range(8)):
            raise ArithmeticError("positive-vector certificate verification failed")
    else:
        value["status"] = "undetermined_by_predeclared_bounds"
        return value
    if not 0 <= q < 1:
        raise ArithmeticError("invalid contraction factor")
    value.update(status="certified_for_declared_real_reference",
                 v=[enc(x) for x in v], q=enc(q), v_condition=enc(max(v) / min(v)))
    return value


def calculate(tables, pins, output):
    if tables["schema"] != "hepta.hcsn.fixed-table-export.v1" or tables["pins_sha256"] != sha(HERE / "PINS.json"):
        raise ValueError("table schema or pins differ")
    physical = {name: f32_array(tables["physical"][name], ())[0]
                for name in ("dt", "diffusion", "top", "reference", "dx", "drive_limit")}
    h, diffusion, top, reference, dx, U = (physical[k] for k in ("dt", "diffusion", "top", "reference", "dx", "drive_limit"))
    if min(h, diffusion, top, dx) <= 0 or U != 30:
        raise ValueError("invalid physical domain")
    force = f32_array(tables["force32"], (26,))
    reset = f32_array(tables["reset32"], (26,))
    features = matrix(f32_array(tables["features32"], (28, 3)), 28, 3)
    if any(x < 0 for x in reset) or sum(reset) != 1:
        raise ValueError("exact reset is not a probability vector")
    if [(i, x) for i, x in enumerate(reset) if x] != [(2, F(1, 4)), (7, F(1, 2)), (12, F(1, 4))]:
        raise ValueError("reset support differs from frozen source")
    scale, rates = diffusion / (dx * dx), []
    for j, force_j in enumerate(force):
        zlo = checked((reference - force_j) * dx / diffusion - dx * U / top)
        zhi = checked((reference - force_j) * dx / diffusion + dx * U / top)
        up_lo, up_hi = scale * bernoulli_interval(-zlo)[0], scale * bernoulli_interval(-zhi)[1]
        down_lo, down_hi = scale * bernoulli_interval(zhi)[0], scale * bernoulli_interval(zlo)[1]
        if j == 25:
            up_lo = up_hi = F(0)
        rates.append(tuple(map(checked, (up_lo, up_hi, down_lo, down_hi))))
    rate_min = checked(min([r[0] for r in rates[:-1]] + [r[2] for r in rates[1:]]))
    uniform_rate = checked(max(r[1] + r[3] for r in rates))
    theta = checked(h * rate_min / (1 + h * uniform_rate))
    resolvent_lower = checked(theta ** 25 / (1 + h * uniform_rate))
    epsilon = checked(min(F(1, 2), resolvent_lower, 26 * resolvent_lower * resolvent_lower))
    beta = checked(2 * h * diffusion / (dx * top))
    if not (0 < theta < 1 and 0 < epsilon <= 1):
        raise ArithmeticError("strict minorization failed")
    rate_report = {"physical_exact": {k: enc(v) for k, v in physical.items()},
                   "rates_lower_upper_up_down": [[enc(v) for v in row] for row in rates],
                   "rate_min": enc(rate_min), "lambda_upper": enc(uniform_rate),
                   "theta": enc(theta), "resolvent_entry_lower": enc(resolvent_lower),
                   "epsilon": enc(epsilon), "epsilon_log2_bracket": log2_bracket(epsilon),
                   "beta": enc(beta), "beta_equals_ideal_decimal_1_over_325": beta == F(1, 325),
                   "reset_exact_probability": True, "reference_only_not_fp32_execution": True}
    write_json(output / "RATE_BOUND.json", rate_report)
    expected = pins["parent_artifacts"]
    if {row["artifact"] for row in tables["parents"]} != set(expected) or len(tables["parents"]) != 12:
        raise ValueError("parent set differs")
    cases = []
    for row in tables["parents"]:
        if row["artifact_sha256"] != expected[row["artifact"]]:
            raise ValueError("parent artifact identity differs")
        W = matrix(f32_array(row["recurrent32"], (8, 24)), 8, 24)
        if any(W[i][3 * j + k] != 0 for i in range(8) for j in range(8) for k in range(3)
               if not (i == j or i == 7 and j in (0, 1))):
            raise ValueError("undeclared recurrent edge")
        C = coupling(features, W)
        decision = certificate(C, beta, epsilon)
        encoded_C = [[enc(x) for x in v] for v in C]
        C_digest = hashlib.sha256(json.dumps(encoded_C, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        case = {"artifact": row["artifact"], "artifact_sha256": row["artifact_sha256"],
                "C": encoded_C, "C_sha256": C_digest, **decision}
        write_json(output / ("case_" + row["artifact"][:-4] + ".json"), case)
        cases.append(case)
    write_json(output / "CERTIFICATES.json", {"cases": cases, "count": len(cases),
               "interpretation": "A rejected conservative real-reference matrix does not prove nonlinear or FP32 instability."})
    write_json(output / "EXP_INTERVALS.json", {"degree": N, "dyadic_bits": PRECISION, "records": EXP_RECORDS})
    return {"cases": len(cases), "unique_C": len({row["C_sha256"] for row in cases}), "status_counts": {status: sum(row["status"] == status for row in cases)
            for status in sorted({row["status"] for row in cases})},
            "epsilon_log2_bracket": log2_bracket(epsilon), "counts": COUNTS}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tables", type=Path, required=True)
    parser.add_argument("--tables-sha256", required=True)
    parser.add_argument("--export-receipt", type=Path, required=True)
    parser.add_argument("--export-receipt-sha256", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    make_output(args.output)
    wall, cpu, status, error, summary = time.perf_counter(), time.process_time(), "failed", None, None
    try:
        pins = verify_sources(args.source_manifest_sha256)
        if sha(args.tables) != args.tables_sha256 or sha(args.export_receipt) != args.export_receipt_sha256:
            raise ValueError("frozen exported inputs changed")
        receipt = json.loads(args.export_receipt.read_text())
        tables = json.loads(args.tables.read_text())
        if receipt["status"] != "complete" or receipt["tables_sha256"] != args.tables_sha256 or receipt["source_manifest_sha256"] != args.source_manifest_sha256:
            raise ValueError("export was not complete under this source")
        if tables["source_manifest_sha256"] != args.source_manifest_sha256:
            raise ValueError("exported table source differs")
        summary = calculate(tables, pins, args.output)
        verify_sources(args.source_manifest_sha256)
        if sha(args.tables) != args.tables_sha256 or sha(args.export_receipt) != args.export_receipt_sha256:
            raise ValueError("exported inputs changed during calculation")
        status = "complete"
    except BaseException:
        error = traceback.format_exc()
        raise
    finally:
        if not (args.output / "EXP_INTERVALS.json").exists():
            write_json(args.output / "EXP_INTERVALS.json", {"complete": False, "degree": N,
                       "dyadic_bits": PRECISION, "records": EXP_RECORDS})
        write_json(args.output / "EXECUTION.json", {
            "status": status, "error": error, "summary": summary, "source_manifest_sha256": args.source_manifest_sha256,
            "tables_sha256": args.tables_sha256, "export_receipt_sha256": args.export_receipt_sha256,
            "wall_seconds_after_imports": time.perf_counter() - wall,
            "cpu_seconds_after_imports": time.process_time() - cpu,
            "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "counts": COUNTS, "model_forwards": 0, "fits": 0, "fresh_episodes": 0,
            "python": sys.version, "optimize": sys.flags.optimize, "debug": __debug__,
            "ended_utc": datetime.now(timezone.utc).isoformat()})
    print(json.dumps(summary, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
