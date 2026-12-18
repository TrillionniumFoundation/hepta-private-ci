"""Fixed endpoint cross-constraint posthoc; no Actor, optimizer, or policy DP."""
from pathlib import Path
from fractions import Fraction as F
import argparse,gzip,hashlib,io,json,math,os,platform,struct,time,traceback
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[k]="1"
import numpy as np
NEW="/tmp/wsp2a7-matched161-recovery-v2"
NEW_MANIFEST="/tmp/wsp2a7-matched161-complete-snapshot-v1/SCIENTIFIC_OUTPUT_MANIFEST.json"
NEW_SHA="08dfa55d7572556e87145fb3a93a826c857a2729eb6174f171f9b43a6f88c585"
OLD="/tmp/hepta-reachable-root-repair-2a7-v1"
OLD_SHA="83e7f21bf9c537045e6bba9e9c3fe65b25ed3bd9bb2ea049dfaaebe19712690b"
AUDIT="/tmp/wsp2a7-matched161-independent-saved-review-v2/REVIEW.json"
AUDIT_SHA="8b4d3b34d9e3ccce955288b8048c588667283069776480e80cc9618e941b6a6c"
DM=F(1,2**15);SM=F(1,2**14)
COUNTS={"Actor_calls":0,"body_representation_calls":0,"new_policy_value_DP":0,"optimizer_steps":0,
        "backward_calls":0,"solver_calls":0,"new_worlds":0,"entropy":0,"new_head_score_batches":0,
        "new_head_score_rows":0,"new_linear_dot_rows":0,"new_sigmoid_evaluations":0,"saved_score_comparisons":0,
        "continuous_score_comparisons":0}

def need(ok,label):
    if not ok:raise ValueError(label)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def ex(v):
    if isinstance(v,dict):v=v["exact"]
    return F(int(v[0],16),int(v[1],16))
def exact(v):return {"exact":[hex(v.numerator),hex(v.denominator)],"value":float(v)}
class Reader:
    def __init__(self,root,manifest,pin):
        self.root=Path(root).resolve();raw=Path(manifest).read_bytes()
        need(sha(raw)==pin,"sealed manifest identity")
        obj=json.loads(raw);self.rows={x["path"]:x for x in obj["files"]};self.ledger=[]
    def raw(self,rel):
        need(rel in self.rows and not Path(rel).is_absolute() and ".." not in Path(rel).parts,"pinned relative read")
        p=self.root/rel;need(p.resolve().is_relative_to(self.root) and p.is_file(),"contained file")
        a=p.stat();raw=p.read_bytes();b=p.stat();pin=self.rows[rel]
        need((a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),"stable input")
        need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"input bytes "+rel)
        self.ledger.append({"root":str(self.root),"path":rel,"bytes":len(raw),"sha256":sha(raw)})
        return raw
    def obj(self,rel):
        raw=self.raw(rel);return json.loads(gzip.decompress(raw) if rel.endswith(".gz") else raw)
    def arrays(self,rel):
        with np.load(io.BytesIO(self.raw(rel)),allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}

def decode(raw):
    need(len(raw)>=8,"checkpoint header");size=struct.unpack("<Q",raw[:8])[0]
    need(0<size<=4096,"bounded header");header=json.loads(raw[8:8+size])
    shapes=(("w1",(48,85)),("b1",(48,)),("w2",(4,48)),("b2",(4,)))
    need(set(header)=={"network."+k for k,_ in shapes},"four tensors")
    out={};offset=0
    for k,shape in shapes:
        count=math.prod(shape)
        need(header["network."+k]=={"dtype":"F32","shape":list(shape),"data_offsets":[offset,offset+4*count]},"canonical F32 tensor")
        out[k]=np.frombuffer(raw,dtype="<f4",count=count,offset=8+size+offset).copy().reshape(shape)
        need(np.isfinite(out[k]).all(),"finite checkpoint");offset+=4*count
    need(8+size+offset==len(raw) and offset==4324*4,"complete checkpoint")
    return out
