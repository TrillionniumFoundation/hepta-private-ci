"""Real conditional/fixed trajectories; every partial and unknown cost is retained."""
from pathlib import Path
import time

import torch

from shared_capture_conditional_selector_v1.joint_dispatch import plan_once, dispatch_slot, cleanup_and_close
from shared_capture_conditional_selector_v1.fixed_dispatch import execute_fixed
from shared_capture_conditional_selector_v1.portfolio_catalog import AXES, PRICE_SPEC
from .qualification_io import write, canonical, identity, preserve_failure, bound_time
from .qualification_owner import Session, model_flags
from .qualification_meter import Meter, stage_costs, collect_outputs

def save_prefix(session, meter, directory, name):
    return write(Path(directory)/(name+".json"), dict(view=session.view(), meter=meter.totals(),
        native_history=session.native_history(), joint_history=session.joint.history))

def final_result(session, meter, directory, started, previous_meter=None, previous_observations=0):
    session.check_model_unchanged()
    fees, costs, used = stage_costs(session)
    current = meter.totals()
    totals = {a:current[a]+(0 if previous_meter is None else previous_meter[a]) for a in AXES[:3]}
    if totals != {a:used[a] for a in AXES[:3]}: raise ValueError("actual hooks versus owner costs")
    if len(meter.observations)+previous_observations != used["neural_calls"]:
        raise ValueError("each actual learned root has a paid admission observation")
    if session.joint.control["phase"] != "TERMINAL": raise ValueError("complete owner close")
    output = collect_outputs(session, Path(directory)/"EMISSIONS.f32")
    if output["bytes"] != used["output_bytes"]: raise ValueError("actual output bytes versus owner")
    value = session.value()
    if value is None:
        setup = PRICE_SPEC["selector_fixed_ticks"]+PRICE_SPEC["owner_operation_ticks"]; work = 0
    else:
        setup, work = value["setup_fee_ticks"], value["native_completed_work"]
        if fees != [row["fee_rate_ticks"] for row in value["selected_plan"]["steps"]]:
            raise ValueError("actual economic stage rates differ from paid plan")
    view = session.view()
    write(Path(directory)/"OWNER_FINAL.json", view["owner"])
    write(Path(directory)/"STAGE_COSTS.json", costs)
    result = dict(schema="hepta.conditional-selector-actual-trajectory.v1", complete=True,
        request=session.registry.request, policy=session.key, common_problem=session.problem,
        bindings=session.bindings, model_family_generation=session.registry.generation,
        future_target_values_read=False, output=output, stage_fee_ticks=fees,
        setup_fee_ticks=setup, native_work=work, value=value, actual_physical=totals,
        logical_output_bytes=output["bytes"], owner_run=view["owner"]["run"],
        final_frontiers=view["frontiers"], final_members=view["members"],
        model_parameter_digests=session.registry.parameter_digests(), model_flags=model_flags(session.registry.pool),
        raw_attempts=session.registry.raw_attempts, raw_returns=session.registry.raw_returns,
        native_history=session.native_history(), host_whole_case_seconds=time.perf_counter()-started,
        timing_includes_owner_io_native_wait_and_models=True, full_setup_ndu_value=None,
        partial_resume=previous_meter is not None, fresh_native_calls=0 if previous_meter is not None else None)
    write(Path(directory)/"RESULT.json", result)
    return result

def run_case(pool, bank, request_id, directory, inputs, key, deadline, live):
    directory = Path(directory); directory.mkdir(parents=True, mode=0o700)
    started = time.perf_counter(); session = meter = None; primary = None
    rng = torch.get_rng_state().clone(); repeat = None
    live.update(stage="register", directory=str(directory), request_id=request_id, policy=key)
    try:
        bound_time(deadline)
        session = Session(pool, bank, request_id, directory, inputs, key); live["session"] = session
        meter = Meter(session, deadline, directory/"admission_observations"); live["meter"] = meter
        save_prefix(session, meter, directory, "REGISTERED")
        if key == "ndu":
            live["stage"] = "setup"; session.setup()
            save_prefix(session, meter, directory, "SETUP")
            live["stage"] = "paid_select"
            try: plan_once(session.joint, "conditional.plan")
            except ValueError as error:
                if str(error) != "unsupported condition: no train capture after self-exclusion": raise
                view = session.view()
                records = list((directory/"native").rglob("RECEIPT.json"))
                report = dict(schema="hepta.conditional-selector-unsupported.v1", complete=False,
                    request=session.registry.request, supported=False, coverage_missing=True,
                    reason=str(error), actual_meter=meter.totals(), owner=view["owner"],
                    native_history=session.native_history(), paid_owner_operations=view["owner"]["run"]["used_operations"],
                    setup_fee_ticks=PRICE_SPEC["selector_fixed_ticks"]+
                        view["owner"]["run"]["used_operations"]*PRICE_SPEC["owner_operation_ticks"],
                    native_work=0 if not records else None, generation_value=None, full_setup_ndu_value=None, no_replacement=True)
                write(directory/"UNSUPPORTED.json", report)
                if (any(meter.totals().values()) or view["owner"]["run"]["used_operations"] != 3
                        or not session.joint.failed or records): raise ValueError("unsupported paid failure accounting")
                session.check_model_unchanged()
                if not torch.equal(rng, torch.get_rng_state()): raise ValueError("unsupported query changed RNG")
                write(directory/"CASE_GATE.json",dict(passed=True,unsupported=True,rng_unchanged=True,
                    model_flags_unchanged=True,result=identity((directory/"UNSUPPORTED.json").read_bytes())))
                return report
            save_prefix(session, meter, directory, "PLANNED")
            from .qualification_owner_checks import repeat_plan_check
            repeat = repeat_plan_check(session, meter, directory)
            for slot in range(8):
                bound_time(deadline); live["stage"] = "slot"+str(slot)
                dispatch_slot(session.joint, "conditional.slot"+str(slot), session.registry.raw_input)
                save_prefix(session, meter, directory, "SLOT_"+str(slot))
            live["stage"] = "cleanup_close"; cleanup_and_close(session.joint, "conditional")
        else:
            live["stage"] = "fixed_execute"; evidence = []
            execute_fixed(session.joint, key, "fixed", session.registry.raw_input, evidence)
            write(directory/"FIXED_EXECUTION.json", evidence)
        result = final_result(session, meter, directory, started)
        if not torch.equal(rng, torch.get_rng_state()): raise ValueError("RNG changed in frozen inference")
        # RESULT is immutable. The end gate binds it instead of rewriting it.
        write(directory/"CASE_GATE.json", dict(passed=True, rng_unchanged=True,model_flags_unchanged=True,
            repeated_plan_rejected=None if repeat is None else repeat["passed"],
            result=identity((directory/"RESULT.json").read_bytes())))
        return result
    except BaseException as error:
        primary = error
        preserve_failure(directory/"FAILED.json", error, {
            "live":lambda:{k:v for k,v in live.items() if k not in ("session","meter")},
            "session":lambda:None if session is None else session.view(),
            "native":lambda:[] if session is None else session.native_history(),
            "meter":lambda:None if meter is None else dict(rows=meter.rows, observations=meter.observations),
            "joint_history":lambda:None if session is None else session.joint.history})
        raise
    finally:
        if meter is not None:
            try: meter.close()
            except BaseException:
                if primary is None: raise
