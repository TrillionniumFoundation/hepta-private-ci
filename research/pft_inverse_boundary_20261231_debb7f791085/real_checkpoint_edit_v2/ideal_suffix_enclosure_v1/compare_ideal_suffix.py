"""Exact rational anchoring-error enclosure at four captured option inputs."""
import os,resource,signal,time
START,CPU=time.monotonic(),time.process_time()
resource.setrlimit(resource.RLIMIT_CPU,(30,30));resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
os.umask(0o077);signal.alarm(60)
import argparse,hashlib,json,struct,sys
from pathlib import Path
from fractions import Fraction
from types import SimpleNamespace
def need(ok,message):
    if not ok:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def rec(q):return {"numerator":str(q.numerator),"denominator":str(q.denominator),"approximation":float(q)}
def val(r):return Fraction(int(r["numerator"]),int(r["denominator"]))
def ir(a):return {"lower":rec(a[0]),"upper":rec(a[1])}
def read_pin(root,spec):
    need(type(spec["bytes"]) is int and 0<spec["bytes"]<=8*1024**2,"Input byte bound")
    with (root/spec["name"]).open("rb") as stream:raw=stream.read(spec["bytes"]+1)
    need(len(raw)==spec["bytes"] and sha(raw)==spec["sha256"],"Frozen file differs: "+spec["name"])
    return raw
def load_reference(path,raw,name):
    scope={"__name__":name,"__file__":str(path)}
    exec(compile(raw,str(path),"exec"),scope)
    return SimpleNamespace(**scope)
