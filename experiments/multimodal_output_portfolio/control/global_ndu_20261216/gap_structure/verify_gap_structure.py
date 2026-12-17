"""Exact algebra for fixed-gap pullbacks and optional stochastic termination.

The imported dependency is the frozen standard-library envelope oracle, not a
reset sampler or density. Synthetic score rows only check algebraic identities.
"""
import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from math import floor
from pathlib import Path
import platform
import time


ENVELOPE_SHA = "745331146aa40be333d78ece212ffe2dd71e9f79930bc3979984a842d9827286"
GAPS = tuple(F(1, 10**k) for k in (1, 2, 4, 8, 20)) + (F(1, 2), F(1), F(2), F(10), F(1000))
DELTA = F(1, 2)


def encoded(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator),
                "decimal_display_only": float(value)}
    if isinstance(value, dict):
        return {str(k): encoded(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encoded(v) for v in value]
    return value


def load_envelope(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ENVELOPE_SHA:
        raise ValueError("frozen envelope source mismatch")
    spec = importlib.util.spec_from_file_location("_gap_structure_envelope", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def envelopes(module):
    rows, _, old = module.build_envelopes()
    q0, b0, tmax = F(63, 250), F(4, 5), F(9, 10)
    rows["v"][0] = [4*tmax/q0+1/b0, 4/q0]
    # Historical b row already used 2/b_min in this particular reference box.
    assert rows["b"][0][0] == 4*tmax*tmax/(b0*q0)+2*tmax/q0+2/b0
    components = {name: module.add(*(module.scale(module.multiply(x, y), module.MOMENTS[i+j])
                                    for i, x in enumerate(row) for j, y in enumerate(row)))
                  for name, row in rows.items()}
    base = module.add([F(5, 2)], *components.values())
    regular = module.add(base, [2/q0])
    physical_regular = module.add(base, [12/q0])
    k = tmax+F(4, 5)*F(4, 5)
    singular = 8*k/q0
    assert singular == F(3080, 63)
    assert module.evaluate(old, F(3, 10)) == F(136216256131, 777924)
    assert all(c >= 0 for c in regular) and len(regular) == 5
    p2_constant = singular/(2*DELTA)+8/DELTA**2
    p3_constant = 8*singular/(15*DELTA)+F(15, 2)/DELTA**2
    assert p2_constant == F(5096, 63) and p3_constant == F(15526, 189)
    assert module.add(regular, [10/q0]) == physical_regular
    return {"q_min": q0, "K": k, "C_singular": singular,
            "B_regular_vector_coefficients": regular,
            "B_physical_trace_regular_coefficients": physical_regular,
            "p2_extra_trace_constant": p2_constant, "p3_extra_trace_constant": p3_constant,
            "p2_joint_trace_polynomial": module.add(physical_regular, [p2_constant]),
            "p3_joint_trace_polynomial": module.add(physical_regular, [p3_constant]),
            "initial_softplus_scale_one_gap_term_coefficient": 4*(1+k)/q0}


def gate(g, p):
    denominator = DELTA**p+g**p
    probability = g**p/denominator
    derivative = p*DELTA**p*g**(p-1)/denominator**2
    fisher = derivative**2/(probability*(1-probability))
    explicit = p*p*DELTA**p*g**(p-2)/denominator**2
    assert fisher == explicit
    return probability, derivative, fisher


def gate_bounds():
    rows = []
    for p in (1, 2, 3, 4):
        for g in GAPS:
            probability, derivative, fisher = gate(g, p)
            if p == 2:
                assert probability/g <= 1/(2*DELTA) and fisher <= 4/DELTA**2
            if p == 3:
                assert probability/g <= F(8, 15)/DELTA and fisher <= F(15, 4)/DELTA**2
                x = g/DELTA
                assert 8*x**3-15*x*x+8 == (x-F(5, 4))**2*(8*x+5)+F(3, 16)
            rows.append({"p": p, "gap": g, "continue_probability": probability,
                         "gap_derivative": derivative, "gate_fisher": fisher,
                         "weighted_inverse_gap": probability/g})
    assert F(3, 5)**3 >= F(1, 5)
    assert gate(F(1, 10**20), 1)[2] > F(10**19)
    return {"cases": rows, "p3_cube_root_upper_identity": F(3, 5)**3-F(1, 5),
            "p1_gate_fisher_not_uniformly_bounded": True}


def joint_score_identity():
    rows = []
    for p in (2, 3):
        for g in GAPS:
            probability, derivative, fisher = gate(g, p)
            stop, continuation = -derivative/(1-probability), derivative/probability
            mean_gate = (1-probability)*stop+probability*continuation
            gate_variance = (1-probability)*stop**2+probability*continuation**2
            # A finite mean-zero conditional-score proxy, not the reset law.
            atoms = ((F(-2), F(1, 3)), (F(1), F(2, 3)))
            cross = sum(probability*weight*continuation*score for score, weight in atoms)
            joint = (1-probability)*stop**2+sum(
                probability*weight*(continuation+score)**2 for score, weight in atoms)
            assert mean_gate == cross == 0 and gate_variance == fisher
            assert joint == fisher+2*probability
            rows.append({"p": p, "gap": g, "gate_score_mean": mean_gate,
                         "gate_reset_cross_term": cross, "joint_second_moment": joint,
                         "sum_of_component_second_moments": fisher+2*probability})
    return {"scope": "three-atom algebraic proxy for a mean-zero conditional score", "cases": rows}


def fixed_barrier_pullback():
    barrier = (F(2), F(-1), F(3))
    jacobian = (barrier, (F(1), F(0), F(0)), (F(0), F(1), F(0)), barrier, (F(0), F(0), F(1)))
    rows = []
    for g in GAPS:
        normal, image = F(3, 10), F(3, 4)/g
        score = (normal-image, F(1, 5), F(-7, 10), -normal+image, F(2, 5))
        result = tuple(sum(jacobian[i][j]*score[i] for i in range(5)) for j in range(3))
        gap_jacobian = tuple(jacobian[3][j]-jacobian[0][j] for j in range(3))
        assert gap_jacobian == (0, 0, 0) and result == (F(1, 5), F(-7, 10), F(2, 5))
        rows.append({"gap": g, "gap_jacobian": gap_jacobian, "pulled_back_score": result,
                     "physical_score_squared_norm": sum(x*x for x in score)})
    return {"scope": "symbolic N=0 score cancellation, not empirical Fisher", "cases": rows}


def softplus_bound():
    rows = []
    for sigmoid in (F(1, 10**12), F(1, 100), F(1, 10), F(1, 2), F(9, 10), 1-F(1, 10**12)):
        # x=-log(1-sigmoid) >= sum_{j=1}^8 sigmoid^j/j >= sigmoid.
        lower = sum((sigmoid**j/F(j) for j in range(1, 9)), F(0))
        for scale in (F(1, 10), F(1), F(10)):
            ratio_upper = scale*sigmoid*sigmoid/lower
            assert lower >= sigmoid and ratio_upper <= scale
            rows.append({"sigmoid": sigmoid, "scale": scale, "softplus_lower_bound": lower,
                         "Jg_squared_over_gap_per_Jh_squared_upper": ratio_upper, "global_upper": scale})
    return rows


def zero_gap_dqm():
    rows = []
    for g in GAPS:
        if g > DELTA:
            continue
        for p in (2, 3):
            probability, _, _ = gate(g, p)
            lower, upper = probability/(g*g), 2*probability/(g*g)
            if p == 2:
                assert lower >= 1/(2*DELTA**2)
            else:
                assert upper <= 2*g/DELTA**3
            rows.append({"p": p, "gap": g, "Hellinger_squared_over_gap_squared_lower": lower,
                         "Hellinger_squared_over_gap_squared_upper": upper})
    return {"identity": "H^2=2*(1-sqrt(1-q))=2*q/(1+sqrt(1-q)); q<=H^2<=2q",
            "p2_nonzero_limit": 1/DELTA**2, "p3_upper_slope": 2/DELTA**3, "cases": rows}


def floating_coordinate_witness():
    g = F(1, 10**20)
    exact_count = 1+((F(1)-g)//F(1))
    naive_count = 1+floor((1.-float(g))/1.)
    physical_voltage = 1.-float(g)
    naive_gap = 1.+float(g)-1.
    reordered_gap = (1.-1.)+float(g)
    assert exact_count == 1 and naive_count == 2 and physical_voltage == 1.
    assert naive_gap == 0. and reordered_gap > 0.
    return {"gap": g, "barrier": F(1), "sup_increment": F(1), "terminal_increment": F(1),
            "exact_count": exact_count, "naive_F64_count": naive_count,
            "F64_initial_voltage_equals_barrier": True, "naive_F64_gap": naive_gap,
            "reordered_F64_gap": reordered_gap,
            "scope": "deterministic arithmetic failure witness; no production sampler executed"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--envelope-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    module = load_envelope(args.envelope_source)
    result = {"schema": "hepta-gap-structure-and-stochastic-stop-rational-oracle-v1", "complete": True,
              "groups_passed": 7, "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "envelope_source_sha256": ENVELOPE_SHA, "python_version": platform.python_version(),
              "regular_envelope": envelopes(module), "gate_bounds": gate_bounds(),
              "joint_gate_score_identity": joint_score_identity(), "fixed_barrier_pullback": fixed_barrier_pullback(),
              "softplus_initial_gap": softplus_bound(), "boundary_DQM": zero_gap_dqm(),
              "small_gap_F64_failure": floating_coordinate_witness(),
              "scope": "exact rational identities, bounds and arithmetic witnesses; no stochastic or model execution",
              "ledger": {"random_draws": 0, "reset_density_calls": 0, "reset_score_calls": 0,
                         "model_forward_calls": 0, "training_updates": 0, "scientific_trials": 0},
              "elapsed_seconds_before_output_write": time.perf_counter()-started}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(encoded(result), indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"complete": True, "groups_passed": 7, "source_sha256": result["source_sha256"],
                      "output_bytes": args.output.stat().st_size, "elapsed_seconds": time.perf_counter()-started}))


if __name__ == "__main__":
    main()
