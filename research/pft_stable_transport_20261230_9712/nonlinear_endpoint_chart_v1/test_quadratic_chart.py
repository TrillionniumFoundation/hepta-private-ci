"""Independent reference checks for a frozen synthetic endpoint problem."""
import dataclasses, hashlib, importlib.util, json, os, resource, sys, time, traceback
from pathlib import Path
from fractions import Fraction as F

BASE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1])
P = json.loads((BASE / "QUALIFICATION_PROTOCOL_V1.json").read_text())
assert hashlib.sha256((BASE/"quadratic_chart.py").read_bytes()).hexdigest() == P["sources"]["quadratic_chart.py"]["sha256"]
spec = importlib.util.spec_from_file_location("quadratic_chart", BASE/"quadratic_chart.py")
C = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = C
spec.loader.exec_module(C)
COUNT = dict(solve_attempted=0, solve_completed=0, reference_forward=0,
             reference_coordinates=0, posterior_checks=0, expected_rejections=0,
             rounding_checks=0)
WORKS, ROWS = [], []


def enc(x):
    if type(x) is F:
        return dict(n=str(x.numerator), d=str(x.denominator))
    if dataclasses.is_dataclass(x):
        return enc(dataclasses.asdict(x))
    if isinstance(x, dict):
        return {str(k):enc(v) for k,v in x.items()}
    if isinstance(x, (list,tuple)):
        return [enc(v) for v in x]
    return x


def check(value, why):
    if not value:
        raise AssertionError(why)


def work(**kw):
    w = C.Work(**kw)
    WORKS.append(w)
    return w


def solve(*args, **kw):
    COUNT["solve_attempted"] += 1
    ans = C.solve(*args, work=work(), **kw)
    COUNT["solve_completed"] += 1
    return ans


def reject(call, expected):
    try:
        call()
    except C.Rejected as e:
        check(expected in str(e), "unexpected rejection: "+str(e))
        COUNT["expected_rejections"] += 1
        return str(e)
    raise AssertionError("expected rejection absent")


def ref_F(theta):
    COUNT["reference_forward"] += 1
    a,b,c = theta
    return (a+c*c/4, b+a*c/8)


def ref_theta(z, approximate=False):
    COUNT["reference_coordinates"] += 1
    a,b = z
    if approximate:
        a,b = F(3,4)*a, F(7,8)*b
    return (a,b,(a+b)/8)


A0 = ((F(1),F(0)),(F(0),F(1)))
Q0 = (((F(1,256),F(1,256)),(F(1,256),F(1,256))),
      ((F(1,64),F(1,128)),(F(1,128),F(0))))
D = (F(1050881,16810000),F(0))
Z0 = (F(1,16),F(-1,16400))
Z1 = (F(1,12),F(-1,14350))
THETA = (F(1,16),F(-1,16400),F(8,1025))
S = (F(3,4),F(7,8))
A1 = ((S[0],F(0)),(F(0),S[1]))
Q1 = tuple(tuple(tuple(Q0[i][j][k]*S[j]*S[k] for k in range(2))
                 for j in range(2)) for i in range(2))


def validate(ans, known, approximate):
    check(ans["status"]=="target_met", "target not met")
    for row in ans["history"]:
        value = ref_F(ref_theta(row["z"],approximate))
        check(value==tuple(row["value"]), "independent physical F mismatch")
        check(max(abs(value[i]-D[i]) for i in range(2))==row["residual_inf"], "residual")
        distance = max(abs(row["z"][i]-known[i]) for i in range(2))
        check(distance<=row["distance_bound_inf"], "posterior bound")
        COUNT["posterior_checks"] += 1
    check(abs(ans["history"][-1]["value"][1])<=F(1,10**18), "protected output")
    return ans


def base_root():
    check(ref_theta(Z0)==THETA, "manufactured parameter")
    check(ref_F(THETA)==D, "manufactured target")
    ans=solve(A0,Q0,D)
    check((ans["contract"].beta,ans["contract"].gamma,ans["contract"].q)==
          (0,F(1,16),F(1,64)), "base constants")
    return validate(ans,Z0,False)


def approximate_right_inverse():
    check(ref_theta(Z1,True)==THETA, "same physical endpoint")
    ans=solve(A1,Q1,D)
    check((ans["contract"].beta,ans["contract"].gamma,ans["contract"].q)==
          (F(1,4),F(39,1024),F(1063,4096)), "approximate constants")
    return validate(ans,Z1,True)


def first_linear_step():
    value=ref_F(ref_theta(D))
    r=tuple(value[i]-D[i] for i in range(2))
    check(r[1]>0 and max(abs(x) for x in r)>F(1,10**18), "nonlinear residual")
    return dict(first_step=D,value=value,residual=r)


def radius_rejection():
    return reject(lambda:C.derive_contract(A0,Q0,D,F(1,32),F(0),work()),"invariant radius")


def contraction_boundary():
    return reject(lambda:C.derive_contract([[1]],[[[2]]],[F(1,32)],F(1,4),F(0),work()),"contraction")


