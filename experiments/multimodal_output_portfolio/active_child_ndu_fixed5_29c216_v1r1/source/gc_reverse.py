"""Complete five-column reverse on the same physical/active/native graph."""
import numpy as np
import qvi_batch as q
import h2_raw
import learned_mass_readout as readout
import natural400_input as input_layer
import initial_walsh_field as initial
import modal_proposals as proposals
import visible_modal_critic as critic
import natural400_adaptive_actor_core as core
import modal_native_adapter as native
import mm4_live_reverse as legacy
from natural400_common import owned,stable_tanh_derivative
import gc_contract as C
import gc_cells as cells
import gc_forward
import gc_objective
import gc_active_reverse

def _parameters(owner,control):
    values=proposals.arrays(owner,control)
    if tuple(values)!=proposals.NAMES or sum(v.size for v in values.values())!=C.NEW_WORDS:
        raise ValueError("Exact original eight generator, drive20, critic115 layout")
    return {k:np.zeros_like(v) for k,v in values.items()}

def _generator_add(dst,local):
    dst["T_weight"]+=local["text_weight"];dst["T_bias"]+=local["text_bias"]
    for m,label in enumerate(("I","A","V")):
        dst[label+"_weight"]+=local["numeric_weights"][m]
        dst[label+"_bias"]+=local["numeric_biases"][m]

def _flat_state(v):
    return legacy._flat_state(v)

def _native_reverse(adapter,step,seed,retain,label):
    return legacy._native_reverse(adapter,step,float(seed),C.sink(retain),label)

def _row_scalar(tape,i,c,retain):
    row=tape.rows[i];name=C.COLUMNS[c];column=tape.columns[c]
    context_pb=C.call(retain,"gc."+name+".context_vjp",cells.pullback,column["context"])
    row_seed=float(context_pb["value"][i])
    action=column["rows"][i]["action"]
    ap=C.call(retain,"gc."+name+".action_vjp",cells.pullback,action,seed=row_seed)
    ab=ap["value"];leaf=np.zeros(9,dtype="<f8");leaf[0]=ab[0]
    state=C.zeros_state();pbar=np.zeros(4,dtype="<f8");coeff=[];fee_current=[];fee_terminal=[]
    if c==0:
        for m,step in enumerate(tape.native_steps[i]):
            pb=_native_reverse(tape.adapter,step,ab[m+1],retain,"gc.C0_vjp."+str(i)+"."+str(m))
            leaf[1+2*m:3+2*m]=pb.children[0];pbar[m]=pb.probability_plus[0]
            C.add_state(state,_flat_state(pb.full_state))
            coeff.append(tuple(float(ab[m+1]*x) for x in step.steps[0].coefficient_derivatives))
            fee_current.append(float(pb.current_fee[0]));fee_terminal.append(-float(sum(pb.children[0])))
    else:
        for m,event in enumerate(column["rows"][i]["events"]):
            pb=C.call(retain,"gc."+name+".event_vjp."+str(m),cells.pullback,event["cell"],seed=float(ab[m+1]))
            leaf[1+2*m:3+2*m]=pb["value"]
            p=event["probability_plus"]
            pbar[m]=-pb["log_mass"][0]/(1.0-p)+pb["log_mass"][1]/p
    cp=C.call(retain,"gc."+name+".critic_vjp",critic.pullback_log_policy,
              row["critic"],row["policy"],ap["log_mass"])
    feature=np.array(cp["readout_features"],copy=True)
    encoded=np.zeros_like(row["root"].encoded);clock=[]
    for m in range(4):
        sig=row["branches"][("paid",m,-1)]["physics"]["signal"]
        ep=C.call(retain,"gc."+name+".kernel_vjp."+str(m),sig.owner.pullback,
                  sig,owned(np.asarray([pbar[m]],dtype="<f8")))
        feature[:,:8]+=ep[:,:8];encoded+=ep[:,8:13];clock.append(owned(ep[:,13:]))
    params=_parameters(tape.owner,tape.control)
    params["critic_weight"]+=cp["weight"];params["critic_bias"]+=cp["bias"]
    stop=C.scaled(tape.terminals[i][("stop",)]["derivatives"][c],float(leaf[0]))
    C.add_state(state,stop["state"])
    fee_bars={"static15":-float(ab[0]) if c==0 else 0.0,
        "terminal":tuple(fee_terminal),"current":tuple(fee_current),
        "dynamic_root":-float(ab[1:].sum()) if c==0 else 0.0,
        "critic":-row_seed if c==0 else 0.0,
        "same_active_cash_P_is_already_inside_terminal_not_added_again":True,
        "prices_fixed_no_fee_parameter_update":True}
    result={"column":name,"row_seed":row_seed,"leaf_weights":owned(leaf),
        "policy_log_bar":ap["log_mass"],"parameters":params,
        "feature":feature,"encoded":encoded,"state":state,
        "raw":[np.array(x,copy=True) for x in stop["raw"]],
        "output":[np.array(x,copy=True) for x in stop["output"]],
        "gain":np.zeros(4,dtype="<f8"),"duration":0.0,
        "missing_critic":cp["missing_descriptor"],"budget_ambient":cp["budget_features"],
        "clock_ambient":tuple(clock),"fee_bars":fee_bars,
        "coefficient_bars_diagnostic":tuple(coeff),"psi_already_in_native_full_state":c==0}
    C.keep(retain,"gc."+name+".row_scalar_adjoint",{
        k:v for k,v in result.items() if k not in ("parameters","raw","output")})
    return result

