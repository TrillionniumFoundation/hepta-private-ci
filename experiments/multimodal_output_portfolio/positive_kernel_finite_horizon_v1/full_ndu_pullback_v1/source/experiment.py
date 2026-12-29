"""Fixed pure qualification. Root launches once after source review.

No vector/NumPy/native/model/codec/target/network import. Full named returns,
primitive returns, independent references and checks are saved before use.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)  # Fixed Fraction-bit and file gates apply.
import rational_intervals as ri
import strict_pullback as primitive
import finite_graph as graph
import encoder_port
import terminal_contracts
import qualification_design as design
from dependencies import action_ce_intervals as strict

BOX = (F(-7, 20), F(1))
STEPS = (F(1, 4096), F(1, 8192))
FD_LIMIT = F(1, 262144)
NARROW = F(1, 1 << 140)
GRAPH_NARROW = F(1, 1 << 120)
EXPECTED_MAIN = {"SETUP": 1, "P01": 2, "P02": 2, "P03": 38, "P04": 1,
                 "P05": 12, "P06": 13, "P07": 7, "P08": 2, "P09": 1, "P10": 10}
EXPECTED_INNER = {"C0_point_returns": 69, "C0_forward_returns": 59,
    "C0_pullback_returns": 9, "CE_forward_returns": 37, "CE_pullback_returns": 13,
    "control_pullback_returns": 5, "graph_forward_returns": 11,
    "graph_pullback_returns": 3, "inverse_bisections": 26496,
    "inverse_polynomial_evaluations": 27048}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def safe_project(value):
    if type(value) is float:
        return {"rejected_float_hex": value.hex()}
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise TypeError("Only string-key retained maps")
        return {k: safe_project(v) for k, v in value.items()}
    if type(value) is tuple:
        return {"tuple": [safe_project(v) for v in value]}
    if type(value) is list:
        return {"list": [safe_project(v) for v in value]}
    return ri.project(value)


def restore_project(value):
    if type(value) is dict:
        if set(value) == {"fraction"}:
            return F(*(int(x) for x in value["fraction"]))
        if set(value) == {"interval"}:
            return strict.Interval(*(restore_project(x) for x in value["interval"]))
        if set(value) == {"tuple"}:
            return tuple(restore_project(x) for x in value["tuple"])
        if set(value) == {"list"}:
            return [restore_project(x) for x in value["list"]]
        return {k: restore_project(v) for k, v in value.items()}
    return value


class Records:
    def __init__(self, root, protocol):
        self.root = root
        root.mkdir(exist_ok=False)
        self.cap = protocol["limits"]["raw_return_cap_bytes"]
        self.file_cap = protocol["limits"]["single_return_cap_bytes"]
        self.record_cap = protocol["limits"]["record_count_cap"]
        self.control_reserve = protocol["limits"]["control_reserve_bytes"]
        self.total_bytes = 0
        self.index = []
        self.case = "SETUP"
        self.main = Counter()
        self.inner = Counter()
        self.labels = Counter()
        self.calls = []
        self.checks = 0
        self.failures = 0
        self.completed = []

    def write(self, name, value, *, science=False):
        data = encoded(value)
        limit = self.cap-self.control_reserve if science else self.cap
        if len(data) > self.file_cap or self.total_bytes+len(data) > limit:
            raise ValueError("Fixed raw retention byte gate")
        path = self.root/name
        with path.open("xb") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        if path.read_bytes() != data:
            raise IOError("Returned artifact readback differs")
        identity = {"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        self.index.append(identity); self.total_bytes += len(data)
        return identity

    def capture(self, label, value):
        if len(self.index) >= self.record_cap:
            raise ValueError("Fixed retained record count")
        identity = self.write("record_%06d.json" % (len(self.index)+1),
            {"case": self.case, "label": label, "value": safe_project(value)}, science=True)
        self.labels[label] += 1
        return identity

    def retain(self, label, value):
        receipt = self.capture("inner."+label, value)
        if label.endswith(".complete_api_return"):
            self.inner["C0_point_returns"] += 1
        for suffix, key in (("C0.forward_return", "C0_forward_returns"),
                            ("C0.pullback_return", "C0_pullback_returns"),
                            ("CE.forward_return", "CE_forward_returns"),
                            ("CE.pullback_return", "CE_pullback_returns"),
                            ("control.logsoftmax_pullback_return", "control_pullback_returns"),
                            ("graph.complete_forward_return", "graph_forward_returns"),
                            ("graph.complete_pullback_return", "graph_pullback_returns")):
            if label == suffix or label.endswith("."+suffix):
                self.inner[key] += 1
        if label.endswith(".lower_inverse.return") or label.endswith(".upper_inverse.return"):
            self.inner["inverse_bisections"] += value["bisection_steps"]
            self.inner["inverse_polynomial_evaluations"] += value["polynomial_evaluations"]
        return receipt

    def call(self, role, request, function, *, rejection=None):
        self.main[self.case] += 1
        call = {"id": len(self.calls)+1, "case": self.case, "role": role,
                "attempted": False, "returned": False, "retained": False,
                "expected_rejection": None if rejection is None else rejection.__name__}
        self.calls.append(call)
        call["request"] = self.capture("named."+role+".request", request)
        try:
            call["attempted"] = True
            value = function()
            call["returned"] = True
            call["return"] = self.capture("named."+role+".return", value)
            call["retained"] = True
        except BaseException as error:
            failure = {"type": type(error).__name__, "message": str(error),
                       "operator_returned_before_error": call["returned"]}
            call["primary_exception"] = failure
            try:
                call["failure"] = self.capture("named."+role+".failure", failure)
            except BaseException as retention_error:
                call["failure_retention_error"] = {
                    "type": type(retention_error).__name__, "message": str(retention_error)}
                raise error
            if rejection is not None and not call["returned"] and type(error) is rejection:
                call["expected_rejection_retained"] = True
                return failure
            raise
        if rejection is not None:
            self.check("expected_rejection_was_not_raised", False, {"role": role})
        return value

    def check(self, name, passed, data):
        self.checks += 1
        self.capture("check."+name, {"passed": bool(passed), "data": data})
        if not passed:
            self.failures += 1
            raise AssertionError(name)


def contains(a, value):
    a = ri.box(a)
    return a.lo <= value <= a.hi


def distance(a, b):
    a, b = ri.box(a), ri.box(b)
    return max(F(), a.lo-b.hi, b.lo-a.hi)


def check_point(records, name, got, expected, width=NARROW):
    got = ri.box(got)
    records.check(name, contains(got, expected) and got.hi-got.lo <= width,
                  {"returned": got, "exact_reference": expected, "width_limit": width})


def check_overlap(records, name, got, reference, width=NARROW):
    got, reference = ri.box(got), ri.box(reference)
    records.check(name, distance(got, reference) == 0 and got.hi-got.lo <= width
                  and reference.hi-reference.lo <= width,
                  {"returned": got, "independent_reference": reference, "width_limit": width})


def c0(records, request):
    return records.call("C0.forward", request, lambda: primitive.c0_forward(
        request["weights"], request["increments"], request["children"],
        request["coefficients"], request["box"], retain=records.retain))


def reverse_c0(records, tape, seed=F(1)):
    return records.call("C0.pullback", {"tape": tape, "seed": seed},
                        lambda: primitive.c0_pullback(tape, seed, retain=records.retain))


def request_of(case):
    return {k: case[k] for k in ("weights", "increments", "children", "coefficients")} | {"box": BOX}


def bars9(returned):
    return returned["raw_weights"]+returned["increments"]+returned["children"]+returned["coefficients"]


def graph_forward(records, fixture):
    return records.call("graph.forward", fixture, lambda: graph.forward(
        fixture["nodes"], fixture["inputs"], root=fixture["root"], retain=records.retain))


def graph_reverse(records, tape):
    return records.call("graph.pullback", {"graph": tape, "seed": F(1)},
                        lambda: graph.pullback(tape, retain=records.retain))


def fd(records, low, high, step, analytic, label):
    difference = ri.div(ri.sub(high, low), 2*step)
    separation = distance(difference, analytic)
    records.check(label, separation <= FD_LIMIT,
                  {"step": step, "low": low, "high": high, "FD": difference,
                   "analytic": analytic, "interval_distance": separation, "limit": FD_LIMIT})


def run_case(case, cases, records, saved):
    if case["id"] == "P01":
        tape = c0(records, request_of(case)); pb = reverse_c0(records, tape)
        check_point(records, "constant_root", tape["root"], F(1, 4))
        exact = (F(), F(), F(), F(), F(128, 563), F(384, 563),
                 F(-128, 563), F(-8, 563), F())
        records.capture("oracle.constant_all_nine", exact)
        for i, (got, expected) in enumerate(zip(bars9(pb), exact)):
            check_point(records, "constant_partial_"+str(i), got, expected)
        check_point(records, "constant_unit_child_sum", ri.total(pb["children"]), F(512, 563))
    elif case["id"] == "P02":
        tape = c0(records, request_of(case)); pb = reverse_c0(records, tape)
        check_point(records, "linear_root", tape["root"], F(2, 9))
        exact = (F(-1, 12), F(1, 36), F(), F(), F(2, 9), F(2, 3),
                 F(-16, 81), F(-64, 6561))
        records.capture("oracle.linear_first_eight", exact)
        for i, (got, expected) in enumerate(zip(bars9(pb)[:8], exact)):
            check_point(records, "linear_partial_"+str(i), got, expected)
        # tanh(1/4) in [1/4-(1/4)^3/3,1/4], independent rational sign test.
        amplitude_range = strict.Interval(F(-1, 18), -F(8, 9)*F(47, 192)**2)
        a_bar = pb["coefficients"][2]
        records.check("amplitude_partial_not_zero_at_A0",
            a_bar.hi < 0 and distance(a_bar, amplitude_range) == 0,
            {"returned": a_bar, "elementary_reference_range": amplitude_range,
             "coefficient_boundary_is_one_sided_admissible": True})
        check_point(records, "raw_scale_null",
            ri.total(ri.mul(w, b) for w, b in zip(case["weights"], pb["raw_weights"])), F())
    elif case["id"] == "P03":
        request = request_of(case)
        tape = c0(records, request); pb = reverse_c0(records, tape)
        saved["baseline"] = (tape, pb)
        flat = request["weights"]+request["increments"]+request["children"]+request["coefficients"]
        for coordinate in range(9):
            for step in STEPS:
                ends = []
                for sign in (-1, 1):
                    values = list(flat); values[coordinate] += sign*step
                    perturbed = {"weights": tuple(values[:2]), "increments": tuple(values[2:4]),
                        "children": tuple(values[4:6]), "coefficients": tuple(values[6:]), "box": BOX}
                    ends.append(c0(records, perturbed)["root"])
                fd(records, ends[0], ends[1], step, bars9(pb)[coordinate],
                   "nine_coordinate_"+str(coordinate)+"_step_"+str(step))
    elif case["id"] == "P04":
        tape, pb = saved["baseline"]
        direction = case["raw_weight_direction"]+case["increment_direction"]
        selected = pb["raw_weights"]+pb["increments"]
        chain = records.call("affine_chain", {"bars": selected, "column": direction},
            lambda: primitive.affine_chain(selected, {"event": direction}, retain=records.retain))
        dv = tape["children"][1].lo-tape["children"][0].lo
        mean_part = ri.mul(pb["mean"], dv)
        increment_part = ri.mul(pb["z"], -dv*F(7, 12)/(tape["d"]**2))
        expected = ri.add(mean_part, increment_part)
        records.capture("oracle.two_parameter_edges", {"mean": mean_part,
            "increment": increment_part, "sum": expected})
        check_overlap(records, "both_parameter_edges", chain["event"], expected)
        records.check("neither_edge_can_be_silently_dropped",
                      mean_part.lo > 0 and increment_part.lo > 0,
                      {"mean": mean_part, "increment": increment_part})
    elif case["id"] == "P05":
        by_mode = {}
        for normalized in (False, True):
            pair = []
            for shift in (F(), case["shift"]):
                logs = tuple(x+shift for x in case["logs"])
                tape = records.call("CE.forward", {"values": case["values"], "logs": logs,
                    "normalized": normalized}, lambda logs=logs, normalized=normalized:
                    primitive.ce_forward(case["values"], logs, normalized=normalized, retain=records.retain))
                pb = records.call("CE.pullback", {"tape": tape, "seed": F(1)},
                    lambda tape=tape: primitive.ce_pullback(tape, F(1), retain=records.retain))
                check_point(records, "CE_value_bar_sum", ri.total(pb["values"]), F(1))
                check_point(records, "CE_common_log_bar", ri.total(pb["logs"]),
                            F() if normalized else F(-1, 4))
                check_point(records, "CE_outside_fee", pb["outside_fee"], F(-1))
                pair.append(tape)
            check_point(records, "common_log_shift_"+str(normalized),
                        ri.sub(pair[1]["value"], pair[0]["value"]),
                        F() if normalized else F(-1, 2))
            by_mode[normalized] = pair
        check_point(records, "normalized_constant_value", by_mode[True][0]["value"], F(1, 4))
        for normalized in (False, True):
            tape = records.call("weighted_CE.forward", {"values": case["values"],
                "weights": (F(1), F(3)), "normalized": normalized, "fee": F(3, 100)},
                lambda normalized=normalized: primitive.weighted_ce_forward(
                    case["values"], (F(1), F(3)), normalized=normalized,
                    fee=F(3, 100), retain=records.retain))
            pb = records.call("weighted_CE.pullback", {"tape": tape, "seed": F(1)},
                lambda tape=tape: primitive.weighted_ce_pullback(tape, F(1), retain=records.retain))
            for i, expected in enumerate((F(1, 4), F(3, 4))):
                check_point(records, "weighted_value_"+str(i), pb["values"][i], expected)
                check_point(records, "weighted_raw_mass_"+str(i), pb["raw_weights"][i],
                            F() if normalized else F(-1, 16))
            check_point(records, "weighted_fee_outside", pb["outside_fee"], F(-1))
            if normalized:
                check_point(records, "weighted_normal_constant_minus_fee",
                            tape["ce"]["value"], F(11, 50))
    else:
        run_later_case(case, cases, records, saved)


def run_later_case(case, cases, records, saved):
    if case["id"] == "P06":
        scaled = tuple(None if x is None else case["temperature"]*x for x in case["logits"])
        proof = records.call("control.probabilities", {"scaled": scaled},
            lambda: primitive._probabilities(scaled, records.retain, "independent_support"))
        saved["support"] = proof
        pb = records.call("control.pullback", {"bars": case["log_bars"], "proof": proof,
            "temperature": case["temperature"]},
            lambda: primitive.logsoftmax_pullback(case["log_bars"], proof,
                case["temperature"], retain=records.retain))
        exponential = records.call("reference.exp_one", {"argument": F(1)}, lambda: strict.exp_point(F(1)))
        denominator = ri.add(F(1), ri.add(exponential, ri.square(exponential)))
        prior = (ri.div(F(1), denominator), ri.div(exponential, denominator),
                 ri.box(F()), ri.div(ri.square(exponential), denominator), ri.box(F()))
        for i in range(5):
            expected = (ri.box(F()) if i not in (0, 1, 3) else
                ri.mul(F(4), ri.sub(case["log_bars"][i], ri.mul(prior[i], F(2, 7)))))
            check_overlap(records, "supported_control_"+str(i), pb[i], expected)
        check_point(records, "logit_common_shift_null", ri.total(pb), F())
        for temperature in case["coupled_inverse_temperatures"]:
            fixture = records.call("fixture.coupled", {"temperature": temperature},
                                   lambda temperature=temperature: design.coupled_fixture(temperature))
            tape = graph_forward(records, fixture); reverse = graph_reverse(records, tape)
            local = tape["nodes"]["coupled"]["tape"]
            prior = local["control"]["probabilities"]
            posterior = local["ce"]["posterior"]["probabilities"]
            exact_formula = tuple(ri.add(ri.mul(temperature/4, p),
                ri.mul(1-temperature/4, a)) for p, a in zip(prior, posterior))
            records.capture("oracle.shared_Q_two_edges", {"temperature": temperature,
                "prior": prior, "posterior": posterior, "total_formula": exact_formula})
            for i in range(2):
                check_overlap(records, "shared_Q_total_"+str(i),
                              reverse["input_bars"]["q"+str(i)], exact_formula[i], GRAPH_NARROW)
            check_point(records, "shared_Q_sum", ri.add(reverse["input_bars"]["q0"],
                        reverse["input_bars"]["q1"]), F(1), GRAPH_NARROW)
            if temperature == 4:
                for i in range(2):
                    check_overlap(records, "alpha_equals_eta_"+str(i),
                        reverse["input_bars"]["q"+str(i)], prior[i], GRAPH_NARROW)
            else:
                b0, b1 = (reverse["input_bars"]["q"+str(i)] for i in range(2))
                records.check("coupled_map_not_fixed_policy_contraction",
                    b0.hi < 0 and b1.lo > 1 and -b0.hi+b1.lo > 1,
                    {"q0_bar": b0, "q1_bar": b1, "Linf_local_norm_lower": -b0.hi+b1.lo,
                     "alpha8_is_a_pure_counterexample_not_actual_critic_temperature": True})
                for step in STEPS:
                    ends = []
                    for sign in (-1, 1):
                        inputs = dict(fixture["inputs"]); inputs["q0"] += sign*step
                        ends.append(graph_forward(records, dict(fixture, inputs=inputs))["value"])
                    fd(records, *ends, step, b0, "coupled_Q_direction_"+str(step))
    elif case["id"] == "P07":
        fixture = records.call("fixture.nested", {"fixed_factory": "nested_fixture"}, design.nested_fixture)
        tape = graph_forward(records, fixture); reverse = graph_reverse(records, tape)
        records.check("each_graph_node_reversed_once",
            reverse["one_reverse_per_actual_node"] == 27 == len(tape["order"]),
            {"forward_order": tape["order"], "reverse_count": reverse["one_reverse_per_actual_node"]})
        shared = ri.total(reverse["node_bars"]["row%d.shared" % i] for i in range(2))
        shared = ri.add(shared, reverse["local_returns"]["row1.value"]["control_logits"][1])
        check_overlap(records, "shared_leaf_plus_shared_control",
            reverse["input_bars"]["leaf.shared.value"], shared, GRAPH_NARROW)
        context = tape["nodes"]["context"]["tape"]["ce"]["posterior"]["probabilities"]
        root_fee = ri.neg(ri.total(ri.mul(context[i],
            tape["nodes"]["row%d.value" % i]["tape"]["ce"]["posterior"]["probabilities"][1])
            for i in range(2)))
        check_overlap(records, "post_C0_root_fee_has_no_inverse_factor",
            reverse["input_bars"]["root"], root_fee, GRAPH_NARROW)
        terminal_fee = ri.neg(ri.total(reverse["node_bars"]["row%d.%s.net" % (i, label)]
            for i in range(2) for label in ("low", "shared", "high")))
        check_overlap(records, "terminal_fee_follows_all_child_paths",
                      reverse["input_bars"]["e"], terminal_fee, GRAPH_NARROW)
        for step in STEPS:
            ends = []
            for sign in (-1, 1):
                inputs = dict(fixture["inputs"]); inputs["leaf.shared.value"] += sign*step
                ends.append(graph_forward(records, dict(fixture, inputs=inputs))["value"])
            fd(records, *ends, step, reverse["input_bars"]["leaf.shared.value"],
               "recursive_shared_value_and_control_"+str(step))
    elif case["id"] == "P08":
        tape, unit = saved["baseline"]
        for seed in case["seeds"]:
            got = reverse_c0(records, tape, seed)
            for i, (actual, original) in enumerate(zip(bars9(got), bars9(unit))):
                check_overlap(records, "signed_seed_"+str(seed)+"_"+str(i),
                              actual, ri.mul(seed, original))
            if seed < 0:
                records.check("signed_child_bars_not_clipped",
                    all(x.hi < 0 for x in got["children"]), {"children": got["children"]})
    elif case["id"] == "P09":
        got = records.call("pooling.pullback", case, lambda: encoder_port.pooling_pullback(
            case["pooled"], case["unit_bar"], case["mask"], epsilon=case["epsilon"], retain=records.retain))
        check_point(records, "pool_norm_five", got["norm"], F(5))
        for i, expected in enumerate((F(8, 25), F(-6, 25))):
            check_point(records, "pool_bar_"+str(i), got["pooled_bar"][i], expected)
            for row, weight in enumerate((F(1, 2), F(), F(1, 2))):
                check_point(records, "hidden_bar_%d_%d" % (row, i), got["hidden_bar"][row][i], weight*expected)
        check_point(records, "pool_radial_null",
            ri.total(ri.mul(x, b) for x, b in zip(case["pooled"], got["pooled_bar"])), F())
    elif case["id"] == "P10":
        run_rejections(case, cases, records, saved)
    else:
        raise ValueError("No unregistered case")


def run_rejections(case, cases, records, saved):
    baseline = request_of(cases[2])
    variants = (
        ("float", TypeError, {"operand": 0.5}, lambda: ri.box(0.5)),
        ("zero_raw_weight", ValueError, dict(baseline, weights=(F(), F(1))),
         lambda: primitive.c0_forward((F(), F(1)), baseline["increments"], baseline["children"],
            baseline["coefficients"], BOX, retain=records.retain)),
        ("equal_increments", ValueError, dict(baseline, increments=(F(), F())),
         lambda: primitive.c0_forward(baseline["weights"], (F(), F()), baseline["children"],
            baseline["coefficients"], BOX, retain=records.retain)),
        ("whole_box", ValueError, dict(baseline, coefficients=(F(), F(), F(1))),
         lambda: primitive.c0_forward(baseline["weights"], baseline["increments"], baseline["children"],
            (F(), F(), F(1)), BOX, retain=records.retain)),
        ("empty_support", ValueError, {"values": (F(),), "logs": (None,)},
         lambda: primitive.ce_forward((F(),), (None,), normalized=False, retain=records.retain)),
        ("absent_cotangent", ValueError, {"bars": (F(), F(), F(1), F(), F())},
         lambda: primitive.logsoftmax_pullback((F(), F(), F(1), F(), F()), saved["support"],
            F(4), retain=records.retain)),
        ("cyclic_DAG", ValueError, {"self_child": "cycle"},
         lambda: graph.forward(({"id": "cycle", "op": "subtract_fee",
            "children": ("cycle",), "fee": "f"},), {"f": F()}, root="cycle", retain=records.retain)),
        ("terminal_kind", ValueError, {"kind": "undeclared_STE"},
         lambda: terminal_contracts.require_smooth_terminal({"kind": "undeclared_STE"},
            output_identity="0"*64, definition_identity="1"*64)),
        ("normalization_branch", ValueError, {"pooled": (F(1), F()), "epsilon": F(2)},
         lambda: encoder_port.pooling_pullback((F(1), F()), (F(1), F()), (1,),
            epsilon=F(2), retain=records.retain)))
    for name, expected, request, function in variants:
        records.call("reject."+name, request, function, rejection=expected)
    original = {"typed": (F(-2, 7), strict.Interval(F(-1, 8), F(3, 8))),
                "actual_list": [F(5, 9), None]}
    def roundtrip():
        projected = ri.project(original)
        return {"projected": projected, "restored": restore_project(projected)}
    got = records.call("typed.roundtrip", original, roundtrip)
    records.check("typed_layout_not_silently_JSON_coerced",
        got["restored"] == original and type(got["restored"]["typed"]) is tuple
        and type(got["restored"]["actual_list"]) is list
        and set(got["projected"]["typed"]) == {"tuple"},
        {"original": original, "returned": got})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True); parser.add_argument("--output", required=True)
    args = parser.parse_args()
    protocol = json.loads(Path(args.protocol).read_bytes())
    if (protocol.get("schema") != "ndu.full-pullback.pure-qualification.v1"
            or protocol["semantic_cases"] != ["P%02d" % i for i in range(1, 11)]
            or protocol["expected_named_requests"] != 89
            or protocol["expected_named_returns"] != 80
            or protocol["expected_named_rejections"] != 9):
        raise ValueError("Exact frozen qualification protocol")
    records = Records(Path(args.output), protocol)
    started = time.monotonic(); failure = None
    try:
        records.capture("protocol.original", protocol)
        cases = records.call("factory.cases", {"factory": "qualification_design.cases"}, design.cases)
        saved = {}
        for case in cases:
            records.case = case["id"]; first = len(records.calls)
            records.capture("case.input", case)
            run_case(case, cases, records, saved)
            records.check("fixed_case_named_count", len(records.calls)-first == EXPECTED_MAIN[case["id"]],
                          {"case": case["id"], "actual": len(records.calls)-first,
                           "expected": EXPECTED_MAIN[case["id"]]})
            records.completed.append(case["id"])
            records.capture("case.complete", {"case": case["id"], "completed_prefix": tuple(records.completed)})
        records.case = "FINAL"
        records.check("inner_fixed_primitive_matrix", dict(records.inner) == EXPECTED_INNER,
                      {"actual": dict(records.inner), "expected": EXPECTED_INNER})
        requested = len(records.calls)
        returned = sum(c["returned"] for c in records.calls)
        retained = sum(c["retained"] for c in records.calls)
        rejected = sum(c.get("expected_rejection_retained", False) for c in records.calls)
        records.check("all_named_returns_retained", requested == 89 and returned == retained == 80
                      and rejected == 9 and dict(records.main) == EXPECTED_MAIN,
                      {"requested": requested, "returned": returned, "retained": retained,
                       "expected_rejections": rejected, "by_case": dict(records.main)})
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc(), "active_case": records.case}
        # Reserve remains in the raw cap for small controls even if a large
        # returned graph is rejected by the stricter science-data cap.
        records.write("FAILED.json", {"passed": False, "failure": failure,
                      "completed_cases": records.completed, "automatic_retry": False})
    result = {"schema": "ndu.full-pullback.pure-result.v1", "passed": failure is None,
        "failure": failure, "completed_cases": records.completed, "checks": records.checks,
        "named_requests": len(records.calls), "named_returns": sum(c["returned"] for c in records.calls),
        "named_retained_returns": sum(c["retained"] for c in records.calls),
        "expected_rejections": sum(c.get("expected_rejection_retained", False) for c in records.calls),
        "inner_counts": dict(records.inner), "by_case": dict(records.main),
        "wall_seconds": time.monotonic()-started, "vector_or_native_or_encoder_executions": 0,
        "hard_codec_or_target_accesses": 0, "fixed_fees_or_original_scientific_sources_changed": False,
        "whole_model_gradient_qualified": False, "automatic_retries": 0}
    records.write("CALLS.json", records.calls)
    records.write("LABEL_COUNTS.json", dict(records.labels))
    records.write("RESULT.json", result)
    records.write("INDEX.json", {"members": list(records.index), "bytes_before_index": records.total_bytes})
    print(json.dumps({k: result[k] for k in ("passed", "completed_cases", "checks",
        "named_requests", "named_returns", "expected_rejections", "inner_counts")}, sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
