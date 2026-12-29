"""One fixed arithmetic qualification; every call is retained before checks."""
from fractions import Fraction as F
import importlib.util
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]).resolve()


def load_source(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ce = load_source("qualified_action_ce_intervals", ROOT / "source/action_ce_intervals.py")
bounds = load_source("frozen_action_ce_bounds", ROOT / "source/action_ce_error_bounds.py")
events = (OUT / "CALLS.jsonl").open("x", encoding="utf-8")
checks = []
calls = 0
completed_groups = []
ALL = (True,) * 5
STOP = (True, False, False, False, False)
ZERO = (F(),) * 5


def projection(value):
    if type(value) is float:
        return {"$rejected_float_binary64": struct.pack(">d", value).hex()}
    if type(value) is tuple:
        return {"$tuple": [projection(v) for v in value]}
    if type(value) is dict:
        return {k: projection(v) for k, v in value.items()}
    return ce.project_exact(value)


def event(payload):
    events.write(json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n")
    events.flush()
    os.fsync(events.fileno())


def call(label, function, *args, expected_exception=None, **kwargs):
    global calls
    calls += 1
    identity = calls
    event({"kind": "intent", "call": identity, "label": label,
           "function": function.__name__, "args": projection(args),
           "kwargs": projection(kwargs),
           "expected_exception": (expected_exception.__name__
                                  if expected_exception else None)})
    try:
        value = function(*args, **kwargs)
    except Exception as exc:
        event({"kind": "exception", "call": identity,
               "exception_type": type(exc).__name__, "message": str(exc)})
        if expected_exception is not None and type(exc) is expected_exception:
            return type(exc).__name__
        raise
    event({"kind": "return", "call": identity, "value": projection(value)})
    if expected_exception is not None:
        raise AssertionError(label + " unexpectedly returned")
    return value


def check(label, condition):
    record = {"label": label, "passed": bool(condition)}
    checks.append(record)
    event({"kind": "check", **record})
    if not condition:
        raise AssertionError(label)


def exact(interval, value):
    return interval.lo == value == interval.hi


def contains(interval, value):
    return interval.lo <= value <= interval.hi


def overlap(left, right, shift=F()):
    return max(left.lo, right.lo - shift) <= min(left.hi, right.hi - shift)


def evaluate(label, q, logs, errors=ZERO, allowed=ALL):
    return call(label, ce.action_ce_intervals, values=q, log_masses=logs,
                errors=errors, allowed=allowed)


# C01: exact singleton law and a genuinely singleton comparator menu.
c1 = evaluate("C01.singleton_stop", (F(3, 10),) + ZERO[1:],
              (F(), None, None, None, None), (F(1, 5),) + ZERO[1:], STOP)
check("C01.normalized_and_raw_exact", exact(c1["normalized_ce"], F(3, 10))
      and exact(c1["raw_ce"], F(3, 10)))
check("C01.gap_zero_error_exact", exact(c1["policy_gap"], F())
      and exact(c1["posterior_error_envelope"], F(1, 5)))
c1b = call("C01.singleton_reference_bound", bounds.node_envelope,
           critic_residual=F(3), policy_gap_upper=c1["policy_gap"].hi,
           action_error_star=(F(1, 5),) + ZERO[1:],
           action_error_policy=(F(1, 10),) + ZERO[1:],
           allowed=STOP, support=STOP, common_fee_error=F(1, 100))
check("C01.same_stop_true_regret_zero", c1b["direct_regret_upper"] == 0)
completed_groups.append("C01")

# C02: equal values but raw mass is five, not one.
c2 = evaluate("C02.five_equal_values_raw_mass", (F(3, 8),) * 5,
              ZERO, (F(1, 7),) * 5)
ln5 = call("C02.log_five_reference", ce.log_point, F(5))
check("C02.normalized_constant", exact(c2["normalized_ce"], F(3, 8)))
check("C02.raw_mass_offset_retained", c2["raw_log_mass_offset"].lo > 0
      and c2["raw_ce"].hi < F(3, 8))
check("C02.raw_identity", contains(ce.Interval(
    c2["raw_ce"].lo + c2["raw_log_mass_offset"].lo,
    c2["raw_ce"].hi + c2["raw_log_mass_offset"].hi), F(3, 8)))
check("C02.uniform_error_exact", exact(c2["posterior_error_envelope"], F(1, 7)))
completed_groups.append("C02")

# C03: exact real softmax expression supplied as UNNORMALIZED fixed logs.
q3 = (F(-1, 4), F(), F(1, 4), F(1, 2), F(3, 4))
l3 = tuple(4 * q for q in q3)
e3 = tuple(F(k, 20) for k in range(5))
c3 = evaluate("C03.fixed_log_ideal_softmax", q3, l3, e3)
check("C03.center_posterior_uniform", all(
    contains(w, F(1, 5)) for w in c3["center_posterior_weights"]))
check("C03.policy_gap_strict_positive", c3["policy_gap"].lo > 0)
check("C03.gap_below_log_five_over_four", c3["policy_gap"].hi < ln5.lo / 4)
check("C03.nonuniform_box_Jensen_strict", c3["posterior_error_envelope"].lo > F(1, 10)
      and c3["posterior_error_envelope"].hi < F(1, 5))
shift = F(7, 16)
c3s = evaluate("C03.fixed_policy_value_translation", tuple(q + shift for q in q3), l3, e3)
check("C03.logs_unchanged", c3s["log_masses"] == c3["log_masses"])
check("C03.CE_translation", overlap(c3["normalized_ce"], c3s["normalized_ce"], shift))
check("C03.gap_and_envelope_translation_invariant",
      overlap(c3["policy_gap"], c3s["policy_gap"])
      and overlap(c3["posterior_error_envelope"], c3s["posterior_error_envelope"]))
completed_groups.append("C03")

# C04: only policy support is Stop; comparator retains a valuable continuation.
c4 = evaluate("C04.stop_support_full_menu", (F(), F(1), F(), F(), F()),
              (F(), None, None, None, None))
check("C04.opportunity_gap_exact_one", exact(c4["policy_gap"], F(1)))
c4b = call("C04.action_CE_bound_bridge", bounds.node_envelope,
           critic_residual=F(7), policy_gap_upper=c4["policy_gap"].hi,
           action_error_star=(F(1, 100), F(1, 5), F(), F(), F()),
           action_error_policy=(F(1, 100), F(99), F(), F(), F()),
           allowed=ALL, support=STOP, common_fee_error=F(3, 100))
check("C04.optimal_future_kept_policy_future_removed",
      c4b["optimal_action_error"] == F(1, 5)
      and c4b["policy_action_error"] == F(1, 100)
      and c4b["direct_regret_upper"] == F(121, 100))
check("C04.current_residual_and_common_fee_cancel",
      c4b["symmetric_regret_upper"] - c4b["direct_regret_upper"] == F(703, 50))
completed_groups.append("C04")

# C05: negative raw-log mass offset can make raw value exceed normalized max.
c5 = evaluate("C05.negative_mass_offset", (F(1, 5),) + ZERO[1:],
              (F(-2), None, None, None, None), allowed=STOP)
check("C05.normalized_value_unchanged", exact(c5["normalized_ce"], F(1, 5)))
check("C05.raw_shift_is_not_policy_gain", exact(c5["raw_log_mass_offset"], F(-1, 2))
      and exact(c5["raw_ce"], F(7, 10)) and exact(c5["policy_gap"], F()))
completed_groups.append("C05")

# C06: positive small support is retained; upper-box span reaches exactly 64.
c6 = evaluate("C06.small_positive_support", ZERO,
              (F(-60), F(), None, None, None), (F(1),) + ZERO[1:])
check("C06.small_weight_strict_positive", c6["center_posterior_weights"][0].lo > 0
      and c6["center_posterior_weights"][0].hi < F(1, 10**20))
check("C06.small_nonzero_error_not_rounded_away", c6["posterior_error_envelope"].lo > 0
      and c6["posterior_error_envelope"].hi < F(1, 10**20))
check("C06.normalized_zero_value", exact(c6["normalized_ce"], F()))
completed_groups.append("C06")

# C07: exact input words, signed scale identities, and declared-domain failures.
decoded = tuple(call("C07.decode." + word, ce.decode_binary64_word, word) for word in
                ("3fe0000000000000", "8000000000000000", "0000000000000001"))
check("C07.exact_words", decoded == (F(1, 2), F(), F(1, 1 << 1074)))
loghalf = call("C07.log_half", ce.log_point, F(1, 2))
logtwo = call("C07.log_two", ce.log_point, F(2))
check("C07.negative_k_log_identity", contains(ce.Interval(
    loghalf.lo + logtwo.lo, loghalf.hi + logtwo.hi), F()))
positive = call("C07.exp_one", ce.exp_point, F(1))
negative = call("C07.exp_minus_one", ce.exp_point, F(-1))
check("C07.positive_inverse_identity", positive.lo * negative.lo <= 1
      <= positive.hi * negative.hi)
check("C07.elementary_exp_bounds", F(8, 3) < positive.lo < positive.hi < F(11, 4))
for word in ("7ff0000000000000", "7ff8000000000000"):
    call("C07.reject_nonfinite." + word, ce.decode_binary64_word, word,
         expected_exception=ValueError)
call("C07.reject_float", ce.exp_point, 0.5, expected_exception=TypeError)
call("C07.reject_exp_domain", ce.exp_point, F(65), expected_exception=ValueError)
call("C07.reject_log_zero", ce.log_point, F(), expected_exception=ValueError)
call("C07.reject_empty_support", ce.action_ce_intervals,
     values=ZERO, log_masses=(None,) * 5, errors=ZERO, allowed=ALL,
     expected_exception=ValueError)
call("C07.reject_infeasible_support", ce.action_ce_intervals,
     values=ZERO, log_masses=ZERO, errors=ZERO, allowed=STOP,
     expected_exception=ValueError)
call("C07.reject_LSE_span", ce.logsumexp_enclosure, (F(), F(-65)),
     expected_exception=ValueError)
completed_groups.append("C07")

for label, value in (("C01", c1), ("C02", c2), ("C03", c3),
                     ("C03shift", c3s), ("C04", c4), ("C05", c5), ("C06", c6)):
    for field in ("normalized_ce", "raw_ce", "raw_log_mass_offset",
                  "policy_gap", "posterior_error_envelope",
                  "normalized_ce_at_lower_box", "normalized_ce_at_upper_box"):
        interval = value[field]
        check(label + ".width." + field, interval.hi - interval.lo < F(1, 1 << 120))

result = {"schema": "ndu.b2.action-ce.interval.qualification.v1",
          "completed_fixed_groups": completed_groups, "api_call_attempts": calls,
          "check_count": len(checks), "all_checks_passed": all(c["passed"] for c in checks),
          "scientific_experiments": 0, "qualification_runs": 1,
          "model_calls": 0, "target_reads": 0, "native_calls": 0,
          "real_B2_capture_values_evaluated": False,
          "production_IEEE_graph_qualified": False,
          "physical_uniform_errors_established": False}
(OUT / "CHECKS.json").write_text(json.dumps(checks, indent=2) + "\n")
(OUT / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
events.close()
print(json.dumps({"status": "completed", "groups": len(completed_groups), "calls": calls}))
