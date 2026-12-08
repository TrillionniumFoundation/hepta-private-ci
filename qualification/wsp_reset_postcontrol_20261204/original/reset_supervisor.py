"""Bounded owned reset qualification. No MP/kernel/model execution in this parent.

The eight numerical sources remain unchanged. This control source is bound by a
separate two-file control manifest, and imports only definitions for validation.
An external authoritative H terminal is required in addition to this receipt.
"""
import time
START=time.perf_counter()
MONOTONIC_START=time.monotonic()
import argparse,datetime,hashlib,json,math,os,pathlib,re,signal,stat,subprocess,sys,traceback
from fractions import Fraction
PLAN_SCHEMA="hcsn-moving-boundary-reset-qualification-plan-v1"
SOURCE_SCHEMA="hcsn-moving-boundary-reset-source-v1"
CONTROL_SCHEMA="hcsn-moving-boundary-reset-control-source-v1"
SUP_SCHEMA="hcsn-moving-boundary-reset-owned-supervisor-v1"
RESULT_SCHEMA="hcsn-moving-boundary-reset-qualification-result-v1"
NUMERICAL_SCHEMA="hcsn-moving-boundary-reset-numerical-record-v1"
OUTPUT_CAP=16*1024**2
BUDGET={"work_seconds":120,"cooperative_seconds":150,"external_hard_seconds":180,
        "cpu_count":1,"memory_bytes":1024**3,"output_bytes":OUTPUT_CAP,
        "random_draws":0,"neural_model_forward":0,"backward":0,"training":0}
EXPECTED_COUNTS={"cutoff_parameter_records":522,"density_points":1440,
 "nominal_aggregations":48,"fd_aggregations":480,"fd_pairs":240,"bin_integrals":60,
 "kink_comparisons":27,"stationary_integrals":24,"stationary_classifications":36,"ordering_integrals":8}
PRECISIONS=((80,269),(160,535))
ANCHORS=(0,7,8,15,16,23)
KINKS=(5,13,21)
KINK_KINDS=("spatial_density","reset_parameter_density","fixed_bin_reset_parameter")
class ParentDeadline(BaseException):pass

FIXED_SOURCES = {'reset_kernel_reference.py': (18781, 'db6b601aafa176aeb49055fd174386baa67b1a4512e6c8201542c1883f20c18c'), 'qualification_spec.py': (4302, '92e77c05468249622b1e766f094b79134c30869c4bc1078ad2a98c9725a15796'), 'reset_qualification.py': (24158, '0be2a8907ecf70bb8720c61112faa81f497ba53fe65a7649aa32383f93335e68'), 'reset_evidence.py': (10088, '81d28ae1e4e3091a431ba47a5507a5a1ce2875756817d9fa7d66b0ba8dc39487'), 'reset_runtime.py': (11329, '121551c9998031ba10cc1df12660ff96eea3b09349dbc26de9f353f16099f8c2'), 'reset_worker.py': (19606, 'f478b80a6f7ebd1e6127a33a5ea11635eb67647cfdcee6ae1042fc1d65145e31'), 'THEOREM_v2.zh.md': (23492, 'c4577cc4e9ee7bc1cb3f50531df784807bb5f39c35e73e1126668a04b88e97d6'), 'QUALIFICATION_PROTOCOL_DRAFT_v1.zh.md': (15357, 'a6e0fa6a214feae6b21a0fba0b6c7696b87b944bf97e0a3b1571860eaf9bc8f3')}

def digest(path):
    h=hashlib.sha256()
    with pathlib.Path(path).open("rb") as f:
        for part in iter(lambda:f.read(1<<20),b""):h.update(part)
    return h.hexdigest()

def exclusive(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())

def dump_new(path,obj):
    exclusive(path,(json.dumps(obj,indent=2,allow_nan=False)+"\n").encode())

def stat_identity(pid):
    p=pathlib.Path("/proc")/str(pid)
    raw=(p/"stat").read_text()
    tail=raw[raw.rfind(")")+2:].split()
    return {"pid":pid,"uid":p.stat().st_uid,"state":tail[0],"ppid":int(tail[1]),
        "pgrp":int(tail[2]),"sid":int(tail[3]),"start_ticks":int(tail[19])}

def claim_output(root):
    root.mkdir(mode=0o700,exist_ok=False)
    info=root.stat()
    if root.is_symlink() or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o700:
        raise ValueError("private output owner/mode differs")

def own_members(anchor):
    found=[]
    for p in pathlib.Path("/proc").iterdir():
        if not p.name.isdigit():continue
        try:r=stat_identity(int(p.name))
        except (OSError,ValueError):continue
        if r["pgrp"]==anchor["pid"] and r["sid"]==anchor["pid"]:
            if r["uid"]!=anchor["uid"] or r["start_ticks"]<anchor["start_ticks"]:
                raise RuntimeError("unproven process group identity")
            found.append(r)
    return found

