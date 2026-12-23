"""80-digit original A7 oracle against the boundary-inclusive Rust process."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import time

import mpmath as mp

BASE = [0.08, 0.02, 0.6, 0.27, 6.39, 61.68, 0.23, 0.01, 1.0]
DISTANCES = [0.0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 0.001,
             0.004999, 0.005, 0.005001, 0.05, 0.6]


def normal(x):
    return mp.erfc(-x / mp.sqrt(2)) / 2


def oracle(values):
    """Direct Eq. (12), (8), and (A7), without the implemented Green integral."""
    r, delta, alpha, tax, coupon, principal, sigma, liquidity, maturity, x = values
    s2 = sigma * sigma
    rate = r + liquidity
    a = (r - delta - s2 / 2) / s2
    z = mp.sqrt(a * a + 2 * r / s2)
    zq = mp.sqrt(a * a + 2 * rate / s2)
    eta, gamma = z - a, z + a
    s = sigma * mp.sqrt(maturity)
    c = coupon / maturity
    gap = principal / maturity - c / rate
    discount = mp.exp(-rate * maturity)
    cost = (1 - tax) * coupon + (1 - discount) * gap

    def big_b(y):
        return (normal(y * s) - mp.exp((z * z - y * y) * s * s / 2)
                * normal(-z * s)) / (z + y)

    bs = big_b(-zq) + big_b(zq)
    boundary = (cost / eta + discount * gap * (big_b(-a) + big_b(a))
                + c / rate * bs) / (delta / (eta - 1) + alpha / maturity * bs)

    def big_k(w):
        exponent = ((gamma - a) ** 2 - w * w) * s * s / 2
        return ((normal(w * s) - mp.exp(exponent) * normal((gamma - a) * s))
                * mp.exp(-gamma * x)
                + mp.exp(exponent - gamma * x)
                * normal(-x / s + (gamma - a) * s)
                - mp.exp(-(a + w) * x) * normal(-x / s + w * s))

    def small_k(w):
        exponent = ((-eta - a) ** 2 - w * w) * s * s / 2
        return (mp.exp(exponent + eta * x) * normal(-x / s + (-eta - a) * s)
                - mp.exp(-(a + w) * x) * normal(-x / s + w * s))

    def big_a(y):
        return ((big_k(y) + small_k(-y)) / (z - y)
                + (big_k(-y) + small_k(y)) / (z + y))

    equity = (boundary * mp.exp(x)
              - delta * boundary / (z * s2) * mp.exp(-gamma * x) / (gamma + 1)
              - cost / (z * s2) * (1 / eta + (1 - mp.exp(-gamma * x)) / gamma)
              + (discount * gap * big_a(a)
                 - (alpha * boundary / maturity - c / rate) * big_a(zq)) / (z * s2))
    f = normal(-x / s - a * s) + mp.exp(-2 * a * x) * normal(-x / s + a * s)
    g = (mp.exp((-a + zq) * x) * normal(-x / s - zq * s)
         + mp.exp((-a - zq) * x) * normal(-x / s + zq * s))
    debt = c / rate + discount * gap * (1 - f) + (alpha * boundary / maturity - c / rate) * g
    return [boundary, equity, f, g, debt]


def invoke(binary, rows, mode=None, check=True):
    command = [str(binary)] + ([mode] if mode else [])
    payload = "\n".join(" ".join(format(x, ".17g") for x in row) for row in rows) + "\n"
    result = subprocess.run(command, input=payload, text=True, capture_output=True, check=check)
    if check:
        records = [json.loads(line) for line in result.stdout.splitlines()]
        if len(records) != len(rows):
            raise RuntimeError("Rust process output arity differs from input arity")
        return records
    return result.returncode, result.stderr.strip()


def error(observed, expected):
    return float(abs(mp.mpf(observed) - expected) / (1 + abs(expected)))


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--binary", type=Path)
    source.add_argument("--replay", type=Path, help="gzip JSON from the same native runtime")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("VALIDATION.json"))
    args = parser.parse_args()
    started = time.perf_counter()
    mp.mp.dps = 80
    profiles = [BASE]
    for coordinate, value in [(6, 0.15), (6, 0.4), (7, 0.002), (7, 0.04),
                              (8, 0.5), (8, 2.0), (0, 0.079), (1, 0.0205)]:
        row = BASE.copy()
        row[coordinate] = value
        profiles.append(row)
    rows = [profile + [distance] for profile in profiles for distance in DISTANCES]
    replay = json.loads(gzip.decompress(args.replay.read_bytes())) if args.replay else None
    if replay is not None and replay["rows"] != rows:
        raise RuntimeError("Recorded native inputs differ from this validation profile")
    records = replay["records"] if replay else invoke(args.binary, rows)
    value_error = 0.0
    small_equity_relative_error = 0.0
    boundary_identity_error = 0.0
    positive_equity = True
    exact_equity_match = True
    references = []
    for row, record in zip(rows, records):
        reference = oracle(list(map(mp.mpf, row)))
        references.append(reference)
        value_error = max(value_error, *(error(v, w) for v, w in zip(record["values"], reference)))
        if 0 < row[9] <= 0.005:
            small_equity_relative_error = max(
                small_equity_relative_error,
                float(abs(mp.mpf(record["values"][1]) / reference[1] - 1)))
            positive_equity &= record["values"][1] > 0
        if row[9] == 0:
            exact_equity_match &= record["values"][1] == 0 and all(v == 0 for v in record["jacobian"][1])
            boundary_identity_error = max(
                boundary_identity_error, abs(record["values"][2] - 1), abs(record["values"][3] - 1),
                abs(record["values"][4] - row[2] * record["values"][0] / row[8]))
    # All ten coordinates; the original A7 oracle uses 80-digit central changes.
    # The 1e-20 change leaves O(h^2) truncation far below the f64 comparison.
    derivative_indices = list(range(len(DISTANCES))) + [24, 36, 48, 60, 72, 84, 96]
    jacobian_error = 0.0
    small_equity_jacobian_relative_error = 0.0
    for index in derivative_indices:
        row = list(map(mp.mpf, rows[index]))
        observed = records[index]["jacobian"]
        for coordinate in range(10):
            h = mp.mpf("1e-20") * max(1, abs(row[coordinate]))
            plus, minus = row.copy(), row.copy()
            plus[coordinate] += h
            minus[coordinate] -= h
            upper, lower = oracle(plus), oracle(minus)
            for channel in range(5):
                derivative = (upper[channel] - lower[channel]) / (2 * h)
                jacobian_error = max(jacobian_error, error(observed[channel][coordinate], derivative))
                if channel == 1 and 0 < row[9] <= mp.mpf("0.005"):
                    scale = max(abs(derivative), abs(references[index][1]) * mp.mpf("1e-4"))
                    small_equity_jacobian_relative_error = max(
                        small_equity_jacobian_relative_error,
                        float(abs(mp.mpf(observed[channel][coordinate]) - derivative) / scale))
    interface_rows = [profile + [0.005] for profile in profiles]
    extended = replay["extended"] if replay else invoke(args.binary, interface_rows)
    frozen = replay["frozen"] if replay else invoke(args.binary, interface_rows, "--baseline")
    interface_value_error = max(error(a, mp.mpf(b)) for left, right in zip(extended, frozen)
                                for a, b in zip(left["values"], right["values"]))
    interface_jacobian_error = max(error(a, mp.mpf(b)) for left, right in zip(extended, frozen)
                                   for la, ra in zip(left["jacobian"], right["jacobian"])
                                   for a, b in zip(la, ra))
    r, delta, _, _, _, _, sigma, liquidity, maturity = map(mp.mpf, BASE)
    a = (r - delta - sigma * sigma / 2) / (sigma * sigma)
    zq = mp.sqrt(a * a + 2 * (r + liquidity) / (sigma * sigma))
    s = sigma * mp.sqrt(maturity)
    density = lambda x: mp.exp(-x * x / 2) / mp.sqrt(2 * mp.pi)
    f_slope = -2 * density(a * s) / s - 2 * a * normal(a * s)
    g_slope = ((-a + zq) * normal(-zq * s) + (-a - zq) * normal(zq * s)
               - 2 * density(zq * s) / s)
    slope_error = max(error(records[0]["jacobian"][2][9], f_slope),
                      error(records[0]["jacobian"][3][9], g_slope))
    invalid_rows = [BASE + [-1e-9], BASE + [0.6001], BASE[:7] + [0.0, BASE[8], 0.0]]
    rejection_codes = (replay["rejection_codes"] if replay else
                       [invoke(args.binary, [row], check=False)[0] for row in invalid_rows])
    checks = {
        "original_a7_values": value_error < 2e-9,
        "all_ten_coordinate_derivatives": jacobian_error < 2e-8,
        "near_boundary_equity_relative": small_equity_relative_error < 2e-9,
        "near_boundary_equity_gradient_relative": small_equity_jacobian_relative_error < 2e-7,
        "exact_equity_value_and_all_first_derivatives_at_boundary": exact_equity_match,
        "boundary_risk_and_recovery_values": boundary_identity_error < 1e-12,
        "positive_continuation_equity": positive_equity,
        "risk_keeps_nonzero_one_sided_derivatives": slope_error < 2e-12 and f_slope < 0 and g_slope < 0,
        "interface_values": interface_value_error < 2e-10,
        "interface_gradients": interface_jacobian_error < 2e-9,
        "negative_distance_and_unchanged_physical_box_rejected": all(code != 0 for code in rejection_codes),
    }
    directory = Path(__file__).resolve().parent
    paths = [directory / name for name in ["channels.rs", "main.rs", "validate.py"]]
    paths += [directory.parent / "native_value_channels_r22_20261102" / name
              for name in ["channels.rs", "dual.rs"]]
    hashes = {str(path.relative_to(directory.parent)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in paths}
    if replay:
        if replay["interface_rows"] != interface_rows or replay["invalid_rows"] != invalid_rows:
            raise RuntimeError("Recorded native interface/rejection inputs differ")
        for name, digest in replay["source_sha256"].items():
            if hashes.get(name) != digest:
                raise RuntimeError(f"Recorded native source mismatch: {name}")
    result = {
        "schema": "hepta.hcsn.boundary-inclusive.validation.v1",
        "passed": all(checks.values()), "checks": {k: bool(v) for k, v in checks.items()},
        "physical_profiles": len(profiles), "value_cases": len(rows),
        "jacobian_cases": len(derivative_indices), "coordinates": 10,
        "oracle_decimal_digits": mp.mp.dps, "oracle": "He-Xiong original Eq12/Eq8/A7",
        "max_mixed_value_error": value_error, "max_mixed_jacobian_error": jacobian_error,
        "max_near_equity_relative_error": small_equity_relative_error,
        "max_near_equity_jacobian_relative_error": small_equity_jacobian_relative_error,
        "max_interface_mixed_value_error": interface_value_error,
        "max_interface_mixed_jacobian_error": interface_jacobian_error,
        "max_boundary_identity_error": boundary_identity_error,
        "one_sided_risk_slopes": {"F": float(f_slope), "G": float(g_slope)},
        "max_one_sided_risk_slope_error": slope_error,
        "seconds": time.perf_counter() - started,
        "source_sha256": hashes,
        "native_environment": replay.get("environment") if replay else None,
        "observations_sha256": hashlib.sha256(args.replay.read_bytes()).hexdigest() if replay else None,
        "scope": "static financial channels; no reset, moving-boundary or task-training assertion",
    }
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
