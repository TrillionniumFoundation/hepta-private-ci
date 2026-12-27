"""C1 nominal reset, real error bounds and implicit-function tangent tests."""
import json
from fractions import Fraction as Q
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import brentq
from graded.refine import decimal
from implicit.cell import channels, step, prescribe, R0
from implicit.certify import bern, grid
from reset import plan_bound as P
from reset.plan import starts

WIDTHS=(Q("1e-10"),Q("4e-5"))
F,T=P.F,P.T
A,B,MU,NU=T.A,T.B,T.MU,T.NU
RHO=1-NU
DC,DR=Q("1.287"),Q("1.443")
LEFT,RIGHT=P.a,Q(".50")


def bounds(d,hard):
    # At fixed level, hard-saturated dynamics give the projection of that
    # level between the two attainable fast successors. The hard projection
    # is jointly nonexpansive in the sup norm. Each smoothed max costs d/4.
    assert d>0 and P.cap+d/2<F.U_BOUND
    ds=dh=peak_s=peak_h=Q(0)
    fast=[Q(0)]
    for _ in range(9):
        old=ds
        ds=(2/F.LO-1)*ds+2*MU*dh/F.LO+A*d/F.LO
        dh=RHO*dh+NU*DR*(old+ds)/2
        peak_s,peak_h=max(peak_s,ds),max(peak_h,dh)
        fast.append(ds+d/2)
    fast.extend([Q(0)]*58)
    assert len(fast)==68
    assert P.b+peak_s<F.S_BOUND and Q(".4")+peak_h<F.H_BOUND
    assert P.b+max(fast)<Q(".561")
    # Recompute h from the planned positions. The terminal residual changes
    # at the SAME trial x, without an inverse-slope multiplier.
    delta_h=peak_plan_h=extra_drive=Q(0)
    for t in range(1,68):
        both=fast[t-1]+fast[t]
        extra_drive=max(extra_drive,both*(1/(2*A)+(DC+DR)/2)+delta_h/(1+B))
        delta_h=RHO*delta_h+NU*DR*both/2
        peak_plan_h=max(peak_plan_h,delta_h)
    left=Q(hard["left_margin"])-delta_h
    right=Q(hard["quick"]["right_margin"])-delta_h
    assert min(left,right)>0 and Q(hard["quick"]["slope_floor"])>Q(".003")
    assert DR*(1-RHO**67)*(RIGHT-LEFT)/2**27<Q("3.456e-9")
    # The unchanged last two steps use the small smoothed terminal residual,
    # not a claim that the hard trajectory at the new root ends at rest.
    track=hard["track"]
    assert Q(track["last_drive"])<P.cap and Q(track["residual"])==Q("1e-8")
    # Explicit tracking allowance from plan_bound.finish and its quiet metric.
    applied=Q(track["max_actual_drive"])+extra_drive
    assert applied<F.U_BOUND
    assert P.b+max(fast)+Q(track["fast"])+P.DS<F.S_BOUND
    assert Q(".4")+peak_plan_h+Q(track["slow"])+P.DH<F.H_BOUND
    assert Q(str(track["norm_upper"]))<T.REST_S
    return dict(width=str(d),edge_s=decimal(peak_s),edge_h=decimal(peak_h),
                reference_s=decimal(max(fast)),reference_h=decimal(peak_plan_h),
                terminal_difference=decimal(delta_h),extra_drive=decimal(extra_drive),
                actual_drive=decimal(applied),left_margin=decimal(left,True),right_margin=decimal(right,True))


def proof():
    hard=P.check()
    assert hard["horizon"]==67 and hard["quick"]["entering"]==10
    assert LEFT==Q("-.04") and P.b==Q(".56") and P.cap==Q(".528")
    assert A==Q(".225") and B==Q(".00675")
    # Extend strict decrease across the small smooth displacement.
    for i,(_,_,_,dr) in enumerate(T.POLY):
        if grid(i)<=Q(".561") and grid(i+1)>=Q("-.561"):
            assert max(bern(dr))<0
    return dict(cases=[bounds(d,hard) for d in WIDTHS],
                minimum_abs_partial_x=hard["quick"]["slope_floor"],
                terminal_norm_upper=hard["track"]["norm_upper"],
                bisection_residual=decimal(DR*(1-RHO**67)*(RIGHT-LEFT)/2**27))


def maximum(x,y,d):
    """C1 smoothed max, and derivative w.r.t. the first argument."""
    z=x-y
    w=np.clip((z+d)/(2*d),0.,1.)
    v=np.where(z>=d,x,np.where(z<=-d,y,y+d*w*w))
    return v,w


