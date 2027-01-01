"""Fixed rational identities and literal rounding checks, not a model experiment."""
from fractions import Fraction as F
from pathlib import Path
import json, os, resource, signal, time

ROOT = Path(__file__).resolve().parent
start, cpu = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2, 128 * 1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024**2, 2 * 1024**2))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
if os.nice(0) < 15: os.nice(15 - os.nice(0))
signal.alarm(8)

def pos(x): return max(F(0), x)
def cvar(pmf, tail=F(1, 20)):
    assert sum(pmf.values()) == 1
    left, value = tail, F(0)
    for loss, mass in sorted(pmf.items(), reverse=True):
        take = min(left, mass)
        value += take * loss
        left -= take
        if left == 0: break
    assert left == 0
    return value / tail

structure_cases = utility_cases = 0
for lam in map(F, (0, 1, 5, 20)):
    for x in map(F, ('-3/2', '-1', '-3/4', '-1/4', '0', '1/4', '3/4', '1', '3/2')):
        a, b, c = pos(x-1), pos(x+1), pos(x)
        A, rho = 1+lam*(b-a)/2, lam*((a+b)/2-c)
        gamma = rho/A
        assert rho == lam*pos(1-abs(x))/2
        assert A-rho == 1+lam*(c-a) >= 1
        assert 0 <= gamma <= lam/(2+lam)
        if x <= -1 or x >= 1: piece = F(0)
        elif x <= 0: piece = lam*(1+x)/(2+lam*(1+x))
        else: piece = lam*(1-x)/(2+lam*(1+x))
        assert piece == gamma
        structure_cases += 1
        for p in map(F, ('0','1/4','1/2','3/4','1')):
            # Fixed nonnegative cost f=0 and eta=-x realize every tested x.
            stop = -lam*c
            up = p*(1-lam*a)+(1-p)*(-1-lam*b)
            down = (1-p)*(1-lam*a)+p*(-1-lam*b)
            assert up-stop == A*(2*p-1)-rho
            assert down-stop == -A*(2*p-1)-rho
            utility_cases += 1

q = F(99, 100)
rows=[]
for x in map(F, ('0','1/100','1/2','95/98','97/100','1')):
    pmf = {F(-1):x*q,F(0):1-x,F(1):x*(1-q)}
    mean = -sum(loss*mass for loss,mass in pmf.items())
    risk = cvar(pmf)
    hinge = sum(pos(loss)*mass for loss,mass in pmf.items())
    assert (risk <= 0) == (x == 0 or x >= F(95,98))
    rows.append(dict(retain=str(x),mean=str(mean),CVaR_tail_1_over_20=str(risk),hinge_eta0=str(hinge)))
assert rows[2]['CVaR_tail_1_over_20']=='1/10'
assert rows[-1]['mean']=='49/50' and rows[-1]['CVaR_tail_1_over_20']=='-3/5'
assert rows[-1]['hinge_eta0']=='1/100'
before=F(95,98)-F(1,10**6)
assert cvar({F(-1):before*q,F(0):1-before,F(1):before*(1-q)})>0

es=[1-F(1,2**52),1-F(1,2**53),F(1),1+F(1,2**52),1+F(1,2**51)]
rounding=[]
for e in es:
    t=F(float(1+e));p=F(float(1/t))
    assert (p==F(1,2))==(e in es[1:4])
    rounding.append(dict(e=str(e),rounded_denominator=str(t),rounded_p=str(p)))
assert F(float(1-F(3,2**54)))==es[0]
assert F(float(1+F(3,2**53)))==es[4]

v=(F(2),F(-1));t=F(3);n=sum(x*x for x in v)
delta=tuple(t*x/n for x in v)
assert sum(a*b for a,b in zip(v,delta))==t
assert sum(x*x for x in delta)==F(9,5)

out=dict(schema='hepta-fixed-rational-geometry-check-v1',
    counts=dict(structure_cases=structure_cases,conditional_utility_cases=utility_cases,
        mixture_pmf_cases=len(rows),additional_feasible_boundary_case=1,
        literal_rounding_cases=len(rounding),outer_tie_cases=2,rank_one_margin_cases=1),
    mixture_rows=rows,rounding_rows=rounding,
    exp_evaluations=0,original_NumPy_profile_claim=False,model_forward_calls=0,
    parameter_fits=0,task_worlds=0,DP_calls=0,
    rounding_scope='CPython float conversion of exact Fractions; no original exp implementation tested',
    completed=True,CPU_seconds_before_write=time.process_time()-cpu,
    wall_seconds_before_write=time.monotonic()-start)
raw=(json.dumps(out,sort_keys=True,indent=2)+'\n').encode()
with (ROOT/'LITERAL_ALGEBRA_CHECK.json').open('xb') as f:
    f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps({'completed':True,'counts':out['counts'],'CPU_seconds_after_fsync':time.process_time()-cpu,'wall_seconds_after_fsync':time.monotonic()-start}))
