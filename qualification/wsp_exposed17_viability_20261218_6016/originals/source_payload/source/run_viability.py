"""NEW finite-graph policy construction and exact value DP, under frozen rules."""
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,heapq,io,json,os,resource,sys,tarfile,time,traceback

LAWS=("independent","learned")
MODES=("S","SQ")
TERMINAL=(0,4,5)
METHOD_SHA="047802ef73fdff1dc912b5cec5710b9305a7f7dd2f5886686dac6a28c712cbbb"
INPUTS_SHA="c450e493d19c511ce5672828c7534ad112c6382850ea52c0978620fd092228e7"
COUNTS={k:0 for k in (
 "input_files_read","input_final_rechecks","archive_inner_files_verified",
 "worlds_decoded","states_decoded","support_comparisons","support_difference_rows",
 "positive_support_edge_records","global_domain_proof_reuses","root_terminal_witnesses",
 "Boolean_DAG_passes","Boolean_state_updates","Boolean_action_tests","Boolean_successor_tests",
 "mode_policy_records","root_infeasible_modes","policy_vectors_constructed","policy_words_constructed",
 "unique_policy_vectors","deduplicated_mode_records","union_support_closure_traversals",
 "union_support_edge_visits","separate_fixed_law_support_traversals","fixed_law_support_edge_visits",
 "closure_invariance_edge_checks","saved_envelope_witness_lookups","value_gate_state_checks",
 "root_value_gates","new_Actor","new_head","new_native","new_weight_edit","new_optimizer",
 "new_backward","new_entropy","new_worlds")}
CORE={}
LEDGER=[]
OUTPUTS=[]
FROZEN_PIN=None

