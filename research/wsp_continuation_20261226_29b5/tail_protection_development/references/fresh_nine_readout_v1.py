"""Nine frozen policies on one new set of 512 IID/OOD pairs.

Eight complete original-Actor checkpoints and one terminal-side structural arm.
All comparison directions and numerical methods freeze before truth or entropy.
"""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import argparse,gzip,hashlib,json,math,os,struct,sys,time,traceback,types
CHECKPOINT_LABELS=("e6","b17","q46","naive_q46_b17","joint_b17_q","ball_direct","ball_adam","full_mlp_adam")
LABELS=CHECKPOINT_LABELS+("analytic_terminal",)
LAWS=("learned","independent")
COHORTS=("iid","ood","pooled")
COMPARISON_PRECEDENCE=("e6","ball_adam","ball_direct","full_mlp_adam","q46","naive_q46_b17","analytic_terminal","b17","joint_b17_q")
COMPARISONS=tuple((a,b) for i,a in enumerate(COMPARISON_PRECEDENCE) for b in COMPARISON_PRECEDENCE[:i])
PAIRS=512
FAMILY_SIZE=109080
NAMESPACE="hepta-wsp-29b5/e6-nine-readout-holdout-v1"
THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
SOURCE_FILES=("domain.py","policy_flow.py","empirical.py","evidence_io.py","actor_loader.py","actor_check.py","selection_contract.py","fp_environment.py","FENV_CONTRACT.private.json","reference/common.py","reference/original_loader.py","reference/original_ASSETS.json","reference/rn64_reference.py","reference/capture_head.py","reference/legacy_task.py","reference/joint_task.py","reference/joint_deploy.py","reference/graph.py")
PARENT={"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"}
LIMITS={"PCG64_constructor_attempts":1024,"original_single_proposal_attempts":1024,"original_rng_choice_calls":6144,"unique_physical_states":5461*1024,"unique_augmented_states":32768*1024,"policy_callback_attempts":9*5461*1024,"positive_decision_visits":18*32768*1024,"positive_flow_edge_visits":54*32768*1024,"conditional_PMF_attempts":18432,"complete_conditional_PMFs":18432}
BOUND_ARTIFACTS=("root_protocol","statistics_qualification","eta_calibration","error_ledger","mechanics_qualification","mechanics_source","execution_driver")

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



def network_words(obj):
    n=obj["network"]
    need(set(n)=={"w1","b1","w2","b2"},"NETWORK_FIELDS")
    need(len(n["w1"])==48 and all(len(v)==85 for v in n["w1"]) and len(n["b1"])==48,"ENCODER_EXTENT")
    need(len(n["w2"])==4 and all(len(v)==48 for v in n["w2"]) and len(n["b2"])==4,"HEAD_EXTENT")
    result={}
    for key in ("w1","b1","w2","b2"):
        if key.startswith("w"):
            for i,row in enumerate(n[key]):
                for j,value in enumerate(row):result[(key,i,j)]=value
        else:
            for i,value in enumerate(n[key]):result[(key,i)]=value
    need(len(result)==4324 and all(type(v) in (int,float) and math.isfinite(float(v)) for v in result.values()),"FINITE_NETWORK_4324")
    return {k:struct.pack("<d",float(v)) for k,v in result.items()}

