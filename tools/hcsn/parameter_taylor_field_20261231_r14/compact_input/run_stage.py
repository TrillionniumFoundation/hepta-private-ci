"""One saved-data stage under taskset and GNU timeout 25s; no child process."""
import time
START=time.monotonic()
import signal
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,max(.001,25-(time.monotonic()-START)))
import resource
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
resource.setrlimit(resource.RLIMIT_CPU,(23,24))
resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024**2,2*1024**2))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
from pathlib import Path
import argparse,hashlib,json,os,runpy,sys,traceback,uuid
REQUEST="hcsn-r14-compact-input-20261231-v1"
PINS={"extract":(14216,"de7d0e94ec97d6640a4f3e76d546a1f253d6fa9d36fc3b83783431776daafe7e"),
"verify":(20619,"9f627488203d93516077cdc2eba1c66b49c2a53f87cc5906828efb0987f42070"),
"field":(6858811,"46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"),
"proof":(2097,"9106aca4ab2041c538692e0e28c1a6ecdf6fc76a510825a01f3acf08dbcedbec")}
ROOTS=("/workspace/scratch/3c210f35677b","/home/qian-qi/work/hcsn-audit-3c210f35677b")
def need(value,message):
    if not value: raise ValueError(message)
def identity(path):
    h=hashlib.sha256();size=0
    with path.open("rb") as stream:
        while True:
            block=stream.read(65536)
            if not block: break
            size+=len(block);h.update(block)
    return size,h.hexdigest()
def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,"Duplicate JSON key");out[k]=v
        return out
    def bad(x): raise ValueError("Nonfinite JSON: "+x)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def filesystem(path):
    rows=[]
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        left,right=line.split(" - ",1);mount=left.split()[4]
        for a,b in ((r"\040"," "),(r"\011","\t"),(r"\012","\n"),(r"\134","\\")):
            mount=mount.replace(a,b)
        root=Path(mount)
        if path==root or root in path.parents:
            rows.append((len(root.parts),mount,right.split()[0]))
    need(rows,"Missing filesystem identity")
    depth=max(x[0] for x in rows);best=[x for x in rows if x[0]==depth]
    need(len(best)==1 and best[0][2] not in ("tmpfs","ramfs"),"Unique non-RAM filesystem required")
    return {"mount":best[0][1],"type":best[0][2]}

