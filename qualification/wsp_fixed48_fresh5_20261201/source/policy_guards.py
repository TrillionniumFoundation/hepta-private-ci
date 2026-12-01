"""Whole-policy choices from already retained exact certificates and F64 words.

No model, graph build, head, policy DP or new constraint optimization is called.
The selectors require the complete source graph oracle used by the certificate.
"""
from fractions import Fraction
import math
import struct

def fraction(value):
    if set(value)!={"numerator","denominator"}:
        raise ValueError("complete original rational")
    return Fraction(int(value["numerator"]),int(value["denominator"]))

def word(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("finite original utility word")
    return struct.pack("<d",value).hex()

def derive(reports, certificates):
    base, candidate = reports["KEEP"]["utility"], reports["FIXED48"]["utility"]
    certificate=certificates["FIXED48"]
    delta=candidate-base
    if certificate["status"]!="EXACT_STORED_GRAPH_ALGEBRA_COMPLETED":
        raise ValueError("completed source-bound exact certificate")
    exact_delta=fraction(certificate["initial_delta"])
    if fraction(certificate["exact_PDI_residual"])!=0:
        raise ValueError("exact PDI identity")
    reached=certificate["reached_negative_advantage_nodes"]
    if type(reached) is not int or reached<0:
        raise ValueError("actual reached-negative-advantage count")
    acceptance={
        "PDI_GUARD": exact_delta>=0 and delta>=0,
        "REACHED_A_GUARD": reached==0 and exact_delta>=0 and delta>=0,
    }
    result={}
    for name,accept in acceptance.items():
        arm="FIXED48" if accept else "KEEP"
        utility=reports[arm]["utility"]
        paired=utility-base
        if paired<0:
            raise ArithmeticError("whole-policy selector implementation")
        result[name]=dict(selected_policy=arm, accepted_fixed48=accept,
            utility_f64_le_hex=word(utility), difference_f64_le_hex=word(paired),
            exact_initial_delta=(certificate["initial_delta"] if accept else
                                 dict(numerator="0",denominator="1")),
            known_complete_graph_oracle_required=True,
            fixed_neural_head_generalization_claim=False,
            zero_regression_is_by_construction_not_an_independent_discovery=True,
            extra_hidden_calls=0,extra_head_calls=0,extra_policy_DPs=0,
            production_adoption=False)
    return result

def summary(guards):
    """Bounded batch/reader projection; exact fractions remain in each world."""
    if set(guards)!={"PDI_GUARD","REACHED_A_GUARD"}:
        raise ValueError("both predeclared whole-policy oracle selectors")
    return {name:{key:row[key] for key in ("selected_policy","accepted_fixed48",
            "utility_f64_le_hex","difference_f64_le_hex")}
            for name,row in guards.items()}
