"""Direct causal HCSN clock on Mauna Loa atmospheric concentration.

CPU-only, Python 3.11+, no optimizer. Run with CSV path and new JSON path.
CSV and metadata: https://github.com/statsmodels/statsmodels/tree/8b72580ecd2a497570077b091df1ef3c72e28bff/statsmodels/datasets/co2
The metadata names Keeling & Whorf (2004), CDIAC, as providers.
"""
import csv
import hashlib
import io
import json
import math
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

SOURCE="https://raw.githubusercontent.com/statsmodels/statsmodels/8b72580ecd2a497570077b091df1ef3c72e28bff/statsmodels/datasets/co2/co2.csv"
BLOB="506036d959f371d45926c7b73db297c3d73c7f90"
EPOCH=date(1958,3,29)
START=date(1964,1,1)
YEAR=365.2425/7
HORIZONS=(4,13,26)
HALF=(1,2,4,8,13,26)
LINEMASS=4
WIDTH=3
# One ppm difference in concentration corresponds to about 0.4 ppm/y
# across the four-year profile whose mean age is 2.5 years.
LEVEL_SCALE=1.
RHO,KAPPA,INPUT,MIX=.5,.75,(3+9)/16,4/16
NOMINAL=4
MAIN='renewal'
GATES=('renewal','clock_reset','two_ema','ready_only','boundary_only','clock_crossed')

def sha(buf):
    return hashlib.sha256(buf).hexdigest()

def label(t):
    return EPOCH+timedelta(weeks=t)

def deck(x, target):
    """Use years -1..-4 only, linearly tapering within three weeks of phase."""
    rows=[]
    for j in range(1,LINEMASS+1):
        center=target-YEAR*j
        samples=[]
        for i in range(math.ceil(center-WIDTH),math.floor(center+WIDTH)+1):
            if i<0:
                continue
            assert i<len(x), 'forecast queried future data'
            if x[i] is not None:
                samples.append((max(0,WIDTH-abs(i-center)),x[i]))
        total=sum(w for w,_ in samples)
        if total:
            rows.append((j,sum(w*z for w,z in samples)/total))
    if len(rows)<3:
        return None
    return statistics.mean(z for _,z in rows),statistics.mean(j for j,_ in rows)

def step(pair,h):
    """One week. c=p=h. Exact two-state renewal with frozen input."""
    a,b=pair
    d=RHO+h
    A=RHO/d
    B=INPUT*h+MIX*h*A
    gap=abs(d-KAPPA)
    cross=math.exp(-min(d,KAPPA))*(-math.expm1(-gap)/gap if gap else 1.)
    a1=A+(a-A)*math.exp(-d)
    b1=B+(b-B)*math.exp(-KAPPA)+KAPPA*MIX*h*(a-A)*cross
    assert 1/3-1e-12<=a1<=1+1e-12 and 0<=b1<=1+1e-12
    return a1,b1

def smooth(old,new,half=NOMINAL,dt=1.):
    return old+(new-old)*(-math.expm1(-math.log(2.)*dt/half))

def evolve(pair,h,kind):
    if kind=='two_ema':
        r,b=pair
        # Same steady state as renewal for constant intensity, same rate at rest.
        A=RHO/(RHO+h)
        B=INPUT*h+MIX*h*A
        return A+(r-A)*math.exp(-RHO),B+(b-B)*math.exp(-KAPPA)
    return step(pair,h)

class Filter:
    def __init__(self,kind):
        self.kind=kind
        self.growth=None
        self.state=((1.,0.),(1.,0.))

    def advance(self,datum):
        if datum is None:
            self.state=tuple(evolve(p,0.,self.kind) for p in self.state)
            return
        v,age=datum
        if self.growth is None:
            self.growth=v
            return
        delta=v-self.growth
        error=abs(delta)*age
        u=error/(LEVEL_SCALE+error)
        sign=int(delta<0)
        idx=1-sign if self.kind=='clock_crossed' else sign
        r,b=self.state[idx]
        ready=1.5*(1-r)
        support={'ready_only':ready,'boundary_only':b,'clock_reset':0.}.get(
                self.kind,(ready+b)/2)
        dt=1-u+2*u*support
        assert 0<=dt<=2+1e-12
        self.growth=smooth(self.growth,v,dt=dt)
        self.state=tuple(evolve(p,u if j==sign else 0.,self.kind)
                         for j,p in enumerate(self.state))

