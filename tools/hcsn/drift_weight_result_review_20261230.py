"""Read-only saved-result review using only the Python standard library.

No oracle, scientific package, ELF, subprocess, optimizer, or training code is
imported or called. Recomputed bounds use saved rational endpoints; this does
not independently prove those endpoints or reobserve the original process.
Input hashes bind the original bytes. Both report files are create-only.
"""

import argparse
import base64
from decimal import Decimal, localcontext
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import platform
import struct
import time
import traceback


ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "research/hcsn_free_boundary_flow_20261230"
PROTOCOL = ROOT / "tools/hcsn/drift_weight_program_20261230/PROTOCOL.json"
FAMILIES = (("neutral", Fraction(0)), ("constant_negative", Fraction(-1, 4)))
TARGETS = (Fraction(-1, 100), Fraction(1, 100), Fraction(-1, 40), Fraction(1, 40))
STATE_CHECKS = ("encodable_candidate", "candidate_storage", "old_storage", "actual_energy",
    "linear_residual", "total_bound", "target_interval", "three_gates_and_decision",
    "applied_selection", "nearest_even_parameters")
PRIMITIVE_KINDS = ("pi", "sqrt", "sqrt", "exp", "exp", "exp", "exp",
                   "erfc", "erfc", "erfc", "erfc", "erfc")


