"""One prepaid original scientific phase; no native retry or reconstructed return."""
import pathlib
import time
from bindings import require,pin,pinned,decode,put_json
import process_once
import native_retained

class WorkFailure(RuntimeError):
    def __init__(self,projection,message):
        super().__init__(message)
        self.projection=projection

def interval(reserved,lower=0,upper=0,exact=0):
    return {"reserved":reserved,"lower":lower,"upper":upper,"exact":exact}

def counts(native_cap=0,reader_cap=0):
    return {"reader_calls":interval(reader_cap),"native_calls":interval(native_cap),
            "reader_completed_records":0,"native_returned":0,"host_refusals":0,
            "head_decodes":0,"source_rows":0,"attention_pairs":0,"publications":0,"journal_frames":0}

class Phase:
    def __init__(self,session,phase_id,generation,stage,native_cap=0,reader_cap=0):
        self.session=session
        self.phase_id,self.generation,self.stage=phase_id,generation,stage
        self.before=session.before()
        self.root=session.root/("phase."+phase_id)
        self.root.mkdir(mode=0o700)
        self.deadline_ns=session.deadline_ns
        self.counts=counts(native_cap,reader_cap)
        self.receipts=[]
        self.attempted=0
        self.failed=False
        self.intent=put_json(self.root/"PHASE_BEGIN.json",{
            "schema":"hepta.learn.har.a4-phase-begin.v2","unit":session.identity,
            "phase_id":phase_id,"learning_generation":generation,"stage":stage,
            "actual_before":self.before,"original_resume_deadline_ns":self.deadline_ns,
            "native_reserved":native_cap,"reader_reserved":reader_cap,"automatic_retries":0,
        },65536)
        self.receipts.append(self.intent)

    def native(self,prepared):
        require(not self.failed and self.attempted<self.counts["native_calls"]["reserved"],
                "same prepaid native phase; no retry after failure")
        require(time.monotonic_ns()<self.deadline_ns,"original unit deadline before dispatch")
        index=self.attempted
        self.attempted+=1
        bound=self.counts["native_calls"]
        bound.update(upper=bound["lower"]+1,exact=None)
        directory=pathlib.Path(prepared["input"]["path"]).parent
        context=decode(pinned(prepared["provenance"],65536))
        require(context["unit"]==self.session.identity
                and context["learning_generation"]==self.generation,"original native unit/generation")
        c=self.before["clock"]
        cfg=self.session.config
        dispatch=put_json(directory/"DISPATCH.json",{
            "schema":"hepta.learn.har.a4-native-dispatch.v2","unit":self.session.identity,
            "learning_generation":self.generation,"stage":"train","role":prepared["role"],
            "phase_id":self.phase_id,"ordinal":index,"attempt":1,"automatic_retries":0,
            "execution_inputs":self.session.config_pin,"execution_go":self.session.go_pin,
            "source_manifest":cfg["source_manifest"],"library":cfg["libraries"][prepared["role"]],
            "input":prepared["input"],"provenance":prepared["provenance"],
            "original_clock":{"kind":"CLOCK_MONOTONIC","boot_id":c["boot_id"],
                "time_namespace":c["time_namespace"],"started_ns":c["monotonic_ns"],
                "deadline_ns":self.deadline_ns},
        },65536)
        actual=process_once.execute(directory=directory,executable_pin=cfg["python"],
            args=["-B",str(self.session.source_root/"source/native_science_child.py"),
                  "--dispatch",dispatch["path"],"--dispatch-sha256",dispatch["sha256"],
                  "--source-root",str(self.session.source_root)],
            deadline_ns=self.deadline_ns,context_pin=dispatch)
        self.receipts.extend(actual["raw_receipts"])
        try:
            before=decode(pinned(pin(directory/"F0_BEGIN.json",32768),32768))
            returned=decode(pinned(pin(directory/"F0_RETURN.json",32768),32768))
            require(before["scientific_dispatch"]==dispatch
                    and before["original_clock"]==decode(pinned(dispatch,65536))["original_clock"]
                    and returned["native_confirmed"]==1,"same actual original attempt")
            bound["lower"]+=1
            bound.update(upper=bound["lower"],exact=bound["lower"])
            self.counts["native_returned"]+=1
        except Exception:
            pass
        try:
            value=native_retained.completed(directory,prepared,cfg["libraries"][prepared["role"]],
                                           cfg["source_manifest"],dispatch)
            require(bound["exact"]==self.attempted,"all original attempts accounted")
            return value
        except BaseException:
            self.failed=True
            raise
