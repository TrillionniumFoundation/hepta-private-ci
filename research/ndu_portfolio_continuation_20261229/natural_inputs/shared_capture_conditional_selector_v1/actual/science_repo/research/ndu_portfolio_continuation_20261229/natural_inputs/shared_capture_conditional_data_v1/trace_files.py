"""Durable bounded public traces and private actual float32 emissions."""
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path

from .bank_io import canonical, identity, write_json

class Journal:
    def __init__(self,path):
        self.path=Path(path);self.rows=0;self.bytes=0
        self.stream=os.fdopen(os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb")

    def emit(self,phase,payload):
        row=dict(index=self.rows,phase=phase,payload=payload)
        raw=canonical(row)+b"\n"
        if self.rows>=32 or len(raw)>131072 or self.bytes+len(raw)>2097152:
            raise ValueError("bounded per-capture trace capacity")
        self.stream.write(raw);self.stream.flush();os.fsync(self.stream.fileno())
        self.rows+=1;self.bytes+=len(raw)
        return row

    def close(self):
        if not self.stream.closed:self.stream.close()
        raw=self.path.read_bytes()
        if len(raw)!=self.bytes:raise ValueError("trace byte count differs")
        return dict(identity(raw),rows=self.rows)

class Emissions:
    def __init__(self,path):
        self.path=Path(path);self.entries=[];self.bytes=0
        self.stream=os.fdopen(os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb")

    def append(self,kind,frame,tensor):
        import torch
        shape=(1,28,28) if kind=="image" else (1,3,32,32)
        if (kind not in ("image","video") or frame not in ((3,) if kind=="image" else (4,5,6,7))
                or not isinstance(tensor,torch.Tensor) or tensor.dtype!=torch.float32
                or tensor.device.type!="cpu" or tuple(tensor.shape)!=shape
                or not bool(torch.isfinite(tensor).all()) or bool((tensor<0).any())
                or bool((tensor>1).any()) or any((r["kind"],r["frame"])==(kind,frame) for r in self.entries)):
            raise ValueError("one exact finite actual committed frame")
        raw=tensor.detach().contiguous().numpy().astype("<f4",copy=False).tobytes()
        if self.bytes+len(raw)>52288:raise ValueError("five-output logical byte cap")
        row=dict(kind=kind,frame=frame,offset=self.bytes,shape=list(shape),
            encoding="float32-little-endian-C",**identity(raw))
        self.stream.write(raw);self.stream.flush();os.fsync(self.stream.fileno())
        self.entries.append(row);self.bytes+=len(raw)
        return row

    def close(self):
        if not self.stream.closed:self.stream.close()
        raw=self.path.read_bytes()
        if len(raw)!=self.bytes:raise ValueError("emission byte count differs")
        return dict(identity(raw),entries=list(self.entries))

def failure_context(stage,error,registry=None,controller=None,meter=None,extra=None):
    cap=1048576
    result=dict(schema="hepta.shared-capture-collector-failure-context.v1",stage=stage,
        error_type=type(error).__name__,error=str(error)[:1024],captured={},omitted={},errors={},
        hard_kill_physical_work_recovery_claim=False,automatic_retry=False)
    fields=[("extra",lambda:extra),
        ("raw_attempts",lambda:None if registry is None else registry.raw_attempts),
        ("raw_returns",lambda:None if registry is None else registry.raw_returns),
        ("meter",lambda:None if meter is None else meter.rows),
        ("admission_observations",lambda:getattr(meter,"observations",None)),
        ("joint_history",lambda:None if controller is None else controller.joint.history),
        ("controller",lambda:None if controller is None else dict(
            phase=controller.joint.control["phase"],round=controller.joint.control["round"],
            progress=controller.joint.control["progress"],failed=controller.joint.failed,
            pending=controller.joint.pending is not None)),
        ("owner",lambda:None if controller is None else controller.joint.owner.inspect(
            controller.joint.frontier.run_id))]
    remaining=cap-65536
    for name,reader in fields:
        try:
            raw=canonical(reader())
            if len(raw)>remaining:result["omitted"][name]=identity(raw)
            else:result["captured"][name]=json.loads(raw);remaining-=len(raw)
        except BaseException as inner:
            result["errors"][name]=dict(type=type(inner).__name__,error=str(inner)[:512])
    if len(canonical(result))>cap:raise ValueError("bounded failure evidence framing")
    return result