def model_invariants(objects,contracts):
    p=objects["e6"];need(p["schema"]=="joint-policy-v1" and p["family"]=="renewal","ORIGINAL_E6")
    need(set(objects)==set(contracts)==set(CHECKPOINT_LABELS),"COMPLETE_MODEL_CONTRACTS")
    pw=network_words(p);all_words={l:network_words(c) for l,c in objects.items()};result={}
    for label in CHECKPOINT_LABELS:
        c=objects[label];cw=all_words[label];contract=contracts[label]
        need(set(c)==set(p),"COMPLETE_MODEL_FIELDS")
        for key in p:
            if key!="network":need(wire(c[key])==wire(p[key]),"PROTECTED_PHYSICAL_FIELD:"+key)
        scope=("none" if label=="e6" else "belief" if label in ("b17","ball_direct","ball_adam") else "Q" if label=="q46" else "full_mlp" if label=="full_mlp_adam" else "head")
        need(contract["support"]==scope,"DECLARED_PARAMETER_SUPPORT")
        changed=[k for k in pw if cw[k]!=pw[k]]
        for k in changed:
            allowed=(scope=="full_mlp" or scope=="head" and k[0] in ("w2","b2") or scope=="Q" and k[0] in ("w2","b2") and k[1]<3 or scope=="belief" and k[0] in ("w2","b2") and k[1]==3)
            need(allowed,"EDIT_OUTSIDE_DECLARED_SUPPORT")
        norm2=sum(((F(struct.unpack("<d",cw[k])[0])-F(struct.unpack("<d",pw[k])[0]))**2 for k in pw),F())
        need(type(contract["changed_F64_words"]) is int and len(changed)==contract["changed_F64_words"],"CHANGED_WORD_COUNT")
        need(norm2<=F(contract["maximum_squared_distance"]),"STORED_DISTANCE_CONTRACT")
        result[label]={"support":scope,"changed_F64_words":len(changed),"stored_delta_norm_squared_exact":str(norm2),"protected_physical_fields_unchanged":True}
    for k in pw:
        if k[0] in ("w2","b2"):
            need(all_words["naive_q46_b17"][k]==all_words["b17" if k[1]==3 else "q46"][k],"NAIVE_DECLARED_COMPOSITION")
            if k[1]==3:need(all_words["joint_b17_q"][k]==all_words["b17"][k],"JOINT_FIXED_B17_READOUT")
    return result

def analytic_spec(request):
    return {"schema":"hepta.wsp.analytic-terminal-side-graph.v1","policy":"analytic_terminal",
        "parent_checkpoint":request["models"]["e6"]["identity"],"original_actor_source":request["source_pins"]["reference/joint_deploy.py"],
        "implementation":request["evaluator_identity"],"entrypoint":"NineActualPolicy.analytic_terminal",
        "rule":"run complete E6 Actor; only if original action is 4 or 5 choose 5 iff original prediction bank[7] > 0.5, otherwise 4; preserve actions 0,1,2,3",
        "input_information":"same public and original F64 state as parent Actor; own checkpoint analytic bank only",
        "independent_evaluation_law_or_hidden_labels_input":False,"new_weight_changes":0,
        "preserves_parent_stopping_time_and_SUBMIT_type_by_construction":True,
        "finite_floating_bank_not_claimed_equal_to_exact_environment_posterior":True}

def policy_bindings(request):
    result={k:v["identity"] for k,v in request["models"].items()}
    item=request["analytic_terminal_graph"];raw=read(item["path"],item["identity"])
    need(json.loads(raw)==analytic_spec(request),"DECLARED_ANALYTIC_GRAPH")
    result["analytic_terminal"]=pin(raw)
    need(set(result)==set(LABELS),"NINE_POLICY_IDENTITIES")
    return result

def check_bound_artifacts(request):
    for name in BOUND_ARTIFACTS:
        item=request[name];read(item["path"],item["identity"])
    need(set(request["TRAIN_endpoint_evidence"])==set(CHECKPOINT_LABELS)-{"e6"},"ALL_TRAIN_ENDPOINTS_RETAINED")
    for label,items in request["TRAIN_endpoint_evidence"].items():
        need(type(items) is list and len(items)>=1,"ENDPOINT_EVIDENCE")
        for item in items:read(item["path"],item["identity"])

