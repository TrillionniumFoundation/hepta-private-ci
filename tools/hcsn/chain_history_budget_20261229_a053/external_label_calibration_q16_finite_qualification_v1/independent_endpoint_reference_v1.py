"""SOURCE_ONLY independent endpoint certificates, no candidate import or search.

The coefficient is built with bounded factorial products. Fraction evaluations
at reported endpoints and their immediate neighbors plus strict unimodality
certify the minimal outward grid hull. This code never calls the candidate.
"""
from fractions import Fraction

Q = 65536
MAX_COUNT = 4096
INTEGER_CAP = 262144
H = "bernoulli_uniform_mixture_q16_hull"
J = "joint_declared_parameter_hulls"
I = "intersect_declared_q16_hulls"

def decode_wire(value):
    if type(value) is list:
        return [decode_wire(x) for x in value]
    if type(value) is dict and "wire_type" in value:
        if value["wire_type"] == "tuple" and set(value) == {"wire_type", "items"}:
            if type(value["items"]) is not list:
                raise ValueError("reference tuple transport")
            return tuple(decode_wire(x) for x in value["items"])
        if value["wire_type"] == "exact_int" and set(value) == {"wire_type", "decimal"}:
            raw = value["decimal"]
            if type(raw) is not str or len(raw) > 24:
                raise ValueError("reference integer transport")
            number = int(raw)
            if str(number) != raw:
                raise ValueError("reference noncanonical integer transport")
            return number
        raise ValueError("reference unknown transport")
    if type(value) is dict:
        return {key: decode_wire(item) for key, item in value.items()}
    return value

def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}

def read_fraction(value):
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("reference fraction fields")
    a, b = value["numerator"], value["denominator"]
    if type(a) is not str or type(b) is not str or max(len(a), len(b)) > 80:
        raise ValueError("reference fraction transport")
    an, bn = int(a), int(b)
    if str(an) != a or str(bn) != b or bn <= 0:
        raise ValueError("reference canonical positive fraction")
    result = Fraction(an, bn)
    if fraction_record(result) != value:
        raise ValueError("reference reduced fraction required")
    return result

