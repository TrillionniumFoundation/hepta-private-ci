"""Fixed new pure qualification. Every returned value precedes its assertions."""
from collections import Counter
from fractions import Fraction as Q
import traceback
import text_interpolation_candidate as candidate
import text_qualification_fixtures as fixture
import text_qualification_reference as reference

class RetainerFault(RuntimeError):
    pass

class Stage:
    def __init__(self, harness, call_id, operation, inject=None):
        self.harness, self.call_id, self.operation, self.inject = harness, call_id, operation, inject
        self.events = []
        self.last_counts = None
        self.received = self.retained = 0
    def __call__(self, name, value):
        self.received += 1
        capture = self.harness.retain("CANDIDATE_STAGE_RETURN", {
            "call_id": self.call_id, "operation": self.operation, "stage": name,
            "actual_return": value, "injection_scheduled_after_retention": name == self.inject})
        self.retained += 1
        self.harness.stage_count += 1
        row = {"stage": name, "capture": capture, "returned_to_candidate": False}
        self.events.append(row)
        if name not in ("rounding_input", "interpolation_input") and type(value) is dict and type(value.get("counts")) is dict:
            self.last_counts = value["counts"]
        if name == self.inject:
            raise RetainerFault("Fixed callback exception after complete gram retention")
        self.harness.check()
        row["returned_to_candidate"] = True
    def prefix(self):
        return {"received": self.received, "retained": self.retained,
                "events": tuple(dict(x) for x in self.events),
                "last_observed_named_counts": self.last_counts}

class Harness:
    def __init__(self, retain, check):
        self.retain, self.check = retain, check
        self.requests = Counter(); self.returns = Counter(); self.refusals = Counter()
        self.exception_types = Counter()
        self.serial = 0; self.groups = []; self.named_work = []; self.stage_count = 0
    def call(self, operation, name, request, thunk, *, inject=None, extra_prefix=None):
        self.check(); self.serial += 1
        call_id = self.serial
        stage = Stage(self, call_id, operation, inject)
        self.requests[operation] += 1
        req = self.retain("REQUEST", {"call_id": call_id, "operation": operation,
                                     "name": name, "input": request})
        try:
            value = thunk(stage)
        except BaseException as error:
            prefix = stage.prefix()
            if extra_prefix is not None:
                prefix["complete_extra_prefix"] = extra_prefix()
            detail = {"call_id": call_id, "operation": operation, "name": name,
                      "request_capture": req, "type": type(error).__name__, "message": str(error),
                      "traceback": traceback.format_exc(), "details": getattr(error, "details", None),
                      "prefix": prefix}
            capture = self.retain("EXCEPTION_BEFORE_ASSERT", detail)
            self.refusals[operation] += 1; self.exception_types[type(error).__name__] += 1
            if type(error) not in (candidate.CandidateFailure, RetainerFault, ValueError):
                raise
            observed = stage.last_counts
            if observed is not None: self.named_work.append({"call_id": call_id, **observed})
            return {"returned": False, "error": error, "original": detail, "capture": capture,
                    "stage": stage, "call_id": call_id}
        prefix = stage.prefix()
        if extra_prefix is not None:
            prefix["complete_extra_prefix"] = extra_prefix()
        capture = self.retain("RETURN_BEFORE_ASSERT", {"call_id": call_id, "operation": operation,
            "name": name, "request_capture": req, "value": value, "prefix": prefix})
        self.returns[operation] += 1
        observed = stage.last_counts
        if observed is not None: self.named_work.append({"call_id": call_id, **observed})
        return {"returned": True, "value": value, "capture": capture, "stage": stage, "call_id": call_id}
    def group(self, name, checks, evidence, values=None):
        row = {"name": name, "passed": all(x is True for x in checks.values()), "checks": checks,
               "evidence": tuple(evidence), "comparison": values}
        self.retain("GROUP_RETURN_BEFORE_ASSERT", row)
        self.groups.append(row)
        if not row["passed"]: raise AssertionError("Fixed group failed: " + name)
        self.check()
    def require_return(self, row):
        if not row["returned"]:
            raise row["error"]
        return row["value"]

