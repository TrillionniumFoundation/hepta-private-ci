"""Actual before-admission byte-reader refusal, separated from the twenty owner fixtures."""
from pathlib import Path
import torch
from .q_session import Session,model_flags
from .q_meter import Meter
from .q_raw_guard import RawGuard
from .q_io import canonical,write,preserve_failure,identity

def run_raw_refusal(pool,bank,request_id,directory,inputs,deadline):
    directory=Path(directory);directory.mkdir(mode=0o700)
    session=meter=guard=None;primary=None
    try:
        guard=RawGuard(bank,directory/"raw_admission")
        session=Session(pool,bank,request_id,directory,inputs.session_arguments());guard.attach(session)
        meter=Meter(session,deadline,directory/"admission_observations")
        def observe():
            return canonical(dict(view=session.view(),meter=meter.totals(),
                flags=model_flags(pool),parameters=pool.parameter_digests(),
                rng=identity(bytes(torch.get_rng_state().tolist()))))
        before=observe();error=None
        try:bank.raw(request_id,"video")
        except ValueError as caught:error=str(caught)
        after=observe()
        row=dict(passed=error=="raw_request_before_actual_pending_rejected" and before==after
            and len(guard.rows)==1 and guard.rows[0]["original_reader_entered"] is False,
            error=error,before=identity(before),after=identity(after),observation=guard.rows,
            original_raw_reader_calls=0,model_calls=0,native_calls=0)
        write(directory/"RAW_BEFORE_ADMIT.json",row)
        if not row["passed"]:raise ValueError("before-admission raw denial failed")
        return row
    except BaseException as error:
        primary=error;preserve_failure(directory/"FAILED.json",error,{
            "session":lambda:None if session is None else session.view(),
            "raw":lambda:[] if guard is None else guard.rows});raise
    finally:
        secondary=None
        for item in (meter,guard):
            if item is not None:
                try:item.close()
                except BaseException as error:secondary=secondary or error
        if primary is None and secondary is not None:raise secondary
