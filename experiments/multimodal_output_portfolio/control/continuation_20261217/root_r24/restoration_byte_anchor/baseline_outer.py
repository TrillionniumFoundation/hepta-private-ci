"""Independent R1 baseline carrier using the accepted local bounded capture library."""
import hashlib,json,os,stat,sys,time
from pathlib import Path
_ENTRY_TIME=time.monotonic()
_ENTRY_RAW=sys.stdin.buffer.read(524289)
if len(sys.argv)!=2 or not 0<len(_ENTRY_RAW)<=524288 or hashlib.sha256(_ENTRY_RAW).hexdigest()!=sys.argv[1]:
    raise ValueError("whole bounded independent R1 envelope")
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
_R1_REG=json.loads("{\"bytes\":4125,\"sha256\":\"5643c7e7f6579f90d97e1a24e453204e456d79d7c93f69aea1987134741323e5\",\"git_blob\":\"79571976de49bb5d90b82ecb5d411a772a52e9ca\"}")
_BACKEND=json.loads("{\"bytes\":3898,\"sha256\":\"22dea0696185c2df69a9ae893abbabbe2ae0e5f077bad670c5ffce90d76a77a1\",\"git_blob\":\"6bafb11743d2216576a93b53a6736a0044066cc8\"}")
_PYTHON=json.loads("{\"requested\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"resolved\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"bytes\":8020928,\"sha256\":\"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f\"}")
_RUNTIME=json.loads("{\"python\":\"3.12.3\",\"torch\":\"2.14.1+cpu\",\"device\":\"cpu\"}")
_REQUESTS=json.loads("{\"adaptive_vertex\":{\"bytes\":614,\"sha256\":\"754eb2eada4de7a1fc0316b73acf587076d7fe2da262d2a846e54b31587dc48e\",\"git_blob\":\"d1b50b3c6578c2e0656eb048158c4da50547b2a2\"},\"simultaneous_dyadic16\":{\"bytes\":620,\"sha256\":\"9d849fc201bfb97455385ddbe5674778115edcd599d9a0d10bc1b5141f0d9034\",\"git_blob\":\"0dc065e061d68e6a28fb26af4207e688d8417c7d\"}}")
CALLER=(21718,"0333be4905fcb92fdb2fc532e791215053797f7401ad6b9d993e5fa7916bc368")
_FAMILIES=list(_REQUESTS)
_ROOT_PREFIX="/home/qian-qi/HeptaRuntimeTasks/ndu-r1-byte-anchor-baseline-v1-"
_ALL_INPUTS=json.loads("{\"neural_media_codecs.py\":[11489,\"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36\"],\"neural_media_model.py\":[42699,\"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8\"],\"actual_ndu_assessment.py\":[21617,\"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d\"],\"joint_core.py\":[34123,\"99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b\"],\"ENCODER_ACTUAL.json\":[51958,\"66d6c7023862f056758b1f1eabff7d594eabad79cf20dc8cb7515cc80e5e5346\"],\"THETA0.f32\":[3308492,\"677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8\"],\"CURRENT.f32\":[3308492,\"730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2\"],\"BANK_ORIGINALS.tar.gz\":[1197506,\"dc4935329d560550f84865584f2474f75160c94b5a806ea7875ad3126f861c52\"],\"J1_LOADER.py\":[29784,\"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548\"],\"j4_allocation.py\":[10682,\"2d3eb109dae886f058b3675111004952069de4aa7855ea55a4c450863531aa96\"],\"j4_seven_assessment.py\":[32310,\"52e440779971eebe429ba2c1ed061aa32237c9e1d1e316ff9fd9c06467bee4dd\"],\"r1_native_residual.py\":[7673,\"a1e927a2f0c2054c963259d4bf1f6f2d4f881a275c254cb458d70ed71512a48d\"],\"r1_core.py\":[47395,\"d0748e90f508789228d274cdd2d247b9bd90cd372e2fbc12645d8daf1bf6e9a8\"],\"R1_REGISTRATION.json\":[4125,\"5643c7e7f6579f90d97e1a24e453204e456d79d7c93f69aea1987134741323e5\"]}")
_NATIVE_PATHS=json.loads("{\"THETA0.f32\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/THETA0.f32\",\"CURRENT.f32\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/CURRENT.f32\",\"BANK_ORIGINALS.tar.gz\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/BANK_ORIGINALS.tar.gz\"}")
def admit_config(raw):
    global ROOT
    need(raw==_ENTRY_RAW and sha(raw)==sys.argv[1],"same whole immutable R1 baseline envelope")
    c=parse(raw)
    fields={"schema","root","allocation_family","owning_task","run_nonce","outer_source","outer_requested","affinity_cpu",
            "python","runtime","backend_receipt","files","caller","bootstrap","registration","declaration"}
    need(set(c)==fields and c["schema"]=="hepta.R1.rog-baseline-envelope.v1" and c["allocation_family"] in _FAMILIES,
         "independent fixed-family R1 baseline envelope")
    ROOT=Path(_ROOT_PREFIX+str(_FAMILIES.index(c["allocation_family"])).zfill(2))
    need(c["root"]==str(ROOT) and c["owning_task"]=="ndu-r1-beta0-"+c["allocation_family"].replace("_","-")+"-v1" and
         re.fullmatch(r"[0-9a-f]{32}",c["run_nonce"]) is not None,"fresh separate route identity")
    need(c["outer_requested"]=={"host":"rog","cpu_quota_percent":100,"memory_max_bytes":536870912,"nice":15,"timeout_seconds":120},
         "same additional outer constraints")
    need(c["runtime"]==_RUNTIME and c["python"]==_PYTHON and c["affinity_cpu"]==0 and
         0 in os.sched_getaffinity(0),"same actual qualified local CPU backend")
    args=sys.orig_argv
    need(args.count("-c")==1 and "-I" in args[:args.index("-c")] and "-B" in args[:args.index("-c")],
         "actual isolated no-bytecode source entry")
    source=args[args.index("-c")+1].encode()
    need(pin(source)==c["outer_source"],"executed whole R1 transport source")
    need((len(inline(c["caller"])),c["caller"]["sha256"])==CALLER and
         (len(inline(c["bootstrap"])),c["bootstrap"]["sha256"])==BOOTSTRAP,
         "exact new caller and unchanged bounded bootstrap")
    return c,source


