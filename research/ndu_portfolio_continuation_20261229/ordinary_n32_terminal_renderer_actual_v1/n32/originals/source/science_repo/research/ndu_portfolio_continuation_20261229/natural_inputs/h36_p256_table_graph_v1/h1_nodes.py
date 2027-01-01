"""Real original h1 calls; their numerical fees never become owner actions."""
from dataclasses import asdict
from finite_census_interval_v2 import interval_fixed as f
from causal_information_tree_v1 import tree_contract as c, tree_solver as solver
from h36_p256_fixed_family_v1.numerics import (
    _atomic, _counters, _counter_gate, ONE_SLOT_RESERVATION)
from h36_p256_fixed_family_v1.selection import need, encode, sha
from .contract import MAX_H1_CALLS

MAX_RECORD = 6144
MAX_CALLS_BYTES = 262144


def one_node(index, x, m):
    build = m.p["grid_build"]
    need(len(build["calls"]) < MAX_H1_CALLS, "FINITE_H1_ATTEMPTS")
    record = dict(grid_index=index, rhs_raw=x, input=None, solution=None,
        before=None, after=None, delta=None, reservation=ONE_SLOT_RESERVATION,
        local_returned=False, outer_completed=False, primary=None,
        primary_traceback=None, secondary=[], raw=None)
    build["calls"].append(record)
    build["in_progress"] = record

    def prepare():
        need(type(index) is int and 0 <= index < MAX_H1_CALLS
             and type(x) is int and x.bit_length() <= 4096
             and -(129*f.SCALE//32) <= x <= 0, "NUMERICAL_GRID_INPUT")
        terminal = f.Interval(max(x, -4*f.SCALE), max(x, -4*f.SCALE))
        fee_units = max(0, -4*f.SCALE-x)
        fee = f.Interval(fee_units, fee_units)
        need(-4*f.SCALE <= terminal.lo == terminal.hi <= 0
             and 0 <= fee.lo == fee.hi <= f.RATE.lo
             and terminal.lo-fee.lo == x, "UNCROPPED_H1_INPUT")
        problem = c.Problem(1, (c.Node(None, (c.Action("grid_"+str(index),
            fee, True, (c.Branch(1, 1, 1),)),)), c.Node(terminal, ())))
        record["input"] = problem
        return problem

    def invoke(argument):
        record["before"] = _counters()
        _counter_gate(record["before"])
        m.work.check()
        build["solve_attempts"] += 1
        try:
            solution = solver.solve(argument)
            record["solution"], record["local_returned"] = solution, True
            build["solve_returns"] += 1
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
                    record["primary"], record["primary_traceback"] = (
                        secondary, secondary.__traceback__)
                    raise
                record["secondary"].append((secondary, secondary.__traceback__))

    try:
        m.work.take("h36_p256.slot_record", 256)
        problem = m.step("h1_input", 64, prepare, (index, x))
        solution = _atomic(m.work, record, invoke, problem)
        record["outer_completed"] = True
        need(type(solution) is solver.Solution and len(solution.nodes) == 2
             and solution.policy == (0, None)
             and solution.nodes[1].value == problem.nodes[1].terminal
             and solution.nodes[0].action_values == (solution.nodes[0].value,),
             "ORIGINAL_H1_RESULT")
        value = solution.nodes[0].value
        need(type(value) is f.Interval and -4*f.SCALE <= value.lo <= value.hi <= 0,
             "WHOLE_H1_RETURN_DOMAIN")
        def retain():
            raw = encode(dict(grid_index=index, rhs_raw=x,
                input=asdict(problem), solution=asdict(solution),
                before=record["before"], after=record["after"], delta=record["delta"],
                reservation=ONE_SLOT_RESERVATION, local_returned=True,
                outer_completed=True, purpose="NUMERICAL_INVERSE_NODE_ONLY",
                physical_owner_action=False), MAX_RECORD)
            record["raw"] = raw
            return raw
        m.step("h1_record", MAX_RECORD, retain)
        build["raw_nodes"].append(value)
        build["in_progress"] = None
        return value
    except BaseException as error:
        if record["primary"] is None:
            record["primary"], record["primary_traceback"] = error, error.__traceback__
        m.failed(error)
        raise


def complete_calls(m):
    build = m.p["grid_build"]
    def record():
        need(all(r["raw"] is not None and r["primary"] is None
                 and r["local_returned"] and r["outer_completed"]
                 for r in build["calls"]), "COMPLETE_H1_CALLS_ONLY")
        raw = (b'{"calls":[' + b",".join(r["raw"] for r in build["calls"])
            + b'],"physical_owner_actions":0,'
            + b'"schema":"hepta.h36-shared-table-h1-calls.v1"}')
        need(len(raw) <= MAX_CALLS_BYTES, "H1_ORIGINALS_CAP")
        build["calls_raw"], build["calls_digest"] = raw, sha(raw)
        return raw
    return m.step("h1_records", 2*MAX_CALLS_BYTES, record)