def stop_owned(proc,anchor,hard_deadline,actions):
    members=own_members(anchor)
    actions.append({"kind":"owned_group_before_stop","members":members})
    if not members:return []
    # An existing descendant keeps this private session/group identity alive.
    leader=[r for r in members if r["pid"]==anchor["pid"]]
    if leader and leader[0]["start_ticks"]!=anchor["start_ticks"]:
        raise RuntimeError("leader PID identity changed")
    try:os.killpg(anchor["pid"],signal.SIGTERM);actions.append({"signal":"SIGTERM","at":time.perf_counter()-START})
    except ProcessLookupError:pass
    try:proc.wait(timeout=max(.001,min(.25,hard_deadline-time.perf_counter())))
    except subprocess.TimeoutExpired:pass
    members=own_members(anchor)
    if members:
        try:os.killpg(anchor["pid"],signal.SIGKILL);actions.append({"signal":"SIGKILL","at":time.perf_counter()-START})
        except ProcessLookupError:pass
    try:proc.wait(timeout=max(.001,min(.25,hard_deadline-time.perf_counter())))
    except subprocess.TimeoutExpired:pass
    remaining=own_members(anchor)
    actions.append({"kind":"owned_group_after_stop","members":remaining})
    return remaining

def stop_unverified_child(proc,hard_deadline):
    actions=[]
    # Popen owns this exact child handle. No unverified process group is signalled.
    if proc.poll() is None:
        proc.terminate();actions.append("direct_child_SIGTERM")
    try:proc.wait(timeout=max(.001,min(.25,hard_deadline-time.perf_counter())))
    except subprocess.TimeoutExpired:
        proc.kill();actions.append("direct_child_SIGKILL")
        try:proc.wait(timeout=max(.001,min(.25,hard_deadline-time.perf_counter())))
        except subprocess.TimeoutExpired:actions.append("direct_child_still_unreaped")
    return {"actions":actions,"returncode":proc.poll(),
            "remaining_group_unconfirmed":True}

def check_time(deadline):
    if time.perf_counter()>=deadline:
        raise ParentDeadline("predeclared parent whole-stage deadline")

def regular_identity(path,deadline):
    check_time(deadline)
    path=pathlib.Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular nonsymlink evidence required")
    h=hashlib.sha256();total=0
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1<<20),b""):
            check_time(deadline);h.update(block);total+=len(block)
    return {"bytes":total,"sha256":h.hexdigest()}

def relative_path(root,name):
    p=pathlib.Path(name)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError("unsafe relative source/artifact path")
    result=root/p
    if not result.resolve().is_relative_to(root.resolve()):
        raise ValueError("path escaped its private root")
    return result

def check_pin(path,item,deadline):
    actual=regular_identity(path,deadline)
    if actual!={"bytes":item["bytes"],"sha256":item["sha256"]}:
        raise ValueError("frozen file identity differs: "+str(path))
    return actual

def need(condition,message):
    if not condition:raise ValueError(message)

def strict_file(path,deadline,*,expected=None,limit=256*1024**2):
    check_time(deadline)
    path=pathlib.Path(path)
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_nlink==1
         and before.st_uid==os.getuid() and stat.S_IMODE(before.st_mode)==0o600,
         "private regular single-link artifact required: "+str(path))
    need(0<=before.st_size<=limit,"bounded artifact bytes required")
    sha=hashlib.sha256();size=0
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as stream:
        opened=os.fstat(stream.fileno())
        fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
        need(all(getattr(before,n)==getattr(opened,n) for n in fields),"artifact open changed")
        while True:
            check_time(deadline);block=stream.read(65536)
            if not block:break
            sha.update(block);size+=len(block)
        after=os.fstat(stream.fileno())
    current=path.lstat()
    need(all(getattr(before,n)==getattr(after,n)==getattr(current,n) for n in fields)
         and size==before.st_size,"artifact changed while read")
    pin={"bytes":size,"sha256":sha.hexdigest()}
    if expected is not None:need(pin=={k:expected[k] for k in ("bytes","sha256")},"artifact pin differs")
    return pin

