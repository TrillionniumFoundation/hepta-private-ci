"""Fixed constructed budget-two risk/H qualification; not a model run.

All four point inverses use the original SOURCE_TARGET profile.
The outer owner must enforce physical limits and retain complete raw streams.
"""
from fractions import Fraction as Q
from math import isqrt
from strict_h import HProfile, SOURCE_TARGET, inverse_interval

BETA = Q(3602879701896397, 36028797018963968)
A = Q(2296835809958953, 2251799813685248)
B = Q(5764607523034235, 1152921504606846976)
RATE = Q(-1, 64)
RADICAL_BITS, POINT_BITS, VALUE_BITS = 128, 82, 80
PAYOFFS = (Q(-1), Q(-3, 4), Q(-3, 4), Q(-1, 4))
MENU = (
    ("STAR", Q(1, 2), (81, 63, 63, 49), 256,
     Q(-751, 1024), Q(2479, 4096), Q(70623, 1048576), 1119199, 1024),
    ("EDGE", Q(0), (1, 0, 7, 0), 8,
     Q(-25, 32), Q(79, 128), Q(7, 1024), 1031, 32),
)
ORDER = ("STAR_LO", "STAR_HI", "EDGE_LO", "EDGE_HI")


class AnalyticQualificationFailure(ValueError):
    pass


def require(value, message):
    if not value:
        raise AnalyticQualificationFailure(message)


