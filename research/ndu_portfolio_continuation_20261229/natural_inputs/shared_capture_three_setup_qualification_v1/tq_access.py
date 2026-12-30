"""Observe the real pending owner before every feature or model raw read."""
from dataclasses import asdict
from pathlib import Path
from .tq_io import write,identity,deep

class AccessGuard:
    def __init__(self,bank,directory):
        self.bank,self.directory=bank,Path(directory)
        self.directory.mkdir(mode=0o700)
        self.rows=[];self.session=None;self.original=bank.raw
        bank.raw=self.read
    def attach(self,session):
        if self.session is not None:raise ValueError("one guard binding")
        self.session=session
    def read(self,request,kind):
        row=dict(request=request,kind=kind,entered=True,admission_checked=False,returned=False)
        self.rows.append(row);primary=None
        try:
            s=self.session
            if s is None or request!=s.registry.request["request_id"] or kind not in ("image","video"):
                raise ValueError("same guarded current request")
            j=s.joint
            if j.pending is None:raise ValueError("raw/feature read requires actual pending admission")
            batch_id,tickets=j.pending
            batch=s.owner.inspect_batch(s.run_id,batch_id);view=s.owner.inspect(s.run_id)
            rows={r["process_id"]:r for r in view["processes"]}
            if (batch["outcome"]!="pending" or batch["tickets"]!=[asdict(t) for t in tickets]
                    or tickets[0].frontier.process_id!="controller"):
                raise ValueError("the actual complete pending batch")
            if tickets[0].action=="setup":
                if len(tickets)!=1 or kind!="video" or view["run"]["used_operations"]!=1:
                    raise ValueError("one paid setup feature read")
                role="paid-feature"
            else:
                selected=[t for t in tickets if t.frontier.process_id==kind]
                if len(selected)!=1 or selected[0].action!="initialize":
                    raise ValueError("raw only for the selected admitted initializer")
                role="model-initialization"
            for t in tickets:
                p=rows[t.frontier.process_id]
                if p["status"]!="pending" or p["pending_operation"]!=t.operation_id:
                    raise ValueError("all actual members pending")
            row.update(admission_checked=True,role=role,batch_id=batch_id,
                tickets=[asdict(t) for t in tickets],owner_used_operations=view["run"]["used_operations"],
                owner_remaining=view["run"]["remaining"])
            result=self.original(request,kind)
            row.update(returned=True,returned_identity=identity(result))
            return result
        except BaseException as error:
            primary=error;row.update(error_type=type(error).__name__,error=str(error)[:1024])
            raise
        finally:
            try:write(self.directory/(str(len(self.rows)-1).zfill(3)+".json"),deep(row))
            except BaseException as secondary:
                row["retention_error"]=type(secondary).__name__
                if primary is None:raise
    def close(self):
        self.bank.raw=self.original
