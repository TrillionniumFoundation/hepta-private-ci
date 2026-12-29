"""Complete saved archive/graph reader. Does not import am_step or am_experiment."""
from pathlib import Path
from collections import Counter
import argparse,hashlib,json,os,resource,signal,stat,sys,time,traceback,zipfile
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import am_contract as C
import am_io as io
from am_admission import configure
from am_relations import Relations,saved_projection

EXTERNAL="__joint_gain_stencil_reference_v1__"
SCHEMA="ndu.active-mask.saved-readback.v1"

class Checks:
    def __init__(self,path,deadline):
        self.path=Path(path);self.deadline=deadline;self.count=0;self.bytes=0
        self.file=self.path.open("xb");io.sync_directory(self.path.parent)
    def guard(self):
        if time.monotonic()>=self.deadline:os._exit(124)
    def __call__(self,name,passed,detail):
        self.guard();self.count+=1
        raw=(json.dumps({"sequence":self.count,"name":name,"passed":bool(passed),"detail":detail},
             ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")
        self.bytes+=len(raw)
        if self.bytes>64<<20:raise ValueError("Bounded aggregate saved checks")
        self.file.write(raw);self.file.flush();os.fsync(self.file.fileno())
        if not passed:raise ValueError("Saved relation failed: "+name)
    def close(self):
        self.guard();self.file.flush();os.fsync(self.file.fileno());self.file.close();io.sync_directory(self.path.parent)

def full_pin(path,cap):
    path=Path(path)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd);h=hashlib.sha256();n=0
        if not stat.S_ISREG(before.st_mode) or not 0<=before.st_size<=cap:raise ValueError("Bounded regular complete archive")
        while True:
            chunk=os.read(fd,1<<20)
            if not chunk:break
            n+=len(chunk)
            if n>cap:raise ValueError("Whole archive cap")
            h.update(chunk)
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns) or n!=before.st_size:
            raise ValueError("Changed complete archive")
        return {"bytes":n,"sha256":h.hexdigest()}
    finally:os.close(fd)

def refs(value):
    seen=set();found={};todo=[value]
    while todo:
        v=todo.pop()
        if type(v) not in (dict,list,tuple) or id(v) in seen:continue
        seen.add(id(v))
        if type(v) is dict and EXTERNAL in v:
            if set(v)!={EXTERNAL,"instance"} or type(v["instance"]) is not int:raise ValueError("Exact stencil reference")
            if v["instance"] in found and found[v["instance"]]!=v[EXTERNAL]:raise ValueError("Conflicting reference")
            found[v["instance"]]=v[EXTERNAL]
        elif type(v) is dict:todo.extend(x for p in v.items() for x in p)
        else:todo.extend(v)
    return found

class ProjectionBudget:
    """Bound actual retained relation objects, including ndarray backing buffers.

    The identity set belongs only to objects that remain strongly referenced by
    objects/candidates. It never interns or coalesces original array instances.
    This is a measured memory admission, not a claim about Python allocator RSS.
    """
    def __init__(self):self.seen=set();self.bytes=0
    def add(self,value):
        import numpy as np
        todo=[value]
        while todo:
            v=todo.pop();token=id(v)
            if token in self.seen:continue
            self.seen.add(token);self.bytes+=sys.getsizeof(v)
            if len(self.seen)>C.READER_RETAINED_NODE_CAP or self.bytes>C.READER_RETAINED_HEAP_CAP:
                raise ValueError("Predeclared retained saved-projection heap envelope")
            if type(v) is dict:todo.extend(x for pair in v.items() for x in pair)
            elif type(v) in (tuple,list):todo.extend(v)
            elif type(v) is np.ndarray and v.base is not None:todo.append(v.base)
            elif type(v) is memoryview:todo.append(v.obj)

