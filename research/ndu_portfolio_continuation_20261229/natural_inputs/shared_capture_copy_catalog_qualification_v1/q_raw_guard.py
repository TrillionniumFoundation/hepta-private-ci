"""Observe each request-byte access before the original reader is allowed to run."""
from dataclasses import asdict
from pathlib import Path
import time
from .q_io import write

class RawGuard:
    def __init__(self,bank,directory):
        self.bank,self.original=bank,bank.raw
        self.directory=Path(directory);self.directory.mkdir(mode=0o700,parents=True)
        self.session=None;self.rows=[];self.closed=False
        bank.raw=self.read

    def attach(self,session):
        if self.session is not None:raise ValueError("one raw observer attachment")
        self.session=session

    def read(self,request_id,kind):
        row=dict(index=len(self.rows),request_id=request_id,kind=kind,original_reader_entered=False,
                 returned=False,owner_checked=False)
        self.rows.append(row);started=time.perf_counter();primary=None
        try:
            if self.session is None or self.session.joint.pending is None:
                raise ValueError("raw_request_before_actual_pending_rejected")
            j=self.session.joint;batch_id,tickets=j.pending
            actual=j.owner.inspect_batch(j.frontier.run_id,batch_id)
            view=j.owner.inspect(j.frontier.run_id)
            processes={r["process_id"]:r for r in view["processes"]}
            if (actual["outcome"]!="pending" or actual["tickets"]!=[asdict(t) for t in tickets]
                    or any(processes[t.frontier.process_id]["status"]!="pending" for t in tickets)):
                raise ValueError("all tickets must be pending before any raw reader")
            if request_id!=self.session.registry.request["request_id"]:
                raise ValueError("same bound current capture")
            row.update(owner_checked=True,batch_id=batch_id,tickets=[asdict(t) for t in tickets],
                used_operations=view["run"]["used_operations"],remaining=view["run"]["remaining"],
                original_reader_entered=True)
            raw=self.original(request_id,kind)
            row.update(returned=True,returned_bytes=len(raw))
            return raw
        except BaseException as error:
            primary=error;row.update(error_type=type(error).__name__,error=str(error)[:1024]);raise
        finally:
            row["wall_seconds"]=time.perf_counter()-started
            try:write(self.directory/(str(row["index"]).zfill(3)+".json"),row)
            except BaseException as secondary:
                row["retention_error"]=type(secondary).__name__+":"+str(secondary)[:512]
                if primary is None:raise

    def close(self):
        if not self.closed:
            self.bank.raw=self.original;self.closed=True
