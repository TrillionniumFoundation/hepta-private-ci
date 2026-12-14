"""Exact common quadratic certificate for a fixed finite HCSN point family.

Consumes frozen outward A/A-prime bounds and floating nominations as data.
No NumPy, geometry, model forward, training or numerical positive-definiteness
decision is used here. All positivity decisions use integer principal minors.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

INPUT_SHA = "1cb114688ecd71c7aa5a82cb795e251392f834b6ef50c56d3cffab6b86881860"
SCALE = 1 << 192
P_DENOMINATOR = 1 << 40
R_DENOMINATOR = 1 << 48
DELTA_DENOMINATOR = 1 << 60
P_LOWER = F(1, 32)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ratio(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def fraction(value):
    return F(int(value["numerator"]), int(value["denominator"]))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def integer_enclosure(value):
    return [[tuple(int(x) for x in pair) for pair in row] for row in value]


def reduced_enclosure(a, ap, state, c):
    """E [A+(A-prime s0)c^T] B, E=[I27,0], B=[e0-e27,...,e26-e27]."""
    result = []
    for row in range(27):
        beta_low = sum((ap[row][j][0] * state[j] for j in range(28)), F(0))
        beta_high = sum((ap[row][j][1] * state[j] for j in range(28)), F(0))
        values = []
        for column in range(27):
            difference = c[column] - c[27]
            feedback = (beta_low * difference, beta_high * difference)
            low = a[row][column][0] - a[row][27][1] + min(feedback)
            high = a[row][column][1] - a[row][27][0] + max(feedback)
            values.append((low.numerator // low.denominator,
                           -((-high.numerator) // high.denominator)))
        result.append(values)
    return result


def sylvester(matrix):
    """Exact leading principal determinants using symmetric fraction-free Bareiss."""
    n = len(matrix)
    require(n == 27 and all(len(row) == n for row in matrix), "matrix shape")
    require(all(type(matrix[i][j]) is int and matrix[i][j] == matrix[j][i]
                for i in range(n) for j in range(n)), "integer symmetric matrix")
    work, previous, minors = [row[:] for row in matrix], 1, []
    divisions = 0
    for k in range(n):
        pivot = work[k][k]
        minors.append(str(pivot))
        if pivot <= 0:
            return {"passed": False, "first_nonpositive_leading_order": k + 1,
                    "leading_principal_determinants": minors, "exact_divisions": divisions}
        for i in range(k + 1, n):
            for j in range(i, n):
                numerator = pivot * work[i][j] - work[i][k] * work[k][j]
                quotient, remainder = divmod(numerator, previous)
                require(remainder == 0, "Bareiss division was not exact")
                work[i][j] = work[j][i] = quotient
                divisions += 1
        previous = pivot
    return {"passed": True, "leading_principal_determinants": minors,
            "exact_divisions": divisions}


def point_certificate(interval, p, q_numerator, q_denominator):
    n = 27
    rounded = [[round(F(low + high, 2 * SCALE) * R_DENOMINATOR)
                for low, high in row] for row in interval]
    epsilon = max(max(abs(F(low, SCALE) - F(rounded[i][j], R_DENOMINATOR)),
                      abs(F(high, SCALE) - F(rounded[i][j], R_DENOMINATOR)))
                  for i, row in enumerate(interval) for j, (low, high) in enumerate(row))
    error_norm = n * epsilon
    p_norm = F(max(sum(abs(x) for x in row) for row in p), P_DENOMINATOR)
    r_norm = F(max(max(sum(abs(x) for x in row) for row in rounded),
                   max(sum(abs(rounded[i][j]) for i in range(n)) for j in range(n))),
               R_DENOMINATOR)
    delta = p_norm * (2 * r_norm * error_norm + error_norm ** 2)
    scaled_delta = delta * DELTA_DENOMINATOR
    delta_numerator = -((-scaled_delta.numerator) // scaled_delta.denominator)
    require(F(delta_numerator, DELTA_DENOMINATOR) >= delta, "outward error budget")
    product = [[sum(p[i][k] * rounded[k][j] for k in range(n))
                for j in range(n)] for i in range(n)]
    quadratic = [[sum(rounded[k][i] * product[k][j] for k in range(n))
                  for j in range(n)] for i in range(n)]
    denominator = P_DENOMINATOR * R_DENOMINATOR ** 2 * q_denominator ** 2
    require(denominator % DELTA_DENOMINATOR == 0, "common denominator")
    error_integer = delta_numerator * (denominator // DELTA_DENOMINATOR)
    lower = [[q_numerator ** 2 * R_DENOMINATOR ** 2 * p[i][j]
              - q_denominator ** 2 * quadratic[i][j] - (error_integer if i == j else 0)
              for j in range(n)] for i in range(n)]
    return {"rounded_R_numerators": rounded, "rounded_R_denominator": R_DENOMINATOR,
            "maximum_entry_error": ratio(epsilon), "error_spectral_upper": ratio(error_norm),
            "P_spectral_upper": ratio(p_norm), "R_spectral_upper": ratio(r_norm),
            "raw_quadratic_error_upper": ratio(delta),
            "rounded_quadratic_error_upper": ratio(F(delta_numerator, DELTA_DENOMINATOR)),
            "strict_lower_matrix_denominator": str(denominator),
            "strict_lower_matrix_sha256": sha(canonical(lower)),
            "reduced_interval_sha256": sha(canonical(interval)),
            "positive_definite": sylvester(lower)}


def certify(input_path, proposal_path):
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    raw_input, raw_proposals = input_path.read_bytes(), proposal_path.read_bytes()
    require(sha(raw_input) == INPUT_SHA, "frozen point-family artifact differs")
    inputs, proposals = json.loads(raw_input), json.loads(raw_proposals)
    require(proposals["schema"] == "hepta.cell-r12.hcsn-quadratic-nominations.v1"
            and proposals["input_sha256"] == INPUT_SHA, "proposal provenance")
    require(len(proposals["candidates"]) <= 2, "candidate budget")
    require(int(inputs["interval_denominator"]) == SCALE, "frozen geometry precision")
    require(inputs["drive"] == ratio(F(0)) and inputs["self_gain"] == ratio(F(1)), "fixed drive")
    a = integer_enclosure(inputs["passive_A_enclosure"])
    ap = integer_enclosure(inputs["passive_A_prime_enclosure"])
    state = [fraction(value) for value in inputs["state"]]
    require([(i, x) for i, x in enumerate(state) if x]
            == [(2, F(1, 4)), (7, F(1, 2)), (12, F(1, 4))], "fixed initial state")
    require(len(inputs["cells"]) == 48, "fixed cell count")
    intervals = [(cell["id"], reduced_enclosure(a, ap, state, [fraction(x) for x in cell["c"]]))
                 for cell in inputs["cells"]]
    certificates = []
    for candidate in proposals["candidates"]:
        if not candidate["nominated"]:
            certificates.append({"center": candidate["center"], "attempted": False,
                                 "passed": False, "reason": candidate["reason"]})
            continue
        p = candidate["P_numerators"]
        require(candidate["P_denominator"] == P_DENOMINATOR, "P scale")
        q_numerator = int(candidate["q"]["numerator"])
        q_denominator = int(candidate["q"]["denominator"])
        require(q_denominator == 1 << 32 and 0 < q_numerator < q_denominator, "strict dyadic q")
        lower_diagonal = P_LOWER * P_DENOMINATOR
        require(lower_diagonal.denominator == 1, "P lower bound is representable")
        shifted_p = [[p[i][j] - (lower_diagonal.numerator if i == j else 0)
                      for j in range(27)] for i in range(27)]
        p_certificate = sylvester(shifted_p)
        records = []
        if p_certificate["passed"]:
            for cell_id, interval in intervals:
                records.append({"cell_id": cell_id,
                                **point_certificate(interval, p, q_numerator, q_denominator)})
        passed = p_certificate["passed"] and len(records) == 48 and all(
            item["positive_definite"]["passed"] for item in records)
        certificates.append({"center": candidate["center"], "attempted": True, "passed": passed,
                             "P_numerators": p, "P_denominator": P_DENOMINATOR,
                             "P_lower": ratio(P_LOWER), "P_shifted_positive_definite": p_certificate,
                             "q": candidate["q"], "point_certificates": records,
                             "reason": "strict_common_quadratic_certificate" if passed else
                                       "this_rounded_sufficient_certificate_not_established; not an impossibility theorem"})
        if passed:
            break
    point_count = sum(len(c.get("point_certificates", [])) for c in certificates)
    return {"schema": "hepta.cell-r12.hcsn-quadratic-certificate.v1",
            "input_sha256": INPUT_SHA, "proposals_sha256": sha(raw_proposals),
            "checker_sha256": sha(Path(__file__).read_bytes()),
            "coordinates": "B=[e0-e27,...,e26-e27], E=[I27,0]; zero-mass Z only",
            "scope": "48 fixed full-self Jacobian points at independently relaxed u=0 and true initialization s0; exact-real reference only",
            "certificates": certificates,
            "passed": any(candidate["passed"] for candidate in certificates),
            "counts": {"candidate_records": len(certificates), "point_positive_checks": point_count,
                       "point_positive_passes": sum(item["positive_definite"]["passed"]
                           for c in certificates for item in c.get("point_certificates", [])),
                       "geometry_evaluations": 0, "numpy_imports": 0,
                       "network_forwards": 0, "fits": 0, "LP_calls": 0},
            "not_proved": ["full_28d_ambient_contraction", "all_K_or_continuous_u",
                           "actual_input_realizability", "varying_self_state_trajectory",
                           "actual_FP32_execution", "cross_cell_network", "task_gain_or_RSI"],
            "runtime": {"python": sys.version},
            "cost": {"self_cpu_seconds": time.process_time() - started_cpu,
                     "wall_seconds": time.perf_counter() - started_wall,
                     "scope": "This exact certificate invocation including frozen input reads and all Bareiss checks; nomination and independent review excluded."}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--proposals", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "create-only certificate output already exists")
    result = certify(args.input, args.proposals)
    data = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(data)
    print(json.dumps({"sha256": sha(data), "passed": result["passed"],
                      "counts": result["counts"], "cost": result["cost"]}))


if __name__ == "__main__":
    main()
