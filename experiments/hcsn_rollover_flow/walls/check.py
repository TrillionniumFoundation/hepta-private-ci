"""Independent mass, continuum and derivative checks of the moving-wall solver."""
from pathlib import Path
import json
import sys
import tempfile
import subprocess

import numpy as np
from scipy.linalg import solve_banded
from implicit.cell import TABLE,R0,channels

D=Path(__file__).resolve().parent
FILE=D/"results.json"
P=np.array([-.19,.21,.04,.045,.95,.09])
DIR=np.array([.05,-.08,.035,.02,-.24,.023])
NAMES="quote position waiting births active_age left right recovery signal".split()
MESH=((96,192),(192,192),(384,192),(768,192),(1536,192),(3072,192),
      (384,384),(384,768),(384,1536),(384,3072),(3072,768))


def python_ref(par,wave,reflect,m=96,steps=192):
    """SciPy tridiagonal solve, independently form the forward generator."""
    dt=6./steps
    u0,u1,a,b,g,sigma=par
    grid=np.arange(2*m+1)/(2*m)
    y=grid[1::2]
    yface=grid[2:-1:2]
    release=-np.expm1(-1.25*dt)

    def bounds(t,j):
        low=u0+a*np.sin(1.3*t+.45*j)
        high=u1+b*np.cos(1.1*t+.45*j)
        return low,high-low

    def kernel(x,j):
        v=np.exp(-.5*((x-(.019 if j else -.012))/.033)**2)
        return v/v.sum()
    states=[]
    for j in range(2):
        l,w=bounds(0,j)
        states.append((kernel(l+w*y,j),np.zeros(m),0.,0.,0.,0.,g*R0))
    for k in range(1,steps+1):
        t=k*dt
        src=.062*np.cos(1.4*t)-.03*np.sin(2.7*t) if wave else .065*np.sin(.9*t)+.018*np.cos(2.1*t)
        signal=0.
        result=[]
        for j in range(2):
            p,age,reservoir,births,left,right,h=states[j]
            l,w=bounds(t,j)
            lp,wp=bounds(t-dt,j)
            x=l+w*y
            ef=l+w*yface
            cost,risk,*_=channels(ef)
            rr=channels(x)[1]
            v=h-cost-g*risk+signal*.55+src*(.23 if j else 1.)
            speed=(v-(ef-(lp+wp*yface))/dt)/w
            diff=.5*(sigma/w)**2
            d=diff*m*m
            ab=np.zeros((3,m))
            ab[0,1:]=-dt*(d-.5*m*speed)
            ab[2,:-1]=-dt*(d+.5*m*speed)
            kill=.24+.15*rr if reflect else np.zeros(m)
            if not reflect:
                kill[[0,-1]]=2*d
            ab[1]=1+dt*kill-ab[0]-ab[2]
            back=release*reservoir
            p=solve_banded((1,1),ab,p+back*kernel(x,j))
            age=solve_banded((1,1),ab,age+dt*p)
            reservoir+=dt*(kill@p)-back
            births+=back
            c=w*diff*m if reflect else 2*d
            left+=dt*c*p[0]
            right+=dt*c*p[-1]
            h+=(g*(rr@p+R0*reservoir)-h)*(-np.expm1(-.03*dt))
            quote=np.expm1(x)@p
            signal=quote+(.4 if reflect else .04)*(right-left)+.005*age.sum()
            result.extend((quote,p@x,reservoir,births,age.sum(),left,right,h,signal))
            states[j]=p,age,reservoir,births,left,right,h
    return np.array(result)


def evaluate(exe,m,t,wave,reflect,args):
    instructions=[f"{m} {t} {wave} {int(reflect)} {int(omit)} {int(jac)} "+
                   " ".join(format(v,".17g") for v in x)+"\n" for x,jac,omit in args]
    payload=TABLE.astype("<f8").tobytes()+"".join(instructions).encode()
    data=subprocess.check_output([exe],input=payload).decode().splitlines()
    assert len(data)==19*len(args)
    results=[]
    for j,(x,jac,omit) in enumerate(args):
        q=np.fromstring(data[19*j],sep=" ")
        z=np.loadtxt(data[19*j+1:19*j+19]).reshape(18,7 if jac else 1)
        assert np.isfinite(z).all() and np.isfinite(q).all()
        assert q[4]>=0 and q[5]>0 and max(q[:4])<1.e-8
        results.append((z,q))
    return results


def spectral(exe,reflect):
    # Fixed endpoints. At k=0 endpoints do not move in the three differentiated coordinates.
    a=P.copy()
    a[2:4]=0
    w=a[1]-a[0]
    delta=a[-1]**2/(2*w*w)
    deriv=np.array([2/w,-2/w,2/a[-1]])
    rows=[]
    for m,t in ((48,48),(96,192),(192,768),(384,3072)):
        (z,q),=evaluate(exe,m,t,2,reflect,[(a,True,False)])
        if reflect:
            obs=z[5,[0,1,2,6]]
            ex=6*w*delta
            exact=np.r_[ex,ex*np.array([1/w,-1/w,2/a[-1]])]
            continuum=exact
            assert abs(z[6,0]-ex)<1e-10 and abs(z[4,0]-6)<1.e-9
        else:
            obs=z[2,[0,1,2,6]]
            lam=4*m*m*delta*np.sin(np.pi/(2*m))**2
            survival=(1+6*lam/t)**(-t)
            exact=np.r_[1-survival,survival*6*lam*deriv/(1+6*lam/t)]
            cont=np.exp(-6*delta*np.pi**2)
            continuum=np.r_[1-cont,cont*6*delta*np.pi**2*deriv]
            assert abs(z[4,0]-6*survival/(1+6*lam/t))<1e-9
            assert np.max(abs(z[5,[0,1,2,6]]-.5*exact))<1e-9
        rows.append([m,t,float(max(abs(obs-exact))),float(max(abs(obs-continuum)))])
    return rows