def admit_registration(c):
    raw=inline(c["registration"]);need(pin(raw)==_R1_REG,"whole independently frozen R1 scientific registration")
    r=parse(raw)
    need(r["family_id"]=="R1_byte_anchor_shared_restoration_v1" and r["runtime"]==_RUNTIME and
         r["allocation_families"]==_FAMILIES and r["sources"]["caller"]==pin(inline(c["caller"])),
         "same fixed two-family study and actual source")
    backend=inline(c["backend_receipt"]);need(pin(backend)==_BACKEND,"complete actual original same-limit backend qualification")
    observed=parse(backend)
    need(observed["observation"]["backend_ready"] is True and observed["terminal"]["exit_code"]==0 and
         observed["terminal"]["output_complete"] is True and match_runtime(observed["observation"],c["runtime"]),
         "actual prior successful qualified runtime")
    return raw,r,backend


def admit_inputs(c,registration_raw):
    files=c["files"];expected_rows=dict(_ALL_INPUTS)
    p=_REQUESTS[c["allocation_family"]];expected_rows["R1_REQUEST.json"]=[p["bytes"],p["sha256"]]
    need(type(files) is list and len(files)==15 and len({x["name"] for x in files})==15 and
         {x["name"] for x in files}==set(expected_rows),"exact15 independent R1 private inputs")
    bodies={};origins=[{"path":str(_BASE_PATH),**_BASE_PIN}]
    for row in files:
        need((row["bytes"],row["sha256"])==tuple(expected_rows[row["name"]]) and
             0<row["bytes"]<=MAX_FILE,"original whole expected scientific input")
        if row["name"] in _NATIVE_PATHS:
            need(set(row)=={"name","bytes","sha256","source_path"} and
                 row["source_path"]==_NATIVE_PATHS[row["name"]],"exact observed original native source path")
            body=strict_read(Path(row["source_path"]),row["bytes"],row["sha256"],True)
            origins.append({"path":row["source_path"],**pin(body)})
        else:
            need(set(row)=={"name","bytes","sha256","content"},"whole inline fixed input")
            body=inline(row)
        bodies[row["name"]]=body
    need(bodies["R1_REGISTRATION.json"]==registration_raw and
         sum(map(len,bodies.values()))<=8388608,"same registered body and unchanged total private cap")
    request=parse(bodies["R1_REQUEST.json"])
    need(request["allocation_family"]==c["allocation_family"] and request["registration_sha256"]==sha(registration_raw) and
         request["runtime"]==c["runtime"] and request["family_id"]=="R1_byte_anchor_shared_restoration_v1",
         "one exact preregistered same-backend route")
    manifest_raw=inline(c["declaration"]);manifest=parse(manifest_raw)
    expected={"schema":"hepta-private-input-manifest-v1","owning_task":c["owning_task"],
        "is_private":True,"license_name":"Proprietary","total_bytes":sum(map(len,bodies.values())),
        "files":[{"name":x["name"],"path":str(ROOT/"inputs"/x["name"]),"bytes":x["bytes"],"sha256":x["sha256"]} for x in files]}
    need(manifest==expected,"complete actual-baseline15-file declaration")
    return bodies,origins,manifest_raw,manifest


