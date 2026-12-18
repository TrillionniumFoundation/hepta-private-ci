"""Trade additional physical barrier channels for robustness to quantization."""
import sys
sys.dont_write_bytecode=True
import construct as c
from construct import np,arc,HERE
from assess import rounded
import json

# Each (amplitude, coefficient) multiplies a copy of the history bank.
RAILS={"one":[(1.,1.)],"central":[(1.,.5),(-1.,-.5)],
       "richardson":[(1.,-1./6),(-1.,1./6),(.5,4./3),(-.5,-4./3)]}


def calibrated(spec,delta,off,kind,quant_clock):
    T=len(spec[-1])
    p=c.compile_network(spec,delta,K=-32.*off)
    assert p["series_win"].shape==(1,2*T)
    rails=RAILS[kind]
    assert np.isclose(sum(r*w for r,w in rails),1.)
    n=(len(rails)+1)*T
    w=np.zeros((n,n))
    u=np.zeros((1,n))
    b=np.zeros(n)
    upper=np.zeros((n,len(p["b"])))
    for j,(r,g) in enumerate(rails):
        ij=slice(j*T,(j+1)*T)
        w[ij,ij]=p["series_w"][:T,:T]
        u[:,ij]=r*p["series_win"][:,:T]
        upper[ij]=g*p["win"][:T]
    w[-T:,-T:]=p["series_w"][-T:,-T:]
    b[-T:]=p["series_b"][-T:]
    upper[-T:]=p["win"][-T:]
    if quant_clock:
        # No labels or target values enter calibration. The clock is input-independent.
        z=arc.layer(np.zeros((1,T,1)),dict(win=u,b=b,w=w),"arc")[0][0,:,-T:]
        rounded_B=(arc.B0+arc.DB*z).astype(np.float32).astype(float)
        measured=(rounded_B-arc.B0)/arc.DB
        upper[-T:]=np.linalg.solve(measured,c.decode(z)@upper[-T:])
    return dict(p,series_w=w,series_win=u,series_b=b,win=upper)


def evaluate(T,off):
    spec=c.solve(T,32,3.,off=off)
    x=np.random.default_rng(5194).uniform(-1.,1.,(64,T,1))
    x=np.concatenate([x,np.ones((1,T,1)),-np.ones((1,T,1)),np.zeros((1,T,1))])
    y=c.truth(x)
    rows=[]
    for delta in (1.e-6,.001,.01,.03,.08):
        for kind in RAILS:
            for quant in (False,True):
                p=calibrated(spec,delta,off,kind,quant)
                pred=rounded(p,x)
                err=np.abs(pred-y)
                rows.append(dict(delta=delta,kind=kind,clock=quant,lower_width=len(p["series_b"]),
                                 max_error=float(err.max()),mean_error=float(err.mean())))
                if kind=="richardson" and quant and delta==.03:
                    print("calibrated",T,rows[-1],flush=True)
    return rows


if __name__=="__main__":
    data={T:evaluate(T,-1. if T==3 else 1.) for T in (3,5)}
    for T,d in data.items():
        print(T,min(d,key=lambda x:x["max_error"]))
    (HERE/"precision.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
