"""One charged real native rejection and explicit no-retry evidence."""
from pathlib import Path
import time

from shared_capture_conditional_selector_v1.joint_dispatch import plan_once
from .qualification_owner import Session
from .qualification_meter import Meter
from .qualification_io import canonical, write, preserve_failure

class FaultFactory:
    def __init__(self, wrapped):
        self.wrapped = wrapped; self.history = []; self.attempted = False

    def __call__(self):
        if self.attempted: raise ValueError("injected factory has no second attempt")
        self.attempted = True
        selector = self.wrapped()
        row = {"injection": "one syntactically invalid native input after real owner admission",
            "factory_history": self.wrapped.history, "native_records": selector.runner.records}
        self.history.append(row)
        selector.runner.run(b"HEPTA_CONDITIONAL_QUALIFICATION_INVALID\n")
        raise AssertionError("malformed native input unexpectedly returned successfully")

def run_fault(pool, bank, request_id, directory, inputs, deadline):
    directory = Path(directory); directory.mkdir(mode=0o700)
    session = meter = None; primary = None
    try:
        session = Session(pool, bank, request_id, directory, inputs,
                          factory_override=FaultFactory)
        meter = Meter(session, deadline, directory/"admission_observations")
        session.setup(); before = session.view()
        caught = None
        try: plan_once(session.joint, "conditional.plan")
        except (ValueError, RuntimeError) as error:
            caught = {"type": type(error).__name__, "error": str(error)[:1024]}
        after = session.view()
        factory = session.factory
        records = [] if not factory.history else factory.history[0]["native_records"]
        record = dict(schema="hepta.conditional-selector-charged-failure.v1", passed=False,
            before=before, after=after, caught=caught, native_records=records,
            factory_history=factory.history, meter=meter.totals(),
            actual_native_attempts=len(records), full_setup_ndu_value=None,
            failed_total_native_work=None, owner_reservations_not_refunded=True)
        write(directory/"FAULT_OBSERVED.json", record)
        if (caught is None or not session.joint.failed
                or not session.joint.members["decision"].adapter.poisoned
                or len(records) != 1 or records[0].get("started") is not True
                or type(records[0].get("returncode")) is not int or records[0]["returncode"] <= 0
                or caught["error"] != "qualified native returned nonzero"
                or after["owner"]["run"]["used_operations"] != 3
                or after["owner"]["run"]["remaining"] != before["owner"]["run"]["remaining"]
                or any(meter.totals().values())):
            raise ValueError("real failed native and conserved paid owner reservations")
        snapshot = canonical(dict(view=session.view(), history=session.native_history(),
                                  factory=factory.history, meter=meter.totals()))
        rejected = []
        for label, fn in (
                ("local_retry", lambda: plan_once(session.joint, "conditional.retry")),
                ("owner_restore", lambda: session.owner.restore_portfolio("conditional",
                    [("controller", session.joint.binding)]+[
                        (k,m.binding) for k,m in session.joint.members.items()]))):
            error = None
            try: fn()
            except (ValueError, RuntimeError) as caught_error:
                error = {"type":type(caught_error).__name__, "error":str(caught_error)[:1024]}
            rejected.append(dict(label=label, error=error))
            write(directory/("REJECTION_"+label+".json"), rejected[-1])
            if error is None or canonical(dict(view=session.view(), history=session.native_history(),
                    factory=factory.history, meter=meter.totals())) != snapshot:
                raise ValueError("failed planner retry/restore changed paid state")
        session.check_model_unchanged()
        record.update(passed=True, rejections=rejected)
        write(directory/"FAULT_GATE.json", record)
        return record
    except BaseException as error:
        primary = error
        preserve_failure(directory/"FAILED.json", error, {
            "session":lambda:None if session is None else session.view(),
            "native":lambda:[] if session is None else session.native_history(),
            "meter":lambda:None if meter is None else meter.totals()})
        raise
    finally:
        if meter is not None:
            try: meter.close()
            except BaseException:
                if primary is None: raise
