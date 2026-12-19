#!/usr/bin/python3.12
"""Exact finite-tree error composition: fixed arithmetic fixtures, no critic/model execution."""
import copy, hashlib, json, os, platform, re, resource, signal, stat, sys, time, traceback
from fractions import Fraction as F
from pathlib import Path

ROOT = Path.cwd() / "finite_ndu_residual_originals_v1"
START = time.monotonic()
TOTAL, FILES, CREATED = 0, {}, False
CAP, RESERVE, MAX_BITS = 1 << 20, 64 << 10, 1024
BIND_KEYS = ("query", "objective", "critic_checkpoint", "model", "driver", "noise", "lifting", "policy_class", "boundary", "grid")
ASSUMPTIONS = ("monotone", "Lipschitz", "same_domain", "concatenation", "boundary_covered",
               "uniform_operator_error", "selected_feasible", "initial_simultaneous_coverage")
REPORT = {"schema": "hepta.finite-ndu-residual-composer.colab-reference.v1", "passed": False,
          "checks": 0, "cases": [], "active": None, "error": None, "candidate_operations": 0,
          "RNG_calls": 0, "model_calls": 0, "critic_calls": 0, "root_calls": 0,
          "global_NDU_or_model_claim": False, "owner_authorized": False,
          "composition_proof": "ede6eb63fba6fe03c3bdd53f271d8b64962bb329",
          "scope": "fixed synthetic rational composition; assumptions are not authenticated"}

class DomainError(ValueError): pass
class Limit(RuntimeError): pass

def need(ok, message):
    REPORT["checks"] += 1
    if not ok: raise RuntimeError(message)

def tick():
    if time.monotonic() - START >= 20: raise Limit("shared_wall_checkpoint")
    REPORT["candidate_operations"] += 1
    if REPORT["candidate_operations"] > 4096: raise Limit("shared_operation_limit")

def rational(value, name):
    if value is None: return None
    if type(value) is not list or len(value) != 2: raise DomainError("rational_pair:" + name)
    for s in value:
        if type(s) is not str or len(s) > 78 or re.fullmatch(r"0|[1-9][0-9]*", s) is None:
            raise DomainError("nonnegative_decimal:" + name)
    n, d = map(int, value)
    if d == 0 or max(n.bit_length(), d.bit_length()) > 256:
        raise DomainError("rational_domain:" + name)
    return F(n, d)

def bounded(x):
    if x is not None and max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise Limit("retained_fraction_bits")
    return x

def add(*values):
    tick()
    if any(x is None for x in values): return None
    return bounded(sum(values, F(0)))

def multiply(a, b):
    tick()
    if a is None or b is None: return None
    return bounded(a * b)

def binding(value):
    if type(value) is not dict or set(value) != set(BIND_KEYS):
        raise DomainError("binding_fields")
    if any(type(v) is not str or re.fullmatch("[0-9a-f]{64}", v) is None for v in value.values()):
        raise DomainError("binding_digest")
    return value

