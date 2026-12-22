"""Independent J2 one-route carrier using the accepted local bounded capture library."""
import hashlib,json,os,stat,sys,time
from pathlib import Path
_ENTRY_TIME=time.monotonic()
_ENTRY_RAW=sys.stdin.buffer.read(524289)
if len(sys.argv)!=2 or not 0<len(_ENTRY_RAW)<=524288 or hashlib.sha256(_ENTRY_RAW).hexdigest()!=sys.argv[1]:
    raise ValueError("whole bounded independent J2 envelope")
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
_J2_REG=json.loads("{\"bytes\":3954,\"sha256\":\"7c0cf51db6aeff0541be38cd4311a6b4d157aa2a8970ebbeca320bb1546fb905\",\"git_blob\":\"7f6c06fb22a9cdd59512bfd9ca1bdd982059109e\"}")
_BACKEND=json.loads("{\"bytes\":3898,\"sha256\":\"22dea0696185c2df69a9ae893abbabbe2ae0e5f077bad670c5ffce90d76a77a1\",\"git_blob\":\"6bafb11743d2216576a93b53a6736a0044066cc8\"}")
_PYTHON=json.loads("{\"requested\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"resolved\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"bytes\":8020928,\"sha256\":\"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f\"}")
_RUNTIME=json.loads("{\"python\":\"3.12.3\",\"torch\":\"2.14.1+cpu\",\"device\":\"cpu\"}")
_REQUESTS=json.loads("{\"identity\":{\"bytes\":576,\"sha256\":\"58a541e53cd94f0649f59590378352e77a1d92e52a1b5c77ec46038f0f278fb3\",\"git_blob\":\"e087725b06c557cd8de0f857f4bb1cacc28a6af1\"},\"selected_overwrite\":{\"bytes\":586,\"sha256\":\"3fdab74ef9d7dec0b71eead67a1c51fe4f5945690d9bdb383b66c9882fdb8be2\",\"git_blob\":\"322800080fab10bbea04e6fca980e0ede1e2c9df\"},\"selected_residual_quarter\":{\"bytes\":593,\"sha256\":\"d10bcfb0837b773dbde2d2206199cafc49180b07c8b2ba66eb8deaa3b4caf0b6\",\"git_blob\":\"c774771d05b99ed838f1f62dde9ac49bf99a46a8\"},\"numeric_identity_text_head\":{\"bytes\":594,\"sha256\":\"a3cc29b7024b67de5ece0b5c38ff685c875395b7920c0bc84c9171259f26132f\",\"git_blob\":\"6e88a8d0875dff343744fd21839e3d5832840f7c\"}}")
CALLER=(18703,"56f8e908b4196643909c617cb5e076f84e6c877d8bfa5dc0c1a7cf64fdb9aaf0")
_ROUTES=list(_REQUESTS)
_ROOT_PREFIX="/home/qian-qi/HeptaRuntimeTasks/ndu-j2-restoration-snapshot-v1-"
_ALL_INPUTS=dict(FIXED)
_ALL_INPUTS.update(json.loads("{\"J1_LOADER.py\":[29784,\"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548\"],\"selected_restore_core.py\":[19131,\"3a372620891c78637a861819c1c4656b91fdaa6679fc99e9be7054842fc2d683\"],\"J1_BASELINE.json.gz\":[21861,\"8ea527223054f45f4a84cd5a4400a2900d0782fd89bc812d26558479d821f3ed\"],\"J1_BASELINE_RECEIPT.json\":[5797,\"4b421a5123402ea72703523db86ecf795957b2b8a18f936f4a616664d33dca2c\"],\"J2_REGISTRATION.json\":[3954,\"7c0cf51db6aeff0541be38cd4311a6b4d157aa2a8970ebbeca320bb1546fb905\"]}"))
_NATIVE_PATHS=json.loads("{\"THETA0.f32\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/THETA0.f32\",\"CURRENT.f32\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/CURRENT.f32\",\"BANK_ORIGINALS.tar.gz\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/BANK_ORIGINALS.tar.gz\",\"J1_BASELINE.json.gz\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-rog-baseline-v1/work/J1_BASELINE.json.gz\"}")
def admit_config(raw):
    global ROOT
    need(raw==_ENTRY_RAW and sha(raw)==sys.argv[1],"same whole immutable J2 envelope")
    c=parse(raw)
    fields={"schema","root","route","owning_task","run_nonce","outer_source","outer_requested","affinity_cpu",
            "python","runtime","backend_receipt","files","caller","bootstrap","registration","declaration"}
    need(set(c)==fields and c["schema"]=="hepta.J2.rog-forward-envelope.v1" and c["route"] in _ROUTES,
         "independent fixed one-route J2 envelope")
    ROOT=Path(_ROOT_PREFIX+str(_ROUTES.index(c["route"])).zfill(2))
    need(c["root"]==str(ROOT) and c["owning_task"]=="ndu-j2-"+c["route"].replace("_","-")+"-v1" and
         re.fullmatch(r"[0-9a-f]{32}",c["run_nonce"]) is not None,"fresh separate route identity")
    need(c["outer_requested"]=={"host":"rog","cpu_quota_percent":100,"memory_max_bytes":536870912,"nice":15,"timeout_seconds":120},
         "same additional outer constraints")
    need(c["runtime"]==_RUNTIME and c["python"]==_PYTHON and c["affinity_cpu"]==0 and
         0 in os.sched_getaffinity(0),"same actual qualified local CPU backend")
    args=sys.orig_argv
    need(args.count("-c")==1 and "-I" in args[:args.index("-c")] and "-B" in args[:args.index("-c")],
         "actual isolated no-bytecode source entry")
    source=args[args.index("-c")+1].encode()
    need(pin(source)==c["outer_source"],"executed whole J2 transport source")
    need((len(inline(c["caller"])),c["caller"]["sha256"])==CALLER and
         (len(inline(c["bootstrap"])),c["bootstrap"]["sha256"])==BOOTSTRAP,
         "exact new caller and unchanged bounded bootstrap")
    return c,source

