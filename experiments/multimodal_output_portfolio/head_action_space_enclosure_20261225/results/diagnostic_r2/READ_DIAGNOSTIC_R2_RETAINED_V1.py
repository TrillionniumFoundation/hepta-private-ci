"""Read-only recovery of the one completed oracle diagnostic. No scientific imports."""
import argparse, collections, hashlib, io, json, os, resource, signal, sys, time, traceback, zipfile
from fractions import Fraction
from pathlib import Path, PurePosixPath
START=time.monotonic()
BASE=Path("/home/qian-qi/work/ndu-head-action-oracle-29c21622-20261225-v1")
ORIGINAL=BASE/"first_diagnostic_r2"
OUT=BASE/"first_diagnostic_r2_readback_v1"
SOURCE_COMMIT="1cb218e38134c3e32728a027b29847b91acc117c"
SOURCE_SHA="6bb9f0e627358048045537a0b70e9c9c707124fdd0f9e68bc4e16ec356d13714"
EXEC_SHA="7eb1d706cde7bc55c8ef7fffdc5090e4327d08e93814c28d677fa05aef72c0cb"
SCIENCE_SHA="c174ece947293d8a98618414dcc5e4fec93e50925b09f356f3ad846407cb05c1"
ARCHIVE_SHA="2fd95896e412566f8dae1568b89745faff6d1823a2e27ace9e920a0df415fdf1"
RESULT_SHA="d082746d14f5bd69c6101ee014d4e2ddc84ef8e8a812294bc91092929123a285"
PREFIX="experiments/multimodal_output_portfolio/head_action_space_enclosure_20261225/results/diagnostic_r2/"
def rec(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def js(v): return (json.dumps(v,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode()
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb",buffering=0) as f:
        n=0
        while n<len(b):
            k=f.write(b[n:])
            if not k: raise OSError("write made no progress")
            n+=k
        os.fsync(f.fileno())
    if p.read_bytes()!=b: raise OSError("readback mismatch")
def q(v):
    a,b=Fraction(int(v["numerator"]),int(v["denominator"])).as_integer_ratio()
    if str(a)!=v["numerator"] or str(b)!=v["denominator"]: raise ValueError("noncanonical saved rational")
    return Fraction(a,b)
def iv(v):
    if v["type"]!="Interval": raise ValueError("saved interval type")
    l,u=q(v["lower"]),q(v["upper"])
    if l>u: raise ValueError("saved interval order")
    return l,u
def recurse(v):
    if isinstance(v,dict):
        if set(v)=={"numerator","denominator"}: q(v)
        elif v.get("type")=="Interval": iv(v)
        else:
            for x in v.values(): recurse(x)
    elif isinstance(v,list):
        for x in v: recurse(x)
def rational(x): return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
def interval(a,b): return {"type":"Interval","lower":rational(a),"upper":rational(b)}
def unpack(v):
    if v.get("isError"): raise ValueError("original tool error")
    return v.get("structuredContent") or json.loads("\n".join(x["text"] for x in v["content"] if x["type"]=="text"))
def main():
    p=argparse.ArgumentParser();p.add_argument("--reader-blob",required=True);p.add_argument("--evidence",type=Path,required=True);p.add_argument("--evidence-blob",required=True);a=p.parse_args()
    own=Path(__file__).read_bytes(); evidence_raw=a.evidence.read_bytes()
    if blob(own)!=a.reader_blob or blob(evidence_raw)!=a.evidence_blob: raise ValueError("frozen reader/evidence identity")
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(25,30));resource.setrlimit(resource.RLIMIT_AS,(768<<20,768<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.alarm(45)
    OUT.mkdir(exist_ok=False)
    write(OUT/"READ_RETAINED_DIAGNOSTIC.py",own);write(OUT/"OPERATOR_EVIDENCE.private.json",evidence_raw)
    checks=[]; success=False; failure=None
    def check(ok,name):
        checks.append({"name":name,"passed":bool(ok)})
        if not ok: raise ValueError(name)
    try:
        e=json.loads(evidence_raw);status=unpack(e["status"]);logs=unpack(e["logs"])
        check(status["job_id"]==logs["job_id"]=="1a2b02de95a-d253-2b4fa","original job")
        check(status["state"]=="succeeded" and status["exit_code"]==0 and status["output_complete"] and status["output_durable"] and not status["timed_out"] and not status["automatic_retry"],"original authoritative terminal")
        for name,size in (("stdout",423),("stderr",0)):
            row=logs[name];raw=bytes.fromhex(row["bytes_hex"])
            check(row["offset"]==0 and row["next_offset"]==size and row["eof"] and row["size"]==size and len(raw)==size and raw.decode()==row["text"],"complete "+name)
            check(status["log_bytes"][name]=={"seen":size,"stored":size} and status["log_synced"][name] and not status["log_truncated"][name] and status["log_errors"][name] is None,"durable "+name)
        raw=(BASE/"first_diagnostic_r2.original.zip").read_bytes()
        check(rec(raw)=={"bytes":5482909,"sha256":ARCHIVE_SHA},"archive identity")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist()
            check(len(names)==107 and len(set(names))==107 and all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts and "\\" not in n for n in names),"archive members")
            check(z.testzip() is None,"all member CRC")
            members={n:z.read(n) for n in names}
        mf=json.loads(members["FILE_MANIFEST.json"])
        check(mf["inventory_errors"]==[] and len(mf["files"])==106 and set(names)==set(mf["files"])|{"FILE_MANIFEST.json"},"outer manifest")
        for name,value in mf["files"].items():
            check(rec(members[name])==value and not (ORIGINAL/name).is_symlink() and (ORIGINAL/name).read_bytes()==members[name],"original:"+name)
        check((ORIGINAL/"FILE_MANIFEST.json").read_bytes()==members["FILE_MANIFEST.json"],"outer manifest original")
        for folder,manifest,sha,count in (("source_snapshot","SOURCE_MANIFEST.json",SOURCE_SHA,18),("executor_snapshot","EXECUTOR_MANIFEST.json",EXEC_SHA,4)):
            mraw=members[folder+"/"+manifest];m=json.loads(mraw)
            check(rec(mraw)["sha256"]==sha and len(m["files"])==count,"source closure "+folder)
            for n,pin in m["files"].items(): check(rec(members[folder+"/"+n])==pin,folder+":"+n)
        sm=members["science/FILE_MANIFEST.json"];sf=json.loads(sm)
        check(rec(sm)=={"bytes":3983,"sha256":SCIENCE_SHA} and len(sf["files"])==25 and sf["finalization_errors"]==[],"science manifest")
        for n,pin in sf["files"].items(): check(rec(members["science/"+n])==pin,"science:"+n)
        result=json.loads(members["science/data/RESULT.json"]);recurse(result)
        check(rec(members["science/data/RESULT.json"])=={"bytes":203607,"sha256":RESULT_SHA},"result identity")
        check(result["passed"] and result["role"]=="diagnose" and result["published_commit"]==SOURCE_COMMIT and result["source_manifest"]==SOURCE_SHA,"result binding")
        check({k:v for k,v in result.items() if k not in {"role","published_commit","source_manifest","elapsed_seconds"}}==json.loads(members["science/data/ANALYSIS_BEFORE_FINAL_CHECK.json"]),"before-final record")
        check(all(result[k]==0 for k in ("new_model_calls","new_reverse_calls","new_neural_optimizer_updates","new_inputs")) and result["static_or_query_head_selected"] is False,"no neural replay or selection")
        histories=result["histories"];check(len(histories)==6 and len({h["identity"] for h in histories})==6,"six histories")
        token_count=0
        for h in histories:
            check(h==json.loads(members["science/data/"+h["identity"]+"_RESULT.json"]),"history original "+h["identity"])
            check(len(h["tokens"])==3 and [t["token"] for t in h["tokens"]]==h["candidate_tokens"],"three tokens "+h["identity"])
            check(h["witness_is_not_a_shared_head_or_deployed_policy"] is True,"relaxed witness "+h["identity"])
            ls=[];us=[]
            for t in h["tokens"]:
                token_count+=1
                check(t["iterations"]==32 and t["new_model_calls"]==0 and len(t["u"])==32 and all(0<=q(x)<=1 for x in t["u"]),"saved optimizer dimensions")
                l,u=iv(t["optimal_terminal_moment"]);ml,mu=iv(t["moment_at_u"])
                check(0<l<=u and u==mu and 0<=q(t["utility_gap_upper"])<Fraction(1,10**18),"saved moment and gap")
                ls.append(l);us.append(u)
            hl,hu=iv(h["free_terminal_optimal_moment"])
            check(hl==min(ls) and hu==min(us),"token envelope "+h["identity"])
            selected=min(h["tokens"],key=lambda t:(iv(t["optimal_terminal_moment"])[1],t["token"]))
            check(selected["token"]==h["best_saved_upper_bound_witness_token"],"witness token "+h["identity"])
        check(token_count==18 and result["work_counts"]["problem_calls"]==18 and result["work_counts"]["contraction_updates"]==576 and result["work_counts"]["retained_atom_terms"]==180,"actual work counts")
        for mode in ("static","query"):
            check(sum((q(h["weight"]) for h in histories if h["mode"]==mode),Fraction(0))==1,"context mass "+mode)
        journal_raw=members["science/data/journal.jsonl"];check(journal_raw.endswith(b"\n"),"complete journal newline")
        events=collections.Counter();iteration_before=collections.Counter();iteration_return=collections.Counter();nlines=0
        for n,line in enumerate(journal_raw.splitlines()):
            row=json.loads(line);check(row["sequence"]==n,"journal sequence "+str(n));recurse(row)
            events[row["event"]]+=1;nlines+=1
            if row["event"] in ("iteration_before","iteration_return"):
                f=row["fields"];key=(f["problem"],f["token"],f["iteration"])
                (iteration_before if row["event"]=="iteration_before" else iteration_return)[key]+=1
        check(iteration_before==iteration_return and len(iteration_before)==576 and set(iteration_before.values())=={1},"all 576 iteration pairs")
        check(events["token_result"]==18 and events["residual_before"]==18,"terminal records")
        admission=json.loads(members["science/ADMISSION.json"]);process=json.loads(members["science/PROCESS.json"]);execution=json.loads(members["EXECUTION.json"])
        check(process["status"]=="PASSED" and process["error"] is None and process["finalization_errors"]==[],"science terminal")
        check(execution["child_returncode"]==0 and execution["science_passed"] and execution["errors"]==[] and not execution["timed_out"] and execution["child_manifest"]==rec(sm),"outer terminal")
        expected={"address_space":[768<<20,768<<20],"core":[0,0],"cpu":[550,555],"file_size":[32<<20,32<<20],"open_files":[64,64]}
        check(admission["requested_limits"]==admission["actual_limits"]==expected and admission["affinity"]==[0] and set(admission["thread_variables"].values())=={"1"},"actual resources")
        check(admission["python_sha256"]=="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41","actual interpreter")
        s=iv(result["pooled"]["static"]["optimal_free_terminal_net_ce"]);t=iv(result["pooled"]["query"]["optimal_free_terminal_net_ce"]);base=q(result["fixed_baseline_ce_word"])
        check(s[0]>base and t[0]>base and s[0]>t[1],"fixed CE comparisons")
        price=Fraction.from_float(.0005);fee=18*price
        gain=(t[0]-s[1]+fee,t[1]-s[0]+fee)
        summary={"schema":"hepta.oracle-diagnostic-readback.v1","passed":True,"source_commit":SOURCE_COMMIT,"source_manifest":SOURCE_SHA,"executor_manifest":EXEC_SHA,"science_manifest":rec(sm),"original_archive":rec(raw),"original_result":rec(members["science/data/RESULT.json"]),"six_histories":6,"terminal_solves":18,"iterations":576,"journal":{"lines":nlines,"events":dict(events),"record":rec(journal_raw)},"actual_work_counts":result["work_counts"],"actual_admission":admission,"original_timing":{"science":result["elapsed_seconds"],"child":process["wall_seconds"],"outer_before_archive":execution["outer_elapsed_seconds"]},"comparisons":{"static_optimal_free_terminal_net_ce":result["pooled"]["static"]["optimal_free_terminal_net_ce"],"query_optimal_free_terminal_net_ce":result["pooled"]["query"]["optimal_free_terminal_net_ce"],"baseline":result["fixed_baseline_ce_word"],"additional_query_fee_exact_real":rational(fee),"intrinsic_query_minus_static_ce":interval(*gain),"query_below_static_net":True,"both_above_original_baseline":True},"scope":["Independent action per visible history is a relaxation of the bounded shared head.","Exact real law uses separately normalized saved F64 words; not an IEEE graph enclosure.","No NDU optimum, shared head attainability, deployment gain, or new data claim.","No oracle/model/exp/log recomputation in this reader. Cost differences use saved exact intervals only."],"checks":len(checks)}
        write(OUT/"READBACK.json",js(summary));write(OUT/"RESULT.original.json",members["science/data/RESULT.json"]);write(OUT/"SCIENCE_MANIFEST.original.json",sm)
        selected={n:b for n,b in members.items() if n.startswith(("science/","source_snapshot/","executor_snapshot/","qualified_original/"))}
        selected["READ_RETAINED_DIAGNOSTIC.py"]=own;selected["READBACK.json"]=js(summary)
        zm={"files":{n:rec(b) for n,b in sorted(selected.items())},"omitted":"Old private input ZIP and outer/operator control files remain unchanged at original path; their full bytes were verified in the original outer ZIP."}
        archive=OUT/"SCIENTIFIC_ORIGINALS.zip"
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for n,b in sorted(selected.items()):z.writestr(n,b)
            z.writestr("ARCHIVE_MANIFEST.json",js(zm))
        with archive.open("rb") as f:os.fsync(f.fileno())
        zraw=archive.read_bytes()
        with zipfile.ZipFile(io.BytesIO(zraw)) as z:check(z.testzip() is None and set(z.namelist())==set(selected)|{"ARCHIVE_MANIFEST.json"} and all(z.read(n)==b for n,b in selected.items()),"derived archive exact originals")
        handoff={"passed":True,"root":str(OUT),"readback":rec((OUT/"READBACK.json").read_bytes()),"scientific_archive":{**rec(zraw),"git_blob":blob(zraw),"payload_members":len(selected)},"files":{n:rec((OUT/n).read_bytes()) for n in ("READBACK.json","RESULT.original.json","SCIENCE_MANIFEST.original.json","READ_RETAINED_DIAGNOSTIC.py")},"new_science_executions":0}
        write(OUT/"HANDOFF.json",js(handoff));success=True
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()};write(OUT/"READBACK_FAILURE.json",js(failure))
    finally:
        write(OUT/"CHECKS.json",js(checks));write(OUT/"PROCESS.json",js({"success":success,"failure":failure,"wall_seconds":time.monotonic()-START,"new_science_executions":0}));signal.alarm(0)
    print(json.dumps({"success":success,"checks":len(checks),"failure":failure,"new_science_executions":0},sort_keys=True))
    return 0 if success else 1
if __name__=="__main__":sys.exit(main())
