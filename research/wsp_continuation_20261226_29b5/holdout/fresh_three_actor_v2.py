"""Prospective three-checkpoint evaluation: one frozen 128-pair fresh sample."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import argparse,gzip,hashlib,json,os,sys,time,traceback,types
LABELS=("e6","direct","adam")
LAWS=("learned","independent")
COHORTS=("iid","ood","pooled")
COMPARISONS=(("direct","e6"),("adam","e6"),("direct","adam"))
PAIRS=128
NAMESPACE="hepta-wsp-29b5/e6-safe-stop-three-arm-holdout-v1"
THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
SOURCE_FILES=("domain.py","policy_flow.py","empirical.py","evidence_io.py","actor_loader.py","actor_check.py","selection_contract.py","fp_environment.py","FENV_CONTRACT.private.json","reference/common.py","reference/original_loader.py","reference/original_ASSETS.json","reference/rn64_reference.py","reference/capture_head.py","reference/legacy_task.py","reference/joint_task.py","reference/joint_deploy.py","reference/graph.py")
PARENT={"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"}
DIRECT={"bytes":162021,"sha256":"1b557abbd3826a8e280da9d60c33cc42a731413f8c9fb244335344a61b33f3c7"}
ADAM={"bytes":162037,"sha256":"a4179b70d98ea810404622f44bbd3e5a71aba0f20babbbdd59e320ef46ff9488"}
LIMITS={"PCG64_constructor_attempts":256,"original_single_proposal_attempts":256,"original_rng_choice_calls":1536,"unique_physical_states":5461*256,"unique_augmented_states":32768*256,"policy_callback_attempts":3*5461*256,"positive_decision_visits":6*32768*256,"positive_flow_edge_visits":18*32768*256,"conditional_PMF_attempts":1536,"complete_conditional_PMFs":1536}
def need(ok,message):
    if not ok:raise ValueError(message)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def wire(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def read(path,identity=None):
    p=Path(path);need(p.is_absolute() and p.is_file() and not p.is_symlink(),"REGULAR_ABSOLUTE_INPUT")
    b=p.read_bytes();need(len(b)<=64<<20,"BOUNDED_INPUT")
    if identity is not None:need(pin(b)==identity,"PIN:"+str(p))
    return b
def put(path,raw):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(raw)
def module(name,raw,path):
    v=types.ModuleType(name);v.__file__=str(path);sys.modules[name]=v
    exec(compile(raw,str(path),"exec"),v.__dict__);return v
def budget(c):need(all(type(c[k]) is int and 0<=c[k]<=v for k,v in LIMITS.items()),"FROZEN_WORK_LIMIT")
def model_invariants(objects):
    p=objects["e6"];need(p["schema"]=="joint-policy-v1" and p["family"]=="renewal","ORIGINAL_E6")
    for label in LABELS[1:]:
        c=objects[label];need(set(c)==set(p),"COMPLETE_MODEL_FIELDS")
        for key in p:
            if key!="network":need(c[key]==p[key],"PROTECTED_FIELD:"+key)
        need(set(c["network"])==set(p["network"]),"NETWORK_FIELDS")
        for key in ("w1","b1"):need(c["network"][key]==p["network"][key],"ENCODER_UNCHANGED")
        need(c["network"]["w2"][3]==p["network"]["w2"][3] and c["network"]["b2"][3]==p["network"]["b2"][3],"BELIEF_UNCHANGED")
        d=[F(float(c["network"]["w2"][i][j]))-F(float(p["network"]["w2"][i][j])) for i in range(3) for j in range(48)]
        d += [F(float(c["network"]["b2"][i]))-F(float(p["network"]["b2"][i])) for i in range(3)]
        need(sum((v*v for v in d),F())<=1,"ACTUAL_STORED_DELTA_R1")
def prepare(request_path,output):
    start,wall=time.process_time(),time.monotonic();raw=read(request_path);r=json.loads(raw)
    need(r["pairs"]==PAIRS and r["namespace"]==NAMESPACE and set(r["models"])==set(LABELS),"FIXED_DESIGN")
    need({k:v["identity"] for k,v in r["models"].items()}=={"e6":PARENT,"direct":DIRECT,"adam":ADAM},"FROZEN_MODELS")
    modelraw={k:read(v["path"],v["identity"]) for k,v in r["models"].items()}
    model_invariants({k:json.loads(gzip.decompress(v)) for k,v in modelraw.items()})
    root=Path(r["source_root"]);source={n:pin(read(root/n)) for n in SOURCE_FILES}
    assets=json.loads(read(root/"reference/original_ASSETS.json"))
    for n,ident in assets["learned_sources"].items():read(root/"reference/assets/learned"/n,ident)
    read(root/"reference/assets/learned/generator.json",assets["generator"])
    statsraw=read(r["statistics"]["path"],r["statistics"]["identity"])
    st=module("prepare_stats",statsraw,r["statistics"]["path"]);stat_inputs={}
    for n,(sz,sha) in st.PINS.items():
        ident={"bytes":sz,"sha256":sha};read(Path(r["statistic_root"])/n,ident);stat_inputs[n]=ident
    need(st.POLICIES==LABELS and st.FAMILY_SIZE==9090 and st.LOG_UPPER==14,"STATISTIC_FAMILY")
    for n in ("root_protocol","statistics_qualification","direct_actor_result","adam_actor_result"):
        v=r[n];read(v["path"],v["identity"])
    f={"schema":"hepta.wsp.three-head-fresh-freeze.v1","request":r,"request_identity":pin(raw),
       "evaluator":pin(Path(__file__).read_bytes()),"sources":source,"learned_sources":assets["learned_sources"],
       "generator":assets["generator"],"evaluation_sources":assets["evaluation_sources"],"statistics_inputs":stat_inputs,
       "model_pins":{k:pin(v) for k,v in modelraw.items()},"models_and_analysis_frozen_before_truth_or_entropy":True,
       "entropy_acquisitions":0,"truth_numeric_file_reads":0,"new_world_or_Actor_calls":0,"old_holdout_reads":0,
       "CPU_seconds":time.process_time()-start,"wall_seconds":time.monotonic()-wall}
    identity=put(output,wire(f));print(json.dumps({"phase":"PREPARED","output":str(output),"identity":identity}),flush=True)
class CountedRng:
    def __init__(self,rng):self.rng,self.calls=rng,0
    def choice(self,*a,**kw):self.calls+=1;return self.rng.choice(*a,**kw)
class ThreeActualPolicy:
    def __init__(self,np,actors,legal,choose,check,contract,fenv,controls,counts):
        self.np,self.actors,self.legal,self.choose,self.check,self.contract=np,actors,legal,choose,check,contract
        self.fenv,self.controls,self.counts=fenv,controls,counts;self.rows=[]
        self.pins={l:{k:pin(v.tobytes(order="C")) for k,v in a.network.items()} for l,a in actors.items()}
    def __call__(self,label,public,state,mask,state_key):
        need(label in LABELS and self.legal(public,state)==mask and wire(state)==state_key,"MODEL_INPUT")
        actor=self.actors[label]
        need(all(pin(v.tobytes(order="C"))==self.pins[label][k] for k,v in actor.network.items()),"FROZEN_NETWORK_WORDS")
        before=self.fenv.observe();need(before["controls"]==self.controls,"FENV_BEFORE")
        pr,sr=wire(public),wire(state);self.counts[label+"_full_Actor_predict_attempts"]+=1;budget(self.counts)
        prediction=actor.predict(public,state);self.counts[label+"_full_Actor_predict_returns"]+=1
        after=self.fenv.observe();need(after["controls"]==self.controls,"FENV_AFTER")
        raw=self.check.prediction_bytes(prediction);legal=tuple(i for i,v in enumerate(mask) if v)
        action=self.choose(prediction,mask);exact=self.contract.exact_argmax(self.contract.words(raw["q6"],6),legal)
        need(type(action) is int and action==exact and mask[action],"ORIGINAL_ARGMAX")
        need(wire(public)==pr and wire(state)==sr,"MODEL_INPUTS_UNCHANGED")
        self.rows.append({"label":label,"public":pin(pr),"state":pin(sr),"tick":state["tick"],
          "legal":list(legal),"action":action,"prediction_f64le_hex":{k:v.hex() for k,v in raw.items()},
          "fenv_before":before,"fenv_after":after,"original_full_predict":True,"no_law_or_exact_fee_model_input":True})
        return action
    def take(self):v,self.rows=self.rows,[];return v
def pooled_report(pools,same):
    rows={key:p.report() for key,p in pools.items()};diff=[]
    for c in COHORTS:
        for law in LAWS:
            for ca,pa in COMPARISONS:
                p,ch=rows[c,law,pa],rows[c,law,ca];iv={}
                for k in ("mean","risk","calls"):
                    pl,pu=map(F,p[k]);cl,cu=map(F,ch[k]);lo,hi=(cl-pu,cu-pl) if k=="mean" else (pl-cu,pu-cl)
                    if same[c,law,ca,pa]["calls" if k=="calls" else "payoff"]:lo=hi=F()
                    iv[k]=(lo,hi)
                iv["J"]=tuple(iv["mean"][i]+iv["risk"][i]/4+iv["calls"][i]/100 for i in (0,1))
                diff.append({"cohort":c,"law":law,"candidate":ca,"parent":pa,
                    "improvement_intervals":{k:list(map(str,v)) for k,v in iv.items()},"display":{k:list(map(float,v)) for k,v in iv.items()},
                    "empirical_joint_pass":all(iv[k][0]>=0 for k in ("mean","risk","calls")) and iv["J"][0]>0,
                    "identity":same[c,law,ca,pa],"population_confidence_interval":False})
    return {"schema":"hepta.wsp.three-head-pooled-enclosures.v1","pairs":PAIRS,
       "rows":[{"cohort":c,"law":law,"label":l,**v} for (c,law,l),v in rows.items()],"differences":diff,"production_eligible":False}

def run(freeze_path,outdir):
    start,wall=time.process_time(),time.monotonic();fr=read(freeze_path);f=json.loads(fr);r=f["request"]
    need(f["evaluator"]==pin(Path(__file__).read_bytes()),"EXECUTED_SOURCE")
    need(r["pairs"]==PAIRS and r["namespace"]==NAMESPACE and set(r["models"])==set(LABELS),"FIXED_RUN_REQUEST")
    need(all(os.environ.get(k)=="1" for k in THREAD_KEYS),"SINGLE_THREAD_ENV")
    root=Path(r["source_root"]);source={n:read(root/n,ident) for n,ident in f["sources"].items()}
    for n in ("root_protocol","statistics_qualification","direct_actor_result","adam_actor_result"):
        v=r[n];read(v["path"],v["identity"])
    rawmodels={k:read(v["path"],v["identity"]) for k,v in r["models"].items()}
    objects={k:json.loads(gzip.decompress(v)) for k,v in rawmodels.items()};model_invariants(objects)
    guard=module("evidence_io",source["evidence_io.py"],root/"evidence_io.py")
    domain=module("domain",source["domain.py"],root/"domain.py")
    domain.LABELS,domain.PAIRS,domain.WORLDS=LABELS,PAIRS,256
    mods={};ordered=(("common","reference/common.py"),("original_loader","reference/original_loader.py"),
       ("rn64_reference","reference/rn64_reference.py"),("selection_contract","selection_contract.py"),
       ("capture_head","reference/capture_head.py"),("actor_loader","actor_loader.py"),("actor_check","actor_check.py"),
       ("fp_environment","fp_environment.py"),("policy_flow","policy_flow.py"),("empirical","empirical.py"))
    for name,path in ordered:mods[name]=module(name,source[path],root/path)
    sr=read(r["statistics"]["path"],r["statistics"]["identity"]);statsmod=module("frozen_head_statistics",sr,r["statistics"]["path"])
    outdir=Path(outdir);outdir.mkdir(parents=True,exist_ok=False,mode=0o700)
    out=guard.Artifacts(outdir,total=256<<20,per_file=64<<20);counts=Counter();clocks={};failure=None
    result={"schema":"hepta.wsp.three-head-fresh-result.v1","passed":False,"production_eligible":False,
        "freeze":pin(fr),"models":f["model_pins"],"old_holdout_reads":0,"old_TRAIN_observation_reads":0,
        "checkpoint_writes":0,"model_updates":0,"entropy_acquisitions":0}
    actors=fingerprints=fenv=independent=controls=None
    import numpy as np
    try:
        out.put_json("FROZEN_BINDING.private.json",f)
        assets=json.loads(source["reference/original_ASSETS.json"])
        interfaces=mods["original_loader"].load_learned(np,root/"reference/assets/learned",assets["learned_sources"],assets["generator"])
        loader=mods["actor_loader"];Policy,legal,argmax,capsule=loader.load(np,{n:source["reference/"+n] for n in loader.PINS},counts)
        actors={label:Policy(objects[label]) for label in LABELS};check=mods["actor_check"]
        fingerprints={l:check.actor_fingerprint(np,a) for l,a in actors.items()}
        out.put_json("ACTOR_IDENTITIES_BEFORE.private.json",fingerprints);out.put_json("ACTOR_SOURCE_CAPSULE.json",capsule)
        fc=json.loads(source["FENV_CONTRACT.private.json"]);fenv=mods["fp_environment"].ReadOnlyFenv(guard,fc,counts)
        fb=fenv.observe();controls=fb["controls"]
        numeric={"python":sys.version,"executable":sys.executable,"numpy":np.__version__,
          "float_info":{k:getattr(sys.float_info,k) for k in ("radix","mant_dig","min_exp","max_exp","rounds")},
          "thread_environment":{k:os.environ[k] for k in THREAD_KEYS},"fenv":fb}
        binaries={str(Path(sys.executable).resolve()),str(Path(np._core._multiarray_umath.__file__).resolve())}
        try:
            import threadpoolctl
            numeric["threadpools"]=threadpoolctl.threadpool_info()
            need(all(p["num_threads"]==1 for p in numeric["threadpools"]),"OBSERVED_SINGLE_THREADS")
            binaries.update(p["filepath"] for p in numeric["threadpools"])
        except ImportError:numeric["threadpoolctl_available"]=False
        numeric["binary_identities"]={p:pin(read(p)) for p in sorted(binaries)}
        out.put_json("NUMERIC_PROFILE_BEFORE.private.json",numeric)
        stats=statsmod.FrozenHeadPairStatistics(Path(r["statistic_root"]),expected_pairs=PAIRS,
            evidence_scope="prospective-fixed-pairs-external-provenance-required",candidate_eta="1",
            candidate_bindings={k:f["model_pins"][k] for k in ("direct","adam")})
        out.put_json("STATISTICAL_BINDING.json",stats.binding)
        pools={(c,law,l):mods["empirical"].Pool(PAIRS if c!="pooled" else 256,stats.upper[c],counts)
            for c in COHORTS for law in LAWS for l in LABELS}
        same={(c,law,ca,pa):{"payoff":True,"calls":True} for c in COHORTS for law in LAWS for ca,pa in COMPARISONS}
        seal=wire({"stage":"candidates_frozen","selection_law":"learned","models":f["model_pins"],
            "freeze":pin(fr),"statistics":r["statistics"]["identity"],"new_entropy_acquisitions_so_far":0})
        out.put("CANDIDATES_BEFORE_TRUTH_AND_ENTROPY.private.json",seal)
        independent=mods["original_loader"].load_independent_tables(np,interfaces,actors["e6"],
            Path(r["evaluation_root"]),assets["evaluation_sources"],seal,pin(seal))
        counts["independent_saved_table_loads"]+=1
        out.put_json("ENTROPY_INTENT.private.json",{"schema":"hepta.wsp.entropy-intent.v1","bytes":4096,
            "pairs":128,"source":"os.urandom","namespace":NAMESPACE,"freeze":pin(fr),"models":f["model_pins"],
            "randomness_is_external_assumption":True,"retry":False,"seed_or_world_redraw":False,"duplicates_retained":True})
        counts["entropy_acquisition_attempts"]+=1;tape=os.urandom(4096);counts["entropy_acquisition_returns"]+=1
        need(len(tape)==4096,"COMPLETE_ENTROPY");tapeid=out.put("ENTROPY.private.bin",tape);result["entropy_acquisitions"]=1
        out.put_json("ENTROPY_RETAINED.private.json",{"identity":tapeid,"freeze":pin(fr)})
        proposals=[];seen=set();gc,gw=time.process_time(),time.monotonic()
        for index in range(PAIRS):
            for offset,split in enumerate(("iid","ood")):
                pos=2*index+offset;seed=int.from_bytes(tape[16*pos:16*(pos+1)],"big")
                counts["PCG64_constructor_attempts"]+=1;generator=np.random.default_rng(seed)
                need(type(generator.bit_generator) is np.random.PCG64,"FIXED_PCG64");rng=CountedRng(generator)
                dom=interfaces.ctx.protocol["train_domain" if split=="iid" else "ood_domain"]
                counts["original_single_proposal_attempts"]+=1
                try:public=interfaces.draw({"namespace":NAMESPACE,"prior_distances":interfaces.ctx.protocol["prior_distances"]},interfaces.ctx,dom,rng,split,index)
                finally:counts["original_rng_choice_calls"]+=rng.calls
                counts["original_single_proposal_returns"]+=1
                need(rng.calls==6 and public["id"]==NAMESPACE+"/"+split+"/"+str(index),"ORIGINAL_SIX_CHOICES")
                sig=hashlib.sha256(interfaces.signature(public).encode()).hexdigest()
                row={"split":split,"index":index,"pair_id":index,"tape_block":pos,"public":public,
                    "signature_sha256":sig,"duplicate_in_current_sample":sig in seen,"historical_uniqueness_checked":False}
                out.put_json("proposals/"+split+"/"+f"{index:04d}"+".json",row);proposals.append(row);seen.add(sig);budget(counts)
        need(len(proposals)==256 and counts["original_rng_choice_calls"]==1536,"NO_REDRAW")
        clocks["sampling"]={"CPU_seconds":time.process_time()-gc,"wall_seconds":time.monotonic()-gw}
        out.put_json("SAMPLING.private.json",{"pairs":128,"worlds":256,"entropy":tapeid,"namespace":NAMESPACE,
            "original_proposal":interfaces.proposal_identity,"duplicates_retained":len(proposals)-len(seen),
            "choice_calls":1536,"entropy_is_external_assumption":True,"independent_unit":"IID/OOD index pair","seed_or_world_redraws":0})
        callback=ThreeActualPolicy(np,actors,legal,argmax,check,mods["selection_contract"],fenv,controls,counts)

        for index in range(PAIRS):
            pair={}
            for offset,split in enumerate(("iid","ood")):
                row=proposals[2*index+offset];need(row["pair_id"]==index and row["split"]==split,"PAIR_ORDER")
                out.progress({"phase":"WORLD_INTENT","index":index,"split":split,"counts":dict(counts)})
                wc,ww=time.process_time(),time.monotonic()
                world=mods["policy_flow"].ReachableOriginalPolicy(row["public"],interfaces,actors["e6"],independent,callback,counts,budget)
                values={law:{l:world.evaluate(law,l) for l in LABELS} for law in LAWS}
                record={"schema":"hepta.wsp.three-head-world-pmfs.v1","name":row["public"]["id"],
                    "split":split,"index":index,"pair_id":index,"public":row["public"],"models":f["model_pins"],
                    "laws":{law:{l:domain.distribution_wire(v) for l,v in arms.items()} for law,arms in values.items()}}
                marginal={"name":record["name"],"split":split,"index":index,"laws":{}}
                for law in LAWS:
                    marginal["laws"][law]={}
                    for l in LABELS:
                        item=record["laws"][law][l];domain.parsed_distribution(item,stats.upper[split])
                        marginal["laws"][law][l]={k:item[k] for k in ("payoff","mean","calls","fees","completion")}
                    for c in (split,"pooled"):
                        for l in LABELS:pools[c,law,l].add((split,index),values[law][l])
                        for ca,pa in COMPARISONS:
                            for key in ("payoff","calls"):same[c,law,ca,pa][key] &= values[law][ca][key]==values[law][pa][key]
                pair[split]=marginal;suffix=split+"/"+f"{index:04d}"
                out.gzip_lines("worlds/"+suffix+".jsonl.gz",[record])
                out.gzip_lines("states/"+suffix+".jsonl.gz",[{"state":v,"identity":pin(k)} for k,v in sorted(world.states.items())])
                out.gzip_lines("actions/"+suffix+".jsonl.gz",callback.take());counts["fresh_worlds_complete"]+=1
                clocks["world_CPU_seconds"]=clocks.get("world_CPU_seconds",0.)+time.process_time()-wc
                clocks["world_wall_seconds"]=clocks.get("world_wall_seconds",0.)+time.monotonic()-ww
                out.progress({"phase":"WORLD_COMPLETE","index":index,"split":split,"counts":dict(counts)})
            sc,sw=time.process_time(),time.monotonic();stats.accumulate_pair(index,pair["iid"],pair["ood"]);counts["paired_statistics_updates"]+=1
            clocks["statistics_CPU_seconds"]=clocks.get("statistics_CPU_seconds",0.)+time.process_time()-sc
            clocks["statistics_wall_seconds"]=clocks.get("statistics_wall_seconds",0.)+time.monotonic()-sw
            if (index+1)%16==0:print(json.dumps({"phase":"PAIR_COMPLETE","pairs":index+1,"counts":dict(counts),"CPU_seconds":time.process_time()-start}),flush=True)
        need(counts["fresh_worlds_complete"]==256 and counts["complete_conditional_PMFs"]==1536 and counts["paired_statistics_updates"]==128,"COMPLETE_FIXED_SAMPLE")
        report=stats.report();empirical=pooled_report(pools,same)
        out.put_json("PAIRED_STATISTICS.json",report);out.put_json("EMPIRICAL_POOLED_ENCLOSURES.json",empirical)
        out.put_json("MOMENTS.private.json",{k:v.record() for k,v in stats.moments.items()})
        result.update(passed=True,pairs=128,worlds=256,complete_conditional_PMFs=1536,statistics_binding=pin(stats._binding_bytes),
            sampling_entropy=tapeid,declared_source_law_audit=dict(interfaces.checked_audit),
            population_claim_requires_sampling_and_environment_provenance=True,no_population_pass_inferred_from_training=True)
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc(limit=20)}
        result["passed"]=False;result["failure"]=failure
    finally:
        try:
            if actors is not None and fingerprints is not None:
                after={k:mods["actor_check"].actor_fingerprint(np,a) for k,a in actors.items()}
                need(wire(after)==wire(fingerprints),"THREE_ACTORS_UNCHANGED");out.put_json("ACTOR_IDENTITIES_AFTER.private.json",after)
            for n,ident in f["sources"].items():read(root/n,ident)
            for n,ident in f["learned_sources"].items():read(root/"reference/assets/learned"/n,ident)
            read(root/"reference/assets/learned/generator.json",f["generator"])
            for n in ("root_protocol","statistics_qualification","direct_actor_result","adam_actor_result"):
                item=r[n];read(item["path"],item["identity"])
            for p,ident in numeric["binary_identities"].items():read(p,ident)
            for l,item in r["models"].items():read(item["path"],item["identity"])
            if fenv is not None and controls is not None:
                fa=fenv.observe();need(fa["controls"]==controls,"FINAL_FLOAT_CONTROLS");out.put_json("FLOAT_CONTROLS_AFTER.private.json",fa)
            for n,ident in f["statistics_inputs"].items():read(Path(r["statistic_root"])/n,ident)
            read(r["statistics"]["path"],r["statistics"]["identity"])
            if independent is not None:
                for n,ident in f["evaluation_sources"].items():read(Path(r["evaluation_root"])/n,ident)
            result["all_bound_input_bytes_and_models_unchanged"]=True
        except BaseException as exc:
            result["passed"]=False;result["finalization_failure"]={"type":type(exc).__name__,"message":str(exc)}
        result.update(counts=dict(counts),clocks=clocks,CPU_seconds=time.process_time()-start,wall_seconds=time.monotonic()-wall)
        out.put_json("RESULT.private.json",result);files=out.finish()
        put(outdir/"OUTPUT_MANIFEST.private.json",wire({"files":files,"result":pin(read(outdir/"RESULT.private.json"))}))
    print(json.dumps({"phase":"COMPLETE","passed":result["passed"],"output":str(outdir),"counts":dict(counts),
        "CPU_seconds":result["CPU_seconds"],"wall_seconds":result["wall_seconds"],"failure":failure}),flush=True)
    need(result["passed"],"FRESH_EVALUATION_INCOMPLETE")
def main():
    p=argparse.ArgumentParser();p.add_argument("--prepare",type=Path);p.add_argument("--freeze",type=Path)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args();need(bool(a.prepare)^bool(a.freeze),"ONE_MODE")
    if a.prepare:prepare(a.prepare,a.output)
    else:run(a.freeze,a.output)
if __name__=="__main__":main()
