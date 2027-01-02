"""Frozen file/mock regression for E/F. No systemd, cgroup, compiler or native calls."""
import ast
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

START=time.monotonic()
CHECKS=[]
PLAN=[]
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def save(path,value):
    raw=encode(value)
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(raw)
def check(label,condition,detail=None):
    if label in [x["name"] for x in CHECKS] or label not in PLAN:
        raise AssertionError("undeclared or repeated check "+label)
    if not condition:
        raise AssertionError(label)
    CHECKS.append({"name":label,"passed":True,"detail":detail})
def rejects(function):
    try:
        function()
    except (ValueError,KeyError,OSError,TypeError) as exc:
        return {"rejected":True,"type":type(exc).__name__,"message":str(exc)}
    return {"rejected":False}
def functions(source):
    return {n.name:ast.get_source_segment(source,n)
            for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}
def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module

def run(capsule,fixture_path,peer_path,reuse_path,out,protocol):
    frozen=json.loads(protocol.read_bytes())
    for row in frozen["inputs"]:
        path=Path(row["path"])
        if pin(path.read_bytes())!=row["pin"]:
            raise ValueError("frozen original source or fixture "+row["name"])
    source_before={row["name"]:pin(Path(row["path"]).read_bytes()) for row in frozen["inputs"]}
    C=load_module("custody",capsule/"controls/custody.py")
    Q=load_module("qualification_common",capsule/"controls/qualification_common.py")
    R=load_module("retained_service",capsule/"controls/retained_service.py")
    R.C=C
    fixture=json.loads(fixture_path.read_bytes())
    before=fixture["before"];terminal=fixture["terminal"]
    reuse=json.loads(reuse_path.read_bytes())
    peer=functions(peer_path.read_text())
    current=functions((capsule/"controls/retained_service.py").read_text())
    exact_names=[r["destination"]+":"+r["name"] for r in reuse["exact_functions"]]
    mutations=[
        ("Id","foreign.service"),("Description","foreign"),("InvocationID","0"*32),
        ("ExecMainPID","9999"),("MainPID","9999"),("LoadState","not-found"),
        ("RemainAfterExit","no"),("ActiveState","active"),("SubState","running"),
        ("Result","success"),("ExecMainCode","0"),("ExecMainStatus","0"),
        ("ExecMainStatus","256"),("ExecMainStatus","-1"),
        ("ControlGroup","/foreign")
    ]
    failure_kinds=[("exit-code","1","1"),("signal","2","9"),("core-dump","3","6"),
                   ("timeout","2","15"),("watchdog","2","6"),("oom-kill","2","9")]
    global PLAN
    PLAN=(["fixture-original-"+n for n in ("before","terminal","pre_stop")]+
          ["shared-function-"+n for n in ("original_failed_terminal","identity","stop_original")]+
          ["exact-original-"+n for n in exact_names]+
          ["reuse-counts","success-expression-identical","failed-default-reject",
           "failed-cleanup-accept","success-default-accept"]+
          ["failed-mutation-"+str(i) for i in range(len(mutations))]+
          ["failure-kind-"+str(i) for i in range(len(failure_kinds))]+
          ["missing-original-pidfd","group-not-empty","group-permission-error",
           "stop-failed-retained","stop-single-attempt","stop-inactive",
           "stop-foreign-pre-zero-commands","stop-changed-terminal",
           "stop-new-invocation","stop-command-failed","stop-nonempty-after",
           "raw-cap-separate-accept","raw-cap-reject","raw-manifest-exact-boundary",
           "raw-manifest-one-less-reject","archive-cap-reject-retains-bytes",
           "receipt-complete-accept","receipt-raw-cap-reject",
           "receipt-archive-cap-reject","receipt-missing-reject",
           "receipt-truncated-reject","raw-plus-manifest-calculation",
           "qualification-default-raw-cap","preparation-F-protocol",
           "qualification-original-protocol","source-unchanged",
           "no-official-or-native-imports","output-wall"])
    if len(PLAN)!=len(set(PLAN)) or len(PLAN)>200:
        raise ValueError("bounded unique declared checks")
    for n in ("before","terminal","pre_stop"):
        raw=(fixture_path.parent/(n+".original.private.stdout")).read_bytes()
        parsed={}
        for line in raw.decode().splitlines():
            key,value=line.split("=",1)
            if key in parsed:raise ValueError("duplicate original systemd property")
            parsed[key]=value
        check("fixture-original-"+n,pin(raw)==fixture["originals"][n] and
              parsed==fixture[n])
    for n in ("original_failed_terminal","identity","stop_original"):
        check("shared-function-"+n,current[n]==peer[n],pin(current[n].encode()))
    for row in reuse["exact_functions"]:
        text=functions((capsule/row["destination"]).read_text())[row["name"]]
        check("exact-original-"+row["destination"]+":"+row["name"],
              pin((text+"\n").encode())==row["original"]==row["current"])
    check("reuse-counts",len(exact_names)==33 and len(reuse["modified_functions"])==3)
    old=ast.parse((capsule/"reference/ORIGINAL_R3_RETAINED_SERVICE.py").read_text())
    oldfn=next(n for n in old.body if isinstance(n,ast.FunctionDef) and n.name=="identity")
    old_calls=[n for n in ast.walk(oldfn) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
               and n.func.attr=="need"]
    old_success=next(n.args[0] for n in old_calls
                     if len(n.args)>1 and isinstance(n.args[1],ast.Constant)
                     and "successful" in str(n.args[1].value))
    newfn=next(n for n in ast.parse(current["identity"]).body if isinstance(n,ast.FunctionDef))
    new_success=next(n.value for n in newfn.body if isinstance(n,ast.Assign)
                     and any(isinstance(t,ast.Name) and t.id=="successful_terminal" for t in n.targets))
    check("success-expression-identical",
          ast.dump(old_success,include_attributes=False)==ast.dump(new_success,include_attributes=False))
    observations=[];commands=[]
    def reset():
        R.STATE={"unit":before["Id"].removesuffix(".service"),"description":before["Description"],
                 "invocation":before["InvocationID"],"cgroup":before["ControlGroup"],
                 "unit_before":copy.deepcopy(before),"unit_after_main":copy.deepcopy(terminal),
                 "main_pidfd_exited":True}
        R.STOP_ATTEMPTED=False
        observations.clear();commands.clear()
        def group(label):
            observations.append(label)
            return {"original_group_empty":True,"mode":"explicitly_injected_not_a_cgroup_test"}
        R.group_events=group
        R.tool=lambda name:"/mock/"+name
        R.show=lambda label:copy.deepcopy(terminal)
        def command(argv,label,seconds=3,cap=8192):
            commands.append({"argv":argv,"label":label,"seconds":seconds})
            return {"exit_code":0},b"",b""
        R.command=command
    reset()
    rejected=rejects(lambda:R.identity(copy.deepcopy(terminal),permit_empty=True))
    check("failed-default-reject",rejected["rejected"] and observations==[],rejected)
    reset();R.identity(copy.deepcopy(terminal),permit_empty=True,cleanup_failed=True)
    check("failed-cleanup-accept",len(observations)==1 and
          R.STATE["failed_terminal_cleanup_identity"]==terminal)
    success=dict(terminal,ActiveState="active",SubState="exited",Result="success",
                 ExecMainCode="1",ExecMainStatus="0")
    reset();R.identity(success,permit_empty=True)
    check("success-default-accept",len(observations)==1 and
          "failed_terminal_cleanup_identity" not in R.STATE)
    for i,(key,value) in enumerate(mutations):
        reset();changed=dict(terminal);changed[key]=value
        rejected=rejects(lambda:R.identity(changed,permit_empty=True,cleanup_failed=True))
        check("failed-mutation-"+str(i),rejected["rejected"],{"field":key,**rejected})
    for i,(result,code,status) in enumerate(failure_kinds):
        reset();value=dict(terminal,Result=result,ExecMainCode=code,ExecMainStatus=status)
        R.identity(value,permit_empty=True,cleanup_failed=True)
        check("failure-kind-"+str(i),len(observations)==1,{"Result":result,"code":code,"status":status})
    reset();R.STATE["main_pidfd_exited"]=False
    check("missing-original-pidfd",rejects(lambda:R.identity(terminal,True,cleanup_failed=True))["rejected"])
    reset();R.group_events=lambda label:{"original_group_empty":False}
    check("group-not-empty",rejects(lambda:R.identity(terminal,True,cleanup_failed=True))["rejected"])
    reset()
    def denied(label):raise PermissionError("explicitly injected permission denial")
    R.group_events=denied
    check("group-permission-error",rejects(lambda:R.identity(terminal,True,cleanup_failed=True))["rejected"])
    reset();R.stop_original()
    check("stop-failed-retained",len(commands)==1 and len(observations)==2 and
          R.STATE["stop_terminal_class"]=="retained_failure" and
          R.STATE["systemd_scope_closed"] is True)
    R.stop_original();check("stop-single-attempt",len(commands)==1)
    reset()
    inactive=dict(terminal,ActiveState="inactive",SubState="dead",LoadState="not-found",InvocationID="")
    R.show=lambda label:copy.deepcopy(terminal if label=="pre_stop_identity" else inactive)
    R.stop_original()
    check("stop-inactive",R.STATE["systemd_scope_closed"] is True and
          R.STATE["stop_terminal_class"]=="inactive" and len(commands)==1)
    reset();R.show=lambda label:dict(terminal,InvocationID="0"*32)
    check("stop-foreign-pre-zero-commands",rejects(R.stop_original)["rejected"] and len(commands)==0)
    reset();changed=dict(terminal,ExecMainStatus="2")
    R.show=lambda label:copy.deepcopy(terminal if label=="pre_stop_identity" else changed)
    check("stop-changed-terminal",rejects(R.stop_original)["rejected"] and len(commands)==1 and
          "systemd_scope_closed" not in R.STATE)
    reset();changed=dict(terminal,InvocationID="0"*32)
    R.show=lambda label:copy.deepcopy(terminal if label=="pre_stop_identity" else changed)
    check("stop-new-invocation",rejects(R.stop_original)["rejected"] and len(commands)==1 and
          "systemd_scope_closed" not in R.STATE)
    reset();R.command=lambda *a,**kw:({"exit_code":1},b"",b"mock failure")
    check("stop-command-failed",rejects(R.stop_original)["rejected"] and
          "systemd_scope_closed" not in R.STATE)
    reset();R.group_events=lambda label:{"original_group_empty":label!="after_stop"}
    check("stop-nonempty-after",rejects(R.stop_original)["rejected"] and
          "systemd_scope_closed" not in R.STATE)
    native=out/"ordinary_products";native.mkdir()
    (native/"a.bin").write_bytes(b"A"*3072)
    with (native/"a.bin").open("rb") as f:os.fsync(f.fileno())
    archive=out/"separate.zip"
    receipt=Q.seal_tree(native,archive,4096,1024)
    check("raw-cap-separate-accept",receipt["raw_bytes"]==3072 and receipt["archive"]["bytes"]<=1024)
    check("raw-cap-reject",rejects(lambda:Q.seal_tree(native,out/"raw_reject.zip",1024,4096))["rejected"])
    with Q.zipfile.ZipFile(archive) as z:
        total=sum(x.file_size for x in z.infolist())
    same=Q.seal_tree(native,out/"exact_raw.zip",total,1024)
    check("raw-manifest-exact-boundary",same["raw_bytes"]==3072)
    check("raw-manifest-one-less-reject",rejects(lambda:Q.seal_tree(native,out/"one_less.zip",total-1,1024))["rejected"])
    over=out/"archive_over_cap.zip"
    rejection=rejects(lambda:Q.seal_tree(native,over,4096,64))
    check("archive-cap-reject-retains-bytes",rejection["rejected"] and
          over.is_file() and over.stat().st_size>64,rejection)
    receipt_path=out/"CUSTODY.json";C.save(receipt_path,receipt)
    check("receipt-complete-accept",Q.verified_native_custody(archive,receipt_path,native,1024,4096)["verified"])
    check("receipt-raw-cap-reject",not Q.verified_native_custody(archive,receipt_path,native,1024,1024)["verified"])
    check("receipt-archive-cap-reject",not Q.verified_native_custody(archive,receipt_path,native,64,4096)["verified"])
    check("receipt-missing-reject",not Q.verified_native_custody(archive,out/"absent.json",native,1024,4096)["verified"])
    truncated=out/"truncated.zip";truncated.write_bytes(archive.read_bytes()[:-1])
    check("receipt-truncated-reject",not Q.verified_native_custody(truncated,receipt_path,native,1024,4096)["verified"])
    check("raw-plus-manifest-calculation",total>3072 and total<=4096,
          {"raw":3072,"manifest":total-3072,"archive":archive.stat().st_size})
    check("qualification-default-raw-cap",Q.verified_native_custody(archive,receipt_path,native,4096)["verified"] and
          not Q.verified_native_custody(archive,receipt_path,native,1024)["verified"])
    prep=json.loads((capsule/"PROTOCOL.json").read_bytes())
    qual=json.loads((capsule.parents[1]/"qualification_r1/capsule/PROTOCOL.json").read_bytes())
    def contract(p,raw):
        r=p["resources"]
        return (r["complete_native_raw_plus_manifest_bytes"]==raw and
                r["complete_native_archive_bytes"]==256*(1<<20) and r["evidence_bytes"]==512*(1<<20))
    check("preparation-F-protocol",contract(prep,512*(1<<20)) and prep["ACT_application_calls"]==0)
    check("qualification-original-protocol",contract(qual,256*(1<<20)))
    source_after={row["name"]:pin(Path(row["path"]).read_bytes()) for row in frozen["inputs"]}
    check("source-unchanged",source_before==source_after)
    check("no-official-or-native-imports",not any(n=="hepta" or n.startswith("hepta.") or
          n=="ctypes" or n.startswith("ctypes.") for n in sys.modules))
    check("output-wall",time.monotonic()-START<15)
    if len(CHECKS)!=len(PLAN) or {r["name"] for r in CHECKS}!=set(PLAN):
        raise ValueError("exact declared checklist")
    result={"schema":"fee-act.controls.EF.mechanical-regression.r0","passed":True,
            "checks":len(CHECKS),"records":CHECKS,"source_before":source_before,"source_after":source_after,
            "elapsed_seconds":time.monotonic()-START,
            "actual_properties_originals":fixture["originals"],
            "scope":{"ordinary_file_helpers":True,"explicit_injected_identity_observations":True,
                     "real_systemd_calls":0,"real_cgroup_tests":0,"pidfd_tests":0,"compiler_calls":0,
                     "HIA_calls":0,"native_calls":0,"model_calls":0,"services_started_or_stopped":0,
                     "is_actual_failed_service_cleanup_qualification":False}}
    save(out/"RESULT.json",result)
    save(out/"CLOSED.json",{"result":pin((out/"RESULT.json").read_bytes()),"checks":len(CHECKS),
                           "original_failure_fixture":pin(fixture_path.read_bytes())})
    C.fsync_dir(out)
    if time.monotonic()-START>=15:raise ValueError("final wall after output fsync")
    return {"exit_intent":0,"checks":len(CHECKS),"result":pin((out/"RESULT.json").read_bytes())}

def main():
    if len(sys.argv)!=7:raise ValueError("capsule fixture peer reuse output protocol")
    capsule,fixture,peer,reuse,out,protocol=map(Path,sys.argv[1:])
    out.mkdir(mode=0o700)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(10,12))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    signal.signal(signal.SIGALRM,signal.SIG_DFL)
    signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    signal.alarm(15)
    try:
        result=run(capsule,fixture,peer,reuse,out,protocol)
        print(json.dumps(result,sort_keys=True),flush=True)
    except BaseException as error:
        save(out/"FAILURE.json",{"type":type(error).__name__,"message":str(error),
             "traceback":traceback.format_exc(),"completed_checks":CHECKS,
             "planned_checks":PLAN,"elapsed_seconds":time.monotonic()-START})
        raise
if __name__=="__main__":main()