class Run:
    def __init__(self,args):
        self.args=args;self.inputs=[];self.created=False
        root=Path(args.persistent_root).resolve()
        need(str(root) in ROOTS,"Allowed persistent root")
        self.output=Path(args.output).resolve()
        need(root in self.output.parents and self.output.name=="stage_"+args.phase,
             "Owned phase directory")
        need(self.output.parent.name==REQUEST and self.output.parent.is_dir()
             and not self.output.exists(),"Fresh phase directory; otherwise recover original")
        need(sorted(os.sched_getaffinity(0))==[args.cpu],"Launcher affinity")
        fs=filesystem(self.output.parent);stat=os.statvfs(self.output.parent)
        free=stat.f_bavail*stat.f_frsize
        need(free>=4*1024**2,"Four MiB free after input preparation")
        self.output.mkdir();self.created=True
        self.source=Path(__file__).resolve()
        self.source_sha=identity(self.source)[1]
        need(self.source_sha==args.source_sha256,"Wrapper source identity")
        self.result=dict(schema="hepta.hcsn.r14.compact-stage-envelope.v1",request_id=REQUEST,
            phase=args.phase,execution_id=str(uuid.uuid4()),provider=args.provider,status="started",
            accepted=False,checks={},inputs={},failures=[],stage={"attempted":False},
            source_sha256_before=self.source_sha,counts={"identity_attempts":0,
            "identities_completed":0,"stage_attempts":0,"stage_returns":0,"postflight_attempts":0,
            "postflights_completed":0},new_ODE_solves=0,new_financial_calls=0,
            new_parameter_fields=0,runtime_adopted=False)
        self.result["resources"]={"affinity":sorted(os.sched_getaffinity(0)),
            "AS":list(resource.getrlimit(resource.RLIMIT_AS)),"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),"CORE":list(resource.getrlimit(resource.RLIMIT_CORE)),
            "alarm_seconds":25,"alarm_is_default_and_unblocked":True,"alarm_never_extended":True,
            "external_GNU_timeout_required_seconds":25,"stage_inner_seconds":20,
            "one_python_process":True,"descendants_started":0,"filesystem":fs,
            "free_bytes_before_output":free,"platform_aggregate_memory_claim":False}
        self.save()

    def save(self):
        raw=(json.dumps(self.result,indent=2,allow_nan=False)+"\n").encode()
        need(len(raw)<=256*1024,"Envelope byte limit")
        pending=self.output/"ENVELOPE.pending"
        with pending.open("xb") as out:
            out.write(raw);out.flush();os.fsync(out.fileno())
        os.replace(pending,self.output/"ENVELOPE.json")

    def bind(self,label,path,pin):
        self.result["counts"]["identity_attempts"]+=1
        self.result["current_identity"]={"label":label,"status":"started"};self.save()
        path=Path(path).resolve();need(path.is_file(),"Regular fixed input")
        need(identity(path)==pin,"Input identity: "+label)
        self.inputs.append((path,pin))
        self.result["inputs"][label]={"path":str(path),"bytes":pin[0],"sha256":pin[1]}
        self.result["counts"]["identities_completed"]+=1
        self.result["current_identity"]["status"]="completed";self.save()
        return path

    def run(self):
        a=self.args
        target=self.bind("target",a.target,PINS[a.phase])
        field=self.bind("field",a.field,PINS["field"])
        proof=self.bind("proof",a.proof,PINS["proof"])
        if a.phase=="extract":
            data_output=self.output/"extraction"
            receipt=data_output/"EXTRACTION_RESULT.json"
            argv=["--field",str(field),"--proof",str(proof),"--output",str(data_output),
                  "--source-sha256",PINS["extract"][1]]
            expected_checks=7;expected_inputs=3
        else:
            need(a.extraction_result and a.extraction_result_sha256 and a.compact,
                 "Actual extraction inputs required")
            old=Path(a.extraction_result).resolve()
            size=old.stat().st_size;need(0<size<=256*1024,"Receipt byte bound")
            old=self.bind("extraction_result",old,(size,a.extraction_result_sha256))
            original=parse(old.read_bytes())
            need(original["accepted"] is True and original["status"]=="completed"
                 and original["qualified_for_science"] is False,"Accepted extraction required")
            candidate=self.bind("compact",a.compact,(original["candidate_bytes"],original["candidate_sha256"]))
            need(0<original["candidate_bytes"]<=2*1024**2,"Ordinary table byte bound")
            receipt=self.output/"VERIFICATION_RESULT.json"
            argv=["--field",str(field),"--proof",str(proof),"--compact",str(candidate),
                  "--extraction-result",str(old),"--extraction-result-sha256",a.extraction_result_sha256,
                  "--output",str(receipt),"--source-sha256",PINS["verify"][1]]
            expected_checks=6;expected_inputs=5
        self.result["expected_input_count"]=expected_inputs
        self.result["checks"]["all_inputs_bound"]=len(self.inputs)==expected_inputs
        self.result["stage"]={"attempted":True,"status":"started","argv":argv,
                              "receipt":str(receipt),"started_seconds":time.monotonic()-START}
        self.result["counts"]["stage_attempts"]+=1;self.save()
        sys.argv=[str(target)]+argv
        try:
            runpy.run_path(str(target),run_name="__main__");code=0
        except SystemExit as error:
            code=error.code if isinstance(error.code,int) else (0 if error.code is None else 2)
        except BaseException as error:
            code=2
            self.result["stage"]["exception"]={"type":type(error).__name__,
                "message":str(error),"traceback":traceback.format_exc()}
        self.result["counts"]["stage_returns"]+=1
        self.result["stage"].update(status="returned",return_code=code,
                                   returned_seconds=time.monotonic()-START)
        self.save()
        with receipt.open("rb") as stream: raw=stream.read(256*1024+1)
        need(len(raw)<=256*1024,"Target receipt byte limit")
        result=parse(raw)
        self.result["stage"]["receipt_identity"]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        self.result["stage"]["execution_id"]=result.get("execution_id")
        self.result["stage"]["checks"]=result.get("checks")
        self.result["checks"]["stage_gates"]=(code==0 and result.get("accepted") is True
            and result.get("status")=="completed" and len(result.get("checks",{}))==expected_checks
            and all(v is True for v in result["checks"].values()))
        self.save();need(self.result["checks"]["stage_gates"],"Target gates failed")
        if a.phase=="extract":
            candidate=self.output/"extraction"/"COMPACT_FIELD.json"
            pin=identity(candidate)
            self.result["candidate"]={"path":str(candidate),"bytes":pin[0],"sha256":pin[1]}
            self.result["checks"]["output_identity"]=(pin==(result["candidate_bytes"],result["candidate_sha256"])
                and pin[0]<=2*1024**2 and result["qualified_for_science"] is False)
        else:
            pin=identity(candidate)
            self.result["candidate"]={"path":str(candidate),"bytes":pin[0],"sha256":pin[1]}
            self.result["checks"]["output_identity"]=(result["qualified_for_science"] is True
                and pin==(result["compact_identity"]["bytes"],result["compact_identity"]["sha256"]))
        need(self.result["checks"]["output_identity"],"Target output binding")
        self.result["status"]="completed"

    def finish(self):
        try:
            for path,pin in self.inputs:
                self.result["counts"]["postflight_attempts"]+=1
                self.result["current_postflight"]={"path":str(path),"status":"started"};self.save()
                need(identity(path)==pin,"Bound input changed")
                self.result["counts"]["postflights_completed"]+=1
                self.result["current_postflight"]["status"]="completed"
            self.result["source_sha256_after"]=identity(self.source)[1]
            self.result["checks"]["source_inputs_preserved"]=(
                self.result["source_sha256_after"]==self.source_sha==self.args.source_sha256)
        except BaseException as error:
            self.result["checks"]["source_inputs_preserved"]=False
            self.result["failures"].append({"phase":"postflight","type":type(error).__name__,"message":str(error)})
        elapsed=time.monotonic()-START;usage=resource.getrusage(resource.RUSAGE_SELF)
        self.result["elapsed_before_final_write"]=elapsed
        self.result["rusage"]={"user_seconds":usage.ru_utime,"system_seconds":usage.ru_stime,
                              "maximum_rss_bytes":usage.ru_maxrss*1024}
        n=self.result.get("expected_input_count")
        self.result["checks"]["complete_cost_and_outer_gate"]=(elapsed<25 and
            self.result["counts"]=={"identity_attempts":n,"identities_completed":n,
                "stage_attempts":1,"stage_returns":1,"postflight_attempts":n,"postflights_completed":n})
        self.result["accepted"]=(self.result["status"]=="completed" and not self.result["failures"]
            and len(self.result["checks"])==5 and all(v is True for v in self.result["checks"].values()))
        if not self.result["accepted"]: self.result["status"]="failed"
        self.save()
        return 0 if self.result["accepted"] else 2

