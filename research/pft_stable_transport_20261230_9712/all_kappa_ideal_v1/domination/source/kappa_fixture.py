"""Synthetic bound geometry/provenance: two decoded tiny NPZ files, no real arrays."""
import copy
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import uniform_io as io
import uniform_exact as exact
import uniform_evidence as evidence

SOURCE_ROOTS={"global":Path("/workspace/scratch/9712401570d1/rank2_piecewise_global_v1"),
             "strict":Path("/workspace/scratch/9712401570d1/rank2_optimized_strict_audit_20261231")}


def save(path,value):
    path.write_bytes(io.canonical(value)+b"\n")


def ref(path):
    raw=path.read_bytes()
    return {"path":str(path),"bytes":len(raw),"sha256":io.sha(raw)}


def file_record(path,filename_key="name"):
    r=ref(path)
    return {filename_key:path.name,"bytes":r["bytes"],"sha256":r["sha256"]}


def dummy(name): return io.sha(name.encode())


def freeze_source(role,root,files,extra):
    root.mkdir(exist_ok=True)
    for name,raw in files.items():
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
    manifest={"schema":io.PINS[role]["schema"],"files":[],**extra}
    for name in sorted(files):
        r=ref(root/name);manifest["files"].append({"path":name,"bytes":r["bytes"],"sha256":r["sha256"]})
    path=root/io.PINS[role]["name"];save(path,manifest)
    r=ref(path)
    return {"name":path.name,"schema":manifest["schema"],"bytes":r["bytes"],"sha256":r["sha256"]},manifest


