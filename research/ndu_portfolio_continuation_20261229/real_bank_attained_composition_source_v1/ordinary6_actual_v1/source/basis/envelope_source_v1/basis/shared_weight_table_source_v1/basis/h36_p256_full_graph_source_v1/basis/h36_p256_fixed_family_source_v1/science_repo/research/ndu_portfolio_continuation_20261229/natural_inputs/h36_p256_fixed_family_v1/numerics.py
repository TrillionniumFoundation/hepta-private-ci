"""One original horizon-one tree call per real slot, with retained local returns."""
from dataclasses import dataclass, asdict
from finite_census_interval_v2 import interval_fixed as f, elementary as e
from causal_information_tree_v1 import tree_contract as c, tree_solver as solver
from four_modal_joint_v1 import four_contract as old
from .common import begin, entry, step, fail
from .policy import validate, policy_record
from .selection import need, encode, sha

ONE_SLOT_RESERVATION = 200064
MAX_EVIDENCE_BYTES = 524288
_COUNTER_KEYS = frozenset((
    "fixed.integer_square_root_calls", "elementary.h_evaluations",
    "elementary.cosh_series_terms", "elementary.log_series_terms",
    "elementary.inverse_calls", "elementary.inverse_point_calls",
    "elementary.inverse_iterations", "tree.solves", "tree.action_backups",
    "tree.risk_point_calls", "tree.probability_terms"))


@dataclass(frozen=True)
class PolicyValue:
    source: object
    value: object
    terminal_interval: object
    policy_raw: bytes
    evidence_raw: bytes
    calls: tuple
    work_snapshot: dict
    execution_permission: str = "DENY_ALL"
    scope: str = "DECLARED_COMPLETE_FIXED_SUCCESSFUL_CONTINUATION"


def _counters():
    return {**{"fixed." + k: v for k, v in f.WORK.items()},
            **{"elementary." + k: v for k, v in e.WORK.items()},
            **{"tree." + k: v for k, v in solver.WORK.items()}}


def _counter_gate(values):
    need(set(values) == _COUNTER_KEYS, "ORIGINAL_COUNTER_SCHEMA")
    need(all(type(x) is int and 0 <= x < 1 << 63 for x in values.values()),
         "FINITE_CUMULATIVE_COUNTERS")


def _profile():
    need(f.BITS == 256 and f.SCALE == 1 << 256 and f.DELTA == f.ONE
         and f.M.lo == f.M.hi == 4 * f.SCALE and c.MAX_HORIZON == 4,
         "ORIGINAL_M4_PROFILE")
    expected = ("3ff0000000000000", "3f947ae147ae147b",
                "3f747ae147ae147b", "3fb999999999999a", "4010000000000000")
    need(tuple(old.profile_words()[:5]) == expected
         and tuple(f.PROFILE_WORDS[k] for k in ("delta", "rho", "lambda", "beta", "M"))
             == expected, "EXACT_OWNER_PARAMETER_WORDS")


def _fee(ticks):
    need(type(ticks) is int and 0 <= ticks <= 4 * old.SCALE, "TRUE_FEE_TICKS")
    need(ticks * f.SCALE <= old.SCALE * f.RATE.lo, "TRUE_FEE_DOMAIN")
    value = f.rational(ticks, old.SCALE)
    need(type(value) is f.Interval and 0 <= value.lo <= value.hi <= f.RATE.lo,
         "WHOLE_FEE_INTERVAL_IN_DOMAIN")
    return value


def _atomic(work, record, invoke, argument):
    """Same pinned Work reservation/observe order; retain actual secondary objects."""
    work.take("h36_p256.original_tree_slot", ONE_SLOT_RESERVATION)
    before = work._before()
    primary = None
    try:
        return invoke(argument)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            work._observe(before)
            work.check()
        except BaseException as secondary:
            record["secondary"].append((secondary, secondary.__traceback__))
            if primary is None:
                raise
            if len(work.secondary) < 16:
                work.secondary.append(type(secondary).__name__)


