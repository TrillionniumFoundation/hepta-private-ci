"""Exact local HJB coefficients and a SHA-pinned native HIA bridge experiment.

The direct oracle evaluates drift, diffusion, Hessian and driver without using
the coefficient bridge. Inputs are declared finite-dimensional research models,
not learned critics or natural-media observations. The original 282-case workload
and its output files are not written by this program.
"""

import argparse
import csv
import ctypes
import hashlib
import itertools
import json
import math
import platform
import random
from collections import Counter
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ENTRYPOINT = "ndu_correlated_portfolio_grid16"
NATIVE_SHA256 = "96ffaee5861732d784414c5e00e362b2cc27b2a03645b6dcfb34e39225d9f547"
HIA_SOURCE_SHA256 = "fede8a958175f7a6901877843d399959fbf0e7e8da7318a13ed4e95e5d7ec4dc"
SEED = 20261226
GRID = 16
ZERO = Fraction(0)


def json_value(value):
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, dict):
        return {key: json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]
    return value


def write_json(path, value):
    path.write_text(json.dumps(json_value(value), ensure_ascii=False, indent=2) + "\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dot(left, right):
    return sum((a * b for a, b in zip(left, right, strict=True)), ZERO)


def matvec(matrix, vector):
    return [dot(row, vector) for row in matrix]


def gram(matrix):
    return [[dot(left, right) for right in matrix] for left in matrix]


def determinant(matrix):
    """Exact small-matrix elimination; used only to label critic concavity."""
    work = [list(row) for row in matrix]
    result = Fraction(1)
    for col in range(len(work)):
        pivot = next((i for i in range(col, len(work)) if work[i][col]), None)
        if pivot is None:
            return ZERO
        if pivot != col:
            work[pivot], work[col] = work[col], work[pivot]
            result = -result
        value = work[col][col]
        result *= value
        for row in range(col + 1, len(work)):
            factor = work[row][col] / value
            for j in range(col + 1, len(work)):
                work[row][j] -= factor * work[col][j]
    return result


def symmetric_psd(matrix):
    n = len(matrix)
    if any(matrix[i][j] != matrix[j][i] for i in range(n) for j in range(n)):
        return False
    # For these tiny matrices, checking every principal minor is affordable.
    for size in range(1, n + 1):
        for index in itertools.combinations(range(n), size):
            if determinant([[matrix[i][j] for j in index] for i in index]) < 0:
                return False
    return True


def make_case(case_id, state, q, linear, eta, baseline_drift, drifts,
              brownian, rewards, *, base_reward=0, value_offset=0,
              family="structured", expected_admission="admitted"):
    return {
        "case_id": case_id,
        "family": family,
        "expected_admission": expected_admission,
        "state": state,
        "critic": {"offset": value_offset, "linear": linear, "Q": q},
        "eta": eta,
        "baseline_drift": baseline_drift,
        "process_drifts": drifts,
        "shared_brownian_matrices": brownian,
        "base_reward": base_reward,
        "process_rewards": rewards,
    }


def make_inputs():
    cases = []
    # In this family p=-x, b_0(process)=-1, Q=1 and eta=0, so the
    # interior optimum is a_0=x. Coefficients are derived from state/drift.
    for j in range(GRID + 1):
        cases.append(make_case(
            f"state_sweep_{j:02d}", [Fraction(j, GRID)], [[1]], [0], 0,
            [Fraction(1, 3)], [[-1], [0]], [[[1]], [[0]]], [0, 0],
            base_reward=Fraction(2, 5), family="state_sweep"))
    for j in (0, 7, 8, 15):
        cases.append(make_case(
            f"half_grid_tie_{j:02d}", [Fraction(2 * j + 1, 32)], [[1]], [0], 0,
            [0], [[-1], [0]], [[[1]], [[0]]], [0, 0], family="half_grid_tie"))
    cases.extend([
        make_case("shared_noise_cancellation", [0], [[1]], [0], 0, [0],
                  [[0], [0]], [[[1]], [[-1]]], [0, 0]),
        make_case("identical_noise_linear_choice", [1], [[1]], [0], 1, [1],
                  [[1], [-1]], [[[1]], [[1]]], [0, 0]),
        make_case("zero_noise_left", [1], [[1]], [0], 1, [0],
                  [[1], [0]], [[[0]], [[0]]], [0, 0]),
        make_case("zero_noise_right", [1], [[1]], [0], 1, [0],
                  [[-1], [0]], [[[0]], [[0]]], [0, 0]),
        make_case("flat_every_grid_point", [0], [[0]], [0], 1, [1],
                  [[1], [-1]], [[[1]], [[2]]], [0, 0]),
        make_case("driver_risk_without_curvature", [0], [[0]], [2], Fraction(1, 2),
                  [0], [[0], [0]], [[[1]], [[2]]], [0, 3]),
        make_case("two_state_curvature_only", [Fraction(1, 2), Fraction(-1, 2)],
                  [[1, 0], [0, 2]], [1, -1], 0, [1, -1], [[1, 1], [-1, 2]],
                  [[[1, 0], [0, 1]], [[1, 1], [0, -1]]], [Fraction(1, 3), Fraction(-1, 5)]),
        make_case("constant_shift_base", [1, -1], [[1, 0], [0, 1]], [0, 1],
                  Fraction(1, 2), [0, 0], [[1, 0], [0, 1]],
                  [[[1, 0], [0, 1]], [[0, 1], [1, 0]]], [1, 0]),
        make_case("constant_shift_changed", [1, -1], [[1, 0], [0, 1]], [0, 1],
                  Fraction(1, 2), [2, -3], [[1, 0], [0, 1]],
                  [[[1, 0], [0, 1]], [[0, 1], [1, 0]]], [1, 0],
                  base_reward=Fraction(7, 3), value_offset=4),
    ])
    rng = random.Random(SEED)
    for index in range(72):
        n, k = 1 + index % 3, 1 + (index // 3) % 3
        lower = [[Fraction(rng.randint(-1, 1), 2) if j <= i else ZERO
                  for j in range(n)] for i in range(n)]
        state = [Fraction(rng.randint(-2, 2), 2) for _ in range(n)]
        linear = [Fraction(rng.randint(-2, 2), 2) for _ in range(n)]
        baseline = [Fraction(rng.randint(-2, 2), 2) for _ in range(n)]
        drifts = [[Fraction(rng.randint(-4, 4), 2) for _ in range(n)] for _ in range(2)]
        brownian = [[[Fraction(rng.randint(-2, 2), 2) for _ in range(k)]
                     for _ in range(n)] for _ in range(2)]
        rewards = [Fraction(rng.randint(-4, 4), 4) for _ in range(2)]
        cases.append(make_case(
            f"gram_critic_{index:02d}", state, gram(lower), linear,
            (ZERO, Fraction(1, 2), Fraction(1))[index % 3], baseline, drifts,
            brownian, rewards, base_reward=Fraction(rng.randint(-4, 4), 4),
            value_offset=Fraction(rng.randint(-4, 4), 4), family="gram_critic"))
    # Deliberately nonconcave critics are rejected diagnostics, not accepted
    # members of the concave-critic experiment profile.
    cases.extend([
        make_case("reject_negative_diagonal", [0], [[-1]], [0], 0, [0],
                  [[0], [0]], [[[1]], [[0]]], [0, 0], family="negative_control",
                  expected_admission="non_psd_gamma"),
        make_case("reject_negative_determinant", [0, 0], [[1, 0], [0, -1]],
                  [0, 0], 0, [0, 0], [[0, 0], [0, 0]],
                  [[[1], [0]], [[2], [1]]], [0, 0], family="negative_control",
                  expected_admission="non_psd_gamma"),
        make_case("reject_exact_integerization_range", [0], [[1]], [0], 0,
                  [0], [[0], [0]], [[[1]], [[0]]],
                  [Fraction(1, 257), Fraction(1, 263)], family="range_control",
                  expected_admission="abi_range"),
    ])
    return {
        "schema": "hepta.ndu.hjb-hia.inputs.v1",
        "seed": SEED,
        "dynamics": "b(a)=b_base+sum(a_m*b_m); Sigma(a)=sum(a_m*B_m); common Brownian columns",
        "critic": "V(x)=offset+linear^T*x-x^T*Q*x/2",
        "driver": "g_base+sum(a_m*g_m)-eta*norm(Sigma(a)^T*grad(V))^2/2",
        "actions": "a=(j/16,1-j/16), j=0,...,16; smallest j wins exact ties",
        "source_kind": "declared deterministic rational research models; no learned critic or natural media",
        "original_282_protocol_modified": False,
        "cases": cases,
    }


def parse_case(raw):
    def vector(items):
        return [Fraction(item) for item in items]

    def matrix(items):
        return [vector(row) for row in items]

    result = dict(raw)
    result["state"] = vector(raw["state"])
    result["critic"] = {
        "offset": Fraction(raw["critic"]["offset"]),
        "linear": vector(raw["critic"]["linear"]),
        "Q": matrix(raw["critic"]["Q"]),
    }
    for field in ("eta", "base_reward"):
        result[field] = Fraction(raw[field])
    for field in ("baseline_drift", "process_rewards"):
        result[field] = vector(raw[field])
    result["process_drifts"] = matrix(raw["process_drifts"])
    result["shared_brownian_matrices"] = [matrix(m) for m in raw["shared_brownian_matrices"]]
    n = len(result["state"])
    k = len(result["shared_brownian_matrices"][0][0])
    assert 1 <= n <= 3 and 1 <= k <= 3 and result["eta"] >= 0
    assert len(result["critic"]["linear"]) == len(result["baseline_drift"]) == n
    assert len(result["critic"]["Q"]) == n
    assert all(len(row) == n for row in result["critic"]["Q"])
    assert all(result["critic"]["Q"][i][j] == result["critic"]["Q"][j][i]
               for i in range(n) for j in range(n))
    assert len(result["process_drifts"]) == len(result["shared_brownian_matrices"]) == 2
    assert len(result["process_rewards"]) == 2
    assert all(len(row) == n for row in result["process_drifts"])
    assert all(len(m) == n and all(len(row) == k for row in m)
               for m in result["shared_brownian_matrices"])
    return result


def coefficient_bridge(case):
    q, linear, state = case["critic"]["Q"], case["critic"]["linear"], case["state"]
    n = len(state)
    gradient = [linear[i] - dot(q[i], state) for i in range(n)]
    hessian = [[-value for value in row] for row in q]
    effective = [[case["eta"] * gradient[i] * gradient[j] - hessian[i][j]
                  for j in range(n)] for i in range(n)]
    mu = [dot(gradient, drift) + reward
          for drift, reward in zip(case["process_drifts"], case["process_rewards"], strict=True)]
    b = case["shared_brownian_matrices"]
    gamma = [[sum((b[m][i][k] * effective[i][j] * b[l][j][k]
                   for k in range(len(b[0][0])) for i in range(n) for j in range(n)), ZERO)
              for l in range(2)] for m in range(2)]
    assert gamma[0][1] == gamma[1][0]
    h0 = dot(gradient, case["baseline_drift"]) + case["base_reward"]
    det = gamma[0][0] * gamma[1][1] - gamma[0][1] ** 2
    is_psd = gamma[0][0] >= 0 and gamma[1][1] >= 0 and det >= 0
    result = {
        "gradient": gradient,
        "hessian": hessian,
        "A": effective,
        "h0": h0,
        "mu": mu,
        "Gamma": gamma,
        "Gamma_determinant": det,
        "Gamma_psd": is_psd,
        "critic_concave": symmetric_psd(q),
        "positive_common_scale": None,
        "integer_coefficients": None,
        "hia_arguments": None,
    }
    if not is_psd:
        result["admission"] = "non_psd_gamma"
        return result
    rational = [*mu, gamma[0][0], gamma[0][1], gamma[1][1]]
    denominator = math.lcm(*(value.denominator for value in rational))
    integers = [int(value * denominator) for value in rational]
    divisor = math.gcd(*integers) or 1
    scale = Fraction(denominator, divisor)
    integers = [value // divisor for value in integers]
    assert scale > 0 and all(value * scale == number for value, number in zip(rational, integers, strict=True))
    result["positive_common_scale"] = scale
    result["integer_coefficients"] = integers
    limits = [(-32768, 32767), (-32768, 32767), (0, 65535), (-32768, 32767), (0, 65535)]
    range_failures = [{"field": field, "value": number, "minimum": lo, "maximum": hi}
                      for field, number, (lo, hi) in zip(
                          ("mu0", "mu1", "variance0", "covariance", "variance1"), integers, limits, strict=True)
                      if not lo <= number <= hi]
    if range_failures:
        result.update(admission="abi_range", range_failures=range_failures)
        return result
    result.update(admission="admitted", hia_arguments=[*integers, 1])
    return result


def direct_hjb(case, j):
    """Independent direct dynamics evaluation, without A, Gamma or bridge mu."""
    weights = [Fraction(j, GRID), Fraction(GRID - j, GRID)]
    n = len(case["state"])
    k = len(case["shared_brownian_matrices"][0][0])
    q = case["critic"]["Q"]
    gradient = [case["critic"]["linear"][i]
                - sum((q[i][r] * case["state"][r] for r in range(n)), ZERO)
                for i in range(n)]
    drift = [case["baseline_drift"][i]
             + sum((weights[m] * case["process_drifts"][m][i] for m in range(2)), ZERO)
             for i in range(n)]
    diffusion = [[sum((weights[m] * case["shared_brownian_matrices"][m][i][r]
                       for m in range(2)), ZERO) for r in range(k)] for i in range(n)]
    first_order = sum((gradient[i] * drift[i] for i in range(n)), ZERO)
    ito_correction = sum((-q[i][l] * diffusion[i][r] * diffusion[l][r]
                          for i in range(n) for l in range(n) for r in range(k)), ZERO) / 2
    z = [sum((diffusion[i][r] * gradient[i] for i in range(n)), ZERO) for r in range(k)]
    driver = (case["base_reward"] + sum((weights[m] * case["process_rewards"][m] for m in range(2)), ZERO)
              - case["eta"] * sum((value * value for value in z), ZERO) / 2)
    return first_order + ito_correction + driver


def verify_quadratic_derivatives(case, coefficients):
    """Exact centered stencils for this quadratic critic, not a C2 approximation."""
    def value(state):
        return (case["critic"]["offset"] + dot(case["critic"]["linear"], state)
                - sum((state[i] * case["critic"]["Q"][i][j] * state[j]
                       for i in range(len(state)) for j in range(len(state))), ZERO) / 2)

    def shifted(*changes):
        state = list(case["state"])
        for index, delta in changes:
            state[index] += delta
        return value(state)

    n, h = len(case["state"]), Fraction(1, 7)
    comparisons = 0
    for i in range(n):
        derivative = (shifted((i, h)) - shifted((i, -h))) / (2 * h)
        if derivative != coefficients["gradient"][i]:
            raise AssertionError((case["case_id"], i, "gradient"))
        comparisons += 1
        for j in range(n):
            curvature = (shifted((i, h), (j, h)) - shifted((i, h), (j, -h))
                         - shifted((i, -h), (j, h)) + shifted((i, -h), (j, -h))) / (4 * h * h)
            if curvature != coefficients["hessian"][i][j]:
                raise AssertionError((case["case_id"], i, j, "hessian"))
            comparisons += 1
    return comparisons


def coefficient_hamiltonian(coefficients, j):
    weights = [Fraction(j, GRID), Fraction(GRID - j, GRID)]
    return (coefficients["h0"] + dot(coefficients["mu"], weights)
            - sum((weights[m] * coefficients["Gamma"][m][n] * weights[n]
                   for m in range(2) for n in range(2)), ZERO) / 2)


def integer_kernel_score(arguments, j):
    mu0, mu1, v0, covariance, v1, gamma = arguments
    a, b = Fraction(j, GRID), Fraction(GRID - j, GRID)
    return a * mu0 + b * mu1 - Fraction(gamma, 2) * (a * a * v0 + 2 * a * b * covariance + b * b * v1)


def run(inputs_path, artifact):
    frozen_names = ["workload.json", "objective.json", "cost_policy.json", "selector.hia", "selector_closed.hia"]
    before = {name: digest(ROOT / name) for name in frozen_names}
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("This retained native artifact requires Linux x86_64")
    if digest(artifact) != NATIVE_SHA256 or digest(ROOT / "selector_closed.hia") != HIA_SOURCE_SHA256:
        raise ValueError("Native artifact or HIA source SHA does not match the frozen closed kernel")
    document = json.loads(inputs_path.read_text())
    if document != json_value(make_inputs()):
        raise ValueError("Inputs differ from the separately frozen coefficient-bridge generator")
    library = ctypes.CDLL(str(artifact.resolve()))
    native = getattr(library, ENTRYPOINT)
    native.argtypes = [ctypes.c_int16, ctypes.c_int16, ctypes.c_uint16,
                      ctypes.c_int16, ctypes.c_uint16, ctypes.c_uint16]
    native.restype = ctypes.c_uint8
    coefficients, native_records, grid_rows = [], [], []
    counts, argmax_histogram = Counter(), Counter()
    derivative_comparisons = 0
    for raw in document["cases"]:
        case = parse_case(raw)
        coefficient = coefficient_bridge(case)
        derivative_comparisons += verify_quadratic_derivatives(case, coefficient)
        if coefficient["admission"] != case["expected_admission"]:
            raise AssertionError((case["case_id"], coefficient["admission"], case["expected_admission"]))
        counts[coefficient["admission"]] += 1
        direct_values = [direct_hjb(case, j) for j in range(GRID + 1)]
        expected = max(range(GRID + 1), key=direct_values.__getitem__)
        maximizers = [j for j, value in enumerate(direct_values) if value == direct_values[expected]]
        for j, value in enumerate(direct_values):
            expanded = coefficient_hamiltonian(coefficient, j)
            if value != expanded:
                raise AssertionError((case["case_id"], j, value, expanded))
            native_score = None
            if coefficient["hia_arguments"] is not None:
                native_score = integer_kernel_score(coefficient["hia_arguments"], j)
                if native_score / coefficient["positive_common_scale"] + coefficient["h0"] != value:
                    raise AssertionError((case["case_id"], j, "integer scaling"))
            grid_rows.append([case["case_id"], j, str(value), str(expanded),
                              "" if native_score is None else str(native_score), "true"])
        record = {"case_id": case["case_id"], "admission": coefficient["admission"],
                  "direct_hjb_argmax": expected, "direct_hjb_all_maximizers": maximizers,
                  "hia_arguments": coefficient["hia_arguments"], "native_called": False,
                  "native_result": None, "actual_matches_direct_hjb_oracle": None}
        if coefficient["admission"] == "admitted":
            assert coefficient["critic_concave"], "Accepted experiment profile requires a concave critic"
            actual = native(*coefficient["hia_arguments"])
            record.update(native_called=True, native_result=actual,
                          actual_matches_direct_hjb_oracle=actual == expected)
            if actual != expected:
                raise AssertionError((case["case_id"], actual, expected))
            argmax_histogram[actual] += 1
        native_records.append(record)
        coefficients.append({"case_id": case["case_id"], **coefficient})
    # A state-independent term may shift every HJB value without changing the action.
    pair = {record["case_id"]: record for record in native_records}
    assert pair["constant_shift_base"]["native_result"] == pair["constant_shift_changed"]["native_result"]
    evidence = ROOT / "evidence"
    coefficients_path = evidence / "coefficient_bridge_coefficients.json"
    native_path = evidence / "coefficient_bridge_native.json"
    grid_path = evidence / "coefficient_bridge_grid.csv"
    write_json(coefficients_path, {"schema": "hepta.ndu.hjb-hia.coefficients.v1", "cases": coefficients})
    write_json(native_path, {
        "schema": "hepta.ndu.hjb-hia.native-observations.v1",
        "native_artifact_sha256": NATIVE_SHA256,
        "hia_source_sha256": HIA_SOURCE_SHA256,
        "entrypoint": ENTRYPOINT,
        "execution_kind": "actual ctypes invocation of the retained HIA-direct ELF",
        "execution_scope": "separate ephemeral Linux x86_64 workspace",
        "system": platform.system(), "machine": platform.machine(),
        "timing_claimed": False, "runtime_adoption_claimed": False,
        "records": native_records,
    })
    with grid_path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "j", "direct_hjb", "coefficient_hamiltonian",
                         "scaled_integer_kernel_score_without_h0", "exact_identity_match"])
        writer.writerows(grid_rows)
    after = {name: digest(ROOT / name) for name in frozen_names}
    assert before == after
    summary = {
        "schema": "hepta.ndu.hjb-hia.summary.v1",
        "cases": len(coefficients), "grid_points_per_case": GRID + 1,
        "exact_hjb_identity_comparisons": len(grid_rows),
        "exact_quadratic_derivative_stencil_comparisons": derivative_comparisons,
        "admission_counts": dict(counts),
        "native_calls": counts["admitted"],
        "native_matches_independent_direct_hjb_oracle": counts["admitted"],
        "admitted_scaled_grid_comparisons": counts["admitted"] * (GRID + 1),
        "admitted_concave_critics": sum(c["critic_concave"] and c["admission"] == "admitted" for c in coefficients),
        "all_17_selected_indices_covered": set(argmax_histogram) == set(range(GRID + 1)),
        "native_argmax_histogram": dict(sorted(argmax_histogram.items())),
        "admitted_exact_tie_cases": sum(r["native_called"] and len(r["direct_hjb_all_maximizers"]) > 1 for r in native_records),
        "admitted_negative_cross_curvature_cases": sum(c["admission"] == "admitted" and c["Gamma"][0][1] < 0 for c in coefficients),
        "admitted_positive_eta_cases": sum(Fraction(raw["eta"]) > 0 and raw["expected_admission"] == "admitted" for raw in document["cases"]),
        "rejected_before_native_call": [r["case_id"] for r in native_records if not r["native_called"]],
        "psd_projection_or_rounding_used": False,
        "new_dataset_separate_from_original_282_protocol": True,
        "original_frozen_files_unchanged_during_run": before == after,
        "original_frozen_file_sha256": before,
        "native_artifact_sha256": NATIVE_SHA256,
        "hia_source_sha256": HIA_SOURCE_SHA256,
        "artifact_sha256": {
            inputs_path.name: digest(inputs_path),
            Path(__file__).name: digest(Path(__file__)),
            coefficients_path.name: digest(coefficients_path),
            native_path.name: digest(native_path),
            grid_path.name: digest(grid_path),
        },
        "claims": {"local_coefficient_source_instance_closed": True,
                   "learned_critic": False, "natural_media": False,
                   "global_stochastic_control_optimality": False,
                   "continuous_action_optimality": False, "performance_improvement": False},
    }
    write_json(evidence / "coefficient_bridge_summary.json", summary)
    print(json.dumps(json_value(summary), ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-inputs", action="store_true")
    parser.add_argument("--inputs", type=Path, default=ROOT / "coefficient_bridge_inputs.json")
    parser.add_argument("--artifact", type=Path)
    args = parser.parse_args()
    if args.write_inputs:
        write_json(args.inputs, make_inputs())
        print(json.dumps({"input_file": args.inputs.name, "sha256": digest(args.inputs),
                          "cases": len(make_inputs()["cases"])}))
        return
    if args.artifact is None:
        parser.error("--artifact is required for the actual native experiment")
    run(args.inputs, args.artifact)


if __name__ == "__main__":
    main()
