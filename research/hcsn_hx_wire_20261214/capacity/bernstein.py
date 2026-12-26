"""Construct a finite program for a vectorized callable on prefix cubes.

This is a small-horizon implementation of the proof. The polarization loop
visits (n+1)^(td) * 2^(ntd) summands before merging equal directions.
"""
import sys
sys.dont_write_bytecode=True
from itertools import product
from math import comb,factorial,prod
import json
import construct as c
from construct import arc,np,HERE


def expand(values,indices,n,dims):
    """Multidimensional Bernstein values to normalized powers of affine forms."""
    p=n*dims
    forms={}
    const=np.zeros(values.shape[1])
    scale=p**p/(2**p*factorial(p))
    if np.all(values==values[0]):
        return values[0].copy(),forms
    for index,val in zip(indices,values):
        coeff=prod(comb(n,j) for j in index)*scale*val
        polarity=sum(([1]*j+[-1]*(n-j) for j in index),[])
        for signs in product((-1,1),repeat=p):
            # factors y_i=(1+x_i)/2 or 1-y_i=(1-x_i)/2
            vec=[sum(a*b for a,b in zip(signs[i*n:(i+1)*n],polarity[i*n:(i+1)*n]))
                 for i in range(dims)]+[sum(signs)]
            weight=coeff*prod(signs)
            if not any(vec[:-1]):
                const+=weight*(vec[-1]/(2*p))**p
                continue
            if next(v for v in vec if v)<0:
                vec=[-v for v in vec]
                weight=weight*((-1)**p)
            key=tuple(vec)
            forms[key]=forms.get(key,0.)+weight
    return const,{key:v for key,v in forms.items() if np.any(v)}


def basis(t,d,n,J,A,indices,values):
    p=t*d*n
    const,forms=expand(values,indices,n,t*d)
    # Limiting values correspond to v=+/-1, not a finite hard switch.
    state=0.
    a=m=0.
    for i in range(t):
        C,P,*_=arc.channels(.32+state,m)
        risk=.65*(P-arc.P0)
        shift=.62*state+.38*(-.8*(C-arc.C0)-risk+a)
        state=shift-.171
        a=.848*a+.152*risk
        m=.35*m+.65*np.tanh(4*state)
    def signal(v):
        return .65*(np.tanh(4*shift+.684*v)-np.tanh(4*shift))
    minus=signal(-1.)
    D=signal(1.)-minus
    grid=np.linspace(-1.,1.,J+1)
    increments=np.diff(grid**p)
    dirs,bias,out=[],[],[]
    for raw,alpha in forms.items():
        v=np.asarray(raw)/(2*p)
        dirs.append(np.broadcast_to(A*v[:-1],(J,t*d)))
        bias.append(A*(v[-1]-grid[1:]))
        out.append(increments[:,None]*alpha/D)
        const+=alpha*((-1.)**p-increments.sum()*minus/D)
    # A constant term, then a common reference cell.
    dirs.append(np.zeros((1,t*d)))
    bias.append(np.ones(1))
    out.append((const/signal(np.tanh(1.)))[None,:])
    V,B,W=np.vstack(dirs),np.concatenate(bias),np.vstack(out)
    mass=sum(float(np.linalg.norm(a,ord=np.inf)) for a in forms.values())
    report=dict(t=t,queries=len(values),directions=len(forms),cells=len(B)+1,
                power=p,coefficient_bound=mass,tail_gap=float(D),
                staircase_bound=mass*(4.*p/J+4*c.LAMBDA*np.exp(-2*A/J)/D))
    return (V,B,W),report


def evaluate_tail(block,start,t,x):
    V,b,w=block
    z=x[:,:start+1].reshape(len(x),-1)@V.T+b
    now=c.ridge_tail(t,start,z)[...,-1]
    reference=c.ridge_tail(t,start,0.)[-1]
    return (now-reference)@w