def prepare(request_path,output):
    start,wall=time.process_time(),time.monotonic();raw=read(request_path);r=json.loads(raw)
    need(r["pairs"]==PAIRS and r["namespace"]==NAMESPACE and set(r["models"])==set(CHECKPOINT_LABELS),"FIXED_DESIGN")
    need(r["models"]["e6"]["identity"]==PARENT,"ORIGINAL_PARENT_IDENTITY")
    need(r["evaluator_identity"]==pin(Path(__file__).read_bytes()),"REQUEST_EXECUTION_SOURCE")
    modelraw={k:read(v["path"],v["identity"]) for k,v in r["models"].items()}
    objects={k:json.loads(gzip.decompress(v)) for k,v in modelraw.items()}
    for k,v in objects.items():need(hashlib.sha256(wire(v)).hexdigest()==r["models"][k]["canonical_sha256"],"CANONICAL_CHECKPOINT")
    invariants=model_invariants(objects,r["model_contracts"])
    root=Path(r["source_root"]);need(set(r["source_pins"])==set(SOURCE_FILES),"COMPLETE_SOURCE_PINS")
    source={n:pin(read(root/n,r["source_pins"][n])) for n in SOURCE_FILES}
    assets=json.loads(read(root/"reference/original_ASSETS.json"))
    for n,ident in assets["learned_sources"].items():read(root/"reference/assets/learned"/n,ident)
    read(root/"reference/assets/learned/generator.json",assets["generator"])
    statsraw=read(r["statistics"]["path"],r["statistics"]["identity"])
    st=module("prepare_stats",statsraw,r["statistics"]["path"]);stat_inputs={}
    for n,(sz,sha) in st.PINS.items():
        ident={"bytes":sz,"sha256":sha};read(Path(r["statistic_root"])/n,ident);stat_inputs[n]=ident
    need(r["eta_calibration"]["identity"]=={"bytes":st.CALIBRATION_PIN[0],"sha256":st.CALIBRATION_PIN[1]},"ETA_CALIBRATION_IDENTITY")
    need(st.POLICIES==LABELS and st.COMPARISONS==COMPARISONS and st.FAMILY_SIZE==FAMILY_SIZE and st.LOG_UPPER==20 and st.FAILURE_ALPHA==F(1,1000),"STATISTIC_FAMILY")
    check_bound_artifacts(r)
    qualification=json.loads(read(r["statistics_qualification"]["path"],r["statistics_qualification"]["identity"]))
    need(qualification["passed"] is True and qualification["source_sha256"]==r["statistics"]["identity"]["sha256"] and qualification["simultaneous_family_size"]==FAMILY_SIZE and qualification["nonzero_hinge_coordinate_checks"]==FAMILY_SIZE,"COMPLETE_STATISTICS_QUALIFICATION")
    mechanics=json.loads(read(r["mechanics_qualification"]["path"],r["mechanics_qualification"]["identity"]))
    need(mechanics["passed"] is True and mechanics["evaluator"]==r["evaluator_identity"] and mechanics["source"]==r["mechanics_source"]["identity"],"SAME_EXECUTED_MECHANICS_SOURCE")
    need(mechanics["models"]=={k:pin(v) for k,v in modelraw.items()} and mechanics["complete_conditional_PMFs"]==36 and mechanics["old_seen_world_executions"]==2 and mechanics["new_entropy_acquisitions"]==0 and mechanics["new_generator_draws"]==0,"ALL_MODELS_OLD_WORLD_MECHANICS_QUALIFIED")
    design=json.loads(read(r["root_protocol"]["path"],r["root_protocol"]["identity"]))
    need(design["namespace"]==NAMESPACE and design["pairs"]==PAIRS and tuple(design["policies"])==LABELS and tuple(map(tuple,design["comparisons"]))==COMPARISONS,"DESIGN_NAMESPACE_EXTENT_COMPARISONS")
    policies=policy_bindings(r)
    frozen_ns=time.time_ns()
    f={"schema":"hepta.wsp.nine-readout-fresh-freeze.v1","candidate_frozen_unix_ns":frozen_ns,
       "policy_pins":policies,"request":r,"request_identity":pin(raw),"evaluator":pin(Path(__file__).read_bytes()),
       "sources":source,"learned_sources":assets["learned_sources"],"generator":assets["generator"],
       "evaluation_sources":assets["evaluation_sources"],"statistics_inputs":stat_inputs,
       "model_pins":{k:pin(v) for k,v in modelraw.items()},"model_invariants":invariants,
       "models_and_analysis_frozen_before_truth_or_entropy":True,"entropy_acquisitions":0,
       "truth_numeric_file_reads":0,"new_world_or_Actor_calls":0,"old_holdout_reads_in_freeze_process":0,
       "design_uses_previous_baseline_holdout_for_eta":True,"previous_research_informs_design":True,
       "CPU_seconds":time.process_time()-start,"wall_seconds":time.monotonic()-wall}
    identity=put(output,wire(f));print(json.dumps({"phase":"PREPARED","output":str(output),"identity":identity}),flush=True)

