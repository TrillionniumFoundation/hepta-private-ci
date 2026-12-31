"""Materialize the frozen R15F package, then call its builder exactly once."""
import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,35)
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(25,30))
resource.setrlimit(resource.RLIMIT_FSIZE,(3<<20,3<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import ast,hashlib,json,runpy,stat,traceback
from pathlib import Path
BASE=Path.home()/"work"/"hcsn-audit-3c210f35677b"
PACKAGE=BASE/"R15F_5086fdb9_SOURCE_PACKAGE.json"
PACKAGE_SHA="2dc47a3fba10cdd2b4de60198152b50a5633c042ce96b905804185905a5b7dde"
STAGE=BASE/"r15f-fixed-materials-5086fdb9-20261231-v1"
INPUTS=BASE/"r14-fixed-materials-fe71fe29-20261231-v1"/"inputs"
DIRECTORY="tools/hcsn/clock_shape_operator_20261231_r15/financial_v1"
BUILDER_SHA="182c1b39e2237a4430ab8f3428bdb5c1872a697ea0f4df91f9b6f4b15750b4bd"
def need(v,m):
    if not v:raise ValueError(m)
def pin(path):
    st=path.lstat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Unaliased ordinary file")
    body=path.read_bytes();return {"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}
def put(path,body):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        need(stream.write(body)==len(body),"Full material write");stream.flush();os.fsync(stream.fileno())
    path.chmod(0o600);need(path.read_bytes()==body,"Material readback")
need(not STAGE.exists(),"Existing materialization identity: recover without replay")
STAGE.mkdir(mode=0o700)
record={"schema":"hepta.hcsn.r15.financial-materialization.v1","status":"started","accepted":False,
    "source_commit":"5086fdb98890b46e3478f05c12779affde1a39c3","source_files":[],
    "builder_call_attempted":False,"builder_returned":False,"builder_invocations":0,
    "scientific_calls":0,"wrapper_executions":0,"input_root_is_read_only":True,"failures":[]}
def save():
    body=(json.dumps(record,sort_keys=True,indent=2)+"\n").encode()
    tmp=STAGE/"MATERIALIZATION.json.pending";put(tmp,body)
    os.replace(tmp,STAGE/"MATERIALIZATION.json")
code=3;save()
try:
    record["source_transport"]=pin(PACKAGE)
    need(record["source_transport"]=={"bytes":181858,"sha256":PACKAGE_SHA},"Frozen source package")
    packet=json.loads(PACKAGE.read_bytes())
    need(packet["source_commit"]==record["source_commit"] and set(packet["files"])==set(packet["pins"])
         and len(packet["files"])==11,"Exact material source namespace")
    root=STAGE/"source";root.mkdir()
    for relative,text in packet["files"].items():
        rp=Path(relative);need(not rp.is_absolute() and ".." not in rp.parts,"Safe material source")
        body=text.encode();need({"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}==packet["pins"][relative],
                               "Source package pin "+relative)
        if relative.endswith(".py"):ast.parse(text,filename=relative)
        else:json.loads(text)
        path=root/rp;put(path,body)
        record["source_files"].append({"path":relative,**pin(path)});save()
    builder=root/DIRECTORY/"build_payload.py"
    need(pin(builder)["sha256"]==BUILDER_SHA,"Exact actual builder")
    record["source_preparation_seconds"]=time.monotonic()-START
    record["builder_call_attempted"]=True;record["builder_invocations"]=None;save()
    sys.argv=[str(builder),"--source-root",str(root),"--input-root",str(INPUTS),
              "--destination",str(STAGE/"build_colab"),"--provider","colab_cpu600"]
    try:runpy.run_path(str(builder),run_name="__main__");code=0
    except SystemExit as error:code=error.code if type(error.code) is int else 3
    record["builder_returned"]=True;record["builder_invocations"]=1;record["builder_exit_code"]=code
    need(code==0,"Original builder reported failure")
    receipt_path=STAGE/"build_colab"/"BUILD_RECEIPT.json"
    receipt=json.loads(receipt_path.read_bytes());record["builder_receipt_identity"]=pin(receipt_path)
    record["builder_receipt"]=receipt
    need(receipt["accepted"] is True and receipt["input_writes_completed"]==4
         and receipt["input_bytes_copied"]==1790802 and receipt["new_ODE"]==0,"Actual builder gates")
    need({relative:pin(root/relative) for relative in packet["pins"]}==packet["pins"],"All staged sources unchanged")
    need(pin(PACKAGE)==record["source_transport"],"Original source transport unchanged")
    record["status"]="completed";record["accepted"]=True
except BaseException as error:
    code=3;record["status"]="failed"
    record["failures"].append({"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()})
finally:
    record["elapsed_before_final_receipt"]=time.monotonic()-START
    record["resources"]={"AS":list(resource.getrlimit(resource.RLIMIT_AS)),
        "CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),"affinity":sorted(os.sched_getaffinity(0)),
        "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    if record["elapsed_before_final_receipt"]>=35:record["accepted"]=False;code=3
    save()
print(json.dumps({"accepted":record["accepted"],"exit_code":code,"stage":str(STAGE),
    "receipt":pin(STAGE/"MATERIALIZATION.json"),"elapsed_after_final_receipt":time.monotonic()-START,
    "scientific_calls":0,"wrapper_executions":0,"builder_invocations":record["builder_invocations"]},sort_keys=True),flush=True)
raise SystemExit(code)
