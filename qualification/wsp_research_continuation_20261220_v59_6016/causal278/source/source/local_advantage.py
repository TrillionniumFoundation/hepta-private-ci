"""One exact saved278 residual scan. Source-only V2; no model or DP call."""
import gzip,hashlib,io,json,os,resource,signal,stat,sys,time,traceback,types
from pathlib import Path
from fractions import Fraction as F
KEY="wsp601614-saved278-local-advantage-20261220-v1"
CASE="exposed128_iid_00"
CORE_SHA="b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"
E6_SHA="e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4"
R3_SHA="90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff"
def need(ok,why):
    if not ok: raise ValueError(why)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def pin(raw):return {"bytes":len(raw),"sha256":digest(raw)}
def canonical(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def write_new(path,raw):
    need(type(raw) is bytes and len(raw)<=1048576,"bounded complete output")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:]);need(n>0,"positive write progress");at+=n
        os.fsync(fd)
    finally:os.close(fd)
    need(Path(path).read_bytes()==raw,"complete new output readback")
    return pin(raw)
def read_bound(item):
    p=Path(item["path"])
    need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"canonical bound origin")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid==os.getuid()
             and a.st_size<=1048576,"owned one-MiB source/input")
        raw=f.read(a.st_size+1);b=os.fstat(f.fileno())
    need(len(raw)==a.st_size and
         all(getattr(a,k)==getattr(b,k) for k in
             ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable input")
    need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"whole source/input pin")
    return raw
def load_module(name,raw,path):
    need(name not in sys.modules,"unique task module")
    module=types.ModuleType(name);module.__file__=path;module.__package__=""
    sys.modules[name]=module
    exec(compile(raw,path,"exec",dont_inherit=True),module.__dict__)
    return module
def unpack(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:data=f.read(2097153)
    need(len(data)<=2097152,"bounded complete gzip")
    return json.loads(data)
def bounded(x):
    need(abs(x.numerator).bit_length()<=8192 and x.denominator.bit_length()<=8192,
         "8192-bit normalized Fraction")
    return x
def fraction(text):
    need(type(text) is str and len(text)<=5000,"bounded saved exact string")
    x=F(text);need(str(x)==text,"canonical original Fraction")
    return bounded(x)
def interrupted(signum,frame):raise TimeoutError("child resource signal "+str(signum))
def main():
    need(len(sys.argv)==4,"protocol SHA and exact output root")
    pp=Path(sys.argv[1]);proto_raw=pp.read_bytes()
    need(len(proto_raw)<=1048576 and digest(proto_raw)==sys.argv[2],"frozen protocol")
    p=json.loads(proto_raw);need(p["key"]==KEY,"same single scientific key")
    out=Path(sys.argv[3])
    need(str(out)==p["scientific_output"] and out.resolve()==out and out.is_dir()
         and not out.is_symlink() and not list(out.iterdir()),"empty exact scientific output")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(7,8))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    signal.signal(signal.SIGALRM,interrupted);signal.signal(signal.SIGXCPU,interrupted)
    signal.alarm(10)
    begin_cpu,begin_wall=time.process_time_ns(),time.monotonic_ns()
    counts={"new_Actor_forward_training_or_DP_calls":0,"law_graphs_validated":0,"normalization_calls_started":0,
            "normalization_calls_completed":0,
            "all_action_edges_validated":0,"saved_delta_values_decoded":0,
            "local_residual_rows":0,"selected_policy_edges":0,"rational_products":0,
            "rational_accumulations":0,"rational_subtractions":0,
            "completed_core_mass_additions":0,"completed_core_mass_divisions":0,
            "completed_core_stored_word_decodes":0,"completed_core_continuation_rows":0,
            "unchanged_action_zero_checks":0,"new_state_policy_plans_written":0}
    artifacts={};result={"key":KEY,"science_completed":False,"passed":False}
    raw={};page=None;page_prefixes=[]
    try:
        need(sys.version_info[:3]==(3,12,16) and sys.byteorder=="little","declared Python profile")
        need(not any(x.split(".")[0] in ("numpy","scipy","torch","jax","tensorflow")
                     for x in sys.modules),"no numeric/model engine")
        read_bound(p["worker"])
        for role,item in p["inputs"].items():raw[role]=read_bound(item)
        need(set(raw)=={"core","original_e6_process","saved597_protocol","world","summary",
             "identity","actions","action_changes","baseline_pins","delta_learned",
             "delta_independent"},"eleven exact input roles")
        need(digest(raw["core"])==CORE_SHA,"original exact normalization core")
        pages=load_module("saved278_exact_pages",read_bound(p["row_pages"]),p["row_pages"]["path"])
        artifacts["PREFLIGHT.json"]=write_new(out/"PREFLIGHT.json",canonical({
            "inputs":p["inputs"],"protocol_sha256":sys.argv[2],"counts":counts.copy(),
            "input_complete_bytes_verified":True}))

        old=json.loads(raw["original_e6_process"])
        need(old["scientific_key"]=="wsp601614-support1-actual-value-fixed177-20261220-v1"
             and old["success"] is True and old["scientific_completed"] is True
             and old["child_exit_code"]==0 and old["collection_complete"] is True
             and old["full_scientific_manifest_verified"] is True
             and old["all_pinned_bytes_unchanged_after"] is True,"original177 completed source")
        retained={x["relative_path"]:x for x in old["retained_outputs"]}
        need(len(retained)==len(old["retained_outputs"]),"unique original member identities")
        prefix="scientific/cases/049_exposed128_iid_00/"
        names={"actions":"candidate_ACTIONS.u8",
               "action_changes":"ACTION_CHANGES_FROM_SAVED_ENDPOINTS.json",
               "summary":"CASE_SUMMARY.json","identity":"H48_IDENTITY.json",
               "baseline_pins":"SAVED_BASELINE_PINS.json",
               "delta_learned":"candidate_learned_ALL_PAIRED_DELTAS.json.gz",
               "delta_independent":"candidate_independent_ALL_PAIRED_DELTAS.json.gz"}
        for role,name in names.items():
            need(pin(raw[role])=={k:retained[prefix+name][k] for k in ("bytes","sha256")},
                 "same actual original177 produced member")
        prior=json.loads(raw["saved597_protocol"])
        for role,name in (("world","exposed278_world"),("summary","exposed278_summary"),
                          ("identity","exposed278_identity"),
                          ("delta_learned","exposed278_delta_learned"),
                          ("delta_independent","exposed278_delta_independent")):
            need(pin(raw[role])=={k:prior["inputs"][name][k] for k in ("bytes","sha256")},
                 "same prior597 whole input")
        world=unpack(raw["world"]);summary=json.loads(raw["summary"])
        ident=json.loads(raw["identity"])
        need(set(world)=={"states","masks","public","raw_laws","root"}
             and len(world["states"])==278 and len(world["masks"])==278
             and world["root"]==0 and set(world["raw_laws"])=={"learned","independent"},
             "complete fixed278 world")
        need(summary["detail"]["ordinal"]==49 and summary["detail"]["case_id"]==CASE
             and summary["detail"]["states"]==278 and summary["detail"]["root"]==0,
             "same saved case identity")
        need(ident["case_id"]==CASE and ident["ordinal"]==49 and ident["states"]==278
             and ident["state_order"]=="original raw states list index"
             and ident["candidate"]["sha256"]==E6_SHA
             and prior["inputs"]["checkpoint"]["sha256"]==E6_SHA,
             "same candidate and saved state axis")
        for role,observed in (("world",ident["world_input"]),("actions",ident["actions"]),
                              ("actions",summary["detail"]["actions"])):
            need(pin(raw[role])=={k:observed[k] for k in ("bytes","sha256")},
                 "same world/policy byte identity")
        actions=raw["actions"]
        need(len(actions)==278 and all(a<6 for a in actions),"complete saved e6 policy")
        changes=json.loads(raw["action_changes"])["reference_r3"]
        need(len(changes)==12 and all(type(x) is list and len(x)==3 for x in changes)
             and len({x[0] for x in changes})==12,"complete12 original changes")
        baseline=bytearray(actions)
        for i,b,a in changes:
            need(type(i) is int and 0<=i<278 and type(a) is int and type(b) is int
                 and a==actions[i] and a!=b and 0<=b<6,"saved changed action")
            baseline[i]=b
        baseline=bytes(baseline);bp=json.loads(raw["baseline_pins"])
        need(bp["old_values_recomputed"] is False
             and bp["original_three_endpoint_models"]["reference_r3"]["sha256"]==R3_SHA,
             "same original R3 endpoint")
        matches=[x for x in bp["original_outputs"]
                 if x["path"].endswith("/reference_r3_ACTIONS.u8")]
        need(len(matches)==1 and pin(baseline)=={k:matches[0][k] for k in ("bytes","sha256")},
             "reconstructed complete original policy")
        changed={i for i in range(278) if actions[i]!=baseline[i]}
        need(changed=={x[0] for x in changes},"all12 changed identities")
        for i in range(278):
            mask=world["masks"][i]
            need(type(mask) is list and len(mask)==6 and all(type(x) is bool for x in mask)
                 and mask[actions[i]] and mask[baseline[i]],"both saved policies legal")
        artifacts["RESTORED_ORIGINAL_R3_ACTIONS.u8"]=write_new(
            out/"RESTORED_ORIGINAL_R3_ACTIONS.u8",baseline)
        core=load_module("saved278_original_core",raw["core"],p["inputs"]["core"]["path"])
        need(core.TERMINAL==(0,4,5),"original terminal convention")
        law_results={};negative_union=set();all_consistent=True
        for name in ("learned","independent"):
            source=unpack(raw["delta_"+name])
            need(source["case_id"]==CASE and source["law"]==name and source["root"]==0
                 and source["delta_order"]=="original state list"
                 and len(source["deltas"]["reference_r3"])==278,"complete saved delta axis")
            delta=[]
            for text in source["deltas"]["reference_r3"]:
                delta.append(fraction(text));counts["saved_delta_values_decoded"]+=1
            saved_negative=[i for i,x in enumerate(delta) if x<0]
            need(saved_negative==summary["paired"]["paired"][name]["reference_r3"]["negative_state_indices"],
                 "original full delta-sign identity")
            intent="NORMALIZATION_INTENT_"+name+".json"
            counts["normalization_calls_started"]+=1
            artifacts[intent]=write_new(out/intent,canonical({
                "law":name,"normalization_core":pin(raw["core"]),
                "all_legal_continuations":True,"counts_before_call":counts.copy(),
                "interrupted_call_partial_core_counts_known":False}))
            before_edges=counts["all_action_edges_validated"]
            law=core.prepare_law(world["raw_laws"][name],world["states"],world["masks"],counts)
            counts["normalization_calls_completed"]+=1
            complete_edges=counts["all_action_edges_validated"]-before_edges
            need(law["n"]==278 and 0<=complete_edges<=278*3*64,
                 "fixed complete graph extent")
            counts["completed_core_mass_additions"]+=complete_edges
            counts["completed_core_mass_divisions"]+=complete_edges
            counts["completed_core_stored_word_decodes"]+=1+7*278+2*complete_edges
            counts["completed_core_continuation_rows"]+=law["continuation_rows"]
            page=pages.RowPages(out,name)
            negative=[];positive=[];zero=[];contradictions=[]
            for i in range(278):
                action=actions[i];propagated=F(0);edges=()
                if action not in core.TERMINAL:edges=law["edges"][i][action]
                need(len(edges)<=64,"selected policy degree cap")
                for prob,ch,fee in edges:
                    bounded(prob)
                    term=bounded(prob*delta[ch]);counts["rational_products"]+=1
                    propagated=bounded(propagated+term);counts["rational_accumulations"]+=1
                    counts["selected_policy_edges"]+=1
                adv=bounded(delta[i]-propagated)
                counts["rational_subtractions"]+=1;counts["local_residual_rows"]+=1
                if adv<0:negative.append(i)
                elif adv>0:positive.append(i)
                else:zero.append(i)
                if i not in changed:
                    counts["unchanged_action_zero_checks"]+=1
                    if adv!=0:contradictions.append(i)
                page.append({"state":i,"tick":world["states"][i]["tick"],
                    "candidate_action":action,"baseline_action":baseline[i],
                    "changed":i in changed,"delta":str(delta[i]),
                    "propagated_delta":str(propagated),"advantage":str(adv),"edges":len(edges)})
            pages_index=page.finish();page_prefixes.append(pages_index);page=None
            report={"law":name,"case_id":CASE,"states":278,
                    "negative_delta_states":saved_negative,"negative_advantage_states":negative,
                    "positive_advantage_states":positive,"zero_advantage_states":zero,
                    "unchanged_action_nonzero_advantage":contradictions,
                    "original_all_action_edges_normalized":True,"normalization_core_sha256":CORE_SHA,
                    "normalization_completed_edges":complete_edges,
                    "fees_cancel_from_delta_residual":True,"complete_rows":pages_index}
            filename="LOCAL_ADVANTAGE_"+name+".json"
            artifacts[filename]=write_new(out/filename,canonical(report))
            law_results[name]={k:report[k] for k in
                ("negative_advantage_states","positive_advantage_states","negative_delta_states",
                 "unchanged_action_nonzero_advantage","normalization_completed_edges")}
            negative_union.update(negative);all_consistent=all_consistent and not contradictions
        need(all_consistent,"same-action advantage must be exactly zero")
        need(counts["local_residual_rows"]==556 and counts["saved_delta_values_decoded"]==556
             and counts["unchanged_action_zero_checks"]==532
             and counts["law_graphs_validated"]==2
             and counts["normalization_calls_started"]==counts["normalization_calls_completed"]==2
             and counts["selected_policy_edges"]<=35584,"complete frozen arithmetic scope")
        planned=bytearray(actions)
        for i in negative_union:planned[i]=baseline[i]
        artifacts["STATE_POLICY_RESTORE_NEGATIVE_UNION.u8"]=write_new(
            out/"STATE_POLICY_RESTORE_NEGATIVE_UNION.u8",bytes(planned))
        counts["new_state_policy_plans_written"]+=1
        for role,item in p["inputs"].items():
            need(read_bound(item)==raw[role],"complete unchanged ending input")
        read_bound(p["worker"]);read_bound(p["row_pages"])
        need(pp.read_bytes()==proto_raw,"unchanged protocol after scan")
        result.update(science_completed=True,passed=True,laws=law_results,
            changed_states=sorted(changed),restored_negative_union=sorted(negative_union),
            ending_full_inputs_and_source_passed=True,
            state_policy_plan={"bytes":278,"sha256":digest(bytes(planned)),
                "neural_weight_realization_or_new_value_DP":False,
                "sufficient_nonregression_conditional_on_pinned_prior_exact_values_and_fixed_common_laws":True,
                "remaining_rows_keep_nonnegative_local_forcing_each_law":True,
                "global_NDU_or_all177_claim":False})
    except BaseException as exc:
        signal.alarm(0)
        result["error"]={"type":type(exc).__name__,"message":str(exc)[:4000],
                        "traceback":traceback.format_exc()[-12000:]}
    finally:
        signal.alarm(0)
        if page is not None:page_prefixes.append(page.abort_close())
        result.update(counts=counts,artifacts_before_result=artifacts,row_pages=page_prefixes,
            source_scope="one saved278 world, two original normalized laws, reference_r3 delta column",
            completed_core_counts_derived_from_successful_original_loop_extent=True,
            interrupted_core_call_partial_work_unmeasured=True,
            counts_are_not_full_interpreter_or_bigint_instruction_counts=True,
            process_cpu_ns_before_final_write=time.process_time_ns(),
            scan_cpu_ns_before_final_write=time.process_time_ns()-begin_cpu,
            wall_ns_before_final_write=time.monotonic_ns()-begin_wall,
            new_model_training_forward_or_DP_calls=0,new_neural_weight_candidates=0,
            original_values_and_deltas_not_recomputed=True,automatic_retry=False)
        write_new(out/"RESULT.json",canonical(result))
    return 0 if result["passed"] else 2
if __name__=="__main__":raise SystemExit(main())