def one(exe,wave,reflect):
    tag=f"{wave}:{int(reflect)}"
    zhist=[]
    highest=np.zeros(4)
    for m,t in MESH:
        (z,q),=evaluate(exe,m,t,wave,reflect,[(P,True,False)])
        highest=np.maximum(highest,q[:4])
        zhist.append(z)
    diff=np.abs(np.diff(zhist[:6],axis=0))
    td=np.abs(np.diff([zhist[i] for i in (2,6,7,8,9)],axis=0))
    def maxima(a):
        return [[float(x[:,0].max()),float(x[:,1:].max())] for x in a]
    py=python_ref(P,wave,reflect)
    mismatch=float(max(abs(py-zhist[0][:,0])))
    errors=[]
    for step in (1.e-4,2.5e-5):
        pairs=[(P+sign*step*v,False,False) for v in np.eye(6) for sign in (1,-1)]
        fd=evaluate(exe,192,192,wave,reflect,pairs)
        v=np.stack([a[:,0] for a,b in fd]).reshape(6,2,18)
        gradient=(v[:,0]-v[:,1]).T/(2*step)
        expected=zhist[1][:,1:]
        errors.append(float(np.max(np.abs(gradient-expected)/(1+abs(expected)))))
    eps=5.e-5
    out=evaluate(exe,*MESH[-1],wave,reflect,
                 [(P+eps*DIR,False,False),(P-eps*DIR,False,False),(P,False,True)])
    main=zhist[-1]
    tangent=main[:,1:]@DIR
    direction=(out[0][0][:,0]-out[1][0][:,0])/(2*eps)
    omitted=out[2][0][:,0]-main[:,0]
    result=dict(case=tag,scipy=mismatch,residual=highest.tolist(),space=maxima(diff),
          time=maxima(td),difference=errors,fd_direction=float(np.max(abs(tangent-direction)/(1+abs(tangent)))),
          no_motion_signal=float(omitted[-1]),no_motion_max=float(abs(omitted).max()),output=main.tolist())
    print(tag,{k:v for k,v in result.items() if k!="output"},flush=True)
    return result


def verify(results):
    assert results["columns"]==NAMES and len(results["cases"])==4
    for i,item in enumerate(results["cases"]):
        assert item["case"]==f"{i//2}:{i%2}"
        assert max(item["residual"])<1e-8 and item["scipy"]<1e-11
        assert item["difference"][-1]<1e-5 and item["fd_direction"]<1e-5
        assert item["no_motion_max"]>1e-3 and abs(item["no_motion_signal"])>1e-5
        assert len(item["space"])==5 and len(item["time"])==4
        assert all(end<start for start,end in zip(item["space"][0],item["space"][-1]))
        assert all(end<start for start,end in zip(item["time"][0],item["time"][-1]))
        z=np.array(item["output"])
        assert z.shape==(18,7) and np.isfinite(z).all()
        assert min(abs(z[-1,1:]))>1.e-6
    for i,key in enumerate(("exits","regulators")):
        rows=np.array(results[key])
        assert rows.shape==(4,4) and rows[:,2].max()<1.e-9
        if i==0:
            assert np.all(rows[1:,3]*3.8<rows[:-1,3])
        else:
            assert rows[:,3].max()<1.e-9


def generate(exe):
    return dict(columns=NAMES,exits=spectral(exe,False),regulators=spectral(exe,True),
                cases=[one(exe,w,r) for w in (0,1) for r in (False,True)])


def same(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:
            same(a[k],b[k])
    elif isinstance(a,list):
        for x,y in zip(a,b,strict=True):
            same(x,y)
    elif isinstance(a,float):
        assert np.isclose(a,b,atol=2e-8,rtol=1e-8),(a,b)
    else:
        assert a==b


if __name__=="__main__":
    assert __debug__
    if "--full" in sys.argv or "--write" in sys.argv:
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/"wall"
            subprocess.run(["g++","-std=c++17","-O3","-Wall","-Wextra","-ffp-contract=off",
                            D/"transport.cpp","-o",exe],check=True)
            fresh=generate(exe)
        verify(fresh)
        if "--write" in sys.argv:
            FILE.write_text(json.dumps(fresh,indent=2,allow_nan=False)+"\n")
        same(fresh,json.loads(FILE.read_text()))
    verify(json.loads(FILE.read_text()))
    print("Checked four moving-wall models, 432 coordinate derivatives and two spectral controls.")
