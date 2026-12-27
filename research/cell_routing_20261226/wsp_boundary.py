"""Cross-check the pinned official solver against exact classification regimes."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

PIN = "948f770ea3d251766d5343bec94de4d0f376c52edb104dfcfe4600295fb13cb1"
N = (2,4,8,16,32,64)
A = (F(1,2),1,2,4,8,12,16,24)
G = (0,F(1,2),1,2,4,8,16)
E = (0,F(1,8),F(1,2),1,2,4,8)
TOL = 1e-10


def require(ok):
    if not ok:
        raise ValueError("projection cross-check")


def regimes(old,new):
    def sign(x):
        return "+" if x>0 else "-" if x<0 else "0"
    return sign(old)+sign(new)


def exact(n,a,e,g):
    """Ridge and soft optimum from 2x2 rational elimination, hard optimum and caps."""
    require(n>0 and a>0 and g>=0 and e>=0)
    a,e,g = map(F,(a,e,g))
    lam = a*a+e*e
    x = n*(a*a+g)+lam
    y = -n*a*e
    z = n*e*e+lam
    det = x*z-y*y
    require(det>0)
    # Solve for the new weights directly. Parent=(1,0).
    c = -a*n+n*g+lam
    d = e*n
    first,second = (c*z-d*y)/det,(d*x-c*y)/det
    hard = (1+a)*n*e/z
    require( (hard*e>a) == ((n-a)*e*e>a**3) )
    if e==0:
        require(first==(g*n+a*a-a*n)/(a*a*n+g*n+a*a) and second==0)
    return (first,second),hard,6*e>a


def load(path):
    require(sha256(path.read_bytes()).hexdigest()==PIN)
    spec = importlib.util.spec_from_file_location("wsp_pinned_edit",path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def cases():
    for n in N:
        for a in A:
            for g in G:
                yield "one",n,a,0,g
            for e in E:
                yield "two",n,a,e,2


def analytical():
    table = dict(one=Counter(),two=Counter(),cap=Counter())
    records = []
    for kind,n,a,e,g in cases():
        (v,w),b,ok = exact(n,a,e,g)
        soft = regimes(v,-a*v+e*w)
        hard = regimes(1,-a+e*b)
        if kind=="one":
            require(soft!="++")
            table["one"][soft]+=1
        else:
            table["two"][soft+"/"+hard]+=1
            table["cap"][str(int(ok))+"/"+hard+"/"+str(int(abs(b)<=6))]+=1
            require(not (abs(b)<=6 and hard=="++" and not ok))
        records.append([kind,n,str(a),str(e),str(g),str(v),str(w),str(b),soft,hard,ok])
    return table,sha256(json.dumps(records,separators=(",",":")).encode()).hexdigest()


def experiment(source):
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    mod = load(source)
    table,sig = analytical()
    counts = Counter()
    ties = Counter()
    low = 0.
    peak = 0.
    outputs = []
    for kind,n,a,e,g in cases():
        (v,w),b,ok = exact(n,a,e,g)
        a,e,g = map(float,(a,e,g))
        d = 1 if kind=="one" else 2
        parent = torch.eye(2,d,dtype=torch.float64)
        parent[1,:] = 0
        frozen = parent.clone()
        clean = torch.zeros(n,1,d,dtype=torch.float64)
        clean[:,0,0] = torch.tensor([-1.,1.]*(n//2))
        changed = -a*clean
        if d==2:
            changed[:,:,1] = e*clean[:,:,0]
        delta = mod.fit(parent,[mod.Calibration(clean,[changed])],protection=g)
        require(torch.equal(parent,frozen) and not delta.requires_grad and
                torch.isfinite(delta).all() and torch.count_nonzero(delta[1]).item()==0)
        r = (parent+delta)[0].tolist()
        u,t = r if d==2 else (r[0],0.)
        err = max(abs(float(v)-u),abs(float(w)-t))
        peak = max(peak,err)
        require(err<TOL)
        chk = (v,-F(a)*v+F(e)*w)
        for label,obs,ref in zip(("old","new"),(u,-a*u+e*t),chk,strict=True):
            if ref:
                require((obs>0)==(ref>0) and abs(obs)>TOL)
            else:
                low = max(low,abs(obs))
                require(abs(obs)<TOL)
                ties[kind+"/"+label+"/"+regimes(obs,0)[0]]+=1
        counts[kind]+=1
        outputs.append([float(u).hex(),float(t).hex()])
    require(sha256(source.read_bytes()).hexdigest()==PIN)
    return dict(official=PIN,python=sys.version.split()[0],torch=torch.__version__,
                original_calls=counts,parent_invariant=True,peak=peak,max_tie_residual=low,
                exact_ties_split_by_raw_sign=ties,regimes=table,exact_rows=sig,
                float_rows=sha256(json.dumps(outputs,separators=(",",":")).encode()).hexdigest())


if __name__=="__main__":
    result = experiment(Path(sys.argv[1]))
    data = (json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    with Path(sys.argv[2]).open("xb") as f:
        f.write(data)
    print(len(data),sha256(data).hexdigest())
