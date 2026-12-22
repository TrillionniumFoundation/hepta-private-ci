"""Independent R2 finite-probe and counterfamily carrier using the accepted local bounded capture library."""
import hashlib,json,os,stat,sys,time
from pathlib import Path
_ENTRY_TIME=time.monotonic()
_ENTRY_RAW=sys.stdin.buffer.read(524289)
if len(sys.argv)!=2 or not 0<len(_ENTRY_RAW)<=524288 or hashlib.sha256(_ENTRY_RAW).hexdigest()!=sys.argv[1]:
    raise ValueError("whole bounded independent R2 envelope")
_BASE_PATH=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-j1-rog-baseline-v1/source/ROG_OUTER.py")
_BASE_PIN={"bytes":37466,"sha256":"0c644d7bc5edcaad5e0d90dc9ee5a6d8311c1ea39060942c0510bc00bbebb9e3","git_blob":"325747ee4d317d7b2fd40ad59a2bbff11bb65027"}
def _entry_stamp(s):return(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_uid,s.st_nlink)
_fd=os.open(_BASE_PATH,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(_fd,"rb") as _stream:
    _before=os.fstat(_stream.fileno())
    if not(stat.S_ISREG(_before.st_mode) and _before.st_nlink==1 and _before.st_uid==os.geteuid() and stat.S_IMODE(_before.st_mode)==0o600):raise ValueError("owned ordinary baseline transport")
    _BASE_RAW=_stream.read(37467)
    if _entry_stamp(_before)!=_entry_stamp(os.fstat(_stream.fileno())) or _entry_stamp(_before)!=_entry_stamp(_BASE_PATH.lstat()):raise ValueError("stable baseline transport")
if len(_BASE_RAW)!=_BASE_PIN["bytes"] or hashlib.sha256(_BASE_RAW).hexdigest()!=_BASE_PIN["sha256"]:raise ValueError("whole actually executed baseline transport")
_ENTRY_NAME=__name__
__name__="_hepta_j1_baseline_transport_library"
exec(compile(_BASE_RAW,str(_BASE_PATH),"exec"),globals())
__name__=_ENTRY_NAME
START=_ENTRY_TIME
_BASE_PREPARE=prepare
import types
_R2_REG=json.loads("{\"bytes\":5142,\"sha256\":\"60322d89ff1d2221935720fbd83277b39e9a836d6f49aa8bea4e1b226f1a47c1\",\"git_blob\":\"1365d762e94c2320556405cad1b18b24b7ad926f\"}")
_BACKEND=json.loads("{\"bytes\":3898,\"sha256\":\"22dea0696185c2df69a9ae893abbabbe2ae0e5f077bad670c5ffce90d76a77a1\",\"git_blob\":\"6bafb11743d2216576a93b53a6736a0044066cc8\"}")
_PYTHON=json.loads("{\"requested\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"resolved\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"bytes\":8020928,\"sha256\":\"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f\"}")
_RUNTIME=json.loads("{\"python\":\"3.12.3\",\"torch\":\"2.14.1+cpu\",\"device\":\"cpu\"}")
CALLER=(20677,"4ceed29a81f1411e04fc7f40d858c00614eedfa268b2b398795639c4092406c4")
_FAMILIES=["adaptive_vertex","simultaneous_dyadic16"]
_ARMS=["mean","implicit_cubic_q8over9"]
_PRICES=[["1","1"],["1","2"],["1","4"]]
_ALL_INPUTS=json.loads("{\"neural_media_codecs.py\":[11489,\"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36\"],\"neural_media_model.py\":[42699,\"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8\"],\"actual_ndu_assessment.py\":[21617,\"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d\"],\"joint_core.py\":[34123,\"99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b\"],\"ENCODER_ACTUAL.json\":[51958,\"66d6c7023862f056758b1f1eabff7d594eabad79cf20dc8cb7515cc80e5e5346\"],\"THETA0.f32\":[3308492,\"677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8\"],\"CURRENT.f32\":[3308492,\"730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2\"],\"BANK_ORIGINALS.tar.gz\":[1197506,\"dc4935329d560550f84865584f2474f75160c94b5a806ea7875ad3126f861c52\"],\"J1_LOADER.py\":[29784,\"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548\"],\"j4_allocation.py\":[10682,\"2d3eb109dae886f058b3675111004952069de4aa7855ea55a4c450863531aa96\"],\"j4_seven_assessment.py\":[32310,\"52e440779971eebe429ba2c1ed061aa32237c9e1d1e316ff9fd9c06467bee4dd\"],\"r1_native_residual.py\":[7673,\"a1e927a2f0c2054c963259d4bf1f6f2d4f881a275c254cb458d70ed71512a48d\"],\"r1_core.py\":[71983,\"b20ac3ad7059118974705e0fdfe45cf441af43636ca343f0594a085afae27e16\"],\"R2_REGISTRATION.json\":[5142,\"60322d89ff1d2221935720fbd83277b39e9a836d6f49aa8bea4e1b226f1a47c1\"]}")
_ORIGINAL_INPUT_ROOT="/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1"
_TASK_ROOT="/home/qian-qi/HeptaRuntimeTasks"
def request_from_config(c):
    rows=[x for x in c["files"] if x["name"]=="R2_REQUEST.json"]
    need(len(rows)==1 and rows[0]["bytes"]<=4096,"one whole bounded scientific request")
    raw=inline(rows[0]);r=parse(raw)
    caller=inline(c["caller"]);need((len(caller),sha(caller))==CALLER,"same frozen scientific request validator")
    module=types.ModuleType("_r2_frozen_request_validation");module.__file__="<frozen-R2-request-validation>"
    exec(compile(caller,module.__file__,"exec"),module.__dict__)
    module.validate_request(r)
    need(r["phase"] in ("probe_train","pool_train") and r["registration_sha256"]==_R2_REG["sha256"],
         "only finite R2 probe or counterfamily phase")
    return raw,r

def phase_root(phase,probe_id):
    need(phase in ("probe_train","pool_train") and type(probe_id) is int and 0<=probe_id<12,
         "one of twelve fixed R2 origins")
    return _TASK_ROOT+("/ndu-r2-probe-v1-" if phase=="probe_train" else "/ndu-r2-pool-v1-")+str(probe_id).zfill(2)

def expected_point_sources(r):
    if r["phase"]=="pool_train":
        return {"CURRENT.f32":phase_root("probe_train",r["pool_origin"]["probe_id"])+"/work/R2_CANDIDATE.f32"}
    base=_TASK_ROOT+"/ndu-r1-byte-anchor-baseline-v1-"+str(_FAMILIES.index(r["allocation_family"])).zfill(2)
    return {"CURRENT.f32":_ORIGINAL_INPUT_ROOT+"/CURRENT.f32",
            "R2_BASELINE.json.gz":base+"/work/R1_COHORT.json.gz"}

def admit_config(raw):
    global ROOT
    need(raw==_ENTRY_RAW and sha(raw)==sys.argv[1],"same complete immutable phase envelope")
    c=parse(raw)
    fields={"schema","root","phase","allocation_family","owning_task","run_nonce","outer_source","outer_requested",
            "affinity_cpu","python","runtime","backend_receipt","files","caller","bootstrap","registration","declaration"}
    need(set(c)==fields and c["schema"]=="hepta.R2.rog-phase-envelope.v1","one bounded independent R2 phase")
    _,r=request_from_config(c)
    ROOT=Path(phase_root(r["phase"],r["probe_id"]))
    need(c["root"]==str(ROOT) and c["owning_task"]==ROOT.name and
         c["phase"]==r["phase"] and c["allocation_family"]==r["allocation_family"] and
         re.fullmatch(r"[0-9a-f]{32}",c["run_nonce"]) is not None,"fixed single-slot identity, never replayed silently")
    need(c["outer_requested"]=={"host":"rog","cpu_quota_percent":100,"memory_max_bytes":536870912,"nice":15,"timeout_seconds":120},
         "unchanged additional outer caps")
    need(c["runtime"]==_RUNTIME and c["python"]==_PYTHON and c["affinity_cpu"]==0 and 0 in os.sched_getaffinity(0),
         "same actual qualified backend")
    args=sys.orig_argv
    need(args.count("-c")==1 and "-I" in args[:args.index("-c")] and "-B" in args[:args.index("-c")],
         "actual isolated no-bytecode source entry")
    source=args[args.index("-c")+1].encode()
    need(pin(source)==c["outer_source"] and (len(inline(c["caller"])),c["caller"]["sha256"])==CALLER and
         (len(inline(c["bootstrap"])),c["bootstrap"]["sha256"])==BOOTSTRAP,"whole actual new outer and unchanged caller/bootstrap")
    return c,source

def admit_registration(c):
    raw=inline(c["registration"]);need(pin(raw)==_R2_REG,"same complete independent R2 scientific registration")
    reg=parse(raw)
    need(reg["family_id"]=="R2_shared_audio_constraint_probe_v1" and reg["runtime"]==_RUNTIME and
         reg["sources"]["caller"]==pin(inline(c["caller"])) and reg["allocation_families"]==_FAMILIES,
         "same independent finite scientific family")
    backend=inline(c["backend_receipt"]);need(pin(backend)==_BACKEND,"original actual backend evidence")
    observed=parse(backend)
    need(observed["observation"]["backend_ready"] is True and observed["terminal"]["exit_code"]==0 and
         observed["terminal"]["output_complete"] is True and match_runtime(observed["observation"],c["runtime"]),
         "actual prior successful same-limit backend")
    return raw,reg,backend

def admit_inputs(c,registration_raw):
    request_raw,r=request_from_config(c);files=c["files"];expected=dict(_ALL_INPUTS)
    expected["CURRENT.f32"]=[3308492,r["current_sha256"]]
    expected["R2_REQUEST.json"]=[len(request_raw),sha(request_raw)]
    points=expected_point_sources(r)
    paths={"THETA0.f32":_ORIGINAL_INPUT_ROOT+"/THETA0.f32",
           "BANK_ORIGINALS.tar.gz":_ORIGINAL_INPUT_ROOT+"/BANK_ORIGINALS.tar.gz",**points}
    if r["phase"]=="probe_train":
        expected["R2_BASELINE.json.gz"]=[r["baseline"]["bytes"],r["baseline"]["sha256"]]
    count=16 if r["phase"]=="probe_train" else 15
    need(type(files) is list and len(files)==len({x["name"] for x in files})==count and
         {x["name"] for x in files}==set(expected),"one exact bounded complete point-specific input set")
    bodies={};origins=[{"path":str(_BASE_PATH),**_BASE_PIN}]
    for row in files:
        need((row["bytes"],row["sha256"])==tuple(expected[row["name"]]) and
             type(row["bytes"]) is int and 0<row["bytes"]<=MAX_FILE,"whole registered or actual-point scientific input")
        if row["name"] in paths:
            need(set(row)=={"name","bytes","sha256","source_path"} and row["source_path"]==paths[row["name"]],
                 "actual common initializer or complete counterfamily candidate source")
            body=strict_read(Path(row["source_path"]),row["bytes"],row["sha256"],True)
            origins.append({"path":row["source_path"],**pin(body)})
        else:
            need(set(row)=={"name","bytes","sha256","content"},"whole fixed inline source")
            body=inline(row)
        bodies[row["name"]]=body
    need(bodies["R2_REGISTRATION.json"]==registration_raw and bodies["R2_REQUEST.json"]==request_raw and
         sum(map(len,bodies.values()))<=8388608,"unchanged original aggregate private-input cap")
    if r["phase"]=="probe_train":
        baseline=parse(gunzip(bodies["R2_BASELINE.json.gz"],4194304))
        need(baseline["schema"]=="hepta.r1.seven-leaf-baseline.v1" and
             baseline["family"]==r["allocation_family"] and baseline["checkpoint_sha256"]==r["current_sha256"] and
             baseline["beta"]==r["beta"] and baseline["context_ids"]==TRAIN_IDS,
             "baseline and theta/beta are the very same accepted point, HOLD never substitutes its candidate")
    manifest_raw=inline(c["declaration"]);manifest=parse(manifest_raw)
    declared={"schema":"hepta-private-input-manifest-v1","owning_task":c["owning_task"],"is_private":True,
              "license_name":"Proprietary","total_bytes":sum(map(len,bodies.values())),
              "files":[{"name":x["name"],"path":str(ROOT/"inputs"/x["name"]),"bytes":x["bytes"],"sha256":x["sha256"]} for x in files]}
    need(manifest==declared,"all actual point-specific private paths and whole hashes")
    return bodies,origins,manifest_raw,manifest

def prepare(c,raw,source,report):
    ctx=_BASE_PREPARE(c,raw,source,report)
    ctx["saved"].append(private_file(ROOT/"source"/"BASE_TRANSPORT.py",_BASE_RAW))
    for name in ("J1_LOADER.py","j4_allocation.py","j4_seven_assessment.py","r1_native_residual.py","r1_core.py"):
        size,digest=_ALL_INPUTS[name];body=strict_read(ROOT/"inputs"/name,size,digest,True)
        compile(body,str(ROOT/"inputs"/name),"exec");report["compiled_without_execution"].append(name)
    request_raw,r=request_from_config(c);ctx["request"]=r
    report.update(input_count=len(c["files"]),phase=r["phase"],allocation_family=r["allocation_family"],
        arm=r["arm"],probe_id=r["probe_id"],scale=r["scale"],input_beta=r["beta"],science_entry_attempts=0,
        base_transport_source=_BASE_PIN,original_J1_J2_J3_J4_R1_scientific_registrations_changed=False,
        R2_scientific_registration_sha256=_R2_REG["sha256"],scientific_request=pin(request_raw),
        point_source_paths=expected_point_sources(r),
        actual_prior_receipt_authentication="External ROOT full-original admission; native request parser enforces finite structure and theta/beta/baseline hashes, not receipt authenticity.")
    report.pop("baseline_science_entry_attempts",None)
    return ctx

from fractions import Fraction as _F
import math,struct
def qfrac(value):
    need(type(value) is list and len(value)==2 and all(type(x) is str for x in value),"exact rational pair")
    v=_F(int(value[0]),int(value[1]))
    need(value==[str(v.numerator),str(v.denominator)],"canonical exact rational")
    return v


def finite_words(value,count):
    need(type(value) is str and len(value)==8*count and re.fullmatch(r"[0-9a-f]+",value) is not None,"whole native F32 words")
    out=struct.unpack("<%df"%count,bytes.fromhex(value))
    need(all(math.isfinite(x) for x in out),"finite native F32 words")
    return out


def qpair(value):return [str(value.numerator),str(value.denominator)]


def summarized(assessment):
    return {"eligible":assessment["eligible"],"domain_failure_count":len(assessment["domain_failures"]),
        "all96_raw_restoration_floors_pass":assessment["all96_raw_restoration_floors_pass"],
        "all_control_states_distinct_at_every_node":assessment["all_control_states_distinct_at_every_node"],
        "fee_profile":assessment["fee_profile"],"profiles":{law:{arm:({"available":False} if not v["available"] else
            {"available":True,"interval":v["interval"]}) for arm,v in row["profiles"].items()} for law,row in assessment["laws"].items()},
        "whole_assessment_sha256":sha(science_canonical(assessment))}


def exact_seven_laws(nodes,family):
    need(len(nodes)==3,"three complete native actor nodes")
    rows={name:[] for name in ("continuous_q","fine64_q","legacy_hamilton16")}
    allocations=[]
    for index,node in enumerate(nodes):
        finite_words(node["state_f32_hex"],16)
        values=[_F.from_float(x) for x in finite_words(node["policy_f32_hex"],5)]
        need(min(values)>0,"positive complete original policy")
        norm=[x/sum(values) for x in values]
        need(node["normalized_represented_probabilities"]==[qpair(x) for x in norm] and
             node["remaining_refines"]==(2 if index==0 else 1) and
             node["legal_actions"]==list(range(5)) and node["completed_modalities"]==[True]*4,
             "same represented original floor policy")
        def hamilton(total,p):
            quota=[total*x for x in p];counts=[x.numerator//x.denominator for x in quota]
            left=total-sum(counts);need(0<=left<len(p),"exact finite Hamilton remainder")
            for j in sorted(range(len(p)),key=lambda j:(-(quota[j]-counts[j]),j))[:left]:counts[j]+=1
            return counts
        k=[1+x for x in hamilton(11,norm)]
        need(node["integer_counts"]==k,"whole original five-action integer law")
        fine=hamilton(1<<60,norm)
        rows["continuous_q"].append([(1+11*x)/16 for x in norm])
        rows["fine64_q"].append([_F((1<<60)+11*x,1<<64) for x in fine])
        rows["legacy_hamilton16"].append([_F(x,16) for x in k])
        if family=="adaptive_vertex":
            winner=min(range(4),key=lambda j:(-norm[j],j))
            allocation=[65536 if j==winner else 0 for j in range(4)]
        else:
            allocation=hamilton(65536,[x/sum(norm[:4]) for x in norm[:4]])
        allocations.append(allocation)
    laws={}
    for name,table in rows.items():
        masses=[table[0][4]];reach=(1-table[0][4])/2
        for child in table[1:]:
            masses.extend((reach*child[4],reach*(1-child[4])/2,reach*(1-child[4])/2))
        need(len(masses)==7 and min(masses)>0 and sum(masses)==1,"all seven physical leaves without lost mass")
        laws[name]=masses
    return laws,allocations


def verify_phase_tree(item,tree,video,family,raw_quality,beta):
    need(item["schema"]=="hepta.r1.seven-leaf-residual-compact.v1" and
         tree["schema"]=="hepta.r1.seven-leaf-residual-native-audit.v1" and
         item["video_id"]==tree["video_id"]==video and item["family"]==tree["family"]==family and
         item["beta"]==tree["beta"]==beta,"complete actual proposed-point context identity")
    positive=qfrac(beta)>0
    need(len(item["residual_ledger"])==28,"all complete residual instances")
    heads=sum(x["head_calls"] for x in item["residual_ledger"])
    emits=sum(x["primitive_emit_calls"] for x in item["residual_ledger"])
    decodes=sum(x["primitive_decode_calls"] for x in item["residual_ledger"])
    need(heads==(18 if positive else 0) and 0<=emits<=18 and decodes==4+emits,
         "complete real head/emit/decode accounting including positive-gate no-ops")
    counters={"initial":1,"policy":3,"pre_flow":3,"post_flow":6,"head":heads,"emit":emits,"decode":decodes,"feedback":28}
    need(item["actual_counters"]==tree["actual_counters"]==counters and
         item["diagnostic_counters"]==tree["diagnostic_counters"]=={"pre_flow":12},
         "complete proposed-point actual call counters")
    need(len(item["leaf_quality"])==len(tree["leaves"])==7 and len(tree["nodes"])==3 and
         item["nodes"]==tree["nodes"] and item["controls"]==tree["controls"] and
         item["vertex_controls"]==tree["vertex_controls"] and len(item["controls"])==len(item["vertex_controls"])==3 and
         item["payload_count"]==len(tree["payloads"])==len(item["residual_ledger"])==28 and
         item["residual_ledger"]==tree["residual_ledger"],"every actual instance, actor and ledger retained")
    need(sha(science_canonical(tree["payloads"]))==item["payload_manifest_sha256"],"whole payload descriptor digest")
    laws,allocation=exact_seven_laws(item["nodes"],family)
    need(item["allocations"]==allocation,"actual same-theta family allocation")
    distinct=True
    for j,(control,vertex) in enumerate(zip(item["controls"],item["vertex_controls"])):
        remaining=2 if j==0 else 1
        need(control["remaining"]==remaining and control["allocation_counts"]==allocation[j] and
             control["input_state_f32_hex"]==item["nodes"][j]["state_f32_hex"] and
             vertex["node"]==j and vertex["remaining"]==remaining and
             vertex["input_state_f32_hex"]==control["input_state_f32_hex"] and
             vertex["feedback_f32_hex"]==control["feedback_f32_hex"] and
             vertex["extra_pre_flow_calls"]==4 and vertex["not_in_PER_TREE"] is True,
             "actual shared latent transition and equally charged vertex controls")
        values=vertex["vertex_pre_states_f32_hex"];need(len(values)==4,"four actual vertex controls")
        for value in values+[control["input_state_f32_hex"],control["feedback_f32_hex"],control["pre_state_f32_hex"]]:
            need(max(abs(x) for x in finite_words(value,16))<=1,"actual bounded public control words")
        same=len(set(values))==4;need(vertex["distinct"] is same,"observed distinctness")
        distinct=distinct and same
        if 65536 in allocation[j]:
            need(values[allocation[j].index(65536)]==control["pre_state_f32_hex"],"vertex direct-byte compatibility")
    need(item["controls_distinct"] is distinct and item["root_feedback_f32_hex"]==item["controls"][0]["feedback_f32_hex"] and
         item["child_feedback_f32_hex"]==[c["feedback_f32_hex"] for c in item["controls"][1:]],
         "same complete control and feedback summaries")
    parents=(None,0,1,1,0,4,4);payload_bytes=0;changed_coordinates=0;changed_instances=0
    positive_noops=0;reused_instances=0
    for j,row in enumerate(item["residual_ledger"]):
        mode=j%4;leaf=j//4;payload=tree["payloads"][j]
        need(type(row["bytes"]) is int and 0<row["bytes"]<=32768 and (mode!=0 or row["bytes"]<=63) and
             row["mode"]==mode and re.fullmatch(r"[0-9a-f]{64}",row["sha256"]) is not None and
             {k:row[k] for k in ("mode","bytes","sha256","head_f32_sha256")}==payload and row["gate"]==beta and
             row["unmodified_outside_known_damage_support"] is True,"complete actual residual descriptors")
        for key in ("head_calls","primitive_emit_calls","primitive_decode_calls","changed_integer_coordinates","integer_delta_square_sum"):
            need(type(row[key]) is int and row[key]>=0,"actual nonnegative integer ledger")
        need(type(row["reused_input_bytes"]) is bool,"explicit literal-byte reuse")
        payload_bytes+=row["bytes"];changed_coordinates+=row["changed_integer_coordinates"]
        if leaf==0:
            need(row["source_instance"] is None and row["reused_input_bytes"] is False and
                 row["head_f32_sha256"] is None and row["head_calls"]==row["primitive_emit_calls"]==
                 row["changed_integer_coordinates"]==row["integer_delta_square_sum"]==0 and
                 row["primitive_decode_calls"]==1,"four actual original input decodes")
            continue
        source=4*parents[leaf]+mode;parent=item["residual_ledger"][source]
        expected_head=int(mode>0 and positive)
        need(type(row["source_instance"]) is int and row["source_instance"]==source and row["head_calls"]==expected_head and
             (row["head_f32_sha256"] is None if not expected_head else
              type(row["head_f32_sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}",row["head_f32_sha256"]) is not None),
             "same current parent and actual complete numeric head identity")
        if row["reused_input_bytes"]:
            reused_instances+=1;positive_noops+=expected_head
            need(row["primitive_emit_calls"]==row["primitive_decode_calls"]==
                 row["changed_integer_coordinates"]==row["integer_delta_square_sum"]==0 and
                 row["bytes"]==parent["bytes"] and row["sha256"]==parent["sha256"],
                 "no changed integer or codec calls hidden behind a reused byte reference")
        else:
            changed_instances+=1
            need(expected_head==1 and row["changed_integer_coordinates"]>0 and row["integer_delta_square_sum"]>0 and
                 row["primitive_emit_calls"]==row["primitive_decode_calls"]==1,
                 "changed numeric payload has actual head, whole serializer and whole decode")
        if mode==0 or not positive:need(row["reused_input_bytes"],"text and beta0 remain literal copies")
    need(payload_bytes==item["payload_bytes"],"all instance bytes, including shared references")
    depths=(0,1,2,2,1,2,2);fees=(_F(5,32),_F(25,64),_F(39,64))
    for leaf,row in enumerate(tree["leaves"]):
        need(row["depth"]==depths[leaf] and row["payload_ids"]==list(range(4*leaf,4*leaf+4)) and
             row["quality"]==item["leaf_quality"][leaf],"all actual physical leaf qualities retained")
        q=[qfrac(v) for v in row["quality"]];need(len(q)==4 and min(q)>=0 and max(q)<=1,"actual quality domain")
        reward=sum(q,_F(0))/8+min(q)/2-fees[depths[leaf]]
        need(qfrac(row["fee"])==fees[depths[leaf]] and qfrac(row["reward"])==reward and
             qfrac(row["phi"])==_F(round(reward*(1<<32)),1<<32) and
             row["count"]==1024*laws["legacy_hamilton16"][leaf],"exact unchanged fees, Q32 and physical count")
        finite_words(row["terminal_state_f32_hex"],16)
    need(item["leaf_quality"][0]==raw_quality and all(x[0]==raw_quality[0] for x in item["leaf_quality"]),
         "actual root floors and copied text quality")
    return laws,distinct,{"counters":counters,"payload_instance_bytes":payload_bytes,
        "changed_integer_coordinates":changed_coordinates,"changed_payload_instances":changed_instances,
        "reused_payload_instances":reused_instances,"positive_beta_integer_noop_head_calls":positive_noops,
        "zero_beta":not positive,"actual_changed_byte_count_not_computed_here":True}


def verify_seven_assessment(a,scale,items,laws,control,beta):
    fees=[_F(5,32)*scale,_F(25,64)*scale,_F(39,64)*scale];depths=(0,1,2,2,1,2,2)
    need(a["schema"]=="hepta.r1.seven-leaf-residual-assessment.v1" and
         a["beta"]==beta and a["restoration_only"] is True and
         a["numeric_zero_gate_has_no_head_gradient"]==(qfrac(beta)==0) and
         a["fee_profile"]==[qpair(x) for x in fees],"same registered residual assessment and unchanged fees")
    passed=True;bad=[];expected_fees={}
    for law in ("continuous_q","fine64_q","legacy_hamilton16"):
        rows=a["laws"][law]["quality"];need(len(rows)==32,"all32 actual per-law quality constraints")
        for c,item in enumerate(items):
            for m in range(4):
                floor=qfrac(item["leaf_quality"][0][m])
                value=sum(laws[c][law][j]*qfrac(item["leaf_quality"][j][m]) for j in range(7))
                need(rows[4*c+m]=={"context":c,"mode":m,"expected":qpair(value),"raw_input_floor":qpair(floor),"passed":value>=floor},
                     "every exact original restoration inequality")
                passed=passed and value>=floor
        expected_fees[law]=qpair(sum(laws[c][law][j]*fees[depths[j]] for c in range(8) for j in range(7))/8)
    for c,item in enumerate(items):
        for j,values in enumerate(item["leaf_quality"]):
            q=[qfrac(v) for v in values];reward=sum(q,_F(0))/8+min(q)/2-fees[depths[j]]
            phi=_F(round(reward*(1<<32)),1<<32)
            if not(0<=reward<=1 and 0<=phi<=1):
                bad.append({"context":c,"leaf":j,"reward":qpair(reward),"phi":qpair(phi),"depth":depths[j]})
    need(a["domain_failures"]==bad and a["all96_raw_restoration_floors_pass"]==passed and
         a["all_control_states_distinct_at_every_node"]==control and
         a["eligible"]==(not bad and passed and control),"independent exact eligibility, never presumed")
    return {"eligible":a["eligible"],"domain_failures":len(bad),"all96_quality":passed,
            "controls_distinct":control,"expected_fees":expected_fees}


def original_exact_engine():
    name="actual_ndu_assessment.py";size,digest=_ALL_INPUTS[name]
    body=strict_read(ROOT/"inputs"/name,size,digest,True)
    module=types.ModuleType("_r1_original_exact_recheck")
    module.__file__=str(ROOT/"inputs"/name)
    exec(compile(body,module.__file__,"exec"),module.__dict__)
    return module

def exact_assessment_from_items(items,family,beta,scale,engine):
    need(len(items)==8 and [x["video_id"] for x in items]==TRAIN_IDS,"all complete actual point contexts")
    fees=[_F(5,32)*scale,_F(25,64)*scale,_F(39,64)*scale];depths=(0,1,2,2,1,2,2)
    cohort=[];roots={};children={};class_context={};child_nodes={}
    for c,item in enumerate(items):
        outer_check()
        need(item["family"]==family and item["beta"]==beta and item["root_class"]==c and
             len(item["leaf_quality"])==7 and len(item["child_classes"])==2,"same complete point")
        laws,allocations=exact_seven_laws(item["nodes"],family)
        need(allocations==item["allocations"],"same actual allocation at all three actors")
        root=item["nodes"][0]["public_history_sha256"]
        need(root not in roots,"eight unique actual root histories");roots[root]=c
        for n,node in enumerate(item["nodes"][1:]):
            h=node["public_history_sha256"];index=children.setdefault(h,len(children))
            need(item["child_classes"][n]==index and class_context.setdefault(index,c)==c and
                 child_nodes.setdefault(index,node)==node,"one actual actor per tied child public history")
        leaves=[];bad=[]
        for j,row in enumerate(item["leaf_quality"]):
            q=[qfrac(v) for v in row];need(len(q)==4 and min(q)>=0 and max(q)<=1,"actual modal quality domain")
            reward=sum(q,_F(0))/8+min(q)/2-fees[depths[j]];phi=_F(round(reward*(1<<32)),1<<32)
            if not(0<=reward<=1 and 0<=phi<=1):
                bad.append({"leaf":j,"depth":depths[j],"reward":qpair(reward),"phi":qpair(phi)})
            leaves.append({"phi":phi,"reward":reward,"quality":q,"depth":depths[j],
                           "count":int(1024*laws["legacy_hamilton16"][j]),"complete":True})
        key=lambda kind,index:(kind,index.to_bytes(2,"big"))
        cohort.append({"root_key":key(b"root",c),"root_node":item["nodes"][0],"leaves":leaves,
             "laws":laws,"domain_failures":bad,"branches":[{"key":key(b"child",item["child_classes"][n]),
                 "node":item["nodes"][n+1],"leaves":((1,2,3),(4,5,6))[n]} for n in range(2)]})
    counter={"inverse_calls":0,"inverse_comparisons":0,"local_evaluations":0};reports={};passed=True
    for law in ("continuous_q","fine64_q","legacy_hamilton16"):
        rows=[]
        for c,t in enumerate(cohort):
            for m in range(4):
                value=sum(t["laws"][law][j]*t["leaves"][j]["quality"][m] for j in range(7))
                floor=t["leaves"][0]["quality"][m];passed=passed and value>=floor
                rows.append({"context":c,"mode":m,"expected":qpair(value),"raw_input_floor":qpair(floor),"passed":value>=floor})
        profiles={arm:engine.recursive(cohort,law,arm,outer_check,counter) for arm in _ARMS}
        flat=sum(t["laws"][law][j]*t["leaves"][j]["phi"] for t in cohort for j in range(7))/8
        reports[law]={"profiles":profiles,"quality":rows,"mean_flat":qpair(flat)}
    bad=[{"context":c,**row} for c,t in enumerate(cohort) for row in t["domain_failures"]]
    control=all(x["controls_distinct"] for x in items)
    return {"schema":"hepta.r1.seven-leaf-residual-assessment.v1","family":family,"beta":beta,
        "restoration_only":True,"numeric_zero_gate_has_no_head_gradient":qfrac(beta)==0,
        "laws":reports,"domain_failures":bad,"all96_raw_restoration_floors_pass":passed,
        "all_control_states_distinct_at_every_node":control,
        "control_gate":"four frozen vertex controls at every actual seven-leaf actor state",
        "eligible":not bad and passed and control,"exact_work":counter,
        "fee_profile":[qpair(v) for v in fees],"old_literal_floor_gate_claimed":False,"encoder_calls_this_run":0}

def exact_whole_sphere(raw,origin):
    need(len(raw)==len(origin)==3308492,"all original827123 F32 parameter words")
    def units(word):
        exponent=(word>>23)&255;mantissa=word&0x7fffff
        need(exponent!=255,"finite complete checkpoint")
        value=((mantissa+0x800000)<<(exponent-1)) if exponent else mantissa
        return -value if word>>31 else value
    squared=0;changed=0
    for j,(left,right) in enumerate(zip(struct.iter_unpack("<I",raw),struct.iter_unpack("<I",origin))):
        if j%4096==0:outer_check()
        delta=units(left[0])-units(right[0]);squared+=delta*delta;changed+=left[0]!=right[0]
    return {"squared_distance":qpair(_F(squared,1<<298)),"radius_squared":["1","64"],
            "inside":squared<=(1<<292),"changed_from_origin_words":changed,"all827123_shared_words_included":True}

def verify_audio_subspace(raw,current,proposal,before_ball):
    need(len(raw)==len(current)==3308492,"complete same shared parameter layout")
    shapes=[("adapter_w",12288),("adapter_b",16),("flow1_w",1408),("flow1_b",32),
            ("flow2_w",512),("flow2_b",16),("policy_w",110),("policy_b",5)]
    shapes += [(f"head{m}_{kind}",d*(16 if kind=="w" else 1))
               for m,d in enumerate((16448,3072,16000,12288)) for kind in ("w","b")]
    offset=0;changed={}
    for name,count in shapes:
        outer_check();end=offset+4*count
        left=current[offset:end];right=raw[offset:end]
        if name not in ("head2_w","head2_b"):
            need(left==right,"all nonaudio parameter bytes remain frozen")
        else:
            stride=16 if name.endswith("_w") else 1
            need(left[:4*4000*stride]==right[:4*4000*stride] and
                 left[4*12000*stride:]==right[4*12000*stride:],
                 "all audio coordinates outside the declared common subspace remain frozen")
        changed[name]=sum(a[0]!=b[0] for a,b in zip(struct.iter_unpack("<I",left),struct.iter_unpack("<I",right)))
        offset=end
    radius=min(1/256,max(0.0,1/8-1/(1<<20)-math.sqrt(float(qfrac(before_ball["squared_distance"])))))
    need(offset==3308492 and proposal["changed_words_by_parameter"]==changed and
         proposal["checkpoint_sha256"]==sha(raw) and proposal["proposal_created"]==(raw!=current) and
         proposal["all827123_shared_words_included"] is True and proposal["new_parameters"]==0 and
         proposal["trust_radius"]==radius and radius>0 and
         math.isfinite(proposal["F64_direction_l2"]) and
         0<=proposal["F64_direction_l2"]<=radius*(1+2**-48) and
         proposal["F32_only_after_subspace_update"] is True and
         proposal["all_nonaudio_and_outside_support_parameters_frozen"] is True and
         proposal["radial_whole_parameter_projection_performed"] is False,
         "exact common audio-only point difference and bounded proposed F64 direction")
    return {"shared_subspace_words":136000,"changed_words_by_parameter":changed,
            "all_other_parameter_bytes_frozen":True,"full_F32_sphere_checked_separately":True}

def exact_gross_quality(items,family):
    result={name:_F(0) for name in ("continuous_q","fine64_q","legacy_hamilton16")}
    need(len(items)==8,"complete TRAIN8 gross quality")
    for item in items:
        outer_check();laws,_=exact_seven_laws(item["nodes"],family)
        values=[]
        for row in item["leaf_quality"]:
            q=[qfrac(v) for v in row]
            need(len(q)==4 and min(q)>=0 and max(q)<=1,"same four actual modal qualities")
            values.append(sum(q,_F(0))/8+min(q)/2)
        need(len(values)==7,"all physical terminal gross values")
        for name,masses in laws.items():
            result[name]+=sum((p*v for p,v in zip(masses,values)),_F(0))/8
    return result

def verify_finite_dual_scope(step,r):
    lin=step["linearization"];dual=step["dual"]
    need(lin["schema"]==step["schema"] and lin["arm"]==r["arm"] and
         lin["family"]==r["allocation_family"] and lin["scale"]==r["scale"] and
         lin["candidate_beta"]==["1","64"] and lin["subspace_words"]==136000 and
         lin["shared_across_all_contexts_and_innovations"] is True and
         lin["policy_parameters_frozen"] is True and lin["target_visible_only_to_training_loss"] is True and
         lin["new_encoder_calls"]==lin["encoder_VJP_calls"]==0 and lin["old_R1_registration_modified"] is False and
         len(lin["context_records"])==8 and
         [x["video_id"] for x in lin["context_records"]]==TRAIN_IDS,
         "whole shared TRAIN-only linearization with explicit surrogate scope")
    need(dual["schema"]=="hepta.r2.projected-dual-proposal.v1" and
         type(dual["iterations"]) is int and 1<=dual["iterations"]<=dual["iteration_cap"]==512 and
         type(dual["chosen_iteration"]) is int and 0<=dual["chosen_iteration"]<dual["iterations"] and
         dual["trust_radius"]==step["proposal"]["trust_radius"] and
         dual["strict_infeasibility_proved"] is False and dual["actual_feasibility_proved"] is False and
         dual["floating_gap_is_estimated_only"] is True and
         type(dual["proxy_affine_feasible_estimated"]) is bool and
         len(dual["normalized_Gram"])==24 and all(len(row)==24 for row in dual["normalized_Gram"]) and
         all(math.isfinite(x) for row in dual["normalized_Gram"] for x in row) and
         all(len(dual[key])==24 and all(math.isfinite(x) for x in dual[key]) for key in
             ("native_MSE_row_scales","normalized_constraint_offsets","normalized_objective_cross",
              "native_MSE_affine_residuals","scaled_affine_residuals","multipliers")),
         "finite estimated dual records, never an exact feasibility or optimality claim")
    need(sum(len(x["conditional_root_rounding_bounds"]) for x in lin["context_records"])==16 and
         all(x["actual_integer_or_new_public_history_derivative_claimed"] is False for x in lin["context_records"]),
         "sixteen explicitly conditional observed-head rounding analyses only")

def verify_science(stdout,stderr,ctx,report):
    r=ctx["request"];phase=r["phase"];family=r["allocation_family"]
    need(len(commands)==1 and commands[0]["returncode"]==0 and commands[0]["reaped"] is True,
         "one actual completed bounded phase child")
    lines=stdout.decode("utf-8","strict").splitlines();need(len(lines)==1,"one complete final caller JSON")
    final=parse(lines[0])
    legal=("ACCEPT","HOLD","F32_BALL_REJECT") if phase=="probe_train" else ("POOL_COMPLETE",)
    need(final["schema"]=="hepta.r2.private-science.v1" and final["exit_code"]==0 and
         final["science_completed"] is True and final["status"] in legal and final["all_whole_readback"] is True,
         "complete registered attempt; eligibility and accepted update are separate")
    with_candidate=phase=="probe_train";with_cohort=final["status"]!="F32_BALL_REJECT"
    caps={"R2_AUDIT.json.gz":2097152,"R2_RESULT.json":1048576}
    if with_candidate:caps["R2_CANDIDATE.f32"]=3308492
    if with_cohort:caps["R2_COHORT.json.gz"]=262144
    names={p.name for p in (ROOT/"work").iterdir()}
    need(names==set(caps)|{"hepta-input-attestation.json","hepta-process-resources.json"},
         "all and only complete registered attempt artifacts")
    rows={};data={}
    for name,cap in caps.items():rows[name],data[name]=output_row(ROOT/"work"/name,cap)
    need(sum(x["bytes"] for x in rows.values())<=7340032 and
         len(final["artifacts"])==len(caps) and {x["name"] for x in final["artifacts"]}==set(caps),
         "unchanged aggregate and exact artifact inventory")
    for x in final["artifacts"]:
        need(x["whole_readback"] is True and all(x[k]==rows[x["name"]][k] for k in ("bytes","sha256")),
             "every declared original output fully read")
    need(final["result"]==next(x for x in final["artifacts"] if x["name"]=="R2_RESULT.json"),"one matching final result")
    inner=parse(data["R2_RESULT.json"]);audit=parse(gunzip(data["R2_AUDIT.json.gz"],16777216))
    bundle=parse(gunzip(data["R2_COHORT.json.gz"],4194304)) if with_cohort else None
    need(inner["schema"]==final["schema"] and inner["science_completed"] is True and inner["exit_code"]==0 and
         inner["status"]==final["status"] and inner["phase"]==phase and inner["allocation_family"]==family and
         inner["family_id"]=="R2_shared_audio_constraint_probe_v1" and inner["registration_sha256"]==_R2_REG["sha256"] and
         inner["context_ids"]==TRAIN_IDS and inner["input_beta"]==r["beta"] and inner["scale"]==r["scale"] and
         inner["arm"]==r["arm"] and inner["probe_id"]==r["probe_id"] and inner["same_theta_pool_origin"]==r["pool_origin"],
         "same exact finite request and parameter/gate point")
    need(inner["input_postimages_whole_equal"] is True and inner["protocol_attestation_and_resources_untouched"] is True and
         inner["all_listed_artifacts_whole_readback"] is True and inner["caller_source"]==pin(inline(cfg["caller"])),
         "complete unchanged source and scientific/protocol inputs")
    reg=parse(inline(cfg["registration"]))
    need(inner["extra_sources"]==reg["sources"]["extra"] and
         sorted(inner["request_and_source_inputs"],key=lambda x:x["name"])==
         sorted([{k:x[k] for k in ("name","bytes","sha256")} for x in cfg["files"]],key=lambda x:x["name"]) and
         inner["artifacts"]==[x for x in final["artifacts"] if x["name"]!="R2_RESULT.json"],
         "whole new/original source set and actual artifact provenance")
    limits={"RLIMIT_CPU":[45,46],"RLIMIT_AS":[1073741824]*2,"RLIMIT_FSIZE":[4194304]*2,"RLIMIT_NOFILE":[64]*2,"RLIMIT_CORE":[0,0]}
    need(inner["actual_process_limits"]==limits and match_runtime(inner["runtime"],_RUNTIME) and
         inner["runtime"]["torch_config_sha256"]==reg["torch_config_sha256"] and
         0<=inner["actual_cpu_seconds"]<=38 and 0<=inner["actual_wall_seconds"]<=48,
         "same actually observed backend and complete bounded publication")
    need(inner["new_encoder_calls"]==inner["new_encoder_VJP_calls"]==inner["new_parameter_words"]==0 and
         inner["restoration_only"] is True and inner["missing_or_first_generation_supported"] is False and
         inner["text_copied"] is True and inner["full_media_cold_verification_pending"] is True and
         inner["locked_EVAL_execution_pending"] is True and inner["EVAL_used_for_proposal_or_selection"] is False and
         inner["all_original_studies_preserved"] is True and inner["free_STOP_global_optimum_claimed"] is False and
         inner["physical_fractional_compute_claimed"] is False and inner["source_receipts_independently_authenticated_here"] is False,
         "unchanged restoration-only and explicitly external receipt scope")
    origin=strict_read(ROOT/"inputs"/"THETA0.f32",*_ALL_INPUTS["THETA0.f32"],True)
    current=strict_read(ROOT/"inputs"/"CURRENT.f32",3308492,r["current_sha256"],True)
    before_ball=exact_whole_sphere(current,origin)
    need(before_ball==inner["ball_before"] and before_ball["inside"] and inner["current_checkpoint_sha256"]==sha(current),
         "independent complete original before-point sphere")
    step=inner["step_report"];attempts=inner["method_attempt_counters"]
    need(set(attempts)=={"actual","proxy"} and audit["schema"]=="hepta.r2.full-audit.v1" and
         audit["family"]==family and audit["phase"]==phase and audit["step_report"]==step and
         audit["full_media_bytes_retained"] is False and audit["independent_full_media_cold_pending"] is True,
         "complete actual method and scientific-audit ledger")
    engine=original_exact_engine();before=None;before_bundle=None;verification_work=[]
    if phase=="probe_train":
        baseline_raw=strict_read(ROOT/"inputs"/"R2_BASELINE.json.gz",r["baseline"]["bytes"],r["baseline"]["sha256"],True)
        before_bundle=parse(gunzip(baseline_raw,4194304))
        before=exact_assessment_from_items(before_bundle["items"],family,r["beta"],qfrac(r["scale"]),engine)
        verification_work.append({"kind":"accepted_before_selected_price",**before["exact_work"]})
        need(before["eligible"] and sha(science_canonical(before))==before_bundle["assessment_hashes"][_PRICES.index(r["scale"])] and
             inner["baseline"]==pin(baseline_raw),"whole actually eligible accepted baseline at the same theta and beta")
        beta=reg["probe_beta"];candidate=data["R2_CANDIDATE.f32"];candidate_ball=exact_whole_sphere(candidate,origin)
        need(step["schema"]=="hepta.r2.shared-audio-constrained-probe.v1" and step["family"]==family and step["arm"]==r["arm"] and
             step["scale"]==r["scale"] and step["input_beta"]==r["beta"] and
             step["candidate_beta"]==beta and inner["candidate_checkpoint_sha256"]==step["candidate_checkpoint_sha256"]==sha(candidate) and
             step["proposal"]["whole_original_sphere"]==candidate_ball and
             inner["new_optimization_proposals"]==1 and inner["new_backward_attempts"]==32,
             "one independent common audio-head proposal and its actual whole-sphere gate")
        proxy={"initial":8,"policy":24,"pre_flow":24,"post_flow":16,"head":144,"decode":24,"backward":32}
        need(attempts["proxy"]==proxy and step["linearization"]["calls"]==proxy and
             step["actual_proxy_model_methods"]==216 and step["actual_proxy_codec_decodes"]==24 and
             step["actual_backward_calls"]==32 and step["conditional_root_rounding_analyses"]==16,
             "complete equal-budget objective and 24 training constraint gradients")
        report["verified_shared_parameter_subspace"]=verify_audio_subspace(candidate,current,step["proposal"],before_ball)
        verify_finite_dual_scope(step,r)
    else:
        beta=r["beta"];candidate=current;candidate_ball=before_ball
        need(step is None and inner["baseline"] is None and inner["candidate_checkpoint_sha256"] is None and
             attempts["proxy"]=={} and inner["new_optimization_proposals"]==inner["new_backward_attempts"]==0,
             "same returned theta/gate counterfamily forward, no hidden training")
    if not with_cohort:
        need(phase=="probe_train" and not candidate_ball["inside"] and step["accepted"] is False and
             step["actual_candidate_evaluation_completed"] is False and
             inner["logical_eligible"] is False and inner["evaluation_counts"] is None and inner["price_family"]==[] and
             audit["contexts"]==[] and audit["price_family"]==[] and attempts["actual"]=={} and
             inner["residual_quality_attempts"]=={"quality_attempts":0} and
             inner["next_checkpoint_sha256"]==step["next_checkpoint_sha256"]==sha(current) and
             inner["next_beta"]==step["next_beta"]==r["beta"] and
             step["baseline_restored_exact_work"]==before["exact_work"],
             "whole rejected F32 proposal is retained; no absent cohort is presented as assessed")
        report.update(science_completed=True,transport_complete=True,scientific_status=final["status"],logical_eligible=False,
            accepted=False,candidate_assessment_completed=False,current_checkpoint_sha256=sha(current),
            candidate_checkpoint_sha256=sha(candidate),next_checkpoint_sha256=sha(current),input_beta=r["beta"],next_beta=r["beta"],
            before_ball=before_ball,candidate_ball=candidate_ball,method_attempt_counters=attempts,
            completed_actual_model_methods=0,completed_proxy_model_methods=216,completed_backward_calls=32,
            child_artifacts=list(rows.values()),verification_only_exact_math=verification_work,
            new_encoder_calls=0,new_optimization_proposals=1,full_media_cold_verification_pending=True,
            actual_science_cpu_seconds=inner["actual_cpu_seconds"],actual_science_wall_seconds=inner["actual_wall_seconds"],
            actual_science_peak_rss_bytes=inner["peak_process_rss_bytes"],strict_non_replay=True)
        return final
    need(candidate_ball["inside"] and bundle["schema"]=="hepta.r1.seven-leaf-baseline.v1" and
         bundle["family"]==family and bundle["beta"]==beta and bundle["checkpoint_sha256"]==sha(candidate) and
         bundle["context_ids"]==TRAIN_IDS and bundle["price_grid"]==_PRICES and
         len(bundle["items"])==len(audit["contexts"])==8 and len(bundle["assessment_hashes"])==3 and
         bundle["new_encoder_calls"]==0 and bundle["full_media_cold_pending"] is True and
         len(inner["price_family"])==len(audit["price_family"])==3,
         "complete actual same-candidate cohort and every price")
    laws=[];controls=[];stats=[];roots={};root_inverse={};children={};child_inverse={};actors={}
    for c,(item,tree) in enumerate(zip(bundle["items"],audit["contexts"])):
        outer_check();law,control,row=verify_phase_tree(item,tree,TRAIN_IDS[c],family,inner["raw_input_quality"][c],beta)
        laws.append(law);controls.append(control);stats.append(row)
        rh=tree["root_public_sha256"];rc=item["root_class"]
        need(type(rc) is int and 0<=rc<8 and re.fullmatch(r"[0-9a-f]{64}",rh) is not None and
             roots.setdefault(rc,rh)==rh and root_inverse.setdefault(rh,rc)==rc,"all actual canonical root classes")
        hashes=tree["child_public_sha256"];classes=item["child_classes"]
        need(len(hashes)==len(classes)==2,"both physical private innovations retained")
        for h,label in zip(hashes,classes):
            need(type(label) is int and 0<=label<16 and re.fullmatch(r"[0-9a-f]{64}",h) is not None and
                 children.setdefault(label,h)==h and child_inverse.setdefault(h,label)==label,"true candidate public-history partition")
        for h,node in zip([rh]+hashes,item["nodes"]):
            need(node["public_history_sha256"]==h and actors.setdefault(h,node)==node,"same complete public history has one deterministic actor")
    need(set(roots)==set(range(8)) and set(children)==set(range(len(children))) and 8<=len(children)<=16,
         "all physical paths and actual aliases retained")
    grouping={"root_classes":8,"child_classes":len(children),"physical_child_branches":16,"physical_leaves":56,
        "alias_branches_retained":16-len(children),
        "class_sizes":[sum(x["child_classes"].count(j) for x in bundle["items"]) for j in range(len(children))]}
    expected={key:sum(row["counters"][key] for row in stats) for key in stats[0]["counters"]}
    expected["pre_flow"]+=96;observed=inner["evaluation_counts"]
    need(observed["actual_counts"]==expected and set(attempts["actual"])<=set(expected) and
         all(attempts["actual"].get(k,0)==v for k,v in expected.items()) and observed["public_grouping"]==grouping and
         observed["production_model_methods"]==248 and observed["extra_vertex_model_methods"]==96 and
         observed["completed_model_methods"]==344 and observed["actual_quality_calls"]==224 and
         observed["reconstructed_actual_actor_records"]==96 and
         inner["residual_quality_attempts"]=={"quality_attempts":224} and inner["input_validation_codec_decodes"]==64,
         "complete positive-gate forward budget, including no-op numeric heads and explicit codec work")
    gates=[];assessments=[]
    for n,price in enumerate(_PRICES):
        exact=exact_assessment_from_items(bundle["items"],family,beta,qfrac(price),engine)
        verification_work.append({"kind":"candidate_price","scale":price,**exact["exact_work"]})
        gate=verify_seven_assessment(exact,qfrac(price),bundle["items"],laws,all(controls),beta)
        need(audit["price_family"][n]=={"scale":price,"assessment":exact} and
             inner["price_family"][n]=={"scale":price,"assessment":summarized(exact)} and
             bundle["assessment_hashes"][n]==sha(science_canonical(exact)),
             "every complete candidate global NDU/mean body exactly replayed with the original engine")
        gates.append({"scale":price,**gate});assessments.append(exact)
    expected_math={key:assessments[0]["exact_work"][key]+sum(x["exact_work"][key] for x in assessments)
                   for key in ("inverse_calls","inverse_comparisons","local_evaluations")}
    need(observed["all_exact_math_calls"]==expected_math,"direct full-price plus three restored actual assessments")
    after=assessments[_PRICES.index(r["scale"])]
    all_prices_eligible=all(x["eligible"] for x in assessments)
    need(inner["logical_eligible"]==all_prices_eligible,"candidate qualification includes every registered price")
    accepted=False
    if phase=="probe_train":
        old_profiles={arm:before["laws"]["fine64_q"]["profiles"][arm] for arm in _ARMS}
        new_profiles={arm:after["laws"]["fine64_q"]["profiles"][arm] for arm in _ARMS}
        improvement=None
        if not after["domain_failures"]:
            need(new_profiles[r["arm"]]["available"] is True,"complete requested actual objective")
            improvement=qfrac(new_profiles[r["arm"]]["interval"][0])-qfrac(old_profiles[r["arm"]]["interval"][1])
        strict=improvement is not None and improvement>_F(1,1<<32)
        old_gross=exact_gross_quality(before_bundle["items"],family)
        new_gross=exact_gross_quality(bundle["items"],family)
        gross_delta={name:new_gross[name]-old_gross[name] for name in old_gross}
        changed=sum(x["changed_integer_coordinates"] for x in stats)
        media_improved=changed>0 and gross_delta["fine64_q"]>0
        accepted=all_prices_eligible and strict and media_improved
        expected_status="ACCEPT" if accepted else "HOLD"
        need(step["status"]==inner["status"]==expected_status and step["accepted"]==accepted and
             step["actual_candidate_evaluation_completed"] is True and
             step["actual_all_three_prices_eligible"]==all_prices_eligible and
             step["strict_objective_margin"]==["1","4294967296"] and
             step["strict_gross_margin"]==["0","1"] and
             step["gross_improvement_required_in_this_new_study"] is True and
             step["gross_joint_quality_change"]=={name:qpair(value) for name,value in gross_delta.items()} and
             step["actual_changed_integer_coordinate_occurrences"]==changed and
             step["actual_media_improved"]==media_improved and
             step["objective_improvement_lower"]==(None if improvement is None else qpair(improvement)) and
             step["baseline_objectives"]==old_profiles and step["candidate_objectives"]==new_profiles and
             step["baseline_restored_exact_work"]==before["exact_work"] and
             step["baseline_restored_actor_records"]=={"reconstructed_node_laws":24},
             "actual whole objectives, exact strict acceptance margin and observed qualification")
        need(step["new_encoder_calls"]==step["new_encoder_VJP_calls"]==0 and
             step["inference_target_free"] is True and step["EVAL_used_for_proposal_or_acceptance"] is False and
             step["targets_only_in_training_loss_and_separate_scoring"] is True and
             step["zero_beta_numeric_training_claimed"] is False and step["first_generation_supported"] is False and
             step["additional_gross_attribution_actor_law_reconstructions"]==48 and
             step["actual_stopping_fee_change_not_equated_to_media_improvement"] is True and
             step["original_R1_registration_changed"] is False,
             "actual attempts and coordinates remain separate from proxy, fee and media-improvement claims")
        report["actual_gross_quality_change"]={name:qpair(value) for name,value in gross_delta.items()}
        report["actual_changed_integer_coordinate_occurrences"]=changed
        report["actual_media_improved"]=media_improved
        next_sha=sha(candidate if accepted else current);next_beta=beta if accepted else r["beta"]
        need(inner["next_checkpoint_sha256"]==step["next_checkpoint_sha256"]==next_sha and
             inner["next_beta"]==step["next_beta"]==next_beta,
             "ACCEPT alone advances theta and beta; HOLD retains the previous accepted cohort")
    else:
        next_sha=sha(current);next_beta=r["beta"]
        need(inner["next_checkpoint_sha256"]==next_sha and inner["next_beta"]==next_beta,
             "counterfamily re-evaluation cannot change the returned point or create an accepted update")
    report.update(science_completed=True,transport_complete=True,scientific_status=inner["status"],
        logical_eligible=all_prices_eligible,accepted=accepted,candidate_assessment_completed=True,
        current_checkpoint_sha256=sha(current),candidate_checkpoint_sha256=sha(candidate) if phase=="probe_train" else None,
        next_checkpoint_sha256=next_sha,input_beta=r["beta"],candidate_beta=beta,next_beta=next_beta,
        before_ball=before_ball,candidate_ball=candidate_ball,price_family_eligibility=gates,
        method_attempt_counters=attempts,completed_actual_calls=expected,completed_actual_model_methods=344,
        completed_proxy_model_methods=216 if phase=="probe_train" else 0,
        completed_backward_calls=32 if phase=="probe_train" else 0,
        public_grouping=grouping,per_context_media_ledger_summary=stats,child_artifacts=list(rows.values()),
        verification_only_exact_math=verification_work,
        actual_science_cpu_seconds=inner["actual_cpu_seconds"],actual_science_wall_seconds=inner["actual_wall_seconds"],
        actual_science_peak_rss_bytes=inner["peak_process_rss_bytes"],new_encoder_calls=0,
        new_optimization_proposals=int(phase=="probe_train"),full_media_cold_verification_pending=True,
        locked_EVAL_execution_pending=True,strict_non_replay=True,
        independent_outer_check_scope="Whole original point/data/source/backend/resources, complete original sphere and seven-leaf quality/fee/Q32/law/alias/control checks. Same frozen exact NDU engine re-evaluated before and all candidate prices, with verification work separately counted; independent JS qualification and new full-media cold remain separate.",
        media_interpretation="Actual changed coordinate and payload-instance counts, literal reuse and positive-beta no-op head costs are preserved. No positive changed-byte count or media improvement is inferred solely from objective gain.")
    return final

def run_once(c,ctx,report):
    need(remaining()>=63,"full unchanged child wall and reap reserve")
    environment={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PYTHONDONTWRITEBYTECODE":"1","CUDA_VISIBLE_DEVICES":"","TMPDIR":str(ROOT/"tmp"),**{k:"1" for k in THREADS},"HEPTA_PRIVATE_INPUT_ROOT":str(ROOT/"inputs"),"HEPTA_PRIVATE_INPUT_ATTESTATION":str(ROOT/"work"/"hepta-input-attestation.json"),"HEPTA_ROG_LAUNCH_CONTRACT":str(ROOT/"source"/"CHILD_LAUNCH.json")}
    argv=[c["python"]["requested"],"-I","-B",str(ROOT/"source"/"ROG_CHILD.py"),str(ROOT/"source"/"J1_CALLER.py")]
    report["science_entry_attempts"]=1
    report["outer_peak_rss_before_child_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    code,stdout,stderr=capture("R2_PHASE_CHILD",argv,ROOT/"work",60,environment)
    need(code==0,"actual completed scientific child exit0")
    postimages(ctx,report)
    receipt,resources=resource_receipt(ctx,commands[0])
    report["observed_resource_receipt"]=receipt;report["observed_resources"]=resources
    report["final_caller_message"]=verify_science(stdout,stderr,ctx,report)
    outer_check();report["status"]="R2_PHASE_COMPLETE"


def retained_outputs(report):
    rows=[];errors=[];total=0
    if commands and commands[0].get("pid") is not None and commands[0].get("reaped") is not True:
        return [],[{"reason":"child leader reap not established; no mutable spool/output is represented as a stable full read"}]
    for relative in ("R2_PHASE_CHILD.stdout","R2_PHASE_CHILD.stderr","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/R2_CANDIDATE.f32","work/R2_COHORT.json.gz","work/R2_AUDIT.json.gz","work/R2_RESULT.json"):
        path=ROOT/relative
        if not path.exists():continue
        try:
            row,_=output_row(path,MAX_FILE);total+=row["bytes"]
            need(total<=16*1024*1024,"bounded complete retained output aggregate")
            rows.append(row)
        except Exception as error:errors.append({"path":relative,"type":type(error).__name__,"message":str(error)[:1024]})
    return rows,errors


def publish(report):
    outer_check();rows,errors=retained_outputs(report)
    report.update(commands=commands,retained_output_files=rows,retained_output_errors=errors,
        whole_outer_wall_seconds=time.monotonic()-START,whole_outer_cpu_seconds=time.process_time(),
        outer_peak_process_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        retry_performed=False,local_only=True,provider="local_heptaruntime",host="rog",
        resource_scope="Same child RLIMIT and60wall; extra H512MiB aggregate,100percent CPU,120wall unchanged.",
        count_scope="One of twelve independent registered TRAIN8 probes or its counterfamily slot. Complete positive-gate evaluation uses344 model methods; a probe additionally attempts216 proxy methods,24 proxy decodes and32 reverse calls including24 constraint gradients. No new encoder; failure counters are attempts, not completed work. Counterfamily has no gradient or update.",
        original_native_terminal_and_ROOT_whole_reception_required_before_route_closure=True)
    if errors:report.update(status="OUTPUT_READBACK_INCOMPLETE",transport_complete=False)
    result=private_file(ROOT/"ROG_RESULT.json",canonical(report))
    manifest={"schema":"hepta-r2-rog-phase-output-manifest-v1","result":result,"owning_task":cfg["owning_task"],"run_nonce":cfg["run_nonce"],"allocation_family":cfg["allocation_family"],"phase":cfg["phase"],"files":rows,"all_retained_whole_readback":not errors,"science_completed":report["science_completed"],"transport_complete":report["transport_complete"],"h_terminal_and_ROOT_full_reception_still_required":True}
    manifest_row=private_file(ROOT/"ROG_MANIFEST.json",canonical(manifest))
    outer_check();return result,manifest_row


def main():
    global cfg
    os.umask(0o077)
    need(sys.platform=="linux" and os.getuid()==os.geteuid() and os.geteuid()!=0,"ordinary Linux user")
    need(hasattr(os,"WNOWAIT") and signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,"exclusive child waiter")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    report={"schema":"hepta-r2-rog-phase-run-v1","status":"NOT_STARTED","science_completed":False,"transport_complete":False,"root_created":False}
    ctx=None;exit_code=1
    try:
        cfg,source=admit_config(_ENTRY_RAW);report["envelope"]=pin(_ENTRY_RAW)
        ctx=prepare(cfg,_ENTRY_RAW,source,report)
        report["status"]="STAGED_AND_COMPILED_NO_SCIENCE_YET"
        run_once(cfg,ctx,report);exit_code=0
    except Exception as error:
        report.update(status="PHASE_INCOMPLETE",science_completed=False,transport_complete=False,error_type=type(error).__name__,error=str(error)[:2048],traceback=traceback.format_exc()[-8192:])
        if ctx is not None and (not commands or commands[0].get("reaped") is True):
            try:postimages(ctx,report)
            except Exception as post_error:report["postimage_error"]={"type":type(post_error).__name__,"message":str(post_error)[:1024]}
    if not report["root_created"]:
        print(json.dumps({"schema":report["schema"],"status":"NO_FRESH_LOCAL_ROOT","exit_code":1,"error_type":report.get("error_type"),"error":report.get("error"),"science_completed":False,"retry_performed":False},sort_keys=True),flush=True)
        return 1
    try:
        result,manifest=publish(report)
        if not report["transport_complete"]:exit_code=1
        print(json.dumps({"schema":report["schema"],"status":report["status"],"exit_code":exit_code,"science_completed":report["science_completed"],"transport_complete":report["transport_complete"],"logical_eligible":report.get("logical_eligible"),"result":result,"manifest":manifest,"whole_output_readback":not report["retained_output_errors"],"h_terminal_and_ROOT_full_reception_still_required":True},sort_keys=True),flush=True)
        outer_check()
    except Exception as error:
        print(json.dumps({"schema":report["schema"],"status":"OUTER_PUBLICATION_INCOMPLETE","exit_code":2,"error_type":type(error).__name__,"error":str(error)[:1024],"retry_performed":False},sort_keys=True),flush=True)
        return 2
    return exit_code
if __name__=="__main__":raise SystemExit(main())



