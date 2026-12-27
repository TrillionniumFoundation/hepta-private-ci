"""One fixed grouped parameter FD matrix and exact Direct hard reports."""
import hashlib
import math
import numpy as np
import modal_actuators as actuator
import modal_execution as execution
import modal_finite_table as table
import modal_proposals as proposals
import mm4_direct as direct
import text_block as text
from modal_recording import Recorder
from natural400_common import owned
from science_common import save
import direct_live

STEPS=(2.0**-12,2.0**-13)
ABS_TOL,REL_TOL,NONZERO=5e-9,2e-4,1e-11

def gradient_map(bars):
    p=bars["parameters"]
    return dict(zip(direct_live.ACTIVE,(p["text_weight"],p["text_bias"],
        p["numeric_weights"][0],p["numeric_biases"][0],
        p["numeric_weights"][1],p["numeric_biases"][1],
        p["numeric_weights"][2],p["numeric_biases"][2])))

def directions(owner,control):
    values=proposals.arrays(owner,control);answer={}
    for i,name in enumerate(direct_live.ACTIVE):
        a=1.0+.5*np.sin(np.arange(values[name].size,dtype="<f8")+i+1).reshape(values[name].shape)
        answer[name]=owned(a/np.linalg.norm(a))
    return answer

def perturbed_owner(base,owner,control,direction,delta):
    current=proposals.arrays(owner,control)
    new={name:owned(current[name]+delta*direction[name]) for name in direct_live.ACTIVE}
    t=text.make_owner(base,new["T_weight"],new["T_bias"],
        beta=owner.beta,source_manifest_sha256=owner.source_manifest_sha256)
    return actuator.make_owner(base,t,tuple(new[m+"_weight"] for m in ("I","A","V")),
        tuple(new[m+"_bias"] for m in ("I","A","V")),owner.drive_raw,
        beta=owner.beta,source_manifest_sha256=owner.source_manifest_sha256)

def frozen_controls(owner,control):
    return {"modal_drive":owner.drive_raw.tobytes(),"critic_weight":control.weight.tobytes(),
            "critic_bias":control.bias.tobytes()}

def require_frozen_controls(owner,control,words):
    if frozen_controls(owner,control)!=words:
        raise ValueError("Direct cannot update the inactive drive or critic blocks")