def build(root,*,wrong_head=False,wrong_gram=False,wrong_u=False,wrong_norm=False,
          bad_provenance=False,public_mismatch=False,extra_npz=False,nonfinite=False,full_domain=True,
          kind="holds",wrong_w=False):
    d,m,n=5,1,1
    if kind not in ("holds","violates","zero_v"):raise ValueError("synthetic kind")
    sign=-1. if kind=="violates" else 1.
    vv=0. if kind=="zero_v" else 1.
    original={"base_w1":np.zeros((d,d),np.float32),"base_b1":np.zeros(d,np.float32),
        "a1":np.zeros((1,d),np.float32),"b1":np.zeros((4,1),np.float32),
        "base_w3":np.array([0,0,0,0,1],np.float32),"base_b3":np.zeros(1,np.float32),
        "a3":np.zeros((1,d),np.float32),"b3":np.zeros((1,1),np.float32),
        "base_ln_weight":np.ones(d,np.float32),"base_ln_bias":np.zeros(d,np.float32)}
    original["base_w1"][0,0]=1000
    final={k:a.copy() for k,a in original.items()};final["base_w1"][4,0]=sign
    data={k:a.astype(np.float64) for k,a in original.items()}
    data.update(head=np.array([0.,0.,0.,0.,0. if wrong_head else 1.]),
                bias=np.asarray(0.),h1=np.zeros((1,1,d),np.float64))
    analytic={"C":np.array([[6.]]),"D":np.zeros((1,1)),"original_selected_head":np.array([2. if wrong_w else 1.]),
              "targets":np.zeros((1,1))}
    coeff={"a0":np.array([sign,0.,0.,0.,0.]),"a1":np.zeros(d),"v":np.array([vv,0.,0.,0.,0.]),"w":np.ones(m),
           "q0":np.zeros(n),"q1":np.zeros(n)}
    if nonfinite:coeff["v"][0]=np.inf
    arrays={"input":data,"analytic":analytic,"coefficients":coeff};paths={}
    for role,values in arrays.items():
        p=root/(role+".npz");saved=dict(values)
        if role=="analytic" and extra_npz:saved["unexpected"]=np.zeros(1)
        np.savez_compressed(p,**saved);paths[role]=p
    im={"schema":"hepta.laya_gelu.input_binding.v1","private_artifact":file_record(paths["input"],"filename"),
        "arrays":io.records(data)}
    protocol={"schema":"hepta.joint_scale.protocol.v1","input_sha256":ref(paths["input"])["sha256"]}
    roots={k:root/k for k in io.PINS};pins={};sources={}
    files={"GELU_INPUT_MANIFEST.json":io.canonical(im)+b"\n","JOINT_SCALE_PROTOCOL.json":io.canonical(protocol)+b"\n"}
    pins["original"],sources["original"]=freeze_source("original",roots["original"],files,{})
    paths["input_manifest"]=roots["original"]/"GELU_INPUT_MANIFEST.json"
    am={"schema":"hepta.joint_scale.candidate_manifest.v1","input_sha256":ref(paths["input"])["sha256"],
        "protocol_sha256":ref(roots["original"]/"JOINT_SCALE_PROTOCOL.json")["sha256"],
        "source_manifest_sha256":pins["original"]["sha256"],"analytic":file_record(paths["analytic"]),
        "analytic_arrays":io.records(analytic)}
    paths["analytic_manifest"]=root/"analytic_manifest.json";save(paths["analytic_manifest"],am)
    old={k:dummy("old:"+k) for k in ("input","input_manifest","protocol","source_manifest","seal","candidate","analytic","result","candidate_manifest")}
    for key,role in (("input","input"),("input_manifest","input_manifest"),("analytic","analytic"),("candidate_manifest","analytic_manifest")):
        old[key]=ref(paths[role])["sha256"]
    old.update(protocol=am["protocol_sha256"],source_manifest=pins["original"]["sha256"])
    files={name:(SOURCE_ROOTS["global"]/name).read_bytes() for name in
           ("packet.py","coefficient_model.py","scalar_global.py","run_global_candidate.py")}
    pins["global"],sources["global"]=freeze_source("global",roots["global"],files,{"parent":old,"qualification":{"passed":True}})
    r=lambda x:exact.serializable(F(x))
    domain={"u_min":r(F(1,2)),"u_max":r(1),"full_positive_domain_covered":full_domain}
    answer={"status":"rational_candidate_with_global_value_bounds","domain":domain,
            "global_lower":r(1),"global_upper":r(1),"gap":r(0),"c":r(1)}
    gram=[[r(2 if wrong_gram else 1),r(0),r(F(sign)*F(vv))],[r(0),r(0),r(0)],[r(F(sign)*F(vv)),r(0),r(F(vv)**2)]]
    gw={"solver_answer":answer,"truncation":{"full_positive_domain_covered":True,"c":r(1)},
        "c":r(1),"gram":gram,"binary64_point_energy":r(1),"u_binary64_exact":r(F(1,2) if wrong_u else 1)}
    paths["global_witness"]=root/"global_witness.private.json";save(paths["global_witness"],gw)
    aux={"selected_rows":np.array([4],dtype="<i8"),"targets":np.zeros((1,1)),
         "left":np.column_stack([coeff["a0"],coeff["v"]]),"right":np.column_stack([coeff["w"],np.zeros(m)]),"u":np.ones(1)}
    cm={"schema":"hepta.rank2-piecewise.candidate-manifest.v1","freeze_sha256":pins["global"]["sha256"],
        "candidate":{"name":"candidate.private.npz","bytes":1,"sha256":dummy("new:candidate")},
        "coefficient_archive":file_record(paths["coefficients"]),"solver_witness":file_record(paths["global_witness"]),
        "original_fields":io.records(original),"final_fields":io.records(final),
        "candidate_arrays":io.records(dict(final,**aux)),"coefficient_arrays":io.records(coeff),
        "head_rule":"F32(base_head + F64((F64(1/u)-1)*original_physical_w))",
        "packet_files":[{"name":name.upper()+"_PACKET.private.bin","bytes":1,"sha256":dummy("new:"+name+"_packet")} for name in ("rank2","dense")]}
    cm["parent_id"]=io.sha(io.canonical(cm["original_fields"]))
    paths["candidate_manifest"]=root/"candidate_manifest.json";save(paths["candidate_manifest"],cm)
    scalar={"global_lower":r(1),"global_upper":r(1),"global_gap":r(0),"domain":domain,
            "u_binary64":1.0,"binary64_u_exact_proxy_energy":r(1)}
    gp={"schema":"hepta.rank2-piecewise.construction.v1","status":"constructed_and_receivers_verified",
        "freeze_sha256":pins["global"]["sha256"],"parent_artifact_sha256":old,"bound_bytes_unchanged":True,"scalar":scalar,
        "packet_decode_ledger":[{"packet":k,"mode":mode,"attempted":True,"completed":True,"all_fields_equal":True}
            for k,mode in (("rank2","vector"),("rank2","scalar"),("dense","vector"))]}
    for name in ("coefficient_extractions","global_optimizations","new_candidates"):
        for suffix in ("attempted","completed"):gp[name+"_"+suffix]=1
    paths["global_public"]=root/"global_public.json";save(paths["global_public"],gp)
    new={k:dummy("new:"+k) for k in ("candidate","coefficients","dense_packet","freeze","manifest","operator","rank2_packet","result","seal","solver_witness")}
    for key,role in (("coefficients","coefficients"),("manifest","candidate_manifest"),("result","global_public"),("solver_witness","global_witness")):
        new[key]=ref(paths[role])["sha256"]
    new["freeze"]=pins["global"]["sha256"]
    files={name:(SOURCE_ROOTS["strict"]/name).read_bytes() for name in ("joint_audit_bindings_v1.py","run_optimized_strict_v1.py")}
    pins["strict"],sources["strict"]=freeze_source("strict",roots["strict"],files,
        {"original_artifacts":old,"new_artifacts":new,"qualification":{"passed":True}})
    sp={"schema":"hepta.rank2-optimized-strict.result.v1","status":"evaluated","freeze_sha256":pins["strict"]["sha256"],
        "original_artifact_sha256":old,"new_artifact_sha256":new,"bound_bytes_unchanged":True,
        "unchanged_other_eight_fields":True,"all_six_probability_admissions":True,"all_six_strict_argmax":True,
        "head_bitwise_matches_new_u_and_original_base_w":True,"exact_norm_audits_attempted":1,
        "exact_norm_audits_completed":1,"completed_interval_graph_groups":6}
    provenance={"adapter:freeze":pins["strict"]["sha256"]}
    for role,prefix in (("strict","adapter"),("original","original"),("global","optimized")):
        provenance.update({prefix+":source:"+x["path"]:x["sha256"] for x in sources[role]["files"]})
    provenance.update({"original:"+k:v for k,v in old.items()});provenance.update({"optimized:"+k:v for k,v in new.items()})
    sw={"schema":"hepta.rank2-optimized-strict.private.v1","public":copy.deepcopy(sp),
        "parameter_field_records":{"original":cm["original_fields"],"final":cm["final_fields"]},
        "exact_norms":{"joint_update_squared":r(2 if wrong_norm else 1),"body_update_squared":r(1),
                       "head_update_squared":r(0),"unchanged_other_eight_fields":True},
        "source_and_input_before":copy.deepcopy(provenance),"source_and_input_after":copy.deepcopy(provenance)}
    if bad_provenance:sw["source_and_input_after"]["optimized:source:packet.py"]="0"*64
    if public_mismatch:sw["public"]["completed_interval_graph_groups"]=5
    paths["strict_witness"]=root/"strict_witness.private.json";save(paths["strict_witness"],sw)
    sp["private_witness_sha256"]=ref(paths["strict_witness"])["sha256"]
    paths["strict_public"]=root/"strict_public.json";save(paths["strict_public"],sp)
    request={"schema":"hepta.kappa-domination.request.v1","source_roots":{k:str(p) for k,p in roots.items()},
             "artifacts":{k:ref(p) for k,p in paths.items()},"dimensions":{"feature":d,"selected":m,"constraints":n}}
    if set(request["artifacts"])!=evidence.ARTIFACTS:raise AssertionError("synthetic artifact graph incomplete")
    return request,pins
