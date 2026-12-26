"""One charged Work and durable request/role channels under one original-prefix cap."""
import json
from pathlib import Path
from qp_arithmetic import Work
from qp_store import Store, encoded

TOTAL_LOG_CAP=256<<20


class LogFinalizationError(RuntimeError):
    def __init__(self,errors):
        self.errors=[dict(x) for x in errors]
        super().__init__(json.dumps(self.errors,sort_keys=True))


class QPLog:
    def __init__(self,root,deadline):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False)
        self.role_events=Store(self.root/"role_events")
        self.current=None;self.used=0;self.requests=0;self.consumers=0
        self.work=Work(deadline=deadline,emit=self.emit)
        self.finished=[];self.close_errors=[]
        self.role_close_attempted=False;self.role_close_succeeded=False
        self.last_work_refusal_bytes=None

    def _charge(self,raw):
        if self.used+len(raw)>TOTAL_LOG_CAP:
            raise RuntimeError("Aggregate QP original-prefix cap; no reset or refund")
        self.used+=len(raw)

    def begin(self,name):
        if (self.current is not None or self.work.head_start is not None or self.work.column is not None
                or self.role_close_attempted):
            raise ValueError("An earlier request is active or the role has ended")
        if not name or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for c in name):
            raise ValueError("Fixed QP request directory")
        self.current=Store(self.root/name)
        self.emit("request_opened",name=name,global_before=dict(self.work.counts))

    def emit(self,event_name,**fields):
        if self.role_close_attempted:
            raise RuntimeError("The role journal has already entered finalization")
        destination=self.current if self.current is not None else self.role_events
        raw=encoded({"sequence":destination.sequence,"event":event_name,"fields":fields})
        if event_name=="work_refused":
            # Immutable snapshot before either quota admission or physical write.
            # If logging itself fails, the final counter receipt retains this
            # attempted rejection without claiming the journal write completed.
            self.last_work_refusal_bytes=raw
        self._charge(raw)
        destination.event(event_name,**fields)

    def save(self,name,value):
        if self.current is None or self.role_close_attempted:
            raise RuntimeError("A request is required for its complete saved artifact")
        self._charge(encoded(value))
        self.current.save(name,value)

    def end(self):
        if self.current is None:
            return
        current=self.current;self.current=None;closed=False
        try:
            current.close();closed=True
        except BaseException as error:
            item={"stage":"request_close","directory":current.root.name,
                  "type":type(error).__name__,"message":str(error)}
            self.close_errors.append(item)
            try:
                self.emit("request_close_failed",record=item,counts=dict(self.work.counts))
            except BaseException as retained:
                self.close_errors.append({"stage":"request_close_failure_retention",
                    "directory":current.root.name,"type":type(retained).__name__,"message":str(retained)})
            raise
        finally:
            self.finished.append({"directory":current.root.name,"records":current.sequence,
                                  "bytes":current.bytes,"close_succeeded":closed})

    def close(self):
        if self.role_close_attempted:
            raise LogFinalizationError(self.close_errors or
                [{"stage":"duplicate_finalization","type":"RuntimeError","message":"No repeated close attempt"}])
        before=len(self.close_errors)
        try:
            self.end()
        except BaseException as error:
            # end normally records its exact failure. Preserve an unexpected
            # failure too; independent role close never turns it into success.
            if len(self.close_errors)==before:
                self.close_errors.append({"stage":"request_close_unrecorded","directory":None,
                    "type":type(error).__name__,"message":str(error)})
        self.role_close_attempted=True
        try:
            self.role_events.close()
            self.role_close_succeeded=True
        except BaseException as error:
            self.close_errors.append({"stage":"role_close","directory":"role_events",
                "type":type(error).__name__,"message":str(error)})
        if self.close_errors:
            raise LogFinalizationError(self.close_errors)

    def result(self):
        return {"work_counts":dict(self.work.counts),"completed_head_solves":self.requests,
            "completed_head_consumers":self.consumers,"actual_qp_log_bytes_attempted":self.used,
            "log_cap":TOTAL_LOG_CAP,"request_logs":list(self.finished),
            "role_log":{"directory":"role_events","records":self.role_events.sequence,
                "bytes":self.role_events.bytes,"close_attempted":self.role_close_attempted,
                "close_succeeded":self.role_close_succeeded},
            "close_errors":[dict(x) for x in self.close_errors],
            "last_work_refusal_attempt":None if self.last_work_refusal_bytes is None
                else json.loads(self.last_work_refusal_bytes),
            "active_head":self.work.head_identity,"active_column":self.work.column,
            "all_producer_and_consumer_calls_share_one_Work":True,
            "wrapper_counts_exclude_python_model_arrays_serialization_and_unwrapped_bookkeeping":True}
