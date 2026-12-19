"""Saved F32 and JSON verification only; no archived imports, model or autograd execution."""
import hashlib
import json
import math
from pathlib import Path
import struct
from collections import Counter

ROOT = Path("/tmp/hepta_ndu_20261217")
DATA = ROOT/"memory_route_validation_originals_18"
checks = []
def ck(name, value, **details):
    checks.append({"name":name,"passed":bool(value),**details})
    if not value:
        raise ValueError(name)
def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def f32(raw):
    return [v for (v,) in struct.iter_unpack("<f",raw)]
def record(name):
    return json.loads((DATA/name).read_bytes())
def stats(a,b,ba,bb):
    old2 = math.fsum(x*x for x in a); new2 = math.fsum(x*x for x in b)
    diff2 = math.fsum((y-x)*(y-x) for x,y in zip(a,b)); dot = math.fsum(x*y for x,y in zip(a,b))
    old,new,diff = math.sqrt(old2),math.sqrt(new2),math.sqrt(diff2)
    return {"words":len(a),"old_L2":old,"memory_L2":new,"difference_L2":diff,
            "cosine":dot/(old*new) if old and new else None,
            "relative_difference_to_old_L2":diff/old if old else None,
            "bit_changed_words":sum(x!=y for x,y in zip(struct.iter_unpack("<I",ba),struct.iter_unpack("<I",bb))),
            "numeric_changed_words":sum(x!=y for x,y in zip(a,b)),
            "float64_statistics_not_rigorous_error_bounds":True}