def clip(x,lo,hi,d):
    """Return the value and weights on (x, lo, hi), even for crossed bounds."""
    y,p=maximum(x,lo,d)
    v,q=maximum(-y,-hi,d)
    return -v,p*q,(1-p)*q,1-q


a,b,nu,rho=map(float,(A,B,NU,RHO))
dt=2*a
cap=float(P.cap)


def edges(s,h,d):
    goal=np.array([float(LEFT),float(RIGHT)])[:,None]
    s,h=s[None],h[None]
    ds=np.broadcast_to([1.,0.],s.shape+(2,))
    dh=np.broadcast_to([0.,1.],s.shape+(2,))
    out,der=[],[]
    for _ in range(9):
        u,_=prescribe(s,h,goal,dt,1.)
        _,_,dc,dr=channels((s+goal)*.5)
        du=(-1/dt+.5*(dc+dr/(1+b)))[...,None]*ds-dh/(1+b)
        u,w,_,_=clip(u,-cap,cap,d)
        nxt,t=step(s,h,u,dt,1.)
        _,_,dc,dr=channels((s+nxt)*.5)
        dm=(ds+a/(1+b)*dh+a*w[...,None]*du)/(1+a*(dc+dr/(1+b)))[...,None]
        ds=2*dm-ds
        dh=rho*dh+nu*dr[...,None]*dm
        s,h=nxt,t
        out.append(s)
        der.append(ds)
    return np.array(out),np.array(der)


def shot(s,h,x,e,d,partials=False):
    # The first ten midpoints include the transition from reference 9 to x.
    z,wx,wl,wu=clip(x,e[0][:,0],e[0][:,1],d)
    pre=np.vstack((s,z,x))
    _,r,_,dr=channels(.5*(pre[1:]+pre[:-1]))
    weights=nu*rho**np.arange(66,56,-1,dtype=float)
    _,tail,_,dtail=channels(np.array([x,.7*x,.2*x]))
    last=np.array([rho**2*(1-rho**55),nu*rho,nu])
    value=rho**67*h+(weights[:,None]*r).sum(0)+(last[:,None]*tail).sum(0)-R0
    if not partials:
        return value
    # Columns ds0, dh0, dx. The two edge paths do not depend on x.
    tangent=np.zeros(pre.shape+(3,))
    tangent[0,:,0]=1
    tangent[-1,:,2]=1
    tangent[1:-1,:,:2]=wl[...,None]*e[1][:,0]+wu[...,None]*e[1][:,1]
    tangent[1:-1,:,2]=wx
    jac=((weights[:,None]*dr)[...,None]*.5*(tangent[:-1]+tangent[1:])).sum(0)
    jac[:,1]+=rho**67
    jac[:,2]+=((last*np.array([1.,.7,.2]))[:,None]*dtail).sum(0)
    return value,jac,z,tangent[1:-1]


def plan(s,h,d,rounds=53,polish=0):
    """One nominal plan and tangent columns for each pair of initial observations."""
    s,h=np.atleast_1d(s).astype(float),np.atleast_1d(h).astype(float)
    assert s.shape==h.shape and s.ndim==1
    e=edges(s,h,d)
    lo,hi=np.full_like(s,float(LEFT)),np.full_like(s,float(RIGHT))
    assert np.all(shot(s,h,lo,e,d)>0) and np.all(shot(s,h,hi,e,d)<0)
    for _ in range(rounds):
        mid=.5*(lo+hi)
        f=shot(s,h,mid,e,d)
        lo,hi=np.where(f>0,mid,lo),np.where(f<0,mid,hi)
        zero=f==0
        lo,hi=np.where(zero,mid,lo),np.where(zero,mid,hi)
    x=.5*(lo+hi)
    for _ in range(polish):
        f,jac,_,_=shot(s,h,x,e,d,True)
        x=np.clip(x-f/jac[:,2],lo,hi)
    value,jac,z,tangent=shot(s,h,x,e,d,True)
    assert np.all(jac[:,2]<-.003)
    dx=-jac[:,:2]/jac[:,2:3]
    refs=np.empty((67,len(s)))
    refs[:9],refs[9:65],refs[65],refs[66]=z,x,.4*x,0
    dz=np.empty(refs.shape+(2,))
    dz[:9]=tangent[:,:,:2]+tangent[:,:,2:]*dx
    dz[9:65],dz[65],dz[66]=dx,.4*dx,0
    # Emit nominal commands AND their derivatives, including h along the plan.
    ds=np.broadcast_to([1.,0.],s.shape+(2,))
    dh=np.broadcast_to([0.,1.],s.shape+(2,))
    commands=np.empty_like(refs)
    du=np.empty_like(dz)
    for i,(t,y) in enumerate(zip(refs,dz,strict=True)):
        c,r,dc,dr=channels(.5*(s+t))
        dm=.5*(ds+y)
        commands[i]=(t-s)/dt+c+(r-h)/(1+b)
        du[i]=(y-ds)/dt+(dc+dr/(1+b))[:,None]*dm-dh/(1+b)
        s,h=t,rho*h+nu*r
        ds,dh=y,rho*dh+nu*dr[:,None]*dm
    assert abs(h-R0-value).max()<1.e-13
    assert abs(dh).max()<1.e-10 and abs(commands).max()<.53
    return dict(x=x,dx=dx,z=refs,dz=dz,u=commands,du=du,residual=value,partial=jac[:,2])


