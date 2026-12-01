"""Bounded formula experiment on mean time to absorption; Python standard library only."""
import ast
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import random
import struct

TABLE_HASH = "6a0544abfed739e8dbec4fa2acf6d0d3f7c67c6bcbc3a2dbe5a479d399fdb2f8"
FUNCTIONS = ("exp","log","sqrt","sin","cos","tanh","E","L")
DEFAULT = {"D":"1","b":"0","T":"x-x**2/2","n":96}


def catalog_formula():
    return {"kind":"formula","question":"Does the proposed mean first-passage time solve the new dynamics?",
            "params":{"D":{"type":"formula","default":"1"},"b":{"type":"formula","default":"0"},
                      "T":{"type":"formula","default":"x-x**2/2"},"n":{"type":"int","min":32,"max":256,"default":96}},
            "allowed":{"variables":["x","pi"],"unary_functions":list(FUNCTIONS),
                       "operators":["+","-","*","/","** integer literal from -8 through 8"],
                       "price_domain":[0,2],"margin_domain":[0,1],"max_chars":384,"max_nodes":90,"max_depth":16},
            "equation":"D(x) T''(x)+b(x) T'(x)=-1; T(0)=0; T'(1)=0",
            "price_units":"E(m)=native equity/E(1), L(m)=finite-maturity bond shortfall/L(0), fixed Table I",
            "examples":[DEFAULT.copy(),{"D":"1+(1-x)*(0.3+0.1*L(x))","b":"0.3+0.1*L(x)","T":"x-x**2/2","n":96}],
            "returns":"ok, matches, score, candidate, control, solver, samples, arrays; invalid proposals return ok=false and error"}


def _bounded(jet):
    if any(not math.isfinite(v) or abs(v)>1e10 for v in jet):
        raise ValueError("formula value or derivative exceeds finite bound")
    return jet


def _compose(z,f,df,ddf):
    x,a,b=z
    return _bounded((f,df*a,ddf*a*a+df*b))


def _multiply(q,z):
    x,a,b=q; y,c,d=z
    return _bounded((x*y,a*y+x*c,b*y+2*a*c+x*d))


def _power(z,n):
    x=z[0]
    if n==0:
        return (1.,0.,0.)
    if n==1:
        return z
    if n<0 and abs(x)<1e-12:
        raise ValueError("division by zero or near-zero base")
    return _compose(z,x**n,n*x**(n-1),n*(n-1)*x**(n-2))


def _tridiagonal(lower,main,upper,rhs):
    b=main[:];d=rhs[:]
    for i in range(1,len(b)):
        if abs(b[i-1])<1e-14:
            raise ValueError("insufficient tridiagonal pivot")
        m=lower[i]/b[i-1];b[i]-=m*upper[i-1];d[i]-=m*d[i-1]
    if abs(b[-1])<1e-14:
        raise ValueError("insufficient tridiagonal pivot")
    d[-1]/=b[-1]
    for i in range(len(d)-2,-1,-1):
        d[i]=(d[i]-upper[i]*d[i+1])/b[i]
    if any(not math.isfinite(y) for y in d):
        raise ValueError("nonfinite tridiagonal solution")
    return d


