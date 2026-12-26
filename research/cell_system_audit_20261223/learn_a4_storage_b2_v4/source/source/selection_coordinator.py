"""Two fixed generations and three fresh E uses; no execution at import."""
import copy
import pathlib
from bindings import require,pin,put_json
from phase import WorkFailure
from head_artifacts import copy_original_readback
from generation_optimizer import train_candidate
from selection_facts import selection_of,payload_of,source,evaluate,retain_closure
import chain_bridge
import failure_bridge

def generation(*,session,curator,chain,generation,parent_state,profile_pin,schedule_pin,
               modules,dependencies,dependency_pin,bootstrap=None):
    parent_load=parent_evaluation=candidate_evaluation=candidate_head=None
    parent_actual=None
    head_pin=parent_state["head"]
    head={"kind":"file","artifact":head_pin}
    parent_retained=parent_state
    committed=False
    try:
        if generation==2:
            require(parent_state["selection"] is not None,"actual retained owner is required for gen2")
            loaded=session.a2(generation=2,stage="next_use",ordinal=0,checkpoint_slot="parent_reload",
                windows=[],head={"kind":"owner","selection":parent_state["selection"]},
                expected_head_sha=head_pin["sha256"],profile_pin=profile_pin,chain=chain)
            parent_load=loaded["facts"]
            directory=pathlib.Path(loaded["facts"]["invocation"]["output_directory"])
            def retain_parent(phase):
                return copy_original_readback(phase.root/"accepted-parent-full-head.json",
                    pin(directory/"ORIGINAL_OWNER_READBACK.json",65536),payload_of(loaded),head_pin["sha256"])
            head_pin,_=session.host("g2.retain-actual-parent",2,"publication",retain_parent)
            head={"kind":"file","artifact":head_pin}
            parent_actual=loaded
        parent_evaluation,parent_rows=evaluate(session=session,curator=curator,chain=chain,
            generation=generation,stage="validation_parent",slot="parent",head=head,
            head_sha=head_pin["sha256"],profile_pin=profile_pin,modules=modules,prefix=bootstrap)
        if parent_actual is None:
            parent_actual=parent_rows[0]
        parent_retained={"head":payload_of(parent_rows[-1]),"selection":selection_of(parent_rows[-1]),
                         "canonical_head":parent_evaluation["head"]}
        selected_retained=parent_retained
        next_use=None
        if session.arm!="frozen":
            candidate=train_candidate(session=session,generation=generation,parent_pin=head_pin,
                parent_a2=parent_actual,curator=curator,schedule_pin=schedule_pin,profile_pin=profile_pin,
                chain=chain,modules=modules,dependencies=dependencies,dependency_pin=dependency_pin)
            candidate_evaluation,candidate_rows=evaluate(session=session,curator=curator,chain=chain,
                generation=generation,stage="validation_candidate",slot="candidate",
                head={"kind":"file","artifact":candidate["candidate"]},
                head_sha=candidate["candidate"]["sha256"],profile_pin=profile_pin,modules=modules)
            candidate_head=candidate_evaluation["head"]
            def numeric_gate(phase):
                gate=modules["exact_metrics"].numeric_selection(
                    parent_evaluation["metric"],candidate_evaluation["metric"])
                put_json(phase.root/"ORIGINAL_GATE.json",{
                    "gate":gate,"parent":parent_evaluation["metric"].to_json(),
                    "candidate":candidate_evaluation["metric"].to_json(),
                    "one_candidate":candidate,"runtime_authority":False},1048576)
                return gate
            gate,_=session.host(f"g{generation}.numeric-gate",generation,"publication",numeric_gate)
            if gate["status"]=="NUMERIC_ADMISSIBLE":
                # Predeclared legal next-use, never a held-out utility estimate.
                probe=curator.rows("V"+str(generation))[0]
                selected=session.a2(generation=generation,stage="next_use",ordinal=1,
                    checkpoint_slot="selected_next_use",windows=[probe],head=source(candidate_rows[-1]),
                    expected_head_sha=candidate["candidate"]["sha256"],profile_pin=profile_pin,chain=chain)
                next_use=selected["facts"]
                selected_retained={"head":payload_of(selected),"selection":selection_of(selected),
                                   "canonical_head":candidate_head}
        original_events=modules["chain_records"].row_digest(chain.events)
        def preview_close(phase):
            # Offline bookkeeping preview only. No owner or production authority is cloned.
            preview=copy.deepcopy(chain)
            closed=chain_bridge.close_success(chain=preview,arm=session.arm,seed=session.seed,
                generation=generation,parent_evaluation=parent_evaluation,
                candidate_evaluation=candidate_evaluation,parent_load=parent_load,
                next_use=next_use,references=modules)
            put_json(phase.root/"READY_RECORD.json",closed,8*1048576)
            return closed
        closed,_=session.host(f"g{generation}.prepare-closure",generation,"publication",preview_close)
        require(modules["chain_records"].row_digest(chain.events)==original_events,
                "same original chain at the single-controller commit")
        event=chain.close_generation(session.arm,session.seed,generation,closed["record"])
        require(event==closed["event"],"original qualified ledger consumes the complete record")
        committed=True
        require(chain.state(session.arm,session.seed)["heads"][-1].to_json()==selected_retained["canonical_head"],
                "actual selected full head equals retained bytes")
        closure,_=session.host(f"g{generation}.retain-closure",generation,"retention",
            lambda phase:retain_closure(session,generation,closed))
        return {"status":"CLOSED","retained":selected_retained,"closure":closure}
    except WorkFailure as failure:
        if committed:
            # Never repeat closure or retroactively relabel an already emitted ledger event.
            raise
        closed=failure_bridge.close_original_failure(chain=chain,arm=session.arm,seed=session.seed,
            generation=generation,projection=failure.projection,parent_load=parent_load,
            parent_evaluation=parent_evaluation,candidate_evaluation=candidate_evaluation,
            candidate_head=candidate_head)
        return {"status":"FAILED_OR_UNKNOWN","retained":parent_retained,
                "closure":retain_closure(session,generation,closed),"original_failure":failure.projection}

def e_slots(*,session,curator,chain,states,profile_pin,modules):
    result=[]
    for slot,head in enumerate(states):
        stage=("E_theta0","E_adopted1","E_adopted2")[slot]
        score,rows=evaluate(session=session,curator=curator,chain=chain,generation=slot,
            stage=stage,slot=("theta0","adopted1","adopted2")[slot],head={"kind":"file","artifact":head["head"]},
            head_sha=head["head"]["sha256"],profile_pin=profile_pin,modules=modules)
        before=modules["chain_records"].row_digest(chain.events)
        def preview(phase):
            clone=copy.deepcopy(chain)
            event=chain_bridge.record_e(clone,session.arm,session.seed,slot,score)
            value={"head":head["canonical_head"],"evidence":score["evidence"],"event":event,
                   "original_results":[r["facts"]["raw_result"] for r in rows]}
            put_json(phase.root/"READY_E_SLOT.json",value,8*1048576)
            return value
        value,_=session.host(f"e{slot}.prepare-record",slot,stage,preview)
        require(modules["chain_records"].row_digest(chain.events)==before,"unchanged original E ledger")
        require(chain_bridge.record_e(chain,session.arm,session.seed,slot,score)==value["event"],
                "actual original E record after complete costing")
        saved,_=session.host(f"e{slot}.retain-record",slot,"retention",
            lambda phase:put_json(session.root/f"E_SLOT_{slot}.json",value,8*1048576))
        result.append(saved)
    return result