def issue(stream):
    """Only the consumed prefix exists here. Future labels are joined separately."""
    x=[]
    heads={k:Filter(k) for k in GATES}
    fixed={}
    growth=[]
    forecasts=[]
    for t,obs in enumerate(stream):
        x.append(obs)
        base=deck(x,t) if t>=math.ceil(YEAR*LINEMASS)+WIDTH else None
        if obs is None or base is None:
            for h in heads.values():
                h.advance(None)
            continue
        y0,age=base
        g=(obs-y0)/age
        growth.append(g)
        for h in heads.values():
            h.advance((g,age))
        for k in HALF:
            fixed[k]=smooth(fixed.get(k,g),g,k)
        if label(t)<START:
            continue
        rates={k:h.growth for k,h in heads.items()}
        rates.update({'ema_'+str(k):v for k,v in fixed.items()})
        rates.update(no_memory=g,mean_13=statistics.mean(growth[-13:]),
                     median_13=statistics.median(growth[-13:]),
                     ensemble=statistics.mean(fixed.values()))
        for horizon in HORIZONS:
            template=deck(x,t+horizon)
            seasonal=x[t+horizon-52]
            if template is None or seasonal is None:
                continue
            level,age2=template
            row={k:level+(age2+horizon/YEAR)*v for k,v in rates.items()}
            row.update(persist=obs,seasonal=seasonal,seasonal_anchor=level+obs-y0)
            assert all(math.isfinite(v) for v in row.values())
            forecasts.append((t,horizon,row))
    return forecasts

def aggregate(rows):
    names=tuple(rows[0][2])
    annual={}
    errors={k:[] for k in names}
    for t,truth,pred in rows:
        group=annual.setdefault(label(t).year,{k:[] for k in names})
        for k in names:
            e=pred[k]-truth
            group[k].append(abs(e))
            errors[k].append(e)
    yearly={y:{k:statistics.mean(v) for k,v in a.items()} for y,a in annual.items()}
    values={}
    for k,err in errors.items():
        values[k]=dict(mae=statistics.mean(abs(u) for u in err),
            rmse=math.sqrt(statistics.mean(u*u for u in err)),
            bias=statistics.mean(err),
            main_lower_mae_years=sum(v[MAIN]<v[k] for v in yearly.values()),
            rms_difference_from_main=math.sqrt(statistics.mean(
                (a-b)**2 for a,b in zip(err,errors[MAIN]))))
    return dict(n=len(rows),years=len(yearly),metrics=values,mae_by_target_year=yearly)

def run(path,dest):
    raw=Path(path).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==BLOB
    rows=list(csv.reader(io.StringIO(raw.decode('utf8'))))
    x=[None if not r[1].strip() or r[1].strip().lower()=='nan'
            else float(r[1]) for r in rows[1:] if r]
    assert len(x)==2284 and sum(v is not None for v in x)==2225
    assert all(v is None or math.isfinite(v) for v in x)
    assert label(len(x)-1)==date(2001,12,29)
    forecasts=issue(iter(x))
    issued=sha(json.dumps(forecasts,separators=(',',':'),allow_nan=False).encode())
    # Issued rows do not depend on any later events. Verify at two boundaries.
    for stop in (1000,1800):
        assert issue(iter(x[:stop]))==[row for row in forecasts if row[0]<stop]
    per_h={}
    for h in HORIZONS:
        joined=[(t+h,x[t+h],pred) for t,k,pred in forecasts
                if k==h and t+h<len(x) and x[t+h] is not None]
        per_h[h]=aggregate(joined)
        print(h,len(joined),{k:round(v['mae'],6) for k,v in per_h[h]['metrics'].items()})
    artifact=dict(dataset=SOURCE,git_blob=BLOB,raw_sha256=sha(raw),
        source_sha256=sha(Path(__file__).read_bytes()),forecast_sha256=issued,
        row_count=len(x),missing=x.count(None),issued_before_join=len(forecasts),
        prefix_checks=[1000,1800],primary={'horizon_weeks':4,'score':'mae','arm':MAIN},
        parameterization=dict(year_weeks=YEAR,input=INPUT,mix=MIX,rho=RHO,kappa=KAPPA,
            scale_ppm=LEVEL_SCALE,nominal_half_life=NOMINAL,history_years=LINEMASS,
            radius_weeks=WIDTH,readout=[.5,.5],availability_gain=1.5),
        results=per_h)
    with Path(dest).open('x') as f:
        json.dump(artifact,f,indent=2,allow_nan=False)
        f.write('\n')

if __name__=='__main__':
    run(*sys.argv[1:])