def admit_registration(c):
    raw=inline(c["registration"]);need(pin(raw)==_J2_REG,"whole independently frozen J2 scientific registration")
    r=parse(raw)
    need(r["family_id"]=="J2_selected_restore_snapshot_v1" and r["runtime"]==_RUNTIME and
         r["route_order"]==_ROUTES and r["sources"]["caller"]==pin(inline(c["caller"])),
         "same fixed four-route family and actual source")
    backend=inline(c["backend_receipt"]);need(pin(backend)==_BACKEND,"complete actual original same-limit backend qualification")
    observed=parse(backend)
    need(observed["observation"]["backend_ready"] is True and observed["terminal"]["exit_code"]==0 and
         observed["terminal"]["output_complete"] is True and match_runtime(observed["observation"],c["runtime"]),
         "actual prior successful qualified runtime")
    return raw,r,backend

def admit_inputs(c,registration_raw):
    files=c["files"];expected_rows=dict(_ALL_INPUTS)
    p=_REQUESTS[c["route"]];expected_rows["J2_REQUEST.json"]=[p["bytes"],p["sha256"]]
    need(type(files) is list and len(files)==14 and len({x["name"] for x in files})==14 and
         {x["name"] for x in files}==set(expected_rows),"exact14 independent J2 private inputs")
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
    need(bodies["J2_REGISTRATION.json"]==registration_raw and
         sum(map(len,bodies.values()))<=8388608,"same registered body and unchanged total private cap")
    request=parse(bodies["J2_REQUEST.json"])
    need(request["route"]==c["route"] and request["registration_sha256"]==sha(registration_raw) and
         request["runtime"]==c["runtime"] and request["family_id"]=="J2_selected_restore_snapshot_v1",
         "one exact preregistered same-backend route")
    manifest_raw=inline(c["declaration"]);manifest=parse(manifest_raw)
    expected={"schema":"hepta-private-input-manifest-v1","owning_task":c["owning_task"],
        "is_private":True,"license_name":"Proprietary","total_bytes":sum(map(len,bodies.values())),
        "files":[{"name":x["name"],"path":str(ROOT/"inputs"/x["name"]),"bytes":x["bytes"],"sha256":x["sha256"]} for x in files]}
    need(manifest==expected,"complete actual-route14-file declaration")
    return bodies,origins,manifest_raw,manifest

def prepare(c,raw,source,report):
    ctx=_BASE_PREPARE(c,raw,source,report)
    ctx["saved"].append(private_file(ROOT/"source"/"BASE_TRANSPORT.py",_BASE_RAW))
    for name in ("J1_LOADER.py","selected_restore_core.py"):
        size,digest=_ALL_INPUTS[name];body=strict_read(ROOT/"inputs"/name,size,digest,True)
        compile(body,str(ROOT/"inputs"/name),"exec");report["compiled_without_execution"].append(name)
    report.update(input_count=14,phase="J2_train_route",route=c["route"],science_entry_attempts=0,
        base_transport_source=_BASE_PIN,original_J1_scientific_registration_changed=False,
        J2_scientific_registration_sha256=_J2_REG["sha256"])
    report.pop("baseline_science_entry_attempts",None)
    return ctx

