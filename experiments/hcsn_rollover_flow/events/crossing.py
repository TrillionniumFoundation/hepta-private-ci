"""Coupled crossing-time derivatives for the continuous, stitched HX vector field."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
import json
from fractions import Fraction as Q
from pathlib import Path
import subprocess
import tempfile
import sys

import numpy as np
from scipy.integrate import solve_ivp
from implicit.cell import TABLE, DIGEST, channels, R0

D=Path(__file__).resolve().parent
NAMES="amplitude width A_to_B B_to_A delta_A delta_B eps_A eps_B rho_A rho_B theta".split()
P=np.array([-.5,1.,.04,.004,.45,.45,.0135,.0135,1.,1.,.05])
N=len(P)
T=np.ascontiguousarray(TABLE,dtype=np.float64)


@contextmanager
def runner():
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"trace.so"
        subprocess.run(["g++","-O3","-std=c++17","-shared","-fPIC","-ffp-contract=off",
                        D/"trace.cpp","-o",exe],check=True)
        f=ct.CDLL(str(exe)).trace
        ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags="C_CONTIGUOUS")
        f.argtypes=[ptr,ptr,ct.c_int,ct.c_int,ptr]
        f.restype=ct.c_int
        def evaluate(p=P,n=48,grad=True):
            out=np.zeros((6,6+4*N))
            num=f(T,np.ascontiguousarray(p,dtype=np.float64),n,int(grad),out)
            if num<0:
                raise ValueError("Invalid or non-transverse path")
            return out[:num]
        yield evaluate


def physical(t,y,p=P,drive=0.):
    a,w,ab,ba,da,db,ea,eb,ra,rb,theta=p
    s,h,z,k=y
    c,r,_,_=channels(np.array([s,z]))
    left,right=ra*r[0]-h,rb*r[1]-k
    return np.array([da*(drive+ba*np.expm1(z)-c[0]-left),ea*left,
                     db*(ab*np.expm1(s)-c[1]-right),eb*right])


def diff(f,n,rel):
    out=[]
    for j,x in enumerate(P):
        d=abs(x)*rel
        v=np.zeros_like(P)
        v[j]=d
        lo=f(P-v,n,False)
        hi=f(P+v,n,False)
        assert len(lo)==len(hi)==6 and np.all(lo[:,1]*hi[:,1]>0)
        out.append((hi[:,0]-lo[:,0])/(2*d))
    return np.array(out).T


def independent():
    """Direct Python field; independent DOP853 steps and event locator."""
    a,w=P[:2]
    ini=np.array([0.,R0,0.,R0])
    def hit(t,y):
        return y[2]+P[-1]
    opts=dict(method="DOP853",rtol=2.e-12,atol=1.e-14,events=hit,max_step=.25)
    first=solve_ivp(lambda t,y:physical(t,y,drive=a),(0.,w),ini,**opts)
    assert first.success and not first.t_events[0].size
    second=solve_ivp(physical,(w,400.),first.y[:,-1],**opts)
    assert second.success and len(second.t_events[0])==6
    return second.t_events[0]


def grazing():
    """An exact tangency at time zero. Change only the detector, not the trajectory."""
    c,r,_,_=channels(-P[-1])
    state=np.array([0.,R0,-P[-1],c+r])
    f=physical(0.,state)
    acc=P[5]*(P[2]*f[0]+f[3])
    assert abs(f[2])<1.e-16 and acc>0
    rows=[]
    for offset in [1.e-5,1.e-7,1.e-9]:
        def hit(t,y):
            return y[2]+P[-1]-offset
        hit.terminal=True
        pair=[]
        for sign in (-1.,1.):
            q=solve_ivp(physical,(0.,sign*.5),state,events=hit,method="DOP853",
                        rtol=2.e-13,atol=1.e-15,max_step=.01)
            assert q.success and len(q.t_events[0])==1
            time=q.t_events[0][0]
            speed=physical(time,q.y_events[0][0])[2]
            assert sign*time>0. and sign*speed>0.
            pair.append(dict(time=float(time),inverse_speed=float(1./speed),
                             scaled=float(time*sign/np.sqrt(2.*offset/acc))))
        rows.append(dict(offset=offset,fall=pair[0],rise=pair[1]))
    assert max(abs(rows[-1][k]["scaled"]-1) for k in ("fall","rise"))<.001
    return dict(acceleration=float(acc),examples=rows)


def worst(a,b):
    return float(np.max(abs(a-b)/(1.+abs(b))))


def knots():
    """Check the two stitched channels at all 4,095 internal knots exactly."""
    assert T.shape==(4096,8)
    for k in (0,4):
        for i in range(4095):
            a,b,c,d=map(Q,T[i,k:k+4])
            v,w=map(Q,T[i+1,k:k+2])
            assert a+b+c+d==v and b+2*c+3*d==w


def run():
    times=independent()
    cases=[]
    with runner() as evaluate:
        uncoupled=P.copy()
        uncoupled[2]=0.
        assert len(evaluate(uncoupled,16,False))==0
        prior=None
        for n in (32,64,128,256):
            y=evaluate(n=n)
            assert y.shape==(6,6+4*N) and np.isfinite(y).all()
            assert np.all(np.sign(y[:,1])==[-1,1]*3)
            fg,rev,fixed,shifted=np.split(y[:,6:],4,axis=1)
            row=dict(steps_per_time=n,max_time_difference=float(abs(y[:,0]-times).max()),
                     min_abs_speed=float(abs(y[:,2]).min()),max_residual=float(abs(y[:,3]).max()),
                     reverse_gap=worst(fg,rev),fixed_shift_gap=worst(fixed,shifted),
                     interpolant_gap=worst(fg,fixed))
            if prior is not None:
                row["refinement_gap"]=worst(prior,fixed)
            prior=fixed
            if n==64:
                probes=[]
                for h in (1.e-4,1.e-5):
                    fd=diff(evaluate,n,h)
                    probes.append(dict(relative_step=h,discrete_gap=worst(fd,fg),
                                       continuous_gap=worst(fd,fixed)))
                    print("finite differences",probes[-1],flush=True)
            cases.append(row)
            print("refinement",row,flush=True)
        assert cases[-1]["refinement_gap"]<2.e-6
        events=[]
        for i in range(6):
            event=dict(index=i+1,time=float(y[i,0]),dop853=float(times[i]),speed=float(y[i,2]),
                       knot_index_variation=int(y[i,4]))
            if i in (2,4):
                event.update(continuous=fixed[i].tolist(),rk4=fg[i].tolist(),reverse=rev[i].tolist(),
                             coarse_fd=fd[i].tolist(),finest_vs_coarse_fd=worst(fd[i],fixed[i]))
            events.append(event)
        # Unit first-order correction toward a prescribed 0.25 time advance.
        # Only the two coupling weights change. No threshold or clock is updated.
        target=y[4,0]-.25
        q=P.copy()
        current=y
        calibration=[]
        for i in range(3):
            g=current[4,6+N+2:6+N+4]
            q[2:4]-=(current[4,0]-target)*g/(g@g)
            current=evaluate(q,256,True)
            assert len(current)==6 and np.all(y[:,1]*current[:,1]>0.)
            calibration.append(dict(target=float(target),weights=q[2:4].tolist(),
                                    achieved=float(current[4,0]),residual=float(abs(current[4,0]-target))))
            print("calibration",calibration[-1],flush=True)
    return dict(calibration=calibration,raw_sha256=DIGEST,joined_sha256=sha256(TABLE.astype("<f8").tobytes()).hexdigest(),
                names=NAMES,params=P.tolist(),disconnected_count=0,refinement=cases,
                finite_difference=probes,events=events,grazing=grazing())


def check(result):
    knots()
    steps=result["calibration"]
    assert steps[2]["residual"]<steps[1]["residual"]<steps[0]["residual"]<.25
    assert steps[2]["residual"]<1.e-4
    assert result["params"]==P.tolist() and result["names"]==NAMES
    assert result["raw_sha256"]==DIGEST
    assert result["joined_sha256"]==sha256(TABLE.astype("<f8").tobytes()).hexdigest()
    assert result["disconnected_count"]==0
    rows=result["refinement"]
    assert [z["steps_per_time"] for z in rows]==[32,64,128,256]
    assert max(z["max_time_difference"] for z in rows)<2.e-5
    assert max(z["reverse_gap"] for z in rows)<1.e-10
    assert max(z["max_residual"] for z in rows)<1.e-13
    assert min(z["min_abs_speed"] for z in rows)>.0054
    assert max(rows[-1][s] for s in ["fixed_shift_gap","interpolant_gap"])<2.e-7
    assert rows[-1]["refinement_gap"]<2.e-6
    assert result["finite_difference"][-1]["discrete_gap"]<5.e-6
    assert result["finite_difference"][-1]["continuous_gap"]<6.e-6
    events=result["events"]
    assert len(events)==6 and 165<events[2]["time"]<166 and 330<events[4]["time"]<331
    for e in [events[2],events[4]]:
        assert e["finest_vs_coarse_fd"]<2.e-5 and e["speed"]<-.0054
        assert abs(e["continuous"][-1]+1/e["speed"])<1.e-9
    assert result["grazing"]["acceleration"]>0


def compare(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:
            compare(a[k],b[k])
    elif isinstance(a,list):
        for x,y in zip(a,b,strict=True):
            compare(x,y)
    elif isinstance(a,float):
        assert abs(a-b)<2.e-7*(1.+abs(b)), (a,b)
    else:
        assert a==b


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Requires enabled assertions")
    path=D/"results.json"
    if "--summary" not in sys.argv:
        result=run()
        check(result)
        if "--write" in sys.argv:
            path.write_text(json.dumps(result,indent=2)+"\n")
    saved=json.loads(path.read_text())
    check(saved)
    if "--summary" not in sys.argv:
        compare(result,saved)
    print("Verified crossing diagnostics.")
