"""One charged Work across a role; complete per-request logs plus an aggregate cap."""
from pathlib import Path
import time
from qp_arithmetic import Work
from qp_store import Store, encoded

TOTAL_LOG_CAP=256<<20


class QPLog:
    def __init__(self,root,deadline):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False)
        self.current=None;self.used=0;self.requests=0;self.consumers=0
        self.work=Work(deadline=deadline,emit=self.emit)
        self.finished=[]

    def _charge(self,raw):
        if self.used+len(raw)>TOTAL_LOG_CAP:
            raise RuntimeError("Aggregate QP original-prefix cap; no reset or refund")
        self.used+=len(raw)

    def begin(self,name):
        if self.current is not None or self.work.head_start is not None or self.work.column is not None:
            raise ValueError("An earlier charged request remains active")
        if not name or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for c in name):
            raise ValueError("Fixed QP request directory")
        self.current=Store(self.root/name)
        self.emit("request_opened",name=name,global_before=dict(self.work.counts))

    def emit(self,event_name,**fields):
        if self.current is None:
            raise RuntimeError("No durable QP request is open")
        raw=encoded({"sequence":self.current.sequence,"event":event_name,"fields":fields})
        self._charge(raw)
        self.current.event(event_name,**fields)

    def save(self,name,value):
        self._charge(encoded(value))
        self.current.save(name,value)

    def end(self):
        if self.current is not None:
            current=self.current
            self.current=None
            current.close()
            self.finished.append({"directory":current.root.name,"records":current.sequence,"bytes":current.bytes})

    def result(self):
        return {"work_counts":dict(self.work.counts),"completed_head_solves":self.requests,
            "completed_head_consumers":self.consumers,"actual_qp_log_bytes_attempted":self.used,
            "log_cap":TOTAL_LOG_CAP,"request_logs":list(self.finished),
            "active_head":self.work.head_identity,"active_column":self.work.column,
            "all_producer_and_consumer_calls_share_one_Work":True,
            "wrapper_counts_exclude_python_model_arrays_serialization_and_unwrapped_bookkeeping":True}
