"""Independent rational review of the two event-stem numerical profiles.

Reconstructed after ephemeral workspace loss. No model is evaluated and no
experimental acceptance threshold is changed by this script.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math

STATIONS = ("normalized", "drive", "time", "gate_pre", "dt", "call", "put",
            "hit", "db", "g", "rb", "da", "ra", "b", "ready", "boundary",
            "gate", "mix", "out_linear", "output")


def exact_budget(lipschitz, local):
    q = F(1, 2**40)
    previous = [q/2, q/2]
    result = []
    for _ in range(16):
        ex, layers = 51*q, []
        for layer in range(2):
            if lipschitz == 80:
                assert ex < F(1, 1000)
            en = lipschitz*ex+local*q
            ed, et = F(21, 10)*en+321*q, F(11, 10)*en+321*q
            edt = F(19, 20)*(et/4+2308*q)+3*q
            ec = 6*(ed+q)+200000*q
            ep, eh = 3*(ed+q)+140000*q, ed+30001*q
            eeq = 2*eh+3*q
            es = (3*ec+9*ep+4*(eeq+eh))/16+16*q
            edb, eda = F(3, 4)*edt+2305*q, F(3, 2)*edt+eh+2305*q
            ephi = F(3, 4)*edt+eh+130*q
            ei = 2*(edt+edb+ephi)+8*q
            eg = eh/4+ei/5+10*q
            erb, era = es+edb+eg+eeq/4+10*q, eda+eeq+4*q
            eb = F(49, 50)*previous[layer]+edb+eg+erb+4*q
            er = F(49, 50)*previous[layer]+eda+era+3*q
            previous[layer] = max(eb, er)
            eboundary, egate = 6*eb+q, et/4+2308*q
            emix = eboundary+4*egate+2*q
            eout = F(9, 1000)*emix+193*q
            ex += F(177, 250)*eout+2*q
            values = (en, ed, et, et, edt, ec, ep, eh, edb, eg, erb, eda,
                      era, eb, er, eboundary, egate, emix, eout, ex)
            layers.append(dict(zip(STATIONS, values)))
        result.append({"layers": layers, "hidden": ex, "heads": 7*ex+270*q})
    return result


def upward(value):
    units = -(-value.numerator*2**40//value.denominator)
    rounded = F(units, 2**40)
    assert rounded >= value
    return {"exact": str(value), "upward_q40_units": units,
            "upward_bound": float(rounded)}


def scalar_checks():
    q = F(1, 2**40)
    a, u, w = F(469, 2474), F(2944, 11133), F(640, 3711)
    assert 2*a+3*u-w == 1 and 12*u >= 7*w
    call = (3*a+6*u)/2+F(4, 27)*(a+4*u)+2*w
    contraction = max(F(40, 41), F(323, 332))
    assert call < 6 and contraction < F(122, 125) < F(49, 50)
    reduced_exp = q+F(1, math.factorial(17))+F(17, 2)*q+16*q
    assert reduced_exp < 26*q
    assert 64*reduced_exp+63*q < 2304*q
    assert F(4, 3)*F(3, 4)**17/F(math.factorial(18))+6*q < 128*q
    assert F(2, 3) < F(3, 4)
    rms_min = F(31, 250)
    sqrt_error = max(F(5, 2)/(2*rms_min)+1, F(3, 2)/(2*rms_min))*q
    assert sqrt_error < 14*q
    v1_local = 8*14/rms_min+1
    assert v1_local < 905 < 1024 and 9/rms_min < 80

    epsilon = F(1e-6)
    assert (epsilon*2**80).denominator == 1
    mu, s = F(7, 2), F(4, 7)
    assert 2*mu*(1-s) == 1+mu*s
    max_squared = (1+mu*s)**2*(1-s)
    assert max_squared == F(27, 7)
    assert max_squared < F(1964**2)*epsilon
    lower_root = F(999999999, 10**12)
    assert lower_root**2 < epsilon
    v2_local = 8/(lower_root-q)+1
    assert v2_local < 8192

    base, half, dimension, maximum_x = 2**60, 2**30, 64, 16*2**40
    hi, lo = maximum_x//half, half-1
    cross = 2*hi*lo
    low = lo**2+(half-1)*half
    high = hi**2+cross//half+low//base
    scaled_high = dimension*high+(base-1)//(base//dimension)
    scaled_low = dimension*(base//dimension-1)
    accumulated = dimension*(8*2**40)**2+dimension*int(epsilon*2**80)
    assert all(v < 2**63 for v in (
        cross, low, high, scaled_high, scaled_low,
        accumulated//base, 2*(base-1), 2*maximum_x+1,
    ))
    assert accumulated < min(base**2, dimension*maximum_x**2)
    return {
        "call_lipschitz_rational": str(call),
        "state_contraction_rational": str(contraction),
        "v1_normalization_local_bound_q_units": str(v1_local),
        "epsilon_binary64_exact": str(epsilon),
        "epsilon_q80_exact": str(int(epsilon*2**80)),
        "rms_jacobian_supremum_squared": str(F(27, 7)/epsilon),
        "rms_jacobian_rational_outer_bound": 1964,
        "v2_normalization_local_bound_q_units": str(v2_local),
        "v2_normalization_local_bound_q_units_float": float(v2_local),
        "wide_square_cross_integer_upper": cross,
        "wide_square_low_integer_upper": str(low),
        "accumulation_integer_upper": str(accumulated),
        "all_checked_integer_intermediates_fit_i64": True,
    }


def compare_snapshot(snapshot_path, profile_name, exact):
    snapshot = json.loads(snapshot_path.read_text())
    source = snapshot["profile.py"]
    namespace = {}
    exec(compile(source, str(snapshot_path)+":profile.py", "exec"), namespace)
    assert namespace["PROFILE"] == profile_name
    reported = namespace["error_budget"](16)
    errors = []
    for row, expected in zip(reported, exact):
        for layer in range(2):
            errors.extend(F(row["layers"][layer][name])-expected["layers"][layer][name]
                          for name in STATIONS)
        errors.extend((F(row["hidden"])-expected["hidden"],
                       F(row["heads"])-expected["heads"]))
    assert len(errors) == 672
    return {
        "source_profile_sha256": hashlib.sha256(source.encode()).hexdigest(),
        "rational_recurrence_comparisons": len(errors),
        "floating_recurrence_underestimates_exact_entries": sum(x < 0 for x in errors),
        "floating_recurrence_max_abs_roundoff_q_units": float(max(map(abs, errors))*2**40),
    }


def verify(evidence):
    scalar = scalar_checks()
    v1, v2 = exact_budget(80, 1024), exact_budget(9001, 8192)
    tighter = exact_budget(1964, 8192)
    assert all(a["heads"] < b["heads"] for a, b in zip(tighter, v2))
    return {
        "schema": "hepta.event-stem.independent-mathematical-review.r3.1",
        "exact_large_integer_encoding": "decimal strings",
        "scalar_checks": scalar,
        "v1_frozen_comparison": compare_snapshot(
            evidence/"V1_SOURCE_SNAPSHOT.json", "hcsn-event-smoke-q40-v1", v1),
        "v2_frozen_comparison": compare_snapshot(
            evidence/"V2_SOURCE_SNAPSHOT.json", "hcsn-event-smoke-q40-wide-rms-v2", v2),
        "v1_final_head_bound": upward(v1[-1]["heads"]),
        "v2_frozen_final_head_bound": upward(v2[-1]["heads"]),
        "v2_sharper_final_head_bound": upward(tighter[-1]["heads"]),
        "v2_bound_improvement_factor": float(v2[-1]["heads"]/tighter[-1]["heads"]),
        "all_mathematical_checks_passed": True,
        "model_evaluations": 0,
        "model_outputs_examined": 0,
        "qualification_thresholds_modified": False,
        "scope": "Conditional numerical profile bounds; no task-quality or RSI inference.",
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = verify(args.evidence)
    args.output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2))
