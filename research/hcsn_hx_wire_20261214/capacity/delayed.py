"""Closed-form write for a long lag with an analytic uniform error bound."""
import sys
sys.dont_write_bytecode=True
import construct as c
from construct import np,arc
import json
import importlib.util

# Execute the upstream module in a separate namespace. The original arc
# constants and files are not modified by the matched-center experiment.
spec=importlib.util.spec_from_file_location("mismatched_arc",arc.__file__)
legacy=importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
legacy.EXACT_REST=(legacy.C0,legacy.P0)

def replay_old(p,x):
    low={k:p["series_"+k] for k in ("win","w","b")}
    m=legacy.layer(x,low,"arc",True)[0]
    high=legacy.layer(c.decode(m),p,"arc",True)[0]
    return c.decode(high)@p["out"][3:]

A=.684
L=c.LAMBDA
K=(1+A**2)/(3*L*L)
# Faà di Bruno with tanh derivative bounds 1,2,6,24.
B4=.65*(24*A**4 + 72*A**3 + 72*A**2 + 24*A)
BIAS=1.


def weights(T,delta,eta):
    # Ascending chain of previous messages. No biases in lower layer.
    win=np.zeros((1,T))
    win[0,0]=delta/L
    low=dict(series_win=win,series_w=np.eye(T,k=1)/L,series_b=np.zeros(T))
    x=m=u=0.
    for _ in range(T):
        C,P,*_ = arc.channels(.32+x,m)
        r=.65*(P-arc.P0)
        q=.62*x+.38*(-.8*(C-arc.C0)-r+u)
        x,u=q+.171*np.tanh(BIAS),.848*u+.152*r
        m=.35*m+.65*np.tanh(4*x)
    f=np.tanh(BIAS)
    g=np.tanh(4*q+A*f)
    d2=-1.3*A*(1.-g*g)*(1.-f*f)*(f+A*g*(1.-f*f))
    assert d2<0
    upper_in=np.zeros((T,3))
    upper_in[-1]=[eta/delta,-eta/delta,0.]
    out=np.array([0.,0.,0.,1.,1.,-2.])[:,None]/(d2*eta**2)
    p=dict(**low,win=upper_in,b=np.full(3,BIAS),w=np.zeros((3,3)),out=out,bias=np.zeros(1))
    return p,float(d2)


def evaluate(T,delta,eta):
    p,d2=weights(T,delta,eta)
    rng=np.random.default_rng(94+T)
    x=rng.uniform(-1.,1.,(97,T,1))
    x[:,0,0]=np.linspace(-1.,1.,len(x))
    y=np.zeros_like(x)
    y[:,-1,0]=x[:,0,0]**2
    z=c.stream(p,x)
    last=arc.network(p,"series",x,"arc")[0]
    np.testing.assert_allclose(last,z[:,-1],atol=5e-9,rtol=1e-8)
    exact=c.stream(p,x,exact=True)
    repaired=arc.network(p,"series",x,"arc",exact=True)[0]
    np.testing.assert_allclose(repaired,exact[:,-1],atol=5e-9,rtol=1e-8)
    wrong=replay_old(p,x)
    # The isolated legacy copy deliberately restores the earlier mismatched equilibrium.
    bound=2*T*K*delta**2 + B4*eta**2/(12*abs(d2))
    err=float(np.max(abs(z-y)))
    assert err<bound and np.max(abs(exact-y))<bound
    return dict(T=T,delta=delta,eta=eta,curvature=d2,
        memory_bound=2*T*K*delta**2,readout_bound=B4*eta**2/(12*abs(d2)),
        total_bound=bound, max_fp64=err, before_final=float(abs(z[:,:-1]).max()),
        exact_flag_error=float(abs(exact-y).max()),old_mismatch_error=float(abs(wrong-y).max()), max_abs_weight=float(abs(p["out"]).max()))


if __name__=="__main__":
    rows=[evaluate(t,1.e-4,.001) for t in (2,3,8,16,32,64)]
    for r in rows:
        print(r,flush=True)
    c.HERE.joinpath("delayed.json").write_text(json.dumps(dict(B4=B4,K=K,rest_delta=[float(arc.EXACT_REST[0]-arc.C0),float(arc.EXACT_REST[1]-arc.P0)],runs=rows),
                                            allow_nan=False,indent=2)+"\n")