class NineActualPolicy:
    def __init__(self,np,actors,legal,choose,check,contract,fenv,controls,counts):
        self.np,self.actors,self.legal,self.choose,self.check,self.contract=np,actors,legal,choose,check,contract
        self.fenv,self.controls,self.counts=fenv,controls,counts;self.rows=[];self.reference={}
        self.pins={l:{k:pin(v.tobytes(order="C")) for k,v in a.network.items()} for l,a in actors.items()}
    @staticmethod
    def analytic_terminal(prediction,parent_action):
        if parent_action not in (4,5):return parent_action
        p=prediction["bank"][7]
        need(type(p) is float and math.isfinite(p) and 0<=p<=1,"FINITE_OWN_BANK_PROBABILITY")
        return 5 if p>.5 else 4
    def __call__(self,label,public,state,mask,state_key):
        need(label in LABELS and self.legal(public,state)==mask and wire(state)==state_key,"MODEL_INPUT")
        role="e6" if label=="analytic_terminal" else label;actor=self.actors[role]
        need(all(pin(v.tobytes(order="C"))==self.pins[role][k] for k,v in actor.network.items()),"FROZEN_NETWORK_WORDS")
        before=self.fenv.observe();need(before["controls"]==self.controls,"FENV_BEFORE")
        pr,sr=wire(public),wire(state);self.counts[label+"_full_Actor_predict_attempts"]+=1;budget(self.counts)
        cpu,wall=time.process_time_ns(),time.monotonic_ns();prediction=actor.predict(public,state)
        cpu_used,wall_used=time.process_time_ns()-cpu,time.monotonic_ns()-wall
        for prefix in ("full_Actor_predict",label+"_full_Actor_predict"):
            self.counts[prefix+"_CPU_ns"]+=cpu_used;self.counts[prefix+"_wall_ns"]+=wall_used
        self.counts[label+"_full_Actor_predict_returns"]+=1;self.counts[role+"_selected_role_forward_returns"]+=1
        after=self.fenv.observe();need(after["controls"]==self.controls,"FENV_AFTER")
        raw=self.check.prediction_bytes(prediction);refkey=(role,pin(pr)["sha256"],pin(sr)["sha256"])
        if refkey in self.reference:
            need(self.reference[refkey]==raw,"SAME_ROLE_STATE_OUTPUT_WORD_IDENTITY");self.counts["repeated_role_state_word_identities"]+=1
        else:self.reference[refkey]=raw
        legal=tuple(i for i,v in enumerate(mask) if v)
        original_action=self.choose(prediction,mask);exact=self.contract.exact_argmax(self.contract.words(raw["q6"],6),legal)
        need(type(original_action) is int and original_action==exact and mask[original_action],"ORIGINAL_ARGMAX")
        action=original_action
        if label=="analytic_terminal":
            cpu,wall=time.process_time_ns(),time.monotonic_ns();action=self.analytic_terminal(prediction,original_action)
            cpu_used,wall_used=time.process_time_ns()-cpu,time.monotonic_ns()-wall
            self.counts["analytic_terminal_rule_CPU_ns"]+=cpu_used;self.counts["analytic_terminal_rule_wall_ns"]+=wall_used
            self.counts["analytic_terminal_rule_decisions"]+=1
            self.counts["analytic_terminal_side_changes"]+=int(action!=original_action)
            need(action==original_action or original_action in (4,5) and action in (4,5),"TERMINAL_SIDE_ONLY")
        need(type(action) is int and mask[action],"RETURNED_LEGAL_ACTION")
        need(wire(public)==pr and wire(state)==sr,"MODEL_INPUTS_UNCHANGED")
        self.rows.append({"label":label,"selected_actor_role":role,"public":pin(pr),"state":pin(sr),"tick":state["tick"],
          "legal":list(legal),"original_Actor_action":original_action,"action":action,
          "structural_action_override":action!=original_action,"prediction_f64le_hex":{k:v.hex() for k,v in raw.items()},
          "fenv_before":before,"fenv_after":after,"original_full_predict":True,
          "no_evaluation_law_or_exact_fee_or_hidden_labels_model_input":True})
        return action
    def take(self):v,self.rows=self.rows,[];self.reference.clear();return v