def head(net):return np.c_[net["w2"].astype(np.float64),net["b2"].astype(np.float64)].reshape(4,49)
def region(theta,R,H,choices):
    delta=[F(float(x))-F(float(y)) for x,y in zip(theta.reshape(-1),R.reshape(-1))]
    norm=sum((x*x for x in delta),F(0))
    trust=max((abs(sum((F(float(h))*d for h,d in zip(H[c["global_members"][0]],delta[147:])),F(0))) for c in choices),default=F(0))
    return {"squared_head_norm_from_R":exact(norm),"half_squared_head_norm_from_R":exact(norm/2),
            "head_l2_from_R":math.sqrt(float(norm)),"maximum_selected_belief_trust":exact(trust),
            "radius_4_pass":norm<=16,"selected_trust_1_pass":trust<=1,"pass":norm<=16 and trust<=1}
def validate_choices(payload,H,masks,lookup):
    ids=payload["ids"];need(ids==sorted(set(ids)) and len(ids)==len(payload["states"]),"canonical selected ids")
    states={r["global_state"]:r for r in payload["states"]};need(set(ids)==set(states),"selected state rows")
    seen=[];comparisons=0
    for gi,c in enumerate(payload["choices"]):
        members=c["members"];glob=c["global_members"]
        need(c["group"]==gi and glob==[ids[i] for i in members] and members,"alias members")
        seen.extend(glob);g=glob[0];safe=set(c["safe"]);legal={a for a in range(6) if masks[g,a]}
        common=set(legal)
        for x in glob:
            need(H[x].tobytes()==H[g].tobytes() and masks[x].tobytes()==masks[g].tobytes(),"exact hidden/mask alias")
            r=states[x];need((r["world"],r["state"])==lookup[x],"global-to-world identity")
            common&=set(r["safe"])
        need(safe==common and safe and c["witness"] in safe and safe<=legal,"fixed common safe witness")
        need(c["key_sha256"]==sha(H[g].tobytes()+masks[g].tobytes()),"alias key")
        comparisons+=len(legal-safe)
    need(sorted(seen)==ids and len(seen)==len(ids),"complete disjoint aliases")
    need(comparisons==payload["comparison_constraints"] and comparisons+2*len(payload["choices"])+1==payload["total_constraints"],"constraint counts")
    return payload["choices"]

def assess(choices,masks,getq,kind):
    margins=[];dm_bad=[];sm_bad=[];unsafe=[];other_safe=[]
    for c in choices:
        safe=set(c["safe"]);w=c["witness"]
        for g in c["global_members"]:
            q=np.asarray(getq(g),np.float64)
            need(q.shape==(6,) and np.isfinite(q).all(),"finite six scores")
            legal=[a for a in range(6) if masks[g,a]]
            winner=max(legal,key=lambda a:float(q[a]))
            if winner not in safe:unsafe.append({"global_state":g,"action":winner,"safe":sorted(safe)})
            elif winner!=w:other_safe.append({"global_state":g,"action":winner,"fixed_witness":w})
            for u in legal:
                if u in safe:continue
                margin=F(float(q[w]))-F(float(q[u]));margins.append(margin)
                COUNTS[kind+"_score_comparisons"]+=1
                row={"global_state":g,"fixed_witness":w,"unsafe_action":u,"margin":exact(margin)}
                if margin<DM:dm_bad.append(row)
                if margin<SM:sm_bad.append(row)
    need(margins,"nonempty comparisons")
    return {"comparisons":len(margins),"minimum_margin":exact(min(margins)),
            "DM_2pow_minus15_fixed_witness_pass":not dm_bad,"SM_2pow_minus14_fixed_witness_pass":not sm_bad,
            "safe_winner_pass":not unsafe,"unsafe_winners":unsafe,"other_safe_winners":other_safe,
            "DM_violations":dm_bad,"SM_violations":sm_bad,
            "scope":"SM on F32 stored Actor q is not continuous-precast feasibility"}