def prepare(c,raw,source,report):
    ctx=_BASE_PREPARE(c,raw,source,report)
    ctx["saved"].append(private_file(ROOT/"source"/"BASE_TRANSPORT.py",_BASE_RAW))
    for name in ("J1_LOADER.py","j4_allocation.py","j4_seven_assessment.py","r1_native_residual.py","r1_core.py"):
        size,digest=_ALL_INPUTS[name];body=strict_read(ROOT/"inputs"/name,size,digest,True)
        compile(body,str(ROOT/"inputs"/name),"exec");report["compiled_without_execution"].append(name)
    report.update(input_count=15,phase="R1_baseline_train",allocation_family=c["allocation_family"],
        science_entry_attempts=0,base_transport_source=_BASE_PIN,
        original_J1_J2_J3_J4_scientific_registrations_changed=False,
        R1_scientific_registration_sha256=_R1_REG["sha256"])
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

def verify_baseline_tree(item,tree,video,family,raw_quality):
    need(item["schema"]=="hepta.r1.seven-leaf-residual-compact.v1" and
         tree["schema"]=="hepta.r1.seven-leaf-residual-native-audit.v1" and
         item["video_id"]==tree["video_id"]==video and item["family"]==tree["family"]==family and
         item["beta"]==tree["beta"]==["0","1"],"complete actual zero-gate context identity")
    counters={"initial":1,"policy":3,"pre_flow":3,"post_flow":6,"head":0,"emit":0,"decode":4,"feedback":28}
    need(item["actual_counters"]==tree["actual_counters"]==counters and
         item["diagnostic_counters"]==tree["diagnostic_counters"]=={"pre_flow":12},
         "no fabricated numeric head or codec calls at the anchor")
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
    parents=(None,0,1,1,0,4,4);payload_bytes=0
    for j,row in enumerate(item["residual_ledger"]):
        mode=j%4;leaf=j//4;payload=tree["payloads"][j]
        need(type(row["bytes"]) is int and 0<row["bytes"]<=32768 and (mode!=0 or row["bytes"]<=63) and
             row["mode"]==mode and re.fullmatch(r"[0-9a-f]{64}",row["sha256"]) is not None and
             {k:row[k] for k in ("mode","bytes","sha256","head_f32_sha256")}==payload and
             row["head_f32_sha256"] is None and row["gate"]==["0","1"] and
             row["unmodified_outside_known_damage_support"] is True and
             all(row[k]==0 for k in ("head_calls","primitive_emit_calls","changed_integer_coordinates","integer_delta_square_sum")),
             "complete zero-gate native descriptor with no invented changes")
        payload_bytes+=row["bytes"]
        if leaf==0:
            need(row["source_instance"] is None and row["reused_input_bytes"] is False and
                 row["primitive_decode_calls"]==1,"four actually decoded raw roots")
        else:
            source=4*parents[leaf]+mode;parent=item["residual_ledger"][source]
            need(row["source_instance"]==source and row["reused_input_bytes"] is True and
                 row["primitive_decode_calls"]==0 and row["bytes"]==parent["bytes"] and row["sha256"]==parent["sha256"],
                 "literal same-parent reuse identity with zero decode")
    need(payload_bytes==item["payload_bytes"],"all instance bytes, including shared references")
    depths=(0,1,2,2,1,2,2);fees=(_F(5,32),_F(25,64),_F(39,64))
    for leaf,row in enumerate(tree["leaves"]):
        need(row["depth"]==depths[leaf] and row["payload_ids"]==list(range(4*leaf,4*leaf+4)) and
             row["quality"]==item["leaf_quality"][leaf]==raw_quality,"anchor literal modal quality preserved on every leaf")
        q=[qfrac(v) for v in raw_quality];need(len(q)==4 and min(q)>=0 and max(q)<=1,"actual raw quality domain")
        reward=sum(q,_F(0))/8+min(q)/2-fees[depths[leaf]]
        need(qfrac(row["fee"])==fees[depths[leaf]] and qfrac(row["reward"])==reward and
             qfrac(row["phi"])==_F(round(reward*(1<<32)),1<<32) and
             row["count"]==1024*laws["legacy_hamilton16"][leaf],"exact unchanged fees, Q32 and physical count")
        finite_words(row["terminal_state_f32_hex"],16)
    return laws,distinct

