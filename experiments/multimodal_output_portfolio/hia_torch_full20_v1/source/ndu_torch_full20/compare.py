"""Exact comparisons of saved numbers; no transcendental or model oracle."""
import math
from ndu_bridge.identity import word

BIT_CAP = 4096
VALUE_TOLERANCE = 3e-12
GRADIENT_TOLERANCE = 4e-8
ROOT_ORDER = ("late0", "late1", "late2", "late3", "outer")


class ExactComparison:
    def __init__(self, report, checkpoint):
        self.report, self.checkpoint = report, checkpoint
        report.update(integer_operations=0, ratios=0, max_integer_bits=0,
                      bit_cap=BIT_CAP, numerical_reference_calls=0)

    def checked(self, value):
        if type(value) is not int:
            raise TypeError("integer comparison operand")
        bits = abs(value).bit_length()
        self.report["max_integer_bits"] = max(self.report["max_integer_bits"], bits)
        if bits > BIT_CAP:
            raise ValueError("comparison integer cap")
        return value

    def mul(self, a, b):
        self.checkpoint()
        self.checked(a); self.checked(b)
        if a and b and abs(a).bit_length()+abs(b).bit_length() > BIT_CAP:
            raise ValueError("comparison product reservation")
        self.report["integer_operations"] += 1
        return self.checked(a*b)

    def sub(self, a, b):
        self.checkpoint()
        self.checked(a); self.checked(b)
        if max(abs(a).bit_length(), abs(b).bit_length())+1 > BIT_CAP:
            raise ValueError("comparison difference reservation")
        self.report["integer_operations"] += 1
        return self.checked(a-b)

    def ratio(self, value):
        if type(value) is not float or not math.isfinite(value):
            raise ValueError("actual finite binary64 comparison value")
        self.report["ratios"] += 1
        n, d = value.as_integer_ratio()
        return self.checked(n), self.checked(d)

    def difference(self, a, b):
        return (abs(self.sub(self.mul(a[0], b[1]), self.mul(b[0], a[1]))),
                self.mul(a[1], b[1]))

    def leq(self, a, b):
        return self.mul(a[0], b[1]) <= self.mul(b[0], a[1])

    def interval(self, original):
        if (type(original) is not dict or set(original) !=
                {"denominator_power_of_two", "lower_integer", "upper_integer"}
                or original["denominator_power_of_two"] != 160):
            raise ValueError("original P160 interval shape")
        values = []
        for key in ("lower_integer", "upper_integer"):
            text = original[key]
            if (type(text) is not str or not text.isascii() or not 1 <= len(text) <= 1235
                    or not text.lstrip("-").isdigit() or text.startswith("--")):
                raise ValueError("bounded original interval decimal")
            values.append(self.checked(int(text)))
        if values[0] > values[1]:
            raise ValueError("ordered P160 interval")
        return values[0], values[1], 1 << 160

    def outside(self, actual, interval):
        lo, hi, scale = interval
        lifted = self.mul(actual[0], scale)
        lower, upper = self.mul(lo, actual[1]), self.mul(hi, actual[1])
        if lower <= lifted <= upper:
            return True, (0, 1)
        distance = (self.sub(lower, lifted) if lifted < lower
                    else self.sub(lifted, upper))
        return False, (distance, self.mul(scale, actual[1]))


def fraction_wire(value):
    # Unreduced fractions are exact and bounded. No floating endpoint conversion.
    return {"numerator": str(value[0]), "denominator": str(value[1]),
            "normalization_required": False}


def layout():
    original = [{"label": "saved.value", "group": "value", "path": "/final/value"}]
    original += [{"label": "saved.late."+str(j), "group": "value",
                  "path": "/final/late/"+str(j)} for j in range(4)]
    original += [{"label": "saved.deadline."+str(j), "group": "value",
                  "path": "/final/deadline/"+str(j)} for j in range(4)]
    original += [{"label": "saved.q."+str(j)+"."+str(i), "group": "q",
                  "path": "/final/gradient/"+str(j)+"/"+str(i)}
                 for j in range(5) for i in range(4)]
    original += [{"label": "saved.z."+str(i), "group": "z",
                  "path": "/final/initial_gradient/"+str(i)} for i in range(4)]
    intervals = [{"label": "p160.root."+name, "group": "value",
                  "path": "/forward/root_records/"+str(i)+"/root"}
                 for i, name in enumerate(ROOT_ORDER)]
    intervals += [{"label": "p160.q."+str(j)+"."+str(i), "group": "q",
                   "path": "/forward/control_gradient/"+str(j)+"/"+str(i)}
                  for j in range(5) for i in range(4)]
    intervals += [{"label": "p160.z."+str(i), "group": "z",
                   "path": "/forward/initial_gradient/"+str(i)} for i in range(4)]
    intervals += [{"label": "p160.alpha."+str(i), "group": "alpha",
                   "path": "/forward/alpha_gradient/"+str(i)} for i in range(4)]
    return original, intervals