def rank_deficiency():
    return reject(lambda:C.derive_contract([[1,0],[0,0]],Q0,D,F(1,4),F(0),work()),"right-inverse")


def cross_curvature():
    mixed=(((0,1),(0,0)),((0,0),(0,0)))
    anti=(((0,1),(-1,0)),((0,0),(0,0)))
    c=C.derive_contract(A0,mixed,[F(1,100),0],F(1,8),F(0),work())[3]
    a=C.derive_contract(A0,anti,[F(1,100),0],F(1,8),F(0),work())[3]
    check(c.gamma==2 and c.q==F(1,4), "mixed Hessian")
    check(a.gamma==0, "antisymmetric Hessian")
    return dict(mixed=c,antisymmetric=a)


def signed_rounding():
    w=work()
    cases=[(F(1,8),F(0)),(F(3,8),F(1,2)),(F(-1,8),F(0)),
           (F(-3,8),F(-1,2)),(F(5,8),F(1,2)),(F(-5,8),F(-1,2)),
           (F(1,7),F(1,4)),(F(-1,7),F(-1,4))]
    out=[]
    for x,wanted in cases:
        got=C.dyadic_round(x,2,w)
        check(got==wanted and abs(got-x)<=F(1,8), "rounding")
        COUNT["rounding_checks"]+=1
        out.append(dict(x=x,wanted=wanted,got=got))
    return out


def coarse_grid_stall():
    ans=solve(A0,Q0,D,bits=8,tolerance=F(1,10**80))
    check(ans["status"]=="quantization_stall" and not ans["target_met"],"stall status")
    row=ans["history"][-1]
    check(row["residual_inf"]>F(1,10**80),"retained residual")
    check(max(abs(row["z"][i]-Z0[i]) for i in range(2))<=row["distance_bound_inf"],"stall bound")
    COUNT["posterior_checks"]+=1
    return ans


def step_budget():
    ans=solve(A0,Q0,D,max_steps=0)
    check(ans["status"]=="step_budget" and not ans["target_met"],"step status")
    check(len(ans["history"])==1,"initial evaluation")
    return ans


def arithmetic_and_bit_budgets():
    w=work(max_ops=1)
    check(w.add(1,2)==3,"initial primitive")
    reject(lambda:w.add(3,4),"arithmetic budget")
    check((w.arithmetic_attempted,w.arithmetic_executed,w.arithmetic_completed)==(2,1,1),"work count")
    b=work(max_bits=4)
    reject(lambda:b.mul(7,7),"fraction bit")
    check((b.arithmetic_attempted,b.arithmetic_executed,b.arithmetic_completed)==(1,1,0),"bit count")
    return dict(arithmetic=w.snapshot(),fraction=b.snapshot())


def external_types():
    w=work()
    for x in (True,.5,"1/2"):
        reject(lambda x=x:w.number(x),"exact integer")
    reject(lambda:C.solve(A0,Q0,D,bits=True,work=w),"rounding grid")
    reject(lambda:C.solve(A0,Q0,D,max_steps=True,work=w),"step budget")
    return dict(rejected=5)


CASES=[base_root,approximate_right_inverse,first_linear_step,radius_rejection,
       contraction_boundary,rank_deficiency,cross_curvature,signed_rounding,
       coarse_grid_stall,step_budget,arithmetic_and_bit_budgets,external_types]
t0,cpu0=time.perf_counter(),time.process_time()
for fn in CASES:
    start,cpu=time.perf_counter(),time.process_time()
    row=dict(name=fn.__name__)
    try:
        row.update(detail=fn(),passed=True)
    except Exception as e:
        row.update(passed=False,error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
    row.update(wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu)
    ROWS.append(row)
    with (OUT/"CASE_TRACE.jsonl").open("a") as f:
        f.write(json.dumps(enc(row),sort_keys=True)+"\n")
        f.flush()
        os.fsync(f.fileno())
result=dict(schema="hepta.nonlinear-endpoint.synthetic-qualification.v1",
            cases=ROWS,counts=COUNT,work_instances=[w.snapshot() for w in WORKS],
            passed=sum(r["passed"] for r in ROWS),attempted=len(ROWS),
            nested_wall_seconds=time.perf_counter()-t0,nested_cpu_seconds=time.process_time()-cpu0,
            limits=dict(cpu_affinity=sorted(os.sched_getaffinity(0)),
                        RLIMIT_AS=resource.getrlimit(resource.RLIMIT_AS),
                        RLIMIT_CPU=resource.getrlimit(resource.RLIMIT_CPU)),
            full_LLM_runs=0,checkpoint_reads=0,physical_network=False,
            derivative_information_used=True,
            manufactured_solution_not_passed_to_solver=True)
(OUT/"CONTROLS.json").write_text(json.dumps(enc(result),indent=2,sort_keys=True)+"\n")
print(json.dumps(dict(passed=result["passed"],attempted=len(ROWS),counts=COUNT),sort_keys=True))
sys.exit(0 if result["passed"]==len(ROWS) else 1)