def compare(s,h,d,epsilon):
    center=plan(s,h,d)
    result={}
    for i in (0,1):
        plus=plan(s+epsilon*(i==0),h+epsilon*(i==1),d)
        minus=plan(s-epsilon*(i==0),h-epsilon*(i==1),d)
        for name in ("x","z","u"):
            fd=(plus[name]-minus[name])/(2*epsilon)
            est=center["d"+name][...,i]
            err=abs(fd-est)
            result[name]=max(result.get(name,0.),float(err.max()))
            key=name+"_scaled"
            result[key]=max(result.get(key,0.),float((err/(1+abs(est))).max()))
    return result


def shoulder_test(d):
    """Independently rebuild and re-solve a real shoulder with 65-digit arithmetic."""
    import mpmath as mp
    from implicit.cell import TABLE
    def near(h):
        s0,h0=np.array([-.2]),np.array([h])
        e=edges(s0,h0,d)
        return float(shot(s0,h0,e[0][0,1],e,d)[0])
    # Force the first reference to the centre of the upper shoulder.
    s=-.2
    h=brentq(near,.18,.21,xtol=1.e-15)
    base=plan(s,h,d)
    estimates=[plan(s,h,d,27,k) for k in range(3)]+[base]
    e=edges(np.array([s]),np.array([h]),d)
    relative_gap=abs(float(e[0][0,1,0]-base["x"][0]))/d
    assert relative_gap<.001
    # Also exercise the edge planner exactly at its *command* shoulder.
    hcmd=.22
    scmd=brentq(lambda t:prescribe(t,hcmd,-.04,.45,1.)[0]+cap,.1,.2,xtol=1.e-15)
    command_edge=edges(np.array([scmd]),np.array([hcmd]),d)[1][0,0,0]
    with mp.workdps(65):
        m=mp.mpf
        aa,bb,lim=m(".225"),m(".00675"),m(".528")
        nu0=2*bb/(1+bb)
        rho0=1-nu0
        w=m(str(d))
        eps=w*m("1.e-6")
        def field(t):
            coord=(t+m("8.05"))*256
            j=int(coord)
            p=coord-j
            def value(i):
                a,b,c,d=(m(float(q)) for q in TABLE[j,i:i+4])
                return a+p*(b+p*(c+p*d))
            return t*value(0),m("1.5")*value(4)
        def risk(t):
            return field(t)[1]
        def drive(f,g,t):
            c,r=field((f+t)/2)
            return (t-f)/(2*aa)+c+(r-g)/(1+bb)
        def softpos(t):
            return 0 if t<=-w else (t if t>=w else (t+w)**2/(4*w))
        def clamp(y,l,u):
            return u-softpos(u-l-softpos(y-l))
        def advance(f,g,t):
            u=clamp(drive(f,g,t),-lim,lim)
            z=mp.findroot(lambda y:drive(f,g,y)-u,(f,t))
            return z,rho0*g+nu0*risk((f+z)/2)
        def solve(f,g):
            l,lh,u,uh=f,g,f,g
            edge=[]
            for _ in range(9):
                l,lh=advance(l,lh,m("-.04"))
                u,uh=advance(u,uh,m(".5"))
                edge.append((l,u))
            def path(x):
                return [clamp(x,p,q) for p,q in edge]+[x]*56+[m(".4")*x,m(0)]
            def value(x):
                old,h0=f,g
                # Direct 67-step slow iteration, independent of the compressed tail.
                for z in path(x):
                    h0=rho0*h0+nu0*risk((old+z)/2)
                    old=z
                return h0-risk(m(0))
            guess=m(float(base["x"][0]))
            root=mp.findroot(value,(guess-w/128,guess+w/128))
            z=path(root)
            old,h0=f,g
            us=[]
            for t in z:
                us.append(drive(old,h0,t))
                h0=rho0*h0+nu0*risk((old+t)/2)
                old=t
            assert abs(h0-risk(m(0)))<m("1.e-45")
            return [root]+z+us
        err=scaled=cmd_err=0.
        jacobians=np.array([np.vstack((t["dx"],t["dz"][:,0,:],t["du"][:,0,:]))
                            for t in estimates])
        deviations=np.zeros(len(estimates))
        for i in (0,1):
            df,dg=(eps,0) if i==0 else (0,eps)
            up=solve(m(s)+df,m(h)+dg)
            down=solve(m(s)-df,m(h)-dg)
            fd=np.array([float((p-q)/(2*eps)) for p,q in zip(up,down,strict=True)])
            differences=abs(fd-jacobians[:,:,i])
            deviations=np.maximum(deviations,differences.max(1))
            delta=differences[-1]
            err=max(err,float(delta.max()))
            scaled=max(scaled,float((delta/(1+abs(fd))).max()))
            plus=advance(m(scmd)+df,m(hcmd)+dg,m("-.04"))[0]
            minus=advance(m(scmd)-df,m(hcmd)-dg,m("-.04"))[0]
            cmd_err=max(cmd_err,float(abs(float((plus-minus)/(2*eps))-command_edge[i])))
    return dict(start=[s,h],relative_distance=relative_gap,command_start=[scmd,hcmd],
                max_absolute=err,max_scaled=scaled,command_edge_error=cmd_err,
                max_absolute_27_plus_0_1_2_newton=deviations[:-1].tolist())