def qualify(base,owner,control,public,fees,terminal,bars,*,store,output):
    direction=directions(owner,control)
    gradients=gradient_map(bars)
    analytic=sum(float(np.sum(gradients[n]*direction[n])) for n in direct_live.ACTIVE)
    store.snapshot("Direct.fixed_FD_direction",{"direction":direction,"gradients":gradients,
        "analytic":analytic,"steps":STEPS,"selected_blocks":direct_live.ACTIVE},compare=True)
    if not math.isfinite(analytic) or abs(analytic)<=NONZERO:
        raise ValueError("Nonzero complete Direct eight-block direction")
    counts=tuple(len(actuator.selected_positions(p,0,0)) for p in public["packets"])
    expected=direct.expected_work(counts)
    for name in ("serialize","decode","visible_check","compose"):expected[name]=0
    checks=[];points=[]
    for index,h in enumerate(STEPS):
        values=[]
        for sign in (1,-1):
            label="Direct_FD_h%d_%s"%(index,"plus" if sign==1 else "minus")
            changed=perturbed_owner(base,owner,control,direction,sign*h)
            rec=Recorder(expected,store.retain,max_calls=64)
            store.snapshot(label+".actual_owner",{"owner":changed,"old_owner":owner,
                "direction":direction,"h":h,"sign":sign,"base_identity":base.identity},compare=True)
            rows=[]
            for i,(embedding,packet) in enumerate(zip(public["embeddings"],public["packets"])):
                root=execution.prepare_root(base,changed,embedding,packet,recorder=rec)
                common=execution.common_static(base,changed,packet,root,recorder=rec)
                statics=execution.static_subsets(base,changed,packet,common,recorder=rec)
                identity=table._digest({"profile":"ndu.Direct.continuous-FD-row.v1",
                    "point":label,"row":i,"packet":packet.identity,"owner":changed.identity,
                    "root":root.identity,"static15":statics[15].identity})
                rows.append({"packet":packet,"root":root,"common_static":common,
                             "frames":{("static",15):statics[15]},"identity":identity})
            if (rec.failed or rec.returned_work!=expected or rec.reserved!=expected
                or len(rec.rows)!=28 or not all(r["return_retained"] for r in rec.rows)):
                raise ValueError("Exact 28-call continuous Direct point matrix")
            tape=direct_live.forward(base,changed,tuple(rows),fees,terminal,retain=store.snapshot,label=label)
            point={"label":label,"h":h,"sign":sign,"value":tape["returned"]["value"],
                "owner_identity":changed.identity,"row_identities":[r["identity"] for r in rows],
                "terminal_definition_identity":terminal.identity,"named_calls":28,
                "actual_work":rec.returned_work,"new_native_hard_payloads":0}
            store.snapshot(label+".complete_point",{"point":point,"ledger":rec.record()})
            save(output/(label+".json"),point)
            points.append(point);values.append(point["value"])
        fd=(values[0]-values[1])/(2*h)
        error=abs(fd-analytic);tolerance=ABS_TOL+REL_TOL*max(abs(fd),abs(analytic))
        check={"h":h,"plus":values[0],"minus":values[1],"analytic":analytic,"finite_difference":fd,
            "absolute_error":error,"tolerance":tolerance,"passed":bool(error<=tolerance)}
        checks.append(check);store.snapshot("Direct.FD_check",check)
    result={"schema":"ndu.Direct.actual-eight-block-FD-qualification.v1",
        "passed":all(c["passed"] for c in checks),"checks":checks,"points":points,
        "full_group_directions":1,"step_sizes":2,"new_continuous_static_model_graphs":4,
        "terminal_evaluate_calls":8,"hard_payloads":0,"native_calls":0,
        "new_independent_static_reverse_checked":True,"not_a_terminal_only_FD":True}
    save(output/"DIRECT_FD_RESULT.json",result)
    if not result["passed"]:raise ValueError("Independent Direct actual parameter FD failed")
    return result

def compact_hard(value):
    static=value["static_comparators"]
    best=max(range(16),key=lambda k:(static[k]["value"],-k))
    return {"constant_static_values":[x["value"] for x in static],
        "fixed_static15_value":static[15]["value"],"best_static_development_diagnostic":best,
        "best_static_value":static[best]["value"],"best_static_not_used_as_training_objective":True,
        "generation_identity":value["generation_close"]["identity"],
        "fee_identities":list(value["fee_identities"]),
        "target_law_identity":value["target_cache_return"]["target_law_identity"],
        "rows":[{"row_identity":r["row_identity"],"bundles":[{"key":list(k),
            "joint":float(v["joint"]),"joint_exact":str(v["joint"]),
            "per_modality":[float(q) for q in v["per_modality"]],
            "per_modality_exact":[str(q) for q in v["per_modality"]]}
            for k,v in r["scores"].items()]} for r in value["scores"]]}
def payload_comparison(before,after):
    pairs=[]
    for i,(a,b) in enumerate(zip(before["rows"],after["rows"])):
        if a["packet"].identity!=b["packet"].identity:raise ValueError("Same Direct public packet")
        for key,item in a["emitted"].items():
            for mode,(x,y) in enumerate(zip(item["emitted"]["payloads"],b["emitted"][key]["emitted"]["payloads"])):
                if key==("static",0) and x!=y:raise ValueError("Frozen base static0 payload changed")
                pairs.append({"row":i,"key":list(key),"mode":mode,"changed":x!=y,
                    "before_bytes":len(x),"after_bytes":len(y),
                    "before_sha256":hashlib.sha256(x).hexdigest(),"after_sha256":hashlib.sha256(y).hexdigest()})
    if len(pairs)!=128:raise ValueError("Complete 128 corresponding Direct payload pairs")
    return {"pairs":pairs,"changed_payloads":sum(int(p["changed"]) for p in pairs),
        "total_pairs":128,"all_eight_static0_payloads_unchanged":True,"new_hard_payloads_total":256}