def verify_seven_assessment(a,scale,items,laws,control):
    fees=[_F(5,32)*scale,_F(25,64)*scale,_F(39,64)*scale];depths=(0,1,2,2,1,2,2)
    need(a["schema"]=="hepta.r1.seven-leaf-residual-assessment.v1" and
         a["beta"]==["0","1"] and a["restoration_only"] is True and
         a["numeric_zero_gate_has_no_head_gradient"] is True and
         a["fee_profile"]==[qpair(x) for x in fees],"same bounded zero-gate assessment and fees")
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
            "controls_distinct":control,"expected_fees":expected_fees,
            "media_improvement_claimed":False,"integer_coordinate_changes":0,"head_calls":0}

def verify_science(stdout,stderr,ctx,report):
    need(len(commands)==1 and commands[0]["returncode"]==0 and commands[0]["reaped"] is True,
         "one actual completed owned R1 baseline child")
    lines=stdout.decode("utf-8","strict").splitlines();need(len(lines)==1,"one complete final caller JSON")
    final=parse(lines[0])
    need(final["schema"]=="hepta.r1.private-science.v1" and final["exit_code"]==0 and
         final["science_completed"] is True and final["status"]=="BASELINE_COMPLETE" and
         final["all_whole_readback"] is True,"complete actual baseline delivery, eligibility separate")
    names={p.name for p in (ROOT/"work").iterdir()}
    need(names=={"hepta-input-attestation.json","hepta-process-resources.json","R1_COHORT.json.gz",
                 "R1_AUDIT.json.gz","R1_RESULT.json"},"complete bounded baseline inventory")
    rows={};data={}
    for name,cap in (("R1_COHORT.json.gz",262144),("R1_AUDIT.json.gz",2097152),("R1_RESULT.json",1048576)):
        rows[name],data[name]=output_row(ROOT/"work"/name,cap)
    need(sum(x["bytes"] for x in rows.values())<=7340032 and len(final["artifacts"])==3 and
         {x["name"] for x in final["artifacts"]}==set(rows),"all whole registered child artifacts")
    for claimed in final["artifacts"]:
        need(claimed["whole_readback"] is True and
             all(claimed[k]==rows[claimed["name"]][k] for k in ("bytes","sha256")),"complete announced output")
    need(final["result"]==next(x for x in final["artifacts"] if x["name"]=="R1_RESULT.json"),"one whole result")
    inner=parse(data["R1_RESULT.json"]);bundle=parse(gunzip(data["R1_COHORT.json.gz"],4194304))
    audit=parse(gunzip(data["R1_AUDIT.json.gz"],16777216));family=cfg["allocation_family"]
    need(inner["schema"]==final["schema"] and inner["status"]==final["status"] and inner["exit_code"]==0 and
         inner["science_completed"] is True and inner["phase"]=="baseline_train" and inner["allocation_family"]==family and
         inner["family_id"]=="R1_byte_anchor_shared_restoration_v1" and inner["registration_sha256"]==_R1_REG["sha256"] and
         inner["context_ids"]==TRAIN_IDS and inner["input_beta"]==inner["next_beta"]==["0","1"] and
         inner["scale"]==["1","1"] and inner["arm"] is None and inner["step"] is None,
         "same frozen complete baseline request")
    need(inner["current_checkpoint_sha256"]==inner["next_checkpoint_sha256"]==FIXED["CURRENT.f32"][1] and
         inner["candidate_checkpoint_sha256"] is None and inner["baseline"] is None and inner["step_report"] is None and
         inner["ball_before"]["inside"] is True and inner["input_postimages_whole_equal"] is True and
         inner["protocol_attestation_and_resources_untouched"] is True and
         inner["all_listed_artifacts_whole_readback"] is True and inner["caller_source"]==pin(inline(cfg["caller"])),
         "same complete original checkpoint, sphere, source and input/protocol postimages")
    reg=parse(inline(cfg["registration"]))
    need(inner["extra_sources"]==reg["sources"]["extra"],"all exact new mathematical/producer source identities")
    expected=[{k:x[k] for k in ("name","bytes","sha256")} for x in cfg["files"]]
    need(sorted(inner["request_and_source_inputs"],key=lambda x:x["name"])==sorted(expected,key=lambda x:x["name"]) and
         inner["artifacts"]==[x for x in final["artifacts"] if x["name"]!="R1_RESULT.json"],
         "all15 whole input preimages and complete child artifacts")
    need(match_runtime(inner["runtime"],_RUNTIME) and
         inner["runtime"]["torch_config_sha256"]==reg["torch_config_sha256"] and
         0<=inner["actual_cpu_seconds"]<=38 and 0<=inner["actual_wall_seconds"]<=48,
         "actual qualified backend, bounded scientific publication")
    limits={"RLIMIT_CPU":[45,46],"RLIMIT_AS":[1073741824]*2,"RLIMIT_FSIZE":[4194304]*2,
            "RLIMIT_NOFILE":[64]*2,"RLIMIT_CORE":[0,0]}
    need(inner["actual_process_limits"]==limits and all(inner[k]==0 for k in
         ("new_encoder_calls","new_encoder_VJP_calls","new_backward_attempts","new_optimization_proposals","new_parameter_words")),
         "same scientific resource caps and zero training on this baseline")
    totals={"initial":8,"policy":24,"pre_flow":120,"post_flow":48,"head":0,"emit":0,"decode":32,"feedback":224}
    attempt=inner["method_attempt_counters"];counts=inner["evaluation_counts"]
    need(set(attempt)=={"actual","proxy"} and attempt["proxy"]=={} and set(attempt["actual"])<=set(totals) and
         all(attempt["actual"].get(k,0)==v for k,v in totals.items()) and counts["actual_counts"]==totals and
         counts["production_model_methods"]==104 and counts["extra_vertex_model_methods"]==96 and
         counts["completed_model_methods"]==200 and counts["actual_quality_calls"]==224 and
         counts["reconstructed_actual_actor_records"]==96 and inner["residual_quality_attempts"]=={"quality_attempts":224},
         "all actual anchor methods, quality calls and independent family diagnostics charged")
    math_counts=counts["all_exact_math_calls"]
    need(0<=math_counts["inverse_calls"]<=384 and 0<=math_counts["inverse_comparisons"]<=30720 and
         0<=math_counts["local_evaluations"]<=672,"complete finite evaluator budget")
    need(inner["restoration_only"] is True and inner["missing_or_first_generation_supported"] is False and
         inner["text_copied"] is True and inner["free_STOP_global_optimum_claimed"] is False and
         inner["physical_fractional_compute_claimed"] is False and inner["EVAL_used_for_proposal_or_selection"] is False and
         inner["full_media_cold_verification_pending"] is True and inner["locked_EVAL_execution_pending"] is True and
         inner["all_original_studies_preserved"] is True and inner["same_theta_pool_origin"] is None,
         "truthful restoration-only scientific scope")
    prices=[["1","1"],["1","2"],["1","4"]]
    need(bundle["schema"]=="hepta.r1.seven-leaf-baseline.v1" and bundle["family"]==family and
         bundle["beta"]==["0","1"] and bundle["checkpoint_sha256"]==FIXED["CURRENT.f32"][1] and
         bundle["context_ids"]==TRAIN_IDS and bundle["price_grid"]==inner["price_grid"]==prices and
         len(bundle["items"])==len(audit["contexts"])==8 and len(bundle["assessment_hashes"])==3 and
         bundle["new_encoder_calls"]==0 and bundle["full_media_cold_pending"] is True,
         "complete actually produced same-point baseline")
    need(audit["schema"]=="hepta.r1.full-audit.v1" and audit["family"]==family and
         audit["phase"]=="baseline_train" and audit["step_report"] is None and
         audit["full_media_bytes_retained"] is False and audit["independent_full_media_cold_pending"] is True,
         "honest complete warm audit")
    roots={};root_inverse={};children={};child_inverse={};actors={};laws=[];controls=[]
    for c,(item,tree) in enumerate(zip(bundle["items"],audit["contexts"])):
        outer_check();law,control=verify_baseline_tree(item,tree,TRAIN_IDS[c],family,inner["raw_input_quality"][c])
        laws.append(law);controls.append(control)
        rh=tree["root_public_sha256"];rc=item["root_class"]
        need(type(rc) is int and 0<=rc<8 and re.fullmatch(r"[0-9a-f]{64}",rh) is not None and
             roots.setdefault(rc,rh)==rh and root_inverse.setdefault(rh,rc)==rc,"complete canonical root partition")
        ch=tree["child_public_sha256"];cc=item["child_classes"]
        need(len(ch)==len(cc)==2,"both physical innovation branches retained")
        for h,label in zip(ch,cc):
            need(type(label) is int and 0<=label<16 and re.fullmatch(r"[0-9a-f]{64}",h) is not None and
                 children.setdefault(label,h)==h and child_inverse.setdefault(h,label)==label,"actual tied child histories")
        for h,node in zip([rh]+ch,item["nodes"]):
            need(node["public_history_sha256"]==h and actors.setdefault(h,node)==node,"one actor per identical public history")
    need(set(roots)==set(range(8)) and set(children)==set(range(len(children))) and
         len(children)==8,"zero-gate branches alias without discarding physical paths")
    grouping={"root_classes":8,"child_classes":len(children),"physical_child_branches":16,"physical_leaves":56,
              "alias_branches_retained":16-len(children),
              "class_sizes":[sum(x["child_classes"].count(j) for x in bundle["items"]) for j in range(len(children))]}
    need(counts["public_grouping"]==grouping and all(x==2 for x in grouping["class_sizes"]),"complete original two-branch mass")
    need(len(audit["price_family"])==len(inner["price_family"])==3,"full preregistered price family")
    gates=[]
    for n,scale in enumerate(prices):
        a=audit["price_family"][n]
        need(a["scale"]==inner["price_family"][n]["scale"]==scale and a["assessment"]["family"]==family,
             "same complete price and neural family")
        gate=verify_seven_assessment(a["assessment"],qfrac(scale),bundle["items"],laws,all(controls))
        need(inner["price_family"][n]["assessment"]==summarized(a["assessment"]) and
             bundle["assessment_hashes"][n]==sha(science_canonical(a["assessment"])),
             "whole exact assessment body hash and returned summary agree")
        gates.append({"scale":scale,**gate})
    need(inner["logical_eligible"]==gates[0]["eligible"] and inner["input_validation_codec_decodes"]==64,
         "eligibility remains observed; original frozen bank validation counted")
    report.update(science_completed=True,transport_complete=True,phase="baseline_train",allocation_family=family,
        family_id=inner["family_id"],registration_sha256=_R1_REG["sha256"],logical_eligible=inner["logical_eligible"],
        price_family_eligibility=gates,method_attempt_counters=attempt,completed_actual_calls=totals,
        completed_model_methods=200,public_grouping=grouping,child_artifacts=list(rows.values()),
        actual_science_cpu_seconds=inner["actual_cpu_seconds"],actual_science_wall_seconds=inner["actual_wall_seconds"],
        actual_science_peak_rss_bytes=inner["peak_process_rss_bytes"],new_encoder_calls=0,new_backward_calls=0,
        new_optimization_proposals=0,full_media_cold_verification_pending=True,locked_EVAL_execution_pending=True,
        independent_outer_check_scope="Whole original data/source/backend/resources and all seven leaves; complete literal-reuse descriptors, exact original policy pushforward, every quality/fee/Q32/domain/control gate and tied public actors. Full NDU bodies are hash-bound to the frozen engine; independent JS mathematical and cold-media replay remain separate.")
    return final

