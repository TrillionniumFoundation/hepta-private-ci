"""Two fixed terminal target LP calls and one analytic zero-resource control."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import types
import warnings
ARMS = ("mean","ndu","resource")
OPTIONS = dict(maxiter=10000,time_limit=4.0,presolve=True,
               dual_feasibility_tolerance=1e-10,primal_feasibility_tolerance=1e-10,
               simplex_dual_edge_weight_strategy="steepest-devex",disp=False,
               threads=1,parallel=False,small_matrix_value=1e-12)
FORWARDED = dict(threads=1,parallel=False,small_matrix_value=1e-12)
WRAPPERS = {
    "optimize/_linprog_highs.py": (17142,"e3dd49b7bf9809018a3346109d681d32961854a67cb4100f0c509d5fdfb5bc63"),
    "optimize/_highspy/_highs_wrapper.py": (11294,"c15a943a0985bf716d84b93719d0b2f572e698373655ab0258614b4b2ab67303")}
CERT_PIN = (10256,"784d85692e49db519363d81b83dbb98b76ae6940951f1562e3981ed664b5fda6")
START = time.monotonic()
FILES, READS, PROGRESS = [], {}, {"solver_calls":0}
OUTPUT = None
PUBLISHING = False

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def check():
    need(time.process_time() <= (40 if PUBLISHING else 35)
         and time.monotonic()-START <= (60 if PUBLISHING else 50), "finite child CPU/wall budget")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")

def parse(raw):
    def unique(pairs):
        answer = {}
        for k,v in pairs:
            need(k not in answer,"duplicate JSON key")
            answer[k] = v
        return answer
    return json.loads(raw,object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def read(path, size=None, digest=None):
    check()
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts and path.resolve() == path,"canonical child input")
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= 2 << 20,"bounded complete child input")
        raw = stream.read((2 << 20)+1)
        after = os.fstat(stream.fileno())
    identity = lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    need(identity(before)==identity(after) and len(raw)==before.st_size,"stable child input")
    need((size is None or len(raw)==size) and (digest is None or sha(raw)==digest),"whole child pin")
    record = dict(path=str(path),bytes=len(raw),sha256=sha(raw))
    need(READS.setdefault(str(path),record)==record,"unchanged child input")
    return raw

def write(name,value):
    check()
    raw = canonical(value)
    need(OUTPUT is not None and "/" not in name and len(raw)<=2 << 20
         and sum(x["bytes"] for x in FILES)+len(raw)<=8 << 20,"bounded child output")
    path = OUTPUT/name
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(path.read_bytes()==raw,"whole child output readback")
    item = dict(name=name,bytes=len(raw),sha256=sha(raw))
    FILES.append(item)
    return item

def exponent(values):
    maximum = max(map(abs,values),default=0.0)
    need(math.isfinite(maximum),"finite scaling magnitude")
    if maximum==0:
        return 0
    mantissa, power = math.frexp(maximum)
    power -= int(mantissa==0.5)
    need(-1074 <= power <= 1023,"bounded exact dyadic divisor")
    return power

def as_vector(value,count):
    if value is None:
        return None
    numbers = [float(x) for x in value]
    return numbers if len(numbers)==count and all(math.isfinite(x) for x in numbers) else None

def hexes(values):
    return [x.hex() for x in values]

def cleanup(numbers,A,d,v):
    """One directed cleanup; no additional LP, search, or hard evaluation."""
    raw = [F.from_float(numbers[i]-numbers[48+i]) for i in range(48)]
    total = sum(map(abs,raw),F(0))
    alpha = F(1) if total<=1 else 1/total
    for row,bound in zip(A,d):
        check()
        value = sum((a*c for a,c in zip(row,raw)),F(0))
        if value<bound:
            alpha = min(alpha,F(0) if bound==0 else bound/value)
    alpha = min(F(1),max(F(0),alpha))
    if alpha<1:
        alpha *= 1-F(1,1 << 40)
    coefficients = []
    for value in raw:
        target = value*alpha
        magnitude = float(abs(target))
        need(math.isfinite(magnitude),"finite cleanup word")
        if F.from_float(magnitude)>abs(target):
            magnitude = math.nextafter(magnitude,0.0)
        coefficients.append(math.copysign(magnitude,float(value)))
    rational = tuple(F.from_float(x) for x in coefficients)
    residuals = [sum((a*c for a,c in zip(row,rational)),F(0))-bound for row,bound in zip(A,d)]
    gain = sum((a*c for a,c in zip(v,rational)),F(0))
    admissible = sum(map(abs,rational),F(0))<=1 and min(residuals)>=0 and gain>=0
    return coefficients,dict(alpha=[str(alpha.numerator),str(alpha.denominator)],
                             finite_original_candidate=True,exact_original_model_admissible=admissible,
                             one_cleanup_pass=True,additional_LP_calls=0,
                             original_coefficient_f64=[float(x).hex() for x in raw],
                             minimum_residual=[str(min(residuals).numerator),str(min(residuals).denominator)],
                             gain=[str(gain.numerator),str(gain.denominator)])

def solve(data):
    import numpy as np
    import scipy
    from scipy.optimize import linprog
    need(sys.version_info[:3]==(3,12,3) and sys.byteorder=="little"
         and scipy.__version__=="1.17.0" and np.__version__=="1.26.4"
         and "torch" not in sys.modules, "fixed isolated numerical environment")
    wrappers = []
    for relative,(size,digest) in WRAPPERS.items():
        path = Path(scipy.__file__).resolve().parent/relative
        raw = read(path,size,digest)
        wrappers.append(dict(path=str(path),bytes=len(raw),sha256=sha(raw)))
    need(data["schema"]=="terminal-common-theta-target-linear-system.v1"
         and data["elastic_variable_present"] is False
         and len(data["matrix_f64"])==96 and len(data["quality_rows"])==96
         and data["terminal_collection_sha256"]==
         "94ee7c47cd9367c0dcbc4841b3691aa79b00dfadd9bcf7c15a49b463d67dd515"
         and data["policy_frozen_to_thetaF"] is True and data["update_free_words"]==535088
         and data["legacy_quality_family"]=="legacy_fixed_mass_terminal"
         and data["fine64_rows_are_continuous_proposals_only"] is True
         and data["actual_96_counts_membership_gates_required"] is True,
         "fixed signed no-elastic common model")
    A = [[float.fromhex(x) for x in row] for row in data["matrix_f64"]]
    need(all(len(row)==48 and all(math.isfinite(x) for x in row) for row in A),
         "complete finite 96 by 48 represented matrix")
    d = [F(int(row["signed_deficit"][0]),int(row["signed_deficit"][1]))
         for row in data["quality_rows"]]
    upper = [float.fromhex(row["upper_deficit_f64"]) for row in data["quality_rows"]]
    need(all(-1<=x<=0 for x in d) and all(math.isfinite(x) for x in upper),
         "common feasible seed signed deficits")
    exponents = [exponent(row+[bound]) for row,bound in zip(A,upper)]
    data["row_divisor_exponents"] = exponents
    row_values = [[math.ldexp(x,-e) for x in row] for row,e in zip(A,exponents)]
    rhs = [-math.ldexp(x,-e) for x,e in zip(upper,exponents)]+[1.0]
    matrix = np.array([[-x for x in row]+row for row in row_values]+[[1.0]*96],dtype=np.float64)
    need(matrix.shape==(97,96) and np.isfinite(matrix).all()
         and all(math.isfinite(x) for x in rhs), "complete target numerical operands")
    small = int(((np.abs(matrix)>0)&(np.abs(matrix)<1e-12)).sum())
    rational_A = [tuple(F.from_float(x) for x in row) for row in A]
    need([row["arm"] for row in data["arms"]]==list(ARMS), "all fixed three arms")
    cases, originals = [], []
    for ordinal,case in enumerate(data["arms"]):
        check()
        vector = [float.fromhex(x) for x in case["objective_f64"]]
        need(len(vector)==48 and all(math.isfinite(x) for x in vector), "whole arm objective")
        if case["arm"]=="resource":
            need(all(x==0 for x in vector), "actual fixed-law resource contractions are all zero")
            analytic_pin=write("ANALYTIC_resource.json",dict(
                schema="terminal-resource-analytic-zero.v1",arm="resource",
                objective_f64=case["objective_f64"],represented_optimum_interval=[["0","1"],["0","1"]],
                fixed_zero_coefficient_words=48,actual_LP_calls=0,
                zero_is_structural_not_solver_failure=True,hard_candidate_gates_still_required=True))
            cases.append(dict(arm="resource",objective_f64=case["objective_f64"],
                              objective_divisor_exponent=0,candidate_available=False,
                              coefficient_f64le_hex=None,quality_marginal_f64=None,
                              explicit_zero_reference=True,analytic_zero_reference=True,
                              numerical_original=None,analytic_original=analytic_pin))
            originals.append(analytic_pin)
            PROGRESS["completed_arm_records"]=len(cases)
            continue
        power = exponent(vector)
        scaled = [math.ldexp(x,-power) for x in vector]
        objective = np.array([-x for x in scaled]+scaled,dtype=np.float64)
        PROGRESS.update(arm=case["arm"],solver_calls=ordinal+1)
        cpu, wall = time.process_time(),time.monotonic()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = linprog(objective,A_ub=matrix,b_ub=np.array(rhs,dtype=np.float64),
                             bounds=[(0,None)]*96,method="highs-ds",options=dict(OPTIONS))
        warning_rows = [dict(category=w.category.__name__,message=str(w.message)) for w in caught]
        expected = "Unrecognized options detected: "+str(FORWARDED)+". These will be passed to HiGHS verbatim."
        valid_options = warning_rows==[dict(category="OptimizeWarning",message=expected)]
        numbers = as_vector(getattr(result,"x",None),96)
        section = getattr(result,"ineqlin",None)
        marginals = as_vector(None if section is None else getattr(section,"marginals",None),97)
        candidate = int(result.status)==0 and bool(result.success) and valid_options and numbers is not None
        cleanup_record,coefficients = None,None
        if candidate:
            coefficients,cleanup_record = cleanup(numbers,rational_A,d,[F.from_float(x) for x in vector])
            candidate = cleanup_record["exact_original_model_admissible"]
        numerical = dict(arm=case["arm"],status=int(result.status),success=bool(result.success),
                         message=str(result.message),nit=int(result.nit or 0),options=dict(OPTIONS),
                         warning_rows=warning_rows,valid_option_forwarding=valid_options,
                         raw_split_coefficients_f64=None if numbers is None else hexes(numbers),
                         quality_and_L1_marginals_f64=None if marginals is None else hexes(marginals),
                         raw_fun=None if result.fun is None else float(result.fun).hex(),
                         call_cpu_seconds=time.process_time()-cpu,call_wall_seconds=time.monotonic()-wall,
                         scaled_small_nonzero_entries=small,cleanup=cleanup_record,
                         original_termination_preserved=True)
        numerical_pin = write("NUMERICAL_"+case["arm"]+".json",numerical)
        cases.append(dict(arm=case["arm"],objective_f64=case["objective_f64"],
                          objective_divisor_exponent=power,candidate_available=bool(candidate),
                          coefficient_f64le_hex=struct.pack("<48d",*coefficients).hex() if candidate else None,
                          quality_marginal_f64=hexes(marginals[:96]) if marginals is not None else None,
                          explicit_zero_reference=not candidate,analytic_zero_reference=False,
                          numerical_original=numerical_pin,analytic_original=None))
        originals.append(numerical_pin)
        PROGRESS["completed_arm_records"]=len(cases)
        check()
    need(PROGRESS["solver_calls"]==2 and PROGRESS["completed_arm_records"]==3,
         "two fixed actual LPs and one analytic zero control; no retry")
    data["arms"] = cases
    data["solver_options"] = dict(OPTIONS)
    return data,dict(calls=2,analytic_resource_zero_controls=1,shape=[97,96],
                      split_variables_nonnegative=True,
                     quality_zero_rows_retained=True,small_scaled_entries=small,
                     official_wrapper_pins=wrappers,arm_originals=originals)

def main():
    global OUTPUT,PUBLISHING
    parser = argparse.ArgumentParser()
    parser.add_argument("--input",required=True)
    parser.add_argument("--input-sha256",required=True)
    args = parser.parse_args()
    outcome,code = None,1
    def alarm(_sig,_frame):
        raise RuntimeError("bounded target child alarm")
    signal.signal(signal.SIGALRM,alarm)
    signal.signal(signal.SIGXCPU,alarm)
    signal.setitimer(signal.ITIMER_REAL,50)
    resource.setrlimit(resource.RLIMIT_CPU,(40,41))
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    try:
        input_path = Path(args.input)
        cfg = parse(read(input_path,digest=args.input_sha256))
        root = Path(cfg["task_root"])
        need(root.is_absolute() and root.resolve()==root
             and input_path==root/"actual_one"/"target_lp_request"/"INPUT.json",
             "exclusive current task child request")
        need(cfg["schema"]=="terminal-common-theta-target-child-input.v1"
             and cfg["private_tmp"]==str(root/"tmp")
             and os.environ.get("TMPDIR")==cfg["private_tmp"], "inherited private solver TMPDIR")
        temporary=Path(cfg["private_tmp"])
        info=temporary.lstat()
        need(temporary.resolve()==temporary and stat.S_ISDIR(info.st_mode)
             and info.st_uid==os.geteuid() and stat.S_IMODE(info.st_mode)==0o700,
             "owned solver temporary directory before SciPy import")
        import tempfile
        tempfile.tempdir=None
        need(Path(tempfile.gettempdir())==temporary, "solver temporary library uses private directory")
        OUTPUT = root/"actual_one"/"target_lp_child"
        OUTPUT.mkdir(exist_ok=False)
        source = cfg["source"]
        need(Path(source["path"])==Path(__file__).absolute(),"actual child source")
        read(source["path"],source["bytes"],source["sha256"])
        need(sorted(os.sched_getaffinity(0))==cfg["cpu_affinity"]
             and os.getpriority(os.PRIO_PROCESS,0)==15,"same single CPU/nice as parent")
        entries = Path("/proc/self/cgroup").read_text("ascii").splitlines()
        cgroup = [line[3:] for line in entries if line.startswith("0::")]
        need(len(cgroup)==1,"one cgroup")
        directory = Path("/sys/fs/cgroup")/cgroup[0].lstrip("/")
        need(str(directory)==cfg["parent_cgroup_directory"]
             and (directory/"memory.max").read_text().strip()=="2147483648"
             and (directory/"memory.swap.max").read_text().strip()=="0"
             and (directory/"cpu.max").read_text().strip()=="100000 100000",
             "same finite original parent resource envelope")
        for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
            need(os.environ.get(name)=="1","fixed single-thread library environment")
        model_pin = cfg["model"]
        data = parse(read(model_pin["path"],model_pin["bytes"],model_pin["sha256"]))
        final,report = solve(data)
        cert_path = root/"source"/"certify_target_objectives.py"
        cert_raw = read(cert_path,*CERT_PIN)
        module = types.ModuleType("certify_target_objectives")
        exec(compile(cert_raw,str(cert_path),"exec"),module.__dict__)
        certified = module.certify_three(final,check)
        final_pin = write("FINAL_LINEAR_SYSTEM.json",final)
        proof_pin = write("PRIMAL_DUAL.json",certified)
        for item in tuple(READS.values()):
            read(item["path"],item["bytes"],item["sha256"])
        outcome = dict(schema="terminal-common-theta-target-child-result.v1",status="complete",
                       model=cfg["model"],final_system=final_pin,primal_dual=proof_pin,
                       report=report,seed_checkpoint_sha256=data["seed_checkpoint_sha256"],
                       no_model_codec_or_VJP_imports=True,
                       numerical_success_not_hard_quality_or_objective_success=True)
        code = 0
    except Exception as error:
        outcome = dict(schema="terminal-common-theta-target-child-result.v1",status="failed",
                       error=str(error),traceback=traceback.format_exc()[-12000:],progress=PROGRESS,
                       scientific_completion=False)
    finally:
        PUBLISHING = True
        signal.setitimer(signal.ITIMER_REAL,max(0.01,60-(time.monotonic()-START)))
        try:
            if OUTPUT is not None:
                result_pin = write("RESULT.json",outcome)
                manifest = write("MANIFEST.json",dict(files=list(FILES),result=result_pin,
                                                      exit_code=code,progress=PROGRESS))
                print(canonical(dict(status=outcome["status"],result=result_pin,manifest=manifest)).decode(),flush=True)
            else:
                print(canonical(outcome).decode(),flush=True)
        except Exception as error:
            print(json.dumps(dict(publication_failed=str(error),original_exit=code)),flush=True)
            code = code or 1
        signal.setitimer(signal.ITIMER_REAL,0)
    return code

if __name__=="__main__":
    raise SystemExit(main())
