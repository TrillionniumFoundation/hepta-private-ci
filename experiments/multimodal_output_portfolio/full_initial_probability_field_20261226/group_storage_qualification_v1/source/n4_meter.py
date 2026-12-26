"""Pure-research calls: actual return, recorded graph and durable ACK differ."""
import hashlib
import time
from contextlib import AbstractContextManager
from n4_return_pack import PURE_PROFILE

def error_row(error):
    return {"type":type(error).__name__,"message":str(error)}

class Meter:
    def __init__(self,store,*,pure_operations):
        if store.pure_profile != PURE_PROFILE:
            raise ValueError("Explicit pure-research store required")
        if (type(pure_operations) not in (tuple,list,set,frozenset) or not pure_operations
                or any(type(x) is not str or not x or len(x)>160 for x in pure_operations)):
            raise ValueError("Frozen names of pure or read-only research operations required")
        # A source-bound declaration, not a sandbox or purity proof for arbitrary
        # callbacks. External irreversible actions are outside this new profile.
        self.pure_operations=frozenset(pure_operations)
        self.store=store;self.phase="setup";self.case="setup"
        self.calls={};self.ops={};self.logging_errors=[]
        self.serial=0;self.stack=[]
        self.returned_calls={};self.pending_returns={};self.recorded_returns={}
        self.returned_snapshots=self.recorded_returns
        self.completed={};self.recorded_by_role={};self.retained_by_role={}

    def _refresh_retention(self):
        for call_id,row in list(self.pending_returns.items()):
            descriptor=self.store.capture_descriptor(row["capture"])
            if descriptor is None:
                continue
            key=row["phase"]+":"+row["operation"]
            if call_id not in self.recorded_returns:
                self.recorded_returns[call_id]={**row,"frame_sequence":descriptor["frame_sequence"]}
                self.recorded_by_role[key]=self.recorded_by_role.get(key,0)+1
            if descriptor["durable"]:
                self.completed[call_id]={**self.recorded_returns[call_id],"durable":True}
                self.retained_by_role[key]=self.retained_by_role.get(key,0)+1
                del self.pending_returns[call_id]

    def record(self):
        self._refresh_retention()
        frontier=self.store.writer.frontier()
        return {"calls":{k:dict(v) for k,v in sorted(self.calls.items())},
            "arithmetic":dict(sorted(self.ops.items())),
            "logging_errors":[dict(x) for x in self.logging_errors],
            "last_call_id":self.serial,"open_call_ids":list(self.stack),
            "actual_returned_calls":len(self.returned_calls),
            "recorded_return_calls":len(self.recorded_returns),
            "durable_return_calls":len(self.completed),
            "recorded_by_role":dict(sorted(self.recorded_by_role.items())),
            "retained_by_role":dict(sorted(self.retained_by_role.items())),
            "pending_return_ids":sorted(self.pending_returns),
            "actual_returned_without_complete_capture_ids":sorted(set(self.returned_calls)-set(self.recorded_returns)),
            "frontier":{"durable_frames":frontier["durable_frames"],
                "durable_bytes":frontier["durable_bytes"],"completed_frames":frontier["completed_frames"],
                "append_bytes":frontier["append_bytes"],
                "pending_complete_frames":len(frontier["pending_complete_frames"]),
                "open_frame":frontier["open_frame"],"poisoned":frontier["poisoned"]},
            "recorded_count_semantics":"Complete graph appended; group synchronization may still be pending.",
            "retained_count_semantics":"Only returned group fsync plus complete readback advances durable IDs.",
            "lost_process_semantics":"Missing final counters are UNKNOWN; unACKed intent does not prove no call."}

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
        try:
            if label not in self.pure_operations:
                raise ValueError("Operation not declared in this pure research profile")
            self.store.gate()
        except BaseException:
            counter["refused_before_call"]+=1
            try:self.store.event("work_refused_before_call",{**meta,"counts":self.record()})
            except BaseException as logging:
                self.logging_errors.append({"stage":"before_call_refusal",**error_row(logging)})
            raise
        request="call_%06d_request"%call_id
        try:
            if label=="q_step":
                def words(a):
                    return {"dtype":a.dtype.str,"shape":list(a.shape),
                        "c_order_sha256":hashlib.sha256(a.tobytes(order="C")).hexdigest()}
                bound={"parameters":words(args[0]),"state":[words(a) for a in args[1].arrays()],
                       "inputs":words(args[2]),"parent_rollout_call":meta["parent"]}
                request=None
                # Pure numerical ticks use the same bounded group. This is an
                # appended intent, not the former per-tick durable ACK.
                self.store.event("call_intent",{**meta,"request":request,"counts":self.record(),
                    "tick_request_words":bound,"durable_before_call_required":False,
                    "pure_profile":PURE_PROFILE})
            else:
                self.store.capture(request,{"args":args,"kwargs":kwargs},
                    completed_call={**meta,"role":"before_actual_call",
                        "call_intent":True,"request":request,"counts":self.record(),
                        "counter_snapshot_precedes_attempt":True,
                        "durable_before_call_required":False,"pure_profile":PURE_PROFILE})
        except BaseException as logging:
            self.logging_errors.append({"stage":"request_before_attempt",**error_row(logging)})
            raise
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
            row={"capture":name,"operation":label,"phase":self.phase,"case":self.case,
                 "parent":meta["parent"]}
            self.returned_calls[call_id]=row
            self.pending_returns[call_id]=row
            returned={**meta,"role":"actual_return_before_any_assert",
                      "elapsed_seconds":time.monotonic()-start,"counts":self.record()}
            try:
                self.store.capture(name,value,completed_call=returned)
            except BaseException as logging:
                self.logging_errors.append({"stage":"returned_value",**error_row(logging)})
                raise
            finally:
                self._refresh_retention()
            return value
        finally:
            if not self.stack or self.stack[-1]!=call_id:
                raise RuntimeError("Nested actual-call ledger stack changed")
            self.stack.pop()

    def final_index(self):
        self._refresh_retention()
        return {"calls":{str(k):{**v,"recorded":k in self.recorded_returns,
            "durable":k in self.completed,
            "frame_sequence":self.recorded_returns.get(k,{}).get("frame_sequence")}
            for k,v in sorted(self.returned_calls.items())},
            "actual_returned_ids":sorted(self.returned_calls),
            "recorded_ids":sorted(self.recorded_returns),"durable_ids":sorted(self.completed),
            "counts":self.record(),"group_frontier":self.store.writer.frontier()}

    def finish(self):
        # Finalization does not use the before-next-computation deadline. A
        # poisoned I/O group is not retried; outer final controls remain separate.
        self.store.flush("before_final_call_ledger")
        self.store.event("final_actual_counts",self.record())
        self.store.event("complete_return_index",{**self.final_index(),
            "captures_attempted":self.store.capture_sequence,
            "captures_recorded":self.store.captures_recorded,
            "captures_durable":self.store.captures_retained,
            "last_recorded_return_sha256":self.store.last_return_sha256,
            "last_durable_return_sha256":self.store.last_durable_return_sha256,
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