def run_once(c,ctx,report):
    need(remaining()>=63,"full unchanged child wall and reap reserve")
    environment={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PYTHONDONTWRITEBYTECODE":"1","CUDA_VISIBLE_DEVICES":"","TMPDIR":str(ROOT/"tmp"),**{k:"1" for k in THREADS},"HEPTA_PRIVATE_INPUT_ROOT":str(ROOT/"inputs"),"HEPTA_PRIVATE_INPUT_ATTESTATION":str(ROOT/"work"/"hepta-input-attestation.json"),"HEPTA_ROG_LAUNCH_CONTRACT":str(ROOT/"source"/"CHILD_LAUNCH.json")}
    argv=[c["python"]["requested"],"-I","-B",str(ROOT/"source"/"ROG_CHILD.py"),str(ROOT/"source"/"J1_CALLER.py")]
    report["science_entry_attempts"]=1
    report["outer_peak_rss_before_child_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    code,stdout,stderr=capture("R1_CHILD",argv,ROOT/"work",60,environment)
    need(code==0,"actual completed scientific child exit0")
    postimages(ctx,report)
    receipt,resources=resource_receipt(ctx,commands[0])
    report["observed_resource_receipt"]=receipt;report["observed_resources"]=resources
    report["final_caller_message"]=verify_science(stdout,stderr,ctx,report)
    outer_check();report["status"]="R1_BASELINE_COMPLETE"


def retained_outputs(report):
    rows=[];errors=[];total=0
    if commands and commands[0].get("pid") is not None and commands[0].get("reaped") is not True:
        return [],[{"reason":"child leader reap not established; no mutable spool/output is represented as a stable full read"}]
    for relative in ("R1_CHILD.stdout","R1_CHILD.stderr","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/R1_COHORT.json.gz","work/R1_AUDIT.json.gz","work/R1_RESULT.json"):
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
        count_scope="One fixed TRAIN8 zero-gate baseline; all seven physical leaves and all28 payload instances per context. Exactly zero new encoder, gradient, proposal and numeric head calls; no parameter changes. Failure counters are attempts and never certify completion.",
        original_native_terminal_and_ROOT_whole_reception_required_before_route_closure=True)
    if errors:report.update(status="OUTPUT_READBACK_INCOMPLETE",transport_complete=False)
    result=private_file(ROOT/"ROG_RESULT.json",canonical(report))
    manifest={"schema":"hepta-r1-rog-output-manifest-v1","result":result,"owning_task":cfg["owning_task"],"run_nonce":cfg["run_nonce"],"allocation_family":cfg["allocation_family"],"files":rows,"all_retained_whole_readback":not errors,"science_completed":report["science_completed"],"transport_complete":report["transport_complete"],"h_terminal_and_ROOT_full_reception_still_required":True}
    manifest_row=private_file(ROOT/"ROG_MANIFEST.json",canonical(manifest))
    outer_check();return result,manifest_row


def main():
    global cfg
    os.umask(0o077)
    need(sys.platform=="linux" and os.getuid()==os.geteuid() and os.geteuid()!=0,"ordinary Linux user")
    need(hasattr(os,"WNOWAIT") and signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,"exclusive child waiter")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    report={"schema":"hepta-r1-rog-baseline-run-v1","status":"NOT_STARTED","science_completed":False,"transport_complete":False,"root_created":False}
    ctx=None;exit_code=1
    try:
        cfg,source=admit_config(_ENTRY_RAW);report["envelope"]=pin(_ENTRY_RAW)
        ctx=prepare(cfg,_ENTRY_RAW,source,report)
        report["status"]="STAGED_AND_COMPILED_NO_SCIENCE_YET"
        run_once(cfg,ctx,report);exit_code=0
    except Exception as error:
        report.update(status="BASELINE_INCOMPLETE",science_completed=False,transport_complete=False,error_type=type(error).__name__,error=str(error)[:2048],traceback=traceback.format_exc()[-8192:])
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


