"""Four bounded primary12 diagnostics; Root-only normal private Colab entry."""
import os as _os
import sys as _sys
import time as _time
import signal as _signal
import resource as _resource
_ENTRY=_time.monotonic()
def _hard_exit(sig,frame):
    _os._exit(124 if sig==_signal.SIGALRM else 152)
def _lower(kind,soft,hard):
    a,b=_resource.getrlimit(kind)
    h=hard if b==_resource.RLIM_INFINITY else min(b,hard)
    s=soft if a==_resource.RLIM_INFINITY else min(a,soft)
    _resource.setrlimit(kind,(min(s,h),h))
_signal.signal(_signal.SIGALRM,_hard_exit)
_signal.signal(_signal.SIGXCPU,_hard_exit)
_lower(_resource.RLIMIT_CPU,38,40)
_lower(_resource.RLIMIT_AS,256<<20,256<<20)
_lower(_resource.RLIMIT_FSIZE,4<<20,4<<20)
_lower(_resource.RLIMIT_CORE,0,0)
_signal.pthread_sigmask(_signal.SIG_UNBLOCK,{_signal.SIGALRM,_signal.SIGXCPU})
_signal.setitimer(_signal.ITIMER_REAL,max(.001,_ENTRY+45-_time.monotonic()))
_sys.dont_write_bytecode=True
_sys.set_int_max_str_digits(400000)
import hashlib,io,json,math,stat,types,zipfile
from fractions import Fraction
from pathlib import Path
RUN="wsp-bd719729-primary12-private-colab-v1"
MIB=1<<20
WORK_DEADLINE=_ENTRY+40
FINAL_DEADLINE=_ENTRY+45
PYTHON={"path":"/usr/bin/python3.13","bytes":6536120,"sha256":"dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f"}
ARCHIVE={"bytes":748086,"sha256":"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"}
DATA_NAME="ORIGINAL_STAGE_A.private.zip"
MODULES=(("primary12_init.py","_frozen_primary12"),("bounded_io.py","_frozen_primary12.bounded_io"),
 ("two_parameter_contract.py","_frozen_primary12.two_parameter_contract"),
 ("primary12_algebra.py","_frozen_primary12.primary12_algebra"),
 ("independent_kkt_check.py","_frozen_primary12.independent_kkt_check"),
 ("independent_input_check.py","_frozen_primary12.independent_input_check"),
 ("exact_active_set.py","_frozen_primary12.exact_active_set"),
 ("fixed_checker_cases.py","_frozen_primary12.fixed_checker_cases"),
 ("input_adapter.py","_frozen_primary12.input_adapter"))
EXTRA=("PROTOCOL.json","INPUT_DESCRIPTORS.json","SOURCE_FREEZE.json","SOURCE_REVIEW.json","ROOT_ADMISSION.json")
ALL_INPUTS=(DATA_NAME,)+tuple(n for n,_ in MODULES)+EXTRA
KINDS=("MIN_ORIGINAL_POSTERIOR_L1","MIN_PARENT_POSTERIOR_WEIGHTED_L2")
PLAN=tuple((r,k) for r in ("hcsn","ewma") for k in KINDS)
PREFIX_NAME="PRIMARY12_RECORDS.private.jsonl"
ZIP_NAME="PRIMARY12_COMPLETE.private.zip"
SUMMARY_NAME="PRIMARY12_SUMMARY.json"
JOURNAL_CAP=5*(1<<19)
FINAL_RESERVE=65536
WORK=None
JOURNAL_FD=None
JOURNAL_BYTES=0
JOURNAL_RECORDS=0
JOURNAL_CHAIN="0"*64
LOADED={}
COUNTS={"module_compile_attempts":0,"module_compile_returns":0,"module_exec_attempts":0,"module_exec_returns":0,
 "fixture_generator_entries":0,"fixture_intents_saved":0,"fixture_returns_saved":0,"fixture_terminal_saved":0,
 "archive_adapter_attempts":0,"archive_adapter_returns":0,"representation_adapter_attempts":0,"representation_adapter_returns":0,
 "domain_builder_attempts":0,"domain_builder_returns":0,"independent_construction_attempts":0,"independent_construction_returns":0,
 "actual_constant_axis_attempts":0,"actual_constant_axis_returns":0,"proposal_generator_entries":0,
 "proposal_terminals_saved":0,"actual_KKT_attempts":0,"actual_KKT_returns":0,
 "new_2D_projections":0,"old42_reexecuted":0,"old18_reexecuted":0,"model_calls":0,"filter_calls":0,
 "score_calls":0,"RNG_calls":0,"new_samples":0,"new_labels":0,"physical_word_rounding":0,"physical_field_writes":0}