def read_json(path,deadline,*,expected=None,limit=16*1024**2):
    pin=strict_file(path,deadline,expected=expected,limit=limit)
    raw=pathlib.Path(path).read_bytes()
    need(len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"JSON changed after identity")
    def bad_constant(value):raise ValueError("nonfinite JSON constant: "+value)
    return json.loads(raw,parse_constant=bad_constant),pin

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def fsync_directory(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def control_inventory(plan,deadline):
    declaration=plan["control_manifest"]
    manifest,pin=read_json(declaration["path"],deadline,expected=declaration,limit=65536)
    need(manifest["schema"]==CONTROL_SCHEMA,"reset control schema")
    rows=manifest["files"]
    need(type(rows) is list and len(rows)==2
         and {r["path"] for r in rows}=={"reset_supervisor.py","PREPARE_RESET_v1.py"},"exact two control sources")
    root=pathlib.Path(declaration["path"]).parent/"controls"
    for row in rows:strict_file(relative_path(root,row["path"]),deadline,expected=row,limit=131072)
    need(pathlib.Path(__file__).resolve()==root/"reset_supervisor.py","actual owned supervisor source")
    return {"manifest":pin,"files":rows}


def runtime_inventory(candidate,plan,manifest_sha,deadline):
    item=plan["source_manifest"]
    need(item["path"]=="RESET_KERNEL_SOURCE_MANIFEST_v1.json" and item["sha256"]==manifest_sha,
         "fixed reset manifest name and CLI digest")
    manifest,pin=read_json(candidate/item["path"],deadline,expected=item,limit=65536)
    rows=manifest["runtime_files"]
    need(manifest["schema"]==SOURCE_SCHEMA and plan["runtime_file_count"]==8 and len(rows)==8
         and {r["path"] for r in rows}==set(FIXED_SOURCES),"exact eight unchanged mathematical/runtime sources")
    for row in rows:
        need(set(row)=={"path","bytes","sha256"}
             and (row["bytes"],row["sha256"])==FIXED_SOURCES[row["path"]],"admitted source bytes differ")
        strict_file(candidate/row["path"],deadline,expected=row,limit=65536)
    return {"manifest":pin,"files":rows}


def actual_inventory(root,deadline):
    pending=[pathlib.Path(root)];rows=[];total=0
    while pending:
        check_time(deadline);directory=pending.pop();s=directory.lstat()
        need(stat.S_ISDIR(s.st_mode) and not directory.is_symlink() and s.st_uid==os.getuid()
             and stat.S_IMODE(s.st_mode)==0o700,"private output directory")
        for entry in sorted(os.scandir(directory),key=lambda x:x.name):
            check_time(deadline);p=pathlib.Path(entry.path);s=p.lstat()
            need(not stat.S_ISLNK(s.st_mode),"output symlink forbidden")
            if stat.S_ISDIR(s.st_mode):pending.append(p);continue
            pin=strict_file(p,deadline,limit=OUTPUT_CAP)
            total+=pin["bytes"]
            need(total<=OUTPUT_CAP and len(rows)<256,"physical output cap/file count")
            rows.append({"path":str(p.relative_to(root)),**pin})
    return sorted(rows,key=lambda x:x["path"]),total


def mp_value(value):
    need(type(value) is dict and set(value)=={"mp"},"finite canonical MP scalar required")
    row=value["mp"]
    need(type(row) is list and len(row)==4,"MP tuple layout")
    sign,mantissa,exponent,bits=row
    need(type(sign) is int and sign in (0,1) and type(mantissa) is str
         and len(mantissa)<=134 and re.fullmatch(r"0|[1-9a-f][0-9a-f]*",mantissa)
         and type(exponent) is int and type(bits) is int and 0<=bits<=535,"MP tuple scalar format")
    integer=int(mantissa,16)
    need((row==[0,"0",0,0]) if integer==0 else (integer&1 and integer.bit_length()==bits),"canonical MP mantissa")
    # This is a bounded evidence decoder, not a numerical underflow rule.
    need(abs(exponent)<=1000000,"bounded saved MP exponent")
    numerator=(-integer if sign else integer)
    return Fraction(numerator<<exponent,1) if exponent>=0 else Fraction(numerator,1<<(-exponent))


def validate_lossless(value,deadline,path=""):
    check_time(deadline)
    if type(value) is dict:
        if "mp" in value:
            mp_value(value);return
        if "mp_special_raw" in value:
            need(set(value)=={"mp_special_raw","accepted_numerical_value"}
                 and value["accepted_numerical_value"] is False,"explicit diagnostic MP special")
            v=value["mp_special_raw"]
            need(type(v) is list and len(v)==4 and all(type(x) is int for x in v)
                 and v[0] in (0,1) and v[1]==0 and v[3]<0,"diagnostic special layout")
            need("/points/" in path or path.endswith("/reported_error_estimate"),
                 "MP special outside quadrature domain/estimate diagnostic")
            return
        if "exact_rational" in value:
            need(set(value)=={"exact_rational"},"exact rational wrapper")
            exact(value);return
        for key,item in value.items():validate_lossless(item,deadline,path+"/"+key)
    elif type(value) is list:
        for index,item in enumerate(value):validate_lossless(item,deadline,path+"/"+str(index))
    else:
        need(value is None or type(value) in (bool,int,str,float),"JSON evidence scalar")
        if type(value) is float:need(math.isfinite(value),"finite system timing")


def exact(value):
    if type(value) is dict and set(value)=={"exact_rational"}:row=value["exact_rational"]
    elif type(value) is dict and set(value)=={"numerator","denominator"}:row=[value["numerator"],value["denominator"]]
    else:raise ValueError("exact rational evidence required")
    need(type(row) is list and len(row)==2 and all(type(x) is str and len(x)<20000 for x in row)
         and re.fullmatch(r"-?(0|[1-9][0-9]*)",row[0]) and re.fullmatch(r"[1-9][0-9]*",row[1]),"rational strings")
    result=Fraction(int(row[0]),int(row[1]))
    need(str(result.numerator)==row[0] and str(result.denominator)==row[1],"reduced rational representation")
    return result


def rne(value,bits):
    """Exact readback of the MP gate's scalar rounding, not a kernel evaluation."""
    value=Fraction(value)
    if not value:return value
    sign=-1 if value<0 else 1;value=abs(value);n,d=value.numerator,value.denominator
    exponent=n.bit_length()-d.bit_length()
    if (n<(d<<exponent)) if exponent>=0 else ((n<<(-exponent))<d):exponent-=1
    shift=exponent-bits+1
    nn,dd=(n,d<<shift) if shift>=0 else (n<<(-shift),d)
    quotient,remainder=divmod(nn,dd)
    if 2*remainder>dd or (2*remainder==dd and quotient&1):quotient+=1
    return sign*(Fraction(quotient<<shift,1) if shift>=0 else Fraction(quotient,1<<(-shift)))


def numerical_gate(row,bits,tolerance,metric,deadline):
    check_time(deadline)
    need(type(row) is dict and set(row)=={"name","left","right","signed_difference","normalized_error",
         "metric","tested_error","tolerance","passed"} and type(row["name"]) is str,"complete scalar gate")
    left,right=mp_value(row["left"]),mp_value(row["right"])
    difference=rne(left-right,bits)
    normalized=rne(abs(difference)/max(Fraction(1),abs(left),abs(right)),bits)
    tested=abs(difference) if metric=="absolute" else normalized
    threshold=rne(Fraction(tolerance),bits)
    need(row["metric"]==metric and mp_value(row["signed_difference"])==difference
         and mp_value(row["normalized_error"])==normalized and mp_value(row["tested_error"])==tested
         and mp_value(row["tolerance"])==threshold,"saved scalar gate arithmetic differs")
    passed=tested<=threshold
    need(row["passed"] is passed,"saved scalar gate truth differs")
    return passed


def record_layout():
    rows=[]
    def add(name,phase,i,**fields):rows.append({"name":name,"phase":phase,"row_id":i,**fields})
    for i in range(24):add(f"cutoff_{i:03d}","cutoff",i)
    for i in range(24):add(f"primary_{i:03d}","primary",i)
    for i in ANCHORS:
        for label,bits in PRECISIONS:
            for j in range(5):add(f"bin_{i:03d}_{label:03d}_{j:02d}","positive_bin",i,precision_label=label,precision_bits=bits,bin_id=j)
        add(f"bin_summary_{i:03d}","bin_summary",i)
    for i in KINKS:
        for step in range(3):
            for kind in KINK_KINDS:add(f"kink_{i:03d}_{step:02d}_{kind}","kink",i,kind=kind,step_id=step)
    for i in range(12):
        for label,bits in PRECISIONS:add(f"stationary_mass_{i:03d}_{label:03d}","stationary_normalization",i,precision_label=label,precision_bits=bits)
        add(f"stationary_class_{i:03d}","stationary_classification",i)
    for i in range(2):
        for label,bits in PRECISIONS:
            for j in range(2):add(f"ordering_{i:03d}_{label:03d}_{j:02d}","ordered_killed_survival",i,precision_label=label,precision_bits=bits,order_id=j)
        add(f"ordering_summary_{i:03d}","ordering_summary",i)
    need(len(rows)==187,"fixed complete record matrix")
    return rows


def verify_records(worker,state,metadata,deadline,spec):
    layout=record_layout();completed=state["completed_records"]
    need(type(completed) is list and len(completed)==187,"all 187 published mathematical records")
    inventory={v["path"]:v for v in metadata["files"]};gates={};records={};cutoffs={}
    expected_primary=spec.primary_matrix();stationary=spec.stationary_matrix()
    def add(row,bits=None,tolerance=None,metric="normalized_max_1",boolean=None):
        name=row["name"];need(name not in gates,"duplicate numerical gate")
        if bits is None:
            need(set(row)=={"name","passed"} and row["passed"] is bool(boolean),"fixed boolean gate differs")
        else:numerical_gate(row,bits,tolerance,metric,deadline)
        gates[name]=row
    for slot,saved in zip(layout,completed):
        check_time(deadline);name=slot["name"];relative="records/"+name+".json"
        need(saved["record"]==name and saved["pin"]==inventory[relative],"published record order/identity")
        row,_=read_json(worker/relative,deadline,expected=saved["pin"],limit=OUTPUT_CAP)
        validate_lossless(row,deadline)
        need(row["schema"]==NUMERICAL_SCHEMA and all(row[k]==v for k,v in slot.items() if k!="name")
             and saved["passed"] is row["passed"] and type(row["passed"]) is bool,"record identity/pass field")
        phase=slot["phase"];i=slot["row_id"];local=[]
        def ng(g,b,t,m="normalized_max_1"):add(g,b,t,m);local.append(g["passed"])
        def bg(g,condition):add(g,boolean=condition);local.append(g["passed"])
        if phase=="cutoff":
            p=expected_primary[i]["parameters"]
            need(row["parameters"]==p.record() and row["kernel_evaluations"]==0 and row["chosen_from_outputs"] is False,"cutoff provenance")
            scheduled=spec.scheduled_parameters(expected_primary[i]);certs=row["certificates"]
            need(len(certs)==len(scheduled),"all prospective cutoff parameters")
            for (label,parameters),c in zip(scheduled,certs):
                need(c["name"]==label and c["parameters"]==parameters.record() and c["kernel_evaluations"]==0
                     and c["selected_from_term_values"] is False and c["analytic_strict_tail_target"]=="1e-40"
                     and type(c["cutoff"]) is int and 0<=c["cutoff"]<=96 and c["terms"]==c["cutoff"]+1
                     and c["root_bits"]==256 and exact(c["q"])==64 and exact(c["ratio_exponent_lower"])>=1
                     and exact(c["exponent_lower"])>=115,"stored parameter-only cutoff certificate")
            need(row["common_cutoff"]==max(c["cutoff"] for c in certs),"prospective common cutoff")
            cutoffs[i]=row["common_cutoff"]
        elif phase=="primary":
            need(row["parameters"]==expected_primary[i]["parameters"].record() and row["common_cutoff"]==cutoffs[i]
                 and set(row["precisions"])=={"80","160"},"nominal row parameters/precision")
            for label,bits in PRECISIONS:
                d=row["precisions"][str(label)];need(d["precision_bits"]==bits and len(d["density"])==30,"density matrix size")
                for v in d["density"]:ng(v["comparison"],bits,"1e-40")
                aggregate=d["count_and_gradient"]
                need(aggregate["cutoff"]==cutoffs[i] and len(aggregate["terms"])==cutoffs[i]+1,"full nominal positive series")
            need(len(row["density_precision"])==60 and len(row["aggregation_precision"])==7
                 and len(row["finite_differences"])==10,"complete point/gradient/FD matrix")
            for g in row["density_precision"]+row["aggregation_precision"]:ng(g,535,"1e-40")
            expected=[(field,j,step) for field in ("a","sigma","x","r","t") for j,step in enumerate(spec.FD_STEPS)]
            for fd,(field,j,step) in zip(row["finite_differences"],expected):
                need((fd["field"],fd["step_id"],exact(fd["exact_step"]))==(field,j,step)
                     and [v["sign"] for v in fd["signs"]]==[1,-1],"fixed finite-difference directions/steps/signs")
                for v in fd["signs"]:
                    need(v["parameters"]==expected_primary[i]["parameters"].shifted(field,v["sign"]*step).record()
                         and v["aggregation"]["cutoff"]==cutoffs[i],"same prospective cutoff at each perturbation")
                ng(fd["comparison"],535,"2e-7")
        elif phase=="positive_bin":
            p=expected_primary[i]["parameters"];lo,hi=spec.bins(p)[slot["bin_id"]]
            need(exact(row["fixed_lower"])==lo and (row["fixed_upper"] is None if hi is None else exact(row["fixed_upper"])==hi)
                 and row["common_cutoff"]==cutoffs[i] and row["positive_quadrature"]["maxdegree"]==6
                 and row["rigorous_outward_integral_bound"] is False,"fixed bin, degree and integral scope")
            ng(row["comparison"],slot["precision_bits"],"1e-12")
        elif phase=="bin_summary":
            for label,bits in PRECISIONS:ng(row["precisions"][str(label)]["mass_gate"],bits,"1e-11","absolute")
            need(len(row["precision_checks"])==5,"all five bin precision checks")
            for g in row["precision_checks"]:ng(g,535,"1e-12")
            local.extend(records[f"bin_{i:03d}_{label:03d}_{j:02d}"]["passed"] for label,_ in PRECISIONS for j in range(5))
        elif phase=="kink":
            need(exact(row["exact_step"])==spec.KINK_STEPS[slot["step_id"]] and row["common_cutoff"]==cutoffs[i],"fixed kink step/cutoff")
            if slot["kind"]=="fixed_bin_reset_parameter":
                need([exact(v) for v in row["fixed_bin"]]==[Fraction(0),expected_primary[i]["parameters"].r]
                     and row["bin_derivative_infinite_tail_certified_at_1e_minus40"] is False,"nominal fixed bin and derivative-tail scope")
            ng(row["comparison"],535,"1e-3")
        elif phase=="stationary_normalization":
            need(row["parameters"]==stationary[i]["parameters"].record() and row["integral"]["maxdegree"]==6,"fixed stationary normalization")
            ng(row["comparison"],slot["precision_bits"],"1e-12","absolute")
        elif phase=="stationary_classification":
            need(len(row["powers"])==3 and row["parameters"]==stationary[i]["parameters"].record(),"all fixed stationary powers")
            p=stationary[i]["parameters"]
            for item,power in zip(row["powers"],stationary[i]["powers"]):
                expected="FINITE" if power==0 or p.a+p.sigma*p.sigma*power/2<0 else "INFINITE"
                need(exact(item["exact_power"])==power and item["exact_expected_classification"]==expected,"exact stationary classification")
                bg(item["classification_gate"],all(v["classification"]==expected for v in item["precisions"].values()))
        elif phase=="ordered_killed_survival":
            need(row["cutoff_or_reset_count_called"] is False and row["integral"]["maxdegree"]==6,"ordered killed-only integral scope")
        elif phase=="ordering_summary":
            need(len(row["precision_checks"])==len(row["order_checks"])==2,"complete ordered integral comparisons")
            for g in row["precision_checks"]:ng(g,535,"1e-12")
            for item in row["order_checks"]:bg(item["gate"],mp_value(item["first_minus_reverse"])>0)
        else:raise ValueError("unknown fixed phase")
        need(row["passed"] is all(local),"record conjunction differs")
        records[name]=row
    need(len(gates)==3485 and state["gate_count"]==3485,"all fixed scalar/boolean gate count")
    failed={name:row for name,row in gates.items() if not row["passed"]}
    need(type(state["failed_gates"]) is list and len(state["failed_gates"])==len(failed)
         and {r["name"]:r for r in state["failed_gates"]}==failed,"retained complete failed-gate records")
    return {"passed":not failed,"records":187,"gates":len(gates),"failed_gate_names":list(failed),
            "saved_scalar_arithmetic_rechecked_with_Fraction":True,"new_kernel_calls":0,
            "quadrature_error_enclosure_claimed":False}


def inspect_worker(out,candidate,plan,manifest_sha,plan_sha,deadline,spec):
    root=out/"worker"
    result,rpin=read_json(root/"RESULT.json",deadline,limit=OUTPUT_CAP)
    metadata,mpin=read_json(root/"METADATA.json",deadline,limit=OUTPUT_CAP)
    completion,cpin=read_json(root/"COMPLETION.json",deadline,limit=OUTPUT_CAP)
    need(result["schema"]==RESULT_SCHEMA and metadata["schema"]=="hcsn-reset-kernel-metadata-v1"
         and completion["schema"]=="hcsn-reset-kernel-completion-v1","complete reset output schemas")
    result_pin={"path":"RESULT.json",**rpin};metadata_pin={"path":"METADATA.json",**mpin}
    need(metadata["result"]==completion["result"]==result_pin and completion["metadata"]==metadata_pin,
         "final immutable RESULT/METADATA chain")
    for obj in (metadata,completion):
        need(obj["source_manifest_sha256"]==manifest_sha and obj["plan_sha256"]==plan_sha,"source/plan final identity")
    need(result["plan"]["sha256"]==plan_sha and result["budget"]==BUDGET
         and result["source_unchanged"] is True and result["runtime_unchanged"] is True
         and result["artifact_passed"] is True and result["old_experiments_or_failures_overridden"] is False,
         "worker completion/source/runtime scope")
    need(result["source_before"]==result["source_after"] and result["source_before"]["passed"] is True
         and result["source_before"]["runtime_file_count"]==8,"source before/after")
    expected_runtime=hashlib.sha256(canonical(plan["runtime_contract"])).hexdigest()
    for key in ("runtime_before","runtime_after"):
        need(result[key]["passed"] is True and result[key]["identity"]==expected_runtime
             and result[key]["kernel_evaluations_by_verifier"]==result[key]["package_installations"]==0,"runtime before/after")
    need(result["runtime_after"]["backend_observed"]=="python","actual pure-Python backend")
    state=result["qualification"]
    need(state["schema"]==NUMERICAL_SCHEMA and state["phase"]=="complete" and state["current"] is None
         and set(state["counts"])==set(EXPECTED_COUNTS),"complete qualification state")
    for key,count in EXPECTED_COUNTS.items():
        need(state["counts"][key]=={"attempted":count,"completed":count,"expected":count},"actual attempted/completed count: "+key)
    need(state["counts_passed"] is True and all(state[k]==0 for k in ("neural_forward","new_backward","optimizer_steps","random_draws","heldout_records")),"fixed no-model call domain")
    layout=record_layout();record_paths={"records/"+v["name"]+".json" for v in layout}
    expected_metadata=record_paths|{"RUNTIME_BEFORE.json","RESULT.json"}
    need(metadata["records_complete"] is True and metadata["published_file_count"]==189
         and len(metadata["files"])==189 and {v["path"] for v in metadata["files"]}==expected_metadata
         and metadata["pending_writes"]==[] and metadata["physical_cap_bytes"]==OUTPUT_CAP
         and metadata["allowed_additional_files"]==["METADATA.json","COMPLETION.json"],"complete immutable file inventory")
    actual,total=actual_inventory(root,deadline);by_path={v["path"]:v for v in actual}
    need(len(actual)==191 and set(by_path)==expected_metadata|{"METADATA.json","COMPLETION.json"},"all actual files, no hidden/partial output")
    need(all(by_path[v["path"]]==v for v in metadata["files"]),"actual every-file byte identity")
    published=sum(v["bytes"] for v in metadata["files"])
    need(metadata["published_bytes"]==metadata["charged_bytes_upper_bound"]==published
         and result["artifact_check_before_result"]=={"passed":True,"file_count":188,
         "bytes":published-rpin["bytes"],"charged_bytes_upper_bound":published-rpin["bytes"],"pending_writes":0},"byte ledger and pre-result publication")
    runtime_record,_=read_json(root/"RUNTIME_BEFORE.json",deadline,expected=by_path["RUNTIME_BEFORE.json"])
    need(runtime_record["source"]==result["source_before"] and runtime_record["runtime_before_import"]==result["runtime_before"]
         and runtime_record["runtime_after_import"]["identity"]==expected_runtime
         and runtime_record["runtime_after_import"]["backend_observed"]=="python","runtime import record")
    evidence=verify_records(root,state,metadata,deadline,spec)
    passed=evidence["passed"]
    need(state["passed"] is passed and result["passed"] is passed and result["scientific_passed"] is passed
         and completion["passed"] is passed and completion["complete_publication"] is True
         and result["status"]==completion["status"]==("COMPLETE" if passed else "COMPLETE_WITH_FAILURES"),"complete scientific conjunction")
    for clock in (runtime_record["clock"],result["clock_before_result"],metadata["clock_before_metadata"],completion["clock_before_final_receipt"]):
        need(clock["work_deadline_monotonic"]==MONOTONIC_START+120
             and clock["cooperative_deadline_monotonic"]==MONOTONIC_START+150
             and clock["work_seconds_remaining"]>0 and clock["cooperative_seconds_remaining"]>0,"publication within parent work/cooperative deadline")
    return {"complete_publication":True,"artifact_passed":True,"scientific_passed":passed,
            "worker_passed":passed,"worker_status":result["status"],"primary_result":rpin,"primary_metadata":mpin,
            "completion":cpin,"physical_files":actual,"worker_physical_bytes":total,"physical_file_count":191,
            "qualification_readback":evidence,"actual_counts":state["counts"],
            "resources_are_worker_requested_not_cgroup_observations":True}


def resource_gate(plan,deadline):
    check_time(deadline);paths=plan["resource_paths"]
    need(set(paths)=={"TMPDIR","TMP","TEMP","XDG_CACHE_HOME"},"explicit resource environment")
    for key,value in paths.items():
        p=pathlib.Path(value);s=p.lstat()
        need(p.is_absolute() and p.resolve(strict=True)==p and stat.S_ISDIR(s.st_mode)
             and s.st_uid==os.getuid() and stat.S_IMODE(s.st_mode)==0o700 and os.environ.get(key)==value,"private resource path")
    import tempfile
    need(tempfile.gettempdir()==paths["TMPDIR"],"actual tempfile path")
    entries=[s.split(":",2)[2] for s in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if s.startswith("0::")]
    need(len(entries)==1,"one actual cgroup v2")
    cgroup=pathlib.Path("/sys/fs/cgroup")/entries[0].lstrip("/")
    cpu=(cgroup/"cpu.max").read_text().strip();memory=(cgroup/"memory.max").read_text().strip();parts=cpu.split()
    need(len(parts)==2 and parts[0].isdigit() and parts[1].isdigit() and int(parts[0])==int(parts[1])>0,
         "actual one CPU quota")
    need(memory==str(1024**3),"actual one GiB memory limit")
    return {"cpu.max":cpu,"memory.max":memory,"resource_paths":paths,"cgroup_path":str(cgroup),
            "observed_by_supervisor":True}


def main():
    parser=argparse.ArgumentParser()
    for name in ("candidate","manifest-sha256","output","plan","plan-sha256"):parser.add_argument("--"+name,required=True)
    args=parser.parse_args();stop=START+175;kill_by=START+177;final_stop=START+179.5
    candidate=pathlib.Path(args.candidate).resolve();out=pathlib.Path(args.output).resolve()
    created=False;child=None;anchor=None;pidfd=None;handles=[]
    receipt={"schema":SUP_SCHEMA,"passed":False,"scientific_passed":False,"complete_publication":False,
             "budget":BUDGET,"term_target_seconds":175,"kill_target_seconds":177,"final_control_target_seconds":179.5,
             "timed_out":False,"actions":[],"source_manifest_sha256":args.manifest_sha256,
             "plan_sha256":args.plan_sha256,"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
             "new_MP_kernel_calls":0,"model_calls":0,"backward":0,"training":0,
             "python_startup_before_first_timestamp_unmeasured":True,"authoritative_H_terminal_still_required":True}
    def expire(_signum,_frame):raise ParentDeadline("parent final-control deadline")
    signal.signal(signal.SIGALRM,expire);signal.setitimer(signal.ITIMER_REAL,max(.001,final_stop-time.perf_counter()))
    try:
        claim_output(out);created=True;dump_new(out/"START.json",receipt);fsync_directory(out)
        plan,plan_pin=read_json(args.plan,final_stop,limit=2*1024**2)
        need(plan_pin["sha256"]==args.plan_sha256 and plan["schema"]==PLAN_SCHEMA
             and plan["candidate"]==str(candidate) and plan["output"]==str(out) and plan["budget"]==BUDGET,
             "actual prospective reset plan/CLI")
        controls_before=control_inventory(plan,final_stop)
        sources_before=runtime_inventory(candidate,plan,args.manifest_sha256,final_stop)
        receipt["resource_enforcement"]=resource_gate(plan,final_stop)
        sys.path.insert(0,str(candidate))
        import reset_runtime as runtime
        import qualification_spec as spec
        need(spec.BUDGET==BUDGET and list(map(list,spec.PRECISIONS))==plan["precisions"]==[[80,269],[160,535]]
             and spec.SCHEMA==plan["specification_schema"] and spec.logical_counts()==plan["logical_counts"],"fixed specification interface")
        for name,module in tuple(sys.modules.items()):
            if name.startswith("reset_") or name=="qualification_spec":
                need(pathlib.Path(module.__file__).resolve()==candidate/(name+".py") and name+".py" in FIXED_SOURCES,"actual source-bound import")
        runtime_before=runtime.verify_runtime(plan,check_time=lambda:check_time(final_stop),module=None)
        receipt["runtime_before"]=runtime_before
        cmd=[sys.executable,"-B","-u",str(candidate/"reset_worker.py"),"--plan",args.plan,"--plan-sha256",args.plan_sha256,
             "--manifest-sha256",args.manifest_sha256,"--output",str(out/"worker"),
             "--deadline-monotonic",repr(MONOTONIC_START+120),"--cooperative-deadline-monotonic",repr(MONOTONIC_START+150)]
        receipt["command"]=cmd;check_time(START+120)
        for name in ("stdout.log","stderr.log"):
            fd=os.open(out/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);handles.append(os.fdopen(fd,"wb"))
        child=subprocess.Popen(cmd,stdout=handles[0],stderr=handles[1],start_new_session=True,cwd=str(candidate))
        try:
            anchor=stat_identity(child.pid)
            need(anchor["pgrp"]==child.pid and anchor["sid"]==child.pid and anchor["uid"]==os.getuid(),"owned child group identity")
            receipt["child_identity"]=anchor
        except BaseException:
            anchor=None;receipt["child_group_identity_unconfirmed"]=True
            receipt["direct_child_cleanup"]=stop_unverified_child(child,kill_by);raise
        if hasattr(os,"pidfd_open"):pidfd=os.pidfd_open(child.pid,0)
        dump_new(out/"CHILD_STARTED.json",receipt);fsync_directory(out)
        try:child.wait(timeout=max(.001,stop-time.perf_counter()))
        except subprocess.TimeoutExpired:
            receipt["timed_out"]=True;receipt["remaining_owned_group"]=stop_owned(child,anchor,kill_by,receipt["actions"])
        else:receipt["remaining_owned_group"]=stop_owned(child,anchor,kill_by,receipt["actions"]) if own_members(anchor) else []
        receipt["returncode"]=child.poll();check_time(final_stop)
        artifact=inspect_worker(out,candidate,plan,args.manifest_sha256,args.plan_sha256,final_stop,spec);receipt.update(artifact)
        sources_after=runtime_inventory(candidate,plan,args.manifest_sha256,final_stop)
        controls_after=control_inventory(plan,final_stop)
        _,plan_after=read_json(args.plan,final_stop,expected=plan_pin,limit=2*1024**2)
        runtime_after=runtime.verify_runtime(plan,check_time=lambda:check_time(final_stop),module=None)
        receipt["source_unchanged"]=sources_before==sources_after
        receipt["control_unchanged"]=controls_before==controls_after
        receipt["runtime_after"]=runtime_after
        receipt["runtime_unchanged"]=runtime_before["identity"]==runtime_after["identity"]
        receipt["passed"]=bool(artifact["complete_publication"] and artifact["scientific_passed"] and artifact["worker_passed"]
             and receipt["source_unchanged"] and receipt["control_unchanged"] and receipt["runtime_unchanged"]
             and receipt["returncode"]==0 and not receipt["timed_out"] and not receipt.get("remaining_owned_group")
             and not receipt.get("child_group_identity_unconfirmed"))
    except BaseException as error:
        receipt["passed"]=False;receipt["exception"]={"type":type(error).__name__,"message":str(error),
             "traceback":"".join(traceback.format_exception(error))[-6000:]}
    finally:
        if child is not None and child.poll() is None:
            try:
                if anchor is None:
                    receipt["child_group_identity_unconfirmed"]=True
                    receipt["direct_child_cleanup"]=stop_unverified_child(child,kill_by)
                else:receipt["remaining_owned_group"]=stop_owned(child,anchor,kill_by,receipt["actions"])
            except BaseException as error:receipt["cleanup_error"]={"type":type(error).__name__,"message":str(error)}
        if pidfd is not None:os.close(pidfd)
        for handle in handles:
            try:handle.flush();os.fsync(handle.fileno());handle.close()
            except BaseException:pass
        if created:
            receipt["no_worker_files_deleted"]=True;receipt["partial_files_preserved"]=True
            receipt["parent_wall_before_final_control"]=time.perf_counter()-START
            receipt["passed"]=bool(receipt["passed"] and time.perf_counter()<final_stop)
            receipt["status"]="COMPLETE" if receipt["passed"] else "PARTIAL_OR_FAILED"
            receipt["final_small_receipt_tail_unmeasured"]=True
            try:
                check_time(final_stop)
                rows,total=actual_inventory(out,final_stop)
                raw=(json.dumps(receipt,indent=2,allow_nan=False)+"\n").encode()
                need(len(raw)<=128*1024 and total+len(raw)<=OUTPUT_CAP,"whole output including supervisor cap")
                exclusive(out/"SUPERVISOR.json",raw);fsync_directory(out);check_time(final_stop)
            except BaseException as error:
                receipt["passed"]=False;receipt["supervisor_publication_error"]={"type":type(error).__name__,"message":str(error)}
        compact={k:receipt.get(k) for k in ("schema","status","passed","scientific_passed","complete_publication","returncode","timed_out","primary_result","primary_metadata","completion","parent_wall_before_final_control","exception","supervisor_publication_error")}
        print(json.dumps(compact,allow_nan=False),flush=True);signal.setitimer(signal.ITIMER_REAL,0)
    return 0 if receipt["passed"] else 2


if __name__=="__main__":
    raise SystemExit(main())