from fractions import Fraction as _F
import math,struct
def qfrac(value):
    need(type(value) is list and len(value)==2 and all(type(x) is str for x in value),"exact rational pair")
    v=_F(int(value[0]),int(value[1]))
    need(value==[str(v.numerator),str(v.denominator)],"canonical exact rational")
    return v
def route_counts(route):
    head={"identity":0,"selected_overwrite":72,"selected_residual_quarter":72,"numeric_identity_text_head":18}[route]
    return dict(zip(("initial","policy","pre_flow","post_flow","head","emit","decode","feedback"),(1,9,36,72,head,head,4+head,292)))
def finite_words(value,count):
    need(type(value) is str and len(value)==8*count and re.fullmatch(r"[0-9a-f]+",value) is not None,"whole native F32 words")
    out=struct.unpack("<%df"%count,bytes.fromhex(value))
    need(all(math.isfinite(x) for x in out),"finite native F32 words")
    return out
def verify_tree(item,tree,video,route,raw_quality):
    expected=route_counts(route)
    need(item["video_id"]==tree["video_id"]==video and item["route"]==tree["route"]==route and
         tree["schema"]=="hepta.j2.selected-restoration.v1" and
         item["actual_counters"]==tree["actual_counters"]==expected,"complete actual route tree identity/counts")
    need(item["nodes"]==tree["nodes"] and len(tree["nodes"])==9 and len(tree["leaves"])==len(item["leaf_quality"])==73 and
         len(tree["events"])==72 and len(tree["transitions"])==9 and
         item["payload_count"]==tree["payload_count"]==len(tree["payloads"])==expected["decode"],
         "all complete physical actors/leaves/events/payloads")
    counts=[]
    for index,node in enumerate(tree["nodes"]):
        outer_check();finite_words(node["state_f32_hex"],16)
        p=finite_words(node["policy_f32_hex"],5);need(min(p)>0,"positive original F32 actor")
        values=[_F.from_float(x) for x in p];total=sum(values);norm=[x/total for x in values]
        need([qfrac(x) for x in node["normalized_represented_probabilities"]]==norm,"whole normalized original actor")
        q=[11*x for x in norm];k=[x.numerator//x.denominator for x in q]
        for j in sorted(range(5),key=lambda j:(-(q[j]-k[j]),j))[:11-sum(k)]:k[j]+=1
        k=[x+1 for x in k];counts.append(k)
        need(node["integer_counts"]==k and node["remaining_refines"]==(2 if index==0 else 1) and
             node["legal_actions"]==list(range(5)) and node["completed_modalities"]==[True]*4,
             "actual same five-action floor/Hamilton law")
    distinct=True
    for transition in tree["transitions"]:
        values=transition["control_states_f32_hex"]
        need(len(values)==4,"four actual shared-latent controls")
        for value in values:need(max(abs(x) for x in finite_words(value,16))<=1,"bounded actual control state")
        n=len(set(values));need(transition["distinct_control_states"]==n,"actual control distinctness")
        distinct=distinct and n==4
    need(item["controls_distinct"]==distinct,"observed control gate, not automatic admission")
    need(tree["leaves"][0]["payload_ids"]==[0,1,2,3] and item["leaf_quality"][0]==raw_quality,
         "actual raw root portfolio and same fixed quality floor")
    next_payload=4;heads=0;changed=0;mass=0
    for index,leaf in enumerate(tree["leaves"]):
        outer_check();ids=leaf["payload_ids"]
        need(len(ids)==4 and all(type(j) is int and 0<=j<len(tree["payloads"]) for j in ids),
             "four actual payload references per physical leaf")
        need(all(tree["payloads"][ids[m]]["mode"]==m for m in range(4)),"correct retained modality reference")
        q=[qfrac(x) for x in leaf["quality"]]
        need(len(q)==4 and all(0<=x<=1 for x in q) and leaf["quality"]==item["leaf_quality"][index],
             "whole exact modal qualities and compact match")
        if index==0:
            depth=0;expected_mass=64*counts[0][4];path=["STOP"]
        else:
            branch=(index-1)//9;position=(index-1)%9;action=branch//2;sigma=(-1,1)[branch%2]
            depth=1 if position==0 else 2
            selected=action if depth==1 else (position-1)//2
            expected_mass=2*counts[0][action]*counts[branch+1][4] if depth==1 else counts[0][action]*counts[branch+1][selected]
            path=[action,sigma,"STOP"] if depth==1 else [action,sigma,selected,(-1,1)[(position-1)%2]]
            parent=tree["leaves"][0 if depth==1 else 1+9*branch]["payload_ids"]
            event=tree["events"][index-1]
            need(event["selected_mode"]==selected and event["before"]==parent[selected] and
                 event["after"]==ids[selected] and all(ids[m]==parent[m] for m in range(4) if m!=selected),
                 "actual selected-only commit and unchanged other three references")
            expected_head=route!="identity" and (route!="numeric_identity_text_head" or selected==0)
            need(event["head_attempted"] is expected_head,"zero branch precedes all selected generation")
            if expected_head:
                need(ids[selected]==next_payload,"exact one newly emitted selected artifact")
                next_payload+=1;heads+=1
            else:
                need(ids[selected]==parent[selected] and event["route"]=="original-bytes-identity",
                     "exact alpha-zero original-reference identity")
            changed+=int(tree["payloads"][ids[selected]]["sha256"]!=tree["payloads"][parent[selected]]["sha256"])
        need(leaf["depth"]==depth and leaf["path"]==path and leaf["count"]==expected_mass,"same complete physical law/path")
        charge=(_F(5,32),_F(25,64),_F(39,64))[depth]
        reward=sum(q,_F(0))/8+min(q)/2-charge;phi=_F(round(reward*(1<<32)),1<<32)
        need(qfrac(leaf["fee"])==charge and qfrac(leaf["reward"])==reward and qfrac(leaf["phi"])==phi,
             "actual original fees/joint quality/exact Q32 replay")
        finite_words(leaf["terminal_state_f32_hex"],16);mass+=leaf["count"]
        if route=="identity":need(ids==[0,1,2,3] and leaf["quality"]==raw_quality,"all-four raw identity anchor")
        if route=="numeric_identity_text_head":
            need(ids[1:]==[1,2,3] and leaf["quality"][1:]==raw_quality[1:],"all72 numeric quality equalities by exact references")
    reuse=tree["reuse"]
    need(mass==1024 and heads==expected["head"] and next_payload==len(tree["payloads"]) and item["reuse"]==reuse,
         "full physical mass and complete selected emissions")
    need(reuse["unselected_payload_references"]==216 and reuse["selected_exact_byte_references"]==72-heads and
         reuse["selected_emissions"]==heads and reuse["selected_bytes_changed"]==changed and
         0<=reuse["selected_decoded_changed"]<=changed,"actual retained/replaced portfolio accounting")
    return {"controls_distinct":distinct,"heads":heads,"payloads":len(tree["payloads"]),"mass":mass}

def exact_leaf_laws(nodes):
    rows={name:[] for name in ("continuous_q","fine64_q","legacy_hamilton16")}
    N=1<<60
    for node in nodes:
        values=[_F.from_float(x) for x in finite_words(node["policy_f32_hex"],5)]
        norm=[x/sum(values) for x in values]
        quota=[N*x for x in norm];weights=[x.numerator//x.denominator for x in quota]
        remain=N-sum(weights);need(0<=remain<=4,"fine64 finite remainder")
        for j in sorted(range(5),key=lambda j:(-(quota[j]-weights[j]),j))[:remain]:weights[j]+=1
        rows["continuous_q"].append([(1+11*x)/16 for x in norm])
        rows["fine64_q"].append([_F(N+11*x,1<<64) for x in weights])
        rows["legacy_hamilton16"].append([_F(x,16) for x in node["integer_counts"]])
    laws={}
    for name,table in rows.items():
        masses=[table[0][4]]
        for index in range(8):
            reach=table[0][index//2]/2;masses.append(reach*table[index+1][4])
            for action in range(4):masses.extend([reach*table[index+1][action]/2]*2)
        need(len(masses)==73 and min(masses)>0 and sum(masses)==1,"all73 exact actual physical law masses")
        laws[name]=masses
    return laws
def qpair(value):return [str(value.numerator),str(value.denominator)]
def summarized(assessment):
    return {"eligible":assessment["eligible"],"domain_failure_count":len(assessment["domain_failures"]),
        "all96_raw_restoration_floors_pass":assessment["all96_raw_restoration_floors_pass"],
        "all_control_states_distinct_at_every_node":assessment["all_control_states_distinct_at_every_node"],
        "fee_profile":assessment["fee_profile"],"profiles":{law:{arm:({"available":False} if not v["available"] else
            {"available":True,"interval":v["interval"]}) for arm,v in row["profiles"].items()} for law,row in assessment["laws"].items()},
        "whole_assessment_sha256":sha(science_canonical(assessment))}
def verify_assessment(assessment,scale,items,trees,laws,control):
    expected_bad=[];fees=[_F(5,32)*scale,_F(25,64)*scale,_F(39,64)*scale]
    need(assessment["fee_profile"]==[qpair(x) for x in fees],"same unchanged reference price family")
    all_quality=True
    for law in ("continuous_q","fine64_q","legacy_hamilton16"):
        rows=assessment["laws"][law]["quality"]
        need(len(rows)==32,"complete per-law quality rows")
        for context,item in enumerate(items):
            for mode in range(4):
                row=rows[4*context+mode];floor=qfrac(item["leaf_quality"][0][mode])
                expected=sum(laws[context][law][leaf]*qfrac(item["leaf_quality"][leaf][mode]) for leaf in range(73))
                need(row["context"]==context and row["mode"]==mode and qfrac(row["raw_input_floor"])==floor and
                     qfrac(row["expected"])==expected and row["passed"]==(expected>=floor),
                     "independent exact actual all96 quality inequalities")
                all_quality=all_quality and expected>=floor
    for context,item in enumerate(items):
        for leaf,values in enumerate(item["leaf_quality"]):
            q=[qfrac(x) for x in values];depth=0 if leaf==0 else 1 if (leaf-1)%9==0 else 2
            reward=sum(q,_F(0))/8+min(q)/2-fees[depth];phi=_F(round(reward*(1<<32)),1<<32)
            if not(0<=reward<=1 and 0<=phi<=1):
                expected_bad.append({"context":context,"leaf":leaf,"reward":qpair(reward),"phi":qpair(phi),"depth":depth})
    need(assessment["domain_failures"]==expected_bad and
         assessment["all96_raw_restoration_floors_pass"]==all_quality and
         assessment["all_control_states_distinct_at_every_node"]==control and
         assessment["eligible"]==(not expected_bad and all_quality and control),
         "independent exact quality/domain/control scientific eligibility")
    return {"eligible":assessment["eligible"],"domain_failure_count":len(expected_bad),
            "all96_quality":all_quality,"controls_distinct":control}

def verify_science(stdout,stderr,ctx,report):
    need(len(commands)==1 and commands[0]["returncode"]==0 and commands[0]["reaped"] is True,"one completed owned J2 child")
    lines=stdout.decode("utf-8","strict").splitlines();need(len(lines)==1,"one complete final J2 caller JSON")
    final=parse(lines[0])
    need(final["schema"]=="hepta.j2.private-forward.v1" and final["exit_code"]==0 and
         final["science_completed"] is True and final["status"]=="ROUTE_COMPLETE" and final["all_whole_readback"] is True,
         "separate complete operational forward outcome")
    names={p.name for p in (ROOT/"work").iterdir()}
    need(names=={"hepta-input-attestation.json","hepta-process-resources.json","J2_COHORT.json.gz",
                 "J2_AUDIT.json.gz","J2_RESULT.json"},"exact complete bounded new output inventory")
    rows={};data={}
    for name,cap in (("J2_COHORT.json.gz",262144),("J2_AUDIT.json.gz",2097152),("J2_RESULT.json",1048576)):
        rows[name],data[name]=output_row(ROOT/"work"/name,cap)
    need(len(final["artifacts"])==3 and {x["name"] for x in final["artifacts"]}==set(rows),"all complete declared new artifacts")
    for claimed in final["artifacts"]:
        need(claimed["whole_readback"] is True and all(claimed[k]==rows[claimed["name"]][k] for k in ("bytes","sha256")),
             "whole actual announced artifact")
    need(final["result"]==next(x for x in final["artifacts"] if x["name"]=="J2_RESULT.json"),"one matching inner result")
    inner=parse(data["J2_RESULT.json"]);bundle=parse(gunzip(data["J2_COHORT.json.gz"],4194304))
    audit=parse(gunzip(data["J2_AUDIT.json.gz"],16777216));route=cfg["route"]
    need(inner["schema"]==final["schema"] and inner["status"]==final["status"] and inner["exit_code"]==0 and
         inner["science_completed"] is True and inner["route"]==route and inner["family_id"]=="J2_selected_restore_snapshot_v1" and
         inner["registration_sha256"]==_J2_REG["sha256"] and inner["context_ids"]==TRAIN_IDS,
         "whole actual independent J2 family/route/cohort")
    need(inner["current_checkpoint_sha256"]==FIXED["CURRENT.f32"][1] and
         inner["ball_before"]["inside"] is True and inner["model_parameters_whole_unchanged"] is True and
         inner["input_postimages_whole_equal"] is True and inner["protocol_attestation_and_resources_untouched"] is True and
         inner["all_listed_artifacts_whole_readback"] is True and inner["caller_source"]==pin(inline(cfg["caller"])),
         "whole original sphere/unchanged827123 words/source/input/protocol postimages")
    expected_inputs=[{k:x[k] for k in ("name","bytes","sha256")} for x in cfg["files"]]
    need(sorted(inner["request_and_source_inputs"],key=lambda x:x["name"])==sorted(expected_inputs,key=lambda x:x["name"]),
         "all14 exact actual source/data inputs")
    need(inner["artifacts"]==[x for x in final["artifacts"] if x["name"]!="J2_RESULT.json"],"whole inner artifact inventory")
    need(match_runtime(inner["runtime"],_RUNTIME) and inner["runtime"]["single_thread"] is True and
         inner["runtime"]["actual_affinity_cpus"]==[0] and
         inner["runtime"]["torch_config_sha256"]=="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc" and
         0<=inner["actual_cpu_seconds"]<=38 and 0<=inner["actual_wall_seconds"]<=48,
         "same actually observed CPU kernel and bounded scientific publication")
    limits={"RLIMIT_CPU":[45,46],"RLIMIT_AS":[1073741824]*2,"RLIMIT_FSIZE":[4194304]*2,"RLIMIT_NOFILE":[64]*2,"RLIMIT_CORE":[0,0]}
    need(inner["actual_process_limits"]==limits and all(inner[k]==0 for k in
         ("new_encoder_calls","new_encoder_VJP_calls","new_gradient_calls","new_optimization_proposals","new_parameter_words")),
         "same process caps and zero new training/encoder")
    expected=route_counts(route);total={k:8*v for k,v in expected.items()};actual=inner["actual_method_attempt_counters"]
    need(inner["complete_per_context_counts"]==expected and inner["completed_actual_calls_with_zero_keys"]==total and
         set(actual)=={"actual","proxy"} and actual["proxy"]=={} and set(actual["actual"])<=set(total) and
         all(actual["actual"].get(k,0)==v for k,v in total.items()) and
         inner["completed_model_methods"]==sum(total[k] for k in ("initial","policy","pre_flow","post_flow","head")),
         "one actual whole TRAIN8 with legitimate absent zero keys")
    need(inner["restoration_only"] is True and inner["missing_or_first_generation_supported"] is False and
         inner["CPU_calibrated_price_claimed"] is False and inner["free_STOP_global_optimum_claimed"] is False and
         inner["full_media_cold_verification_pending"] is True and inner["EVAL_used_for_proposal_or_selection"] is False,
         "unchanged honest scientific scope")
    need(bundle["schema"]=="hepta.j2.restoration-cohort.v1" and bundle["route"]==route and
         bundle["checkpoint_sha256"]==FIXED["CURRENT.f32"][1] and bundle["context_ids"]==TRAIN_IDS and
         bundle["price_scale"]==["1","1"] and len(bundle["items"])==len(audit["contexts"])==8,
         "complete actual cohort bundle, no silent slot loss")
    need(audit["schema"]=="hepta.j2.route-audit.v1" and audit["all_new_media_bytes_retained"] is False and
         audit["full_media_cold_verification_pending"] is True,"warm audit does not claim unretained media")
    reference_raw=strict_read(ROOT/"inputs"/"J1_BASELINE.json.gz",21861,
        "8ea527223054f45f4a84cd5a4400a2900d0782fd89bc812d26558479d821f3ed",True)
    reference=parse(gunzip(reference_raw,4194304))
    need(reference["context_ids"]==TRAIN_IDS and reference["checkpoint_sha256"]==FIXED["CURRENT.f32"][1] and
         inner["reference_baseline"]==pin(reference_raw) and inner["reference_new_model_calls"]==0,
         "same actually completed cached all-four reference")
    roots={};root_inverse={};children={};child_inverse={};actors={};tree_checks=[];laws=[]
    for index,(item,tree) in enumerate(zip(bundle["items"],audit["contexts"])):
        outer_check()
        raw_quality=reference["items"][index]["leaf_quality"][0]
        need(inner["raw_input_quality"][index]==raw_quality,"same actual observed restoration initializer")
        tree_checks.append(verify_tree(item,tree,TRAIN_IDS[index],route,raw_quality))
        laws.append(exact_leaf_laws(tree["nodes"]))
        root_hash=tree["root_public_sha256"];root_class=item["root_class"]
        need(type(root_class) is int and 0<=root_class<8 and re.fullmatch(r"[0-9a-f]{64}",root_hash) is not None and
             roots.setdefault(root_class,root_hash)==root_hash and root_inverse.setdefault(root_hash,root_class)==root_class,
             "actual complete root public partition")
        hashes=tree["child_public_sha256"];classes=item["child_classes"]
        need(len(hashes)==len(classes)==len(item["child_feedback_f32_hex"])==8,"all physical child histories")
        need(item["root_feedback_f32_hex"]==tree["transitions"][0]["feedback_f32_hex"],"actual root feedback in compact")
        for n,(value,label) in enumerate(zip(hashes,classes)):
            need(type(label) is int and 0<=label<64 and re.fullmatch(r"[0-9a-f]{64}",value) is not None and
                 children.setdefault(label,value)==value and child_inverse.setdefault(value,label)==label,
                 "actual re-merged child public partition")
            need(item["child_feedback_f32_hex"][n]==tree["transitions"][n+1]["feedback_f32_hex"],
                 "same actual post-commit public feedback")
        for value,node in zip([root_hash]+hashes,tree["nodes"]):
            need(node["public_history_sha256"]==value and actors.setdefault(value,node)==node,
                 "identical actual public history has one deterministic F32 actor")
    need(set(roots)==set(range(8)) and set(children)==set(range(len(children))) and 32<=len(children)<=64,
         "exact canonical actual public-class indices")
    grouping={"root_classes":8,"child_classes":len(children),"physical_child_branches":64,"physical_leaves":584,
        "alias_branches_retained":64-len(children),
        "class_sizes":[sum(item["child_classes"].count(i) for item in bundle["items"]) for i in range(len(children))]}
    need(bundle["public_grouping"]==inner["public_grouping"]==grouping and sum(grouping["class_sizes"])==64,
         "complete actual post-commit public partition")
    if route=="identity":need(len(children)==32 and all(n==2 for n in grouping["class_sizes"]),"identity retains both physical outcomes")
    if route=="numeric_identity_text_head":need(32<=len(children)<=40,"only text may distinguish private physical outcomes")
    prices=[["1","1"],["1","2"],["1","4"]]
    need(inner["price_grid"]==prices and len(audit["price_family"])==len(audit["reference_price_family"])==
         len(inner["price_family"])==len(inner["reference_price_family"])==3,"complete preregistered three-price family")
    control=all(x["controls_distinct"] for x in tree_checks);price_gates=[]
    for n,scale in enumerate(prices):
        full=audit["price_family"][n];ref=audit["reference_price_family"][n]
        need(full["scale"]==ref["scale"]==inner["price_family"][n]["scale"]==
             inner["reference_price_family"][n]["scale"]==scale,"same exact price in both observed portfolios")
        gate=verify_assessment(full["assessment"],qfrac(scale),bundle["items"],audit["contexts"],laws,control)
        need(inner["price_family"][n]["assessment"]==summarized(full["assessment"]) and
             inner["reference_price_family"][n]["assessment"]==summarized(ref["assessment"]),
             "complete exact assessment bodies bound by both result summaries")
        price_gates.append({"scale":scale,**gate})
    first=audit["price_family"][0]["assessment"]
    need(inner["assessment"]==summarized(first) and
         bundle["assessment_sha256"]==sha(science_canonical(first)) and
         inner["logical_eligible"]==first["eligible"],"scientific eligibility separate from complete forward delivery")
    need(inner["route_reuse"]==[{"video_id":x["video_id"],**x["reuse"]} for x in bundle["items"]] and
         inner["input_validation_codec_decodes"]==64 and inner["reference_fees_preserved"] is True,
         "whole actual reuse/cached-bank validation counts and unchanged declared fees")
    report.update(science_completed=True,transport_complete=True,route=route,
        family_id=inner["family_id"],registration_sha256=_J2_REG["sha256"],
        logical_eligible=inner["logical_eligible"],price_family_eligibility=price_gates,
        actual_method_attempt_counters=actual,completed_actual_calls_with_zero_keys=total,
        completed_model_methods=inner["completed_model_methods"],tree_checks=tree_checks,
        public_grouping=grouping,child_artifacts=list(rows.values()),
        actual_science_cpu_seconds=inner["actual_cpu_seconds"],actual_science_wall_seconds=inner["actual_wall_seconds"],
        actual_science_peak_rss_bytes=inner["peak_process_rss_bytes"],new_encoder_calls=0,new_gradient_calls=0,
        new_optimization_proposals=0,model_parameters_whole_unchanged=True,
        reference_new_model_calls=0,full_media_cold_verification_pending=True,
        independent_outer_check_scope="All73 physical leaves, complete selected commits, original Hamilton/F32 laws, all96 quality inequalities per price, exact fees/Q32/domain and actual public-alias consistency. Full NDU bodies are produced by pinned original engine and hash-bound; this outer is not an independent NDU implementation.")
    return final

def run_once(c,ctx,report):
    need(remaining()>=63,"full unchanged child wall and reap reserve")
    environment={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PYTHONDONTWRITEBYTECODE":"1","CUDA_VISIBLE_DEVICES":"","TMPDIR":str(ROOT/"tmp"),**{k:"1" for k in THREADS},"HEPTA_PRIVATE_INPUT_ROOT":str(ROOT/"inputs"),"HEPTA_PRIVATE_INPUT_ATTESTATION":str(ROOT/"work"/"hepta-input-attestation.json"),"HEPTA_ROG_LAUNCH_CONTRACT":str(ROOT/"source"/"CHILD_LAUNCH.json")}
    argv=[c["python"]["requested"],"-I","-B",str(ROOT/"source"/"ROG_CHILD.py"),str(ROOT/"source"/"J1_CALLER.py")]
    report["science_entry_attempts"]=1
    report["outer_peak_rss_before_child_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    code,stdout,stderr=capture("J2_CHILD",argv,ROOT/"work",60,environment)
    need(code==0,"actual completed scientific child exit0")
    postimages(ctx,report)
    receipt,resources=resource_receipt(ctx,commands[0])
    report["observed_resource_receipt"]=receipt;report["observed_resources"]=resources
    report["final_caller_message"]=verify_science(stdout,stderr,ctx,report)
    outer_check();report["status"]="J2_ROUTE_COMPLETE"

def retained_outputs(report):
    rows=[];errors=[];total=0
    if commands and commands[0].get("pid") is not None and commands[0].get("reaped") is not True:
        return [],[{"reason":"child leader reap not established; no mutable spool/output is represented as a stable full read"}]
    for relative in ("J2_CHILD.stdout","J2_CHILD.stderr","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/J2_COHORT.json.gz","work/J2_AUDIT.json.gz","work/J2_RESULT.json"):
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
        count_scope="One fixed TRAIN8 route; all73 physical leaves per context. Zero new encoder, gradient, proposals or parameter updates. Failure counters are attempts and do not certify a completed cohort.",
        original_native_terminal_and_ROOT_whole_reception_required_before_route_closure=True)
    if errors:report.update(status="OUTPUT_READBACK_INCOMPLETE",transport_complete=False)
    result=private_file(ROOT/"ROG_RESULT.json",canonical(report))
    manifest={"schema":"hepta-j2-rog-output-manifest-v1","result":result,"owning_task":cfg["owning_task"],"run_nonce":cfg["run_nonce"],"route":cfg["route"],"files":rows,"all_retained_whole_readback":not errors,"science_completed":report["science_completed"],"transport_complete":report["transport_complete"],"h_terminal_and_ROOT_full_reception_still_required":True}
    manifest_row=private_file(ROOT/"ROG_MANIFEST.json",canonical(manifest))
    outer_check();return result,manifest_row

def main():
    global cfg
    os.umask(0o077)
    need(sys.platform=="linux" and os.getuid()==os.geteuid() and os.geteuid()!=0,"ordinary Linux user")
    need(hasattr(os,"WNOWAIT") and signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,"exclusive child waiter")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    report={"schema":"hepta-j2-rog-route-run-v1","status":"NOT_STARTED","science_completed":False,"transport_complete":False,"root_created":False}
    ctx=None;exit_code=1
    try:
        cfg,source=admit_config(_ENTRY_RAW);report["envelope"]=pin(_ENTRY_RAW)
        ctx=prepare(cfg,_ENTRY_RAW,source,report)
        report["status"]="STAGED_AND_COMPILED_NO_SCIENCE_YET"
        run_once(cfg,ctx,report);exit_code=0
    except Exception as error:
        report.update(status="ROUTE_INCOMPLETE",science_completed=False,transport_complete=False,error_type=type(error).__name__,error=str(error)[:2048],traceback=traceback.format_exc()[-8192:])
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
