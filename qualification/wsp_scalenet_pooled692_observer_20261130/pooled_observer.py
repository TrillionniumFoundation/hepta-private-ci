"""Observe the real pooled w in the exact original feat return frame.

This does not replace or invoke feat. The caller authenticates the complete
original model/source/data and owns eval/no-grad, state/RNG protection and
whole-process cost. emit must be an authenticated synchronous serialization
sink; arbitrary Python callbacks are not sandboxed by this helper.
"""
import sys
import threading
import time
import types
import hashlib
import numpy as np
import torch

def identity(a):
    return dict(shape=list(a.shape),dtype=a.dtype.str,bytes=a.nbytes,
                sha256=hashlib.sha256(a.tobytes(order="C")).hexdigest())

def index_words(x):
    if isinstance(x,np.ndarray) and x.dtype==np.dtype("<i8") and x.ndim==1:
        return np.ascontiguousarray(x)
    if isinstance(x,torch.Tensor) and x.dtype==torch.int64 and x.ndim==1:
        return x.detach().cpu().contiguous().numpy()
    raise ValueError("original one-dimensional int64 indices")

def f32_copy(x,shape,device):
    if (not isinstance(x,torch.Tensor) or tuple(x.shape)!=shape or x.dtype!=torch.float32
            or x.device!=device or x.requires_grad):
        raise ValueError("original finite F32 no-grad boundary")
    y=x.detach().cpu().contiguous().numpy()
    if y.dtype!=np.dtype("<f4") or not np.isfinite(y).all():
        raise ValueError("finite original F32 words")
    a=np.array(y,dtype="<f4",order="C",copy=True)
    if a.tobytes()!=y.tobytes():raise ValueError("complete copy differs")
    a.flags.writeable=False
    return a

