"""Can any one finite readout satisfy both historical parameter gates?

Use previously published exact rational optima only; do not refit.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import sys


def dyadic(hex_text):
    return F.from_float(struct.unpack(">d", bytes.fromhex(hex_text))[0])


def main(root):
    pins, actual, optima = {}, [], []
    for side, name, candidate in (("BASELINE", "FLOAT64_CASES", "baseline_propose"),
                                  ("PARTITION", "FLOAT64_PARTITION_CASES", "merged_normal_solve")):
        def load(label):
            filename = label + ".json"
            raw = (root / filename).read_bytes()
            pins[filename] = hashlib.sha256(raw).hexdigest()
            return json.loads(raw)
        rows = load(name)
        result = load("EXACT_" + side + "_RESULT")
        if not (result["passed"] and result["input_sha256"] == pins[name + ".json"] and
                rows["ridge_bits_hex"] == "3f847ae147ae147b" and rows["feature_names"][3] == "risk"):
            raise ValueError("wrong review or contract")
        actual.append(dyadic(rows["proposals"][candidate]["weights_bits_hex"][0][3]))
        x = result["optimum_parameters"][3][0]
        optima.append(F(int(x["numerator_hex"], 16), int(x["denominator_hex"], 16)))
    ridge = dyadic("3f847ae147ae147b")
    u = F(1, 1 << 53)
    native_t = F.from_float(1e-10)
    eps = native_t * (1 + u)**2 / (1 - u)
    rho = eps / (1 - eps)
    def result(a, b):
        gap = abs(a - b)
        total = 2 + abs(a) + abs(b)
        necessary_eps = gap / (total + gap)
        slack = gap - rho * total
        if not (necessary_eps > eps and slack > 0):
            raise ValueError("inconclusive")
        return {"necessary_relaxed_real_epsilon": str(necessary_eps),
                "necessary_relaxed_real_epsilon_approx": float(necessary_eps),
                "separation_margin": str(slack), "separation_margin_approx": float(slack),
                "no_common_parameter": True}
    lower_distance = abs(actual[0] - optima[1]) - rho * (1 + abs(actual[0]))
    if lower_distance <= 0:
        raise ValueError("inconclusive loss floor")
    floor = ridge * lower_distance**2
    print(json.dumps({"schema": "hepta.hcsn-parameter-gate-separation.v1",
                      "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      "input_sha256": pins, "source": "risk coordinate, zero-based 3",
                      "unit_roundoff": str(u), "threshold": str(native_t), "relaxed_real_epsilon": str(eps),
                      "raw_v2_pair": result(*actual), "exact_optimum_pair": result(*optima),
                      "raw_baseline_vs_exact_singleton": result(actual[0], optima[1]),
                      "singleton_sum_excess_floor_if_pass_raw_batch2": str(floor),
                      "singleton_sum_excess_floor_if_pass_raw_batch2_approx": float(floor),
                      "model_calls": 0, "solver_calls": 0,
                      "scope": "historical v2 rows only; conditional on original finite IEEE binary64 comparisons"},
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