def physics_pullback(base,owner,branch,state_bar,retain,label):
    p=branch["physics"]
    terminal=q.State(*(state_bar[k] for k in C.STATE_NAMES))
    body,inputs,previous=C.call(retain,label+".actual_trace",q.pullback,p["trace"],
                                np.zeros((17,1,8),dtype="<f8"),terminal=terminal)
    held=owned(inputs.sum(axis=0))
    drive=np.zeros_like(owner.drive_raw);m=p["mode"]
    # sign is additive INSIDE raw+sign*DELTA. The derivative w.r.t. drive_raw is +1.
    drive[m]=held[0]*core.OFFSET*stable_tanh_derivative(p["driven"]["raw"])
    value={"body_fixed_diagnostic":body,"drive_raw":owned(drive),"encoded":held,
        "parent_state":{k:owned(a) for k,a in zip(C.STATE_NAMES,previous.arrays())},
        "source_trace_identity":core.trace_id(p["trace"]),"parent_identity":p["parent_identity"]}
    C.keep(retain,label+".complete",value)
    return value

def common_pullback(tape,row,acc,retain,label):
    root,common=row["root"],row["common"]
    feature=np.array(acc["feature"],copy=True)
    head_raw=[np.array(v,copy=True) for v in acc["raw"]]
    head_output=[np.array(v,copy=True) for v in acc["output"]]
    for m,frame in enumerate(common["steps"]):
        ct=frame.actuator_tape
        indices=tuple((j,k) for j in ct["positions"] for k in range(33,127)) if m==0 else tuple(ct["positions"])
        cb=np.zeros(C.SHAPES[m],dtype="<f8")
        for j in indices:
            rr=float(row["parent"]["raws"][m][j])
            d=1.0 if m==0 else float(stable_tanh_derivative(np.asarray(rr,dtype="<f8")))
            cb[j]=float(acc["raw"][m][j])+float(acc["output"][m][j])*d
            head_raw[m][j]=0.0;head_output[m][j]=0.0
        def original(b,p,c,t,s):
            return h2_raw.candidate_raw_pullback(b,p,c,t,s,retain=retain)
        local=C.call(retain,label+".common_raw_candidate."+str(m),original,
            tape.base,row["packet"],root.composed_tape,ct,owned(cb))
        _generator_add(acc["parameters"],local);feature+=local["features"]
    # Fixed head weights still transmit both persistent RAW and OUTPUT paths.
    # No inverse tanh and no new head-parameter training is introduced.
    bars=[]
    for m in range(4):
        raw=root.composed_tape.head_tape.raws[m].reshape(C.SHAPES[m])
        v=head_raw[m]+head_output[m]*(1.0 if m==0 else stable_tanh_derivative(raw))
        bar=owned(v.reshape(1,-1));bars.append(bar)
        feature+=bar@tape.base.head_owner.weights[m]
    C.keep(retain,label+".fixed_head_raw_and_output_vjp",{
        "head_tape_identity":root.composed_tape.head_tape.identity,
        "raw_bars":tuple(bars),"total_feature_bar":owned(feature),
        "fixed_head_parameter_bars_materialized":False,"head_weights_trained":False})
    rp=C.call(retain,label+".once_root_readout",readout.pullback,
               root.composed_tape.readout_tape,owned(feature))
    C.add_state(acc["state"],rp["state"])
    ip=C.call(retain,label+".once_initial",initial.pullback,root.initial_tape,
               q.State(*(acc["state"][k] for k in C.STATE_NAMES)))
    inp=C.call(retain,label+".once_input",input_layer.pullback,root.input_tape,
                owned(acc["encoded"]+ip["encoded"]))
    return {"embedding":owned(inp["embedding"]+ip["embedding"]),
        "embedding_input_identity":root.input_tape.identity,
        "missing_ambient":owned(inp["missing"]+ip["missing"]+acc["missing_critic"]),
        "root_feature_bar":owned(feature),"root_physical_bar":{k:owned(v) for k,v in acc["state"].items()},
        "input_and_initial_parameter_returns_retained_but_not_trainable":True,
        "embedding_cut":"saved promoted 4x768 unit-F32 inputs; no encoder normalization/tower pullback",
        "foundation_encoder_parameter_gradients":None}

