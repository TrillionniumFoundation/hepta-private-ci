"""FP64 diagnostics separate from the integer proof of the joint return."""
import os,sys
sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key] = "1"
from pathlib import Path
import json
import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicHermiteSpline
import continuous as cv
import sampled as sm
sys.path.insert(0,str(cv.HERE.parent/"debt_put"))
import solution
from hx_reference import HX


def curve(panel, grid=1024):
    if panel=="original":
        h,q = HX(),0.
    else:
        h,q = solution.contract(**solution.PANELS[panel])
    reference = lambda v: solution.pair(h,q,v,panic=(panel=="original"))
    x = np.arange(5*grid+1)/grid
    c,p,dc,dp = reference(x)
    spline = CubicHermiteSpline(x,np.stack([c,p],1),np.stack([dc,dp],1),extrapolate=False)
    return spline, np.array(reference(.32)[:2])


def table_check():
    spline,ref = curve("A")
    worst = 0
    for i in range(sm.N):
        for k,coeff in enumerate(sm.segment(i)[:2]):
            discrepancy = 0
            for j,v in enumerate(coeff):
                n,d = float(spline.c[3-j,i,k]).as_integer_ratio()
                diff = cv.I(n,d*sm.GRID**j)-v
                discrepancy += max(abs(diff.lo),abs(diff.hi))
            worst = max(worst,discrepancy)
    center = 0
    for y,expected in zip(ref,(sm.cd,sm.pd)):
        delta = cv.I(*float(y).as_integer_ratio())-expected
        center = max(center,abs(delta.lo),abs(delta.hi))
    update = cv.step*(cv.beta+sm.source)*cv.I.raw(0,worst+center)
    cv.check(update.hi<cv.S//10**9,"stored polynomial accuracy")
    return dict(scale=cv.S,raw_coefficient_error=worst,center_error=center,update_error=update.hi)


def measured(panel,gain):
    # Finer knots for the continuous numerical illustration only.
    spline,rest = curve(panel,4096)
    def rhs(t,y):
        c,p = spline(max(0.,y[0]))-rest
        return [.32-y[0]-.8*c-gain*p+y[1],.4*(gain*p-y[1])]
    def down(t,y):
        return y[0]
    down.direction = -1
    sol = solve_ivp(rhs,[0.,250.],[.35,0.],method="DOP853",rtol=1e-10,atol=1e-12,
                    max_step=.2,events=down,t_eval=np.linspace(150.,250.,20001))
    if not sol.success:
        raise ArithmeticError(sol.message)
    times = sol.t_events[0]
    cont = dict(min=float(sol.y[0].min()),max=float(sol.y[0].max()),
                last_down=times[-5:].tolist(),
                period=float(np.diff(times[-5:]).mean()) if len(times)>1 else None)
    spline,rest = curve(panel)
    x,u = .35,0.
    states = []
    for j in range(1024):
        c,p = spline(max(0.,x))-rest
        x,u = .62*x+.38*(.32-.8*c-gain*p+u), .848*u+.152*gain*p
        states.append(x)
    z = np.asarray(states[-512:])
    return dict(panel=panel,gain=gain,continuous=cont,
                sampled=dict(min=float(z.min()),max=float(z.max()),
                             down=int(((z[1:]<0)&(z[:-1]>0)).sum())))


def coupled():
    spline,rest = curve("A")
    x,u,m,y,b = .32,0.,0.,.32,0.
    rows = []
    for i in range(1,181):
        c,p = spline(max(0.,x))-rest
        l,r = spline(max(0.,y))-rest
        x,u = .62*x+.38*(.32-.8*c-1.8*p+u)+(.03 if i==1 else 0.), .848*u+.152*1.8*p
        drive = .45*np.tanh(2*m) if i<=80 else 0.
        y,b = .62*y+.38*(.32-.8*l-.65*r+b+drive), .848*b+.152*.65*r
        m = .35*m+2.6*(x-.32)
        rows.append([x,u,m,y,b])
    data=np.array(rows)
    def contacts(a):
        return (np.where((a[1:]<=0)&(a[:-1]>0))[0]+2).tolist()
    v = (data[79:,3]-.32)**2+3*data[79:,4]**2
    assert contacts(data[:,0])[0]==15 and contacts(data[:,3])[0]==16
    assert np.all(v[1:]<=.84*v[:-1]+1e-25)
    return dict(link_through=80,source_down=contacts(data[:,0]),receiver_down=contacts(data[:,3]),
                receiver_V_at_cut=float(v[0]),receiver_V_end=float(v[-1]),state=rows)


if __name__=="__main__":
    result = dict(examples=[],coupled=coupled())
    for panel, gains in (("original",(.65,1.8)),("A",(.65,1.8)),("B",(.65,1.8,3.3))):
        for g in gains:
            row = measured(panel,g)
            print(row,flush=True)
            result["examples"].append(row)
    result["stored"]=table_check()
    print(result["stored"])
    (cv.HERE/"compare.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