def execute(args,result):
    with Path(args.protocol).open("rb") as stream:raw=stream.read(65537)
    need(sha(raw)==args.protocol_sha256 and len(raw)<65536,"Protocol pin")
    plan=json.loads(raw);root=Path(args.root)
    need(plan["schema"]=="pft.fixed-input-ideal-suffix-enclosure.v1","Protocol schema")
    need(sha(Path(__file__).read_bytes())==plan["source_sha256"],"Runner source pin")
    need(plan["reference_model"]=="fixed captured u; exact real base plus four-row LoRA; fixed biases","Reference model")
    need((plan["precision_bits"],plan["series_cap"],plan["tail_threshold"])==(192,256,8),"Analytic settings")
    refs={n:read_pin(root,s) for n,s in plan["references"].items()}
    ker=load_reference(root/plan["references"]["interval"]["name"],refs["interval"],"_pft_interval")
    oldmod=load_reference(root/plan["references"]["global"]["name"],refs["global"],"_pft_global")
    need((ker.BITS,ker.SERIES_CAP,ker.TAIL_THRESHOLD)==(192,256,8),"Kernel contract")
    prior=oldmod.strict_json(refs["global_result"]);oldplan=oldmod.strict_json(refs["global_protocol"])
    need(prior["status"]=="EXACT_RATIONAL_GLOBAL_COMPARISON_COMPLETE"
         and prior["all_two_parent_anchored_targets_excluded"] is True,"Previous comparison incomplete")
    need(prior["source_sha256"]==sha(refs["global"]) and prior["protocol_sha256"]==sha(refs["global_protocol"]),
         "Previous source/protocol binding")
    blobs={n:read_pin(root,s) for n,s in plan["inputs"].items()}
    for n,s in oldplan["artifacts"].items():
        need(n in blobs and len(blobs[n])==s["bytes"] and sha(blobs[n])==s["sha256"],"Original input identity")
    terminal=oldmod.strict_json(blobs["terminal.private.json"])
    need(terminal["status"]=="COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION","Original terminal")
    bundles={n:oldmod.FrozenNPZ(b) for n,b in blobs.items() if n.endswith(".npz")}
    heads=bundles["head_weights.private.npz"];full=bundles["full_scorer1_base.private.npz"];bind=full.binding()
    need(bind["schema"]=="pft.full-scorer1-base-projection.v1"
         and bind["base_canonical_identity"]==oldplan["common_binding_fields"]["base_id"],"Full base binding")
    need(bind["existing_feature_source"]["actual_artifact_sha256"]==
         {n:s["sha256"] for n,s in oldplan["artifacts"].items()},"Full-head/captured-source binding")
    Wraw,_=full.array("base_scorer1_weight",(768,768),"<f4");braw,_=full.array("base_scorer1_bias",(768,),"<f4")
    for key,b in (("scorer.1.weight",Wraw),("scorer.1.bias",braw)):
        need(sha(b)==bind["tensors"][key]["float32_sha256"],"Full tensor identity")
    oldW,_=heads.array("base_scorer1_weight_rows",(4,768),"<f4")
    oldb,_=heads.array("base_scorer1_bias_rows",(4,),"<f4");rows,_=heads.array("scorer1_rows",(4,),"<i8")
    need(struct.unpack("<4q",rows)==(0,1,2,3) and Wraw[:4*768*4]==oldW and braw[:16]==oldb,
         "Original four-row parent embedding")
    W,b=ker.f32_units(Wraw),ker.f32_units(braw)
    wr,_=heads.array("base_scorer3_weight",(1,768),"<f4");wbase=ker.f32_units(wr);counts=ker.Counts();result["work_counts"]=counts.values
    for parent in oldmod.PARENTS:
        data=bundles[parent+".features.private.npz"]
        _,labels,binding=oldmod.check_parent(parent,data,heads,terminal,oldplan);old=prior["parents"][parent]
        need(old["parent_candidate_id"]==binding["candidate_id"]
             and old["parent_adapter_sha256"]==binding["adapter_sha256"],"Selected parent identity")
        i,y,k=old["construction_index"],old["correct_choice"],old["rival_choice"]
        need(0<=i<32 and y==labels[i] and 0<=k<7 and y!=k,"Frozen selected pair")
        lr,_=data.array("training_logits",(32,7),"<f4");ls=ker.f32_units(lr)
        margin=Fraction(ls[i*7+y]-ls[i*7+k],ker.F32_UNIT)
        need(margin==val(old["actual_parent_margin"])
             and val(old["required_increase"])==val(old["target_margin"])-margin,"Captured margin binding")
        ur,_=data.array("training_scorer1_input",(32,7,768),"<f4")
        hr,_=data.array("training_features",(32,7,768),"<f4")
        def option(raw,j):
            start=(i*7+j)*768*4
            return ker.f32_units(raw[start:start+768*4])
        uy,uk,hy,hk=option(ur,y),option(ur,k),option(hr,y),option(hr,k)
        Ar,_=heads.array(parent+"__scorer1_A",(2,768),"<f4")
        Br,_=heads.array(parent+"__scorer1_B",(4,2),"<f4");A,B=ker.f32_units(Ar),ker.f32_units(Br)
        rAr,_=heads.array(parent+"__scorer3_A",(1,768),"<f4")
        rBr,_=heads.array(parent+"__scorer3_B",(1,1),"<f4");rA,rB=ker.f32_units(rAr),ker.f32_units(rBr)[0]
        w=[Fraction(wbase[j]*ker.F32_UNIT+rB*rA[j],1<<298) for j in range(768)]
        def evaluate(u):
            result["exact_real_head_option_evaluations_attempted"]+=1
            a=ker.exact_preactivation(W,b,A,B,u,counts)
            g=[ker.gelu_enclosure(x,counts) for x in a]
            result["exact_real_head_option_evaluations"]+=1
            return a,g
        ay,gy=evaluate(uy);ak,gk=evaluate(uk)
        elo=ehi=-margin;q2=Fraction(0);width=Fraction(0)
        for j in range(768):
            dg=ker.interval_difference(gy[j],gk[j]);lower,upper=ker.scale_interval(w[j],dg)
            elo+=lower;ehi+=upper
            hd=Fraction(hy[j]-hk[j],ker.F32_UNIT);dq=(dg[0]-hd,dg[1]-hd)
            q2+=ker.abs_upper(dq)**2;width=max(width,gy[j][1]-gy[j][0],gk[j][1]-gk[j][0])
        epsilon=ker.abs_upper((elo,ehi));qnorm=oldmod.sqrt_upper(q2)
        R3=val(old["outward_radius_bounds"]["R3"]);error=epsilon+R3*qnorm
        original_gap=val(old["exact_gap"]);gap=original_gap-error
        encoded=canonical({"a_y":[rec(a) for a in ay],"a_k":[rec(a) for a in ak],
                           "g_y":[ir(a) for a in gy],"g_k":[ir(a) for a in gk]})
        result["parents"][parent]={
            "construction_index":i,"correct_choice":y,"rival_choice":k,"captured_parent_margin":rec(margin),
            "ideal_parent_margin_enclosure":ir((margin+elo,margin+ehi)),
            "baseline_margin_error_enclosure":ir((elo,ehi)),"baseline_margin_error_absolute_upper":rec(epsilon),
            "gelu_difference_error_norm_upper":rec(qnorm),"fixed_original_readout_radius_upper":rec(R3),
            "uniform_ideal_minus_anchored_margin_error_upper":rec(error),
            "original_anchored_gap":rec(original_gap),"strict_ideal_gap_after_transfer":rec(gap),
            "fixed_input_ideal_real_suffix_excluded_in_original_reference_ball":gap>0,
            "full_first_layer_matrix_and_readout_cross_term_retained":True,
            "preactivation_absolute_max":rec(max(map(abs,ay+ak))),"gelu_interval_width_max":rec(width),
            "detailed_interval_sha256":sha(encoded),"detailed_interval_serialized_bytes":len(encoded),
            "fp32_program_excluded":False,"encoder_idealization_excluded":False,
            "original_acceptance_budget_changed":False,"candidate_adopted":False}
    for z in bundles.values():z.archive.close()
    need("numpy" not in sys.modules and "torch" not in sys.modules,"Unexpected numerical/model import")
    result.update(status="EXACT_FIXED_INPUT_IDEAL_SUFFIX_COMPARISON_COMPLETE",work_counts=counts.values,
                  exact_real_head_option_evaluations=4,all_two_fixed_input_ideal_suffixes_excluded=all(
                      x["fixed_input_ideal_real_suffix_excluded_in_original_reference_ball"]
                      for x in result["parents"].values()),
                  input_sha256={k:sha(v) for k,v in blobs.items()},reference_sha256={k:sha(v) for k,v in refs.items()})
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("root","protocol","protocol-sha256","output"):parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    result={"schema":"pft.fixed-input-ideal-suffix-enclosure-result.v1","status":"STARTED",
            "source_sha256":sha(Path(__file__).read_bytes()),"protocol_sha256":args.protocol_sha256,"parents":{},
            "encoder_forwards":0,"framework_model_loads":0,"framework_model_forwards":0,
            "exact_real_head_option_evaluations":0,"exact_real_head_option_evaluations_attempted":0,
            "counter_scope":"attempts charged before each ideal-head evaluation; arithmetic counters record returned complete stages",
            "native_hia_calls":0,"fp32_program_excluded":False,"production_adopted":False}
    code=0
    try:execute(args,result)
    except Exception as exc:
        result.update(status="FAILED_OR_UNRESOLVED",error_type=type(exc).__name__,error=str(exc)[:1000]);code=1
    result["cost"]={"cpu_seconds":time.process_time()-CPU,"wall_seconds":time.monotonic()-START,
                    "rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    result["limits"]={"cpu_seconds":30,"wall_seconds":60,"address_space_bytes":512*1024**2,
                      "affinity":sorted(os.sched_getaffinity(0)),"threads":len(list(Path("/proc/self/task").iterdir()))}
    with Path(args.output).open("x") as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
    print(json.dumps({"status":result["status"],"cost":result["cost"],"work_counts":result.get("work_counts"),
        "parents":{n:{"error_upper":x["uniform_ideal_minus_anchored_margin_error_upper"]["approximation"],
                      "remaining_gap":x["strict_ideal_gap_after_transfer"]["approximation"]}
                   for n,x in result["parents"].items()}},sort_keys=True))
    return code
if __name__=="__main__":raise SystemExit(main())