def need(ok,label):
    if not ok:raise ValueError(label)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pack(x):
    if isinstance(x,F):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
    if isinstance(x,dict):return {str(k):pack(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [pack(v) for v in x]
    return x
def fraction(x):
    need(type(x)is dict and set(x)=={"numerator","denominator"},"exact saved decimal pair")
    n,d=int(x["numerator"]),int(x["denominator"]);need(d>0,"positive denominator");v=F(n,d)
    need(str(v.numerator)==x["numerator"] and str(v.denominator)==x["denominator"],"canonical pair")
    return v
def hex_fraction(x):
    need(type(x)is list and len(x)==2 and all(type(v)is str for v in x),"exact original hex pair")
    n,d=(int(v,16) for v in x);need(d>0,"positive original denominator");return F(n,d)
def stamp(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read_pin(path,pin,role):
    p=Path(path);need(p.is_file() and not p.is_symlink(),"regular declared file "+role)
    a=p.stat();raw=p.read_bytes();b=p.stat()
    need(stamp(a)==stamp(b) and (len(raw),sha(raw))==(pin["bytes"],pin["sha256"]),"stable SHA "+role)
    LEDGER.append({"path":str(p),"role":role,"bytes":len(raw),"sha256":sha(raw),"version":stamp(b)})
    return raw
def snapshot():
    return dict(COUNTS,**CORE,new_value_DP_passes=CORE.get("fresh_value_passes",0),
                new_value_state_updates=CORE.get("fresh_value_updates",0))
def bits(aa):return sum(1<<a for a in aa)
def actions(mask):return [a for a in range(6) if mask&(1<<a)]
def check_time():need(time.monotonic()-START<60,"shared wall60")
def save_blob(name,raw):
    need(len(raw)<=16<<20 and sum(x["bytes"] for x in OUTPUTS)+len(raw)<=64<<20,"output caps")
    rel=Path(name);need(not rel.is_absolute() and ".." not in rel.parts,"contained output")
    p=OUT/rel;p.parent.mkdir(parents=True,exist_ok=True);temp=p.with_name(p.name+".partial")
    with temp.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.link(temp,p);temp.unlink()
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    pin={"path":name,"bytes":len(raw),"sha256":sha(raw)};OUTPUTS.append(pin);return pin
def save(name,obj,compressed=False):
    raw=(json.dumps(pack(obj),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    return save_blob(name,gzip.compress(raw,mtime=0) if compressed else raw)

def decode_world(item,cache,prepare_law):
    with tarfile.open(fileobj=io.BytesIO(cache[item["world_archive"]["path"]]),mode="r:gz") as t:
        members=t.getmembers();names=[m.name for m in members]
        need(len(names)==len(set(names))==6 and all(m.isfile() for m in members),"six original regular members")
        rows=json.loads(t.extractfile("WORLD_CONTENT_MANIFEST.json").read())["files"]
        pins={x["path"]:x for x in rows}
        need(len(pins)==len(rows)==5 and set(names)==set(pins)|{"WORLD_CONTENT_MANIFEST.json"},"complete inner manifest")
        selected={}
        for name,pin in pins.items():
            b=t.extractfile(name).read();need((len(b),sha(b))==(pin["bytes"],pin["sha256"]),"original inner SHA")
            COUNTS["archive_inner_files_verified"]+=1
            if name in ("INPUTS.private.json.gz","WORLD_RESULT.private.json"):selected[name]=b
    world=json.loads(gzip.decompress(selected["INPUTS.private.json.gz"]))
    old=json.loads(selected["WORLD_RESULT.private.json"])
    env=json.loads(gzip.decompress(cache[item["envelope_states"]["path"]]))
    rows=env["states_complete"];n,rid=item["states"],item["root"]
    need(0<n<=752 and n==len(world["states"])==len(rows)==env["states"],"complete state extent")
    need(world["root"]==env["root"]==old["root"]==rid,"same indexed root")
    need(old["signature_sha256"]==env["signature_sha256"]==item["signature_sha256"]
         and env["world"]==item["world"] and set(world["raw_laws"])==set(LAWS),"same physical world/laws")
    bp4=[];allowed={m:[] for m in MODES};classes={k:0 for k in item["prior_class_counts"]}
    for i,row in enumerate(rows):
        legal=bits([a for a,v in enumerate(world["masks"][i]) if v])
        need(row["state"]==i and row["tick"]==world["states"][i]["tick"]
             and row["legal_mask"]==legal,"same complete state/mask")
        masks=row["safe_masks"];q=row["Q_only_pointwise_mask"]
        need(set(masks)==set(LAWS) and all(type(v)is int and 0<=v<64 and v&~legal==0
             for v in [*masks.values(),q]),"legal saved masks")
        joint=masks[LAWS[0]]&masks[LAWS[1]]
        need(row["joint_safe_mask"]==joint and row["joint_Q_safe_mask"]==joint&q,"saved intersections")
        cat="two_law_safe_empty" if not joint else "fixed_terminal_blocks_envelope" if not joint&q else "pointwise_Q_permitted"
        need(row["classification"]==cat,"same prior classification");classes[cat]+=1
        a=row["BP4_action"];need(type(a)is int and 0<=a<6 and legal&(1<<a),"legal saved BP4")
        bp4.append(a);allowed["S"].append(joint);allowed["SQ"].append(joint&q)
    need(classes==item["prior_class_counts"],"same complete prior counts")
    laws={l:prepare_law(world["raw_laws"][l],world["states"],world["masks"],CORE) for l in LAWS}
    need(CORE["law_graphs_validated"]<=34 and CORE["all_action_edges_validated"]<=16104,"graph budget")
    support={l:[] for l in LAWS};union=[];differences=[]
    for i in range(n):
        per={l:{} for l in LAWS};merged={}
        for a in [a for a,v in enumerate(world["masks"][i]) if v]:
            for l in LAWS:
                edge=laws[l]["edges"][i][a]
                if a in TERMINAL:
                    need(edge is None,"actual fixed terminal has no successor");succ=()
                else:
                    need(edge,"complete continuation");succ=tuple(sorted({ch for p,ch,fee in edge if p>0}))
                    COUNTS["positive_support_edge_records"]+=sum(p>0 for p,ch,fee in edge)
                per[l][a]=succ
            left,right=(per[l][a] for l in LAWS);COUNTS["support_comparisons"]+=1
            need(COUNTS["support_comparisons"]<=27891,"support comparison cap")
            if left!=right:
                differences.append({"state":i,"action":a,LAWS[0]:left,LAWS[1]:right})
                COUNTS["support_difference_rows"]+=1
            merged[a]=tuple(sorted(set(left)|set(right)))
        for l in LAWS:support[l].append(per[l])
        union.append(merged)
    roots={}
    for l in LAWS:
        ar=old["arms"];vp=hex_fraction(ar["parent"]["laws"][l]["root_value_exact"])
        vr=hex_fraction(ar["robust_f32"]["laws"][l]["root_value_exact"]);ref=fraction(rows[rid]["envelope"][l])
        need(ref==max(vp,vr),"same original root envelope")
        roots[l]={"L":ref,"BP4":hex_fraction(ar["matched_bp4_f32"]["laws"][l]["root_value_exact"])}
    COUNTS["worlds_decoded"]+=1;COUNTS["states_decoded"]+=n
    pin=save("planning/"+item["world"]+".SUPPORT.json.gz",{"world":item["world"],
       "all_legal_rows_compared":True,"supports_equal_everywhere":not differences,
       "difference_rows":differences,"union_is_not_a_probability_law":True},True)
    return {"item":item,"rows":rows,"BP4":bytes(bp4),"allowed":allowed,"laws":laws,
            "support":support,"union":union,"roots":roots,"support_equal":not differences,"support_file":pin}

def fixed_support(data,raw,law):
    seen=set();stack=[data["item"]["root"]]
    while stack:
        i=stack.pop()
        if i in seen:continue
        seen.add(i)
        for child in data["support"][law][i][raw[i]]:
            COUNTS["fixed_law_support_edge_visits"]+=1
            if child not in seen:stack.append(child)
    COUNTS["separate_fixed_law_support_traversals"]+=1
    need(COUNTS["separate_fixed_law_support_traversals"]<=68,"fixed-law support cap")
    return seen

def compile_mode(data,mode,method):
    item=data["item"];tag,n,rid=item["world"],item["states"],item["root"]
    allowed=data["allowed"][mode];COUNTS["mode_policy_records"]+=1
    need(COUNTS["mode_policy_records"]<=34,"mode cap")
    terminal=[a for a in TERMINAL if allowed[rid]&(1<<a)];blockers=[]
    if all(allowed):
        branch="GLOBAL_NONEMPTY"
        need(tag in method["global_nonempty_proof_reuse_expected"][mode],"frozen global branch")
        COUNTS["global_domain_proof_reuses"]+=1;K=[True]*n;eligible=allowed;root_ok=True
        k_scope="ALL_STATES_BY_REUSED_DAG_THEOREM"
    elif terminal:
        branch="ROOT_TERMINAL";chosen=min(terminal)
        need(method["root_terminal_expected"][mode].get(tag)==chosen,"frozen first terminal action")
        need(all(data["support"][l][rid][chosen]==() for l in LAWS),"actual empty successor witness")
        COUNTS["root_terminal_witnesses"]+=1;K=None;eligible=None;root_ok=True
        k_scope="ROOT_WITNESS_ONLY_OTHER_K_UNKNOWN"
    else:
        branch="BOOLEAN_RECURRENCE"
        need(tag in method["boolean_worlds_expected"][mode],"frozen Boolean world")
        COUNTS["Boolean_DAG_passes"]+=1;need(COUNTS["Boolean_DAG_passes"]<=3,"Boolean pass cap")
        K=[False]*n;eligible=[0]*n
        for i in range(n-1,-1,-1):
            COUNTS["Boolean_state_updates"]+=1
            need(COUNTS["Boolean_state_updates"]<=1161,"Boolean state cap")
            excluded=[]
            for a in actions(allowed[i]):
                COUNTS["Boolean_action_tests"]+=1;succ=data["union"][i][a]
                COUNTS["Boolean_successor_tests"]+=len(succ);bad=[ch for ch in succ if not K[ch]]
                if not bad:eligible[i]|=1<<a
                else:
                    child=min(bad)
                    excluded.append({"action":a,"bad_successor":child,
                        "positive_in_laws":[l for l in LAWS if child in data["support"][l][i][a]]})
            K[i]=bool(eligible[i])
            if not K[i]:
                need(len(excluded)==len(actions(allowed[i])),"witness for every excluded action")
                blockers.append({"state":i,"allowed_mask":allowed[i],"empty_allowed":not allowed[i],
                                 "excluded_actions":excluded})
        root_ok=K[rid];k_scope="COMPUTED_FULL_DOMAIN"
    plan={"world":tag,"mode":mode,"branch":branch,"root_viable":root_ok,"K_scope":k_scope,
          "K_full":K,"eligible_masks_full":eligible,"root_infeasible_witnesses":blockers,
          "full_state_value_guarantee":False}
    if not root_ok:
        COUNTS["root_infeasible_modes"]+=1
        pp=save("planning/"+tag+"."+mode+".json.gz",plan,True)
        return {"world":tag,"mode":mode,"branch":branch,"root_viable":False,
                "plan_file":pp,"policy_file":None,"value_DP_requested":False}
    raw=bytearray(data["BP4"])
    if branch=="ROOT_TERMINAL":
        raw[rid]=chosen;closure={rid}
    else:
        closure=set();pending=[rid]
        while pending:
            i=heapq.heappop(pending)
            if i in closure:continue
            need(K[i] and eligible[i],"construct inside viable domain");closure.add(i)
            a=raw[i] if eligible[i]&(1<<raw[i]) else min(actions(eligible[i]));raw[i]=a
            for ch in data["union"][i][a]:
                COUNTS["union_support_edge_visits"]+=1
                if ch not in closure:heapq.heappush(pending,ch)
        COUNTS["union_support_closure_traversals"]+=1
        need(COUNTS["union_support_closure_traversals"]<=34,"union traversal cap")
    raw=bytes(raw);need(all(raw[i]==data["BP4"][i] for i in range(n) if i not in closure),"off-closure BP4")
    witnesses=[];not_Q=[]
    for i in sorted(closure):
        a=raw[i];need(allowed[i]&(1<<a),"selected action in saved safe set")
        for ch in data["union"][i][a]:
            COUNTS["closure_invariance_edge_checks"]+=1;need(ch in closure,"complete union closure")
        proof={}
        for l in LAWS:
            e=fraction(data["rows"][i]["one_step_advantages"][l][str(a)])
            COUNTS["saved_envelope_witness_lookups"]+=1;need(e>=0,"saved exact envelope witness");proof[l]=e
        witnesses.append({"state":i,"action":a,"saved_advantages":proof})
        if not data["rows"][i]["Q_only_pointwise_mask"]&(1<<a):not_Q.append({"state":i,"action":a})
    need(mode!="SQ" or not not_Q,"SQ remains pointwise Q-only")
    COUNTS["policy_vectors_constructed"]+=1;COUNTS["policy_words_constructed"]+=n
    need(COUNTS["policy_vectors_constructed"]<=34 and COUNTS["policy_words_constructed"]<=14890,"policy word cap")
    pin=save_blob("policies/"+tag+"."+mode+".uint8",raw)
    plan.update(policy_file=pin,union_closure=sorted(closure),saved_envelope_witnesses=witnesses,
        selected_states_not_representable_by_frozen_B_Q_only=not_Q,
        guarantee_scope="ROOT_AND_COMPLETE_UNION_CLOSURE_ONLY",
        changed_actions=sum(a!=b for a,b in zip(raw,data["BP4"])),off_closure_BP4_preserved=True)
    pp=save("planning/"+tag+"."+mode+".json.gz",plan,True)
    return {"world":tag,"mode":mode,"branch":branch,"root_viable":True,"plan_file":pp,
            "policy_file":pin,"union_closure":sorted(closure),"value_DP_requested":True,"_raw":raw}

def clean(row):return {k:v for k,v in row.items() if not k.startswith("_")}

def execute(runtime,payload):
    global FROZEN_PIN
    for pin in runtime["source_files"]:read_pin(payload/"source"/pin["path"],pin,"source "+pin["path"])
    mr=read_pin(payload/runtime["method_file"]["path"],runtime["method_file"],"approved method")
    ir=read_pin(payload/runtime["input_manifest"]["path"],runtime["input_manifest"],"input manifest")
    need(sha(mr)==METHOD_SHA and sha(ir)==INPUTS_SHA,"same approved exact method/inputs")
    method=json.loads(mr);declared=json.loads(ir);files=declared["files"]
    need(len(files)==len({x["path"] for x in files})==39 and sum(x["bytes"] for x in files)==2980789,"fixed39 inputs")
    cache={}
    for pin in files:
        cache[pin["path"]]=read_pin(pin["path"],pin,pin["role"]);COUNTS["input_files_read"]+=1
    roles={p["role"]:p for p in files if "world" not in p}
    om=json.loads(cache[roles["original_fresh353_manifest"]["path"]]);op={p["path"]:p for p in om["files"]}
    pm=json.loads(cache[roles["prior_envelope_complete_manifest"]["path"]]);pp={p["path"]:p for p in pm["files"]}
    need(len(op)==len(om["files"])==353 and len(pp)==len(pm["files"])==49,"complete prior manifests")
    prior=json.loads(cache[roles["prior_envelope_result"]["path"]])
    need(prior["status"]=="COMPLETE_EXPOSED_SAVED_DIAGNOSTIC" and
         prior["protocol_sha256"]==method["parent_diagnostic_protocol_sha256"],"prior completed diagnostic")
    need(cache[roles["original_exact_value_evaluator_source"]["path"]]==
         (payload/"source/fixed_value_core.py").read_bytes(),"unchanged original actual evaluator")
    sys.path.insert(0,str(payload/"source"))
    from fixed_value_core import prepare_law,evaluate
    worlds=[];records=[];groups=[]
    for item in declared["worlds"]:
        check_time();tag=item["world"]
        for key,pins,prefix in (
           ("world_archive",op,"/tmp/wsp601614-bp4-pair-fresh128-20261218-v1/"),
           ("envelope_states",pp,"/tmp/wsp601614-exposed17-envelope-diagnostic-20261218-v1/")):
            ext=item[key];need(ext["path"].startswith(prefix),"original absolute input root")
            original=pins[ext["path"][len(prefix):]]
            need((original["bytes"],original["sha256"])==(ext["bytes"],ext["sha256"]),"input belongs to prior manifest")
        data=decode_world(item,cache,prepare_law);worlds.append(data)
        for mode in MODES:
            rec=compile_mode(data,mode,method["method"])
            if rec["root_viable"]:
                raw=rec["_raw"];previous=next((g for g in groups if g["world"]==tag and g["policy_sha256"]==sha(raw)),None)
                if previous is not None:
                    need(previous["_raw"]==raw and previous["union_closure"]==rec["union_closure"],"sameworld raw-byte/closure dedup")
                    COUNTS["deduplicated_mode_records"]+=1;previous["modes"].append(mode)
                    rec["evaluation_id"]=previous["evaluation_id"];rec["fixed_law_closure_file"]=previous["fixed_law_closure_file"]
                else:
                    COUNTS["unique_policy_vectors"]+=1
                    separate={l:fixed_support(data,raw,l) for l in LAWS};union=set(rec["union_closure"])
                    need(all(s<=union for s in separate.values()),"separate supports contained")
                    if data["support_equal"]:need(all(s==union for s in separate.values()),"equal action supports imply equal closures")
                    eid=tag+"."+sha(raw)
                    cp=save("planning/"+eid+".CLOSURES.json",{"world":tag,"policy_sha256":sha(raw),
                        "union_closure":sorted(union),"separate_fixed_law_closures":{l:sorted(s) for l,s in separate.items()},
                        "union_is_not_a_probability_law":True,"switching_payoff_guarantee":False})
                    group={"world":tag,"modes":[mode],"evaluation_id":eid,"policy_sha256":sha(raw),
                           "policy_file":rec["policy_file"],"union_closure":rec["union_closure"],
                           "fixed_law_closure_file":cp,"_raw":raw,"_data":data}
                    groups.append(group);rec["evaluation_id"]=eid;rec["fixed_law_closure_file"]=cp
            records.append(rec)
        save("progress/"+tag+".planning.json",{"world":tag,"counts":snapshot(),
             "new_value_DP_so_far":CORE.get("fresh_value_passes",0)})
    need(COUNTS["worlds_decoded"]==17 and COUNTS["states_decoded"]==7445 and
         CORE["law_graphs_validated"]==34 and CORE["all_action_edges_validated"]==16104 and
         COUNTS["support_comparisons"]==27891,"complete fixed graph domain")
    need(COUNTS["global_domain_proof_reuses"]==23 and COUNTS["root_terminal_witnesses"]==8 and
         COUNTS["Boolean_DAG_passes"]==3 and COUNTS["Boolean_state_updates"]==1161,"same frozen branch counts")
    need(CORE.get("fresh_value_passes",0)==0,"no new value before all policies frozen")
    clean_records=[clean(r) for r in records];clean_groups=[clean(g) for g in groups]
    FROZEN_PIN=save("ALL_POLICIES_FROZEN.json",{
        "schema":"exposed17-all-graph-policies-frozen.v1","execution_protocol_sha256":EXECUTION_SHA,
        "method_sha256":sha(mr),"input_manifest_sha256":sha(ir),"records":clean_records,
        "evaluation_groups":clean_groups,"counts_at_freeze":snapshot(),
        "new_value_DP_before_freeze":0,"selection_after_values_forbidden":True})
    need(sha((OUT/FROZEN_PIN["path"]).read_bytes())==FROZEN_PIN["sha256"],"durable complete policy freeze")
    evaluations=[]
    for group in groups:
        check_time();data,raw=group["_data"],group["_raw"];rid=data["item"]["root"]
        need((OUT/group["policy_file"]["path"]).read_bytes()==raw,"already frozen complete policy bytes")
        result={"evaluation_id":group["evaluation_id"],"world":group["world"],"modes":group["modes"],
            "policy_sha256":sha(raw),"guarantee_scope":"ROOT_AND_COMPLETE_UNION_CLOSURE_ONLY","laws":{}}
        for law in LAWS:
            values=evaluate(data["laws"][law],list(raw),CORE,68,29780)
            vp=save("values/"+group["evaluation_id"]+"."+law+".json.gz",
                {"encoding":"full ordered exact decimal rational pairs","policy_sha256":sha(raw),
                 "world":group["world"],"law":law,"values":values},True)
            delta=[]
            for i in group["union_closure"]:
                delta.append(values[i]-fraction(data["rows"][i]["envelope"][law]))
                COUNTS["value_gate_state_checks"]+=1
            root_delta=values[rid]-data["roots"][law]["L"]
            passed=all(v>=0 for v in delta) and root_delta>=0;COUNTS["root_value_gates"]+=1
            result["laws"][law]={"full_suffix_values_file":vp,"root_value":values[rid],
                "root_L":data["roots"][law]["L"],"root_minus_L":root_delta,
                "root_minus_original_BP4":values[rid]-data["roots"][law]["BP4"],
                "union_closure_states_checked":len(delta),"minimum_union_closure_margin":min(delta),
                "root_and_union_closure_envelope_pass":passed,"off_closure_envelope_not_asserted":True}
            if not passed:
                save("values/"+group["evaluation_id"]+".FAILED.json",result)
                raise ValueError("Frozen policy envelope gate failed; no replacement policy.")
        rp=save("values/"+group["evaluation_id"]+".RESULT.json",result)
        evaluations.append(dict(result,result_file=rp))
    for pin in files:
        read_pin(pin["path"],pin,"final unchanged input "+pin["role"]);COUNTS["input_final_rechecks"]+=1
    need(sha((OUT/FROZEN_PIN["path"]).read_bytes())==FROZEN_PIN["sha256"],"unchanged pre-value freeze")
    return {"schema":"hepta.exposed17.viability-result.v1","status":"COMPLETE_EXPOSED_GRAPH_POLICY_WITNESSES",
        "counts":snapshot(),"policy_freeze":FROZEN_PIN,"mode_records":clean_records,"evaluations":evaluations,
        "positive_supports_identical_all_worlds":all(d["support_equal"] for d in worlds),
        "fixed_law_value_guarantee_only":True,"switching_support_closure_guarantee":True,
        "switching_payoff_guarantee":False,"shared_Q147_or_B49_weight_feasibility_proved":False,
        "root_infeasibility_is_not_global_value_impossibility":True,"all_input_pins_unchanged":True,
        "two_laws_are_paired":True,"new_worlds":0,"generalization_claim":False}

def entry():
    global OUT,START,EXECUTION_SHA
    START=time.monotonic();cpu=time.process_time()
    need(len(sys.argv)==3,"explicit execution protocol and SHA")
    path=Path(sys.argv[1]);raw=path.read_bytes();EXECUTION_SHA=sha(raw)
    need(EXECUTION_SHA==sys.argv[2],"exact runtime protocol");runtime=json.loads(raw)
    OUT=Path(runtime["execution_root"])/"output";OUT.mkdir(parents=True,exist_ok=False,mode=0o700)
    save("CLAIM.json",{"execution_protocol_sha256":EXECUTION_SHA,"counts":snapshot(),"automatic_retry":False})
    code=1
    try:
        need(resource.getrlimit(resource.RLIMIT_CPU)==(30,30)
             and resource.getrlimit(resource.RLIMIT_AS)==(536870912,536870912)
             and os.sched_getaffinity(0)=={0},"shared hard process limits")
        need(sys.flags.isolated==sys.flags.no_site==1 and sys.dont_write_bytecode,"isolated stdlib process")
        need(sys.float_info.mant_dig==53 and sys.byteorder=="little","binary64 decoder")
        result=execute(runtime,path.parent);code=0
    except BaseException as e:
        result={"schema":"hepta.exposed17.viability-result.v1","status":"FAILED_PRESERVED",
            "error":repr(e),"traceback":traceback.format_exc(),"counts":snapshot(),
            "policy_freeze":FROZEN_PIN,"partial_counts_are_completed_lower_bounds":True,"automatic_retry":False}
    result.update(execution_protocol_sha256=EXECUTION_SHA,CPU_seconds=time.process_time()-cpu,
                  wall_seconds=time.monotonic()-START,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    pin=save("RESULT.json",result);save("READ_LEDGER.json",{"files":LEDGER})
    save("OUTPUT_MANIFEST.json",{"files":OUTPUTS.copy()})
    print(json.dumps({"status":result["status"],"result_sha256":pin["sha256"],
                     "counts":snapshot(),"wall_seconds":result["wall_seconds"]},sort_keys=True),flush=True)
    return code

if __name__=="__main__":
    raise RuntimeError("Only the separately reviewed single-process launcher may call entry().")
