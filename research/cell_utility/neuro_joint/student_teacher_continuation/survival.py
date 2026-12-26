"""Fixed-interval dynamic programming for an optional restart, without access to any sample."""
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as Q
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_recovery import model as r

f,a,t,G,S,Q0,D,check=r.f,r.a,r.t,r.G,r.a.S,r.Q0,r.D,r.check
HERE=Path(__file__).parent


@contextmanager
def compiled():
    flags=["-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror"]
    links=["-lgmpxx","-lgmp"]
    compiler=Path(which("g++"))
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"profile.so"
        subprocess.run([compiler,*flags,"survival.cc",*links,"-o",target],cwd=HERE,check=True)
        dll=ct.CDLL(str(target))
        data,num=ct.c_char_p,ct.c_int
        fn=dll.survival
        fn.argtypes=[data,data,num,ct.c_uint64,num,ct.c_uint64,ct.c_void_p,num]
        fn.restype=num
        meta=t.metadata(target.read_bytes())
        meta.update(compiler=t.sha256(compiler.read_bytes()).hexdigest(),flags=flags,links=links,
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        yield fn,meta


def horizon(fn,scenario,width,amount,q=Q0):
    """Return F_0 ... F_61. F_n(v) is 1-Lipschitz and nondecreasing in v."""
    left,right=scenario["rows"]
    check(len(left)==len(right)==16*(4*a.K+1))
    check(0<=q<=D and 1<=width<=571 and 0<=amount[0]<=amount[1]<=G)
    value=ct.create_string_buffer(62*16)
    check(fn(left,right,len(left),q,width,amount[0],value,len(value))==0)
    rows=[]
    lo,hi=(Q(x,G) for x in amount)
    first=Q(int(lo*S),S)
    for n in range(62):
        estimate=int.from_bytes(value.raw[n*16:n*16+16],"little")
        check(0<=estimate<=n*S)
        loss=2*n+n*(n-1)//2*scenario["error"]
        tv=n*n*a.E
        bias=hi-first if n>=32 else Q(0)
        rows.append(f.span((max(0,Q(estimate,S)-tv),min(n,Q(estimate+loss,S)+tv+bias))))
    return rows


def second(weights,tail,gate,early,late):
    """Price a two-report gate. Use normalized units of eight boards."""
    mode,target,lo,hi=gate
    check(mode==a.WINDOW and -a.R<=lo<hi<=a.R and 0<=late[0]<=early[0]<=early[1]<=8*G)
    check(late[0]<=late[1]<=early[1])
    # Conditional replacement on the second report chooses +1070. Thus even
    # at the low edge of the gate, a winning sum is within the support.
    check(target-lo<=a.R and weights[0][-1]>0)
    den=D*a.T
    out=[]
    for i in (2,3):
        accept=tail[i][a.index(hi)]*den
        extra=0
        for j in range(lo,hi):
            amount=weights[i][a.index(j)]
            best=max(values[a.index(target-j)] for values in tail[2:])
            extra+=amount*((D-Q0)*best+Q0*a.T)
        check(0<=accept+extra<=a.T*den)
        # Marginal mixture chosen before drawing j. The later mixture may use j.
        out.append(((D-Q0)*accept+Q0*a.T*den,(D-Q0)*extra))
    def value(k):
        top=max(x*early[k]+y*late[k] for x,y in out)
        return Q(top,den*den*8*G)
    return f.span((max(0,value(0)-2*a.E),min(1,value(1)+2*a.E)))


def profile(case,nominal,rates,fn,items):
    risk,_=r.margin.a.solve(fn,nominal["policy"],nominal["scenario"],nominal["moves"],rates,Q0)
    exact=[8*x for x in risk["interval"]]
    ceiling=f.product(case["risk"],f.add(r.ONE,items[28]))
    check(exact[0]<=ceiling[1] and exact[1]<G)
    return dict(value=exact,coarse=ceiling,delayed=risk["delayed"])


def exposure(series):
    # Earliest possible slot after admission with a pending action is 3.
    pending=[f.add(r.ONE,series[63-t]) for t in range(3,64)]
    waiting=[series[63-t] for t in range(2,64)]
    peak=pending[0]
    check(all(w[0]<=peak[1] for w in pending+waiting))
    return peak


def worst(first,second):
    return [max(x,y) for x,y in zip(first,second,strict=True)]


def target(test,minimum=1,upper=477):
    """Assume monotonicity in width only. An unresolved boundary is not a pass."""
    check(1<=minimum<=upper<=477)
    if test(upper)[1]<=8*G:
        return upper
    left,right=minimum-1,upper
    while right-left>1:
        middle=(left+right)//2
        if test(middle)[1]<=8*G:
            left=middle
        else:
            right=middle
    if left<minimum or test(right)[0]<=8*G:
        return None
    return left