def compare(row, observed, case, checkpoint):
    records = row.setdefault("comparisons", [])
    audit = row.setdefault("comparison_integer_work", {})
    arithmetic = ExactComparison(audit, checkpoint)
    specification_saved, specification_p160 = layout()
    value_tolerance, gradient_tolerance = (arithmetic.ratio(x) for x in
                                           (VALUE_TOLERANCE, GRADIENT_TOLERANCE))
    old = case["saved"]
    saved_pairs = [(observed["value"], old["value"])]
    saved_pairs += list(zip(observed["late"], old["late"]))
    saved_pairs += list(zip(observed["deadline"], old["deadline"]))
    saved_pairs += [(observed["q_gradient"][j][i], old["q_gradient"][j][i])
                    for j in range(5) for i in range(4)]
    saved_pairs += list(zip(observed["z_gradient"], old["z_gradient"]))
    parent = case["p160"]
    interval_pairs = list(zip(observed["late"]+[observed["value"]],
                              [x["root"] for x in parent["root_records"]]))
    interval_pairs += [(observed["q_gradient"][j][i], parent["control_gradient"][j][i])
                       for j in range(5) for i in range(4)]
    interval_pairs += list(zip(observed["z_gradient"], parent["initial_gradient"]))
    interval_pairs += list(zip(observed["alpha_gradient"], parent["alpha_gradient"]))
    if len(saved_pairs) != 33 or len(interval_pairs) != 33 or records:
        raise ValueError("one fixed 33+33 comparison inventory per case")
    row["p160_root_record_order"] = [
        {"index": i, "role": name, "forward_id": row["forward_nodes"][i]["forward_id"]}
        for i, name in enumerate(ROOT_ORDER)]
    if any(node["role"] != name or node["parent_root_record_index"] != i
           for i, (node, name) in enumerate(zip(row["forward_nodes"], ROOT_ORDER))):
        raise ValueError("original late0..3/outer root correspondence")
    for spec, (actual, reference) in zip(specification_saved, saved_pairs):
        checkpoint()
        actual_ratio, reference_ratio = arithmetic.ratio(actual), arithmetic.ratio(reference)
        difference = arithmetic.difference(actual_ratio, reference_ratio)
        tolerance = value_tolerance if spec["group"] == "value" else gradient_tolerance
        record = {**spec, "kind": "saved_binary64", "actual_word": f"{word(actual):016x}",
                  "actual_ratio": fraction_wire(actual_ratio),
                  "original_word": f"{word(reference):016x}",
                  "original_ratio": fraction_wire(reference_ratio),
                  "source_identity": case["physical"],
                  "absolute_difference": fraction_wire(difference),
                  "absolute_tolerance": fraction_wire(tolerance), "relative_tolerance": 0,
                  "finite_passed": arithmetic.leq(difference, tolerance)}
        records.append(record)
    for spec, (actual, original_interval) in zip(specification_p160, interval_pairs):
        checkpoint()
        actual_ratio = arithmetic.ratio(actual)
        interval = arithmetic.interval(original_interval)
        inside, distance = arithmetic.outside(actual_ratio, interval)
        tolerance = value_tolerance if spec["group"] == "value" else gradient_tolerance
        record = {**spec, "kind": "saved_P160", "actual_word": f"{word(actual):016x}",
                  "actual_ratio": fraction_wire(actual_ratio),
                  "original_interval": original_interval,
                  "source_identity": case["p160_result_identity"],
                  "source_case_index": case["p160_case_index"],
                  "strict_membership": inside, "distance_to_interval": fraction_wire(distance),
                  "absolute_tolerance": fraction_wire(tolerance), "relative_tolerance": 0,
                  "finite_passed": arithmetic.leq(distance, tolerance),
                  "strict_Torch_enclosure_claim": False}
        records.append(record)
    labels = [x["label"] for x in records]
    if len(labels) != 66 or len(set(labels)) != 66:
        raise ValueError("unique full comparison inventory")
    row["comparison_counts"] = {
        "saved_binary64": {"value": 9, "q": 20, "z": 4, "alpha": 0, "total": 33},
        "saved_P160": {"value": 5, "q": 20, "z": 4, "alpha": 4, "total": 33},
        "strict_membership_true": sum(x.get("strict_membership") is True for x in records),
        "strict_membership_false": sum(x.get("strict_membership") is False for x in records),
        "finite_passed": sum(x["finite_passed"] for x in records), "total": 66}
    failed = next((x for x in records if not x["finite_passed"]), None)
    row["comparison_failure_first"] = None if failed is None else failed["label"]
    if failed is not None:
        raise ArithmeticError("fixed full20 finite comparison failed: "+failed["label"])
