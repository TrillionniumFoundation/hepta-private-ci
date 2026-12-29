"""Framed actual-call ledger; frozen numerical kernels and their call sequence are unchanged."""
import hashlib
import time
from contextlib import AbstractContextManager

def error_row(error):
    return {"type":type(error).__name__,"message":str(error)}

class Meter:
    def __init__(self,store):
        self.store=store;self.phase="setup";self.case="setup"
        self.calls={};self.ops={};self.logging_errors=[]
        self.serial=0;self.stack=[];self.completed={};self.retained_by_role={}
    def record(self):
        return {"calls":{k:dict(v) for k,v in sorted(self.calls.items())},
            "arithmetic":dict(sorted(self.ops.items())),
            "logging_errors":[dict(x) for x in self.logging_errors],
            "last_call_id":self.serial,"open_call_ids":list(self.stack),
            "retained_by_role":dict(sorted(self.retained_by_role.items())),
            "retained_count_semantics":"Capture returned successfully; a failure may leave an unacknowledged complete frame."}
    def arithmetic(self,name):
        if name.endswith("_attempted"):self.store.gate()
        self.ops[name]=self.ops.get(name,0)+1
    def snapshot(self,label,value,completed_call=None):
        self.serial+=1;name="snapshot_%06d_%s"%(self.serial,label)
        self.store.capture(name,value,completed_call=completed_call)
        return name
    def call(self,label,function,*args,**kwargs):
        key=self.phase+":"+label
        counter=self.calls.setdefault(key,{"requested":0,"attempted":0,"returned":0,"failed":0,
                                          "refused_before_call":0})
        counter["requested"]+=1
        self.serial+=1;call_id=self.serial
        meta={"id":call_id,"parent":self.stack[-1] if self.stack else None,
              "case":self.case,"phase":self.phase,"operation":label}
        try:self.store.gate()
        except BaseException:
            counter["refused_before_call"]+=1
            self.store.event("work_refused_before_call",{**meta,"counts":self.record()})
            raise
        request="call_%06d_request"%call_id
        if label=="q_step":
            # All request words are already in the complete rollout request and
            # prior retained Step. These exact hashes identify this tick's view.
            def words(a):
                return {"dtype":a.dtype.str,"shape":list(a.shape),
                    "c_order_sha256":hashlib.sha256(a.tobytes(order="C")).hexdigest()}
            bound={"parameters":words(args[0]),"state":[words(a) for a in args[1].arrays()],
                   "inputs":words(args[2]),"parent_rollout_call":meta["parent"]}
            request=None
        else:
            # The complete request and intent/counter snapshot share one durable
            # capture. No function may start until capture acknowledgement.
            self.store.capture(request,{"args":args,"kwargs":kwargs},
                completed_call={**meta,"role":"before_actual_call",
                    "call_intent":True,"request":request,"counts":self.record(),
                    "counter_snapshot_precedes_attempt":True})
        if label=="q_step":
            # Tick inputs remain bound to already retained rollout/Step words;
            # the independent before-call durable intent is unchanged.
            self.store.event("call_intent",{**meta,"request":request,"counts":self.record(),
                "tick_request_words":bound})
        counter["attempted"]+=1;self.stack.append(call_id)
        start=time.monotonic()
        try:value=function(*args,**kwargs)
        except BaseException as error:
            counter["failed"]+=1
            try:self.store.event("call_failed",{**meta,"error":error_row(error),
                "elapsed_seconds":time.monotonic()-start,"counts":self.record()})
            except BaseException as logging:
                self.logging_errors.append({"stage":"call_failed",**error_row(logging)})
            raise
        else:
            counter["returned"]+=1
            name="call_%06d_return"%call_id
            returned={**meta,"role":"actual_return_before_any_assert",
                      "elapsed_seconds":time.monotonic()-start,"counts":self.record()}
            try:
                self.store.capture(name,value,completed_call=returned)
                self.completed[call_id]={"capture":name,"operation":label,"phase":self.phase,"case":self.case}
                self.retained_by_role[key]=self.retained_by_role.get(key,0)+1
            except BaseException as logging:
                self.logging_errors.append({"stage":"returned_value",**error_row(logging)})
                raise
            return value
        finally:
            if not self.stack or self.stack[-1]!=call_id:
                raise RuntimeError("Nested actual-call ledger stack changed")
            self.stack.pop()

    def finish(self):
        self.store.event("final_actual_counts",self.record())
        self.store.event("complete_return_index",{"calls":{str(k):v for k,v in sorted(self.completed.items())},
            "captures_attempted":self.store.capture_sequence,
            "last_return_sha256":self.store.last_return_sha256,
            "total_raw_bytes":self.store.bytes})

class Patch(AbstractContextManager):
    """Observe original functions in this isolated process and restore them exactly."""
    def __init__(self,meter):
        self.meter=meter;self.originals=[]
    def bind(self,owner,name,label):
        original=getattr(owner,name)
        def wrapped(*args,**kwargs):
            return self.meter.call(label,original,*args,**kwargs)
        self.originals.append((owner,name,original));setattr(owner,name,wrapped)
    def __enter__(self):
        import qvi_batch as q
        import natural400_input as inp
        import natural400_readout as readout
        import natural400_heads as heads
        import natural400_composed as composed
        import natural400_core as core
        import natural400_adjoint as adjoint
        import natural400_media as media
        import memory_codec as memory
        import neural_media_codecs as codec
        from natural400_kernel import FrozenInnovationKernel
        rows=((inp,"weights","input_owner"),(heads,"make_owner","head_owner"),
              (core,"make_owner","core_owner"),(core,"forward","tree_forward"),
              (inp,"forward","input_forward"),(inp,"pullback","input_pullback"),
              (q,"initial_state","q_initial"),(q,"initial_pullback","q_initial_pullback"),
              (q,"rollout","q_rollout"),(q,"step","q_step"),(q,"pullback","q_pullback"),
              (readout,"forward","readout_forward"),(readout,"pullback","readout_pullback"),
              (composed,"forward","composed_forward"),(heads,"pullback","head_pullback"),
              (core,"actor","actor"),(FrozenInnovationKernel,"evaluate","kernel_forward"),
              (FrozenInnovationKernel,"pullback","kernel_pullback"),
              (adjoint,"proposal_pullback","tree_pullback"))
        for row in rows:self.bind(*row)
        # Any unexpected codec/target route records an actual attempted call and
        # fails before executing it. Restoring old Memory bytes needs none.
        for owner,name in ((codec,"decode"),(memory,"admit"),(memory,"serialize_integers"),
                           (media,"compose"),(media,"exact_reward"),(core,"emit"),(core,"emit_all")):
            original=getattr(owner,name)
            label="forbidden_"+owner.__name__+"_"+name
            def denied(*args,_label=label,**kwargs):
                def fail(*a,**k):raise RuntimeError("Outside fixed fullchain role: "+_label)
                return self.meter.call(_label,fail,*args,**kwargs)
            self.originals.append((owner,name,original));setattr(owner,name,denied)
        return self
    def __exit__(self,kind,value,tb):
        for owner,name,original in reversed(self.originals):setattr(owner,name,original)
        self.originals.clear()
        return False
