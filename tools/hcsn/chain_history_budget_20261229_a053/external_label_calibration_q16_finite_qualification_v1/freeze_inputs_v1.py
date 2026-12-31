"""Metadata only: construct authored fixtures, never import numeric programs."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
Q = 65536
H = "bernoulli_uniform_mixture_q16_hull"
J = "joint_declared_parameter_hulls"
I = "intersect_declared_q16_hulls"

def t(*items):
    return {"wire_type": "tuple", "items": list(items)}

def wire(value):
    if type(value) is int and abs(value) > 9007199254740991:
        return {"wire_type": "exact_int", "decimal": str(value)}
    if type(value) is list:
        return [wire(x) for x in value]
    if type(value) is dict:
        return {key: wire(item) for key, item in value.items()}
    return value

def main():
    cases = []
    hulls = [
        (0, 0, 1, 20, "known zero counts", [0, Q]),
        (1, 0, 1, 2, "one success exact quarter root", [16384, Q]),
        (0, 1, 1, 2, "one failure exact three-quarter root", [0, 49152]),
        (1, 1, 21, 32, "exact roots one eighth and seven eighths", [8192, 57344]),
        (1, 2, 1, 20, "off-grid mode one third", None),
        (2, 1, 1, 20, "off-grid mode two thirds", None),
        (2, 5, 1, 10, "off-grid mode two sevenths", None),
        (5, 2, 1, 10, "off-grid mode five sevenths", None),
        (0, 16, 1, 20, "pure failures with true endpoint zero", None),
        (16, 0, 1, 20, "pure successes with true endpoint one", None),
        (8, 8, 1, 20, "balanced interior interval", None),
        (16, 16, 1, 100, "second balanced count and alpha", None),
        (1, 1, 1, 18446744073709551615,
         "interior continuous roots round outward to both grid endpoints", [0, Q]),
        (3, 5, 2, 40, "unreduced alpha", None),
        (31, 33, 1, 20, "asymmetric count 64", None),
        (2048, 2048, 1, 20, "maximum accepted count 4096", None),
        (1, 0, 18446744073709551614, 18446744073709551615,
         "near-one alpha at exact 64-bit cap", [32767, Q]),
        (0, 1, 18446744073709551614, 18446744073709551615,
         "mirrored near-one alpha at exact 64-bit cap", [0, 32769]),
    ]
    for index, (s, f, a, b, purpose, exact) in enumerate(hulls):
        expect = {"ok": True}
        if exact is not None:
            expect["exact_hull"] = exact
        cases.append({"id": "H%02d" % index, "method": H,
                      "args": [s, f, t(a, b)], "expect": expect, "purpose": purpose})
    joints = [
        ([0, 0, 0, 0, t(1,40), t(1,40), t(1,20)], False,
         "known empty streams, no invented observations"),
        ([8, 8, 1, 7, t(1,40), t(1,40), t(1,20)], True,
         "format suitable does not mean statistically authenticated"),
        ([0, 16, 8, 8, t(1,40), t(1,40), t(1,20)], False,
         "p zero endpoint must remain and force fallback"),
        ([16, 0, 0, 16, t(1,40), t(1,40), t(1,20)], False,
         "p one endpoint fallback, h zero endpoint allowed"),
        ([1, 1, 1, 1, t(1,18446744073709551615), t(1,40), t(1,20)], False,
         "strictly interior continuous p roots still round to forbidden endpoints"),
    ]
    for index, (args, domain, purpose) in enumerate(joints):
        cases.append({"id": "J%02d" % index, "method": J, "args": args,
                      "expect": {"ok": True, "mib1_domain_suitable_only": domain},
                      "purpose": purpose})
    intersections = [
        ([[0,Q],[8192,57344]], [8192,57344], "full and inner interval"),
        ([[10,20],[20,30]], [20,20], "closed equality is a valid singleton"),
        ([t(100,200),[50,250]], [100,200], "tuple and list accepted"),
        ([[0,0],[0,Q]], [0,0], "zero singleton without a state claim"),
        ([[Q,Q],[0,Q]], [Q,Q], "one singleton without a state claim"),
    ]
    for index, (args, exact, purpose) in enumerate(intersections):
        cases.append({"id": "I%02d" % index, "method": I, "args": args,
                      "expect": {"ok": True, "exact_hull": exact}, "purpose": purpose})
    unknown = "unknown counts cannot be replaced by zero"
    count_format = "known nonnegative integer counts required"
    alpha_format = "exact alpha numerator denominator tuple required"
    alpha_range = "alpha must be an exact bounded fraction in (0,1)"
    interval_format = "ordered declared Q16 hull required"
    rejects = [
        (H,[None,0,t(1,20)],unknown,"unknown successes"),
        (H,[0,None,t(1,20)],unknown,"unknown failures"),
        (H,[True,0,t(1,20)],count_format,"Boolean success count"),
        (H,[-1,0,t(1,20)],count_format,"negative count"),
        (H,["1",0,t(1,20)],count_format,"numeric string"),
        (H,[1.5,0,t(1,20)],count_format,"noninteger number"),
        (H,[0,False,t(1,20)],count_format,"Boolean failure count"),
        (H,[4097,0,t(1,20)],"declared count cap exceeded","count above cap"),
        (H,[4096,1,t(1,20)],"declared count cap exceeded","sum above cap"),
        (H,[1,1,[1,20]],alpha_format,"list alpha"),
        (H,[1,1,t(1)],alpha_format,"short tuple"),
        (H,[1,1,t(1,20,0)],alpha_format,"extra tuple field"),
        (H,[1,1,t(0,1)],alpha_range,"alpha zero"),
        (H,[1,1,t(1,1)],alpha_range,"alpha one"),
        (H,[1,1,t(-1,20)],alpha_range,"negative alpha"),
        (H,[1,1,t(1,0)],alpha_range,"zero denominator"),
        (H,[1,1,t(True,20)],alpha_range,"Boolean alpha"),
        (H,[1,1,t(1,18446744073709551616)],alpha_range,"65-bit denominator"),
        (H,[1,1,t(18446744073709551616,18446744073709551617)],alpha_range,
         "65-bit numerator and denominator"),
        (J,[1,1,1,1,t(1,20),t(1,20),t(1,20)],
         "predeclared alpha allocation exceeds delta","excess joint allocation"),
        (J,[None,0,0,0,t(1,40),t(1,40),t(1,20)],unknown,"joint unknown counts"),
        (I,[[0,10],[11,20]],"empty declared intersection; no new state permitted",
         "empty intersection cannot be silently repaired"),
        (I,[[20,10],[0,Q]],interval_format,"reversed interval"),
        (I,[[-1,10],[0,Q]],interval_format,"negative endpoint"),
        (I,[[0,Q+1],[0,Q]],interval_format,"endpoint above Q"),
        (I,[[False,10],[0,Q]],interval_format,"Boolean endpoint"),
        (I,[[0],[0,Q]],interval_format,"short interval"),
        (I,[{"lower":0,"upper":1},[0,Q]],interval_format,"mapping interval"),
    ]
    for index, (method, args, message, purpose) in enumerate(rejects):
        cases.append({"id": "R%02d" % index, "method": method, "args": args,
                      "expect": {"ok": False, "type": "ValueError", "message": message},
                      "purpose": purpose})
    assert len(cases) == 56 and len({r["id"] for r in cases}) == 56
    assert sum(r["expect"]["ok"] for r in cases) == 28
    document = {
        "schema": "a053.labeled-mixture.fixed-arithmetic-inputs.v1",
        "status_at_freeze": "AUTHOR_CONSTRUCTED_SOURCE_ONLY_NOT_EXECUTED",
        "count_provenance": "author constructed integer pairs, no acquired observations",
        "data_acquisition": None, "label_authentication": None,
        "frequency_coverage_experiment": False,
        "order": "all 56 candidate outputs sealed before independent reference import",
        "expected": {"public_calls": 56, "positive_records": 28, "expected_rejections": 28,
                     "direct_positive_hulls": 18, "positive_joint_wrappers": 5,
                     "positive_intersections": 5, "successful_hull_results": 28,
                     "zero_count_hull_results": 3, "nonzero_hull_results": 25,
                     "reference_endpoint_polynomial_evaluations": 125},
        "maximum_accepted_count": 4096, "maximum_rejection_count": 4097,
        "candidate_alpha_bit_cap": 64, "largest_format_rejection_integer_bits": 65,
        "grid": Q,
        "unreachable_with_current_contract": [
            "continuous closed confidence interval narrower than one Q16 cell",
            "no accepted Q16 grid point"],
        "unreachable_reason": "contains [s/(n+1),(s+1)/(n+1)], width>=1/4097>1/65536",
        "no_synthetic_substitute_polynomial": True, "cases": wire(cases)}
    destination = ROOT / "QUALIFICATION_INPUTS_V1.json"
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(document, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"candidate_imports":0,"reference_imports":0,
                      "frozen_records":56,"positive":28,"expected_rejections":28}))

if __name__ == "__main__":
    main()
