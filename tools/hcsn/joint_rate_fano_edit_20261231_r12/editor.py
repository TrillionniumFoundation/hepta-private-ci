"""Draft bounded rate/Fano edit using the frozen R11 moment solver.

No computation occurs on import. run_edit is not yet admitted for execution.
The finite inverse domain is consumed as exact saved rational data.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
import traceback

DIRECTORY = "tools/hcsn/rate_variability_20261231_r11"
CORE_SHA = "cdf685c52bfc02a44bb315f861692807b25ec1ac0d7eff9dfe1dedd6eeb49623"
DOMAIN_SHA = "bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8"
DOMAIN_BYTES = 87413
DOMAIN_EXECUTION = "8638fa24-1314-44c0-b5e0-09f7e5cc66da"
DOMAIN_SOURCE_SHA = "08a451b0e1b329a95a023937b89ecb281fbcfed63da9edebbd52d794469aaee7"
ORIGINAL_SHA = "3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa"
ORIGINAL_EXECUTION = "8a0b0201-0ab9-41a2-a4cb-fc9592e2377a"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
POINT_C = F(-1944656781398585, 4503599627370496)
RATE_TARGET = F(21, 50)
REFRACTORY = F(1, 5)
RESET = F(17, 20)
C_RESIDUAL_GATE = F(1, 10**10)
MAX_BISECTION_POINTS = 18
SCIENCE_SECONDS = 180
LIMITS = {
    "solves": 20, "steps": 3140, "field_transform_terms": 36267,
    "coefficient_rounds": 401920, "recurrence_products": 9118560,
    "residual_products": 15543000, "queries": 20, "observations": 2,
    "point_attempts": 20, "bisection_points": 18, "stored_format_points": 2,
    "parameter_write_attempts": 4, "parameter_write_completions": 4, "control_attempts": 10,
}
DOMAIN_GATES = (
    "radius_positive", "drift_box_strict", "uniform_negative_drift",
    "signed_J_gap", "mean_positive", "normalized_domain_nonempty",
    "clock_rate_domain_nonempty",
)
FORMATS = (
    ("F64", "d", F(1, 10**9), F(1, 10**9)),
    ("F32", "f", F(1, 10**7), F(1, 10**7)),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    require(type(value) in (F, int, float, str), "Native finite real input required")
    require(type(value) is not float or math.isfinite(value), "Finite real input required")
    try:
        return F(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError("Finite rational input required") from error


def interval(value):
    require(type(value) in (tuple, list) and len(value) == 2, "Two endpoints required")
    lo, hi = map(rational, value)
    require(lo <= hi, "Ordered interval required")
    return lo, hi


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def reject_constant(text):
    raise ValueError("Nonfinite JSON constant: " + text)


@dataclass(frozen=True)
class Domain:
    drift: tuple
    rates: tuple
    normalized: tuple
    clock: tuple
    point_C: tuple
    derivative_lower: F
    sign: int


def bind_domain(raw):
    require(type(raw) is bytes and len(raw) == DOMAIN_BYTES, "Immutable saved domain bytes")
    require(hashlib.sha256(raw).hexdigest() == DOMAIN_SHA, "Fixed domain byte identity")
    data = json.loads(raw, parse_constant=reject_constant)
    require(data["schema"] == "hepta.hcsn.finite-inverse-domain.saved-arithmetic.v1"
            and data["execution_id"] == DOMAIN_EXECUTION
            and data["source_sha256"] == DOMAIN_SOURCE_SHA
            and data["input_sha256"] == ORIGINAL_SHA
            and data["accepted"] is True and data["status"] == "completed",
            "Successful fixed domain provenance")
    require(all(data[k] == 0 for k in (
        "new_ODE_solves", "new_financial_calls", "new_forward_calls",
        "optimization_calls", "new_root_calls", "parameter_fields_written")),
        "Saved domain must be the original arithmetic-only result")
    d = data["domain"]
    require(d["original_execution_id"] == ORIGINAL_EXECUTION
            and rational(d["point_c"]) == POINT_C and d["accepted"] is True
            and all(d["gates"].get(k) is True for k in DOMAIN_GATES),
            "Original finite-domain gates and fixed point")
    sign = d["J_sign"]
    require(type(sign) is int and sign in (-1, 1), "Strict signed monotonicity")
    answer = Domain(
        interval(d["drift_domain"]), interval(d["rate_domain"]),
        interval(d["normalized_target_domain"]), interval(d["active_clock_domain"]),
        interval(d["ideal_cv2_interval"]), rational(d["absolute_cv2_derivative_lower"]), sign)
    require(answer.drift[0] < POINT_C < answer.drift[1]
            and answer.derivative_lower > 0 and answer.clock == (F(1), F(3, 2)),
            "Declared strict drift domain and clock range")
    return answer


def target_admission(domain, rate, normalized):
    rate, normalized = rational(rate), rational(normalized)
    require(domain.rates[0] < rate < domain.rates[1], "Rate outside proven image interior")
    require(domain.normalized[0] < normalized < domain.normalized[1],
            "Normalized variance outside proven image interior")
    require(0 < rate*REFRACTORY < 1, "Positive active-period target required")
    return rate, normalized, normalized*(1-rate*REFRACTORY)**2


def fixed_target(domain):
    normalized = (domain.point_C[1] + domain.normalized[1])/2
    require(normalized > domain.point_C[1], "No strictly higher preselected target available")
    return target_admission(domain, RATE_TARGET, normalized)


def decision(box, target, sign):
    lo, hi = interval(box)
    target = rational(target)
    require(type(sign) is int and sign in (-1, 1), "Strict monotonicity sign")
    residual = max(abs(lo-target), abs(hi-target))
    if residual <= C_RESIDUAL_GATE:
        return "accept", residual
    if hi < target:
        return ("right" if sign > 0 else "left"), residual
    if lo > target:
        return ("left" if sign > 0 else "right"), residual
    return "unresolved", residual


def stored_drift(value, code, domain):
    require(code in ("d", "f"), "Fixed storage format required")
    value = rational(value)
    require(domain.drift[0] < value < domain.drift[1], "Proposal outside proven drift interior")
    packed = struct.pack("<"+code, float(value))
    actual = F(struct.unpack("<"+code, packed)[0])
    require(domain.drift[0] < actual < domain.drift[1], "Stored drift left proven interior")
    return actual, packed


class EditBudget:
    """Independent R12 budget; the frozen R11 global LIMITS is never changed."""
    def __init__(self, hook=None):
        self.started = time.perf_counter()
        self.hook = hook
        self.counts = {key: 0 for key in LIMITS}
        self.runs = []
        self.progress = {}
        self.rejections = []

    def tick(self, key, amount=1):
        require(type(amount) is int and amount >= 0 and key in LIMITS, "Budget operation")
        elapsed = time.perf_counter()-self.started
        if elapsed > SCIENCE_SECONDS or self.counts[key]+amount > LIMITS[key]:
            self.rejections.append(dict(operation=key, amount=amount,
                previous=self.counts[key], elapsed=elapsed))
            if elapsed > SCIENCE_SECONDS:
                raise TimeoutError("R12 fixed scientific time limit")
            raise RuntimeError("R12 operation limit: "+key)
        self.counts[key] += amount

    def emit(self, kind, record):
        if self.hook is not None:
            self.hook(kind, wire(record))

    def snapshot(self):
        return dict(limits=dict(LIMITS), counts=dict(self.counts),
                    elapsed_seconds=time.perf_counter()-self.started,
                    runs=self.runs, progress=self.progress, rejections=self.rejections)


def load_frozen_core(root):
    path = Path(root)/DIRECTORY/"variance_core.py"
    require(path.is_file() and not path.is_symlink(), "Regular frozen core required")
    source = path.read_bytes()
    require(hashlib.sha256(source).hexdigest() == CORE_SHA, "Frozen R11 core identity")
    spec = importlib.util.spec_from_file_location("_hcsn_joint_r12_variance_core", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(path.read_bytes() == source, "Core changed during import")
    return module, path, source


def normalized_box(core, query):
    boxes = query["ideal_intervals"]
    return core.mul(boxes["w"], core.positive_inverse(core.square_positive(boxes["r"])))


def point(core, field, c, budget, record, kind):
    c = rational(c)
    require(c.denominator & (c.denominator-1) == 0, "Actual dyadic drift required")
    require(kind in ("bisection", "stored_format"), "Fixed query kind")
    budget.tick("point_attempts")
    budget.tick("bisection_points" if kind == "bisection" else "stored_format_points")
    entry = dict(index=len(record["point_calls"]), kind=kind, c=c,
                 status="started", counts_before=dict(budget.counts))
    record["point_calls"].append(entry)
    budget.emit("edit_point_started", entry)
    try:
        solution = core.solve(field, c, budget)
        query = core.query(solution, RESET)
        box = normalized_box(core, query)
        entry.update(status="completed", query=query, normalized_interval=box,
                     counts_after=dict(budget.counts))
        budget.emit("edit_point_completed", entry)
        return solution, query, box
    except BaseException as error:
        entry.update(status="failed", counts_after=dict(budget.counts),
            error=dict(type=type(error).__name__, message=str(error),
                       traceback=traceback.format_exc()))
        budget.emit("edit_point_failed", entry)
        raise


def bisect(core, field, domain, target, budget, record):
    """Use rigorous image signs; no midpoint-sign guess when an interval overlaps."""
    lower, upper = domain.drift
    require(target > domain.point_C[1], "Frozen target must exceed the saved center interval")
    if domain.sign > 0:
        lower = POINT_C
    else:
        upper = POINT_C
    trace = []
    record["bisection"] = dict(full_domain=domain.drift, initial_bracket=(lower, upper),
        center_bound_reused_from=ORIGINAL_EXECUTION,
        target=target, trace=trace, status="started")
    for index in range(MAX_BISECTION_POINTS):
        proposed = (lower+upper)/2
        actual = F(float(proposed))
        require(lower < actual < upper, "Binary64 midpoint is not strictly inside bracket")
        step = dict(index=index, bracket_before=(lower, upper),
                    exact_midpoint=proposed, actual_c=actual, status="started")
        trace.append(step)
        solution, query, box = point(core, field, actual, budget, record, "bisection")
        action, residual = decision(box, target, domain.sign)
        step.update(status="evaluated", normalized_interval=box,
                    residual_upper=residual, action=action,
                    point_call_index=record["point_calls"][-1]["index"])
        del solution, query
        if action == "accept":
            record["bisection"].update(status="accepted", candidate_c=actual,
                residual_upper=residual, inverse_c_error_upper=residual/domain.derivative_lower,
                final_bracket=(lower, upper))
            budget.emit("bisection_completed", record["bisection"])
            return actual
        if action == "unresolved":
            record["bisection"]["status"] = "interval_information_insufficient"
            raise ValueError("Overlapping value interval has not passed the residual gate")
        if action == "left":
            upper = actual
        else:
            lower = actual
        step["bracket_after"] = (lower, upper)
        budget.emit("bisection_step", step)
    record["bisection"]["status"] = "fixed_iteration_limit"
    raise RuntimeError("Fixed eighteen-point bisection limit reached")


def write_bytes(path, raw, budget, file_records, purpose):
    """Record a write attempt separately from fsync/readback completion."""
    require(purpose in ("proposal", "qualified_copy"), "Fixed file purpose")
    path = Path(path)
    entry = dict(index=len(file_records), path=path.name, purpose=purpose,
        status="started", expected_bytes=len(raw),
        expected_sha256=hashlib.sha256(raw).hexdigest(),
        opened=False, bytes_written=0, flush_completed=False,
        fsync_completed=False, readback_completed=False, verified_complete=False)
    file_records.append(entry)
    try:
        budget.tick("parameter_write_attempts")
        entry["attempt_count"] = budget.counts["parameter_write_attempts"]
        budget.emit("parameter_write_started", entry)
        with path.open("xb") as handle:
            entry["opened"] = True
            entry["bytes_written"] = handle.write(raw)
            require(entry["bytes_written"] == len(raw), "Short parameter write")
            handle.flush()
            entry["flush_completed"] = True
            os.fsync(handle.fileno())
            entry["fsync_completed"] = True
        stored = path.read_bytes()
        entry["readback_completed"] = True
        entry.update(bytes=len(stored), sha256=hashlib.sha256(stored).hexdigest(),
                     hex=stored.hex())
        require(stored == raw, "Parameter bytes differ after storage")
        entry.update(status="completed", verified_complete=True)
        # Completion is an observed effect: count it even if a later time gate fails.
        budget.counts["parameter_write_completions"] += 1
        entry["completion_count"] = budget.counts["parameter_write_completions"]
        require(entry["completion_count"] <= LIMITS["parameter_write_completions"],
                "Completed parameter-write limit")
        budget.emit("parameter_write_completed", entry)
        budget.tick("solves", 0)
        return entry
    except BaseException as error:
        entry.update(status=("completed_but_later_rejected" if entry["verified_complete"]
                             else "failed"),
            error=dict(type=type(error).__name__, message=str(error),
                       traceback=traceback.format_exc()))
        if entry["opened"]:
            try:
                partial = path.read_bytes()
                entry["partial_after_failure"] = dict(bytes=len(partial),
                    sha256=hashlib.sha256(partial).hexdigest(), hex=partial.hex())
            except BaseException as partial_error:
                entry["partial_read_error"] = dict(type=type(partial_error).__name__,
                                                   message=str(partial_error))
        try:
            budget.emit("parameter_write_failed", entry)
        except BaseException as event_error:
            entry["failure_event_error"] = str(event_error)
        raise


def residual_upper(box, target):
    lo, hi = interval(box)
    target = rational(target)
    return max(abs(lo-target), abs(hi-target))


def store_format(core, field, domain, candidate, targets, budget, record, output, specification):
    name, code, rate_gate, fano_gate = specification
    actual_c, c_bytes = stored_drift(candidate, code, domain)
    entry = dict(format=name, proposed_c=candidate, actual_c=actual_c,
                 c_bytes_hex=c_bytes.hex(), status="started",
                 rate_error_gate=rate_gate, fano_error_gate=fano_gate)
    record["formats"].append(entry)
    budget.emit("stored_format_started", entry)
    solution, row, c_box = point(core, field, actual_c, budget, record, "stored_format")
    mean_box = interval(row["ideal_intervals"]["r"])
    require(mean_box[0] > 0, "Positive mean required for direct clock edit")
    mean_midpoint = sum(mean_box, F(0))/2
    rate_target, normalized_target, fano_target = targets
    proposed_s = (1/rate_target-REFRACTORY)/mean_midpoint
    entry.update(mean_interval=mean_box, proposed_s=proposed_s,
                 normalized_interval=c_box, point_call_index=record["point_calls"][-1]["index"])
    require(domain.clock[0] < proposed_s < domain.clock[1], "Proposed clock outside proven interior")
    raw = struct.pack("<2"+code, float(actual_c), float(proposed_s))
    entry["proposed_storage_hex"] = raw.hex()
    info = write_bytes(Path(output)/("PROPOSED_"+name+".bin"), raw, budget,
                       record["parameter_files"], "proposal")
    entry["storage"] = info
    stored = (Path(output)/info["path"]).read_bytes()
    read_c, read_s = map(F, struct.unpack("<2"+code, stored))
    require(stored[:len(c_bytes)] == c_bytes and read_c == actual_c,
            "Stored c does not match the fresh moment solve")
    require(domain.clock[0] < read_s < domain.clock[1], "Stored clock left proven interior")
    require(domain.drift[0] < read_c < domain.drift[1], "Stored drift left proven interior")
    entry.update(stored_c=read_c, stored_s=read_s)
    observed = core.observables(solution, row, read_s)
    entry["observation"] = observed
    rate_error = residual_upper(observed["ideal_intervals"]["rate"], rate_target)
    fano_error = residual_upper(observed["ideal_intervals"]["fano"], fano_target)
    normalized_error = residual_upper(observed["ideal_intervals"]["cv2"], normalized_target)
    gates = dict(stored_drift_same_as_query=read_c == row["c"],
                 stored_pair_inside_domain=domain.drift[0] < read_c < domain.drift[1]
                     and domain.clock[0] < read_s < domain.clock[1],
                 actual_rate=rate_error <= rate_gate, actual_fano=fano_error <= fano_gate)
    entry.update(status="accepted" if all(gates.values()) else "rejected",
                 accepted=all(gates.values()), checks=gates,
                 rate_error_upper=rate_error, fano_error_upper=fano_error,
                 normalized_error_upper=normalized_error,
                 inverse_c_error_upper=normalized_error/domain.derivative_lower)
    budget.emit("stored_format_completed", entry)
    return entry


def arithmetic_controls(domain, budget):
    """Ten predeclared non-oracle controls, including storage and interval ambiguity."""
    class CustomReal:
        conversions = 0
        def __float__(self):
            self.conversions += 1
            return 0.42

    custom = CustomReal()
    rate, normalized, _ = fixed_target(domain)
    narrow = Domain(
        (F(1, 2)+F(1, 2**27), F(1, 2)+F(3, 2**27)),
        domain.rates, domain.normalized, domain.clock, domain.point_C,
        domain.derivative_lower, domain.sign)
    tests = [
        ("complex_rate", lambda: target_admission(domain, complex(0.42, 1), normalized)),
        ("nan_rate", lambda: target_admission(domain, float("nan"), normalized)),
        ("bool_rate", lambda: target_admission(domain, True, normalized)),
        ("sequence_normalized", lambda: target_admission(domain, rate, [normalized])),
        ("rate_boundary", lambda: target_admission(domain, domain.rates[1], normalized)),
        ("normalized_boundary", lambda: target_admission(domain, rate, domain.normalized[1])),
        ("custom_real", lambda: target_admission(domain, custom, normalized)),
        ("wrong_saved_domain", lambda: bind_domain(b"invalid")),
        ("F32_leaves_narrow_domain", lambda: stored_drift(
            sum(narrow.drift, F(0))/2, "f", narrow)),
    ]
    records = []
    for name, function in tests:
        budget.tick("control_attempts")
        record = dict(name=name, status="started")
        records.append(record)
        budget.emit("control_started", record)
        try:
            function()
        except ValueError as error:
            record.update(status="rejected_as_required", passed=True, message=str(error))
        else:
            record.update(status="unexpected_acceptance", passed=False)
        budget.emit("control_completed", record)
    budget.tick("control_attempts")
    action, residual = decision((normalized-1, normalized+1), normalized, domain.sign)
    records.append(dict(name="wide_overlapping_interval", action=action,
        residual=residual, passed=action == "unresolved"))
    require(custom.conversions == 0, "Unsupported numeric input was converted")
    require(all(row["passed"] for row in records), "Predeclared arithmetic control failed")
    return dict(records=records, custom_real_conversions=custom.conversions,
                new_scientific_oracle_calls=0, passed=True)


def run_edit(repo_root, raw_field, raw_domain, output, hook):
    """Perform one fixed target edit after an external wrapper's execution gate.

    The caller must persist hook events and bind this source, the core, inputs,
    and process resource contract. This draft has no CLI or execution wrapper.
    """
    require(callable(hook), "A persistent raw-event hook is required")
    require(type(raw_field) is bytes and type(raw_domain) is bytes,
            "Independent immutable input bytes required")
    output = Path(output)
    require(not output.exists(), "A fresh edit output directory is required")
    output.mkdir(parents=False)
    sys.set_int_max_str_digits(20000)
    source_path = Path(__file__)
    source_before = source_path.read_bytes()
    budget = EditBudget(hook)
    core_path = core_source = None
    record = dict(schema="hepta.hcsn.joint-rate-fano-edit.draft.v1",
        accepted=False, status="started", point_calls=[], formats=[], parameter_files=[],
        target_rule="r*=21/50; C*=(point_C_hi+proven_domain_C_hi)/2",
        raw_field_sha256=hashlib.sha256(raw_field).hexdigest(),
        saved_domain_sha256=hashlib.sha256(raw_domain).hexdigest(),
        source_sha256_before=hashlib.sha256(source_before).hexdigest(),
        new_raw_HX_calls=0, new_HX_field_builds=0, new_stochastic_paths=0,
        finite_difference_calls=0, backprop_calls=0, gradient_descent_calls=0,
        target_candidates=1, qualified_copies_written=0, runtime_adopted=False)
    try:
        budget.emit("edit_started", dict(source_sha256=record["source_sha256_before"],
            raw_field_sha256=record["raw_field_sha256"],
            saved_domain_sha256=record["saved_domain_sha256"]))
        require(record["raw_field_sha256"] == FIELD_SHA and len(raw_field) == 6858811,
                "Original saved FIELD identity")
        domain = bind_domain(raw_domain)
        targets = fixed_target(domain)
        record["domain"] = dict(drift=domain.drift, rates=domain.rates,
            normalized=domain.normalized, clock=domain.clock, point_C=domain.point_C,
            derivative_lower=domain.derivative_lower, sign=domain.sign)
        record["targets"] = dict(rate=targets[0], normalized=targets[1], fano=targets[2])
        budget.emit("target_admitted", record["targets"])
        record["controls"] = arithmetic_controls(domain, budget)
        core, core_path, core_source = load_frozen_core(repo_root)
        record["core_source_sha256"] = hashlib.sha256(core_source).hexdigest()
        record["field_preparation_attempts"] = 1
        field = core.financial_field(raw_field, budget)
        record["field_preparation_completed"] = 1
        candidate = bisect(core, field, domain, targets[1], budget, record)
        for specification in FORMATS:
            store_format(core, field, domain, candidate, targets, budget, record, output, specification)
        require(len(record["formats"]) == 2, "Both fixed storage formats must be evaluated")
        require(all(row["accepted"] for row in record["formats"]),
                "Stored-format error gate failed; no retargeting")
        require(core_path.read_bytes() == core_source
                and source_path.read_bytes() == source_before, "Source changed before adoption")
        for row in record["formats"]:
            raw = (output/row["storage"]["path"]).read_bytes()
            require(hashlib.sha256(raw).hexdigest() == row["storage"]["sha256"],
                    "Proposed parameter bytes changed")
            row["qualified_storage"] = write_bytes(output/("QUALIFIED_"+row["format"]+".bin"),
                raw, budget, record["parameter_files"], "qualified_copy")
        budget.tick("solves", 0)
        record.update(accepted=True, status="completed")
    except BaseException as error:
        record.update(accepted=False, status="failed",
            error=dict(type=type(error).__name__, message=str(error),
                       traceback=traceback.format_exc()))
    finally:
        record["budget"] = budget.snapshot()
        record["qualified_copies_written"] = sum(row["purpose"] == "qualified_copy"
            and row["verified_complete"] for row in record["parameter_files"])
        record["runtime_adopted"] = False
        try:
            source_after = source_path.read_bytes()
            record["source_sha256_after"] = hashlib.sha256(source_after).hexdigest()
            require(source_after == source_before, "Editor changed during execution")
            if core_path is not None:
                require(core_path.read_bytes() == core_source, "Frozen core changed during execution")
            record["sources_unchanged"] = True
        except BaseException as error:
            record.update(accepted=False, status="postflight_failed",
                          postflight_error=dict(type=type(error).__name__, message=str(error)))
        record["parameter_fields_valid_for_use"] = record["accepted"] is True
        try:
            budget.emit("edit_terminal", dict(accepted=record["accepted"], status=record["status"],
                                              counts=dict(budget.counts)))
        except BaseException as error:
            record.update(accepted=False, status="journal_finalization_failed",
                          parameter_fields_valid_for_use=False,
                          journal_error=dict(type=type(error).__name__, message=str(error)))
        for row in record["parameter_files"]:
            row["eligible_for_use"] = (record["accepted"] is True
                and row["purpose"] == "qualified_copy" and row["verified_complete"])
        with (output/"EDIT_RESULTS.json").open("x", encoding="utf-8") as handle:
            json.dump(wire(record), handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
    return record
