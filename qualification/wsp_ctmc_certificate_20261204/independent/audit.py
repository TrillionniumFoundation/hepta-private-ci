"""Independent scaled small-time CTMC enclosure; no producer imports."""
from fractions import Fraction as Q
import gzip
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time

BITS = 384
UNIT = 1 << BITS
SQUARINGS = 10
TERMS = 128


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(number):
    bits = int.from_bytes(struct.pack("<d", number), "little")
    sign, exponent = bits >> 63, (bits >> 52) & 2047
    mantissa = bits & ((1 << 52) - 1)
    assert exponent < 2047
    if exponent:
        mantissa += 1 << 52
        power = exponent - 1075
    else:
        power = -1074
    return Q((-1 if sign else 1) * mantissa * (1 << max(power, 0)), 1 << max(-power, 0))


def ceil_ratio(n, d):
    assert n >= 0 and d > 0
    quotient, remainder = divmod(n, d)
    return quotient + bool(remainder)


def bracket(value):
    assert value >= 0
    numerator = value.numerator * UNIT
    return numerator // value.denominator, ceil_ratio(numerator, value.denominator)


def negative_exponential_small(z):
    assert 0 <= z <= Q(1, 4)
    total, term = Q(1), Q(1)
    for k in range(1, TERMS + 1):
        term = term * z / k
        total += term if k % 2 == 0 else -term
    lower = total - term * z / (TERMS + 1)
    assert 0 < lower <= total <= 1
    return bracket(lower)[0], bracket(total)[1]