def run_fixed_analytic_budget2(journal):
    """Return strict STAR/EDGE bands and retain completed arithmetic prefixes."""
    require(type(journal) is dict and not journal, "fresh retained journal")
    journal.update(status="STARTED", first_error=None, risks=[], inverses=[],
                   isqrt_started=0, isqrt_completed=0, inverse_started=0,
                   inverse_returned=0, inverse_verified=0, model_calls=0,
                   Torch_calls=0, training_calls=0, provider_calls=0,
                   original_experiment_replayed=False)
    try:
        profile = HProfile.fixed(SOURCE_TARGET)
        profile.validate()
        require(profile.a == A and profile.b == B, "exact original source coefficients")
        require(profile.slope_low == A-B > 1, "original positive lower slope")
        journal["target"] = {
            "strict_H_target": SOURCE_TARGET, "A": A, "B": B, "beta": BETA,
            "delta": Q(1), "tick_rate": RATE, "root_domain": (Q(-4), Q(0)),
            "radical_bits": RADICAL_BITS, "point_bits": POINT_BITS,
            "value_bits": VALUE_BITS,
            "semantic_scope": "CONSTRUCTED_FIXED_CONTINUATION_GATE_ALLOCATION",
            "same_event_cost_in_payoffs": True, "actual_MAC_tariff_added": False,
        }
        rhs_by_id, a = {}, Q(7, 8)
        for ident, x, nums, den, emu, em2, evar, n, d in MENU:
            row = {"id": ident, "status": "STARTED", "x": x}
            journal["risks"].append(row)
            t = x*(1-x)
            probabilities = (1-a+a*a*t, a*x-a*a*t,
                             a*(1-x)-a*a*t, a*a*t)
            require(probabilities == tuple(Q(k, den) for k in nums),
                    "predeclared complete four-mask law")
            require(sum(probabilities) == 1 and min(probabilities) >= 0,
                    "normalized nonnegative complete law")
            mean = sum(p*y for p, y in zip(probabilities, PAYOFFS))
            second = sum(p*y*y for p, y in zip(probabilities, PAYOFFS))
            variance = second-mean*mean
            row.update(probabilities=probabilities, payoffs=PAYOFFS,
                       mean=mean, second_moment=second, variance=variance)
            require((mean, second, variance) == (emu, em2, evar),
                    "predeclared exact moments")
            require(1+variance == Q(n, d*d), "same risk radical")
            integer = n << (2*RADICAL_BITS)
            row.update(radical_n=n, radical_d=d, integer_radicand=integer)
            require(integer.bit_length() <= 277, "fixed radical input cap")
            journal["isqrt_started"] += 1
            k = isqrt(integer)
            journal["isqrt_completed"] += 1
            row["integer_sqrt"] = k
            require(k*k <= integer < (k+1)*(k+1), "strict integer square enclosure")
            denominator = d << RADICAL_BITS
            psi = (Q(k, denominator), Q(k+1, denominator))
            lo = mean+RATE-BETA*(psi[1]-1)
            hi = mean+RATE-BETA*(psi[0]-1)
            require(Q(-2) <= lo <= hi <= 0, "fixed RHS domain")
            require(max(abs(v.numerator).bit_length() for v in (lo, hi)) <= 194
                    and max(v.denominator.bit_length() for v in (lo, hi)) <= 194,
                    "fixed external RHS cap")
            row.update(status="RISK_ENCLOSED", sqrt_band=psi, rhs_band=(lo, hi))
            rhs_by_id[ident+"_LO"], rhs_by_id[ident+"_HI"] = lo, hi
        require(journal["isqrt_started"] == journal["isqrt_completed"] == 2,
                "exactly two distinct radicals")
        bands = {}
        for ident in ORDER:
            rhs, inverse_journal = rhs_by_id[ident], {}
            row = {"id": ident, "rhs": rhs, "status": "STARTED",
                   "journal": inverse_journal}
            journal["inverses"].append(row)
            journal["inverse_started"] += 1
            result = inverse_interval(rhs, rhs, SOURCE_TARGET, POINT_BITS,
                                      journal=inverse_journal)
            journal["inverse_returned"] += 1
            row.update(status="RETURNED", result=result)
            require(result["status"] == "ENCLOSED" and result["target"] == SOURCE_TARGET
                    and result["rhs"] == (rhs, rhs), "same strict point inverse")
            lo, hi = result["bracket"]
            require(Q(-4) <= lo <= hi <= 0
                    and hi-lo == result["width"] <= Q(1, 1 << POINT_BITS),
                    "strict point width and domain")
            bands[ident], row["status"] = (lo, hi), "VERIFIED"
            journal["inverse_verified"] += 1
        combined = {}
        for ident in ("STAR", "EDGE"):
            lo, hi = bands[ident+"_LO"][0], bands[ident+"_HI"][1]
            require(lo <= hi and hi-lo <= Q(1, 1 << VALUE_BITS),
                    "strict combined value width")
            combined[ident] = {"band": (lo, hi), "width": hi-lo}
        separation = combined["STAR"]["band"][0]-combined["EDGE"]["band"][1]
        require(separation > Q(1, 25), "predeclared strict STAR EDGE separation")
        require(journal["inverse_started"] == journal["inverse_returned"]
                == journal["inverse_verified"] == 4, "exact four point inverses")
        work = [row["result"]["work"] for row in journal["inverses"]]
        result = {
            "status": "QUALIFIED_CONSTRUCTED_ANALYTIC_BUDGET2",
            "combined": combined, "strict_separation_lower": separation,
            "isqrt_calls": 2, "point_inverse_calls": 4,
            "actual_H_evaluations": sum(w["h_calls"] for w in work),
            "actual_dyadic_operations": sum(w["operations"] for w in work),
            "maximum_H_dyadic_integer_bits": max(w["maximum_integer_bits"] for w in work),
            "maximum_risk_radicand_bits": max(row["integer_radicand"].bit_length()
                                              for row in journal["risks"]),
            "maximum_risk_sqrt_output_bits": max(row["integer_sqrt"].bit_length()
                                                 for row in journal["risks"]),
            "per_inverse_work": work,
            "full_original_action_optimum_established": False,
            "FixedMask11_comparison": "ANALYTIC_DOMINANCE_ONLY_NO_EXTRA_INVERSE",
            "STOP_value": None, "model_gain_established": False,
            "natural_multimodal_joint_data_established": False,
            "model_Torch_training_provider_calls": 0,
        }
        journal.update(status="QUALIFIED", result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED",
                       first_error={"type": type(error).__name__, "message": str(error)})
        raise