def structural_scope_record(values):
    """Post-evaluation checks; never available to a decision callback."""
    rows={}
    for law in LAWS:
        parent,child=values[law]["e6"],values[law]["analytic_terminal"]
        marginals=[]
        for value in (parent,child):
            marginal={}
            for (payoff,n),mass in value["joint"].items():marginal[n]=marginal.get(n,F())+mass
            marginals.append(marginal)
        need(marginals[0]==marginals[1] and parent["fees"]==child["fees"] and parent["completion"]==child["completion"],"STRUCTURAL_STOPPING_SCOPE")
        pc=cc=F();minimum=F()
        for x in sorted(set(parent["payoff"])|set(child["payoff"])):
            pc+=parent["payoff"].get(x,F());cc+=child["payoff"].get(x,F())
            minimum=min(minimum,pc-cc)
        rows[law]={"full_calls_distribution_identical":True,"expected_fees_identical":True,
            "completion_probability_identical":True,"parent_minus_child_minimum_CDF":str(minimum),
            "own_bank_rule_actual_FOSD":minimum>=0,"mean_improvement":str(child["mean"]-parent["mean"]),
            "diagnostic_only_no_action_selection_or_quality_override":True}
    return rows

class CountedRng:
    def __init__(self,rng):self.rng,self.calls=rng,0
    def choice(self,*a,**kw):self.calls+=1;return self.rng.choice(*a,**kw)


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
    return {"schema":"hepta.wsp.nine-readout-pooled-enclosures.v1","pairs":PAIRS,
       "rows":[{"cohort":c,"law":law,"label":l,**v} for (c,law,l),v in rows.items()],"differences":diff,"production_eligible":False}