def _call(row, value, fee, work, trace):
    trace["slot_in_progress"] = (row, value, fee)
    work.take("h36_p256.slot_record", 256)
    problem = c.Problem(1, (c.Node(None, (c.Action("slot_" + str(row.slot),
        fee, True, (c.Branch(1, 1, 1),)),)), c.Node(value, ())))
    record = dict(slot=row.slot, input=problem, solution=None, before=None,
        after=None, delta=None, reservation=ONE_SLOT_RESERVATION,
        local_returned=False, outer_completed=False, primary=None,
        primary_traceback=None, secondary=[])
    trace["calls"].append(record)

    def invoke(argument):
        record["before"] = _counters()
        _counter_gate(record["before"])
        work.check()
        trace["solve_attempts"] += 1
        try:
            solution = solver.solve(argument)
            record["solution"], record["local_returned"] = solution, True
            trace["solve_returns"] += 1
            return solution
        except BaseException as error:
            record["primary"], record["primary_traceback"] = error, error.__traceback__
            raise
        finally:
            try:
                record["after"] = _counters()
                _counter_gate(record["after"])
                need(all(record["after"][k] >= v for k, v in record["before"].items()),
                     "COUNTERS_RESET_OR_CORRUPTED")
                record["delta"] = {k:record["after"][k]-v
                                   for k, v in record["before"].items()}
            except BaseException as secondary:
                if record["primary"] is None:
                    record["primary"] = secondary
                    record["primary_traceback"] = secondary.__traceback__
                    raise
                record["secondary"].append((secondary, secondary.__traceback__))

    try:
        solution = _atomic(work, record, invoke, problem)
        record["outer_completed"] = True
        need(type(solution) is solver.Solution and len(solution.nodes) == 2
             and solution.policy == (0, None)
             and solution.nodes[1].value == value
             and solution.nodes[0].action_values == (solution.nodes[0].value,),
             "ORIGINAL_SINGLE_POLICY_RESULT")
        out = solution.nodes[0].value
        need(type(out) is f.Interval and -4*f.SCALE <= out.lo <= out.hi <= 0,
             "WHOLE_RETURNED_VALUE_DOMAIN")
        return out
    except BaseException as error:
        if record["primary"] is None:
            record["primary"], record["primary_traceback"] = error, error.__traceback__
        raise


def _record(record):
    need(record["local_returned"] and record["outer_completed"]
         and record["primary"] is None, "COMPLETE_LOCAL_RECORD")
    out = dict(slot=record["slot"], input=asdict(record["input"]),
        solution=asdict(record["solution"]), before=record["before"],
        after=record["after"], delta=record["delta"],
        reservation=record["reservation"], local_returned=True, outer_completed=True)
    encode(out, 4096)
    return out


def enclose_policy(policy, *, work, trace):
    begin(work, trace, (policy,))
    trace.update(calls=[], solve_attempts=0, solve_returns=0,
                 terminal_interval=None, current_interval=None, slot_in_progress=None)
    try:
        entry(work, trace)
        step(work, trace, "original_profile", _profile, 16)
        validate(policy, work, trace)
        terminal = step(work, trace, "exact_terminal",
            lambda: f.rational(-policy.terminal_ticks, old.SCALE), 10)
        trace["terminal_interval"] = trace["current_interval"] = terminal
        need(type(terminal) is f.Interval and -4*f.SCALE <= terminal.lo <= terminal.hi <= 0,
             "WHOLE_TERMINAL_DOMAIN")
        for row in reversed(policy.steps):
            need(len(trace["calls"]) < 36, "ORIGINAL_SOLVE_CALL_CAP")
            fee = step(work, trace, "exact_slot_fee", lambda: _fee(row.fee_ticks), 10)
            value = _call(row, trace["current_interval"], fee, work, trace)
            trace["current_interval"] = value
            work.check()
        raw = step(work, trace, "whole_policy_bytes", lambda: policy_record(policy), 32768)
        def finish():
            evidence = encode(dict(schema="hepta.h36-is-p256-complete-path-evidence.v1",
                policy_sha256=sha(raw), terminal=asdict(terminal),
                calls=[_record(r) for r in trace["calls"]],
                solve_attempts=trace["solve_attempts"], solve_returns=trace["solve_returns"],
                work_before=trace["work_before"], work_after=work.snapshot(),
                actual_counter_scope="original cumulative M4 and tree counters; never reset",
                new_model_calls=0, new_native_calls=0), MAX_EVIDENCE_BYTES)
            result = PolicyValue(policy, trace["current_interval"], terminal, raw,
                evidence, tuple(trace["calls"]), work.snapshot())
            trace["provisional"] = result
            return result
        out = step(work, trace, "policy_return", finish,
                   MAX_EVIDENCE_BYTES + 4096*len(trace["calls"]))
        trace["returned"] = True
        return out
    except BaseException as error:
        fail(trace, error)
        raise