def request(case):
    return {"feature_words": case["words"], "labels": case["labels"], "position": case["position"]}

def exact_call(h, case, name=None, inject=None):
    return h.call("exact", name or case.get("name", "exact"), request(case),
        lambda keep: candidate.exact_plan(case["words"], case["labels"], case["position"], retain=keep),
        inject=inject)

def rounded_call(h, plan, name):
    return h.call("rounded", name, plan,
                  lambda keep: candidate.rounded_plan(plan, retain=keep))

def word_matrix(value):
    rows = value["edited_rows"]
    if type(rows) is not tuple or len(rows) != 94:
        raise ValueError("All94 actual edited rows")
    return tuple(tuple(rows[c]["weight16_words"][k] if k < 16 else rows[c]["bias_word"]
                       for c in range(94)) for k in range(17))

def audit_regular(case, exact, rounded):
    wanted = reference.closed_form(case["epsilon"], case["alpha"])
    words = word_matrix(rounded)
    actual_logits = reference.affine_from_words(case["words"], words)
    physical = tuple((row["ascii"], row["flattened_output_row"], len(row["weight16_words"]))
                     for row in rounded["edited_rows"])
    wanted_physical = tuple((c + 33, 257 * case["position"] + c + 33, 16) for c in range(94))
    margins = tuple(min(actual_logits[i][case["labels"][i] - 33] - actual_logits[i][c]
                        for c in range(94) if c != case["labels"][i] - 33) for i in range(8))
    checks = {
        "exact_status": exact["status"] == "EXACT_REAL_PROPOSAL",
        "all1598_exact_parameters_match_closed_form": exact["matrix17x94"] == wanted["matrix17x94"],
        "exact_alpha": exact["alpha"] == wanted["alpha"],
        "all752_exact_logits": exact["exact_logits"] == wanted["exact_logits"],
        "all1598_converted_words": words == wanted["converted_matrix_words"],
        "independent_converted_logits": actual_logits == wanted["converted_logits"],
        "all8_positive_margins": margins == (wanted["converted_margin"],) * 8
            and rounded["exact_margin_of_converted_words"] == margins and min(margins) > 0,
        "real16plus1_ASCII94_layout": physical == wanted_physical and rounded["parameter_words"] == 1598,
        "original_box": all(abs(x) <= 4 for row in exact["matrix17x94"] for x in row),
        "unadopted_only": rounded["candidate_adopted"] is False
            and rounded["owner_constructed"] is False and rounded["actual_head_or_codec_called"] is False
            and rounded["machine_roundoff_enclosure_provided"] is False,
        "not_model_source_authentication": exact["source_authentication_performed"] is False
            and rounded["source_authentication_performed"] is False,
        "explicit_named_work_bounds": exact["counts"]["completed"] <= 34599
            and rounded["named_arithmetic"]["completed"] <= 51880,
    }
    if case["epsilon"] == Q(1, 64):
        checks["common_scale_hits_original_box"] = exact["alpha"] == Q(1, 2) and wanted["maximum_absolute_weight"] == 4
    if case["epsilon"] == Q(3, 4):
        checks["non_dyadic_margin_exact_formula"] = wanted["converted_margin"] == Q(1) - Q(1, 1 << 54)
    return {"checks": checks, "expected": wanted, "actual_converted_matrix_words": words,
            "actual_converted_logits": actual_logits, "actual_margins": margins,
            "physical_layout": physical, "source_solver_called_by_reference": False}