def run(freeze_path,outdir):
    start,wall=time.process_time(),time.monotonic();fr=read(freeze_path);f=json.loads(fr);r=f["request"]
    need(f["evaluator"]==pin(Path(__file__).read_bytes()),"EXECUTED_SOURCE")
    need(r["pairs"]==PAIRS and type(r["namespace"]) is str and r["namespace"]==NAMESPACE and set(r["models"])==set(CHECKPOINT_LABELS),"FIXED_RUN_REQUEST")
    need(all(os.environ.get(k)=="1" for k in THREAD_KEYS),"SINGLE_THREAD_ENV")
    root=Path(r["source_root"]);source={n:read(root/n,ident) for n,ident in f["sources"].items()}
    check_bound_artifacts(r)
    rawmodels={k:read(v["path"],v["identity"]) for k,v in r["models"].items()}
    objects={k:json.loads(gzip.decompress(v)) for k,v in rawmodels.items()};need(model_invariants(objects,r["model_contracts"])==f["model_invariants"],"FROZEN_PARAMETER_GEOMETRY")
    need(policy_bindings(r)==f["policy_pins"],"FROZEN_NINE_POLICY_ARTIFACTS")
    guard=module("evidence_io",source["evidence_io.py"],root/"evidence_io.py")
    domain=module("domain",source["domain.py"],root/"domain.py")
    domain.LABELS,domain.PAIRS,domain.WORLDS=LABELS,PAIRS,1024
    mods={};ordered=(("common","reference/common.py"),("original_loader","reference/original_loader.py"),
       ("rn64_reference","reference/rn64_reference.py"),("selection_contract","selection_contract.py"),
       ("capture_head","reference/capture_head.py"),("actor_loader","actor_loader.py"),("actor_check","actor_check.py"),
       ("fp_environment","fp_environment.py"),("policy_flow","policy_flow.py"),("empirical","empirical.py"))
    for name,path in ordered:mods[name]=module(name,source[path],root/path)
    sr=read(r["statistics"]["path"],r["statistics"]["identity"]);statsmod=module("frozen_head_statistics",sr,r["statistics"]["path"])
    outdir=Path(outdir);outdir.mkdir(parents=True,exist_ok=False,mode=0o700)
    out=guard.Artifacts(outdir,total=256<<20,per_file=64<<20);counts=Counter();clocks={};failure=None
    result={"schema":"hepta.wsp.nine-readout-fresh-result.v1","passed":False,"production_eligible":False,
        "freeze":pin(fr),"models":f["model_pins"],"policies":f["policy_pins"],"candidate_frozen_unix_ns":f["candidate_frozen_unix_ns"],"old_holdout_reads_during_new_execution":0,"design_uses_previous_baseline_holdout_for_eta":True,"old_TRAIN_raw_state_reads_for_action_selection":0,"TRAIN_endpoint_evidence_bytes_rechecked":True,
        "checkpoint_writes":0,"model_updates":0,"entropy_acquisitions":0}
    actors=fingerprints=fenv=independent=controls=None;numeric={"binary_identities":{}}
    import numpy as np
    try:
        out.put_json("FROZEN_BINDING.private.json",f)
        assets=json.loads(source["reference/original_ASSETS.json"])
        interfaces=mods["original_loader"].load_learned(np,root/"reference/assets/learned",assets["learned_sources"],assets["generator"])
        loader=mods["actor_loader"];Policy,legal,argmax,capsule=loader.load(np,{n:source["reference/"+n] for n in loader.PINS},counts)
        actors={label:Policy(objects[label]) for label in CHECKPOINT_LABELS};check=mods["actor_check"]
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
        stats=getattr(statsmod,r["statistics"]["class"])(Path(r["statistic_root"]),expected_pairs=PAIRS,
            evidence_scope="prospective-fixed-pairs-external-provenance-required",candidate_eta=statsmod.COHORT_ETA_TEXT.copy(),
            candidate_bindings={k:f["policy_pins"][k] for k in statsmod.CANDIDATES})
        out.put_json("STATISTICAL_BINDING.json",stats.binding)
        pools={(c,law,l):mods["empirical"].Pool(PAIRS if c!="pooled" else 1024,stats.upper[c],counts)
            for c in COHORTS for law in LAWS for l in LABELS}
        same={(c,law,ca,pa):{"payoff":True,"calls":True} for c in COHORTS for law in LAWS for ca,pa in COMPARISONS}
        seal=wire({"stage":"candidates_frozen","selection_law":"learned","models":f["model_pins"],
            "freeze":pin(fr),"statistics":r["statistics"]["identity"],"new_entropy_acquisitions_so_far":0})
        out.put("CANDIDATES_BEFORE_TRUTH_AND_ENTROPY.private.json",seal)
        started_ns=time.time_ns();need(started_ns>f["candidate_frozen_unix_ns"],"ACTUAL_CHRONOLOGY")
        result["holdout_started_unix_ns"]=started_ns
        out.put_json("HOLDOUT_STARTED.private.json",{"holdout_started_unix_ns":started_ns,"candidate_frozen_unix_ns":f["candidate_frozen_unix_ns"],"freeze":pin(fr),"policies":f["policy_pins"]})
        independent=mods["original_loader"].load_independent_tables(np,interfaces,actors["e6"],
            Path(r["evaluation_root"]),assets["evaluation_sources"],seal,pin(seal))
        counts["independent_saved_table_loads"]+=1
        out.put_json("ENTROPY_INTENT.private.json",{"schema":"hepta.wsp.entropy-intent.v1","bytes":16384,
            "pairs":512,"source":"os.urandom","namespace":r["namespace"],"freeze":pin(fr),"models":f["model_pins"],
            "randomness_is_external_assumption":True,"retry":False,"seed_or_world_redraw":False,"duplicates_retained":True})
        counts["entropy_acquisition_attempts"]+=1;tape=os.urandom(16384);counts["entropy_acquisition_returns"]+=1
        need(len(tape)==16384,"COMPLETE_ENTROPY");tapeid=out.put("ENTROPY.private.bin",tape);result["entropy_acquisitions"]=1
        out.put_json("ENTROPY_RETAINED.private.json",{"identity":tapeid,"freeze":pin(fr)})
        proposals=[];seen=set();gc,gw=time.process_time(),time.monotonic()
        for index in range(PAIRS):
            for offset,split in enumerate(("iid","ood")):
                pos=2*index+offset;seed=int.from_bytes(tape[16*pos:16*(pos+1)],"big")
                counts["PCG64_constructor_attempts"]+=1;generator=np.random.default_rng(seed)
                need(type(generator.bit_generator) is np.random.PCG64,"FIXED_PCG64");rng=CountedRng(generator)
                dom=interfaces.ctx.protocol["train_domain" if split=="iid" else "ood_domain"]
                counts["original_single_proposal_attempts"]+=1
                try:public=interfaces.draw({"namespace":r["namespace"],"prior_distances":interfaces.ctx.protocol["prior_distances"]},interfaces.ctx,dom,rng,split,index)
                finally:counts["original_rng_choice_calls"]+=rng.calls
                counts["original_single_proposal_returns"]+=1
                need(rng.calls==6 and public["id"]==r["namespace"]+"/"+split+"/"+str(index),"ORIGINAL_SIX_CHOICES")
                sig=hashlib.sha256(interfaces.signature(public).encode()).hexdigest()
                row={"split":split,"index":index,"pair_id":index,"tape_block":pos,"public":public,
                    "signature_sha256":sig,"duplicate_in_current_sample":sig in seen,"historical_uniqueness_checked":False}
                out.put_json("proposals/"+split+"/"+f"{index:04d}"+".json",row);proposals.append(row);seen.add(sig);budget(counts)
        need(len(proposals)==1024 and counts["original_rng_choice_calls"]==6144,"NO_REDRAW")
        clocks["sampling"]={"CPU_seconds":time.process_time()-gc,"wall_seconds":time.monotonic()-gw}
        out.put_json("SAMPLING.private.json",{"pairs":512,"worlds":1024,"entropy":tapeid,"namespace":r["namespace"],
            "original_proposal":interfaces.proposal_identity,"duplicates_retained":len(proposals)-len(seen),
            "choice_calls":6144,"entropy_is_external_assumption":True,"independent_unit":"IID/OOD index pair","seed_or_world_redraws":0})
        callback=NineActualPolicy(np,actors,legal,argmax,check,mods["selection_contract"],fenv,controls,counts)

        for index in range(PAIRS):
            pair={}
            for offset,split in enumerate(("iid","ood")):
                row=proposals[2*index+offset];need(row["pair_id"]==index and row["split"]==split,"PAIR_ORDER")
                out.progress({"phase":"WORLD_INTENT","index":index,"split":split,"counts":dict(counts)})
                wc,ww=time.process_time(),time.monotonic()
                world=mods["policy_flow"].ReachableOriginalPolicy(row["public"],interfaces,actors["e6"],independent,callback,counts,budget)
                values={};pcpu=time.process_time_ns();pwall=time.monotonic_ns()
                for law in LAWS:
                    values[law]={}
                    for l in LABELS:
                        lcpu,lwall=time.process_time_ns(),time.monotonic_ns();values[law][l]=world.evaluate(law,l)
                        counts[law+"_"+l+"_PMF_CPU_ns"]+=time.process_time_ns()-lcpu
                        counts[law+"_"+l+"_PMF_wall_ns"]+=time.monotonic_ns()-lwall
                counts["complete_PMF_including_Actor_CPU_ns"]+=time.process_time_ns()-pcpu
                counts["complete_PMF_including_Actor_wall_ns"]+=time.monotonic_ns()-pwall
                diag_cpu,diag_wall=time.process_time_ns(),time.monotonic_ns()
                scope_record=structural_scope_record(values)
                counts["structural_postcheck_CPU_ns"]+=time.process_time_ns()-diag_cpu
                counts["structural_postcheck_wall_ns"]+=time.monotonic_ns()-diag_wall
                counts["structural_postcheck_worlds"]+=1
                record={"schema":"hepta.wsp.nine-readout-world-pmfs.v1","name":row["public"]["id"],
                    "split":split,"index":index,"pair_id":index,"public":row["public"],"models":f["model_pins"],"policies":f["policy_pins"],
                    "structural_scope_postchecks":scope_record,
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
                out.gzip_lines("actions/"+suffix+".jsonl.gz",callback.take())
                counts["fresh_worlds_complete"]+=1
                clocks["world_CPU_seconds"]=clocks.get("world_CPU_seconds",0.)+time.process_time()-wc
                clocks["world_wall_seconds"]=clocks.get("world_wall_seconds",0.)+time.monotonic()-ww
                out.progress({"phase":"WORLD_COMPLETE","index":index,"split":split,"counts":dict(counts)})
            sc,sw=time.process_time(),time.monotonic();stats.accumulate_pair(index,pair["iid"],pair["ood"]);counts["paired_statistics_updates"]+=1
            clocks["statistics_CPU_seconds"]=clocks.get("statistics_CPU_seconds",0.)+time.process_time()-sc
            clocks["statistics_wall_seconds"]=clocks.get("statistics_wall_seconds",0.)+time.monotonic()-sw
            if (index+1)%16==0:print(json.dumps({"phase":"PAIR_COMPLETE","pairs":index+1,"counts":dict(counts),"CPU_seconds":time.process_time()-start}),flush=True)
        need(counts["fresh_worlds_complete"]==1024 and counts["complete_conditional_PMFs"]==18432 and counts["paired_statistics_updates"]==512,"COMPLETE_FIXED_SAMPLE")
        report=stats.report();empirical=pooled_report(pools,same)
        out.put_json("PAIRED_STATISTICS.json",report);out.put_json("EMPIRICAL_POOLED_ENCLOSURES.json",empirical)
        out.put_json("MOMENTS.private.json",{k:v.record() for k,v in stats.moments.items()})
        need(counts["analytic_terminal_rule_decisions"]==counts["analytic_terminal_full_Actor_predict_returns"],"ONE_RULE_PER_STRUCTURAL_DECISION")
        clocks["PMF_flow_callbacks_excluding_forward_and_side_rule_CPU_seconds"]=(counts["complete_PMF_including_Actor_CPU_ns"]-counts["full_Actor_predict_CPU_ns"]-counts["analytic_terminal_rule_CPU_ns"])/1e9
        result.update(passed=True,pairs=512,worlds=1024,complete_conditional_PMFs=18432,statistics_binding=pin(stats._binding_bytes),
            sampling_entropy=tapeid,declared_source_law_audit=dict(interfaces.checked_audit),
            population_claim_requires_sampling_and_environment_provenance=True,no_population_pass_inferred_from_training=True,
            original_N_counts_task_decisions_only=True,auxiliary_compute_priced_in_original_J=False,
            all_frozen_TRAIN_failure_endpoints_retained=True,no_holdout_candidate_selection=True,
            structural_terminal_side_rule_uses_own_bank_only=True)
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc(limit=20)}
        result["passed"]=False;result["failure"]=failure
    finally:
        try:
            if actors is not None and fingerprints is not None:
                after={k:mods["actor_check"].actor_fingerprint(np,a) for k,a in actors.items()}
                need(wire(after)==wire(fingerprints),"EIGHT_CHECKPOINT_ACTORS_UNCHANGED");out.put_json("ACTOR_IDENTITIES_AFTER.private.json",after)
            for n,ident in f["sources"].items():read(root/n,ident)
            for n,ident in f["learned_sources"].items():read(root/"reference/assets/learned"/n,ident)
            read(root/"reference/assets/learned/generator.json",f["generator"])
            check_bound_artifacts(r)
            for p,ident in numeric["binary_identities"].items():read(p,ident)
            for l,item in r["models"].items():read(item["path"],item["identity"])
            need(policy_bindings(r)==f["policy_pins"],"FINAL_POLICY_ARTIFACT_IDENTITY")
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
