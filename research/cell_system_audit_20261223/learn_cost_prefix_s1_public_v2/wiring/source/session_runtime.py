"""Measured original unit sessions; every child, optimizer, input and verifier is enclosed."""
import pathlib
import traceback
from bindings import require,pinned,decode,unit,MAX_ACTIVE_NS,ARMS,SEEDS
from phase import Phase,interval
from phase_finalize import finish,check_original_phases
import runtime_measure as measure
import process_once
import invocations
import raw_projection
from incremental_cost import VerifiedCostPrefix, binding_for

class UnitSession:
    def __init__(self,*,arm,seed,unit_root,transport_root,source_root,config_pin,go_pin,
                 config,references,records,envelope):
        self.arm,self.seed,self.identity=arm,seed,unit(arm,seed)
        self.root,self.transport=pathlib.Path(unit_root),pathlib.Path(transport_root)
        self.source_root=pathlib.Path(source_root)
        self.config_pin,self.go_pin,self.config=config_pin,go_pin,config
        self.references,self.records=references,records
        require(type(records) is VerifiedCostPrefix, "owned immutable cost prefix")
        records.require_binding(binding_for(self.root.parent.parent,config_pin,go_pin,
            config["source_manifest"],envelope["before"]))
        check_original_phases(self.root,records,self.identity)
        report=records.unit_report(self.identity)
        require(not report["unresolved_phases"]
                and all(report["counts"][x]["exact"] is not None for x in ("reader_calls","native_calls")),
                "no resumed session after unknown original work")
        require(all(v!="VIOLATION" for v in report["budget_status"].values()),"original resource limit")
        used=report["active_ns"] or 0
        require(used<MAX_ACTIVE_NS,"remaining original active budget")
        require(envelope["unit"]==self.identity and envelope["original_used_ns"]>=used
                and envelope["deadline_ns"]==envelope["before"]["clock"]["monotonic_ns"]
                    +MAX_ACTIVE_NS-envelope["original_used_ns"],"original gross unit envelope")
        current=measure.snapshot(self.root,exclusive=True)
        measure.difference(envelope["before"],current)
        require(current["clock"]["monotonic_ns"]<envelope["deadline_ns"],"unrefreshed gross budget")
        self.last=envelope["before"]
        self.deadline_ns=envelope["deadline_ns"]
        self.stopped=False
        self.inflight=None

    def before(self):
        require(not self.stopped and self.inflight is None,"no replacement for original unfinished phase")
        current=measure.snapshot(self.root,exclusive=True)
        measure.difference(self.last,current)
        require(current["retained_unit_output_bytes"]<=measure.LIMIT_OUTPUT
                and current["clock"]["monotonic_ns"]<self.deadline_ns,"remaining original resources")
        return self.last

    def host(self,phase_id,generation,stage,function,native_cap=0):
        # The original cost ledger requires globally unique phase identities.
        phase_id=f"a4.a{ARMS.index(self.arm)}.s{SEEDS.index(self.seed)}.{phase_id}"
        phase=Phase(self,phase_id,generation,stage,native_cap)
        self.inflight=phase.phase_id
        try:
            value=function(phase)
            require(phase.counts["native_calls"]["exact"]==native_cap,
                    "all and only the fixed original native phase completed")
        except BaseException:
            finish(self,phase,"FAILED",traceback.format_exc())
            raise
        receipt=finish(self,phase,"COMPLETE")
        return value,receipt

    def a2(self,*,generation,stage,ordinal,checkpoint_slot,windows,head,expected_head_sha,
           profile_pin,chain=None,training_batch=None):
        # Same literal fixed encoding as frozen invocations.assemble; checked
        # again against actual input before the one dispatch below.
        stage_code={"train":"tr","validation_parent":"vp","validation_candidate":"vc",
                    "next_use":"nu","E_theta0":"e0","E_adopted1":"e1","E_adopted2":"e2"}[stage]
        slot_code={"theta0":"t0","parent":"p","candidate":"c","adopted1":"a1",
                   "adopted2":"a2","parent_reload":"pl","selected_next_use":"sn"}[checkpoint_slot]
        phase_id=f"a2.a{ARMS.index(self.arm)}.s{SEEDS.index(self.seed)}.g{generation}.{stage_code}.{slot_code}.{ordinal:03d}"
        phase=Phase(self,phase_id,generation,stage,reader_cap=len(windows))
        self.inflight=phase.phase_id
        assembled=None
        try:
            sample=measure.clock()
            span=self.deadline_ns-sample["monotonic_ns"]
            require(span>0,"original active deadline before input assembly")
            assembled=invocations.assemble(
                arm=self.arm,seed=self.seed,generation=generation,stage=stage,ordinal=ordinal,
                checkpoint_slot=checkpoint_slot,windows=list(windows),head=head,
                expected_head_sha=expected_head_sha,profile_pin=profile_pin,
                binary_sha=self.config["a2_binary"]["sha256"],
                a2_source_manifest_sha=self.config["a2_source_manifest"]["sha256"],
                original_cost_records=self.records,references=self.references,
                outer_begin_sample=sample,span_ns=span,unit_root=self.root,transport_root=self.transport,
                chain=chain,training_batch=training_batch)
            require(assembled["phase_id"]==phase.phase_id
                    and assembled["reader_reserved"]==phase.counts["reader_calls"]["reserved"],
                    "the original prepaid operation is the actual A2 input")
            actual=process_once.execute(directory=phase.root,executable_pin=self.config["a2_binary"],
                args=["--input",assembled["input"]["path"],"--input-sha256",assembled["input"]["sha256"]],
                deadline_ns=self.deadline_ns,context_pin=assembled["input"])
            phase.receipts.extend(actual["raw_receipts"])
            require(actual["result"]["status"]=="COMPLETE","actual A2 child failed or late")
            facts=raw_projection.original_invocation(assembled["input"],self.config["a2_qualification"],
                                                     self.references["a2_retained_checker"],
                                                     capacity_config=self.config)
            phase.counts["reader_calls"]=interval(len(windows),len(windows),len(windows),len(windows))
            phase.counts["reader_completed_records"]=len(windows)
        except BaseException:
            finish(self,phase,"FAILED",traceback.format_exc(),
                   None if assembled is None else assembled["input"])
            raise
        receipt=finish(self,phase,"COMPLETE",input_pin=assembled["input"],verified=facts)
        return {"facts":facts,"input":assembled["input"],"cost":receipt,
                "training_binding":assembled["training_binding"]}

    def pause(self,phase_id,generation,retention):
        # Last active phase covers preceding ledger writes and all supplied
        # retention/closure work. A later session subtracts the original records.
        return self.host(phase_id,generation,"retention",retention)