def readback(root,source_sha,binding,writer,check):
    source=io.source_inventory(root,source_sha,C.SOURCE_CAP);configure(root)
    import numpy as np
    import gain_dense as dense
    from hl_admission import normal
    from hl_io import unwrap_tool
    from hl_retention import RetainedView
    from mm4_typed import GraphView
    with open('/proc/self/status','rb') as f:vmraw=f.read(65537)
    if len(vmraw)>65536:raise ValueError("Bounded reader process metadata")
    writer.raw("READER_PRE_INPUT_STATUS.original.txt",vmraw)
    vm=[x.split(':',1)[1].split() for x in vmraw.decode('ascii').splitlines() if x.startswith('VmSize:')]
    check("reader_baseline_memory",len(vm)==1 and vm[0][1]=='kB' and int(vm[0][0])*1024<=C.BASELINE_VM_CAP,{})
    required={"schema","source_manifest_sha256","normal","output_root","run_binding","receipt","archive_report","archive"}
    check("binding_schema",type(binding) is dict and set(binding)==required
      and binding["schema"]=="ndu.active-mask.saved-input.v1" and binding["source_manifest_sha256"]==source_sha,{})
    def original(label,pin,cap):
        if type(pin) is not dict or set(pin)!={"path","bytes","sha256"} or not Path(pin["path"]).is_absolute():raise ValueError("Complete actual original "+label)
        raw=io.read_file(pin["path"],cap,pin);writer.raw(label+".original.json",raw);return raw
    n=binding["normal"]
    check("normal_fields",set(n)=={"job_id","request","start","status","logs","representation","start_representation"},{})
    request=json.loads(original("NORMAL_REQUEST",n["request"],C.META_CAP))
    start=json.loads(original("NORMAL_START",n["start"],C.META_CAP))
    if n["start_representation"]=="tool-envelope":start=unwrap_tool(start)
    elif n["start_representation"]!="flat-json":raise ValueError("Explicit START representation")
    proof=normal(original("NORMAL_STATUS",n["status"],C.META_CAP),
                 original("NORMAL_LOGS",n["logs"],C.META_CAP),n["job_id"],representation=n["representation"])
    job=start.get("job") if type(start) is dict else None
    check("start_status_same_job",type(job) is dict and job.get("id")==n["job_id"]
      and job.get("launch_state")=="launched" and job.get("launch_error") is None,{})
    out=Path(binding["output_root"]);rb=binding["run_binding"]
    rbind=json.loads(original("ROOT_RUN_BINDING",rb,C.META_CAP))
    expected=["-I","-B","-u",str(root/"source/run_once.py"),"--root",str(root),"--source-sha",source_sha,
      "--binding",rb["path"],"--binding-sha",rb["sha256"],"--output",str(out)]
    check("exact_science_request",request.get("host")=="rog" and request.get("executable")=="/usr/bin/python3.14"
      and request.get("idempotency_key")==C.KEY and request.get("args")==expected
      and request.get("cpu_quota_percent")==100 and request.get("memory_max_bytes")==C.ADDRESS_SPACE
      and request.get("timeout_seconds")==C.NORMAL_WALL and request.get("cwd")==C.ROOT
      and request.get("nice")==15 and request.get("env")=={"OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}
      and str(root)==C.SOURCE_ROOT and str(out)==C.OUTPUT_ROOT and rbind["output_root"]==str(out)
      and rbind["source_manifest_sha256"]==source_sha and rbind["resource_limits"]==C.resource_contract(),{})
    check("canonical_start_original_request",all(job.get(k)==request[k]
      for k in ("args","cwd","executable","host","idempotency_key"))
      and type(job.get("request_digest")) is str and len(job["request_digest"])==64,{"job":job["id"]})
    for name in ("stdout","stderr"):writer.raw("NORMAL_"+name+".original",proof["streams"][name]["raw"])
    check("complete_success_streams",json.loads(proof["streams"]["stdout"]["raw"])==
      {"schema":"ndu.active-mask.receipt.v1","passed":True,"receipt":str(out/"RECEIPT.json")}
      and proof["streams"]["stderr"]["raw"]==b"",{})
    receipt=json.loads(original("RECEIPT",binding["receipt"],C.RECEIPT_CAP))
    report=json.loads(original("ARCHIVE_REPORT",binding["archive_report"],C.ARCHIVE_REPORT_CAP))
    check("conjunctive_actual_close",receipt.get("passed") is True and receipt["error"] is None and not receipt["preservation_errors"]
      and receipt["source_manifest_sha256"]==source_sha and receipt["binding_sha256"]==rb["sha256"]
      and receipt["archive_report"]==binding["archive_report"] and report["passed"] is True
      and report["full_member_sha_and_eof_crc_checked"] is True
      and binding["receipt"]["path"]==str(out/"RECEIPT.json")
      and binding["archive_report"]["path"]==str(out/"ARCHIVE_REPORT.json"),{})
    arc=binding["archive"]
    check("whole_archive_pin",arc=={k:report[k] for k in ("path","bytes","sha256")}
      and arc["path"]==str(out/"ORIGINALS.zip") and full_pin(arc["path"],C.ARCHIVE_CAP)=={k:arc[k] for k in ("bytes","sha256")}
      and receipt["archive"]=={k:report[k] for k in ("path","bytes","sha256","member_count","passed","full_member_sha_and_eof_crc_checked")},{})
    actual=io.inventory(out/"run",file_cap=C.FILE_CAP,count_cap=C.MAX_FILES+64,total_cap=C.EVIDENCE_CAP+C.RUN_META_CAP)
    check("all_original_disk_members",actual==report["members"] and len(actual)==report["member_count"],{"members":len(actual)})
    with zipfile.ZipFile(arc["path"]) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        check("archive_namespace",names==list(actual) and len(set(names))==len(names)
          and all(not x.is_dir() and not (x.flag_bits&1) and io.relative(x.filename)==x.filename for x in infos),{})
        for name,pin in actual.items():
            check.guard();h=hashlib.sha256();size=0
            with z.open(name) as f:
                while True:
                    b=f.read(1<<20)
                    if not b:break
                    size+=len(b);h.update(b)
                    if size>C.FILE_CAP:raise ValueError("Archive member cap")
            if {"bytes":size,"sha256":h.hexdigest()}!=pin:raise ValueError("Full member CRC/SHA/EOF "+name)
    check("all_member_crc_sha_eof",True,{"members":len(actual),"total":sum(x["bytes"] for x in actual.values())})
    run=out/"run";idx=io.read_json(run/"evidence/INDEX.json",C.FILE_CAP)
    check("index_identity",idx["schema"]=="ndu.active-mask.lossless-stencil-and-dense-tuple.v1"
      and idx["run_identity"]==rb["sha256"] and not idx["failed"] and idx["complete_readback"]["passed"] is True,{})
    view=RetainedView(run/"evidence",idx["blobs"])
    check("unique_raw_accounting",sum(p["bytes"] for p in idx["blobs"].values())==idx["raw_unique_bytes"]<=C.RAW_CAP,{})
    for digest,pin in idx["blobs"].items():
        check.guard()
        if digest!=pin["sha256"]:raise ValueError("CAS key mismatch")
        view.raw(pin)
    for key,item in idx["dense_tuples"].items():
        check.guard();v=dense.load_item(key,item,view.raw);del v
    for key,item in idx["stencils"].items():
        g=dict(item["graph"]);g["parts"]=tuple(g["parts"]);gv=GraphView(g,view.load_part)
        try:gv.validate()
        finally:gv.close()
    check("all_dense_stencil_originals",True,{"blobs":len(idx["blobs"]),"dense":len(idx["dense_tuples"]),"stencils":len(idx["stencils"])})
    entries={};objects={};candidates={};labels=Counter();classes=Counter();budget=ProjectionBudget()
    cp={x["sequence"]:x for x in idx["comparisons"]}
    check("all_capture_comparisons",len(cp)==len(idx["entries"]),{})
    total={"nodes":0,"arrays":0,"array_bytes":0,"visits":0,"alias_refs":0}
    for pos,e in enumerate(idx["entries"],1):
        check.guard()
        if e["sequence"]!=pos or e["name"]!="%06d.json"%pos:raise ValueError("Contiguous logical sequence")
        record,gv=view.graph(e)
        try:
            validation=gv.validate();v=gv.materialize()
            if (len(record["dense_instances"])>C.GRAPH_DENSE_INSTANCE_CAP
                or sum(idx["dense_tuples"][r["key"]]["count"] for r in record["dense_instances"])>C.GRAPH_DENSE_WORD_CAP):
                raise ValueError("Exact declared per-graph dense expansion bound")
            v,dense_report=dense.expand_inert(v,idx["dense_tuples"],view.raw,record["dense_instances"])
            found=refs(v)
        finally:gv.close()
        wanted={x["instance"]:x["key"] for x in record["stencil_instances"]}
        proof=io.read_json(run/"evidence/comparisons"/("%06d.json"%pos),C.FILE_CAP,cp[pos]["pin"])
        check("complete_typed_capture",found==wanted and set(found)==set(range(len(found)))
          and all(k in idx["stencils"] for k in found.values()) and record["run_identity"]==rb["sha256"]
          and record["cross_boundary_aliases_rejected"] is True and proof["entry"]==e
          and proof["passed"] is True and proof["dense_tuple_original_words_compared_before_ACK"] is True
          and proof["dense_tuple_instances"]==len(record["dense_instances"]),
          {"sequence":pos,"label":e["label"],"nodes":validation["nodes"],"alias_refs":validation["alias_refs"]})
        reuse=record["reused_candidate_entry"]
        if reuse is not None:
            check("candidate_cas_reuse",type(reuse) is int and 1<=reuse<pos and entries[reuse]["graph"]==record["graph"],{"sequence":pos,"source":reuse})
        entries[pos]=dict(e,graph=record["graph"]);labels[e["label"]]+=1
        for k in total:total[k]+=validation[k]
        classes.update(validation["class_counts"])
        if e["label"] in {"active.candidate.%d.return"%m for m in range(4)}:
            m=v["modality"]
            selected=np.asarray([v["text_tape"]["text_output"][j,c] for j in v["positions"] for c in range(33,127)],dtype="<f8") if m==0 else v["new_raw"]
            candidates[pos]={"identity":v["identity"],"mode":m,"owner_identity":v["owner"]["identity"],
              "cache_identity":v["source_composed_identity"],"selected_raw":selected}
            budget.add(candidates[pos])
        elif (e["label"] in {"ACTIVE.COMPLETE_RESULT","active.case.inputs","active.case.return",
              "active.forward.return","active.probe.request","active.probe.return","active.reverse.request",
              "active.reverse.return","active.fd.request","active.fd.return","active.fd.comparison",
              "active.inactive_owner.comparison","active.paid_parent_fee","active.inputs.ledger",
              "active.checkpoint.ledger","active.warmup.ledger","active.directional.return"}
              or e["label"].startswith(("active.reverse.split.","active.candidate_pb.",
                   "active.shared_readout_pb.","active.exp.","active.expm1."))
              or e["label"] in {"active.candidate.%d.request"%m for m in range(4)}):
            objects[pos]=saved_projection(e["label"],v);budget.add(objects[pos])
        # Retain physical endpoint return only for aggregate named inventory;
        # its complete graph was already read. Nothing calls composed.forward.
        del v
    result=Relations(entries,objects,candidates,cp,check).relation()
    check("successful_capture_envelope",result["logical_capture_count"]==len(entries)<=C.SUCCESS_CAPTURE_BOUND,{"entries":len(entries)})
    check("same_public_result",json.loads(io.json_bytes(result))==io.read_json(run/"RESULT.json",C.RUN_META_CAP),{})
    process=io.read_json(run/"PROCESS.json",C.RUN_META_CAP)
    admission=io.read_json(run/"ADMISSION.json",C.RUN_META_CAP)
    check("process_source_and_limits",process["passed"] is True and process["error"] is None and not process["preservation_errors"]
      and process["source_manifest_sha256"]==source_sha and process["binding_sha256"]==rb["sha256"]
      and admission["root_binding"]==rbind and admission["run_identity"]==rb["sha256"] and admission["source"]==source
      and io.read_json(run/"SOURCE_BEFORE.json",C.RUN_META_CAP)==source
      and io.read_json(run/"SOURCE_AFTER.json",C.RUN_META_CAP)==source
      and receipt["wall_seconds"]<=C.TOTAL_WALL and receipt["closing_seconds"]<=C.CLOSE_WALL
      and len(entries)<=C.MAX_ENTRIES,{"entries":len(entries)})
    summary={"schema":SCHEMA,"passed":True,"source_manifest_sha256":source_sha,"normal_job":n["job_id"],
      "archive":arc,"members":len(actual),"typed_totals":total,"class_counts":dict(classes),
      "logical_entries":len(entries),"labels":dict(labels),"matrix":result["matrix"],
      "relation_projection_heap_bytes":budget.bytes,"relation_projection_nodes":len(budget.seen),
      "original_graphs_all_verified_before_relation_only_projection":True,
      "new_scientific_or_numerical_calls":0,"actual_quality_claim":False,
      "scope":"complete saved words/aliases/causal joins and recorded empirical checks, not derivative replay"}
    writer.json("READBACK_FULL_RETURN.json",summary)
    writer.json("ACTUAL_QUALIFICATION_RESULT.original_projection.json",result)
    return summary

def main():
    p=argparse.ArgumentParser()
    for name in ("root","source-sha","binding","binding-sha","output"):p.add_argument("--"+name,required=True)
    a=p.parse_args();entry=time.monotonic();deadline=entry+C.READER_WALL
    def stop(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,C.READER_WALL)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,C.READER_CPU)
    resource.setrlimit(resource.RLIMIT_AS,(C.ADDRESS_SPACE,C.ADDRESS_SPACE))
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):os.environ[name]="1"
    out=io.directory(a.output,exclusive=True)
    writer=io.Writer(out,file_cap=64<<20,count_cap=32,total_cap=C.READER_OUTPUT_CAP)
    checks=Checks(out/"CHECKS.original.jsonl",deadline);result=None;error=None
    try:
        raw=io.read_file(a.binding,C.META_CAP)
        if io.sha(raw)!=io.digest(a.binding_sha):raise ValueError("Actual reader binding")
        writer.raw("READER_BINDING.original.json",raw)
        result=readback(Path(a.root).resolve(strict=True),a.source_sha,json.loads(raw),writer,checks)
    except BaseException as exc:error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    checks.close();writer.adopt("CHECKS.original.jsonl");checks.guard()
    summary={"schema":SCHEMA,"passed":error is None and result is not None,"error":error,"checks":checks.count,
      "wall_seconds":time.monotonic()-entry,"scientific_calls":0,"automatic_retry":False}
    writer.json("RESULT.json",summary);checks.guard()
    # Archive and terminal use the same absolute deadline; no grace timer.
    report=io.make_archive(out,out.parent/(out.name+".original.zip"),file_cap=64<<20,count_cap=40,
      total_cap=C.READER_OUTPUT_CAP,archive_cap=144<<20)
    checks.guard()
    receipt=dict(summary,archive=report)
    io.write_file(out.parent/(out.name+".RECEIPT.json"),io.json_bytes(receipt),2<<20)
    checks.guard();print(json.dumps(summary,sort_keys=True),flush=True);checks.guard()
    os._exit(0 if summary["passed"] else 1)
if __name__=="__main__":main()

