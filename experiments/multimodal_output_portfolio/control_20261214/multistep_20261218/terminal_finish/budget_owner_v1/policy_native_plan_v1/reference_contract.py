"""Prospective stdlib-only contract checks. No model, fitted-head, owner or FFI execution."""
from dataclasses import asdict
from decimal import Decimal, localcontext
import json
import math
import time
import traceback
from types import SimpleNamespace

from plan_semantics import POLICY_SHA256, compile_plan, interpret_native, profile


def fixture(cap, node, finish_value=0.2, continue_value=-0.1):
    pos = {0: 0, 1: 1, 7: 2}[node]
    token = SimpleNamespace(path_id="contract", revision=2*pos,
                            binding_sha256="a"*64, state_sha256=str(node % 8)*64)
    context = {"path_id": "contract", "cap": cap, "eta0": 1.0,
               "binding_sha256": "a"*64, "initial_state_sha256": "0"*64,
               "policy_sha256": POLICY_SHA256}
    receipt = {"path_id": "contract", "cap": cap, "terminal_reserve": 2,
               "binding_sha256": "a"*64, "state_sha256": token.state_sha256,
               "revision": 2*pos, "status": "open", "inherited_calls": 0,
               "entered": 2*node, "completed": 2*node,
               "new_entered_calls": 2*node, "new_completed_calls": 2*node,
               "remaining_unentered_calls": cap-2*node, "operations": []}
    for i, count in enumerate((2, 12)[:pos]):
        receipt["operations"].append({"kind": "continue", "allowance": count,
            "entered": count, "completed": count, "complete": True, "failure": None,
            "revision_started": 2*i+1, "revision_closed": 2*i+2})
    remaining, _, eta = profile(context, node, token, receipt, token.state_sha256)
    column = (2 if remaining == 16 else 1) if node == 0 else 1
    feasible = node != 7 and remaining >= (4 if node == 0 else 14)
    values = [0.4]*(3 if node == 0 else 2)
    values[0], values[column] = finish_value, continue_value
    action = "continue" if feasible and continue_value > finish_value else "finish"
    decision = {"node": node, "remaining": remaining, "eta": eta, "action": action,
                "new_batch_nfe": 2 if action == "finish" or node == 0 else 12,
                "next_node": None if action == "finish" else (1 if node == 0 else 7),
                "scores": None if node == 7 else {"projected": values, "continue_column": column,
                                                "continue_feasible": feasible}}
    return context, token, receipt, decision


def packet(cap, node, finish=0.2, continuation=-0.1):
    context, token, receipt, row = fixture(cap, node, finish, continuation)
    return compile_plan(context, node, token, receipt, token.state_sha256, row)


def independent_native(arguments):
    k, budget, horizon, *scores = arguments
    choices = [(0, 0 if k == 25 else 2, 1)]
    choices.extend((i, 2*(target-k)+reserve, decisions)
                   for i, target, reserve, decisions in ((1, 1, 2, 2), (2, 7, 2, 2), (3, 25, 0, 1))
                   if k < target)
    allowed = [i for i, need, events in choices if need <= budget and events <= horizon]
    return max(allowed, key=lambda i: (scores[i], -i))


def main():
    result = {"complete": False, "groups": [], "fatal": None, "model_calls": 0,
              "native_calls": 0, "fitted_policy_evaluations": 0, "live_owner_calls": 0}
    started = time.perf_counter()
    try:
        plans = []
        for cap, node in ((2, 0), (4, 0), (16, 0), (4, 1), (16, 1), (16, 7)):
            pairs = ((0.0, 0.0),) if node == 7 else ((-0.1, 0.2), (0.2, -0.1), (0.0, 0.0))
            for finish, continuation in pairs:
                p = packet(cap, node, finish, continuation)
                native = independent_native(p.native_arguments)
                command = interpret_native(p, native)
                assert native == p.native_id
                assert command["allowance"] + p.terminal_reserve_after <= p.remaining
                assert p.target_step != 7 or node == 1
                plans.append(asdict(p))
        result["groups"].append({"name": "all_six_reachable_profiles_and_score_orders", "passed": True,
                                 "plans": plans})
        with localcontext() as ctx:
            ctx.prec = 70
            kappa = Decimal(2).ln()/32
            def outcome(n, q):
                discount = (-kappa*n).exp()
                return -(1-discount)/(256*kappa)+discount*q
            short, finish, wrong = outcome(4, 1), outcome(2, 0), outcome(16, 0)
            for eta in (Decimal(0), Decimal(1)/8, Decimal(1), Decimal(2)):
                def transformed(r):
                    return r if eta == 0 else (1-(-eta*r).exp())/eta
                assert transformed(short) > transformed(finish) > transformed(wrong)
            assert packet(16, 0, 0.0, 0.2).native_id == 1
            result["groups"].append({"name": "full_head_is_a_child_policy_not_direct_to7", "passed": True,
                                     "correct_return": str(short), "finish_return": str(finish),
                                     "wrong_direct_to7_return": str(wrong)})
        a, b = 0.1, math.nextafter(0.1, math.inf)
        p = packet(16, 0, a, b)
        assert independent_native(p.native_arguments) == 1 and round(a*65536) == round(b*65536)
        assert independent_native(packet(16, 0, a, a).native_arguments) == 0
        result["groups"].append({"name": "ordinal_exact_ties_and_adjacent_binary64", "passed": True,
                                 "finish": a, "continue": b, "fixed_point_step": 1/65536})
        rejected = []
        for field, value in (("terminal_reserve", 0), ("entered", 1), ("status", "closed")):
            context, token, receipt, row = fixture(16, 1)
            receipt[field] = value
            try:
                compile_plan(context, 1, token, receipt, token.state_sha256, row)
            except ValueError:
                rejected.append(field)
            else:
                raise AssertionError("Invalid physical profile was accepted")
        context, token, receipt, row = fixture(16, 1)
        token.revision = 0
        try:
            compile_plan(context, 1, token, receipt, token.state_sha256, row)
        except ValueError:
            rejected.append("stale_revision")
        else:
            raise AssertionError("Stale token was accepted")
        result["groups"].append({"name": "invalid_physical_profile_and_revision", "passed": True,
                                 "rejected": rejected})
        result["complete"] = True
    except BaseException:
        result["fatal"] = traceback.format_exc()
    result["wall_seconds"] = time.perf_counter()-started
    print(json.dumps(result, indent=2, allow_nan=False), flush=True)
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    raise SystemExit(main())
