"""Bounded host observation; declared fees and real elapsed work are different fields."""
import time
from .three_contract import Unsupported

def call(row,phase,function,*args,**kwargs):
    events=row.setdefault("host_events",[])
    if len(events)>=96 or type(phase) is not str or len(phase)>64:
        raise Unsupported("fixed bounded host event contract")
    record=dict(phase=phase,entered=True,completed=False,wall_ns=None,
        elapsed_scope="inclusive; nested intervals must not be summed as disjoint CPU")
    events.append(record);started=time.perf_counter_ns();primary=None
    try:
        value=function(*args,**kwargs);record["completed"]=True
        return value
    except BaseException as error:
        primary=error;record.update(error_type=type(error).__name__,error=str(error)[:512])
        raise
    finally:
        try:record["wall_ns"]=time.perf_counter_ns()-started
        except BaseException as error:
            record["timing_failure"]=type(error).__name__
            if primary is None:raise