def compose(data):
    tick()
    fields = {"schema", "binding", "steps", "terminal", "class_gap", "assumptions", "tolerance"}
    if type(data) is not dict or set(data) != fields or data["schema"] != "hepta.finite-ndu-residual-input.v1":
        raise DomainError("input_fields")
    bind = binding(data["binding"])
    stages, terminal, gap = data["steps"], data["terminal"], data["class_gap"]
    if type(stages) is not list or len(stages) > 16: raise DomainError("horizon")
    if type(terminal) is not dict or set(terminal) != {"binding", "beta_plus", "beta_minus"}:
        raise DomainError("terminal_fields")
    if type(gap) is not dict or set(gap) != {"binding", "value"}: raise DomainError("class_gap_fields")
    if binding(terminal["binding"]) != bind or binding(gap["binding"]) != bind:
        raise DomainError("binding_mismatch")
    assumptions = data["assumptions"]
    if type(assumptions) is not dict or set(assumptions) != set(ASSUMPTIONS):
        raise DomainError("assumption_fields")
    if any(v is not None and type(v) is not bool for v in assumptions.values()):
        raise DomainError("assumption_value")
    unknown = []
    def read(value, name):
        x = rational(value, name)
        if x is None: unknown.append(name)
        return x
    beta_plus = read(terminal["beta_plus"], "terminal.beta_plus")
    beta_minus = read(terminal["beta_minus"], "terminal.beta_minus")
    class_gap = read(gap["value"], "class_gap")
    tolerance = read(data["tolerance"], "tolerance")
    parsed = []
    for k, row in enumerate(stages):
        tick()
        if type(row) is not dict or set(row) != {"index", "binding", "Lambda", "r_plus", "r_minus", "kappa", "eta"}:
            raise DomainError("stage_fields")
        if type(row["index"]) is not int or row["index"] != k: raise DomainError("stage_index")
        if binding(row["binding"]) != bind: raise DomainError("binding_mismatch")
        parsed.append({name: read(row[name], "step%d.%s" % (k, name))
                       for name in ("Lambda", "r_plus", "r_minus", "kappa", "eta")})
    plus, minus = beta_plus, beta_minus
    trace = [{"index": len(stages), "E_plus": plus, "E_minus": minus, "kind": "terminal"}]
    limited = None
    try:
        for k in range(len(parsed) - 1, -1, -1):
            row = parsed[k]
            p = add(row["r_plus"], row["kappa"], multiply(row["Lambda"], plus))
            m = add(row["r_minus"], row["kappa"], row["eta"], multiply(row["Lambda"], minus))
            plus, minus = p, m
            trace.append({"index": k, "E_plus": plus, "E_minus": minus, "kind": "recurrence"})
        within = add(plus, minus)
        full = add(within, class_gap)
    except Limit as exc:
        limited = str(exc)
        plus = minus = within = full = None
        unknown.append("arithmetic_limit")
    missing = ["assumptions." + k for k, v in assumptions.items() if v is not True]
    all_declared = not missing and not unknown and limited is None
    return {"schema": "hepta.finite-ndu-residual-result.v1", "binding": copy.deepcopy(bind),
            "E_plus": plus, "E_minus": minus, "within_class_regret": within,
            "full_class_regret": full, "trace_reverse": trace, "unknown": sorted(unknown),
            "missing_assumptions": missing, "limit_reason": limited,
            "arithmetic_tolerance_met": full is not None and tolerance is not None and full <= tolerance,
            "conditional_tolerance_met": all_declared and full <= tolerance,
            "assumptions_are_declarations": True, "assumption_proofs_checked": False,
            "global_NDU_or_model_claim": False, "owner_authorized": False,
            "automatic_redispatch": False}

def pack(x):
    if isinstance(x, F): return [str(x.numerator), str(x.denominator)]
    if type(x) is dict: return {k: pack(v) for k, v in x.items()}
    if type(x) in (list, tuple): return [pack(v) for v in x]
    return x