class PooledReturnObserver:
    """Observe exact source function frames during qualified cache_and_replay."""
    def __init__(self,model,source_feat,sets,*,work,emit):
        if work or not isinstance(source_feat,types.FunctionType) or not callable(emit):
            raise ValueError("fresh work and source-bound function/sink")
        bound=model.feat
        if getattr(bound,"__self__",None) is not model or getattr(bound,"__func__",None) is not source_feat:
            raise ValueError("actual original feat method identity")
        if (len(sets)!=3 or tuple(model.proj.shape)!=(692,64) or model.proj.dtype!=torch.float32
                or model.training or torch.is_grad_enabled()):
            raise ValueError("original model and eval/no-grad boundary")
        self.model,self.source,self.emit,self.work=model,source_feat,emit,work
        self.indices=[index_words(x).copy() for x in sets]
        if any(not 1<=len(x)<=65536 for x in self.indices):raise ValueError("view lengths")
        self.index_pins=[identity(x) for x in self.indices]
        self.plan=[(j,start,min(start+32,len(x))) for j,x in enumerate(self.indices)
                   for start in range(0,len(x),32)]
        self.records=[];self.active=None;self.position=0;self.used=False
        self.saved_profile=None;self.callback=self._observe
        self.thread=threading.get_ident()
        work.update(source_calls_attempted=0,source_return_events=0,pooled_records_completed=0,
            pooled_rows_completed=0,sink_calls_attempted=0,sink_calls_completed=0,
            copied_array_bytes=0,complete=False,profile_restored=False,
            extra_model_invocations_on_owned_observer_path=0,
            callback_is_authenticated_here=False,actual_source_is_authenticated_here=False,
            sink_contract="caller-bound synchronous serialization only",
            unqualified_scope="arbitrary callbacks, other threads, and library internals")
    def __enter__(self):
        if self.used:raise ValueError("one observer lifetime")
        self.used=True
        if sys.getprofile() is not None or threading.getprofile() is not None:
            raise ValueError("refuse an existing profiler; no silent replacement")
        self.saved_profile=sys.getprofile()
        self.started_cpu,self.started_wall=time.process_time(),time.monotonic()
        sys.setprofile(self.callback)
        return self
    def _observe(self,frame,event,arg):
        if frame.f_code is not self.source.__code__:
            return
        if event not in ("call","return"):
            return
        t,c=time.monotonic(),time.process_time()
        try:
            if threading.get_ident()!=self.thread or frame.f_locals.get("self") is not self.model:
                raise ValueError("exact current-thread original model frame")
            if event=="call":
                self.work["source_calls_attempted"]+=1
                if self.active is not None or self.position>=len(self.plan):
                    raise ValueError("nonrecursive bounded source-call inventory")
                j,start,end=self.plan[self.position]
                if type(frame.f_locals.get("j")) is not int or frame.f_locals["j"]!=j:
                    raise ValueError("original ordered view")
                idx=index_words(frame.f_locals.get("idx"))
                expected=self.indices[j][start:end]
                if idx.shape!=expected.shape or idx.tobytes()!=expected.tobytes():
                    raise ValueError("complete original chunk32 index identity")
                self.active=(frame,j,start,end)
                return
            self.work["source_return_events"]+=1
            if self.active is None or self.active[0] is not frame:
                raise ValueError("one return for active original feat")
            _,j,start,end=self.active
            if self.model.training or torch.is_grad_enabled():
                raise ValueError("outer eval/no-grad changed")
            pooled=f32_copy(frame.f_locals.get("w"),(end-start,692),self.model.proj.device)
            projected=f32_copy(arg,(end-start,64),self.model.proj.device)
            idx=np.array(self.indices[j][start:end],dtype="<i8",copy=True)
            idx.flags.writeable=False
            record=dict(view=j,row_start=start,row_end=end,indices=idx,pooled=pooled,
                original_feat_return=projected,index_pin=identity(idx),
                pooled_pin=identity(pooled),original_feat_pin=identity(projected))
            self.records.append(record)
            self.work["pooled_records_completed"]+=1
            self.work["pooled_rows_completed"]+=end-start
            self.work["copied_array_bytes"]+=idx.nbytes+pooled.nbytes+projected.nbytes
            self.work["sink_calls_attempted"]+=1
            self.emit(record,dict(self.work))
            self.work["sink_calls_completed"]+=1
            self.position+=1;self.active=None
        except BaseException:
            self.work["callback_failed"]=True
            raise
        finally:
            self.work["callback_CPU_seconds"]=self.work.get("callback_CPU_seconds",0.)+time.process_time()-c
            self.work["callback_wall_seconds"]=self.work.get("callback_wall_seconds",0.)+time.monotonic()-t
    def __exit__(self,typ,exc,tb):
        current=sys.getprofile()
        sys.setprofile(self.saved_profile)
        self.work["profile_restored"]=sys.getprofile() is self.saved_profile
        self.work["profile_was_expected_at_exit"]=current is self.callback
        self.work["pending_source_call_at_exit"]=self.active is not None
        self.work["source_calls_unresolved"]=self.work["source_calls_attempted"]-self.work["source_return_events"]
        self.work["sink_calls_unresolved"]=self.work["sink_calls_attempted"]-self.work["sink_calls_completed"]
        self.work["observer_CPU_seconds"]=time.process_time()-self.started_cpu
        self.work["observer_wall_seconds"]=time.monotonic()-self.started_wall
        if not self.work["profile_restored"]:raise ValueError("profile restoration failed")
        if typ is None:
            if (current is not self.callback or self.active is not None or self.position!=len(self.plan)
                    or self.work["source_calls_attempted"]!=len(self.plan)
                    or self.work["source_return_events"]!=len(self.plan)
                    or self.work["sink_calls_completed"]!=len(self.plan)):
                raise ValueError("complete original source observation inventory")
            if [identity(x) for x in self.indices]!=self.index_pins:
                raise ValueError("stored plan indices changed")
            self.work["complete"]=True
        self.active=None
        return False