def main():
    sys.set_int_max_str_digits(200000)
    parser=argparse.ArgumentParser()
    for name in ("target","field","proof","output","persistent-root","provider","source-sha256"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--phase",choices=("extract","verify"),required=True)
    parser.add_argument("--cpu",type=int,required=True)
    for name in ("compact","extraction-result","extraction-result-sha256"):
        parser.add_argument("--"+name)
    args=parser.parse_args()
    job=Run.__new__(Run)
    try:
        job.__init__(args)
    except BaseException as error:
        failure={"schema":"hepta.hcsn.r14.compact-wrapper-construction-failure.v1",
                 "request_id":REQUEST,"phase":args.phase,"accepted":False,"target_invocations":0,
                 "type":type(error).__name__,"message":str(error),
                 "traceback":traceback.format_exc(),"seconds":time.monotonic()-START}
        raw=(json.dumps(failure,indent=2,allow_nan=False)+"\n").encode()
        if getattr(job,"created",False):
            try:
                with (job.output/"CONSTRUCTION_FAILURE.json").open("xb") as out:
                    out.write(raw);out.flush();os.fsync(out.fileno())
            except BaseException as save_error:
                failure["failure_record_write_error"]=str(save_error)
        print(json.dumps(failure,allow_nan=False),flush=True)
        return 2
    try:
        job.run()
    except BaseException as error:
        job.result["status"]="failed"
        job.result["failures"].append({"phase":"run","type":type(error).__name__,
            "message":str(error),"traceback":traceback.format_exc()})
        job.save()
    return job.finish()

if __name__=="__main__":
    raise SystemExit(main())
