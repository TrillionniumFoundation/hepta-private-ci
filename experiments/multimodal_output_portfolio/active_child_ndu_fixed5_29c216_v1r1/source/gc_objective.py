"""Actual generated child -> terminal -> native C0 -> action/context CE."""
import weakref
import numpy as np
import modal_native_adapter as native
import modal_finite_objective as old_objective
import natural400_objective_adaptive_actor_native as old_ce
import qvi_batch as q
from native_c0_client import fword
from natural400_common import owned
import gc_contract as C
import gc_forward as forward
import gc_terminal
import gc_cells as cells

_ISSUED=weakref.WeakKeyDictionary()
def _semantic_identity(tape):
    value={"rows":tuple(r["identity"] for r in tape.rows),"definitions":tape.definitions,
        "provider_source":tape.provider_source,"base":tape.base.identity,
        "owner":tape.owner.identity,"control":tape.control.identity,
        "native_binding":tape.adapter.native_binding,
        "terminals":tuple(tuple(r[k] for k in C.KEYS) for r in tape.terminals),
        "native_returns":tuple(tuple(old_ce._step_record(s) for s in row) for row in tape.native_steps),
        "columns":tape.columns,"retained_live":tape.retained_live}
    return C.value_identity("actual-scalar-graph",value)

class GraphTape:
    def __init__(self,base,owner,control,rows,adapter,terminals,native_steps,columns,definitions,provider_source,retained_live):
        self.base,self.owner,self.control=base,owner,control
        self.rows,self.adapter,self.terminals=rows,adapter,terminals
        self.native_steps,self.columns=native_steps,columns
        self.definitions,self.provider_source=definitions,provider_source
        self.retained_live=retained_live;self.consumed=False
        self.identity=_semantic_identity(self)
        _ISSUED[self]=(id(base),id(owner),id(control),id(adapter),tuple(id(r) for r in rows),self.identity)

def validate(tape,*,live):
    if type(tape) is not GraphTape or tape not in _ISSUED:
        raise ValueError("Only this actual new forward issues a graph tape")
    expected=(id(tape.base),id(tape.owner),id(tape.control),id(tape.adapter),
              tuple(id(r) for r in tape.rows),_semantic_identity(tape))
    if _ISSUED[tape]!=expected or (live and (tape.consumed or not tape.retained_live)):
        raise ValueError("Graph identity/once-only live context changed")
    native.admit(tape.adapter,q,live=True)
    for row in tape.rows:forward.validate_row(row)
    return tape

def _native_forward(adapter,row,m,values,retain):
    minus,plus=(row["branches"][("paid",m,s)] for s in (-1,1))
    a,b=minus["physics"]["signal"],plus["physics"]["signal"]
    C.same(a.probability_plus,b.probability_plus,"One actual event law in the two physical branches")
    C.same(minus["physics"]["actor"][0],plus["physics"]["actor"][0],"Same event observation")
    if a.owner.source_id!=b.owner.source_id:raise ValueError("Same actual innovation owner")
    p=float(a.probability_plus[0]);fees=row["fees"];root=row["root"]
    binding={"tree_identity":row["identity"],"owner_identity":root.base_identity,
        "input_identity":root.input_tape.identity,"node_identity":row["nodes"][("stop",)]["identity"],
        "kernel_source_id":a.owner.source_id,"path":(),"action":m+1,
        "probability_words":(fword(p),),"actuator_owner_identity":row["owner"].identity,
        "critic_owner_identity":row["control"].identity,
        "resource_policy_identity":old_objective.fee_identity(fees),
        "modal_output_root_identity":row["common"]["frame"].output.identity}
    children=tuple(float(values[("paid",m,s)]["values"][0]-fees["terminal"][m]) for s in (-1,1))
    label="gc.native."+str(m)
    C.keep(retain,label+".request",{"actual_row":row["identity"],
        "children":children,"child_node_identities":tuple(row["nodes"][("paid",m,s)]["identity"] for s in (-1,1)),
        "child_terminal_values":tuple(values[("paid",m,s)]["values"][0] for s in (-1,1)),
        "terminal_fee":fees["terminal"][m],"current_fee":fees["current"][m],
        "conditioning":binding,"state_words_identity":C.value_identity("native-parent-state",
             tuple(getattr(row["parent"]["state"],k) for k in C.STATE_NAMES))})
    try:
        step=adapter.forward(root.state,(children,),(p,),
            bounds=adapter.driver.ContinuationBox(-.35,1.),
            current_fees=(float(fees["current"][m]),),conditioning=binding)
    except BaseException as exc:
        C.failure(retain,label+".failure",exc,{"row_identity":row["identity"],"mode":m})
        raise
    C.keep(retain,label+".return",old_ce._step_record(step))
    return step,p

