"""Finite orchestration; a global deadline or accounting error is never expected."""
import interval_math as im
from bridge_account import Account, WORK_CAPS
from bridge_cases import run_case
from saved_error_budget import need


def execute(plan, checkpoint, state):
    need(plan["schema"] == "hepta.e96.ideal-bridge.finite-plan.v1"
         and len(plan["cases"]) == 32
         and len({r["name"] for r in plan["cases"]}) == 32
         and plan["expected"] == dict(cases=32, returns=20, rejections=12,
              Work_instances=32, interval_exp_calls=644, interval_log_calls=0, CE_calls=0),
         "fixed_32_case_plan")
    need(not im.COUNTS, "fresh_original_interval_counter_state")
    state.update(complete=False, passed=False, active=None, first_unexpected_failure=None,
        cases=[dict(name=r["name"], expected=r, status="not_run", error=None, output=None)
               for r in plan["cases"]], accounting=None)
    account = Account(checkpoint)
    returns = rejects = 0
    try:
        for spec, row in zip(plan["cases"], state["cases"]):
            checkpoint()
            state["active"] = spec["name"]
            row["status"] = "started"
            caps = dict(WORK_CAPS)
            if spec["name"] == "R11_reduced_Work_cap":
                caps["fraction_operations"] = 1
            work = account.new_work(spec["name"], caps)
            error = None
            try:
                row["output"] = account.call(spec["name"], spec["reservation"],
                    lambda:run_case(spec["name"], work, checkpoint))
                row["status"] = "returned"
            except BaseException as caught:
                error = caught
                row.update(status="rejected", error=dict(type=type(caught).__name__, message=str(caught)))
            finally:
                row["work"] = work.report()
                row["interval_event"] = account.events[-1] if account.events else None
                state["accounting"] = account.report()
            checkpoint()
            need(account.first_failure is None and row["interval_event"] is not None
                 and row["interval_event"]["accounting_failure"] is None,
                 "no_global_counter_failure_as_expected_rejection")
            if spec["outcome"] == "return":
                if error is not None:
                    raise error
                returns += 1
            else:
                if error is None:
                    raise ValueError("expected_case_rejection_did_not_occur:"+spec["name"])
                if row["error"] != spec["error"]:
                    raise error
                rejects += 1
            if spec["name"] in ("R10_Fraction_16385_bits", "R11_reduced_Work_cap"):
                report = row["work"]
                need(report["attempted"]["fraction_operations"] == 2
                     and report["returned"]["fraction_operations"] == 1,
                     "failed_Fraction_attempt_is_not_a_return")
                if spec["name"] == "R10_Fraction_16385_bits":
                    need(report["maximum_checked_fraction_bits"] == 16385
                         and report["first_failure"] ==
                             dict(code="fraction_bit_cap", detail=dict(bits=16385, cap=16384)),
                         "rejected_16385_bits_are_not_returned_bits")
            if spec["name"] == "R12_planned_callback":
                event = row["interval_event"]
                need(event["returned"] is False and event["delta"].get("exp_interval_calls") == 1
                     and event["actual_ticks"] == 222,
                     "all_activation_ticks_retained_after_callback_failure")
            row["matches_expected"] = True
            checkpoint()
        account.finish()
        need((returns, rejects, len(account.works), account.reserved) ==
             (20, 12, 32, plan["reserved_interval_ticks"]), "all_finite_outcomes_and_reservations")
        need(im.COUNTS.get("exp_interval_calls", 0) == 644
             and im.COUNTS.get("log_interval_calls", 0) == 0
             and im.COUNTS.get("CE_interval_calls", 0) == 0,
             "fixed_nonzero_activation_route_without_log_or_CE")
        state.update(complete=True, passed=True, active=None, returns=returns,
                     expected_rejections=rejects)
    except BaseException as error:
        state["first_unexpected_failure"] = dict(type=type(error).__name__, message=str(error))
        raise
    finally:
        state["accounting"] = account.report()
    return dict(schema="hepta.e96.ideal-bridge.finite-result.v1", complete=True, passed=True,
                outcomes=32, returned=20, expected_rejections=12, Work_instances=32,
                new_model_AD_LP_calls=0, actual_data_read=False, future_B=None,
                physical_feasibility=None, artifacts=[])