def run(retain, check):
    h = Harness(retain, check)
    base_plan = None
    cases = fixture.regular_cases()
    for case in cases:
        ex = exact_call(h, case); exact = h.require_return(ex)
        ro = rounded_call(h, exact, case["name"]); rounded = h.require_return(ro)
        ref = h.call("reference", case["name"], {"case": case, "exact": exact, "rounded": rounded},
                     lambda keep: audit_regular(case, exact, rounded))
        comparison = h.require_return(ref)
        h.group(case["name"], comparison["checks"], (ex["capture"], ro["capture"], ref["capture"]),
                {"alpha": exact["alpha"], "margins": comparison["actual_margins"]})
        if base_plan is None: base_plan = exact

    singular = fixture.singular_case()
    sr = exact_call(h, singular, fixture.GROUP_NAMES[3]); sv = h.require_return(sr)
    h.group(fixture.GROUP_NAMES[3], {
        "construction_nonadoption": sv["status"] == "NOT_FULL_ROW_RANK_FOR_THIS_CONSTRUCTION",
        "exact_rank_one_fixture": sv["gram"] == tuple((Q(1),) * 8 for _ in range(8))
            and sv["first_missing_pivot"] == 1,
        "not_false_classification_infeasibility": sv["shared_label_infeasibility_proven"] is False,
        "known_feasible_constant_label": singular["labels"] == (33,) * 8
            and singular["simple_feasible_bias_for_class33"] == 1,
        "no_owner_or_model": sv["model_or_codec_executed"] is False and sv["owner_constructed"] is False,
    }, (sr["capture"],), {"rank_witness": "All eight augmented rows equal (0,...,0,1)"})

    underflow = fixture.underflow_witness()
    ur = rounded_call(h, underflow, fixture.GROUP_NAMES[4]); uv = h.require_return(ur)
    h.group(fixture.GROUP_NAMES[4], {
        "genuine_positive_exact_input_margin": underflow["alpha"] == Q(1, 1 << 1074),
        "collapse_reported": uv["status"] == "ROUNDING_MARGIN_NOT_PRESERVED",
        "all8_margins_zero": uv["exact_margin_of_converted_words"] == (Q(),) * 8,
        "all1598_converted_values_zero": all(float.fromhex(x) == 0.0 for row in word_matrix(uv) for x in row),
        "signed_zero_words_preserved": word_matrix(uv) == tuple(tuple("-0x0.0p+0" if x < 0 else "0x0.0p+0"
            for x in row) for row in underflow["matrix17x94"]),
        "negative_and_positive_zero_counts": sum(x == "-0x0.0p+0" for row in word_matrix(uv) for x in row) == 28
            and sum(x == "0x0.0p+0" for row in word_matrix(uv) for x in row) == 1570,
        "all_conversions_paid": uv["conversion_returns"] == 1598,
        "no_adoption": uv["candidate_adopted"] is False and uv["desired_real_winners"] is False,
    }, (ur["capture"],), {"not_claimed_exact_plan_output": True})

    quota_holder = {}
    def quota(keep):
        work = candidate.Work(keep); values = []
        quota_holder.update(work=work, values=values)
        for i in range(candidate.MAX_ARITHMETIC + 1):
            if i % 256 == 0: check()
            values.append(work.op("add", Q(), Q()))
        return {"unexpected_complete": True}
    qr = h.call("work", "named_arithmetic_limit", {"attempts": 65537, "op": "add", "a": Q(), "b": Q()},
        quota, extra_prefix=lambda: {"counts": quota_holder["work"].counts(),
                                    "all_completed_returns": tuple(quota_holder["values"])})
    bit_holder = {}
    def oversized(keep):
        work = candidate.Work(keep); bit_holder["work"] = work
        return work.op("mul", Q(1 << (candidate.MAX_BITS - 1)), Q(2))
    br = h.call("work", "post_operation_bit_limit",
        {"a": Q(1 << 65535), "b": Q(2), "op": "mul"}, oversized,
        extra_prefix=lambda: {"counts": bit_holder["work"].counts()})
    qd = qr.get("original", {}).get("details", {})
    bd = br.get("original", {}).get("details", {})
    h.group(fixture.GROUP_NAMES[5], {
        "quota_expected_type": not qr["returned"] and type(qr["error"]) is candidate.CandidateFailure,
        "quota_attempt_before_refusal": qd.get("operation_executed") is False
            and qd.get("counts", {}).get("attempted") == 65537
            and qd.get("counts", {}).get("completed") == 65536,
        "all_paid_quota_returns_preserved": len(quota_holder["values"]) == 65536
            and all(x == 0 for x in quota_holder["values"]),
        "bit_expected_type": not br["returned"] and type(br["error"]) is candidate.CandidateFailure,
        "oversized_result_really_computed": bd.get("operation_executed") is True
            and bd.get("returned") == Q(1 << 65536)
            and bd.get("counts", {}).get("attempted") == bd.get("counts", {}).get("completed") == 1,
    }, (qr["capture"], br["capture"]), {"post_result_bits": 65537, "limits_unchanged": True})

    fault = exact_call(h, cases[0], fixture.GROUP_NAMES[6], inject="gram_return")
    prefix = fault.get("original", {}).get("prefix", {})
    h.group(fixture.GROUP_NAMES[6], {
        "original_callback_exception_propagates": not fault["returned"] and type(fault["error"]) is RetainerFault,
        "both_received_returns_preserved": prefix.get("received") == prefix.get("retained") == 2,
        "no_later_stage": tuple(x["stage"] for x in prefix.get("events", ()))
            == ("interpolation_input", "gram_return"),
        "gram_computation_paid": prefix.get("last_observed_named_counts", {}).get("completed") == 2176,
        "failing_callback_not_marked_returned": prefix.get("events", ({},))[-1].get("returned_to_candidate") is False,
    }, (fault["capture"],), {"fault_kind": "Injected callback exception after complete original gram save; not an OS failure"})

    tampered = dict(base_plan)
    altered = [list(row) for row in tampered["matrix17x94"]]
    altered[0][fixture.LABELS[0] - 33] += Q(1, 8)
    tampered["matrix17x94"] = tuple(tuple(row) for row in altered)
    tr = rounded_call(h, tampered, "forged_exact_witness")
    invalid = dict(cases[0]); invalid["labels"] = (True,) + fixture.LABELS[1:]
    ir = exact_call(h, invalid, "boolean_label")
    h.group(fixture.GROUP_NAMES[7], {
        "forged_complete_witness_rejected": not tr["returned"] and type(tr["error"]) is ValueError,
        "actual_complete_witness_check_paid": tr["stage"].last_counts["completed"] == 25568,
        "boolean_label_rejected": not ir["returned"] and type(ir["error"]) is ValueError,
        "invalid_label_no_named_arithmetic": ir["stage"].last_counts is None,
        "invalid_input_original_saved": tuple(x["stage"] for x in ir["stage"].events) == ("interpolation_input",),
    }, (tr["capture"], ir["capture"]), {"no_status_string_or_public_dict_trusted": True})

    completed = sum(x["completed"] for x in h.named_work)
    attempted = sum(x["attempted"] for x in h.named_work)
    result = {"passed": True, "groups": tuple(h.groups),
        "actual_counts": {"groups": len(h.groups), "public_requests": dict(h.requests),
            "public_returns": dict(h.returns), "public_refusals": dict(h.refusals),
            "exception_types": dict(h.exception_types), "normal_reference_calls": 3,
            "candidate_stage_returns": h.stage_count, "new_models": 0, "bank_reads": 0, "old_qualification_replays": 0},
        "named_arithmetic": {"calls": tuple(h.named_work), "attempted": attempted, "completed": completed,
            "declared_completion_upper_bound": 407014, "declared_attempt_upper_bound": 407015,
            "reference_and_fixture_arithmetic_not_in_Work": True,
            "not_all_integer_or_hardware_operations": True},
        "exact_reference_method": "Closed orthogonal-column formula plus independent direct affine audit",
        "actual_f64_words_only_not_BLAS": True, "actual_features_or_targets_read": False,
        "owner_constructed": False, "candidate_adopted": False}
    retain("QUALIFICATION_RETURN_BEFORE_ASSERT", result)
    if completed > 407014 or attempted > 407015:
        raise AssertionError("Fixed named arithmetic bound")
    return result