def evaluate(base,owner,control,rows,adapter,provider,*,definitions,provider_source,retain,keep_live):
    if (type(rows) is not tuple or len(rows)!=2 or rows[0]["packet"].identity==rows[1]["packet"].identity
        or type(keep_live) is not bool):
        raise ValueError("Exactly two distinct fixed development inputs")
    native.admit(adapter,q,live=True)
    for row in rows:
        forward.validate_row(row)
        if row["owner"] is not owner or row["control"] is not control or row["base"] is not base or row["retained_live"]!=keep_live:
            raise ValueError("Same actual source/owner and lifetime for the entire graph")
    for key in ("resource_policy_sha256","old_fee_record_sha256"):
        if rows[0]["fees"][key]!=rows[1]["fees"][key]:
            raise ValueError("Same original price rule across contexts")
    terminal_rows=[];steps=[];row_columns=[[] for _ in C.COLUMNS]
    for i,row in enumerate(rows):
        terminal=gc_terminal.evaluate(i,row,provider,definitions,provider_source,retain)
        forward.validate_row(row)
        terminal_rows.append(terminal)
        fs=row["fees"];jvalues=[float(terminal[("stop",)]["values"][0]-fs["static_total"][15])]
        local_steps=[];event_logs=[]
        for m in range(4):
            step,p=_native_forward(adapter,row,m,terminal,retain)
            local_steps.append(step);jvalues.append(float(step.values[0])-float(fs["dynamic_root"]))
            logs=C.call(retain,"gc.event_log_words."+str(i)+"."+str(m),np.log,
                         owned(np.asarray([1.0-p,p],dtype="<f8")))
            event_logs.append({"logs":owned(logs),"probability_plus":p})
        steps.append(tuple(local_steps))
        jc=cells.evaluate(row["policy"]["log_policy"],owned(np.asarray(jvalues,dtype="<f8")),
                           normalized=False,retain=retain,label="gc.J.action."+str(i))
        jlocal={"action":jc,"value":jc["value"]-float(fs["critic"]),
                "events":(),"fees":fs,"column":"J","row_identity":row["identity"]}
        C.keep(retain,"gc.J.row",jlocal);row_columns[0].append(jlocal)
        for c in range(1,5):
            hv=[float(terminal[("stop",)]["values"][c])];events=[]
            for m,event in enumerate(event_logs):
                v=owned(np.asarray([float(terminal[("paid",m,s)]["values"][c]) for s in (-1,1)],dtype="<f8"))
                e=cells.evaluate(event["logs"],v,normalized=True,retain=retain,
                    label="gc."+C.COLUMNS[c]+".event."+str(i)+"."+str(m))
                events.append({"cell":e,"probability_plus":event["probability_plus"]});hv.append(e["value"])
            cell=cells.evaluate(row["policy"]["log_policy"],owned(np.asarray(hv,dtype="<f8")),
                normalized=True,retain=retain,label="gc."+C.COLUMNS[c]+".action."+str(i))
            local={"action":cell,"events":tuple(events),"value":cell["value"],
                   "column":C.COLUMNS[c],"row_identity":row["identity"],
                   "kind":"new_normalized_path_quality_CE_no_cash_inside_H"}
            C.keep(retain,"gc."+C.COLUMNS[c]+".row",local);row_columns[c].append(local)
    if terminal_rows[0][("stop",)]["kinds"]!=terminal_rows[1][("stop",)]["kinds"]:
        raise ValueError("One terminal definition in both contexts")
    context_logs=C.call(retain,"gc.context_log_words",lambda:owned(np.full(2,-np.log(2),dtype="<f8")))
    columns=[]
    for c,name in enumerate(C.COLUMNS):
        cell=cells.evaluate(context_logs,owned(np.asarray([r["value"] for r in row_columns[c]],dtype="<f8")),
            normalized=(c!=0),retain=retain,label="gc."+name+".context")
        value={"name":name,"rows":tuple(row_columns[c]),"context":cell,"value":cell["value"],
            "meaning":"raw_recursive_NDU_with_original_fee_positions" if c==0 else "normalized_path_modal_proposal_quality",
            "terminal_kind":terminal_rows[0][("stop",)]["kinds"][c],
            "eta_fixed":4.0,"state_dependent_fixed_psi":c==0,
            "hard_codec_derivative":False}
        C.keep(retain,"gc."+name+".complete_scalar_forward",value);columns.append(value)
    tape=GraphTape(base,owner,control,rows,adapter,tuple(terminal_rows),tuple(steps),
                   tuple(columns),definitions,provider_source,keep_live)
    C.keep(retain,"gc.complete_scalar_graph_index",{
        "identity":tape.identity,"row_identities":tuple(r["identity"] for r in rows),"definitions":definitions,
        "provider_source_sha256":provider_source,"native_binding":adapter.native_binding,
        "values":tuple(c["value"] for c in columns),"LINEARIZE":8,"VJP":0,
        "active_child_tapes_used_by_C0":16,"same_generated_graph_for_J_and_H":True,
        "context_logs":context_logs,"live_reverse_reserved":keep_live})
    return validate(tape,live=keep_live)

def finish(tape,*,primary=None):
    # Used after a complete reverse, or to discard a forward-only endpoint.
    if type(tape) is not GraphTape or (tape not in _ISSUED and not tape.consumed):
        raise ValueError("Actual issued graph")
    tape.consumed=True
    _ISSUED.pop(tape,None)
    failed=[]
    for row in tape.rows:
        for br in row["branches"].values():
            try:br["primitive"].release()
            except BaseException as exc:
                failed.append(exc)
                if primary is not None:primary.add_note("Active context release failed: "+repr(exc))
    if failed and primary is None:raise failed[0]