def numerical(d,points):
    s,h=points.T
    trials=plan(s,h,d,rounds=27)
    subset=points[::64]
    err=compare(*subset.T,d,1.e-7)
    assert max(err.values())<1.e-6
    peak=float(abs(trials["u"]).max())
    residual=float(abs(trials["residual"]).max())
    assert peak<.53 and residual<1.e-8
    sample=shoulder_test(d)
    assert max(sample["max_scaled"],sample["command_edge_error"])<1.e-4
    return dict(width=d,plans=len(s),max_residual_27=residual,max_nominal_drive=peak,
                min_abs_partial_x=float(abs(trials["partial"]).min()),
                fd_count=len(subset),fd_step=1.e-7,finite_differences=err,shoulder=sample)


def check_row(row):
    # Last-bit variation in a narrow shoulder can change the observed
    # derivative errors markedly. Check declared tolerances, not bit equality.
    assert row["width"] in tuple(map(float,WIDTHS)) and row["plans"]==4066
    assert row["fd_count"]==64 and row["fd_step"]==1.e-7
    assert row["max_residual_27"]<1.e-8 and row["max_nominal_drive"]<.53
    assert row["min_abs_partial_x"]>.003
    assert all(0<=v<1.e-6 for v in row["finite_differences"].values())
    shoulder=row["shoulder"]
    assert shoulder["relative_distance"]<.001
    raw,once,twice=shoulder["max_absolute_27_plus_0_1_2_newton"]
    assert 0<=once<raw and 0<=twice<raw
    limit=1.e-3 if row["width"]<1.e-8 else 1.e-8
    assert max(twice,shoulder["command_edge_error"],shoulder["max_absolute"])<limit


def run():
    certificate=proof()
    points=starts()
    return dict(proof=certificate,numerical=[numerical(float(d),points) for d in WIDTHS])


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to check the certificate")
    result=run()
    path=Path(__file__).with_suffix(".json")
    for row in result["numerical"]:
        check_row(row)
    if "--write" in sys.argv:
        path.write_text(json.dumps(result,indent=2)+"\n")
    saved=json.loads(path.read_text())
    assert saved["proof"]==result["proof"]
    for archived,current in zip(saved["numerical"],result["numerical"],strict=True):
        check_row(archived)
        for key in ("width","plans","fd_count","fd_step"):
            assert archived[key]==current[key]
        for key in ("max_nominal_drive","min_abs_partial_x","max_residual_27"):
            assert abs(archived[key]-current[key])<1.e-10
    print(json.dumps(result,indent=2))