def continuous_scores(theta,H,choices):
    ids=[c["global_members"][0] for c in choices];h=H[ids]
    need(theta.shape==(4,49) and theta.dtype==np.float64 and np.isfinite(theta).all(),"continuous head")
    z=h@theta.T;p=1/(1+np.exp(-np.clip(z[:,3],-700.,700.)))
    q=np.column_stack((np.zeros(len(h)),z[:,:3],1-2*p,2*p-1))
    need(q.shape==(len(ids),6) and np.isfinite(q).all(),"finite new head arithmetic")
    COUNTS["new_head_score_batches"]+=1;COUNTS["new_head_score_rows"]+=len(ids)
    COUNTS["new_linear_dot_rows"]+=4*len(ids);COUNTS["new_sigmoid_evaluations"]+=len(ids)
    mapping={g:q[i] for i,c in enumerate(choices) for g in c["global_members"]}
    return mapping,np.asarray(ids,np.int64),q

def perform(new,old,out):
    need(new.raw("WORLD_SCOPE.json")==old.raw("WORLD_SCOPE.json"),"identical frozen world order")
    need(new.rows["inputs/FIXED_HIDDEN49.private.npz"]["sha256"]==old.rows["output/FIXED_HIDDEN49.private.npz"]["sha256"]=="87b0998485a4c0063231378486fbca93a20da5f4db58a1b1ebb821c8255307be","same H49 file pin")
    H=new.arrays("inputs/FIXED_HIDDEN49.private.npz")["hidden49"]
    need(H.shape==(71433,49) and H.dtype==np.float64 and np.isfinite(H).all(),"fixed H49")
    index=new.obj("SANITIZED_WORLD_INDEX.json")
    need(index["world_count"]==161 and index["states"]==71433,"exposed design only")
    nets={name:decode(new.raw(path)) for name,path in (("R","inputs/models/robust_f32.safetensors"),
          ("A3","inputs/eval_only/directA3.safetensors"),("BP4","output/candidate_04/CANDIDATE_FROZEN.safetensors"))}
    old_model=old.raw("output/root_selected/candidate_03/CANDIDATE_FROZEN.safetensors")
    need(sha(old_model)=="932b1783c795956621097a09a788be905522062d5b2371586381810e034eeac2" and old_model==new.raw("inputs/eval_only/directA3.safetensors"),"same full A3 endpoint")
    for name in ("A3","BP4"):
        for key in ("w1","b1"):need(nets[name][key].tobytes()==nets["R"][key].tobytes(),"same R body")
    heads={name:head(net) for name,net in nets.items()}
    masks=np.zeros((71433,6),bool);q={k:np.empty((71433,6),np.float64) for k in ("A3","BP4")}
    lookup={};offset=0
    for item in index["worlds"]:
        key=item["key"];n=item["states"]
        need(item["offset"]==offset,"complete contiguous world order")
        w=new.obj("inputs/worlds/"+key+"/WORLD.private.json.gz")
        need(len(w["states"])==n and w["root"]==item["root"],"frozen world dimensions")
        mm=np.asarray(w["masks"],bool);need(mm.shape==(n,6) and mm.any(axis=1).all(),"full legal masks")
        masks[offset:offset+n]=mm
        lookup.update({offset+i:(key,i) for i in range(n)})
        for name,path in (("A3","output/same_platform_directA3/replay/"),("BP4","output/candidate_04/replay/")):
            rr=new.arrays(path+key+".npz")
            need(rr["q"].shape==(n,6) and np.isfinite(rr["q"]).all(),"complete saved q")
            q[name][offset:offset+n]=rr["q"]
        offset+=n
    need(offset==71433,"all design rows")
    payloads={"BP"+str(k):new.obj("output/candidate_"+str(k).zfill(2)+"/STATE_CONSTRAINTS.private.json.gz") for k in range(1,5)}
    payloads["A3"]=old.obj("output/root_selected/candidate_03/STATE_CONSTRAINTS.private.json.gz")
    need([len(payloads["BP"+str(k)]["ids"]) for k in range(1,5)]==[13,245,268,272] and len(payloads["A3"]["ids"])==30,"fixed observed semantic sets")
    choices={k:validate_choices(v,H,masks,lookup) for k,v in payloads.items()}

    rows=[]
    queries=[("A3","BP"+str(k),False) for k in range(1,5)]+[("BP4","A3",False),("A3","A3",True),("BP4","BP4",True)]
    for model,target,control in queries:
        score=assess(choices[target],masks,lambda g:q[model][g],"saved")
        geo=region(heads[model],heads["R"],H,choices[target])
        rows.append({"model":model,"constraint_set":target,"self_control":control,
            "parameter_role":"stored complete F32 checkpoint; saved original FP64 Actor scores",
            "scores":score,"region":geo,
            "fixed_selected_DM_score_and_region_pass":score["DM_2pow_minus15_fixed_witness_pass"] and score["safe_winner_pass"] and geo["pass"]})
    save(out,"F32_CROSS_RESULTS.json",{"queries":rows,"counts_before_optional_continuous_arithmetic":dict(COUNTS)})
    continuous=[];numeric_arrays={};available={}
    theta_paths={"A3":(old,"output/root_selected/candidate_03/SOLVER_OUTPUT.npz"),
                 "BP4":(new,"output/candidate_04/train/CANDIDATE_HEAD_FROZEN.npz")}
    theta={}
    for model,(reader,rel) in theta_paths.items():
        available[model]=(reader.root/rel).is_file()
        if not available[model]:continue
        with np.load(io.BytesIO(reader.raw(rel)),allow_pickle=False) as z:
            need("theta" in z.files,"actual saved continuous theta")
            t=z["theta"].copy()
        need(t.dtype==np.float64 and t.size==196 and np.isfinite(t).all(),"saved finite continuous theta")
        theta[model]=t.reshape(4,49)
        need(theta[model].astype("<f4").tobytes()==heads[model].astype("<f4").tobytes(),"continuous endpoint rounds to exact fixed checkpoint")
    for model,target in (("A3","BP4"),("BP4","A3")):
        if model not in theta:continue
        mapping,ids,scores=continuous_scores(theta[model],H,choices[target])
        numerical=assess(choices[target],masks,lambda g:mapping[g],"continuous")
        geo=region(theta[model],heads["R"],H,choices[target])
        label=model+"_continuous_on_"+target
        numeric_arrays[label+"_representative_global_ids"]=ids
        numeric_arrays[label+"_q"]=scores
        continuous.append({"model":model,"constraint_set":target,"parameter_role":"actual saved precast float64 theta",
            "score_role":"new NumPy float64 H49-only dot/sigmoid arithmetic, no full Actor or hidden recomputation",
            "scores":numerical,"region":geo,
            "numerical_SM_score_and_region_pass":numerical["SM_2pow_minus14_fixed_witness_pass"] and numerical["safe_winner_pass"] and geo["pass"],
            "not_a_real_arithmetic_sigmoid_certificate":True,
            "not_claimed_bit_identical_to_PyTorch_or_source_platform":True})

    raw=Path(AUDIT).read_bytes();need(sha(raw)==AUDIT_SHA,"completed independent audit identity")
    audit=json.loads(raw);need(audit["status"]=="PASS_INDEPENDENT_SAVED_EVIDENCE_AUDIT","main audit pass")
    utility={}
    for model,key in (("A3","directA3"),("BP4","bp04")):
        utility[model]={}
        for law in ("independent","learned"):
            obj=audit["root_and_all_state_quality"][key]
            utility[model][law]=(128*ex(obj["new128"][law]["mean_root_delta_parent"])+33*ex(obj["old33"][law]["mean_root_delta_parent"]))/161
    norms={name:region(heads[name],heads["R"],H,choices["BP4"])["half_squared_head_norm_from_R"] for name in ("A3","BP4")}
    mean_gain={name:min(utility[name].values()) for name in utility}
    costdiff=ex(norms["BP4"])-ex(norms["A3"]);gaindiff=mean_gain["BP4"]-mean_gain["A3"]
    preference={"objective":"J_lambda=min_law mean_design161(V_model-V_parent)-lambda*||head_model-head_R||^2/2",
        "domain":"lambda>=0; two already-fixed endpoints; descriptive, never an acceptance or selection rule",
        "mean_improvements_by_law":{k:{l:exact(v) for l,v in row.items()} for k,row in utility.items()},
        "worst_law_mean_improvement":{k:exact(v) for k,v in mean_gain.items()},
        "half_squared_head_norm_from_R":norms,"BP4_minus_A3_utility":exact(gaindiff),
        "BP4_minus_A3_parameter_cost":exact(costdiff),
        "switch_lambda":exact(gaindiff/costdiff) if costdiff else None,
        "switch_meaning":"J_BP4-J_A3=utility_difference-lambda*parameter_cost_difference; no lambda chosen"}
    result={"status":"COMPLETE_FIXED_POSTHOC","scope":"Exposed161 frozen endpoints and frozen semantic sets; results cannot change candidates, gates, training or sampling",
        "F32_saved_score_queries":rows,"continuous_head_available":available,
        "continuous_numerical_queries":continuous,"descriptive_fixed_endpoint_preference":preference,
        "counts":COUNTS,"environment":{"python":platform.python_version(),"numpy":np.__version__,"machine":platform.machine()},
        "limits":["No new Actor, hidden extraction, policy DP, solver, optimizer, worlds or randomness.",
          "Two optional saved-H49 continuous head calculations are new forward arithmetic and are explicitly counted.",
          "Every finite score difference is exact as a difference of its stored float64 words; sigmoid real-function feasibility is not certified.",
          "A different safe winning action is distinguished from satisfying the original fixed witness comparisons.",
          "Passing a F32 2^-15 gate does not imply precast continuous 2^-14 feasibility.",
          "Different accumulated constraint problems preclude treating raw norm ratios as a fixed-problem optimizer gap.",
          "No outcome here revises the independently completed original audit."]}
    return result,numeric_arrays

