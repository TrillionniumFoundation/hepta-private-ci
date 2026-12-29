"""Finite once-study reporting and a preregistered eleven-block direction."""
from fractions import Fraction
import hashlib
import math
import os
from pathlib import Path
import numpy as np
import modal_proposals as proposals
from natural400_common import owned
from science_common import raw_pin

def directions_from_bars(bars,owner,control,*,retain):
    p=bars["parameters"]
    gradients={"T_weight":p["text_weight"],"T_bias":p["text_bias"],
        "I_weight":p["numeric_weights"][0],"I_bias":p["numeric_biases"][0],
        "A_weight":p["numeric_weights"][1],"A_bias":p["numeric_biases"][1],
        "V_weight":p["numeric_weights"][2],"V_bias":p["numeric_biases"][2],
        "modal_drive":p["drive_raw"],"critic_weight":p["critic_weight"],"critic_bias":p["critic_bias"]}
    current=proposals.arrays(owner,control)
    directions={}; summaries=[]
    for name in proposals.NAMES:
        gradient=gradients[name]
        if (type(gradient) is not np.ndarray or gradient.dtype.str!="<f8"
            or gradient.shape!=current[name].shape or not np.isfinite(gradient).all()):
            raise ValueError("Complete real eleven-block gradient")
        maximum=float(np.max(np.abs(gradient)))
        direction=owned(gradient/maximum if maximum else np.zeros_like(gradient))
        directions[name]=direction
        summaries.append({"name":name,"words":int(gradient.size),"gradient_linf":maximum,
            "gradient_l2":float(np.linalg.norm(gradient)),"direction_linf":float(np.max(np.abs(direction))),
            "unprojected_directional_derivative":float(np.sum(gradient*direction)),
            "zero_gradient_zero_direction":maximum==0.0})
    derivative=sum(v["unprojected_directional_derivative"] for v in summaries)
    result={"gradients":gradients,"directions":directions,"blocks":summaries,
        "joint_unprojected_directional_derivative":derivative,
        "normalization":"each g / max(abs(g)), or exact zero if g is zero",
        "step":1.0/16.0,"not_a_line_search":True,"old_23_parameter_updates":0}
    retain("supervised_once.complete_eleven_block_direction",result)
    if derivative<=0.0:raise ValueError("The fixed proposed update has no nonzero ascent direction")
    return directions,{k:v for k,v in result.items() if k not in ("gradients","directions")}

def compact_endpoint(value):
    result=value["global"]
    rows=[]
    for row,scores,objective in zip(value["rows"],value["scores"],value["objectives"]):
        bundle=[]
        for key,score in scores["scores"].items():
            bundle.append({"key":list(key),"joint_exact":str(score["joint"]),
                "joint":float(score["joint"]),
                "per_modality_exact":[str(q) for q in score["per_modality"]],
                "per_modality":[float(q) for q in score["per_modality"]]})
        rows.append({"row_identity":row["identity"],"packet_identity":row["packet"].identity,
            "routing_policy":row["policy_return"]["policy"].tolist(),
            "recursive_NDU":objective["recursive_ndu"],
            "external_CE":objective["machine_raw_log_external_ce"],
            "static_values":list(objective["static_values"]),
            "action_values":objective["action_values"].tolist(),
            "hard_bundles":bundle,"whole_box_checks_passed":[x["passed"] for x in objective["whole_box_checks"]]})
    return {"recursive_NDU":result["recursive_NDU"],"external_CE":result["external_CE"],
        "constant_static_values":[v["value"] for v in result["static_comparators"]],
        "best_static_development_diagnostic":result["best_static_development_diagnostic"],
        "NDU_minus_best_static":result["NDU_minus_best_static"],
        "CE_minus_best_static":result["CE_minus_best_static"],"rows":rows,
        "hard_SSE_numeric_and_actual_edit_distance_text":True,
        "strongest_static_is_posthoc_development_diagnostic_not_router":True,
        "generation_identity":value["generation_close"]["identity"],
        "target_law_identity":value["release"]["returned"]["target_law_identity"]}

def payload_comparison(before,after):
    changes=[];count=0
    for i,(old,new) in enumerate(zip(before["rows"],after["rows"])):
        if old["packet"].identity!=new["packet"].identity:raise ValueError("Same public packet")
        for key,old_item in old["emitted"].items():
            new_item=new["emitted"][key]
            for m,(a,b) in enumerate(zip(old_item["emitted"]["payloads"],new_item["emitted"]["payloads"])):
                count+=1
                if key==("static",0) and a!=b:raise ValueError("Frozen original no-new-block output changed")
                changes.append({"row":i,"key":list(key),"mode":m,"changed":a!=b,
                    "before_bytes":len(a),"after_bytes":len(b),
                    "before_sha256":hashlib.sha256(a).hexdigest(),
                    "after_sha256":hashlib.sha256(b).hexdigest()})
    if count!=192:raise ValueError("Complete corresponding hard payload pairs")
    return {"pairs":changes,"changed_payloads":sum(int(c["changed"]) for c in changes),
        "total_pairs":count,"all_eight_static0_payloads_unchanged":True,
        "new_hard_payloads_across_both_endpoints":384}

def save_new11(root,label,owner,control):
    arrays=proposals.arrays(owner,control)
    path=Path(root)/(label+".npz")
    with path.open("xb") as f:
        np.savez(f,**arrays);f.flush();os.fsync(f.fileno())
    raw,pin=raw_pin(path,2<<20)
    with np.load(path,allow_pickle=False) as saved:
        if set(saved.files)!=set(proposals.NAMES):raise ValueError("Complete saved eleven blocks")
        for name,value in arrays.items():
            read=saved[name]
            if read.dtype.str!=value.dtype.str or read.shape!=value.shape or read.tobytes()!=value.tobytes():
                raise ValueError("Every checkpoint raw word readback")
    return {"file":path.name,**pin,"actuator_identity":owner.identity,"critic_identity":control.identity,
        "blocks":{name:{"shape":list(v.shape),"dtype":v.dtype.str,"bytes":v.nbytes,
            "sha256":hashlib.sha256(v.tobytes()).hexdigest()} for name,v in arrays.items()},
        "original_23_blocks_and_kernel_unchanged_external_dependency":True,
        "all_eleven_arrays_read_back":True}