def encode(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def exact(value):
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("invalid exact-ratio layout")
    if any(type(value[k]) is not str for k in value):
        raise TypeError("ratio components must be decimal strings")
    n, d = int(value["numerator"]), int(value["denominator"])
    if d <= 0:
        raise ValueError("ratio denominator must be positive")
    result = Fraction(n, d)
    if encode(result) != value:
        raise ValueError("ratio is not in canonical lowest-term form")
    return result


def interval(value):
    low, high = exact(value["lo"]), exact(value["hi"])
    if low > high:
        raise ValueError("saved interval endpoints are reversed")
    return low, high


def decimal_integer(value):
    if type(value) is not str:
        raise TypeError("integer must be stored as a decimal string")
    number = int(value)
    if str(number) != value:
        raise ValueError("noncanonical integer string")
    return number


def payload(value, size):
    if type(value) is not str:
        raise TypeError("byte payload must be a hex string")
    data = bytes.fromhex(value)
    if len(data) != size or data.hex() != value:
        raise ValueError("wrong byte length or noncanonical hex")
    return data


def decode_pair(data):
    unsigned = struct.unpack("<QQ", data)
    signed = tuple(word - 2**64 if word >= 2**63 else word for word in unsigned)
    return unsigned, signed, tuple(Fraction(q, 2**32) for q in signed)


class Review:
    def __init__(self, report):
        self.report, self.names = report, set()

    def check(self, name, condition, detail=None):
        if name in self.names:
            raise ValueError("duplicate independent review check: " + name)
        self.names.add(name)
        item = {"name": name, "passed": bool(condition)}
        if not item["passed"] and detail is not None:
            item["detail"] = encode(detail)
        self.report["check_records"].append(item)
        if not item["passed"]:
            self.report["failures"].append(item)
        return item["passed"]


def scientific_flag(review, saved, name, value):
    """Match a saved flag to its recomputed predicate; preserve failed tests."""
    review.report["recomputed_qualification_flags"][name] = bool(value)
    return review.check("saved_flag/" + name,
        name in saved and saved[name]["passed"] is bool(value),
        {"recomputed_predicate": bool(value), "saved": saved.get(name)})


def bind_inputs(input_path, expected_sha, protocol_path, report, review):
    carrier = input_path.read_bytes()
    raw = gzip.decompress(carrier) if input_path.suffix == ".gz" else carrier
    report["input"] = {"filename": input_path.name, "carrier_bytes": len(carrier),
        "carrier_sha256": hashlib.sha256(carrier).hexdigest(), "raw_bytes": len(raw),
        "raw_sha256": hashlib.sha256(raw).hexdigest(), "expected_raw_sha256": expected_sha,
        "gzip": input_path.suffix == ".gz"}
    if not review.check("identity/raw", report["input"]["raw_sha256"] == expected_sha):
        raise ValueError("raw result differs from the supplied frozen identity")
    result = json.loads(raw)
    report["qualification"] = {key: result.get(key) for key in
        ("schema", "checks", "checks_passed", "all_passed", "run_completed", "failures")}
    pbytes = protocol_path.read_bytes()
    protocol = json.loads(pbytes)
    report["protocol"] = {"bytes": len(pbytes), "sha256": hashlib.sha256(pbytes).hexdigest(),
                          "frozen": protocol.get("frozen")}
    review.check("identity/schema", result["schema"] == "hepta.hcsn.drift-weight-program-result.v1"
        and protocol["schema"] == "hepta.hcsn.drift-weight-program-protocol.v1")
    review.check("identity/protocol", protocol["frozen"] is True
        and result["protocol"]["sha256"] == report["protocol"]["sha256"]
        and result["protocol"]["frozen"] is True)
    sources = protocol["source_sha256"]
    review.check("identity/source_count", len(sources) == protocol["expected_bound_inputs_excluding_protocol"] == 11
                 and set(sources) == set(result["source_sha256"]))
    stored = {row["path"]: row for row in result["source_records"]}
    review.check("identity/source_record_uniqueness", len(stored) == len(result["source_records"]) == 11)
    source_bytes = {}
    for relative, expected in sorted(sources.items()):
        path = (ROOT / relative).resolve()
        if Path(relative).is_absolute() or ".." in Path(relative).parts or not path.is_relative_to(ROOT):
            raise ValueError("source path escapes the repository")
        data = path.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        source_bytes[relative] = data
        row = stored[relative]
        review.check("identity/source/" + relative, actual == expected == result["source_sha256"][relative]
            == row["expected_sha256"] == row["actual_sha256"] and row["bytes"] == len(data) and row["error"] is None)
        report["sources"].append({"path": relative, "bytes": len(data), "sha256": actual})
    return result, protocol, source_bytes


def saved_checks(result, review):
    rows = result["check_records"]
    saved = {row["name"]: row for row in rows}
    failures = [row for row in rows if row["passed"] is False]
    review.check("structure/unique_check_names", len(saved) == len(rows)
        and all(type(row["name"]) is str and row["name"] for row in rows))
    review.check("structure/check_summary", all(type(row["passed"]) is bool for row in rows)
        and result["checks"] == len(rows) and result["checks_passed"] == len(rows) - len(failures)
        and result["failures"] == failures)
    review.check("structure/qualification_outcome", type(result["run_completed"]) is bool
        and result["all_passed"] is (result["run_completed"] and not failures))
    if not result["run_completed"]:
        raise ValueError("qualification stopped early; original partial failures were retained")
    return saved


def counter_values(value):
    return type(value) is dict and all(type(v) is int and v >= 0 for v in value.values())


def review_bases(result, protocol, old_result, saved, review):
    review.check("structure/family_order", [f["family"] for f in result["families"]]
                 == [name for name, _ in FAMILIES])
    old = {f["family"]: f for f in old_result["families"]}
    bases = {}
    for family, (name, a) in zip(result["families"], FAMILIES):
        prefix, oracle = "family/" + name, family["oracle"]
        boxes = {key: interval(oracle[key]) for key in ("M", "Ma", "Mb", "curvature")}
        bases[name] = boxes
        review.check(prefix + "/parameter_binding", exact(family["a"]) == exact(oracle["a"]) == a
            and oracle["schema"] == "hepta.hcsn.drift-weight-interval-oracle.v1"
            and all(exact(oracle["parameters"][key]) == Fraction(value)
                    for key, value in protocol["fixed_parameters"].items() if key != "K")
            and exact(oracle["parameters"]["a"]) == a and oracle["parameters"]["K"] == 8)
        widths = {key: high - low for key, (low, high) in boxes.items()}
        for key, width in widths.items():
            scientific_flag(review, saved, prefix + "/width/" + key,
                            0 <= width <= Fraction(protocol["arithmetic"]["oracle_absolute_width_limit"]))
        scientific_flag(review, saved, prefix + "/M_range", 0 <= boxes["M"][0] <= boxes["M"][1] <= 8)
        scientific_flag(review, saved, prefix + "/Ma_negative", boxes["Ma"][1] < 0)
        scientific_flag(review, saved, prefix + "/curvature_positive", boxes["curvature"][0] > 0)
        review.check(prefix + "/execution_counts", counter_values(oracle["execution_counts"])
                     and oracle["execution_counts"] == protocol["expected_oracle_counts_by_family"][name])
        ref = family["mpmath_reference"]
        review.check(prefix + "/reference_dps", ref["working_dps"] == 100)
        for key in ("M", "Ma", "curvature"):
            scientific_flag(review, saved, prefix + "/MP/" + key,
                            boxes[key][0] <= Fraction(ref[key]) <= boxes[key][1])
        mb_text = old[name]["mpmath"]["values"]["M"]["decimal"]
        review.check(prefix + "/retained_Mb_identity", family["retained_integral_decimals"]["Mb"] == mb_text)
        scientific_flag(review, saved, prefix + "/retained_integral/Mb",
                        boxes["Mb"][0] <= Fraction(mb_text) <= boxes["Mb"][1])
        terms = oracle["terms"]
        review.check(prefix + "/term_count", len(terms) == len(ref["terms"])
                     == len(old[name]["mpmath"]["terms"]) == 8)
        for index, term in enumerate(terms):
            n, stem = index + 1, prefix + "/term/" + str(index + 1)
            review.check(stem + "/parameters", term["n"] == n and exact(term["y"]) == Fraction(n, 2)
                and exact(term["c"]) == Fraction(n - 1, 4) and exact(term["u"]) == 2 - Fraction(n - 1, 4))
            for key in ("F", "Fa"):
                low, high = interval(term[key])
                scientific_flag(review, saved, stem + "/MP/" + key,
                                low <= Fraction(ref["terms"][index][key]) <= high)
            fb = old[name]["mpmath"]["terms"][index]["cumulative_probability_b"]["decimal"]
            review.check(stem + "/retained_Fb_identity", family["retained_integral_decimals"]["Fb"][index]
                         == {"n": n, "decimal": fb})
            low, high = interval(term["Fb"])
            scientific_flag(review, saved, stem + "/retained_integral/Fb", low <= Fraction(fb) <= high)
        for total, component in (("M", "F"), ("Ma", "Fa"), ("Mb", "Fb")):
            summed = tuple(sum((interval(t[component])[side] for t in terms), Fraction(0)) for side in (0, 1))
            review.check(prefix + "/sum/" + total, boxes[total] == summed)
        review.report["bases"].append({"family": name, "interval_widths": encode(widths),
                                     "M": oracle["M"], "Ma": oracle["Ma"], "Mb": oracle["Mb"]})
    return bases


def recompute(data, old_a, d, boxes, gram):
    unsigned, signed, parameters = decode_pair(data)
    delta = (parameters[0] - old_a, parameters[1])
    energy = sum((delta[i] * gram[i][j] * delta[j] for i in range(2) for j in range(2)), Fraction(0))
    corners = [ma * delta[0] + mb * delta[1] - d for ma in boxes["Ma"] for mb in boxes["Mb"]]
    residual = (min(corners), max(corners))
    linear, remainder = max(map(abs, residual)), boxes["curvature"][1] * energy
    target = tuple(m + d for m in boxes["M"])
    gates = {"candidate_in_parameter_box": all(Fraction(-1, 4) <= p <= Fraction(1, 4) for p in parameters),
        "target_interval_in_count_range": 0 <= target[0] <= target[1] <= 8,
        "response_error_within_tolerance": linear + remainder <= abs(d) / 4}
    return {"parameters": dict(zip(("a", "b"), parameters)), "delta": dict(zip(("a", "b"), delta)),
        "signed_q32": dict(zip(("a", "b"), map(str, signed))), "energy": energy,
        "linear_response_residual": dict(zip(("lo", "hi"), residual)),
        "linear_residual_bound": linear, "curvature_remainder_bound": remainder,
        "response_error_bound": linear + remainder,
        "target_interval": dict(zip(("lo", "hi"), target)), "checks": gates}


def state_metadata(label, state, data, old_a, gram, review):
    unsigned, signed, values = decode_pair(data)
    delta = (values[0] - old_a, values[1])
    energy = sum((delta[i] * gram[i][j] * delta[j] for i in range(2) for j in range(2)), Fraction(0))
    review.check(label + "/encoding", state["pair_hex"] == data.hex()
        and state["pair_sha256"] == hashlib.sha256(data).hexdigest()
        and state["u64_words_hex"] == [format(w, "016x") for w in unsigned]
        and state["int64_encodable"] is True
        and [decimal_integer(state["signed_q32"][key]) for key in ("a", "b")] == list(signed))
    review.check(label + "/ratios", set(state["parameters"]) == set(state["delta"]) == {"a", "b"}
        and tuple(exact(state["parameters"][key]) for key in ("a", "b")) == values
        and tuple(exact(state["delta"][key]) for key in ("a", "b")) == delta
        and exact(state["energy"]) == energy)


def proposal_case(label, a, d, case, boxes, gram, saved, review):
    row = case["proposal"]
    review.check(label + "/schema", row["schema"] == "hepta.hcsn.drift-weight-proposal.v1"
        and exact(case["d"]) == exact(row["d"]) == d and case["status"] == "completed")
    old = struct.pack("<qq", int(a * 2**32), 0)
    new = payload(row["candidate"]["pair_hex"], 16)
    applied = payload(row["applied"]["pair_hex"], 16)
    review.check(label + "/old_pair", payload(row["old"]["pair_hex"], 16) == old)
    for name, state, data in (("old", row["old"], old), ("candidate", row["candidate"], new),
                              ("applied", row["applied"], applied)):
        state_metadata(label + "/" + name, state, data, a, gram, review)
    calculated = recompute(new, a, d, boxes, gram)
    review.check(label + "/linear_interval", interval(row["linear_response_residual"])
        == tuple(calculated["linear_response_residual"][key] for key in ("lo", "hi")))
    review.check(label + "/bound_components", all(exact(row[key]) == calculated[key] for key in
        ("linear_residual_bound", "curvature_remainder_bound", "response_error_bound"))
        and exact(row["response_tolerance"]) == abs(d) / 4)
    review.check(label + "/target_interval", interval(row["target_interval"])
        == tuple(calculated["target_interval"][key] for key in ("lo", "hi")))
    expected_status = "no_change" if d == 0 else ("accepted" if all(calculated["checks"].values()) else "rejected")
    review.check(label + "/gates_and_status", row["checks"] == calculated["checks"] and row["status"] == expected_status)
    review.check(label + "/rejection_reasons", row["reasons"]
        == ([] if d == 0 else [key for key, passed in calculated["checks"].items() if not passed]))
    review.check(label + "/applied_selection", applied == (new if expected_status == "accepted" else old)
        and row["applied"] == (row["candidate"] if expected_status == "accepted" else row["old"]))
    review.check(label + "/saved_independent_recompute", case["independent_recompute"] == encode(calculated))
    midpoint = tuple(sum(boxes[key], Fraction(0)) / 2 for key in ("Ma", "Mb"))
    determinant = gram[0][0] * gram[1][1] - gram[0][1] * gram[1][0]
    direction = ((gram[1][1] * midpoint[0] - gram[0][1] * midpoint[1]) / determinant,
                 (gram[0][0] * midpoint[1] - gram[1][0] * midpoint[0]) / determinant)
    dual = sum((g * v for g, v in zip(midpoint, direction)), Fraction(0))
    nominal = (Fraction(0), Fraction(0)) if d == 0 else tuple(d * v / dual for v in direction)
    review.check(label + "/nominal_direction", tuple(exact(row["nominal"]["delta"][k]) for k in ("a", "b")) == nominal
        and tuple(exact(row["gradient_midpoint"][k]) for k in ("a", "b")) == midpoint)
    rounded = (round((a + nominal[0]) * 2**32), round(nominal[1] * 2**32))
    review.check(label + "/Fraction_round_Q32", decode_pair(new)[1] == rounded)
    counts = dict.fromkeys(("proposal_attempts", "proposal_completed", "accepted", "rejected", "no_change", "input_rejected"), 0)
    counts.update(proposal_attempts=1, proposal_completed=1)
    counts[expected_status] = 1
    review.check(label + "/per_call_counts", row["counts_this_call"] == counts and counter_values(row["counts_this_call"]))
    return {"status": expected_status, "old": old, "new": new, "applied": applied,
            "calculated": calculated, "counts": counts}


def native_call(label, row, before, after, extent, expected, replacement, program_return, review):
    raw = decimal_integer(row["raw_return_word"])
    if not 0 <= raw < 2**64:
        raise ValueError("native return word is outside uint64")
    abi, core = raw >> 32, raw & (2**32 - 1)
    review.check(label + "/uint64", type(row["abi_error"]) is int and row["abi_error"] == abi
        and row["program_return"] == (None if abi else core)
        and ((abi == 1 and program_return is None) if program_return is None else
             (abi == 0 and core == program_return and raw == program_return)))
    review.check(label + "/whole_bytes", row["label"] == label
        and row["allocated_bytes"] == len(before) and row["claimed_length"] == extent
        and payload(row["before_hex"], len(before)) == before
        and payload(row["after_hex"], len(after)) == after
        and row["before_sha256"] == hashlib.sha256(before).hexdigest()
        and row["after_sha256"] == hashlib.sha256(after).hexdigest())
    review.check(label + "/scalar_arguments", tuple(map(decimal_integer, row["expected_u64"])) == expected
        and tuple(map(decimal_integer, row["replacement_u64"])) == replacement
        and all(0 <= word < 2**64 for word in expected + replacement))
    review.check(label + "/cost", type(row["native_call_with_ctypes_ns"]) is int
        and row["native_call_with_ctypes_ns"] >= 0)


def review_cases_and_native(result, protocol, bases, saved, review):
    gram = tuple(tuple(Fraction(v) for v in row) for row in protocol["acceptance"]["gram"])
    review.check("gram/fixed_matrix", gram == ((Fraction(2), Fraction(1)), (Fraction(1), Fraction(2, 3))))
    calls = result["native"]["call_records"]
    by_label = {row["label"]: row for row in calls}
    review.check("native/unique_labels", len(by_label) == len(calls))
    global_label = "global/wrapper33"
    expected_labels = [global_label]
    initial33 = bytes(range(33))
    native_call(global_label, by_label[global_label], initial33, initial33, 33,
                struct.unpack("<QQ", initial33[:16]), (0, 0), None, review)
    review.check("native/global_record_copy", result["native"]["global_control"] == by_label[global_label])
    totals = dict.fromkeys(("proposal_attempts", "proposal_completed", "accepted", "rejected", "no_change", "input_rejected"), 0)
    accepted, restored_count = 0, 0
    for family, (name, a) in zip(result["families"], FAMILIES):
        review.check("cases/" + name + "/layout", len(family["cases"]) == 4 and family["status"] == "completed")
        accepted_here = 0
        for index, (case, d) in enumerate(zip(family["cases"], TARGETS)):
            label = "case/" + name + "/" + str(index)
            data = proposal_case(label, a, d, case, bases[name], gram, saved, review)
            for key in totals:
                totals[key] += data["counts"][key]
            detail = {"family": name, "index": index, "d": d, "status": data["status"],
                "candidate": data["calculated"]["parameters"], "delta": data["calculated"]["delta"],
                "applied": dict(zip(("a", "b"), decode_pair(data["applied"])[2])),
                "energy": data["calculated"]["energy"], "linear_residual_bound": data["calculated"]["linear_residual_bound"],
                "curvature_remainder_bound": data["calculated"]["curvature_remainder_bound"],
                "response_error_bound": data["calculated"]["response_error_bound"],
                "relative_response_bound": data["calculated"]["response_error_bound"] / abs(d),
                "gates": data["calculated"]["checks"], "reasons": case["proposal"]["reasons"]}
            review.report["cases"].append(encode(detail))
            if data["status"] == "accepted":
                accepted += 1
                accepted_here += 1
                old, new = data["old"], data["new"]
                old_words, new_words = struct.unpack("<QQ", old), struct.unpack("<QQ", new)
                prefix = label + "/native/"
                specs = (("apply", old, new, 16, old_words, new_words, 0),
                         ("stale", new, new, 16, old_words, new_words, 1),
                         ("extent15", new, new, 15, new_words, old_words, 2),
                         ("rollback", new, old, 16, new_words, old_words, 0))
                labels = [prefix + spec[0] for spec in specs]
                expected_labels.extend(labels)
                for suffix, before, after, extent, expected, replacement, returned in specs:
                    native_call(prefix + suffix, by_label[prefix + suffix], before, after, extent,
                                expected, replacement, returned, review)
                actual = recompute(payload(by_label[prefix + "apply"]["after_hex"], 16), a, d, bases[name], gram)
                review.check(label + "/actual_after_write_bound", actual == data["calculated"]
                    and all(actual["checks"].values()) and case["native"]["actual_after_apply"] == encode(actual))
                restored = case["native"]["restored"] is True and case["native"]["final_hex"] == old.hex()
                restored = restored and payload(by_label[prefix + "rollback"]["after_hex"], 16) == old
                restored_count += int(restored)
                review.check(label + "/restored", restored and case["native"]["status"] == "completed"
                    and case["native"]["call_labels"] == labels)
            else:
                review.check(label + "/no_native_for_rejection", case["native"] == {"status": "not_called_rejected"}
                    and not any(key.startswith(label + "/native/") for key in by_label))
        review.check("cases/" + name + "/accepted_count", family["accepted_count"] == accepted_here)
        scientific_flag(review, saved, "family/" + name + "/nonvacuity", accepted_here >= 1)
        zero = proposal_case("no_change/" + name, a, Fraction(0), family["no_change"], bases[name], gram, saved, review)
        review.check("no_change/" + name + "/no_native", not any(key.startswith("no_change/" + name) for key in by_label))
        for key in totals:
            totals[key] += zero["counts"][key]
    review.check("native/exact_call_order", [row["label"] for row in calls] == expected_labels)
    review.check("counts/proposals", result["execution_counts"]["proposal"] == totals
        and counter_values(result["execution_counts"]["proposal"]) and totals["proposal_attempts"] == 10
        and totals["proposal_completed"] == 10 and totals["no_change"] == 2)
    review.check("counts/acceptance", result["accepted_count"] == accepted == totals["accepted"]
        and result["rejected_count"] == 8 - accepted == totals["rejected"])
    review.check("counts/native", result["execution_counts"]["native"] == {
        "load_attempts": 1, "load_completed": 1, "call_attempts": 1 + 4 * accepted, "call_completed": 1 + 4 * accepted}
        and len(calls) == 1 + 4 * accepted and result["execution_counts"]["native_load_wrapper"] == {"attempts": 1, "completed": 1})
    nested_cost = sum(row["native_call_with_ctypes_ns"] for row in calls)
    review.check("cost/native_sum", result["cost"]["native_call_with_ctypes_ns_sum"] == nested_cost
                 and result["cost"]["native_call_cost_is_nested_in_total"] is True)
    review.report["observed"] = {"accepted": accepted, "rejected": 8 - accepted,
        "no_change": totals["no_change"], "native_calls": len(calls), "restored_pairs": restored_count,
        "native_call_with_ctypes_ns_sum": nested_cost}
    return accepted


def review_controls(result, protocol, saved, review):
    rows = result["primitive_controls"]
    review.check("controls/primitive_layout", len(rows) == protocol["expected_primitive_controls"] == 12
                 and [row["kind"] for row in rows] == list(PRIMITIVE_KINDS))
    args = [(), (Fraction(2),), (Fraction(9, 16),), (Fraction(0),), (Fraction(-64),),
            (Fraction(64),), (Fraction(-1, 2),), (0, Fraction(0)), (1, Fraction(1, 2)),
            (-1, Fraction(1, 2)), (1, Fraction(64)), (-1, Fraction(64))]
    primitive_total = dict.fromkeys(result["execution_counts"]["primitive_controls"], 0)
    for index, row in enumerate(rows):
        label = "primitive/" + str(index) + "/" + PRIMITIVE_KINDS[index]
        review.check(label + "/stored_arguments", row["name"] == label and row["arguments"] == encode(args[index])
                     and row["status"] == "completed")
        low, high = interval(row["interval"])
        scientific_flag(review, saved, label + "/decimal_inside", low <= Fraction(row["reference_decimal"]) <= high)
        delta = row["counter_delta"]
        review.check(label + "/counter_delta", counter_values(delta) and set(delta) == set(primitive_total))
        for key in primitive_total:
            primitive_total[key] += delta[key]
    review.check("counts/primitive_sum", primitive_total == result["execution_counts"]["primitive_controls"])
    specifications = [
        ("exp_float", "exp", "TypeError"), ("exp_high", "exp", "ValueError"),
        ("exp_low", "exp", "ValueError"), ("sqrt_negative", "sqrt", "ValueError"),
        ("erfc_high", "erfc", "ValueError"), ("erfc_negative", "erfc", "ValueError"),
        ("erfc_zero_sign", "erfc", "ValueError"), ("erfc_bad_sign", "erfc", "ValueError"),
        ("oracle_float", "oracle", "TypeError"), ("oracle_outside", "oracle", "ValueError"),
        ("proposal_float_base", "proposal", "TypeError"), ("proposal_target", "proposal", "ValueError"),
        ("proposal_wrong_source", "proposal", "ValueError"), ("proposal_bool_target", "proposal", "TypeError")]
    review.check("controls/rejection_layout", len(result["rejections"]) == protocol["expected_rejections"] == 14
        and [row["name"] for row in result["rejections"]] == [row[0] for row in specifications])
    for row, (name, kind, error) in zip(result["rejections"], specifications):
        keys = result["execution_counts"]["proposal" if kind == "proposal" else
                    ("oracle" if kind == "oracle" else "primitive_controls")]
        expected = dict.fromkeys(keys, 0)
        expected[{"oracle": "evaluate_attempts", "proposal": "proposal_attempts"}.get(kind, kind + "_attempts")] = 1
        if kind == "proposal":
            expected["input_rejected"] = 1
        review.check("rejection/" + name, row["kind"] == kind and row["status"] == "completed"
            and row["expected_exception"] == row["exception"]["type"] == error
            and "unexpected_return" not in row and counter_values(row["counters"])
            and row["counters"] == expected)
    oracle_total = {key: sum(protocol["expected_oracle_counts_by_family"][name][key] for name, _ in FAMILIES)
                    for key in result["execution_counts"]["oracle"]}
    review.check("counts/oracle_sum", result["execution_counts"]["oracle"] == oracle_total
                 and counter_values(result["execution_counts"]["oracle"]))
    mp = result["execution_counts"]["mpmath_explicit_entries"]
    review.check("counts/MP_saved_entries", counter_values(mp) and bool(mp)
        and all(value == mp.get(key.removesuffix("_attempts") + "_completed")
                for key, value in mp.items() if key.endswith("_attempts")))
    environment = result["environment"]
    review.check("environment/saved_metadata", environment["mpmath_loaded_version"]
        == environment["mpmath_distribution_version"] and environment["mpmath_working_dps_observed"] == 100
        and environment["forbidden_modules_loaded"] == [])
    review.check("scope/zero_work", set(result["zero_work_claims"]) == set(protocol["zero_work_claims"])
        and all(type(v) is int and v == 0 for v in result["zero_work_claims"].values()))
    return specifications


def perform(args, report, review):
    result, protocol, source_bytes = bind_inputs(args.input, args.expected_raw_sha256,
                                               args.protocol, report, review)
    saved = saved_checks(result, review)
    old_path = protocol["references"]["previous_result"]
    old = json.loads(source_bytes[old_path])
    review.check("identity/retained_reference", result["retained_integral_reference"]["sha256"]
        == hashlib.sha256(source_bytes[old_path]).hexdigest()
        and result["retained_integral_reference"]["bytes"] == len(source_bytes[old_path])
        and result["retained_integral_reference"]["quadrature_replayed"] is False)
    encoded_path = "research/hcsn_free_boundary_flow_20261230/hia_pair_edit_v1/pair_edit.so.base64"
    elf = base64.b64decode(source_bytes[encoded_path].decode("ascii").strip(), validate=True)
    review.check("identity/ELF_bytes_without_loading", len(elf) == protocol["native"]["elf_bytes"]
        and hashlib.sha256(elf).hexdigest() == protocol["native"]["elf_sha256"] == result["native"]["elf_sha256"])
    bases = review_bases(result, protocol, old, saved, review)
    accepted = review_cases_and_native(result, protocol, bases, saved, review)
    review_controls(result, protocol, saved, review)
    review.check("structure/qualification_count_from_decisions", result["checks"] == 280 + 6 * accepted)
    report["qualification_cost"] = result["cost"]
    report["qualification_environment"] = result["environment"]
    report["saved_execution_counts"] = result["execution_counts"]
    report["qualification_zero_work_claims"] = result["zero_work_claims"]
    report["review_completed"] = True


def shown(value):
    q = exact(value) if isinstance(value, dict) else value
    with localcontext() as context:
        context.prec = 40
        return format(Decimal(q.numerator) / Decimal(q.denominator), ".11g")


def markdown(report):
    qualification, observed = report.get("qualification", {}), report.get("observed", {})
    original_failures = qualification.get("failures") or []
    lines = ["# 连续漂移权重编程：保存结果独立只读复核", "",
        "本次只读取原始结果、冻结协议和源文件，使用标准库的有理数、字节解码与哈希重算。没有重新求值 oracle，没有调用 ELF、科学库、BP、GD 或任何 checkpoint。", "",
        f"复核完成：**{report['review_completed']}**；保存数据相容性：**{report['review_consistent']}**。",
        f"本复核实际检查 {report['review_checks']} 项，失败 {len(report['failures'])} 项；原资格记录为 {qualification.get('checks')} 项、{len(original_failures)} 项失败，原 all_passed={qualification.get('all_passed')}。",
        "复核相容性与原资格是否通过分别记录；如原资格失败，不因日志相容而改写为通过。", "",
        "## 身份与方法", "", f"原始 JSON SHA256：`{report.get('input', {}).get('raw_sha256')}`。",
        f"冻结协议 SHA256：`{report.get('protocol', {}).get('sha256')}`。",
        f"复核脚本 SHA256：`{report['reviewer_sha256']}`。", "",
        "核对 11 件绑定输入及协议，ELF 仅解码后核对字节 SHA，没有加载。Q32 通过 little-endian u64 解包后独立转为二补码有符号数；能量按 Gram 的四项双重求和计算，线性余项枚举两个导数区间的四个角点。所有决策使用精确 Fraction；下表十进制只用于展示。", "",
        "## 全部八个非零目标", "",
        "| 基点 | d | 候选 (a,b) | 实际采用 (a,b) | 余项界 / abs(d) | 决策 |",
        "|---|---:|---|---|---:|---|"]
    for row in report["cases"]:
        candidate, applied = row["candidate"], row["applied"]
        reasons = ", ".join(row["reasons"])
        decision = row["status"] + ("：" + reasons if reasons else "")
        lines.append(f"| {row['family']} | {shown(row['d'])} | ({shown(candidate['a'])}, {shown(candidate['b'])}) | ({shown(applied['a'])}, {shown(applied['b'])}) | {shown(row['relative_response_bound'])} | {decision} |")
    lines += ["", f"从保存字节与余项门重新得到 {observed.get('accepted')} 个接受、{observed.get('rejected')} 个拒绝；另有 {observed.get('no_change')} 个零修改控制。拒绝行保留候选参数，实际采用参数保持基点。", "",
        "## 原生调用与恢复", "",
        f"保存的 native 调用共 {observed.get('native_calls')} 次，与 1+4A 核对；{observed.get('restored_pairs')} 个已接受合成参数对逐个核对回滚。",
        "核对包含 33 字节完整分配的 wrapper 拒绝、每个接受候选的 apply、stale、extent15 和 rollback。比较完整 before/after 字节、SHA、两个 u64 参数及完整返回字；高 32 位为 ABI 错误，ABI 成功时才解释低 32 位 Core 返回。写入后的实际 bytes 重新解码并重算同一余项和盒约束。", ""]
    environment, cost = report.get("qualification_environment", {}), report.get("qualification_cost", {})
    lines += ["## 环境、计数和费用", "",
        f"原记录 Python={environment.get('python')}，mpmath loaded={environment.get('mpmath_loaded_version')}、distribution={environment.get('mpmath_distribution_version')}，实际观察 working dps={environment.get('mpmath_working_dps_observed')}。",
        f"原资格计时段 wall={cost.get('total_wall_seconds')} 秒，CPU={cost.get('total_cpu_seconds')} 秒，进程峰值 RSS={cost.get('peak_rss_bytes')} bytes。保存的 ctypes 调用时间之和为 {observed.get('native_call_with_ctypes_ns_sum')} ns，已嵌套在该计时段内，不能重复相加。",
        "该计时段不含进程启动、最终 JSON 序列化、任务调度、传输或研发成本。两次基点解析 oracle、独立 MP 点控制和提案计算均实际计费；为零的是新非零 b 点的 forward、BP/GD、重新积分和真实 checkpoint 读写，不是整个实验没有计算。", "",
        "原语控制的保存增量与汇总计数相加核对；两族 oracle 计数与预先冻结的完整字典核对；14 个拒绝项核对异常类型及只增加入口计数、不产生 terms/isqrt/squaring 等工作。MP 字符串的区间包含关系只重新检查保存的数字，不补充独立高精度求值。", "",
        "## 结论范围", "",
        "接受提案的控制对象是固定 canonical reset 模型中的 M(new)−M(old) 对给定 d 的响应。目标是精确 M(old)+d，因此此处基值不确定性相消；没有测量新非零 b 点的 M。区间包含依据仍来自冻结的有理外包算法及已审推导，本复核未重算特殊函数或重新证明其误差界。",
        "HIA 在本次证据中完成了私有合成 16B 参数对的有条件替换、拒绝和恢复。没有实际生产 checkpoint 采用，没有并发 CAS 或崩溃原子性证明，也没有原任务 NDU 增益、泛化或大模型训练优势结论。",
        "本文件是已保存结果的独立校对，不是新样本、新资格或新的科学实验。原始结果和冻结源保持原字节。", ""]
    if report["failures"]:
        lines += ["## 本复核保留的失败", ""]
        lines += ["- " + row["name"] for row in report["failures"]]
        lines.append("")
    if qualification.get("failures"):
        lines += ["## 原资格失败记录", ""]
        lines += ["- " + str(row.get("name")) for row in qualification["failures"]]
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--expected-raw-sha256", required=True)
    parser.add_argument("--protocol", type=Path, default=PROTOCOL)
    parser.add_argument("--output-json", type=Path, default=RESEARCH / "DRIFT_WEIGHT_PROGRAM_RESULT_REVIEW.json")
    parser.add_argument("--output-md", type=Path, default=RESEARCH / "DRIFT_WEIGHT_PROGRAM_RESULT_REVIEW.zh.md")
    args = parser.parse_args()
    if args.output_json.resolve() == args.output_md.resolve() or any(p.exists() for p in (args.output_json, args.output_md)):
        parser.error("reports are create-only; choose two new distinct output paths")
    for path in (args.output_json, args.output_md):
        path.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema": "hepta.hcsn.drift-weight-saved-result-review.v1", "review_completed": False,
        "reviewer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reviewer_python": platform.python_version(), "check_records": [], "failures": [],
        "sources": [], "bases": [], "cases": [], "recomputed_qualification_flags": {},
        "review_work": {"new_oracle_evaluations": 0, "native_calls": 0, "backward": 0,
                        "new_scientific_runs": 0, "new_samples": 0}}
    review = Review(report)
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    with args.output_json.open("x", encoding="utf-8") as json_handle, args.output_md.open("x", encoding="utf-8") as md_handle:
        try:
            perform(args, report, review)
        except Exception as exc:
            report["exception"] = {"type": type(exc).__name__, "message": str(exc),
                "traceback": traceback.format_exc().replace(str(ROOT), "<repo>")}
            review.check("review/exception", False, report["exception"])
        report["review_checks"] = len(report["check_records"])
        report["review_consistent"] = report["review_completed"] and not report["failures"]
        report["scientific_success_confirmed"] = report["review_consistent"] and report.get("qualification", {}).get("all_passed") is True
        report["review_cost"] = {"wall_seconds_before_report_write": time.perf_counter() - started_wall,
                                "cpu_seconds_before_report_write": time.process_time() - started_cpu}
        json.dump(encode(report), json_handle, ensure_ascii=False, indent=2, allow_nan=False)
        json_handle.write("\n")
        md_handle.write(markdown(report))
    print(json.dumps({"review_checks": report["review_checks"], "review_failures": len(report["failures"]),
        "review_consistent": report["review_consistent"], "scientific_success_confirmed": report["scientific_success_confirmed"]}))
    return 0 if report["scientific_success_confirmed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