@lru_cache(maxsize=1)
def _price_splines():
    raw=Path(__file__).with_name("price_table.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=TABLE_HASH:
        raise ValueError("native price-table digest mismatch")
    tab=json.loads(raw)
    n=tab["intervals"];h=2/n;cache={}
    for key in ("E","L"):
        y=tab[key]; N=n+1
        # Clamped cubic spline. Fourth-order one-sided endpoint slopes.
        s0=(-25*y[0]+48*y[1]-36*y[2]+16*y[3]-3*y[4])/(12*h)
        s1=(25*y[-1]-48*y[-2]+36*y[-3]-16*y[-4]+3*y[-5])/(12*h)
        rhs=[6*((y[1]-y[0])/h-s0)/h]
        rhs.extend(6*(y[i-1]-2*y[i]+y[i+1])/h**2 for i in range(1,n))
        rhs.append(6*(s1-(y[-1]-y[-2])/h)/h)
        M=_tridiagonal([0.]+[1.]*n,[2.]+[4.]*(N-2)+[2.],[1.]*n+[0.],rhs)
        cache[key]=(y,M,h)
    return cache


def _price(key,z):
    x=z[0]
    if not 0<=x<=2:
        raise ValueError("price argument is outside [0, 2] log-margin table")
    vals,curv,h=_price_splines()[key]
    i=min(int(x/h),len(vals)-2)
    B=(x-i*h)/h;A=1-B;u,v=curv[i],curv[i+1]
    value=A*vals[i]+B*vals[i+1]+h*h*((A**3-A)*u+(B**3-B)*v)/6
    slope=(vals[i+1]-vals[i])/h+h*((1-3*A*A)*u+(3*B*B-1)*v)/6
    return _compose(z,value,slope,A*u+B*v)


def _unary(name,z):
    x=z[0]
    if name in ("E","L"):
        return _price(name,z)
    if name=="exp":
        if abs(x)>40:raise ValueError("exp argument is outside [-40, 40]")
        y=math.exp(x);return _compose(z,y,y,y)
    if name=="log":
        if x<=1e-10:raise ValueError("log argument must exceed 1e-10")
        return _compose(z,math.log(x),1/x,-1/(x*x))
    if name=="sqrt":
        if x<=1e-10:raise ValueError("sqrt argument must exceed 1e-10 for two derivatives")
        r=math.sqrt(x);return _compose(z,r,.5/r,-.25/(x*r))
    if name=="sin":return _compose(z,math.sin(x),math.cos(x),-math.sin(x))
    if name=="cos":return _compose(z,math.cos(x),-math.sin(x),-math.cos(x))
    y=math.tanh(x);a=1-y*y
    return _compose(z,y,a,-2*y*a)


def _integer(n):
    sign=1
    if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
        sign=-1 if isinstance(n.op,ast.USub) else 1;n=n.operand
    if not isinstance(n,ast.Constant) or type(n.value) is not int or abs(n.value)>8:
        raise ValueError("exponent must be a literal integer from -8 through 8")
    return sign*n.value


def _program(src):
    if type(src) is not str or not 1<=len(src)<=384 or not src.isascii():
        raise ValueError("formula must be bounded ASCII text")
    # The parser never compiles or executes user text. The returned instructions
    # are drawn only from this finite grammar and interpreted on numeric jets.
    try:
        parsed=ast.parse(src.strip(),mode="eval")
    except (SyntaxError,ValueError,RecursionError):
        raise ValueError("formula parse error") from None
    if sum(1 for _ in ast.walk(parsed))>90:
        raise ValueError("formula exceeds 90 syntax nodes")
    ops=[]
    def walk(v,depth):
        if depth>16:
            raise ValueError("formula nesting exceeds 16")
        if isinstance(v,ast.Constant) and type(v.value) in (int,float) and abs(v.value)<=1000:
            ops.append(("c",float(v.value)));return
        if isinstance(v,ast.Name) and v.id in ("x","pi"):
            ops.append(("x",None) if v.id=="x" else ("c",math.pi));return
        if isinstance(v,ast.UnaryOp) and isinstance(v.op,(ast.UAdd,ast.USub)):
            walk(v.operand,depth+1)
            if isinstance(v.op,ast.USub):ops.append(("neg",None))
            return
        if isinstance(v,ast.Call) and isinstance(v.func,ast.Name) and v.func.id in FUNCTIONS and len(v.args)==1 and not v.keywords:
            walk(v.args[0],depth+1);ops.append(("fn",v.func.id));return
        if isinstance(v,ast.BinOp) and isinstance(v.op,(ast.Add,ast.Sub,ast.Mult,ast.Div,ast.Pow)):
            walk(v.left,depth+1)
            if isinstance(v.op,ast.Pow):ops.append(("pow",_integer(v.right)));return
            walk(v.right,depth+1)
            ops.append(({ast.Add:"add",ast.Sub:"sub",ast.Mult:"mul",ast.Div:"div"}[type(v.op)],None));return
        raise ValueError("unsupported formula syntax")
    walk(parsed.body,0)
    return tuple(ops)


def _value(program,x):
    stack=[]
    for op,arg in program:
        if op=="x":stack.append((x,1.,0.))
        elif op=="c":stack.append((arg,0.,0.))
        elif op=="neg":stack[-1]=tuple(-v for v in stack[-1])
        elif op=="fn":stack[-1]=_unary(arg,stack[-1])
        elif op=="pow":stack[-1]=_power(stack[-1],arg)
        else:
            right=stack.pop();left=stack.pop()
            if op=="add":z=_bounded(tuple(a+b for a,b in zip(left,right)))
            elif op=="sub":z=_bounded(tuple(a-b for a,b in zip(left,right)))
            elif op=="mul":z=_multiply(left,right)
            else:z=_multiply(left,_power(right,-1))
            stack.append(z)
    return stack[0]


def _coefficients(P,Q,x):
    d=_value(P,x)[0];b=_value(Q,x)[0]
    if not 1e-4<=d<=1e3 or abs(b)>250:
        raise ValueError("D must be in [1e-4,1000] and abs(b) at most 250")
    return d,b


def _solve(D,b):
    n=len(D)-1;h=1/n
    drift=[v/d for d,v in zip(D,b)]
    if max(abs(v)*h/2 for v in drift)>=.85:
        raise ValueError("mesh has excessive cell Peclet number; refine or rescale")
    A=[0.]
    for i in range(n):A.append(A[-1]+h*(drift[i]+drift[i+1])/2)
    if max(A)-min(A)>35 or max(D)/min(D)>1e6:
        raise ValueError("integrating factor or diffusion is ill-conditioned")
    integrand=[math.exp(t)/d for t,d in zip(A,D)]
    tail=0.;der=[0.]*(n+1)
    for i in range(n-1,-1,-1):
        tail+=h*(integrand[i]+integrand[i+1])/2
        der[i]=math.exp(-A[i])*tail
    integral=[0.]
    for i in range(n):integral.append(integral[-1]+h*(der[i]+der[i+1])/2)
    lo=[0.]*(n+1);diag=[1.]*(n+1);hi=lo[:];rhs=lo[:]
    for i in range(1,n):
        # Multiply the sign-reversed backward equation by h^2.
        lo[i]=-D[i]+b[i]*h/2;diag[i]=2*D[i];hi[i]=-D[i]-b[i]*h/2;rhs[i]=h*h
    # Reflecting ghost point f[n+1]=f[n-1], then original PDE at x=1.
    lo[n]=-1.;diag[n]=1.;rhs[n]=h*h/(2*D[n])
    fd=_tridiagonal(lo,diag,hi,rhs)
    return integral,fd


def _rel(a,b):
    scale=max(max(abs(v) for v in b),1e-14)
    return max(abs(x-y) for x,y in zip(a,b))/scale


def _digest(a):
    return hashlib.sha256(struct.pack("<%dd"%len(a),*a)).hexdigest()


def _metrics(P,points,curves,grid,ref):
    jets=[_value(P,x) for x in grid]
    scale=max(ref)
    err=[z[0]-v for z,v in zip(jets,ref)]
    PDE=[d*_value(P,x)[2]+b*_value(P,x)[1]+1 for x,(d,b) in zip(points,curves)]
    weight=math.sqrt(sum(z*z for z in ref)/len(ref))
    return dict(relative_rmse=math.sqrt(sum(z*z for z in err)/len(err))/weight,
                relative_linf=max(map(abs,err))/scale,
                ode_rms=math.sqrt(sum(y*y for y in PDE)/len(PDE)),ode_max=max(map(abs,PDE)),
                bc_absorbing=abs(jets[0][0]),bc_reflecting=abs(jets[-1][1]),
                bc_scaled=(abs(jets[0][0])+abs(jets[-1][1]))/scale,
                min_time=min(q[0] for q in jets),max_time=max(q[0] for q in jets))


def run_formula(params,seed=0):
    """Return a replayable numeric outcome or a bounded infeasible/invalid outcome."""
    try:
        if type(params) is not dict or set(params)-set(DEFAULT):
            raise ValueError("expected a dictionary with only D, b, T, n")
        if type(seed) is not int or not -(2**63)<=seed<2**63:
            raise ValueError("seed must be a signed 64-bit integer")
        cfg={**DEFAULT,**params};n=cfg["n"]
        if type(n) is not int or not 32<=n<=256:
            raise ValueError("n must be an integer from 32 through 256")
        P,Q,F=(_program(cfg[k]) for k in ("D","b","T"))
        grid=[i/(2*n) for i in range(2*n+1)]
        pairs=[_coefficients(P,Q,x) for x in grid]
        ds=[a for a,b in pairs];bs=[b for a,b in pairs]
        coarse,cfd=_solve(ds[::2],bs[::2])
        fine,fd=_solve(ds,bs)
        disagreement=_rel(fd,fine)
        refinement=_rel(coarse,fine[::2]);fd_refinement=_rel(cfd,fd[::2])
        if max(disagreement,refinement,fd_refinement)>.015:
            raise ValueError("independent solver/mesh comparison exceeds 1.5 percent")
        rng=random.Random(seed)
        scattered=[rng.random() for _ in range(2*n)]
        # Independent off-grid residuals reduce aliasing against the solver mesh.
        points=grid+scattered;ab=pairs+[_coefficients(P,Q,x) for x in scattered]
        cand=_metrics(F,points,ab,grid,fine)
        # Algebraic baseline: zero drift and spatially averaged diffusion.
        dbar=sum((ds[i]+ds[i+1])/(4*n) for i in range(2*n))
        baseline=_program("(x-x**2/2)")+(("c",1/dbar),("mul",None))
        control=_metrics(baseline,points,ab,grid,fine)
        tol=max(1e-4,6*max(disagreement,refinement,fd_refinement))
        score=1/(1+cand["relative_rmse"]+cand["ode_rms"]+cand["bc_scaled"])
        matches=(cand["relative_linf"]<=tol and cand["ode_max"]<=.003 and
                 cand["bc_scaled"]<=1e-5 and cand["min_time"]>=-1e-8*max(fine))
        ids=sorted(set([0,n,2*n]+rng.sample(range(1,2*n),8)))
        samples=[dict(x=grid[i],D=ds[i],b=bs[i],candidate=_value(F,grid[i])[0],
                      integral=fine[i],finite_difference=fd[i]) for i in ids]
        return dict(kind="formula",ok=True,params=cfg,seed=seed,score=score,matches=matches,
                    candidate=cand,control=control,control_minus_candidate_rmse=control["relative_rmse"]-cand["relative_rmse"],
                    solver=dict(relative_disagreement=disagreement,integral_refinement=refinement,
                                finite_difference_refinement=fd_refinement,candidate_relative_tolerance=tol,
                                n_coarse=n,n_fine=2*n,residual_probes=len(points)),
                    arrays=dict(grid_length=len(grid),coefficient_D_sha256=_digest(ds),drift_b_sha256=_digest(bs),
                                integral_sha256=_digest(fine),finite_difference_sha256=_digest(fd),
                                candidate_sha256=_digest([_value(F,x)[0] for x in grid]),price_table_sha256=TABLE_HASH),
                    samples=samples)
    except (ValueError,OverflowError,ZeroDivisionError,TypeError,ArithmeticError,OSError,RecursionError) as exc:
        return {"kind":"formula","ok":False,"matches":False,"score":0.,"error":str(exc)[:240]}
