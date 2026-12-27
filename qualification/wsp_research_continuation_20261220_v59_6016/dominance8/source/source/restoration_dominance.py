"""One bounded eight-row restoration comparison on previously saved exact deltas."""
import gzip,hashlib,io,json,os,resource,signal,stat,struct,sys,time,traceback,types
from pathlib import Path
from fractions import Fraction as F
KEY="wsp601614-saved278-restoration-dominance8-20261220-v1"
PRIOR="wsp601614-saved278-local-advantage-20261220-v1"
CORE_SHA="b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"
def need(ok,message):
    if not ok:raise ValueError(message)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def encoded(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def write(path,x):
    raw=encoded(x);need(len(raw)<=1048576,"one-MiB output")
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:]);need(n>0,"write progress");at+=n
        os.fsync(fd)
    finally:os.close(fd)
    need(path.read_bytes()==raw,"complete output readback")
    return pin(raw)
def read(item):
    p=Path(item["path"]);need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"bound origin")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno())
        need(stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and s.st_nlink==1 and s.st_size<=1048576,
             "owned bounded input")
        b=f.read(s.st_size+1);t=os.fstat(f.fileno())
    need(len(b)==s.st_size and all(getattr(s,k)==getattr(t,k) for k in
         ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable input")
    need(pin(b)=={k:item[k] for k in ("bytes","sha256")},"complete bound input")
    return b
def unpack(b):
    with gzip.GzipFile(fileobj=io.BytesIO(b)) as f:r=f.read(2097153)
    need(len(r)<=2097152,"bounded complete gzip")
    return json.loads(r)
def bounded(x):
    need(abs(x.numerator).bit_length()<=8192 and x.denominator.bit_length()<=8192,"bounded exact Fraction")
    return x
def fraction(s):
    need(type(s) is str and len(s)<=5000,"bounded saved exact string")
    q=F(s);need(str(q)==s,"original canonical Fraction")
    return bounded(q)
def alarm(signum,frame):raise TimeoutError("bounded worker signal "+str(signum))
def main():
    need(len(sys.argv)==4,"protocol SHA output")
    pp=Path(sys.argv[1]);pr=pp.read_bytes()
    need(pin(pr)["sha256"]==sys.argv[2],"protocol SHA")
    p=json.loads(pr);need(p["key"]==KEY,"fixed scientific key")
    out=Path(sys.argv[3]);need(str(out)==p["scientific_output"] and out.resolve()==out
         and out.is_dir() and not list(out.iterdir()),"new exact output")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(3,4))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm);signal.alarm(5)
    wall,cpu=time.monotonic_ns(),time.process_time_ns()
    counts={"new_Actor_forward_training_DP_LP_calls":0,"new_neural_candidates":0,
      "original_stored_word_calls":0,"saved_delta_Fraction_decodes":0,
      "raw_mass_additions":0,"probability_divisions":0,
      "baseline_edge_products":0,"baseline_edge_accumulations":0,
      "restoration_subtractions":0,"restoration_rows":0,
      "full_law_normalization_calls":0,"exact_b_rows_written":0}
    result={"key":KEY,"science_completed":False,"passed":False};raw={};artifacts={}
    try:
        need(sys.version_info[:3]==(3,12,16) and sys.byteorder=="little","declared Python")
        read(p["worker"])
        for role,item in p["inputs"].items():raw[role]=read(item)
        need(set(raw)=={"prior_result","prior_process","prior_envelope","prior_protocol",
            "prior_claim","world","delta_learned","delta_independent","baseline_actions",
            "candidate_actions","planned_actions","core"},"complete twelve-role binding")
        prior=json.loads(raw["prior_result"]);proc=json.loads(raw["prior_process"])
        env=json.loads(raw["prior_envelope"]);protocol=json.loads(raw["prior_protocol"])
        claim=json.loads(raw["prior_claim"])
        need(prior["key"]==proc["scientific_key"]==env["scientific_key"]==protocol["key"]==claim["scientific_key"]==PRIOR,
             "same completed a-scan identity")
        need(prior["passed"] is True and prior["science_completed"] is True
             and proc["overall_passed"] is True and proc["scientific_completed"] is True
             and proc["child_returncode"]==0 and proc["child_launch_attempts"]==1
             and proc["unknown_launch_outcome"] is False and proc["errors"]==[]
             and proc["ending_source_readback_passed"] is True
             and prior["ending_full_inputs_and_source_passed"] is True,"actual complete upstream")
        need(claim["envelope_sha256"]==pin(raw["prior_envelope"])["sha256"]
             and pin(raw["prior_protocol"])=={k:env["protocol"][k] for k in ("bytes","sha256")},
             "prior source envelope/protocol binding")
        retained={x["relative_path"]:x for x in proc["retained_outputs"]}
        for role,name in (("prior_result","RESULT.json"),("baseline_actions","RESTORED_ORIGINAL_R3_ACTIONS.u8"),
                          ("planned_actions","STATE_POLICY_RESTORE_NEGATIVE_UNION.u8")):
            need(pin(raw[role])=={k:retained["scientific/"+name][k] for k in ("bytes","sha256")},
                 "same actual upstream produced bytes")
        for role,oldrole in (("world","world"),("delta_learned","delta_learned"),
                            ("delta_independent","delta_independent"),("core","core"),
                            ("candidate_actions","actions")):
            need(pin(raw[role])=={k:protocol["inputs"][oldrole][k] for k in ("bytes","sha256")},
                 "same prior exact numeric input")
        need(prior["counts"]["local_residual_rows"]==556 and
             prior["counts"]["unchanged_action_zero_checks"]==532,"complete prior identities")
        B=p["restored_states"]
        need(B==[11,14,17,20] and B==prior["restored_negative_union"],"actual fixed B, no reselection")
        for law in ("learned","independent"):
            need(prior["laws"][law]["negative_advantage_states"]==B and
                 prior["laws"][law]["unchanged_action_nonzero_advantage"]==[],"common two-law B")
        baseline,candidate,planned=(raw[x] for x in ("baseline_actions","candidate_actions","planned_actions"))
        need(len(baseline)==len(candidate)==len(planned)==278,"whole policies")
        expected=bytearray(candidate)
        for s in B:expected[s]=baseline[s]
        need(bytes(expected)==planned and pin(planned)=={k:prior["state_policy_plan"][k] for k in ("bytes","sha256")},
             "exact common restoration policy, no new policy")
        world=unpack(raw["world"])
        need(len(world["states"])==len(world["masks"])==278 and world["root"]==0
             and set(world["raw_laws"])=={"learned","independent"},"same fixed complete world")
        need(pin(raw["core"])["sha256"]==CORE_SHA,"original core")
        core=types.ModuleType("restoration8_original_core");core.__file__=p["inputs"]["core"]["path"]
        sys.modules[core.__name__]=core
        exec(compile(raw["core"],core.__file__,"exec",dont_inherit=True),core.__dict__)
        need(core.TERMINAL==(0,4,5),"same terminal convention")
        artifacts["PREFLIGHT.json"]=write(out/"PREFLIGHT.json",{
            "inputs":p["inputs"],"restored_states":B,"upstream_complete":True,
            "new_plan":False,"counts_before_diagnostic":counts.copy()})
        findings={}
        for law in ("learned","independent"):
            d=unpack(raw["delta_"+law])
            need(d["case_id"]=="exposed128_iid_00" and d["law"]==law and d["root"]==0
                 and d["delta_order"]=="original state list"
                 and len(d["deltas"]["reference_r3"])==278,"same exact delta axis")
            texts=d["deltas"]["reference_r3"];cache={}
            def delta(i):
                if i not in cache:
                    cache[i]=fraction(texts[i]);counts["saved_delta_Fraction_decodes"]+=1
                return cache[i]
            rows=[]
            for s in B:
                a=baseline[s];mask=world["masks"][s]
                need(0<=a<6 and mask[a] is True and planned[s]==a and candidate[s]!=a,
                     "same legal restored baseline action")
                edges=[];total=F(0)
                if a not in core.TERMINAL:
                    original=world["raw_laws"][law]["edges"][s][a-1]
                    need(type(original) is list and 0<len(original)<=64,"bounded baseline row")
                    for rawp,ch,fee in original:
                        need(type(ch) is int and s<ch<278 and world["states"][ch]["tick"]==world["states"][s]["tick"]+1,
                             "original strict DAG")
                        prob=bounded(core.stored_word(rawp));counts["original_stored_word_calls"]+=1
                        need(prob>=0,"nonnegative mass")
                        total=bounded(total+prob);counts["raw_mass_additions"]+=1
                        edges.append((prob,ch,struct.pack("<d",float(rawp)).hex()))
                    need(total>0,"positive original mass")
                propagated=F(0);detail=[]
                for mass,ch,word in edges:
                    probability=bounded(mass/total);counts["probability_divisions"]+=1
                    dv=delta(ch);term=bounded(probability*dv);counts["baseline_edge_products"]+=1
                    propagated=bounded(propagated+term);counts["baseline_edge_accumulations"]+=1
                    detail.append({"child":ch,"raw_probability_f64_le":word,"normalized_probability":str(probability),
                                   "saved_delta":str(dv),"contribution":str(term)})
                ds=delta(s);b=bounded(propagated-ds);counts["restoration_subtractions"]+=1
                row={"state":s,"tick":world["states"][s]["tick"],"old_candidate_action":candidate[s],
                    "restored_baseline_action":a,"delta":str(ds),"raw_mass_total":str(total),
                    "baseline_propagated_delta":str(propagated),"b":str(b),"edges":detail,
                    "sign":-1 if b<0 else (1 if b>0 else 0)}
                counts["restoration_rows"]+=1
                rowname="RESTORATION_B_"+law+"_STATE_"+str(s)+".json"
                artifacts[rowname]=write(out/rowname,row)
                counts["exact_b_rows_written"]+=1
                rows.append({k:v for k,v in row.items() if k!="edges"}|{"full_row":rowname,"edge_count":len(detail)})
            filename="RESTORATION_B_"+law+".json"
            artifacts[filename]=write(out/filename,{"law":law,"rows":rows,"all_other_states_b_exactly_zero_by_same_action":True})
            findings[law]={"negative_states":[r["state"] for r in rows if r["sign"]<0],
                "zero_states":[r["state"] for r in rows if r["sign"]==0],
                "positive_states":[r["state"] for r in rows if r["sign"]>0],
                "all_b_nonnegative":all(r["sign"]>=0 for r in rows),"rows":filename}
        need(counts["restoration_rows"]==counts["restoration_subtractions"]==counts["exact_b_rows_written"]==8
             and counts["baseline_edge_products"]<=512,"complete fixed bounded scope")
        for role,item in p["inputs"].items():need(read(item)==raw[role],"unchanged complete input")
        read(p["worker"]);need(pp.read_bytes()==pr,"unchanged full protocol")
        result.update(science_completed=True,passed=True,laws=findings,restored_states=B,
            common_state_policy_pin=pin(planned),all_inputs_unchanged=True,
            old_candidate_nonregression_sufficient_condition=all(x["all_b_nonnegative"] for x in findings.values()),
            baseline_nonregression_inherited_from_complete_prior_a=True,
            implication_conditional_on_pinned_exact_values_common_DAG_and_laws=True,
            sufficient_condition_failure_does_not_prove_value_regression=True,
            no_value_vectors_or_new_neural_weights_computed=True,all177_or_NDU_claim=False)
    except BaseException as exc:
        signal.alarm(0);result["error"]={"type":type(exc).__name__,"message":str(exc)[:4000],
                                        "traceback":traceback.format_exc()[-12000:]}
    finally:
        signal.alarm(0)
        result.update(counts=counts,artifacts_before_result=artifacts,
            diagnostic_cpu_ns_before_final_write=time.process_time_ns()-cpu,
            diagnostic_wall_ns_before_final_write=time.monotonic_ns()-wall,
            automatic_retry=False,counts_not_full_python_or_bigint_instructions=True)
        write(out/"RESULT.json",result)
    return 0 if result["passed"] else 2
if __name__=="__main__":raise SystemExit(main())

