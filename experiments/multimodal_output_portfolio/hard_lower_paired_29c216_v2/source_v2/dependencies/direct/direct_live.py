"""Independent fixed-static15 objective and its eight-output-block reverse."""
from fractions import Fraction
import math
import numpy as np
import modal_execution as execution
import modal_actuators as actuator
import modal_finite_objective as objective
import natural400_objective_adaptive_actor_native as ce
from natural400_common import owned,checked

ACTIVE=("T_weight","T_bias","I_weight","I_bias","A_weight","A_bias","V_weight","V_bias")

def call(retain,label,fn,*args,**kwargs):
    retain(label+".request",{"args":args,"kwargs":kwargs})
    try:value=fn(*args,**kwargs)
    except BaseException as error:
        retain(label+".failure",{"type":type(error).__name__,"message":str(error)})
        raise
    retain(label+".return",value)
    return value

def validate_common(base,owner,row):
    root,common,packet=row["root"],row["common_static"],row["packet"]
    execution.validate(base,owner,packet,root)
    if (root.kind!="root" or common["root"] is not root or type(common["steps"]) is not tuple
        or len(common["steps"])!=4 or common["frame"] is not common["steps"][-1]):
        raise ValueError("Exact common root and four actual static actuator steps")
    previous=root
    for m,frame in enumerate(common["steps"]):
        execution.validate(base,owner,packet,frame)
        if (frame.kind!="direct" or frame.action!=m+1 or frame.composed_tape is not root.composed_tape
            or frame.input_tape.identity!=root.input_tape.identity
            or frame.initial_tape.identity!=root.initial_tape.identity
            or frame.actuator_tape["previous"].identity!=previous.output.identity):
            raise ValueError("Actual frozen-root previous-output chain")
        for a,b in zip(frame.state.arrays(),root.state.arrays()):
            if a.tobytes()!=b.tobytes():raise ValueError("Static state must equal this root")
        previous=frame
    frame=row["frames"][("static",15)]
    execution.validate(base,owner,packet,frame)
    if (frame.kind!="static_subset" or frame.action!=15
        or frame.output.identity!=common["frame"].output.identity
        or frame.composed_tape is not root.composed_tape):
        raise ValueError("Actual static15 equals the four-step common output")
    return frame

def forward(base,owner,rows,fees,terminal,*,retain,label):
    if (type(rows) is not tuple or len(rows)!=2 or type(fees) is not tuple or len(fees)!=2
        or rows[0]["packet"].identity==rows[1]["packet"].identity):
        raise ValueError("Two distinct fixed Direct rows")
    for key in ("resource_policy_sha256","old_fee_record_sha256"):
        if fees[0][key]!=fees[1][key]:raise ValueError("One unchanged fixed normative price")
    fee_ids=tuple(objective.fee_identity(f) for f in fees)
    terminals=[];nets=[];outputs=[]
    for i,(row,fee) in enumerate(zip(rows,fees)):
        frame=validate_common(base,owner,row)
        result=call(retain,label+".row%d.terminal"%i,terminal.provider,i,("static",15),frame)
        if (result["kind"]!="declared_smooth_terminal" or result["hard_gradient"] is not False
            or type(result["value"]) is not Fraction
            or result["output_identity"]!=frame.output.identity
            or result["terminal_definition_identity"]!=terminal.identity):
            raise ValueError("Exact fixed supervised terminal and actual output")
        for a,b in zip(result["output_gradient"],frame.output.rows):
            checked(a,b.shape,"Direct terminal gradient")
        terminals.append(result);nets.append(float(result["value"]-fee["static_total"][15]))
        outputs.append(frame.output.identity)
    net_values=owned(np.asarray(nets,dtype="<f8"))
    value,posterior=call(retain,label+".context_CE",ce._context,net_values)
    checked(posterior,(2,),"Direct context posterior")
    if not math.isfinite(value) or np.any(posterior<=0):
        raise ValueError("Finite ordinary CE and positive context seeds")
    returned={"schema":"ndu.mm4.Direct-fixed-static15-forward.v1","label":label,"value":float(value),
        "net_values":net_values,"context_posterior":owned(posterior),
        "row_identities":tuple(row["identity"] for row in rows),"output_identities":tuple(outputs),
        "fee_identities":fee_ids,"static_mask":15,"critic_or_paid_fees":False,
        "terminal_definition_identity":terminal.identity,"new_native_calls":0}
    retain(label+".complete_direct_static_forward",returned)
    return {"base":base,"owner":owner,"rows":rows,"terminals":tuple(terminals),
        "returned":returned,"reversed":False}

def pullback(tape,control,*,retain):
    if tape["reversed"]:raise ValueError("One reverse per actual Direct forward")
    tape["reversed"]=True
    base,owner=tape["base"],tape["owner"]
    if control.actuator_identity!=owner.identity:raise ValueError("Saved control binding; no critic forward")
    p={"text_weight":np.zeros_like(owner.text_owner.weight),"text_bias":np.zeros_like(owner.text_owner.bias),
       "numeric_weights":[np.zeros_like(v) for v in owner.weights],
       "numeric_biases":[np.zeros_like(v) for v in owner.biases],
       "drive_raw":np.zeros_like(owner.drive_raw),"critic_weight":np.zeros_like(control.weight),
       "critic_bias":np.zeros_like(control.bias)}
    rows=[]
    for i,row in enumerate(tape["rows"]):
        validate_common(base,owner,row)
        seed=float(tape["returned"]["context_posterior"][i])
        carried=tuple(owned(seed*b) for b in tape["terminals"][i]["output_gradient"])
        for m in reversed(range(4)):
            frame=row["common_static"]["steps"][m]
            local=call(retain,"Direct.row%d.common%d.reverse"%(i,m),actuator.pullback_continuous,
                base,row["packet"],row["root"].composed_tape,frame.actuator_tape,carried,
                apply_readout=False)
            p["text_weight"]+=local["text_weight"];p["text_bias"]+=local["text_bias"]
            for k in range(3):
                p["numeric_weights"][k]+=local["numeric_weights"][k]
                p["numeric_biases"][k]+=local["numeric_biases"][k]
            carried=local["previous_outputs"]
        rows.append({"row":i,"seed":seed,"remaining_frozen_base_output_bar":carried,
            "actuator_reverse_calls":4,"old_head_feature_bars_retained_but_not_updated":True})
    for name in ("text_weight","text_bias","drive_raw","critic_weight","critic_bias"):
        p[name]=owned(p[name])
    for name in ("numeric_weights","numeric_biases"):p[name]=tuple(owned(v) for v in p[name])
    returned={"schema":"ndu.mm4.Direct-static15-eight-block-pullback.v1","parameters":p,
        "rows":tuple(rows),"terminal_definition_identity":tape["returned"]["terminal_definition_identity"],
        "context_posterior":tape["returned"]["context_posterior"],
        "selected_eight_output_blocks":ACTIVE,"structural_zero_blocks":("modal_drive","critic_weight","critic_bias"),
        "old_23_blocks_and_kernel_frozen":True,"native_calls":0,
        "actuator_reverse_calls":8,"joint_dynamic_bars_used":False,"hard_quality_gradient":False}
    retain("Direct.complete_static15_pullback",returned)
    return returned