def encode(x):
    return (json.dumps(pack(x), sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def put(name, raw, final=False):
    global TOTAL
    if type(raw) is not bytes: raw = encode(raw)
    need(name not in FILES and "/" not in name and len(FILES) < 16, "fresh output")
    need(len(raw) <= 131072 and TOTAL + len(raw) <= CAP - (0 if final else RESERVE), "output bound")
    path = ROOT / name
    with path.open("xb",buffering=0) as stream:
        complete = False
        try:
            need(stream.write(raw) == len(raw), "full output write")
            stream.flush(); os.fsync(stream.fileno()); complete = True
        finally:
            actual = os.fstat(stream.fileno()).st_size
            TOTAL += actual
            FILES[name] = {"path": name, "bytes": actual, "write_complete": complete}

def q(n, d=1): return [str(n), str(d)]

def fixture(name, rows, terminal, class_gap, tolerance):
    b = {k: hashlib.sha256(("synthetic-composition-v1/" + name + "/" + k).encode()).hexdigest()
         for k in BIND_KEYS}
    return {"schema": "hepta.finite-ndu-residual-input.v1", "binding": b,
            "steps": [dict(index=k, binding=copy.deepcopy(b),
                          **dict(zip(("Lambda", "r_plus", "r_minus", "kappa", "eta"), row)))
                      for k, row in enumerate(rows)],
            "terminal": {"binding": copy.deepcopy(b), "beta_plus": terminal[0], "beta_minus": terminal[1]},
            "class_gap": {"binding": copy.deepcopy(b), "value": class_gap},
            "assumptions": {k: True for k in ASSUMPTIONS}, "tolerance": tolerance}

def examples():
    z = q(0)
    cases = []
    def add_case(name, rows, terminal, class_gap, tolerance, expected):
        cases.append({"name": name, "input": fixture(name, rows, terminal, class_gap, tolerance),
                      "expected": expected})
    # Hand-derived: E0+=5/12+(3/2)(3/4)=37/24;
    # E0-=3/8+(3/2)(7/5)=99/40; plus class gap1/5 gives253/60.
    add_case("two_stage_mixed",
             [[q(3,2),q(1,3),q(1,6),q(1,12),q(1,8)], [q(2),q(1,5),q(1,10),q(1,20),q(1,4)]],
             [q(1,4),q(1,2)],q(1,5),q(17,4),
             [q(37,24),q(99,40),q(241,60),q(253,60),True,True])
    add_case("boundary_cannot_be_omitted",[[q(2),z,z,z,z],[q(1,2),z,z,z,z],[q(3),z,z,z,z]],
             [q(1,6),q(1,3)],z,q(1),[q(1,2),q(1),q(3,2),q(3,2),False,False])
    add_case("model_error_enters_both_sides",[[q(1),z,z,q(2,5),z]],
             [z,z],z,q(3,4),[q(2,5),q(2,5),q(4,5),q(4,5),False,False])
    add_case("selection_error_enters_once",[[q(1),z,z,z,q(1,7)]],
             [z,z],z,q(1,7),[z,q(1,7),q(1,7),q(1,7),True,True])
    add_case("class_gap_cannot_be_omitted",[[q(1),z,z,z,z]],
             [z,z],q(1),q(1,2),[z,z,z,q(1),False,False])
    add_case("unknown_terminal_not_zero_even_with_zero_multiplier",[[z,z,z,z,z]],
             [None,z],z,z,[None,z,None,None,False,False])
    add_case("unknown_model_bound",[[q(1),z,z,None,z]],
             [z,z],z,z,[None,None,None,None,False,False])
    add_case("unknown_policy_class_gap",[[q(1),z,z,z,z]],
             [z,z],None,z,[z,z,z,None,False,False])
    add_case("unproved_concatenation",[[q(1),z,z,z,z]],[z,z],z,z,[z,z,z,z,True,False])
    cases[-1]["input"]["assumptions"]["concatenation"] = None
    add_case("terminal_only",[],[q(1,4),q(1,4)],z,q(1,2),
             [q(1,4),q(1,4),q(1,2),q(1,2),True,True])
    return cases

def verify_case(case, result):
    names = ("E_plus", "E_minus", "within_class_regret", "full_class_regret")
    for name, expected in zip(names, case["expected"][:4]):
        need(result[name] == rational(expected, "hand_expected"), "analytic value: " + case["name"] + ":" + name)
    need(result["arithmetic_tolerance_met"] is case["expected"][4]
         and result["conditional_tolerance_met"] is case["expected"][5], "exact tolerance semantics")
    need(result["limit_reason"] is None, "fixed small examples require no arithmetic limit")
    need(result["global_NDU_or_model_claim"] is False and result["owner_authorized"] is False
         and result["assumption_proofs_checked"] is False, "no business or model authority")

def reject_examples(base):
    rows = []
    def bad(name, change, expected):
        value = copy.deepcopy(base); change(value)
        try:
            compose(value)
        except DomainError as exc:
            code = str(exc); passed = code.startswith(expected)
        else:
            code, passed = None, False
        rows.append({"name":name,"input":value,"error":code,"expected_prefix":expected,"passed":passed})
        REPORT["rejections_prefix"] = rows
        need(passed, "required rejection: " + name)
    def set_kappa(v, value): v["steps"][0]["kappa"] = value
    bad("negative",lambda v:set_kappa(v,q(-1)),"nonnegative_decimal:")
    bad("bool_numerator",lambda v:set_kappa(v,[True,"1"]),"nonnegative_decimal:")
    bad("zero_denominator",lambda v:set_kappa(v,q(1,0)),"rational_domain:")
    bad("leading_zero",lambda v:set_kappa(v,["01","1"]),"nonnegative_decimal:")
    bad("float_scalar",lambda v:set_kappa(v,0.5),"rational_pair:")
    bad("infinity",lambda v:set_kappa(v,["Infinity","1"]),"nonnegative_decimal:")
    bad("257_bits",lambda v:set_kappa(v,q(1<<256)),"rational_domain:")
    bad("missing_is_not_null",lambda v:v["steps"][0].pop("kappa"),"stage_fields")
    def mismatch(v):
        s=v["steps"][0]["binding"]["objective"]
        v["steps"][0]["binding"]["objective"]=("0" if s[0]!="0" else "1")+s[1:]
    bad("objective_mismatch",mismatch,"binding_mismatch")
    bad("boolean_index",lambda v:v["steps"][0].update(index=False),"stage_index")
    bad("seventeen_steps",lambda v:v.update(steps=[copy.deepcopy(v["steps"][0]) for _ in range(17)]),"horizon")
    bad("untyped_assumption",lambda v:v["assumptions"].update(monotone="yes"),"assumption_value")
    return rows

def source(path, expected=None):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        a=os.fstat(fd)
        need(path.resolve()==path and stat.S_ISREG(a.st_mode) and a.st_nlink==1
             and 0<a.st_size<=65536,"source shape")
        raw=os.read(fd,a.st_size+1); b=os.fstat(fd); c=os.stat(path,follow_symlinks=False)
        stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        need(len(raw)==a.st_size and stamp(a)==stamp(b)==stamp(c)
             and (expected is None or hashlib.sha256(raw).hexdigest()==expected),"source original identity")
        return raw,{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"version":":".join(str(x) for x in stamp(a))}
    finally: os.close(fd)

def stop(signum,frame): raise Limit("process_alarm_or_signal:"+str(signum))

def prepare():
    global CREATED
    need(sys.platform=="linux" and sys.version_info[:3]==(3,13,18)
         and platform.machine()=="x86_64" and sys.executable=="/usr/bin/python3","fixed normal Colab CPU child")
    REPORT["unconsumed_process_argument_count"]=max(0,len(sys.argv)-1)
    raw,identity=source(Path(__file__))
    REPORT["source_binding_authority"]="normal router source intent plus ROOT exact readback"
    prior={}
    for name,limits in (("RLIMIT_AS",(256<<20,256<<20)),("RLIMIT_CPU",(10,12)),
                        ("RLIMIT_FSIZE",(1<<20,1<<20)),("RLIMIT_CORE",(0,0))):
        key=getattr(resource,name); original=resource.getrlimit(key); prior[name]=original
        need(all(old==resource.RLIM_INFINITY or old>=new for old,new in zip(original,limits)),"no inherited resource weakening")
        resource.setrlimit(key,limits)
    allowed=sorted(os.sched_getaffinity(0)); need(bool(allowed),"allowed CPU")
    os.sched_setaffinity(0,{allowed[0]})
    old_nice=os.getpriority(os.PRIO_PROCESS,0)
    if old_nice<5: os.nice(5-old_nice)
    need(ROOT.parent.resolve()==ROOT.parent and not os.path.lexists(ROOT),"fresh independent output")
    ROOT.mkdir(mode=0o700); CREATED=True
    REPORT.update(source=identity,python=sys.version,executable=sys.executable,
                  inherited_rlimits=prior,applied_rlimits={n:resource.getrlimit(getattr(resource,n)) for n in prior},
                  affinity=sorted(os.sched_getaffinity(0)),nice_before=old_nice,nice_after=os.getpriority(os.PRIO_PROCESS,0),
                  physical_CPU_or_memory_reservation_proven=False)
    put("source.original.py",raw)
    return raw

def inventory():
    need({p.name for p in ROOT.iterdir()}==set(FILES),"all actual members tracked")
    entries=[]
    for name in sorted(FILES):
        path=ROOT/name; fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            a=os.fstat(fd)
            need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==FILES[name]["bytes"]
                 and a.st_size<=131072,"retained bounded file")
            raw=os.read(fd,a.st_size+1); b=os.fstat(fd)
            need(len(raw)==a.st_size and (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)
                 ==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),"retained stable bytes")
        finally: os.close(fd)
        entries.append(dict(FILES[name],sha256=hashlib.sha256(raw).hexdigest()))
    return entries

