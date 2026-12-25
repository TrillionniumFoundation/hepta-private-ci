import hashlib,itertools,json,os,resource,signal,stat,sys,time,zipfile
from pathlib import Path
from fractions import Fraction as F
SOURCE=Path("/home/qian-qi/wsp-r22-t6-common-bias-ef7f2d66edc9-v1/evidence")
OUT=Path("/home/qian-qi/wsp-r22-t6-posthoc-retention-ef7f2d66edc9-v1")
os.umask(0o077);sys.set_int_max_str_digits(10000)
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CPU,(50,55))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
def alarm(*_):raise TimeoutError("posthoc-retention60-second cap")
signal.signal(signal.SIGALRM,alarm);signal.alarm(60)
start=time.monotonic();cpu=time.process_time()
request_raw=sys.stdin.buffer.read(65537)
if len(request_raw)>65536:raise ValueError("request cap")
request=json.loads(request_raw)
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def canonical(o):return (json.dumps(o,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def load_bytes(name,pin):
    p=SOURCE/name
    if Path(name).is_absolute() or ".." in Path(name).parts:raise ValueError("relative original member")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size!=pin["bytes"] or a.st_size>2097152:
            raise ValueError("original bounded regular identity")
        data=os.read(fd,a.st_size+1)
        if ident(data)!=pin:raise ValueError("whole original SHA "+name)
        z=os.fstat(fd);pathstat=p.lstat()
        v=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
        if v(a)!=v(z) or v(a)!=v(pathstat):raise ValueError("original version changed")
        return data
    finally:os.close(fd)
def save(name,raw):
    if len(raw)>2097152:raise ValueError("output member cap")
    with (OUT/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return ident(raw)
manifest_raw=load_bytes("MANIFEST.json",request["manifest"])
complete_raw=load_bytes("COMPLETE.json",request["complete"])
manifest=json.loads(manifest_raw);complete=json.loads(complete_raw)
if complete["manifest"]!=request["manifest"] or complete["results"]!=manifest["files"]["RESULTS.json"]:
    raise ValueError("original complete binding")
if len(manifest["files"])!=371 or manifest["stored_bytes"]!=11060613:
    raise ValueError("fixed complete experiment")
omitted={k:v for k,v in manifest["files"].items() if k.startswith(("checkpoints/","private/"))}
if len(omitted)!=4:raise ValueError("exact four private weight images")
public={k:v for k,v in manifest["files"].items() if k not in omitted}
public.update({"MANIFEST.json":request["manifest"],"COMPLETE.json":request["complete"]})
if len(public)!=369:raise ValueError("exact public original member count")
if os.statvfs(OUT.parent).f_bavail*os.statvfs(OUT.parent).f_frsize<67108864:raise ValueError("disk reserve")
OUT.mkdir(mode=0o700)
raws={"MANIFEST.json":manifest_raw,"COMPLETE.json":complete_raw}
try:
    for name,pin in public.items():
        if name not in raws:raws[name]=load_bytes(name,pin)
    selection=json.loads(raws["FINITE_SELECTION.json"])
    pool=json.loads(raws["CANDIDATE_POOL.json"])
    rows=selection["all_candidates"]
    if len(rows)!=354 or pool["count"]!=354 or selection["passing_candidates"]!=0:
        raise ValueError("complete354 negative finite family")
    details={};failure_sets=[];combo={};flag_masks={}
    for i,row in enumerate(rows):
        if row["index"]!=i or row["word_le"]!=pool["rows"][i]["word_le"]:
            raise ValueError("fixed candidate index/word")
        path=row["detail"]["path"]
        if {k:row["detail"][k] for k in ("bytes","sha256")}!=public[path]:
            raise ValueError("candidate detail SHA")
        d=json.loads(raws[path]);details[i]=d
        if d["gate"]!=row["gate"] or len(d["root_deltas"])!=64:
            raise ValueError("candidate summary binding")
        flags=set()
        for key,v in row["gate"]["groups"].items():
            if F(v["mean_delta_primary_exact"])<0:flags.add("PRIMARY:"+key)
        if not any(F(v["mean_delta_primary_exact"])>0 for v in row["gate"]["groups"].values()):
            flags.add("PRIMARY:NO_STRICT_IMPROVEMENT")
        for rr in d["root_deltas"]:
            root=rr["world"]+"/"+rr["law"]
            if F(rr["lower_CVaR5_delta_exact"])<0:flags.add("CVAR:"+root)
            if F(rr["negative_probability_delta_exact"])>0:flags.add("LOSS:"+root)
        if (not flags)!=row["gate"]["development_gate"]:raise ValueError("independent finite rejection gate")
        failure_sets.append(flags)
        for flag in flags:flag_masks[flag]=flag_masks.get(flag,0)|(1<<i)
        bits=tuple(row["gate"][k] for k in ("four_group_mean_nonnegative_and_one_strict",
            "all64_root_lower_CVaR5_nondecreasing","all64_root_negative_probability_nonincreasing"))
        combo[str(bits)]=combo.get(str(bits),0)+1
    all_mask=(1<<354)-1
    ordered=sorted(flag_masks,key=lambda k:(-flag_masks[k].bit_count(),k))
    cover=None;searched=[]
    for k in (1,2,3):
        checked=0
        for group in itertools.combinations(ordered,k):
            checked+=1;got=0
            for flag in group:got|=flag_masks[flag]
            if got==all_mask:cover=list(group);break
        searched.append({"cardinality":k,"combinations_checked":checked,"found":cover is not None})
        if cover is not None:break
    if cover is None:
        cover=[];covered=0
        while covered!=all_mask:
            flag=max(ordered,key=lambda k:((flag_masks[k]&~covered).bit_count(),k))
            if (flag_masks[flag]&~covered)==0:raise ValueError("rejection cover missing")
            cover.append(flag);covered|=flag_masks[flag]
    if any(not(set(cover)&fs) for fs in failure_sets):raise ValueError("independent cover verification")
    minimal_proved=next((x["cardinality"] for x in searched if x["found"]),None)
    def compact(row):
        d=details[row["index"]]
        return {"index":row["index"],"bias":row["bias"],"word_le":row["word_le"],
            "delta_exact":row["delta_exact"],"gate":row["gate"],
            "failure_flags":sorted(failure_sets[row["index"]]),
            "root_loss_violations":[r for r in d["root_deltas"] if F(r["negative_probability_delta_exact"])>0],
            "root_CVaR_violations":[r for r in d["root_deltas"] if F(r["lower_CVaR5_delta_exact"])<0]}
    key=lambda r:(-F(r["gate"]["equal_weight64_mean_delta_exact"]),r["index"])
    best=min(rows,key=key)
    feasible_risk=[r for r in rows if r["gate"]["all64_root_lower_CVaR5_nondecreasing"] and
                   r["gate"]["all64_root_negative_probability_nonincreasing"]]
    pc=[r for r in rows if r["gate"]["four_group_mean_nonnegative_and_one_strict"] and
                   r["gate"]["all64_root_lower_CVaR5_nondecreasing"]]
    diagnostic=None
    if pc:
        def partial_key(r):
            loss=[F(x["negative_probability_delta_exact"]) for x in details[r["index"]]["root_deltas"]]
            return (sum(x>0 for x in loss),max(loss),-F(r["gate"]["equal_weight64_mean_delta_exact"]),r["index"])
        diagnostic=compact(min(pc,key=partial_key))
    controls={}
    for name in ("BCE_CLOSED","BCE_ADAM"):
        a=json.loads(raws["arms/"+name+".json"])
        bad=[]
        for r in a["records"]:
            d=r["result"]["risk_delta"]
            if F(d["negative_probability"])>0 or F(d["lower_CVaR_5_percent"])<0:
                bad.append({"world":r["world"],"law":r["law"],
                    "delta_primary_exact":r["result"]["delta_primary_exact"],
                    "negative_probability_delta_exact":d["negative_probability"],
                    "lower_CVaR5_delta_exact":d["lower_CVaR_5_percent"],
                    "reachable_T6_changes":r["result"]["changed_reachable_T6_rows"]})
        controls[name]={"summary":a["summary"],"risk_violations":bad}
    analysis={"schema":"hepta.wsp.r22.t6.posthoc-exact-analysis.v1",
        "status":"COMPLETE_READONLY_ANALYSIS_OF_RETAINED_FINITE_RESULTS",
        "original_result":manifest["files"]["RESULTS.json"],"original_manifest":request["manifest"],
        "all354_independently_rejected":True,"three_gate_combinations":combo,
        "risk_feasible_candidates":len(feasible_risk),"primary_and_CVaR_pass_candidates":len(pc),
        "best_unconstrained_primary":compact(best),
        "best_risk_feasible":compact(min(feasible_risk,key=key)) if feasible_risk else None,
        "diagnostic_minimum_loss_violations_among_primary_CVaR_pass":diagnostic,
        "rejection_cover":{"flags":cover,"covers_candidates":354,"minimal_cardinality_proved":minimal_proved,
            "exact_search":searched,"scope":"Only this frozen executed354-word family; not all parameters"},
        "universal_violated_flags":sorted(set.intersection(*failure_sets)),
        "flag_violation_counts":{k:flag_masks[k].bit_count() for k in sorted(flag_masks)},
        "controls":controls,
        "new_candidate_selection_or_model_calls":0,"new_DP_calls":0,"training_steps":0,
        "posthoc_diagnostic_only":True,"original_files_modified":False}
    ar=canonical(analysis);aid=save("ANALYSIS.json",ar)
    contents={"schema":"hepta.wsp.r22.t6.public-archive-contents.v1",
        "original_members":public,"added_analysis":aid,"omitted_private_weight_images":omitted,
        "original_manifest_still_lists_omitted_private_files":True}
    cr=canonical(contents);save("PUBLIC_CONTENTS.json",cr)
    archive=OUT/"T6_COMMON_BIAS_PUBLIC_EVIDENCE.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
        for name,data in sorted({**raws,"ANALYSIS.json":ar,"PUBLIC_CONTENTS.json":cr}.items()):
            zi=zipfile.ZipInfo(name,(1980,1,1,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED
            zi.external_attr=(stat.S_IFREG|0o600)<<16
            z.writestr(zi,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    expected={**public,"ANALYSIS.json":aid,"PUBLIC_CONTENTS.json":ident(cr)}
    with zipfile.ZipFile(archive,"r") as z:
        if sorted(z.namelist())!=sorted(expected) or len(z.namelist())!=371:raise ValueError("archive complete whitelist")
        for name,pin in expected.items():
            if ident(z.read(name))!=pin:raise ValueError("reopened ZIP exact bytes "+name)
    with archive.open("rb") as f:az={"bytes":archive.stat().st_size,"sha256":hashlib.file_digest(f,"sha256").hexdigest()}
    if az["bytes"]>16777216:raise ValueError("archive cap")
    fd=os.open(archive,os.O_RDONLY);os.fsync(fd);os.close(fd)
    receipt={"schema":"hepta.wsp.r22.t6.posthoc-retention.receipt.v1","status":"COMPLETE",
        "archive":az,"archive_members":371,"original_public_members":369,"private_weight_images_omitted":4,
        "analysis":aid,"original_manifest":request["manifest"],"request_sha256":hashlib.sha256(request_raw).hexdigest(),
        "wall_seconds":time.monotonic()-start,"cpu_seconds":time.process_time()-cpu,
        "new_model_calls":0,"new_DP_calls":0,"new_training_steps":0,
        "original_file_writes":0,"reopened_all_members_verified":True}
    rid=save("RECEIPT.json",canonical(receipt))
    save("COMPLETE.json",canonical({"receipt":rid,"archive":az,"analysis":aid}))
    print(json.dumps(receipt),flush=True)
except BaseException as exc:
    try:save("FAILURE.json",canonical({"type":type(exc).__name__,"error":str(exc),"scientific_reruns":0}))
    except BaseException:pass
    raise
finally:signal.alarm(0)