def compile_callable(target,T,d,n,J,A,delta,K):
    """target(prefix_array)->array[batch,k]. All token coordinates in [-1,1]."""
    if T<1 or d<1 or n<1 or J<1 or A<=0 or delta<=0 or K<=2*A+1:
        raise ValueError("invalid construction parameters")
    low,R,clock=c.bottom(T,d,delta)
    program,reports=[],[]
    win,bs,out=[],[],[]
    for t in range(1,T+1):
        indices=list(product(range(n+1),repeat=d*t))
        x=2.*np.asarray(indices,dtype=float).reshape(len(indices),t,d)/n-1.
        values=np.asarray(target(x),dtype=float).copy()
        if values.ndim!=2 or len(x)!=len(values):
            raise ValueError("expected one output vector per prefix")
        for j,block in enumerate(program):
            values-=evaluate_tail(block,j,t,x)
        block,report=basis(t,d,n,J,A,indices,values)
        program.append(block)
        reports.append(report)
        V,b,w=block
        # Rows of V are in chronological order. The history bank reads
        # newest first and stores each input channel contiguously.
        ordered=np.zeros((len(V),d,T))
        ordered[:,:,:t]=V.reshape(len(V),t,d)[:,::-1].transpose(0,2,1)
        data=(ordered@R).reshape(len(V),d*T)
        gate=K*clock[:,t-1]
        win.append(np.column_stack([data,np.broadcast_to(gate,(len(V),T))]))
        bs.append(b-K)
        out.append(w)
        win.append(np.r_[np.zeros(d*T),gate][None,:])
        bs.append(np.array([-K]))
        out.append(-w.sum(0)[None,:])
    weights=np.vstack(out)
    p={"series_"+k:v for k,v in low.items()}
    p.update(win=np.vstack(win).T,b=np.concatenate(bs),w=np.zeros((len(weights),len(weights))),
             out=np.vstack([np.zeros_like(weights),weights]),bias=np.zeros(weights.shape[1]))
    return p,reports


def check_expansion():
    rng=np.random.default_rng(777)
    errors=[]
    for n,d in ((1,3),(2,2),(3,2)):
        indices=list(product(range(n+1),repeat=d))
        vals=rng.normal(size=(len(indices),2))
        const,forms=expand(vals,indices,n,d)
        x=rng.uniform(-1.,1.,(107,d))
        y=(1.+x)/2
        a=np.broadcast_to(const,(len(x),2)).copy()
        b=np.zeros_like(a)
        for raw,co in forms.items():
            v=np.asarray(raw)/(2*n*d)
            a+=(x@v[:-1]+v[-1])[:,None]**(n*d)*co
        for idx,val in zip(indices,vals):
            w=prod(comb(n,k)*y[:,j]**k*(1-y[:,j])**(n-k) for j,k in enumerate(idx))
            b+=w[:,None]*val
        errors.append(float(abs(a-b).max()))
    assert max(errors)<1.e-12
    return errors


def target(x):
    if x.shape[1]==1:
        return np.full((len(x),1),.25)
    return (x[:,0,0]*x[:,1,0])[:,None]


def run():
    x=np.stack(np.meshgrid(*([np.linspace(-1.,1.,29)]*2)),axis=-1).reshape(-1,2,1)
    y=np.stack([target(x[:,:t]) for t in (1,2)],1)
    rows=[]
    for J in (8,32,128):
        A=4.*J
        p,report=compile_callable(target,2,1,1,J,A,1.e-7,2*A+32.)
        pred=np.concatenate([c.stream(p,z) for z in np.array_split(x,10)])
        last=arc.network(p,"series",x[:11],"arc")[0]
        np.testing.assert_allclose(last,pred[:11,-1],atol=1e-9)
        rows.append(dict(J=J,slope=A,steps=report,grid=len(x),
                         upper_width=len(p["b"]),per_step=abs(pred-y).max((0,2)).tolist()))
    return dict(expansion_errors=check_expansion(),runs=rows)


if __name__=="__main__":
    output=run()
    print(output)
    (HERE/"bernstein.json").write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
