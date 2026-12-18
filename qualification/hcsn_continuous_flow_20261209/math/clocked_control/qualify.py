"""Fixed streams and fees. Only one scalar reset variable changes per sweep."""
from pathlib import Path
from hashlib import sha256
import json,sys,time,traceback
import numpy as np
from scipy.optimize import brentq
from . import control as C,chain,singular
here=Path(__file__).resolve().parent


def sweep(name):
    ch=C.family(name)
    coords=np.linspace(.60,.85,41) if name=='reset' else np.linspace(.785,.815,41)
    slopes=[]
    residuals=[]
    gaps=[]
    reset=[]
    for t in coords:
        a,eta=C.physical(name,t)
        walls=[]
        values=[]
        derivatives=[]
        for item in ch:
            b=item.solve(a,eta)
            eps=1.e-6
            fd=(item.solve(*C.physical(name,t+eps))-item.solve(*C.physical(name,t-eps)))/(2*eps)
            slope=item.slopes(b,a,eta)[int(name=='reset')]
            walls.append(b)
            values.append(float(item.continuation(a,b)))
            derivatives.append(slope)
            residuals.append(max(abs(fd-slope),abs(item.fee(b,a,eta)-item.K)))
        gaps.append(walls[0]-walls[1])
        reset.append(values)
        slopes.append(derivatives)
    separated=bool(max(abs(np.array(gaps)))>0.01 and abs(gaps[20])<1.e-12
                   and np.all(np.array(slopes)[:,0]>0.) and np.all(np.array(slopes)[:,1]<0.))
    g=np.abs(gaps)
    positive=bool(np.min(np.array(reset)[:,1])>0. and np.max(np.array(reset)[:,0])<0.)
    effect=C.bump(.30)[0]
    ok=separated if name=='cross' else g.max()<1e-10 and abs(effect)>1.e-6
    return dict(name=name,controls=coords.tolist(),wall_gaps=gaps,
        reset_values=reset,slopes=np.array(slopes).tolist(),
        maximum_wall_gap=float(g.max()),error=float(max(residuals)),
        positive_reward_and_risk=positive,independent_bump=float(effect),
        passed=bool(ok and max(residuals)<1.e-7 and (positive or name=='delay')))


def discrete(name,t):
    a,eta=C.physical(name,t)
    output=[]
    for item in C.family(name):
        b=item.solve(a,eta)
        levels=[]
        for n in [200,400,800]:
            x,V,report=chain.solve(item.stream,item.K,a,eta,n)
            expected=item.continuation(np.maximum(x,b),b)
            value=float(abs(expected-V).max())
            wall=abs(report['midpoint']-b)
            levels.append(dict(**report,max_value_error=value,wall_error=wall,
                 passed=bool(report['contiguous'] and report['bellman']<1.e-8 and
                  (n<800 or (value<1.e-4 and wall<1.6*report['h'])))))
        output.append(dict(wall=b,fee=item.K,levels=levels))
    return dict(name=name,control=t,channels=output,
           passed=bool(all(r['passed'] for a in output for r in a['levels'])))


def compromise():
    x=.3
    a=.72
    t0=.8
    ref=-.2
    channels=C.family('cross')
    p,q=channels
    A,B=[item.curvature(x,ref,a,t0) for item in channels]
    slopes=[item.slopes(ref,a,t0)[0] for item in channels]
    coeff=.5*A*B/(A+B)*(slopes[0]-slopes[1])**2
    rows=[]
    for dt in [.01,.001,.0001,.00001,-.01,-.001,-.0001,-.00001]:
        t=t0+dt
        bp,bq=p.solve(a,t),q.solve(a,t)
        c=brentq(lambda b:p.fee(b,a,t)+q.fee(b,a,t)-p.K-q.K,-.4,.01)
        average=(A*bp+B*bq)/(A+B)
        v=[p.gap(x,bp,c,a,t),q.gap(x,bq,c,a,t)]
        total=.5*sum(v)
        alternative=.5*((p.policy(x,c,a,t)-p.policy(x,bp,a,t))+(q.policy(x,c,a,t)-q.policy(x,bq,a,t)))
        ratio=total/(coeff*dt**2)
        gate=bool(min(v)>0 and abs(total-alternative)<1.e-12 and
              (abs(dt)>1.1e-5 or abs(ratio-1)<1.e-3))
        rows.append(dict(delta=dt,walls=[bp,bq],shared=c,leading_wall=average,losses=v,
                          compromise_loss=total,ratio=ratio,identity=abs(total-alternative),passed=gate))
    return dict(slopes=slopes,curvature=[A,B],expected_coefficient=coeff,rows=rows,
                passed=all(r['passed'] for r in rows))


def run():
    pin=here/'MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if sha256((here.parent/f).read_bytes()).hexdigest()!=h:raise ValueError(f)
    sweeps=[sweep(m) for m in ['delay','reset','cross']]
    cases=[discrete(name,t) for name in ['delay','cross'] for t in [.785,.8,.815]]
    cases+=[discrete('reset',t) for t in [.60,.85]]
    reg=compromise()
    powers=[singular.test(m) for m in [3,5]]
    return dict(manifest=sha256(pin.read_bytes()).hexdigest(),sweeps=sweeps,
          policies=cases,regular=reg,singular=powers,passed=all(q['passed'] for q in sweeps+cases+[reg]+powers))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc(limit=5))
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],str(r.get('error'))[:600],r['seconds'])
    if not r['passed']:raise SystemExit(1)