def consume(tape,*,retain,set_phase):
    if not callable(set_phase):
        raise TypeError("Explicit durable row-context callback")
    gc_objective.validate(tape,live=True)
    # All native handles and active contexts belong to this one transaction.
    tape.consumed=True
    primary=None
    try:
        rows=[]
        for i,row in enumerate(tape.rows):
            gc_forward.validate_row(row)
            # The source stencil belongs to this actual packet, including reverse
            # requests. The phase remains the fixed reader's center_reverse.
            set_phase("center_reverse",row["packet"].identity)
            acc=[_row_scalar(tape,i,c,retain) for c in range(5)]
            for m in range(4):
                for j,sign in enumerate((-1,1)):
                    key=("paid",m,sign);branch=row["branches"][key]
                    seeds=tuple(C.scaled(tape.terminals[i][key]["derivatives"][c],
                                         float(acc[c]["leaf_weights"][1+2*m+j])) for c in range(5))
                    values=gc_active_reverse.consume(branch["primitive"],branch["flow"],seeds,retain=retain)
                    for c,item in enumerate(values):
                        v=item["value"];a=acc[c]
                        _generator_add(a["parameters"],v["parameters"])
                        for mode in range(4):
                            a["raw"][mode]+=v["parent_raw"][mode]
                            a["output"][mode]+=v["parent_output"][mode]
                        a["gain"][m]+=v["gain"][m];a["duration"]+=v["duration"]
                        pb=physics_pullback(tape.base,tape.owner,branch,v["parent_physical"],retain,
                                           "gc."+C.COLUMNS[c]+".physics."+str(i)+"."+str(m)+"."+str(sign))
                        a["parameters"]["modal_drive"]+=pb["drive_raw"]
                        a["encoded"]+=pb["encoded"];C.add_state(a["state"],pb["parent_state"])
            outputs=[]
            for c,a in enumerate(acc):
                label="gc."+C.COLUMNS[c]+".root."+str(i)
                boundary=common_pullback(tape,row,a,retain,label)
                result={"column":C.COLUMNS[c],"row_identity":row["identity"],
                    "parameters":{k:owned(v) for k,v in a["parameters"].items()},
                    "gain_bar":owned(a["gain"]),"flow_duration_bar":a["duration"],**boundary,
                    "fee_bars":a["fee_bars"],"policy_log_bar":a["policy_log_bar"],
                    "terminal_weights":a["leaf_weights"],"clock_ambient":a["clock_ambient"],
                    "budget_ambient":a["budget_ambient"],
                    "coefficient_bars_diagnostic":a["coefficient_bars_diagnostic"],
                    "no_second_psi_addition":True}
                rr=C.keep(retain,label+".complete_return",result)
                outputs.append({"value":result,"receipt":rr})
            rows.append(tuple(outputs))
        set_phase("center_reverse")
        totals=[]
        for c,name in enumerate(C.COLUMNS):
            pars={k:owned(rows[0][c]["value"]["parameters"][k]+rows[1][c]["value"]["parameters"][k])
                  for k in proposals.NAMES}
            result={"column":name,"value":tape.columns[c]["value"],"parameters":pars,
                "gain_bar":owned(rows[0][c]["value"]["gain_bar"]+rows[1][c]["value"]["gain_bar"]),
                "flow_duration_bar":sum(r[c]["value"]["flow_duration_bar"] for r in rows),
                "embedding":tuple(r[c]["value"]["embedding"] for r in rows),
                "row_returns":tuple(r[c]["receipt"] for r in rows),
                "hard_codec_generator_gradient":False,"fixed_external_eta":4.0,
                "state_dependent_frozen_preference_map":True,"utility_head_training":False}
            rr=C.keep(retain,"gc."+name+".complete_VJP",result)
            totals.append({"value":result,"receipt":rr})
        matrix=owned(np.column_stack([np.concatenate([x["value"]["parameters"][k].reshape(-1)
                                                      for k in proposals.NAMES]) for x in totals]))
        if matrix.shape!=(C.NEW_WORDS,5):raise ValueError("Same 16255 by five layout")
        value={"columns":tuple(totals),"parameter_order":proposals.NAMES,"parameter_matrix":matrix,
            "native_VJP":8,"active_tapes_consumed_once":16,"active_column_reverses":80,
            "candidate_raw_reverse":80,"child_readout_reverse":80,
            "common_candidate_raw_reverse":40,"root_readout_reverse":10,
            "physical_reverse":80,"initial_reverse":10,"input_reverse":10,
            "uniform_real_gradient_error_bounds":None,"foundation_encoder_trained":False,
            "no_IEEE_derivative_or_hard_quality_gain_claim":True}
        C.keep(retain,"gc.complete_five_column_VJP",value)
        return value
    except BaseException as exc:
        primary=exc
        C.failure(retain,"gc.complete_reverse_failure",exc,{
            "graph_permanently_consumed":True,"completed_rows":len(locals().get("rows",())),
            "no_native_or_active_context_retry":True})
        raise
    finally:
        gc_objective.finish(tape,primary=primary)