OUTCOMES=[{"representation":r,"objective":k,"status":"NOT_ATTEMPTED"} for r,k in PLAN]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def describe(raw):
    return {"bytes":len(raw),"sha256":sha(raw)}


def unique_json(raw):
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,"Duplicate JSON key")
            out[k]=v
        return out
    def reject(v):
        raise ValueError("Nonfinite JSON "+v)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject)


def qwire(q):
    need(type(q) is Fraction and max(abs(q.numerator).bit_length(),q.denominator.bit_length())<=(1<<20),"Bounded exact Fraction output")
    return {"numerator":str(q.numerator),"denominator":str(q.denominator)}


def serialize(value):
    if type(value) is Fraction:
        return qwire(value)
    if type(value) is dict:
        return {k:serialize(v) for k,v in value.items()}
    if type(value) in (tuple,list):
        return [serialize(v) for v in value]
    need(value is None or type(value) in (str,int,bool,float),"JSON output type")
    if type(value) is float:
        need(math.isfinite(value),"Finite output float")
    return value


def wire(value):
    return (json.dumps(serialize(value),sort_keys=True,separators=(",",":"),
                       ensure_ascii=False,allow_nan=False)+"\n").encode()


def read_stable(path,maximum=4*MIB,expected=None):
    p=Path(path)
    need(p.is_absolute() and ".." not in p.parts,"Absolute bounded input")
    for ancestor in (p,*p.parents):
        need(not ancestor.is_symlink(),"No input symlink")
    fd=_os.open(p,_os.O_RDONLY|_os.O_NOFOLLOW|_os.O_NONBLOCK)
    try:
        st=_os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<=st.st_size<=maximum,
             "Regular single-link bounded input")
        with _os.fdopen(fd,"rb",closefd=False) as stream:
            raw=stream.read(maximum+1)
        post=_os.fstat(fd);named=p.lstat()
        keys=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")
        need(all(getattr(st,k)==getattr(post,k)==getattr(named,k) for k in keys),
             "Input changed during read")
        need(len(raw)==st.st_size<=maximum,"Complete bounded input")
        if expected is not None:
            need(describe(raw)=={k:expected[k] for k in ("bytes","sha256")},"Input exact bytes")
        return raw
    finally:
        _os.close(fd)