def save(out,name,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (out/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {"path":name,"bytes":len(raw),"sha256":sha(raw)}
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);args=p.parse_args()
    out=Path(args.out).resolve()
    for path in (NEW,OLD,str(Path(AUDIT).parent)):
        need(not out.is_relative_to(Path(path).resolve()),"separate posthoc output")
    out.mkdir(parents=True,exist_ok=False);start=time.perf_counter();new=None;old=None;arrays={}
    try:
        new=Reader(NEW,NEW_MANIFEST,NEW_SHA)
        old=Reader(OLD,str(Path(OLD)/"SCIENTIFIC_OUTPUT_MANIFEST.json"),OLD_SHA)
        result,arrays=perform(new,old,out);code=0
    except BaseException as e:
        result={"status":"FAIL","error":repr(e),"traceback":traceback.format_exc(),"counts":COUNTS};code=1
    result["wall_seconds"]=time.perf_counter()-start;result["source_sha256"]=sha(Path(__file__).read_bytes())
    pins=[save(out,"RESULT.json",result)]
    pins.append(save(out,"READ_LEDGER.json",{"files":([] if new is None else new.ledger)+([] if old is None else old.ledger),
        "new_science_manifest_sha256":NEW_SHA,"old_science_manifest_sha256":OLD_SHA,"completed_audit_sha256":AUDIT_SHA}))
    if arrays:
        b=io.BytesIO();np.savez_compressed(b,**arrays);raw=b.getvalue()
        with (out/"CONTINUOUS_HEAD_SCORES.private.npz").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        pins.append({"path":"CONTINUOUS_HEAD_SCORES.private.npz","bytes":len(raw),"sha256":sha(raw)})
    if (out/"F32_CROSS_RESULTS.json").is_file():
        raw=(out/"F32_CROSS_RESULTS.json").read_bytes()
        pins.append({"path":"F32_CROSS_RESULTS.json","bytes":len(raw),"sha256":sha(raw)})
    save(out,"OUTPUT_MANIFEST.json",{"files":pins})
    print(json.dumps({"status":result["status"],"wall_seconds":result["wall_seconds"],"counts":COUNTS,"files":pins},sort_keys=True),flush=True)
    return code
if __name__=="__main__":raise SystemExit(main())
