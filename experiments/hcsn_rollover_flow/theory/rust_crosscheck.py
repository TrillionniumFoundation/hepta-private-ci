"""Cross-check repository R22 against a distinct Green formula, without edits.

Run from the parent of theory:
  python -m theory.rust_crosscheck /path/to/hepta-private-ci
Requires scipy, numpy, mpmath and rustc on PATH (or set RUSTC).
"""
import argparse
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import mpmath as mp
import numpy as np
from .hx import HX

PARAMS = ("r","delta","alpha","tax","C","P","sigma","xi*k","m","x")
OUTPUTS = ("B","E","F","G","d")
LOW = np.array([.079,.0195,.59,.265,6.30,61.,.15,.002,.5,.005])
HIGH = np.array([.081,.0205,.61,.275,6.48,62.4,.40,.04,2.,.60])
BASE = np.array([.08,.02,.6,.27,6.39,61.68,.23,.01,1.,.28])


def green(args):
    """Holomorphic on the R22 profile. Complex step also differentiates B."""
    r,delta,alpha,tax,C,P,sigma,ell,m,x=args
    q=r+ell
    a=(r-delta)/sigma**2-mp.mpf('.5')
    z=mp.sqrt(a*a+2*r/sigma**2)
    h=mp.sqrt(a*a+2*q/sigma**2)
    u=sigma*mp.sqrt(m)
    g=z+a
    eta=z-a
    p=P/m
    w=C/(m*q)
    D=(p-w)*mp.exp(-q*m)
    L=(1-tax)*C+p-w-D
    def v(s,t):
        return mp.exp((s-a)*t)*mp.erfc((t/u+s*u)/mp.sqrt(2))/2
    def K(y,l,t):
        Z=v(l,t)*mp.exp((l*l-y*y)*u*u/2)
        return sum((v(s,t)-Z)/(l-s) for s in (y,-y))
    U=K(a,z,0)
    T=K(h,z,0)
    B=(L/eta+D*U+w*T)/(delta/(eta-1)+alpha*T/m)
    J=w-alpha*B/m
    F=v(a,x)+v(-a,x)
    G=v(h,x)+v(-h,x)
    d=w+D*(1-F)-J*G
    def H(l,t):
        return delta*B*mp.exp(t)/(l-a-1)-L/(l-a)-D*K(a,l,t)-J*K(h,l,t)
    E=(H(z,x)+mp.exp(-g*x)*H(-z,0)-H(-z,x))/(z*sigma**2)
    return B,E,F,G,d


def reference(row):
    with mp.workdps(55):
        h=mp.mpf('1.e-21')
        args=[mp.mpf(float(t)) for t in row]
        values=np.array(green(args),float)
        jac=np.empty((5,10))
        for j in range(10):
            c=args.copy()
            c[j]+=1j*h
            jac[:,j]=[mp.im(z)/h for z in green(c)]
        return values,jac


def numpy_values(row):
    r,delta,alpha,tax,C,P,sigma,ell,m,x=row
    p=HX(r=r,delta=delta,alpha=alpha,tax=tax,C=C,P=P,sigma=sigma,k=ell,m=m)
    E,Ex,F,Fx,G,Gx,d,dx=p.raw(x)
    return [p.B,E,F,G,d],[0.,Ex,Fx,Gx,dx]


def rust_run(binfile,rows):
    data=[]
    for offset in range(0,len(rows),128):
        text="".join(" ".join(format(v,".17g") for v in row)+"\n" for row in rows[offset:offset+128])
        out=subprocess.run([str(binfile)],input=text,capture_output=True,text=True)
        if out.returncode or len(out.stdout.splitlines())!=len(rows[offset:offset+128]):
            raise RuntimeError(out.stderr)
        data.extend(json.loads(line) for line in out.stdout.splitlines())
    return np.array([r["values"] for r in data]),np.array([r["jacobian"] for r in data])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    args=parser.parse_args()
    src=args.repo/"tools"/"hcsn"/"native_value_channels_r22_20261102"
    rng=np.random.default_rng(250317)
    rows=np.vstack([BASE, list(product(*zip(LOW,HIGH))),rng.uniform(LOW,HIGH,size=(256,10))])
    rustc=os.environ.get("RUSTC","rustc")
    result=dict(order=list(PARAMS),outputs=list(OUTPUTS),nrows=len(rows),
                rustc=subprocess.check_output([rustc,"-V"],text=True).strip(),
                sources={f.name:sha256(f.read_bytes()).hexdigest() for f in sorted(src.glob('*.rs'))})
    with TemporaryDirectory() as tmp:
        exe=Path(tmp)/"r22"
        subprocess.run([rustc,"--edition=2024","-O",str(src/"main.rs"),"-o",str(exe)],check=True)
        vals,jac=rust_run(exe,rows)
        rejected=[]
        for x in [-.05,0.,.004,.601]:
            row=BASE.copy()
            row[-1]=x
            proc=subprocess.run([str(exe)],input=" ".join(str(v) for v in row)+"\n",
                                text=True,capture_output=True)
            if proc.returncode==2 and "log-distance" in proc.stderr:
                rejected.append(x)
        result["log_margin_rejected"]=rejected
        if len(rejected)!=4:
            raise AssertionError("Out-of-profile probes should be rejected")
    approx,grad=map(np.array,zip(*(numpy_values(r) for r in rows)))
    result.update(numpy_max_abs=np.max(abs(approx-vals),axis=0).tolist(),
                  numpy_max_abs_dx=np.max(abs(grad-jac[:,:,-1]),axis=0).tolist())
    # Include all-low and all-high, the anchor, 63 more corners and 64 interiors.
    ids=np.r_[0,1,1024,rng.choice(np.arange(2,1024),63,replace=False),
              rng.choice(np.arange(1025,len(rows)),64,replace=False)]
    hi,hjac=map(np.array,zip(*(reference(rows[i]) for i in ids)))
    err=np.abs(hjac-jac[ids])
    scaled=err/(1+np.abs(hjac))
    i,j,k=np.unravel_index(np.argmax(err),err.shape)
    result.update(mpmath_nrows=len(ids),mpmath_max_abs=np.max(abs(hi-vals[ids]),axis=0).tolist(),
                  jac_max_abs=err.max(axis=0).tolist(),jac_max_scaled=scaled.max(axis=0).tolist(),
                  max_abs=float(err.max()),max_scaled=float(scaled.max()),
                  worst_case={"inputs":rows[ids[i]].tolist(),"output":OUTPUTS[j],"parameter":PARAMS[k],
                              "rust":float(jac[ids[i],j,k]),"mpmath":float(hjac[i,j,k])})
    if not (max(result["numpy_max_abs"])<1.e-8 and max(result["numpy_max_abs_dx"])<1.e-8
            and max(result["mpmath_max_abs"])<1.e-8 and result["max_scaled"]<1.e-8):
        raise AssertionError(result)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