def create(path,raw):
    need(type(raw) is bytes and len(raw)<=4*MIB,"Artifact per-file cap")
    fd=_os.open(str(path),_os.O_WRONLY|_os.O_CREAT|_os.O_EXCL|_os.O_NOFOLLOW|_os.O_CLOEXEC,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=_os.write(fd,view);need(n>0,"Complete artifact write");view=view[n:]
        _os.fsync(fd)
    finally:_os.close(fd)
    fd=_os.open(str(Path(path).parent),_os.O_RDONLY|_os.O_DIRECTORY)
    try:_os.fsync(fd)
    finally:_os.close(fd)


MODULE_PINS={
  "primary12_init.py": {
    "bytes": 81,
    "sha256": "7c36cd9a9b283cab881ffa0585d7325805156f8ba210226a516541caf7081b76"
  },
  "two_parameter_contract.py": {
    "bytes": 7754,
    "sha256": "0b8d7ed76c9058d05486be83d9ae9fece2192b161bf111c222d79023b0516cf7"
  },
  "primary12_algebra.py": {
    "bytes": 7464,
    "sha256": "a6d8c6ddd3b943aec1bad860436d2b3ad350c3dd4edd2ff307e2d74b4a3a908c"
  },
  "exact_active_set.py": {
    "bytes": 7982,
    "sha256": "e01485df4aa2cf44af19c79e6016f2e1991963d5c2d84b1947c64397c2446a4a"
  },
  "independent_kkt_check.py": {
    "bytes": 5771,
    "sha256": "8e783139578f29797bc6e40f10fe84a0f52e16c3fcb62addd28f94a554967ba1"
  },
  "independent_input_check.py": {
    "bytes": 6902,
    "sha256": "02d482ae106a4b23fc5f1fbe397c112f6b976643cbceccef8c97039c3448e8ad"
  },
  "fixed_checker_cases.py": {
    "bytes": 5785,
    "sha256": "afbc01fabfa2ff3253aa0d68fcdd6bc051a5b7e832bc2f131150e572d2a04788"
  },
  "bounded_io.py": {
    "bytes": 9707,
    "sha256": "fe1a47ec0c318fe5a859b99e8514394838d7d701be6d28f5c54a88b4479b7170"
  },
  "input_adapter.py": {
    "bytes": 7196,
    "sha256": "93fa487f0b6179d9c5f6cb280942f8c5857b980f494c23e8aca8071742f51259"
  }
}

def deadline(work=True):
    if _time.monotonic()>=(WORK_DEADLINE if work else FINAL_DEADLINE):
        raise TimeoutError("Bounded work/final deadline; no retry")

def bind_inputs():
    root=Path(_os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    attpath=Path(_os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
    need(root.is_absolute() and str(root).startswith("/content/") and not root.is_symlink(),
         "Normal private-input root")
    need(len(ALL_INPUTS)==15 and {p.name for p in root.iterdir()}==set(ALL_INPUTS),
         "Exactly15 declared private inputs")
    att_raw=read_stable(attpath,128<<10);att=unique_json(att_raw)
    need(att["schema"]=="hepta-colab-private-input-attestation-v1" and
         att["router_binding"]["task_id"]==RUN and att["all_file_bytes_verified_before_child"] is True,
         "Normal private attestation identity")
    inventory=att["files"]
    need(type(inventory) is list and len(inventory)==15 and
         len({r["name"] for r in inventory})==15 and {r["name"] for r in inventory}==set(ALL_INPUTS),
         "Exact attested inventory")
    descs={d["name"]:{k:d[k] for k in ("bytes","sha256")} for d in inventory}
    need(all(type(d["bytes"]) is int and 0<d["bytes"]<=4*MIB for d in descs.values()) and
         sum(d["bytes"] for d in descs.values())==att["total_bytes"]<=8*MIB,"Private input byte bounds")
    raw={n:read_stable(root/n,4*MIB,descs[n]) for n in ALL_INPUTS}
    need(describe(raw[DATA_NAME])==ARCHIVE,"Original Stage A ZIP exact bytes")
    for n,d in MODULE_PINS.items():need(describe(raw[n])==d,"Unchanged frozen module "+n)
    source_raw=read_stable(Path(__file__).resolve(),262144)
    descriptor=unique_json(raw["INPUT_DESCRIPTORS.json"])
    need(descriptor["schema"]=="hepta.primary12-private.inputs.v1" and
         descriptor["execution_id"]==RUN and descriptor["archive"]==ARCHIVE and
         descriptor["module_pins"]==MODULE_PINS,"Complete input descriptor")
    freeze=unique_json(raw["SOURCE_FREEZE.json"])
    fixed=(DATA_NAME,)+tuple(MODULE_PINS)+("PROTOCOL.json","INPUT_DESCRIPTORS.json")
    need(freeze["schema"]=="hepta.primary12-private.source-freeze.v1" and
         freeze["execution_id"]==RUN and freeze["entry_source"]==describe(source_raw) and
         freeze["private_members"]=={n:descs[n] for n in fixed},"Entry and12 fixed private members")
    protocol=unique_json(raw["PROTOCOL.json"])
    need(protocol["schema"]=="hepta.primary12-private.protocol.v1" and
         protocol["execution_id"]==RUN and protocol["scope"]=="ORIGINAL_TRAIN_FOUR_BOUNDED_PROTECTED_PROPOSALS",
         "Fixed protocol")

    review=unique_json(raw["SOURCE_REVIEW.json"]);admit=unique_json(raw["ROOT_ADMISSION.json"])
    need(review["schema"]=="hepta.primary12-private.source-review.v1" and
         review["review_pass"] is True and review["source_freeze_sha256"]==sha(raw["SOURCE_FREEZE.json"]) and
         review["entry_source_sha256"]==sha(source_raw),"Independent review identity")
    need(admit["schema"]=="hepta.primary12-private.root-admission.v1" and admit["execution_id"]==RUN and
         admit["source_freeze_sha256"]==sha(raw["SOURCE_FREEZE.json"]) and
         admit["source_review_sha256"]==sha(raw["SOURCE_REVIEW.json"]) and
         admit["entry_source_sha256"]==sha(source_raw) and
         admit["protocol_sha256"]==sha(raw["PROTOCOL.json"]),"Root admission identity")
    for n in ("exact_proposal_execution_admitted","fixed_checker_execution_admitted"):
        need(admit.get(n) is True,"Explicit arithmetic permission "+n)
    for n in ("model_execution_admitted","score_execution_admitted","candidate_materialization_admitted",
              "new_samples_admitted","production_adoption","automatic_retry"):
        need(admit.get(n) is False,"No other execution authority "+n)
    need(type(admit["maximum_proposal_calls"]) is int and admit["maximum_proposal_calls"]==4 and
         type(admit["maximum_iterations_each"]) is int and admit["maximum_iterations_each"]==64 and
         type(admit["fixed_checker_cases"]) is int and admit["fixed_checker_cases"]==20,"Fixed call budgets")
    need(_sys.version_info[:3]==(3,13,18) and _sys.byteorder=="little" and _sys.flags.optimize==0,
         "Original Colab interpreter semantics")
    python=Path(_sys.executable).resolve()
    need(str(python)==PYTHON["path"] and describe(read_stable(python,32*MIB))==
         {k:PYTHON[k] for k in ("bytes","sha256")},"Actual cloud interpreter bytes")
    resources_raw=read_stable(attpath.parent/"hepta-process-resources.json",128<<10)
    resources=unique_json(resources_raw)
    need(resources["schema"]=="hepta-colab-private-process-resource-v1" and
         resources["profile"]["name"]=="private-cpu-process-60-v1" and
         resources["cgroup_enforced"] is False,"Normal private60 process contract")
    for key,bounds in (("CPU",(45,46)),("AS",(1<<30,1<<30)),("FSIZE",(4*MIB,4*MIB)),
                       ("NOFILE",(64,64)),("CORE",(0,0))):
        v=resources["actual_rlimits"][key]
        need(type(v) is list and len(v)==2 and all(type(x) is int and 0<=x<=m for x,m in zip(v,bounds)),
             "Original provider rlimit "+key)
    need(resources["code_sha256"]==sha(source_raw) and resources["identity"]==
         {k:att[k] for k in ("job_id","payload_sha256","endpoint","kernel_id","session_id")},
         "Same provider/source child identity")
    need(len(_os.sched_getaffinity(0))==1 and _os.nice(0)>=15,"One actual CPU affinity and nice")
    forbidden=("numpy","scipy","torch","jax","tensorflow","hepta","heptaruntime","random","secrets")
    need(not any(n.split(".")[0] in forbidden for n in _sys.modules),"No target numerical/model/RNG import")
    return root,attpath.parent,raw,descs,source_raw,att_raw,resources_raw


def sync_dir(path):
    fd=_os.open(path,_os.O_RDONLY|_os.O_DIRECTORY)
    try:_os.fsync(fd)
    finally:_os.close(fd)

def journal(event,payload,final=False):
    global JOURNAL_BYTES,JOURNAL_RECORDS,JOURNAL_CHAIN
    deadline(not final)
    item={"schema":"hepta.primary12-private.event.v1","execution_id":RUN,
          "ordinal":JOURNAL_RECORDS+1,"previous_record_sha256":JOURNAL_CHAIN,
          "event":event,"payload":payload}
    body=wire(item)
    cap=JOURNAL_CAP if final else JOURNAL_CAP-FINAL_RESERVE
    need(JOURNAL_FD is not None and len(body)<=4*MIB and JOURNAL_BYTES+len(body)<=cap,
         "Durable journal cap; original prefix retained")
    start=JOURNAL_BYTES
    need(_os.lseek(JOURNAL_FD,0,_os.SEEK_END)==start,"Exclusive journal append")
    view=memoryview(body)
    while view:
        n=_os.write(JOURNAL_FD,view);need(n>0,"Journal short write");view=view[n:]
    _os.fsync(JOURNAL_FD);sync_dir(WORK)
    need(_os.pread(JOURNAL_FD,len(body),start)==body and
         _os.fstat(JOURNAL_FD).st_size==start+len(body),"Journal appended bytes readback")
    JOURNAL_BYTES+=len(body);JOURNAL_RECORDS+=1;JOURNAL_CHAIN=sha(body)
    return describe(body)

def install_task_boundary():
    blocked=("numpy","scipy","torch","jax","tensorflow","hepta","heptaruntime","random","secrets","subprocess","multiprocessing","ctypes")
    def forbidden(name):return any(name==p or name.startswith(p+".") for p in blocked)
    need(not any(forbidden(n) for n in _sys.modules),"Unexpected loaded numerical/model/RNG module")
    def audit(event,args):
        if event=="import" and args and forbidden(str(args[0])):
            raise RuntimeError("Forbidden numerical/model/RNG import")
        if event.startswith(("socket.","subprocess.","ctypes.")) or event in (
             "os.system","os.fork","os.forkpty","os.posix_spawn","os.exec"):
            raise RuntimeError("Forbidden network/process operation")
        if event=="open" and len(args)>=3 and type(args[2]) is int and args[2]&(
             _os.O_WRONLY|_os.O_RDWR|_os.O_CREAT|_os.O_TRUNC|_os.O_APPEND):
            need(type(args[0]) is str and Path(args[0]).is_absolute() and
                 Path(args[0]).parent==WORK,"Write outside owned flat artifacts")
    _sys.addaudithook(audit)

def load_modules(root,raw):
    for filename,name in MODULES:
        deadline()
        need(name not in _sys.modules,"Fresh task module name")
        module=types.ModuleType(name);module.__file__=str(root/filename)
        module.__package__="_frozen_primary12"
        if "." not in name:module.__path__=[]
        COUNTS["module_compile_attempts"]+=1
        code=compile(raw[filename],module.__file__,"exec",dont_inherit=True,optimize=0)
        COUNTS["module_compile_returns"]+=1
        _sys.modules[name]=module;LOADED[name]=module
        if "." in name:setattr(LOADED["_frozen_primary12"],name.rsplit(".",1)[1],module)
        COUNTS["module_exec_attempts"]+=1;exec(code,module.__dict__);COUNTS["module_exec_returns"]+=1
    b=LOADED["_frozen_primary12.bounded_io"]
    need(b.COUNTS=={} and b.WORK_DEADLINE is None,"Fresh bounded parser")
    b.WORK_DEADLINE=WORK_DEADLINE
    a=LOADED["_frozen_primary12.primary12_algebra"];c=LOADED["_frozen_primary12.independent_kkt_check"]
    need(a.T is LOADED["_frozen_primary12.two_parameter_contract"] and
         LOADED["_frozen_primary12.exact_active_set"].validate_domain is a.validate_domain and
         LOADED["_frozen_primary12.independent_input_check"].problem is c.problem and
         LOADED["_frozen_primary12.fixed_checker_cases"].C is c and
         LOADED["_frozen_primary12.input_adapter"].B is b,"Exact private module links")

def call_bound(label,counter,function,*args):
    deadline();COUNTS[counter+"_attempts"]+=1
    journal(label+"_INTENT",{"boundary_attempt":COUNTS[counter+"_attempts"]})
    answer=function(*args)
    COUNTS[counter+"_returns"]+=1
    journal(label+"_RETURN",{"boundary_returns":COUNTS[counter+"_returns"]})
    return answer


def run_analysis(raw):
    b=LOADED["_frozen_primary12.bounded_io"]
    adapter=LOADED["_frozen_primary12.input_adapter"]
    builder=LOADED["_frozen_primary12.primary12_algebra"]
    independent=LOADED["_frozen_primary12.independent_input_check"]
    checker=LOADED["_frozen_primary12.independent_kkt_check"]
    proposer=LOADED["_frozen_primary12.exact_active_set"]
    fixtures=LOADED["_frozen_primary12.fixed_checker_cases"]
    COUNTS["fixture_generator_entries"]+=1
    last=None
    for event in fixtures.run_events():
        deadline();journal("FIXED_CHECKER_"+event["phase"],event)
        if event["phase"]=="INTENT":COUNTS["fixture_intents_saved"]+=1
        elif event["phase"]=="RETURN":COUNTS["fixture_returns_saved"]+=1
        elif event["phase"]=="TERMINAL":COUNTS["fixture_terminal_saved"]+=1;last=event
        else:raise ValueError("Unknown fixture event")
    need(last is not None and last["fixed_cases_pass"] is True and
         (last["attempted"],last["completed_outcomes"],last["accepted_returns"],last["expected_rejections"])
         ==(20,20,8,12),"All20 fixed independent checker cases")
    need((COUNTS["fixture_intents_saved"],COUNTS["fixture_returns_saved"],COUNTS["fixture_terminal_saved"])
         ==(20,20,1),"Fixture durable outcomes")
    saved=call_bound("ARCHIVE_ADAPTER","archive_adapter",adapter.archive_inputs,raw[DATA_NAME])
    for ri,rep in enumerate(("hcsn","ewma")):
        state=call_bound(rep.upper()+"_INPUT","representation_adapter",adapter.representation_inputs,saved,rep)
        args=(state["current_raw"],state["parent_raw"],state["rms"],state["protected_rows"])
        domain=call_bound(rep.upper()+"_DOMAIN","domain_builder",builder.derive_primary12,*args)
        verified=call_bound(rep.upper()+"_CONSTRUCTION","independent_construction",
                            independent.verify_construction,domain,*args)
        need(verified["physical_to_affine_mapping_equal"] is True and
             verified["original_rows_checked"]==379 and verified["original_protected_rows"]==354,
             "All original physical/domain rows")
        journal(rep.upper()+"_DOMAIN",{"representation":rep,"domain":domain,
            "independent_construction":verified,"source_rows":[{k:v for k,v in row.items() if k!="features"}
                for row in state["protected_rows"]],
            "parent_payload_sha256":state["parent_payload_sha256"],
            "current_payload_sha256":state["current_payload_sha256"],
            "original_data_provenance":"Normal private attestation plus fixed whole ZIP and all9 member hashes",
            "physical_L2_interpretation":"QP objective is HALF of posterior weighted physical L2 squared; whole field adds fixed old24 squared constant, not computed here."})
        axis=call_bound(rep.upper()+"_CONSTANT_AXIS","actual_constant_axis",
                         checker.constant_axis_bound,domain,*state["constant_axis_support"])
        journal(rep.upper()+"_CONSTANT_AXIS_RESULT",axis)

        for ki,kind in enumerate(KINDS):
            ordinal=2*ri+ki
            deadline();COUNTS["proposal_generator_entries"]+=1
            OUTCOMES[ordinal]["status"]="STARTED_NO_TERMINAL"
            journal("PROPOSAL_INTENT",{"ordinal":ordinal+1,"representation":rep,"objective":kind,
                "maximum_iterations":64,"start":"Exact original a0; original zero-q parent budget",
                "source":"Original propose_events; no retry or altered objective"})
            terminal=None
            for event in proposer.propose_events(domain,kind,max_iterations=64):
                deadline()
                journal("PROPOSAL_EVENT",{"ordinal":ordinal+1,"representation":rep,"event":event})
                if event["phase"]=="TERMINAL":
                    need(terminal is None,"One terminal per fixed proposal")
                    terminal=event;COUNTS["proposal_terminals_saved"]+=1
            need(terminal is not None,"Generator ended without terminal")
            status=terminal["status"]
            outcome={"representation":rep,"objective":kind,"status":status,
                     "proposer_counts":terminal["counts"],"physical_F32_feasibility_claimed":False,
                     "quality_or_NDU_improvement_claimed":False}
            if status=="KKT_CANDIDATE_REQUIRES_INDEPENDENT_CHECK":
                checked=call_bound("KKT_"+str(ordinal+1),"actual_KKT",checker.check_kkt,
                    domain,kind,terminal["point"],terminal["multipliers"])
                need(checked["continuous_optimality_on_supplied_domain_verified"] is True,
                     "Independent exact KKT")
                outcome.update(status="CONTINUOUS_OPTIMUM_INDEPENDENTLY_VERIFIED",
                               point=terminal["point"],independent_KKT=checked)
                if kind=="MIN_PARENT_POSTERIOR_WEIGHTED_L2":
                    outcome["objective_quantity"]="HALF_PHYSICAL_POSTERIOR_WEIGHTED_L2_SQUARED"
                    outcome["physical_posterior_weighted_l2_squared"]=2*checked["objective_value"]
                    outcome["whole_field_weighted_l2_squared"]=None
                    outcome["whole_field_formula"]="fixed_old24_weighted_l2_squared + 2*objective_value; old24 squared constant not recomputed"
                else:
                    outcome["objective_quantity"]="ORIGINAL_PARENT_POSTERIOR_WEIGHTED_L1"
                    outcome["whole_field_parent_weighted_l1"]=domain["old_cost"]+checked["objective_value"]
            else:
                need(status in ("NOT_CHECKED_ITERATION_LIMIT","NOT_CHECKED_SIZE_LIMIT",
                     "SOURCE_OR_ALGORITHM_FAILURE"),"Known incomplete status")
                outcome["mathematical_infeasibility_claimed"]=False
                outcome["last_point_status"]="Not an optimum; not a physical candidate"
                outcome["point"]=terminal.get("point")
            OUTCOMES[ordinal]=outcome
            journal("PROPOSAL_SUMMARY",{"ordinal":ordinal+1,"result":outcome})

    need(COUNTS["proposal_generator_entries"]==COUNTS["proposal_terminals_saved"]==4,
         "All four fixed attempts preserved")
    need(COUNTS["domain_builder_returns"]==COUNTS["independent_construction_returns"]==
         COUNTS["representation_adapter_returns"]==COUNTS["actual_constant_axis_returns"]==2,
         "Two original protected domains and independent constructions")
    need(b.COUNTS.get("mixed_TRAIN_JSON_rows_decoded")==384 and
         b.COUNTS.get("protected_rows_adapted")==708 and b.COUNTS.get("q_F64_values_decoded")==9216 and
         b.COUNTS.get("protected_old24_F64_values_decoded")==16992 and
         b.COUNTS.get("RMS_F64_values_decoded")==96 and b.COUNTS.get("required_margin_F64_values_decoded")==708 and
         b.COUNTS.get("npy_headers_checked")==11,"Complete original-input parse counts")
    return {"schema":"hepta.primary12-private.analysis-result.v1","outcomes":OUTCOMES,
        "all_four_bounded_attempts_completed":True,
        "all_four_continuous_optima_verified":all(o["status"]=="CONTINUOUS_OPTIMUM_INDEPENDENTLY_VERIFIED" for o in OUTCOMES),
        "named_boundary_counts":dict(COUNTS),"parser_completed_counts":dict(b.COUNTS),
        "builder_F32_decodes_inferred_from_two_returns":384,
        "independent_F32_decodes_inferred_from_two_returns":384,
        "physical_F32_feasibility_claimed":False,"actual_F64_readout_checked":False,
        "new_quality_or_NDU_claimed":False,"production_adoption":False,
        "full_scalar_operation_count_claimed":False,
        "old42_cases_or_2D_elimination_rerun":False,"original_exposed64_used":False}


def package(raw,source_raw,att_raw,resource_raw,status):
    deadline(False)
    prefix=read_stable(WORK/PREFIX_NAME,JOURNAL_CAP)
    entries=[("inputs/"+n,raw[n]) for n in ALL_INPUTS]
    entries += [("source/primary12_colab.py",source_raw),
                ("provider/PRIVATE_INPUT_ATTESTATION.before.json",att_raw),
                ("provider/PRIVATE_PROCESS_RESOURCES.json",resource_raw),
                ("actual/"+PREFIX_NAME,prefix)]
    manifest={"schema":"hepta.primary12-private.complete-manifest.v1","execution_id":RUN,
        "status":status,"files":[{"path":n,**describe(v)} for n,v in entries],
        "manifest_excludes_itself":True,"source_and_inputs_original_bytes":True,
        "journal_last_fsynced_prefix_bytes":JOURNAL_BYTES,
        "journal_last_fsynced_records":JOURNAL_RECORDS,"journal_chain":JOURNAL_CHAIN,
        "trailing_partial_record_possible":len(prefix)!=JOURNAL_BYTES,
        "provider_after_child_attestation_must_be_collected_separately":True,
        "actual_external_exit_required":True}
    entries.append(("COMPLETE_MANIFEST.private.json",wire(manifest)))
    need(len(entries)<=32 and sum(len(v) for _,v in entries)<=8*MIB,"Complete archive expanded cap")
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
        for n,v in entries:
            info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.create_system=3
            info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,v)
    blob=memory.getvalue()
    need(len(blob)<=4*MIB and len(prefix)+len(blob)+65536<=4*MIB,"Combined raw prefix/archive/summary cap")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        need(z.testzip() is None and len(z.infolist())==len(entries),"Full archive CRC")
        for n,v in entries:need(z.read(n)==v,"Full archive original bytes readback")
    create(WORK/ZIP_NAME,blob)
    summary={"schema":"hepta.primary12-private.summary.v1","execution_id":RUN,"status":status,
        "archive":describe(blob),"raw_prefix":describe(prefix),"archive_members":len(entries),
        "last_durable_records":JOURNAL_RECORDS,"named_counts":dict(COUNTS),
        "outcomes":[{k:v for k,v in o.items() if k in ("representation","objective","status","objective_quantity")} for o in OUTCOMES],
        "all_continuous_optima_verified":all(o["status"]=="CONTINUOUS_OPTIMUM_INDEPENDENTLY_VERIFIED" for o in OUTCOMES),
        "elapsed_before_summary_fsync":_time.monotonic()-_ENTRY,
        "real_external_exit_and_normal_collect_still_required":True,
        "physical_candidates":0,"model_score_filter_RNG_calls":0,"production_adoption":False}
    encoded=wire(summary);need(len(encoded)<=65536 and len(prefix)+len(blob)+len(encoded)<=4*MIB,"Complete artifact cap")
    create(WORK/SUMMARY_NAME,encoded);sync_dir(WORK)
    need(read_stable(WORK/ZIP_NAME,4*MIB)==blob and read_stable(WORK/SUMMARY_NAME,65536)==encoded,
         "Final artifact bytes readback")
    return summary


def main():
    global WORK,JOURNAL_FD
    root=None;raw={};source_raw=att_raw=resource_raw=None
    status="failed";failure=None;summary=None;owned=False
    try:
        root,WORK,raw,descs,source_raw,att_raw,resource_raw=bind_inputs()
        need(not any((WORK/n).exists() for n in (PREFIX_NAME,ZIP_NAME,SUMMARY_NAME)),
             "New normal-provider namespace, no replay")
        JOURNAL_FD=_os.open(str(WORK/PREFIX_NAME),
            _os.O_RDWR|_os.O_CREAT|_os.O_EXCL|_os.O_NOFOLLOW|_os.O_CLOEXEC,0o600)
        owned=True;_os.fsync(JOURNAL_FD);sync_dir(WORK)
        journal("INTENT",{"entry_source":describe(source_raw),
            "source_freeze_sha256":sha(raw["SOURCE_FREEZE.json"]),
            "root_admission_sha256":sha(raw["ROOT_ADMISSION.json"]),
            "source_review_sha256":sha(raw["SOURCE_REVIEW.json"]),
            "fixed_plan":OUTCOMES,"private_input_descriptors":descs,
            "private_input_attestation_sha256":sha(att_raw),"resource_attestation_sha256":sha(resource_raw),
            "numeric_inputs_decoded_before_intent":0,
            "all_failure_prefixes_must_be_collected_before_owned_release":True,
            "automatic_retry":False})
        journal("ACTUAL_ENVIRONMENT",{"python":_sys.version,"python_file":PYTHON,
            "affinity":sorted(_os.sched_getaffinity(0)),"nice":_os.nice(0),
            "rlimits":{n:list(_resource.getrlimit(v)) for n,v in
             (("CPU",_resource.RLIMIT_CPU),("AS",_resource.RLIMIT_AS),("FSIZE",_resource.RLIMIT_FSIZE),
              ("CORE",_resource.RLIMIT_CORE))},
            "CPython_alarm_trigger_seconds":45,"work_stop_seconds":40,"provider_wall_seconds":60,
            "complete_runtime_image_identity_claimed":False,
            "startup_internal_RNG_exhaustively_instrumented":False,"task_explicit_RNG_calls":0})
        install_task_boundary()
        load_modules(root,raw)
        journal("SOURCE_MODULES_LOADED",dict(COUNTS))
        answer=run_analysis(raw)

        after={n:describe(read_stable(root/n,4*MIB,descs[n])) for n in ALL_INPUTS}
        need(after==descs and read_stable(Path(__file__).resolve(),262144)==source_raw,
             "All source and input bytes unchanged after")
        need(describe(read_stable(Path(PYTHON["path"]),32*MIB))==
             {k:PYTHON[k] for k in ("bytes","sha256")},"Interpreter bytes unchanged")
        need(all(_sys.modules.get(name) is module and module.__file__==str(root/filename)
                 for filename,name in MODULES for module in (LOADED[name],)),"Exact loaded module identities")
        need(COUNTS["module_compile_attempts"]==COUNTS["module_compile_returns"]==
             COUNTS["module_exec_attempts"]==COUNTS["module_exec_returns"]==9,"Nine frozen definitions")
        journal("INPUTS_AFTER",{"descriptors":after,"entry_source":describe(source_raw),
                                "input_and_source_identity_unchanged":True})
        status="COMPLETED_BOUNDED_ANALYSIS"
        journal("RESULT",{"status":status,"analysis":answer,
            "all_inputs_and_source_bytes_unchanged":True,
            "completed_proposals_are_not_necessarily_verified_optima":True,
            "wall_prefix_seconds":_time.monotonic()-_ENTRY,
            "CPU_prefix_seconds":_time.process_time(),"actual_external_exit_required":True},final=True)
    except BaseException as error:
        failure=error;status="failed"
        if owned:
            try:
                b=LOADED.get("_frozen_primary12.bounded_io")
                journal("FAILURE",{"exception_type":type(error).__name__,"message":str(error)[:4096],
                    "counts_completed_lower_bound":dict(COUNTS),
                    "parser_completed_lower_bound":None if b is None else dict(b.COUNTS),
                    "fixed_plan_outcomes":OUTCOMES,
                    "unreturned_internal_work":"UNKNOWN, within predeclared finite scope; not zero",
                    "earlier_completion_records_never_override_external_failure":True,
                    "retry":False},final=True)
            except BaseException:pass

    if owned:
        try:
            deadline(False)
            summary=package(raw,source_raw,att_raw,resource_raw,status)
            deadline(False)
            need(_time.process_time()<38,"Final process CPU success bound")
            _os.close(JOURNAL_FD);JOURNAL_FD=None
        except BaseException as error:
            failure=error;status="failed"
    output={"schema":"hepta.primary12-private.exit-observation.v1","execution_id":RUN,
        "status":status,"intended_exit":0 if status=="COMPLETED_BOUNDED_ANALYSIS" else 1,
        "archive":None if summary is None else summary["archive"],
        "named_counts_lower_bound":dict(COUNTS),"last_durable_records":JOURNAL_RECORDS,
        "actual_external_terminal_required":True,"automatic_retry":False,
        "error_type":None if failure is None else type(failure).__name__,
        "error":None if failure is None else str(failure)[:2048],
        "elapsed_after_finalization_prefix":_time.monotonic()-_ENTRY}
    body=wire(output);need(len(body)<=16384,"Bounded stdout/stderr")
    view=memoryview(body);fd=1 if status=="COMPLETED_BOUNDED_ANALYSIS" else 2
    while view:
        n=_os.write(fd,view);need(n>0,"Exit observation short write");view=view[n:]
    return 0 if status=="COMPLETED_BOUNDED_ANALYSIS" else 1

if __name__=="__main__":
    raise SystemExit(main())