def main():
    code=1
    for s in (signal.SIGALRM,signal.SIGTERM,signal.SIGINT): signal.signal(s,stop)
    signal.alarm(20)
    try:
        prepare()
        cases=examples(); put("cases.json",{"cases":cases,"synthetic":True,"RNG":False})
        for i,case in enumerate(cases):
            REPORT["active"]=case["name"]
            result=compose(case["input"])
            put("case_%02d.json"%i,{"input":case["input"],"result":result,"hand_expected":case["expected"]})
            verify_case(case,result); REPORT["cases"].append({"name":case["name"],"verified":True})
        rejected=reject_examples(cases[0]["input"]); put("rejections.json",{"rows":rejected})
        REPORT.pop("rejections_prefix",None)
        need(len(REPORT["cases"])==10 and len(rejected)==12,"fixed example counts")
        source(Path(__file__),REPORT["source"]["sha256"])
        REPORT.update(passed=True,domain_rejections=12,active=None)
        code=0
    except BaseException as exc:
        REPORT["error"]={"type":type(exc).__name__,"message":str(exc)[:2048],"traceback":traceback.format_exc()[:8192]}
    try:
        if CREATED: put("manifest.json",{"members":inventory(),"excludes":["manifest.json","report.json"]},True)
        u=resource.getrusage(resource.RUSAGE_SELF)
        REPORT["cost"]={"cpu_seconds":u.ru_utime+u.ru_stime,"maxrss_bytes":u.ru_maxrss*1024,
                        "wall_seconds":time.monotonic()-START,"scope":"pre-final report; outer terminal accounting separate"}
        REPORT["bytes_before_report"]=TOTAL
        if CREATED: put("report.json",REPORT,True)
        print(encode({"passed":REPORT["passed"],"files":len(FILES),"bytes":TOTAL,
                      "error":REPORT["error"],"cost":REPORT["cost"]}).decode(),end="")
        return code
    except BaseException as exc:
        print(encode({"passed":False,"original_error":REPORT["error"],"publication_error":repr(exc)}).decode(),end="")
        return 2

if __name__=="__main__": sys.exit(main())