def main():
    reception=json.loads((ROOT/"MEMORY18_LOCAL_RECEPTION.json").read_bytes())
    ck("complete eighteen normal-read originals",reception["complete"] and len(reception["files"])==18 and reception["bytes"]==13887410)
    result=record("RESULT.json")
    expected={r["name"]:r for r in result["completed_files"]}
    ck("seventeen result entries",len(expected)==len(result["completed_files"])==17)
    raw={}
    for r in reception["files"]:
        name=r["name"]; body=(DATA/name).read_bytes(); raw[name]=body
        identity=ident(body)
        ck("whole original "+name, all(identity[k]==r[k] for k in identity))
        if name!="RESULT.json":
            ck("result full pin "+name,expected[name]=={"name":name,"bytes":len(body),"sha256":identity["sha256"]})
    ck("result byte count",result["completed_bytes_excluding_result"]==sum(len(v) for k,v in raw.items() if k!="RESULT.json"))
    layout=record("gradient_layout.json")
    ck("14 generator plus eight initial blocks",len(layout)==22)
    cursor=0
    for i,row in enumerate(layout):
        words=math.prod(row["shape"])
        ck("contiguous layout "+row["name"],row["offset"]==cursor and row["bytes"]==4*words)
        cursor+=row["bytes"]
    ck("exact generator and attached initial domain",sum(r["bytes"] for r in layout[:14])==3308032 and cursor==3308544
       and [r["name"] for r in layout[14:]]==[f"initial_c_{i:02d}" for i in range(8)]
       and all(r["shape"]==[16] for r in layout[14:]))
    names=("legacy_current","updated_default","updated_memory","unrolled_memory")
    gradients={}
    for n in names:
        body=raw["gradients/"+n+".f32le"]; values=f32(body); gradients[n]=values
        ck("all finite F32 "+n,len(values)==827136 and all(math.isfinite(x) for x in values),words_checked=len(values))
        ck("gradient result pin "+n,result[n]["gradient_bytes"]==len(body) and result[n]["gradient_sha256"]==ident(body)["sha256"])
        scalar=struct.unpack("<f",bytes.fromhex(result[n]["surrogate_f32_hex"]))[0]
        ck("scalar original word "+n,math.isfinite(scalar) and scalar==result[n]["surrogate_value"])
    ck("default gradient full byte equality",raw["gradients/legacy_current.f32le"]==raw["gradients/updated_default.f32le"])
    ck("independent expansion gradient full byte equality",raw["gradients/updated_memory.f32le"]==raw["gradients/unrolled_memory.f32le"])
    ck("default scalar exact word equality",result["legacy_current"]["surrogate_f32_hex"]==result["updated_default"]["surrogate_f32_hex"])
    ck("memory scalar exact word equality",result["updated_memory"]["surrogate_f32_hex"]==result["unrolled_memory"]["surrogate_f32_hex"])
    traces={}
    for n in ("legacy_current","updated_memory","unrolled_memory"):
        body=raw["traces/"+n+".json"]; value=json.loads(body); traces[n]=value
        ck("trace hash and complete call schedule "+n,len(value)==752 and Counter(row[0] for row in value)=={"I":8,"H":608,"P":72,"A":64}
           and ident(body)["sha256"]==result[n]["calls_sha256"])
    ck("independent expansion trace original byte equality",raw["traces/updated_memory.json"]==raw["traces/unrolled_memory.json"])
    analytic=record("analytic_initial_chain.json")
    ck("24 analytic rows",len(analytic["rows"])==24)
    maximum=0.0; nontrivial=False
    for i,row in enumerate(analytic["rows"]):
        c,z,w,got=[f32(bytes.fromhex(row[k])) for k in ("initial_c_f32_hex","private_f32_hex","head_weight_row_f32_hex","adapter_b_gradient_f32_hex")]
        sigma=(0,-1,1)[i%3]
        ck("analytic domain "+str(i),row["context"]==i//3 and row["sigma"]==sigma and row["selected_logit"]==[0,0]
           and all(len(v)==16 and all(math.isfinite(x) for x in v) for v in (c,z,w,got)))
        want=[w[j]*(1-c[j]*c[j])*(1 if sigma==0 else 1-z[j]*z[j]) for j in range(16)]
        tolerance=[64*2**-24*max(1.0,abs(w[j])) for j in range(16)]
        errors=[abs(got[j]-want[j]) for j in range(16)]
        ck("saved analytic formula/residual "+str(i),want==row["expected_formula_f64"] and tolerance==row["absolute_tolerance"]
           and max(errors)==row["maximum_absolute_error"] and all(e<=t for e,t in zip(errors,tolerance)))
        maximum=max(maximum,max(errors)); nontrivial |= any(abs(v)>4*t for v,t in zip(want,tolerance))
    ck("analytic final observation",maximum==result["analytic_initial_chain"]["maximum_absolute_error"]
       and nontrivial==analytic["nontrivial_derivative_observed"] is True)
    old,new=gradients["legacy_current"],gradients["updated_memory"]
    ba,bb=raw["gradients/legacy_current.f32le"],raw["gradients/updated_memory.f32le"]
    rows=[]
    for row in layout:
        start,n=row["offset"],row["bytes"]; a,b=start//4,(start+n)//4
        rows.append({**row,**stats(old[a:b],new[a:b],ba[start:start+n],bb[start:start+n])})
    old_scalar=result["legacy_current"]["surrogate_value"]; new_scalar=result["updated_memory"]["surrogate_value"]
    report={"schema":"memory-route-saved-gradient-statistics.v1","all_originals_complete":True,
        "files":18,"original_bytes":13887410,"native_read_errors_preserved":reception["normal_read_errors"],
        "four_gradient_finite_words_checked":4*827136,"default_pair_byte_equal":True,"memory_pair_byte_equal":True,
        "memory_pair_trace_byte_equal":True,"trace_calls_per_saved_cohort":752,
        "old_scalar":old_scalar,"memory_scalar":new_scalar,"memory_minus_old_scalar":new_scalar-old_scalar,
        "generator_14_blocks":rows[:14],"attached_initial_8x16":rows[14:],
        "generator_overall":stats(old[:827008],new[:827008],ba[:3308032],bb[:3308032]),
        "attached_initial_overall":stats(old[827008:],new[827008:],ba[3308032:],bb[3308032:]),
        "all_gradient_overall":stats(old,new,ba,bb),
        "analytic_probes":24,"analytic_components":384,"analytic_maximum_absolute_residual":maximum,
        "reported_usage":{"wall_seconds":result["wall_seconds"],"cpu_seconds":result["cpu_seconds"],"max_rss_bytes":result["max_rss_bytes"]},
        "float_statistics_scope":"Python float64 plus math.fsum/sqrt on saved finite F32; not certified intervals, a model rerun or a proof of update quality.",
        "candidate_or_model_or_optimizer_execution":False,"actual_CE_or_quality_acceptance":None,
        "uniform_kernel_error_bound":None,"owner_or_deployment_authority":False}
    (ROOT/"MEMORY18_GRADIENT_STATISTICS.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    (ROOT/"MEMORY18_INDEPENDENT_DATA_CHECKS.json").write_text(json.dumps({"passed":all(x["passed"] for x in checks),"checks":checks},indent=2)+"\n")
    print(json.dumps({"passed":True,"checks":len(checks),"generator_overall":report["generator_overall"],
      "changed_blocks":[r["name"] for r in rows[:14] if r["bit_changed_words"]],
      "scalar_difference":report["memory_minus_old_scalar"],"analytic_max":maximum},allow_nan=False))
if __name__=="__main__":
    main()
