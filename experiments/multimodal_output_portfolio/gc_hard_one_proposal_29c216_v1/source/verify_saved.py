"""One complete saved-only normal/archive/typed/causal read; no candidate imports."""
from pathlib import Path
import argparse,hashlib,json,os,resource,signal,stat,sys,time,traceback,zipfile
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gh_contract as R
import gh_io as io
import gh_bootstrap


EXTERNAL="__joint_gain_stencil_reference_v1__"
SCHEMA="ndu.gc-hard.saved-readback.v1"
class Checks:
    def __init__(self,path,deadline):
        self.deadline=deadline;self.count=0;self.bytes=0
        self.path=Path(path);self.file=self.path.open("xb");io.sync_directory(self.path.parent)
    def guard(self):
        if time.monotonic()>=self.deadline:os._exit(124)
    def __call__(self,name,passed,detail):
        self.guard();self.count+=1
        raw=(json.dumps({"sequence":self.count,"name":name,"passed":bool(passed),"detail":detail},
            sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")
        self.bytes+=len(raw)
        if self.bytes>64<<20:raise ValueError("Complete checks byte cap")
        self.file.write(raw);self.file.flush();os.fsync(self.file.fileno())
        if not passed:raise ValueError("Saved-only check failed: "+name)
    def close(self):
        self.guard();self.file.flush();os.fsync(self.file.fileno());self.file.close()
        io.sync_directory(self.path.parent)

def full_pin(path,cap):
    fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd);h=hashlib.sha256();size=0
        if not stat.S_ISREG(before.st_mode) or not 0<=before.st_size<=cap:raise ValueError("Bounded regular archive")
        while True:
            raw=os.read(fd,1<<20)
            if not raw:break
            size+=len(raw)
            if size>cap:raise ValueError("Whole archive cap")
            h.update(raw)
        after=os.fstat(fd)
        if size!=before.st_size or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(
            after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError("Archive changed while read")
        return {"bytes":size,"sha256":h.hexdigest()}
    finally:os.close(fd)

def refs(value):
    seen=set();todo=[value];found={}
    while todo:
        v=todo.pop()
        if type(v) not in (dict,list,tuple) or id(v) in seen:continue
        seen.add(id(v))
        if type(v) is dict and EXTERNAL in v:
            if set(v)!={EXTERNAL,"instance"} or type(v["instance"]) is not int:raise ValueError("Stencil reference")
            if v["instance"] in found and found[v["instance"]]!=v[EXTERNAL]:raise ValueError("Conflicting stencil instance")
            found[v["instance"]]=v[EXTERNAL]
        elif type(v) is dict:todo.extend(x for pair in v.items() for x in pair)
        else:todo.extend(v)
    return found

def readback(root,source_sha,binding,writer,check):
    source=io.source_inventory(root,source_sha,R.SOURCE_CAP);gh_bootstrap.configure(root,source_sha)
    from gh_saved_relations import Relations
    import gain_dense as dense
    from hl_admission import normal
    from hl_io import unwrap_tool
    from hl_retention import RetainedView
    from mm4_typed import GraphView
    with open("/proc/self/status","rb") as f:vmraw=f.read(65537)
    if len(vmraw)>65536:raise ValueError("Finite full process status")
    writer.raw("PRE_INPUT_STATUS.original.txt",vmraw)
    vm=[x.split(":",1)[1].split() for x in vmraw.decode("ascii").splitlines() if x.startswith("VmSize:")]
    check("baseline_virtual_memory",len(vm)==1 and vm[0][1]=="kB" and int(vm[0][0])*1024<=R.BASELINE_VM_CAP,{})
    required={"schema","source_manifest_sha256","normal","output_root","run_binding","receipt","archive_report","archive"}
    check("reader_binding",type(binding) is dict and set(binding)==required
        and binding["schema"]=="ndu.gc-hard.saved-input.v1" and binding["source_manifest_sha256"]==source_sha,{})
    def original(name,pin,cap):
        if type(pin) is not dict or set(pin)!={"path","bytes","sha256"} or not Path(pin["path"]).is_absolute():
            raise ValueError("Actual full original pin "+name)
        raw=io.read_file(pin["path"],cap,pin);writer.raw(name+".original.json",raw);return raw
    n=binding["normal"]
    check("normal_input_shape",set(n)=={"job_id","request","start","status","logs","representation","start_representation"},{})
    request=json.loads(original("NORMAL_REQUEST",n["request"],R.META_CAP))
    start=json.loads(original("NORMAL_START",n["start"],R.META_CAP))
    if n["start_representation"]=="tool-envelope":start=unwrap_tool(start)
    elif n["start_representation"]!="flat-json":raise ValueError("Explicit original START representation")
    proof=normal(original("NORMAL_STATUS",n["status"],R.META_CAP),
                 original("NORMAL_LOGS",n["logs"],R.META_CAP),n["job_id"],representation=n["representation"])
    job=start.get("job") if type(start) is dict else None
    check("canonical_actual_start",type(job) is dict and job.get("id")==n["job_id"]
        and job.get("launch_state")=="launched" and job.get("launch_error") is None,{})
    rb=binding["run_binding"];rbind=json.loads(original("RUN_BINDING",rb,R.META_CAP))
    out=Path(binding["output_root"])
    args=["-I","-B","-u",str(root/"source/run_once.py"),"--root",str(root),"--source-sha",source_sha,
          "--binding",rb["path"],"--binding-sha",rb["sha256"],"--output",str(out)]
    check("exact_original_science_request",request.get("host")=="rog"
        and request.get("executable")=="/usr/bin/python3.14" and request.get("args")==args
        and request.get("idempotency_key")==R.KEY and request.get("cpu_quota_percent")==100
        and request.get("memory_max_bytes")==R.ADDRESS_SPACE and request.get("timeout_seconds")==R.NORMAL_WALL
        and request.get("cwd")==R.ROOT and request.get("nice")==15
        and request.get("env")=={"OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}
        and str(root)==R.SOURCE_ROOT and str(out)==R.OUTPUT_ROOT
        and rbind["output_root"]==str(out) and rbind["source_manifest_sha256"]==source_sha
        and rbind["resources"]==R.resources(),{})
    check("start_original_request_identity",all(job.get(k)==request[k]
        for k in ("host","executable","args","cwd","idempotency_key"))
        and type(job.get("request_digest")) is str and len(job["request_digest"])==64,{})
    for name in ("stdout","stderr"):
        check("bounded_complete_normal_stream",len(proof["streams"][name]["raw"])<=R.LOG_CAP,{"stream":name})
        writer.raw("NORMAL_"+name+".original",proof["streams"][name]["raw"])
    check("complete_stdout_receipt",json.loads(proof["streams"]["stdout"]["raw"])==
        {"schema":"ndu.gc-hard.receipt.v1","passed":True,"receipt":str(out/"RECEIPT.json")},
        {"stderr_original_bytes":len(proof["streams"]["stderr"]["raw"]),"stderr_is_not_discarded":True})
    receipt=json.loads(original("RECEIPT",binding["receipt"],R.RECEIPT_CAP))
    report=json.loads(original("ARCHIVE_REPORT",binding["archive_report"],R.ARCHIVE_REPORT_CAP))
    check("conjunctive_science_close",receipt.get("passed") is True and receipt["error"] is None
        and not receipt["preservation_errors"] and receipt["source_manifest_sha256"]==source_sha
        and receipt["binding_sha256"]==rb["sha256"] and receipt["archive_report"]==binding["archive_report"]
        and report["passed"] is True and report["full_member_sha_and_eof_crc_checked"] is True
        and binding["receipt"]["path"]==str(out/"RECEIPT.json")
        and binding["archive_report"]["path"]==str(out/"ARCHIVE_REPORT.json"),{})
    arc=binding["archive"]
    check("whole_original_archive",arc=={k:report[k] for k in ("path","bytes","sha256")}
        and arc["path"]==str(out/"ORIGINALS.zip")
        and full_pin(arc["path"],R.ARCHIVE_CAP)=={k:arc[k] for k in ("bytes","sha256")}
        and receipt["archive"]=={k:report[k] for k in ("path","bytes","sha256","member_count","passed","full_member_sha_and_eof_crc_checked")},{})
    actual=io.inventory(out/"run",file_cap=R.FILE_CAP,count_cap=R.MAX_FILES+768,total_cap=R.EVIDENCE_CAP+R.RUN_META_CAP)
    check("full_disk_archive_inventory",actual==report["members"] and len(actual)==report["member_count"],{"members":len(actual)})
    with zipfile.ZipFile(arc["path"]) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        check("exact_archive_namespace",names==list(actual) and len(names)==len(set(names))
            and all(not i.is_dir() and not i.flag_bits&1 and io.relative(i.filename)==i.filename for i in infos),{})
        for name,pin in actual.items():
            check.guard();h=hashlib.sha256();size=0
            with z.open(name) as f:
                while True:
                    raw=f.read(1<<20)
                    if not raw:break
                    size+=len(raw);h.update(raw)
                    if size>R.FILE_CAP:raise ValueError("Archive member bound")
            if {"bytes":size,"sha256":h.hexdigest()}!=pin:raise ValueError("Complete archive member "+name)
    check("all_member_sha_crc_eof",True,{"members":len(actual)})
    run=out/"run";idx=io.read_json(run/"evidence/INDEX.json",R.FILE_CAP)
    check("complete_index",idx["schema"]=="ndu.active-mask.lossless-stencil-and-dense-tuple.v1"
        and idx["run_identity"]==rb["sha256"] and not idx["failed"] and idx["complete_readback"]["passed"] is True
        and len(idx["entries"])<=R.MAX_ENTRIES,{})
    view=RetainedView(run/"evidence",idx["blobs"])
    check("all_unique_original_bytes",sum(p["bytes"] for p in idx["blobs"].values())==idx["raw_unique_bytes"]<=R.RAW_CAP,{})
    for digest,pin in idx["blobs"].items():
        check.guard()
        if digest!=pin["sha256"]:raise ValueError("CAS key")
        view.raw(pin)
    for key,item in idx["dense_tuples"].items():
        check.guard();v=dense.load_item(key,item,view.raw);del v
    for item in idx["stencils"].values():
        check.guard();g=dict(item["graph"]);g["parts"]=tuple(g["parts"]);gv=GraphView(g,view.load_part)
        try:gv.validate()
        finally:gv.close()
    cp={x["sequence"]:x for x in idx["comparisons"]};relations=Relations(check);entries={}
    check("full_original_compare_inventory",len(cp)==len(idx["entries"]),{})
    totals={"nodes":0,"arrays":0,"array_bytes":0,"visits":0,"alias_refs":0}
    for pos,e in enumerate(idx["entries"],1):
        check.guard()
        if e["sequence"]!=pos or e["name"]!="%06d.json"%pos:raise ValueError("Contiguous full entry sequence")
        record,gv=view.graph(e)
        try:
            typed=gv.validate();v=gv.materialize()
            if len(record["dense_instances"])>R.GRAPH_DENSE_INSTANCE_CAP or sum(
                idx["dense_tuples"][r["key"]]["count"] for r in record["dense_instances"])>R.GRAPH_DENSE_WORD_CAP:
                raise ValueError("Original declared dense expansion bound")
            v,dense_return=dense.expand_inert(v,idx["dense_tuples"],view.raw,record["dense_instances"])
            found=refs(v)
            expected={x["instance"]:x["key"] for x in record["stencil_instances"]}
            comparison=io.read_json(run/"evidence/comparisons"/("%06d.json"%pos),R.FILE_CAP,cp[pos]["pin"])
            check("full_typed_original_capture",found==expected and set(found)==set(range(len(found)))
                and all(k in idx["stencils"] for k in found.values()) and record["run_identity"]==rb["sha256"]
                and record["cross_boundary_aliases_rejected"] is True and comparison["entry"]==e
                and comparison["passed"] is True and comparison["dense_tuple_original_words_compared_before_ACK"] is True
                and comparison["dense_tuple_instances"]==len(record["dense_instances"]),
                {"sequence":pos,"label":e["label"],"nodes":typed["nodes"]})
            reused=record["reused_candidate_entry"]
            if reused is not None:
                check("exact_candidate_CAS_reuse",type(reused) is int and 1<=reused<pos
                    and entries[reused]==record["graph"],{"sequence":pos,"origin":reused})
            entries[pos]=record["graph"]
            relations.ingest(e,v)
            for k in totals:totals[k]+=typed[k]
        finally:gv.close()
        del v
    result=io.read_json(run/"RESULT.json",R.RUN_META_CAP)
    semantic=relations.finish(result)
    capsules=relations.check_capsules(run,result)
    process=io.read_json(run/"PROCESS.json",R.RUN_META_CAP);admission=io.read_json(run/"ADMISSION.json",R.RUN_META_CAP)
    check("process_originals_and_source",process["passed_before_archive"] is True and process["error"] is None
        and not process["preservation_errors"] and process["source_manifest_sha256"]==source_sha
        and process["binding_sha256"]==rb["sha256"] and process["native_complete"] is True
        and process["native_commands"]==[34] and process["native_contexts"]==[24]
        and process["work_deadline_expired"] is False and process["caps"]==R.resources()
        and admission["binding"]==rbind and admission["run_identity"]==rb["sha256"]
        and io.read_json(run/"SOURCE_BEFORE.json",R.RUN_META_CAP)==source
        and io.read_json(run/"SOURCE_AFTER.json",R.RUN_META_CAP)==source
        and receipt["wall_seconds"]<=R.TOTAL_WALL and receipt["closing_seconds"]<=R.CLOSE_WALL,{})
    summary={"schema":SCHEMA,"passed":True,"source_manifest_sha256":source_sha,"normal_job":n["job_id"],
        "archive":arc,"archive_members":len(actual),"logical_captures":len(entries),"typed_totals":totals,
        "causal_join":semantic,"capsule_join":capsules,"model_codec_native_or_gradient_calls":0,
        "scope":"all originals/aliases plus declared actual graph joins; no mathematical derivative replay"}
    writer.json("FULL_READBACK_RETURN.json",summary)
    writer.json("SCIENTIFIC_RESULT.original_projection.json",result)
    return summary

def main():
    entry=time.monotonic();deadline=entry+R.READBACK_WALL
    def stop(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.000001,deadline-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(3300,3500))
    resource.setrlimit(resource.RLIMIT_AS,(R.READBACK_AS,R.READBACK_AS))
    for n in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):os.environ[n]="1"
    p=argparse.ArgumentParser()
    for name in ("root","source-sha","binding","binding-sha","output"):p.add_argument("--"+name,required=True)
    a=p.parse_args();out=io.directory(a.output,exclusive=True)
    writer=io.Writer(out,file_cap=R.ARCHIVE_REPORT_CAP,count_cap=32,total_cap=256<<20)
    checks=Checks(out/"CHECKS.original.jsonl",deadline);result=error=None
    try:
        raw=io.read_file(a.binding,R.META_CAP)
        if io.sha(raw)!=io.digest(a.binding_sha):raise ValueError("Full reader binding identity")
        writer.raw("READER_BINDING.original.json",raw)
        result=readback(Path(a.root).resolve(strict=True),a.source_sha,json.loads(raw),writer,checks)
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    checks.close();writer.adopt("CHECKS.original.jsonl");checks.guard()
    summary={"schema":SCHEMA,"passed":error is None and result is not None,"error":error,
        "checks":checks.count,"wall_seconds":time.monotonic()-entry,"scientific_reexecution":0,"automatic_retry":False}
    writer.json("RESULT.json",summary);checks.guard()
    report=io.make_archive(out,out.parent/(out.name+".original.zip"),file_cap=R.ARCHIVE_REPORT_CAP,count_cap=40,
        total_cap=256<<20,archive_cap=272<<20)
    checks.guard();receipt=dict(summary,archive=report)
    io.write_file(out.parent/(out.name+".RECEIPT.json"),io.json_bytes(receipt),R.RECEIPT_CAP)
    checks.guard();print(json.dumps(summary,sort_keys=True),flush=True);checks.guard()
    os._exit(0 if summary["passed"] else 1)
if __name__=="__main__":main()

