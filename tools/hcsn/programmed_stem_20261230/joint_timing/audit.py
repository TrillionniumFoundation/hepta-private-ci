"""Aggregate crosschecks. All three executions are derived from the same frozen source."""
from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from timing import *
from dense import ARMS

def audit():
    p=json.loads((D/"PROJECTION.json").read_bytes())
    d=json.loads((D/"DENSE.json").read_bytes())
    q=json.loads((D/"BOUNDS.json").read_bytes())
    prior=json.loads((E/"joint_intercept/DENSE.json").read_bytes())
    need(all(d["same_as_previous"].values()) and len(d["same_as_previous"])==5)
    exact_before=p["edits"]==d["edits"]
    for k in ("parent","guard","scaled"):need(p["edits"][k]==d["edits"][k])
    need(p["edits"]["guard"]==prior["edits"]["guard"])
    expected_edit=p["edits"]["anchor"]["out.weight"]["after"]
    other_edit=d["edits"]["anchor"]["out.weight"]["after"]
    need(not exact_before and expected_edit!=other_edit)
    # The first BLAS-based anchor did not satisfy the byte-identity gate.
    # Independently recomputed the entire registered anchor subset using
    # portable.py. Neither rerun replaces a non-anchor score.
    newp=json.loads((D/"PORTABLE.json").read_bytes())
    newd=json.loads((D/"PORTABLE_DENSE.json").read_bytes())
    need(newp["edits"]==newd["edits"] and newd["requests"]==d["requests"])
    need(newp["authority"]=="DENY_ALL")  # dense path checks authority in patch.init
    need(newd["tensors_parameters_registered"]==d["tensors_parameters_registered"])
    need(newp["target"]==p["prior"] and newd["weights"]==d["weights"])
    need(newd["intercept"]==d["intercept"])
    anchor={k+"_"+t for k,ts in ARMS["anchor"].items() for t in ts}
    controls={"base_nominal","base_8","table_8"}
    need(set(newp["arms"])==set(newd["arms"])==anchor|controls)
    diff={};control_agreement={}
    for branch,raw,alt in (("projection",p,newp),("dense",d,newd)):
        control_agreement[branch]={}
        for k in sorted(controls):
            a,c=raw["arms"][k],alt["arms"][k]
            r=a if branch=="projection" else a["target"]
            u=c if branch=="projection" else c["target"]
            control_agreement[branch][k]=dict(record_identical=a==c,
                result_flags_equal=all(r[k]==u[k] for k in ("errors","amplitude","continuous_005")),
                original_abs_max=r["max_abs"],repeat_abs_max=u["max_abs"])
        # Within each run the reference is its own base_nominal. Never claim
        # equal float scores merely from matching decisions.
        diff[branch]=sum(raw["arms"][k]!=alt["arms"][k] for k in anchor)
        for key in anchor:raw["arms"][key]=alt["arms"][key]
        raw["edits"]["anchor"]=alt["edits"]["anchor"]
    need(p["edits"]==d["edits"])
    need(p["table"]==d["weights"] and p["offset"]==d["intercept"])
    need(p["n"]==71680 and d["n"]==123 and p["table_refuses_outside"])
    need(q["ideal"]["anchor_uniform_error_upper"]<.1)
    scheduled={f"{mode}_{t}" for controls in ARMS.values() for mode,grid in controls.items() for t in grid}
    need(set(p["arms"])==set(d["arms"])==scheduled)
    for k in scheduled:
        a=p["arms"][k];b=d["arms"][k]
        need(a["count"]==71680 and b["target"]["count"]==1680 and b["other"]["count"]==1036)
        for r in (a,b["target"],b["other"]):
            need((r["min_signed"]>=.9 and r["max_abs"]<=1.1)==r["amplitude"])
            need((r["max_reference_shift"]<=.005)==r["continuous_005"])
        safe=b["other"]["min_signed"]>.9 and b["invalid_absmax"]<.01
        need(b["continuous_pass"]==(safe and b["target"]["continuous_005"]))
        need(b["amplitude_pass"]==(safe and b["target"]["amplitude"]))
    aggregate={}
    for mode in ("base","table","slow","spectrum"):
        idx=[mode+"_"+k for k in ("0","nominal","2","8","mixed")]
        a=[p["arms"][i] for i in idx]
        b=[d["arms"][i] for i in idx]
        aggregate[mode]=dict(full_block_all_amplitude=all(r["amplitude"] for r in a),
            sequential_all_amplitude=all(r["amplitude_pass"] for r in b),
            full_block_all_continuous=all(r["continuous_005"] for r in a),
            sequential_all_continuous=all(r["continuous_pass"] for r in b),
            block_max_shift=max(r["max_reference_shift"] for r in a),
            sequential_max_shift=max(r["target"]["max_reference_shift"] for r in b),
            other_max_shift=max(r["other"]["max_reference_shift"] for r in b),
            unused_max_shift=max(r["invalid_shift"] for r in b))
    return dict(summary=aggregate,arms=len(scheduled),previous_checks=d["same_as_previous"],
                controls=control_agreement,original_anchor_identical=exact_before,original_mismatch=[expected_edit,other_edit],
                portable_scores_different_from_initial=diff,portable_anchor=newp["edits"]["anchor"]["out.weight"]["after"],
                writes_equal=True,anchor_writes=sum(z["changed_values"] for z in p["edits"]["anchor"].values()),
                table_payload_bytes=1025*2*4+2*8)

if __name__=="__main__":print(json.dumps(audit(),sort_keys=True,indent=2))