class Reference:
    def __init__(self):
        self.metrics = {"records": 0, "hull_results": 0, "zero_count_hulls": 0,
                        "nonzero_hulls": 0, "polynomial_evaluations": 0,
                        "factorial_factors": 0, "maximum_integer_bits": 0,
                        "maximum_count": 0, "assertions": 0,
                        "candidate_calls_by_reference": 0}

    def checked(self, value):
        integers = (value.numerator, value.denominator) if isinstance(value, Fraction) else (value,)
        for integer in integers:
            if type(integer) is not int:
                raise TypeError("reference exact integer")
            size = abs(integer).bit_length()
            self.metrics["maximum_integer_bits"] = max(self.metrics["maximum_integer_bits"], size)
            if size > INTEGER_CAP:
                raise ArithmeticError("reference integer cap")
        return value

    def factorial(self, count):
        if type(count) is not int or not 0 <= count <= MAX_COUNT + 1:
            raise ValueError("reference factorial range")
        answer = 1
        for factor in range(2, count + 1):
            answer = self.checked(answer * factor)
            self.metrics["factorial_factors"] += 1
        return answer

    def polynomial(self, coefficient, s, f, x):
        if not Fraction(0) <= x <= Fraction(1):
            raise ValueError("reference polynomial domain")
        self.metrics["polynomial_evaluations"] += 1
        if self.metrics["polynomial_evaluations"] > 125:
            raise RuntimeError("reference fixed evaluation cap")
        left = self.checked(x ** s)
        right = self.checked((1 - x) ** f)
        return self.checked(coefficient * left * right)

    def check_hull(self, args, result, prefix, check):
        s, f, alpha_tuple = args
        if type(s) is not int or type(f) is not int or min(s, f) < 0 or s + f > MAX_COUNT:
            raise ValueError("reference positive hull input")
        n = s + f
        alpha = Fraction(*alpha_tuple)
        self.metrics["hull_results"] += 1
        self.metrics["maximum_count"] = max(self.metrics["maximum_count"], n)
        keys = {"counts", "alpha", "q16_outer", "mode_exact", "continuous_region",
                "grid_evaluations", "maximum_integer_bits", "lower_branch", "upper_branch",
                "sampling_or_label_authentication"}
        check(prefix + "fields", type(result) is dict and set(result) == keys)
        check(prefix + "counts", result["counts"] == {"successes": s, "failures": f, "total": n})
        check(prefix + "exact_alpha", read_fraction(result["alpha"]) == alpha)
        check(prefix + "no_label_authentication", result["sampling_or_label_authentication"] is False)
        bounds = result["q16_outer"]
        check(prefix + "grid_format", type(bounds) is list and len(bounds) == 2
              and all(type(x) is int for x in bounds) and 0 <= bounds[0] <= bounds[1] <= Q)
        lower, upper = bounds
        if n == 0:
            self.metrics["zero_count_hulls"] += 1
            check(prefix + "full_zero_count", bounds == [0, Q] and result["mode_exact"] is None)
            check(prefix + "zero_count_work", result["grid_evaluations"] == 0)
            check(prefix + "zero_count_branches",
                  result["lower_branch"] == result["upper_branch"] == "no_observations")
            check(prefix + "zero_count_description", result["continuous_region"] == "all [0,1]")
            check(prefix + "zero_count_bits",
                  result["maximum_integer_bits"] == max(alpha.numerator.bit_length(),
                                                       alpha.denominator.bit_length()))
            return {"kind": "zero_count_full_domain", "hull": bounds}
        self.metrics["nonzero_hulls"] += 1
        coefficient = self.checked(Fraction(self.factorial(n + 1),
                                   self.checked(self.factorial(s) * self.factorial(f))))
        check(prefix + "integer_coefficient", coefficient.denominator == 1)
        mode = Fraction(s, n)
        check(prefix + "exact_mode", result["mode_exact"] == [mode.numerator, mode.denominator])
        coords = {"lower": Fraction(lower, Q), "next_lower": Fraction(lower + 1, Q),
                  "previous_upper": Fraction(upper - 1, Q), "upper": Fraction(upper, Q),
                  "mode": mode}
        values = {name: self.polynomial(coefficient, s, f, x) for name, x in coords.items()}
        check(prefix + "mode_strictly_inside", values["mode"] > alpha)
        check(prefix + "left_mode_order", coords["lower"] <= mode)
        check(prefix + "right_mode_order", coords["upper"] >= mode)
        if s == 0:
            check(prefix + "left_endpoint", lower == 0)
            expected_lower_branch = "continuous_left_endpoint_zero"
        else:
            check(prefix + "left_outside_or_equal", values["lower"] <= alpha)
            if values["lower"] == alpha:
                check(prefix + "left_equality_root", coords["lower"] < mode)
                expected_lower_branch = "exact_grid_root"
            else:
                check(prefix + "left_minimal_grid_hull",
                      coords["next_lower"] > mode or values["next_lower"] > alpha)
                expected_lower_branch = ("root_in_non_grid_mode_cell"
                    if lower == (Q * s) // n else "left_root_between_grids")
        if f == 0:
            check(prefix + "right_endpoint", upper == Q)
            expected_upper_branch = "continuous_right_endpoint_one"
        else:
            check(prefix + "right_outside_or_equal", values["upper"] <= alpha)
            if values["upper"] == alpha:
                check(prefix + "right_equality_root", coords["upper"] > mode)
                expected_upper_branch = "exact_grid_root"
            else:
                check(prefix + "right_minimal_grid_hull",
                      coords["previous_upper"] < mode or values["previous_upper"] > alpha)
                expected_upper_branch = ("root_in_non_grid_mode_cell"
                    if upper == (Q * s + n - 1) // n else "right_root_between_grids")
        check(prefix + "branch_identity", result["lower_branch"] == expected_lower_branch
              and result["upper_branch"] == expected_upper_branch)
        check(prefix + "work_cap", type(result["grid_evaluations"]) is int
              and 0 < result["grid_evaluations"] <= 36)
        check(prefix + "reported_integer_cap", type(result["maximum_integer_bits"]) is int
              and 0 < result["maximum_integer_bits"] <= 70000)
        check(prefix + "continuous_description", result["continuous_region"]
              == "K*x^s*(1-x)^f >= alpha; K=(n+1)*binom(n,s)")
        strip = (Fraction(s, n + 1), Fraction(s + 1, n + 1))
        check(prefix + "binomial_mode_strip_enclosed",
              coords["lower"] <= strip[0] <= strip[1] <= coords["upper"])
        witness = (Q * s + n) // (n + 1)
        check(prefix + "proved_accepted_grid_exists",
              strip[0] <= Fraction(witness, Q) <= strip[1]
              and Fraction(1, n + 1) > Fraction(1, Q))
        certificates = {}
        for name, value in values.items():
            certificates[name] = {"coordinate": fraction_record(coords[name]),
                "value_numerator_hex": hex(value.numerator),
                "value_denominator_hex": hex(value.denominator),
                "sign_vs_alpha": (value > alpha) - (value < alpha)}
        return {"kind": "unimodal_endpoint_and_neighbor_certificate", "hull": bounds,
                "alpha": fraction_record(alpha), "evaluations": certificates,
                "accepted_grid_witness_from_proved_mode_strip": witness}

    def check_record(self, case, original):
        checks, certificates = [], {}
        self.metrics["records"] += 1
        def check(name, condition):
            passed = condition is True
            checks.append({"name": name, "pass": passed})
            self.metrics["assertions"] += 1
            if not passed:
                raise AssertionError(name)
        failure = None
        try:
            check("identity", original["id"] == case["id"] and original["method"] == case["method"])
            check("sealed_input_binding", original["input_wire"] == case["args"])
            check("expected_success_state", original["ok"] is case["expect"]["ok"])
            if not case["expect"]["ok"]:
                check("no_result_on_rejection", original["result"] is None)
                check("exact_rejection_type", original["error"]["type"] == case["expect"]["type"])
                check("exact_rejection_message", original["error"]["message"] == case["expect"]["message"])
            else:
                check("no_error_on_success", original["error"] is None)
                args = decode_wire(case["args"])
                result = original["result"]
                if case["method"] == H:
                    certificates["hull"] = self.check_hull(args, result, "hull_", check)
                    if "exact_hull" in case["expect"]:
                        check("authored_exact_roots", result["q16_outer"] == case["expect"]["exact_hull"])
                elif case["method"] == J:
                    keys = {"p_hull", "h_hull", "delta", "formal_joint_coverage_lower_bound",
                            "coverage_condition", "coverage_verified_from_data",
                            "mib1_domain_suitable_only", "mib1_action",
                            "p_endpoint_clipping_performed", "ordinary_owner_connected",
                            "parameter_rebinding_api", "new_numeric_qualification"}
                    check("joint_fields", type(result) is dict and set(result) == keys)
                    certificates["p"] = self.check_hull([args[0], args[1], args[4]],
                                                       result["p_hull"], "p_", check)
                    certificates["h"] = self.check_hull([args[2], args[3], args[5]],
                                                       result["h_hull"], "h_", check)
                    ap, ah, delta = Fraction(*args[4]), Fraction(*args[5]), Fraction(*args[6])
                    check("joint_predeclared_allocation", ap + ah <= delta)
                    check("joint_delta", read_fraction(result["delta"]) == delta)
                    check("joint_formal_lower_bound",
                          read_fraction(result["formal_joint_coverage_lower_bound"]) == 1 - ap - ah)
                    check("joint_conditional_statement", result["coverage_condition"]
                          == "two valid predictable-sampling Bernoulli contracts and authentic external labels")
                    lower, upper = result["p_hull"]["q16_outer"]
                    domain = 1 <= lower <= upper <= Q - 1
                    check("format_domain", result["mib1_domain_suitable_only"] is domain
                          and domain is case["expect"]["mib1_domain_suitable_only"])
                    check("format_action", result["mib1_action"] ==
                          ("NO_STATE_CONSTRUCTION_DOMAIN_ONLY" if domain
                           else "FALL_BACK_P_ENDPOINT_NOT_REPRESENTABLE"))
                    check("no_p_clipping", result["p_endpoint_clipping_performed"] is False)
                    check("no_data_authentication", result["coverage_verified_from_data"] is False)
                    check("no_owner_or_rebinding", result["ordinary_owner_connected"] is False
                          and result["parameter_rebinding_api"] is None)
                    check("no_actual_calibration_claim", result["new_numeric_qualification"] is False)
                elif case["method"] == I:
                    keys = {"q16_outer", "subset_of_both", "coverage_provenance_checked",
                            "state_rebinding_performed"}
                    check("intersection_fields", type(result) is dict and set(result) == keys)
                    expected = [max(args[0][0], args[1][0]), min(args[0][1], args[1][1])]
                    check("closed_intersection", expected[0] <= expected[1]
                          and result["q16_outer"] == expected == case["expect"]["exact_hull"])
                    check("declared_subset", result["subset_of_both"] is True)
                    check("intersection_no_provenance_or_api",
                          result["coverage_provenance_checked"] is False
                          and result["state_rebinding_performed"] is False)
                else:
                    raise ValueError("reference unknown method")
        except Exception as exc:
            failure = {"type": type(exc).__name__, "message": str(exc)}
            checks.append({"name": "reference_completed", "pass": False})
            self.metrics["assertions"] += 1
        return {"id": case["id"], "checks": checks, "certificates": certificates,
                "failure": failure, "passed": failure is None and all(x["pass"] for x in checks),
                "sampling_or_label_authentication": False,
                "frequency_coverage_experiment": False, "owner_connected": False}

    def finish(self):
        required = {"records": 56, "hull_results": 28, "zero_count_hulls": 3,
                    "nonzero_hulls": 25, "polynomial_evaluations": 125,
                    "maximum_count": 4096, "candidate_calls_by_reference": 0}
        return {"metrics": dict(self.metrics), "required_counts": required,
                "counts_match": all(self.metrics[key] == value for key, value in required.items()),
                "reference_method": "factorial/Fraction endpoint polynomial and monotonicity; no search",
                "real_sample_count": None, "coverage_verified_from_data": False}
