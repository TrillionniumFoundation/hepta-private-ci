"""One bounded real retained-checkpoint finite-bias experiment.

Source/parameter/input identities are admitted before use. Original models,
captured arrays and production state are never opened for writing.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
import hashlib,json,math,os,resource,signal,struct,sys,time,traceback

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"vendor"))
sys.path.insert(0,str(HERE))
from common import need,parse,read,canonical,identity,OriginalInputs,Evidence
from projection import prepare_parent,verify_prepared,SHAPES,PARENT,project_words,network_identity
from capture_io import parent,load_world
from input_binding import admit_capture,prepare_law,LAWS
from numeric_profile import numeric_profile
from runtime_binding import verify as verify_runtime_binding
from cb_audit import WORLDS,TOTAL,CLASSES,MEMBERSHIP_SHA,belief_key,add_record
from route_t6 import route_t6
from exact_sweep import RootSweep
from finite_bias import candidate_pool,output,policy,calibrate,choose,word,unsigned,legal
from objective import summarize_primary
from shadow_cycle import cycle as shadow_cycle

ORIGINAL_OUTPUT=Path("/home/qian-qi/wsp_belief_projection_t6_actual_20261215_5177_v1/actual_attempt_v1/evidence")
OUT=Path("/home/qian-qi/wsp-r22-t6-common-bias-ef7f2d66edc9-v1/evidence")
THREADS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
def old_row(old,i):
    return {"q":old["scores"]["A"][i],"belief":old["returned_belief"]["A"][i],
            "logit":old["returned_logit"]["A"][i]}
def root_view(r):
    return {k:r[k] for k in ("delta_primary_exact","risk_delta")}
def policy_digest(worlds,actions):
    h=hashlib.sha256()
    for w in worlds:
        a=list(w["old"]["actions"]["A"])
        for i,s in enumerate(w["states"]):
            if s["tick"]==6:a[i]=actions[w["class_ids"][i]]
        h.update(struct.pack("<"+str(len(a))+"q",*a))
    return h.hexdigest()
def verify_source():
    lock=parse((HERE/"SOURCE_LOCK.json").read_bytes())
    for name,pin in lock["files"].items():
        q=Path(name)
        need(not q.is_absolute() and ".." not in q.parts,"bounded source member")
        need(identity((HERE/q).read_bytes())==pin,"exact frozen source "+name)
    return identity((HERE/"SOURCE_LOCK.json").read_bytes())
def main():
    start=time.monotonic();cpu=time.process_time();os.umask(0o077)
    sys.set_int_max_str_digits(10000)
    protocol=parse((HERE/"PROTOCOL_FROZEN.json").read_bytes())
    need(identity((HERE/"PROTOCOL_FROZEN.json").read_bytes())==
       {"bytes":5787,"sha256":"7f2a2d68df11b48fdaf0221541ef19cb219c59a836f335c7c6699fdb229f3874"},
       "pre-data science protocol")
    os.sched_setaffinity(0,{0})
    need(os.sched_getaffinity(0)=={0} and all(os.environ.get(k)=="1" for k in THREADS),
         "fixed original CPU/thread numeric execution")
    for item,want in ((resource.RLIMIT_AS,(1610612736,1610612736)),
                      (resource.RLIMIT_CPU,(660,680)),(resource.RLIMIT_FSIZE,(16777216,16777216)),
                      (resource.RLIMIT_CORE,(0,0))):
        old=resource.getrlimit(item)
        need(old[1]==resource.RLIM_INFINITY or old[1]>=want[1],"do not raise inherited finite hard limit")
        resource.setrlimit(item,want)
    def alarm(*_):raise TimeoutError("frozen700-second finalization alarm")
    signal.signal(signal.SIGALRM,alarm);signal.alarm(700)
    def check():
        need(time.monotonic()-start<=650,"frozen650-second scientific wall cap")
    need(os.statvfs(OUT.parent).f_bavail*os.statvfs(OUT.parent).f_frsize>=536870912,"free disk reserve")
    c=defaultdict(int);e=None;last="entry"
    try:
        source=verify_source();e=Evidence(OUT)
        e.save("STARTED.json",{"source_lock":source,"protocol":identity((HERE/"PROTOCOL_FROZEN.json").read_bytes()),
            "new_holdout":False,"original_data_writes":0,"production_writes":0})
        qualification=parse((HERE/"SWEEP_QUALIFICATION.json").read_bytes())
        need(qualification["status"]=="PASS" and qualification["independent_original_full_law_replays"]==384,
             "prior completed exact-sweep qualification")
        shadow_qualification=parse((HERE/"SHADOW_QUALIFICATION.json").read_bytes())
        need(shadow_qualification["status"]=="PASS" and shadow_qualification["count"]==6 and
             shadow_qualification["normal_and_ordinary_failure_restore"]==4 and
             shadow_qualification["unknown_image_refusals"]==2,
             "prior completed owned-shadow fault qualification")
        binding=parse((HERE/"vendor/RUNTIME_BINDING.json").read_bytes())
        e.save("RUNTIME_ADMISSION.json",verify_runtime_binding(HERE/"vendor",binding,c))
        pins=parse((HERE/"vendor/INPUT_PINS.json").read_bytes())
        paths=parse((HERE/"vendor/ROLE_PATHS.json").read_bytes())
        opins=parse((HERE/"vendor/PROJECTED_OUTPUT_PINS.json").read_bytes())["files"]
        def original(name):
            c["projected_original_reads"]+=1
            return read(str(ORIGINAL_OUTPUT/name),opins[name],16777216)
        def original_json(name):return parse(original(name))
        last="retained all-role admission"
        reader=OriginalInputs(paths,pins,c,check)
        hrows,xrows,admission=admit_capture(reader,pins,HERE/"vendor",binding)
        e.save("ORIGINAL_CAPTURE_ADMISSION.json",admission)
        old_cb=original_json("CB_INPUT_AND_IDENTITY_GATE.json")
        old_outputs=original_json("CB_OUTPUT_AUDIT.json")
        need(old_cb["status"]=="ALL_INPUT_CB_AND_FORK_IDENTITY_GATES_PASS" and
             old_cb["membership_SHA256"]==MEMBERSHIP_SHA and old_cb["rows"]==TOTAL and
             old_outputs["modes"]["PROJECTED_BELIEF"]["same_CB_word_invariance"],
             "original complete CB and actual control gates")
        old_bg=original_json("BASELINE_ROOT_GATE.json")
        need(old_bg["baseline_root_reconstructions"]==64,"original baseline root gate")
        old_objective=original_json("OBJECTIVE_GATE.json")
        original_numeric=original_json("NUMERIC_PROFILE_BEFORE.json")
        need(original_numeric==original_json("NUMERIC_PROFILE_AFTER.json")==binding["numeric_profile"]["numerical_contract"],
             "original completed numeric profile")
        model=parent(reader.take("parent_gzip",False),PARENT,c)
        import numpy as np
        before=numeric_profile(np,binding["numeric_profile"])
        e.save("NUMERIC_PROFILE_BEFORE.json",before)
        prepared=prepare_parent(np,model);net=prepared["projected"]
        original_head=original("private/projected_HEAD.f64")
        need(b"".join(net[k].tobytes(order="C") for k in SHAPES)==original_head and
             prepared["receipt"]==original_json("BRANCH_PREPARATION.json"),
             "whole retained projected branch reconstructed from fixed parent")
        base=float(net["b2"][3]);need(legal(base,base),"finite original bias")
        classes={};prefixes={};all_prefixes={};ledger=hashlib.sha256()
        add_record(ledger,{"tag":"belief-information-membership-v1"})
        worlds=[];state_count=0;cached_control_records=[]
        for world in WORLDS:
            check();last="original hidden and pre-bias "+world
            x,old,summary=load_world(reader,world,c,check);n=len(x["states"])
            hraw=reader.take(world+"/H49",False);xraw=reader.take(world+"/X85",False)
            need(len(hraw)==n*392 and len(xraw)==n*680 and
                 hrows[world]["state_order_sha256"]==summary["state_order_sha256"]==
                    xrows[world]["state_order_sha256"],"original state and captured row alignment")
            prefix="private/"+world+"/PROJECTED_BELIEF"
            hh=original(prefix+".hidden48.f64")
            bz=original(prefix+".branch_p_z.f64")
            rq=original(prefix+".routed_q6_p_z.f64")
            aa=original(prefix+".actions.i64")
            need((len(hh),len(bz),len(rq),len(aa))==(n*384,n*16,n*64,n*8),"complete original projected arrays")
            ids=[];trows=np.empty((n,4),dtype="<f8",order="C")
            for i,s in enumerate(x["states"]):
                if i%32==0:check()
                raw=xraw[i*680:(i+1)*680]
                key=belief_key(x["public"],s,PARENT["sha256"])
                projected=project_words(raw)
                hidden_words=hh[i*384:(i+1)*384]
                hidden=np.frombuffer(hidden_words,dtype="<f8").copy(order="C")
                need(hidden.shape==(48,) and np.isfinite(hidden).all(),"retained finite projected hidden")
                t4=net["w2"] @ hidden;c["prebias_matmult_4x48"]+=1
                need(t4.shape==(4,) and np.isfinite(t4).all(),"full4x48 pre-bias")
                trows[i]=t4
                cid=len(classes) if key not in classes else classes[key]["cid"]
                record=classes.setdefault(key,{"cid":cid,"projected":projected,
                            "hidden":hidden_words,"t4":t4.tobytes(order="C")})
                need(record["projected"]==projected and record["hidden"]==hidden_words and
                     record["t4"]==t4.tobytes(order="C"),"same CB input hidden and prebias words")
                ids.append(cid)
                all_prefixes.setdefault(cid,t4.copy(order="C"))
                if s["tick"]==6:prefixes.setdefault(cid,t4.copy(order="C"))
                add_record(ledger,[hashlib.sha256(key).hexdigest(),[world,i]])
                p,z=output(np,t4,net["b2"],base)
                need(struct.pack("<2d",p,z)==bz[i*16:(i+1)*16],"complete original projected probability/logit")
                branch={"mode":"PROJECTED_BELIEF","belief":p,"logit":z}
                routed=route_t6(old_row(old,i),branch,s["tick"],x["masks"][i])
                need(struct.pack("<8d",*routed["scores"],routed["routed_belief"],routed["routed_logit"])==
                     rq[i*64:(i+1)*64] and struct.pack("<q",routed["action"])==aa[i*8:(i+1)*8],
                     "complete original projected route and action words")
                c["original_projected_word_rows"]+=1
            laws={}
            for law in LAWS:
                data,result=prepare_law(reader,world,law,x,old,summary,c,check)
                laws[law]=data
            worlds.append({"world":world,"states":x["states"],"masks":x["masks"],"class_ids":ids,
                "old":{"scores":{"A":old["scores"]["A"]},"actions":{"A":old["actions"]["A"]},
                       "returned_belief":{"A":old["returned_belief"]["A"]},
                       "returned_logit":{"A":old["returned_logit"]["A"]}},
                "laws":laws,"hidden_words":hh,"prebias":trows})
            state_count+=n
        reader.finish(pins)
        need(state_count==TOTAL and len(classes)==CLASSES and ledger.hexdigest()==MEMBERSHIP_SHA and
             c["prebias_matmult_4x48"]==TOTAL and c["original_projected_word_rows"]==TOTAL and
             c["baseline_root_reconstructions_completed"]==64,"complete new no-first-layer admission")
        e.save("PREBIAS_AND_CLASS_ADMISSION.json",{"rows":state_count,"classes":len(classes),
            "terminal_classes":len(prefixes),"membership_sha256":ledger.hexdigest(),
            "prebias_matmult_4x48":c["prebias_matmult_4x48"],"cached_projected_words_all_match":True,
            "new_first_layer_calls":0,"new_encoder_calls":0,"new_DP_calls":0,"base_bias_word_le":word(base).hex(),
            "prebias_worlds":{w["world"]:identity(w["prebias"].tobytes(order="C")) for w in worlds}})
        # The pool generator receives features and base bias only, never labels or risk.
        pool=candidate_pool(np,base,prefixes);e.save("CANDIDATE_POOL.json",pool)
        last="exact whole-root finite sweep"
        sweep=RootSweep(worlds)
        original_actions,_=policy(np,prefixes,net["b2"],base,c)
        sweep.set_policy(original_actions)
        old_records=sweep.validate_original(check);c["independent_original_replays"]+=64
        previous=parse((HERE/"vendor/REFERENCE_PROJECTED_RESULTS.json").read_bytes())
        by={(r["world"],r["law"]):r["result"] for r in previous["records"]}
        for r in old_records:
            old_result=by[(r["world"],r["law"])]
            need(root_view(r["result"])==root_view(old_result),"new engine equals all64 original projected root deltas")
        need(sweep.summary()==old_objective==previous["objective"],"unchanged projected control exactly matches original failure")
        e.save("UNCHANGED_PROJECTED_CONTROL.json",{"gate":sweep.summary(),"records":old_records})
        candidates=[];previous_rank=None;rank={4:0,0:1,5:2};first_time=time.monotonic();first_cpu=time.process_time()
        policy_repetitions=0;seen_policies={}
        for item in pool["rows"]:
            check();last="finite bias candidate "+str(item["index"])
            b=item["bias"];actions,_=policy(np,prefixes,net["b2"],b,c)
            ranks={cid:rank[a] for cid,a in actions.items()}
            if previous_rank is not None:
                need(all(ranks[cid]>=previous_rank[cid] for cid in ranks),
                     "actual decoded monotonicity on the executed finite pool")
            previous_rank=ranks
            ph=policy_digest(worlds,actions)
            if ph in seen_policies:policy_repetitions+=1
            touched=sweep.set_policy(actions);gate=sweep.summary()
            if ph in seen_policies:need(gate==seen_policies[ph],"identical full actions have identical objective")
            seen_policies[ph]=gate
            detail={"bias":b,"word_le":item["word_le"],"delta_exact":item["delta_exact"],
                "policy_sha256":ph,"gate":gate,"root_deltas":[
                    {"world":r["world"],"law":r["law"],"delta_primary_exact":r["result"]["delta_primary_exact"],
                     "lower_CVaR5_delta_exact":r["result"]["risk_delta"]["lower_CVaR_5_percent"],
                     "negative_probability_delta_exact":r["result"]["risk_delta"]["negative_probability"],
                     "ES0_delta_exact":r["result"]["risk_delta"]["expected_shortfall_at_zero"]}
                    for r in sweep.records()]}
            name="candidates/"+str(item["index"]).zfill(4)+".json"
            pin=e.save(name,detail)
            candidates.append({**item,"gate":gate,"policy_sha256":ph,
                "changed_roots_this_step":len(touched),"detail":{"path":name,**pin}})
            c["primary_candidates_completed"]+=1
        finite_cost={"wall_seconds":time.monotonic()-first_time,"cpu_seconds":time.process_time()-first_cpu,
                     "unique_full_policies":len(seen_policies),"duplicate_full_policies":policy_repetitions,
                     "component_updates":sweep.component_updates,"risk_metric_recomputations":sweep.metrics_calls}
        selected=choose(candidates,base)
        e.save("FINITE_SELECTION.json",{"selected":selected,"pool_size":len(candidates),
            "passing_candidates":sum(r["gate"]["development_gate"] for r in candidates),
            "all_candidates":candidates,"cost":finite_cost,
            "fallback_if_none":"Original A; projected baseline is not an acceptable fallback"})
        last="matched scalar calibration controls"
        controls=calibrate(np,prefixes,net["b2"],base,worlds,c,check)
        e.save("CALIBRATION_CONTROLS.json",controls)
        arms=[("BCE_CLOSED",controls["closed"]["bias"]),("BCE_ADAM",controls["Adam"]["bias"])]
        if selected is not None:arms.insert(0,("FINITE_NDU_SELECTED",selected["bias"]))
        actual=[]
        for name,b in arms:
            check();last="serialized actual replay "+name
            need(legal(base,b),"candidate exact domain")
            candidate=original_head[:-8]+word(b)
            need(len(candidate)==34592 and candidate[:-8]==original_head[:-8],"only b2[3] may change")
            pin=e.raw("checkpoints/"+name+".HEAD.f64",candidate)
            path=e.path/"checkpoints"/(name+".HEAD.f64")
            back=read(str(path),pin,65536);need(back==candidate,"whole serialized candidate readback")
            # Parse the full serialized branch; do not patch only a cached logit.
            parsed={};offset=0
            for key,shape in SHAPES.items():
                count=math.prod(shape);parsed[key]=np.frombuffer(back[offset:offset+count*8],
                     dtype="<f8").copy(order="C").reshape(shape);offset+=count*8
            need(offset==34592 and all(parsed[k].tobytes(order="C")==net[k].tobytes(order="C")
                  for k in ("w1","b1","w2")) and
                 parsed["b2"][:3].tobytes()==net["b2"][:3].tobytes(),"serialized immutable tensors")
            expected_actions,_=policy(np,prefixes,net["b2"],b,c)
            h=hashlib.sha256();rows=0;stops=0;changed=0
            for w in worlds:
                row_actions=[]
                for i,s in enumerate(w["states"]):
                    if i%64==0:check()
                    hidden=np.frombuffer(w["hidden_words"][i*384:(i+1)*384],dtype="<f8").copy(order="C")
                    t4=parsed["w2"] @ hidden;c["serialized_validation_matmult_4x48"]+=1
                    need(t4.tobytes()==w["prebias"][i].tobytes(),"actual serialized pre-bias equality")
                    p,z=output(np,t4,parsed["b2"],b)
                    branch={"mode":"PROJECTED_BELIEF","belief":p,"logit":z}
                    route=route_t6(old_row(w["old"],i),branch,s["tick"],w["masks"][i])
                    want=expected_actions[w["class_ids"][i]] if s["tick"]==6 else w["old"]["actions"]["A"][i]
                    need(route["action"]==want,"serialized actual route equals selected finite policy")
                    row_actions.append(route["action"]);rows+=1
                    stops+=s["tick"]==6 and route["action"]==0
                    changed+=route["action"]!=w["old"]["actions"]["A"][i]
                h.update(struct.pack("<"+str(len(row_actions))+"q",*row_actions))
            need(rows==TOTAL and h.hexdigest()==policy_digest(worlds,expected_actions),"whole actual action SHA")
            sweep.set_policy(expected_actions)
            records=sweep.validate_original(check);c["independent_original_replays"]+=64
            gate=sweep.summary()
            if name=="FINITE_NDU_SELECTED":need(gate==selected["gate"],"selected full replay retains exact gate")
            # Owned copy; ordinary failures restore only known write-intent images.
            shadow_name="private/shadow_"+name+".HEAD.f64"
            e.raw(shadow_name,original_head)
            shadow=e.path/shadow_name
            fd=os.open(shadow,os.O_RDWR|os.O_NOFOLLOW)
            try:
                shadow_receipt=shadow_cycle(fd,original_head,candidate)
            finally:os.close(fd)
            row={"name":name,"bias":b,"bias_word_le":word(b).hex(),"delta_exact":str(F(b)-F(base)),
                 "checkpoint":pin,"changed_weight_words":int(word(b)!=original_head[-8:]),
                 "all_immutable_bytes_equal":True,"actual_serialized_rows":rows,
                 "actions_sha256":h.hexdigest(),"T6_STOP_rows":stops,
                 "changed_actions_vs_original_A":changed,"gate":gate,
                 "shadow_apply_readback_inverse":True,"shadow_restored":identity(original_head),
                 "shadow_receipt":shadow_receipt}
            e.save("arms/"+name+".json",{"summary":row,"records":records})
            actual.append(row)
        verify_prepared(prepared);need(identity(canonical(model))==PARENT,"original full parent preserved")
        after=numeric_profile(np,binding["numeric_profile"])
        need(after==before and verify_source()==source,"unchanged numeric and complete frozen sources")
        e.save("NUMERIC_PROFILE_AFTER.json",after)
        need(c["Adam_steps"]==256 and c["primary_candidates_completed"]==pool["count"],
             "all fixed controls and finite candidates completed")
        check()
        result={"schema":"hepta.wsp.r22.t6-common-bias.result.v1",
            "status":"COMPLETE_PREDECLARED_FINITE_BIAS_COMPARISON",
            "source_lock":source,"protocol":identity((HERE/"PROTOCOL_FROZEN.json").read_bytes()),
            "scientific_seconds":time.monotonic()-start,"cpu_seconds":time.process_time()-cpu,
            "counts":dict(c),"input_roles":pins["summary"],"original_projected_artifact_reads":c["projected_original_reads"],
            "pool_size":pool["count"],"primary_passing_candidates":sum(r["gate"]["development_gate"] for r in candidates),
            "finite_selected":selected,"finite_cost":finite_cost,"calibration_controls":controls,
            "serialized_actual_arms":actual,"unchanged_projected_gate":old_objective,
            "production_weight_writes":0,"original_encoder_or_first_layer_calls":0,
            "new_DP_or_occupancy_calls":0,"new_worlds_or_seeds":0,"new_holdout":False,
            "full_network_training_comparison":False,"automatic_adoption":False,
            "fallback":"ORIGINAL_A" if selected is None else "FINITE_CANDIDATE_IS_DEVELOPMENT_QUALIFIED_ONLY",
            "claim_scope":"One shared F64 bias in a fixed existing independent Belief branch; original A prefix and whole64 two-law root gates. Exhaustive only within this frozen generated finite pool.",
            "source_and_original_parent_preserved":True}
        e.complete(result)
        print(json.dumps({"status":result["status"],"pool":pool["count"],
            "passing":result["primary_passing_candidates"],"selected":None if selected is None else selected["word_le"],
            "actual_arms":[{"name":a["name"],"gate":a["gate"]["development_gate"]} for a in actual],
            "seconds":result["scientific_seconds"]}),flush=True)
    except BaseException as exc:
        if e is not None:
            try:e.save("FAILURE.json",{"status":"FAILED_SINGLE_ATTEMPT_RETAINED","last":last,"counts":dict(c),
                "error_type":type(exc).__name__,"error":str(exc),"traceback":traceback.format_exc()[-16384:],
                "no_automatic_retry":True,"production_weight_writes":0})
            except BaseException:pass
        raise
    finally:signal.alarm(0)
if __name__=="__main__":main()