def sparse_right(lo, hi, columns):
    low, high = [], []
    for a, b in zip(lo, hi):
        low.append([sum(a[k] * x for k, x, _ in col) // UNIT for col in columns])
        high.append([ceil_ratio(sum(b[k] * y for k, _, y in col), UNIT) for col in columns])
    return low, high


def square(lo, hi):
    n = len(lo)
    low_columns = list(zip(*lo))
    high_columns = list(zip(*hi))
    low = [[sum(x * y for x, y in zip(row, col)) // UNIT for col in low_columns] for row in lo]
    high = [[ceil_ratio(sum(x * y for x, y in zip(row, col)), UNIT) for col in high_columns] for row in hi]
    for i in range(n):
        assert sum(low[i]) <= UNIT <= sum(high[i])
        for j in range(n):
            assert 0 <= low[i][j] <= high[i][j]
            high[i][j] = min(UNIT, high[i][j])
    return low, high


def independent_enclosures(generator, durations, deadline):
    n = len(generator)
    assert n == 33 and all(len(r) == n for r in generator)
    exits = []
    for i in range(n):
        assert all(generator[i][j] >= 0 for j in range(n) if j != i)
        exits.append(sum((generator[i][j] for j in range(n) if j != i), Q(0)))
    rate = 1
    while rate < max(exits):
        rate <<= 1
    transition = []
    for i in range(n):
        row = [generator[i][j] / rate if j != i else 1 - exits[i] / rate for j in range(n)]
        assert all(v >= 0 for v in row) and sum(row) == 1
        transition.append(row)
    columns = []
    for j in range(n):
        col = []
        for i in range(n):
            a, b = bracket(transition[i][j])
            if b:
                col.append((i, a, b))
        columns.append(col)
    power_lo = [[UNIT * int(i == j) for j in range(n)] for i in range(n)]
    power_hi = [r[:] for r in power_lo]
    work = []
    for duration in durations:
        z = duration * rate / (1 << SQUARINGS)
        work.append({"z": z, "weight": negative_exponential_small(z),
                     "lo": [[0] * n for _ in range(n)], "hi": [[0] * n for _ in range(n)]})
    for k in range(TERMS + 1):
        assert time.monotonic() < deadline
        for item in work:
            wl, wh = item["weight"]
            for i in range(n):
                for j in range(n):
                    item["lo"][i][j] += wl * power_lo[i][j] // UNIT
                    item["hi"][i][j] += ceil_ratio(wh * power_hi[i][j], UNIT)
            z = item["z"]
            a, b = z.numerator, z.denominator
            item["weight"] = (wl * a // (b * (k + 1)), ceil_ratio(wh * a, b * (k + 1)))
        if k != TERMS:
            power_lo, power_hi = sparse_right(power_lo, power_hi, columns)
    for item in work:
        z = item["z"]
        a, b = z.numerator, z.denominator
        tail = ceil_ratio(item["weight"][1] * b * (TERMS + 2), b * (TERMS + 2) - a)
        item["tail_raw"] = tail
        for row in item["hi"]:
            for j in range(n):
                row[j] += tail
        for _ in range(SQUARINGS):
            assert time.monotonic() < deadline
            item["lo"], item["hi"] = square(item["lo"], item["hi"])
    return rate, work


def main():
    root = Path(sys.argv[1]).resolve()
    plan_raw = (root / "PLAN.json").read_bytes()
    assert sha(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    raw_inputs = {}
    for name, pin in plan["inputs"].items():
        raw = Path(pin["path"]).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
        raw_inputs[name] = raw
    for name, pin in plan["sources"].items():
        assert sha((root / name).read_bytes()) == pin
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    output = root / "RESULT.json"
    assert not output.exists()
    began = time.monotonic()
    main_result = json.loads(raw_inputs["main_result"])
    certificate = json.loads(gzip.decompress(raw_inputs["main_intervals"]))
    assert certificate["fractional_bits"] == 512
    main_scale = 1 << 512
    baseline = json.loads(raw_inputs["checkpoint"])
    core = baseline["core"]
    tables = core["tables"]
    assert len(tables) == len(certificate["tables"]) == len(main_result["tables"]) == 12
    compared = 0
    summaries = []
    largest = Q(0)
    for drive in (-1, 0, 1):
        generator = [[decode(x) for x in row] for row in core["generators"][str(drive)]]
        selected = [t for t in tables if t["drive"] == drive]
        assert len(selected) == 4
        durations = [decode(t["dt"]) for t in selected]
        rate, intervals = independent_enclosures(generator, durations, began + plan["cpu_wall_cap_seconds"])
        defect = max(abs(sum(row)) for row in generator)
        for table, duration, independent in zip(selected, durations, intervals):
            main = next(v for v in main_result["tables"] if v["drive"] == str(drive) and Q(v["dt"]) == duration)
            retained = next(v for v in certificate["tables"] if v["drive"] == str(drive) and Q(v["dt"]) == duration)
            lower = [[int(x, 16) for x in row] for row in retained["lower_hex"]]
            upper = [[int(x, 16) for x in row] for row in retained["upper_hex"]]
            assert len(lower) == len(upper) == 33
            errors = []
            widths = []
            normalized_exact_defect = Q(0)
            for i, row in enumerate(table["matrix"]):
                stored = list(map(decode, row))
                assert len(stored) == 33 and min(stored) >= 0 and sum(stored) > 0
                normalized = [x / sum(stored) for x in stored]
                assert sum(abs(a - b) for a, b in zip(stored, normalized)) == abs(sum(stored) - 1)
                normalized_exact_defect = max(normalized_exact_defect, abs(sum(stored) - 1))
                one_row = []
                for j, value in enumerate(stored):
                    il, iu = independent["lo"][i][j], independent["hi"][i][j]
                    assert 0 <= lower[i][j] <= il << (512 - BITS)
                    assert iu << (512 - BITS) <= upper[i][j]
                    assert il <= iu
                    widths.append(Q(iu - il, UNIT))
                    lo, hi = Q(lower[i][j], main_scale), Q(upper[i][j], main_scale)
                    one_row.append(max(abs(value - lo), abs(value - hi)))
                    compared += 1
                errors.append(one_row)
            entry = max(map(max, errors))
            row_error = max(map(sum, errors))
            x = duration * defect
            assert 0 <= x < 1
            drift = x / (1 - x)
            normalized_error = row_error + normalized_exact_defect
            expected = {"corrected_generator_entry_error_upper": entry,
                        "corrected_generator_row_l1_error_upper": row_error,
                        "literal_generator_drift_bound": drift,
                        "literal_generator_entry_error_upper": entry + drift,
                        "literal_generator_row_l1_error_upper": row_error + drift,
                        "normalized_stored_kernel_row_l1_error_upper": normalized_error}
            for key, value in expected.items():
                assert Q(main[key]) == value, key
            assert main["lambda"] == rate
            assert main["qualified"] == (entry + drift <= Q(1, 10 ** 10) and row_error + drift <= Q(1, 10 ** 9))
            assert Q(main["poisson_tail_upper"]) <= Q(1, 1 << 100)
            largest = max(largest, normalized_error)
            summaries.append({"drive": drive, "dt": str(duration), "entries_contained": 33 ** 2,
                "independent_max_interval_width": str(max(widths)),
                "independent_small_time_tail_upper": str(Q(independent["tail_raw"], UNIT)),
                "all_reported_exact_error_fractions_match": True, "all_row_sums_positive": True})
        print(json.dumps({"drive": drive, "elapsed_seconds": time.monotonic() - began}), flush=True)
    assert Q(main_result["largest_normalized_row_l1_error_upper"]) == largest
    assert compared == 12 * 33 * 33 and len(summaries) == 12
    graph = json.loads(gzip.decompress(raw_inputs["native_graph"]))
    fees = [decode(struct.unpack("<d", bytes.fromhex(b["fee_f64_le_hex"]))[0])
            for w in graph["worlds"] for row in w["rows"] for b in row["branches"]]
    assert len(fees) == 853 and min(fees) >= 0 and max(fees) <= Q(1, 4)
    old_gain = 2 * Q(6, 2) * largest * (2 + 6 * Q(24, 100))
    assert old_gain == Q(main_result["root_policy_gain_transfer_error_upper"])
    corrected_gain = 2 * Q(6, 2) * largest * (2 + 6 * Q(1, 4))
    actual_word_gain = 2 * Q(6, 2) * largest * (2 + 6 * max(fees))
    assert old_gain < actual_word_gain <= corrected_gain
    for name, pin in plan["inputs"].items():
        assert Path(pin["path"]).read_bytes() == raw_inputs[name]
    result = {"schema": "hepta.ctmc-independent-scaled-enclosure-audit.v1", "matrix_certificate_passed": True,
              "plan_sha256": sha(plan_raw), "independent_fractional_bits": BITS,
              "main_fractional_bits": 512, "entrywise_interval_containments": compared, "tables": summaries,
              "largest_normalized_row_l1_error_upper": str(largest), "native_fee_words": len(fees),
              "maximum_native_fee_word_exact": str(max(fees)), "original_decimal_fee_cap_valid": False,
              "original_gain_bound_arithmetic_matches": True, "original_gain_bound_assumption_valid": False,
              "original_gain_bound": str(old_gain), "actual_fee_word_gain_bound": str(actual_word_gain),
              "quarter_fee_gain_bound": str(corrected_gain), "quarter_fee_gain_bound_display": float(corrected_gain),
              "model_calls": 0, "training_steps": 0, "producer_code_imported": False,
              "physical_or_external_truth_law_verified": False, "wall_seconds": time.monotonic() - began}
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "tables"}, indent=2))


if __name__ == "__main__":
    main()
