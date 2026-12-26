"""Join frozen decisions to the hidden synthetic profiles. Pair by panel, not by event."""
from fractions import Fraction as Q
from math import log,sqrt
from pathlib import Path
import json
import sys

from . import train as r

u,g,x,np,check,m = r.u,r.g,r.x,r.np,r.check,r.m
UNIT = 256*600*64
REMAINING = m.N-m.B-1
COSTLY = -(47*UNIT//2400)
ALPHA = 0.05
Z95 = 1.959963984540054
SENDS = 2*(m.P-1)


def gain_table():
    people = x.b.o.law.Population()
    values = []
    for size in (1,2,3):
        for z in range(96):
            row = people.table(z,size,Q(0))
            margin = row[28]-row[0]
            check(margin==g.prev.old.gain(z,size) and (margin*UNIT).denominator==1)
            values.append(int(margin*UNIT))
    return np.asarray(values,dtype=np.int64)


def average(array,unit=UNIT):
    check(array.dtype==np.int64)
    return str(Q(int(array.sum()),array.size*unit))


def evaluate(gains,stops):
    check(gains.shape==stops.shape and gains.shape[1]==m.P)
    check(((stops==0)|((stops>m.B)&(stops<=m.N))).all())
    left = np.where(stops>0,m.N-stops,0)
    score = gains*left
    drift = (31*gains+COSTLY)*left
    bad = (gains<=0)&(stops>0)
    summary = dict(within=average(score),drift=average(drift,32*UNIT),future=average(gains*(stops>0)*2048),
                   lowest=str(Q(int(score.min()),UNIT)),drift_losses=int((drift<0).sum()),
                   eligible=int((gains<=0).sum()),errors=int(bad.sum()),error_panels=int(bad.any(axis=1).sum()),
                   triggered=int((stops>0).sum()),early=int(((stops>0)&(stops<=128)).sum()),
                   terminal=int((stops==m.N).sum()),opportunities=int(left.sum()))
    return score,summary


def difference(current,other,bound,arms=None,first=None):
    delta = current-other
    n = len(delta)
    check(n>1 and delta.shape==(n,m.P) and int(np.abs(delta).max())<=bound)
    totals = delta.sum(axis=1).tolist()
    total = sum(totals)
    mean = Q(total,n*m.P*UNIT)
    # Use arbitrary precision integers. Squaring a panel sum before accumulating
    # its second moment can overflow a signed 64-bit sum.
    variance = Q(n*sum(v*v for v in totals)-total*total,n*(n-1)*(m.P*UNIT)**2)
    sem = sqrt(variance/n)
    normal = [float(mean)-Z95*sem,float(mean)+Z95*sem]
    radius = bound/UNIT*sqrt(2*log(2/ALPHA)/n)
    answer = dict(delta=str(mean),panel_variance=str(variance),sem=sem,normal_95=normal,
                  hoeffding_95=[float(mean)-radius,float(mean)+radius],absolute_limit=str(Q(bound,UNIT)),
                  up=int((delta>0).sum()),down=int((delta<0).sum()),same=int((delta==0).sum()),
                  worst=str(Q(int(delta.min()),UNIT)),best=str(Q(int(delta.max()),UNIT)),
                  panels_up=sum(v>0 for v in totals),panels_down=sum(v<0 for v in totals),
                  panels_same=totals.count(0))
    if arms is not None:
        check(np.all((arms[0]!=arms[1])|(delta==0)))
        answer["different_arms"] = int((arms[0]!=arms[1]).sum())
    if first is not None:
        check(np.all((first[0]!=first[1])|(delta==0)))
        answer["different_first"] = int((first[0]!=first[1]).sum())
    return answer


def costs(n,times,benefit):
    phases = times["phases"]
    def per(name,clock):
        return Q(phases[name][clock],10**9*n)
    def scenario(multiplier,bytes_):
        cpu = multiplier*per("peer_posterior","cpu")+per("peer_choice","cpu")-per("local_choice","cpu")
        return dict(increment_cpu_seconds=str(cpu),payload_per_device=bytes_,
                    bytes_only_ratio=str(benefit/bytes_),
                    cpu_only_ratio=str(benefit/cpu) if cpu>0 else None)
    measured = {}
    for resource in ("cpu","wall"):
        common = per("shared",resource)
        measured[resource] = dict(local_seconds=str(common+per("local_choice",resource)),
                                  peer_seconds=str(common+per("peer_posterior",resource)+per("peer_choice",resource)))
    return dict(measured=measured,full_payload=n*SENDS,batch=scenario(1,SENDS),
                relay_estimate=scenario(1,3),repeat_estimate=scenario(m.P,SENDS))


def group(raw,seed,category,gains,times):
    n = g.PANEL[category]
    rows = np.frombuffer(raw,dtype="<u2").reshape(n,m.P,r.WIDTH).astype(np.int64)
    people = np.stack([g.profiles(seed,category,j) for j in range(n)])
    margins = gains[people]
    stops = dict(zip(u.METHODS,np.moveaxis(rows[:,:,:len(u.METHODS)],2,0),strict=True))
    arms = dict(zip(u.MODES,np.moveaxis(rows[:,:,len(u.METHODS):],2,0)-1,strict=True))
    check(all(v.min()>=-1 and v.max()<m.K for v in arms.values()))
    reports,pay = {},{}
    for name,selected in stops.items():
        values,summary = evaluate(margins,selected)
        if name in arms:
            check(((arms[name]!=-1)|(selected==0)).all())
            summary["allocation"] = np.bincount(arms[name].ravel()+1,minlength=m.K+1).tolist()
        reports[name] = summary
        pay[name] = values
    limit = REMAINING*int(np.abs(gains).max())
    comparisons = {}
    for first in (u.PEER,u.SOLO):
        comparisons[first] = {}
        for other in u.METHODS:
            if other==first:
                continue
            result = difference(pay[first],pay[other],limit,
                                (arms[first],arms[other]) if other in arms else None,(stops[first],stops[other]))
            comparisons[first][other] = result
    primary = comparisons[u.PEER][u.SOLO]
    return dict(panels=n,devices=n*m.P,events=n*m.P*m.N,methods=reports,pairs=comparisons,
                costs=costs(n*m.P,times,Q(primary["delta"])),additional_calls=0)


def run(stream,runtime):
    raw = (r.HERE/"selection.json").read_bytes()
    selection = json.loads(raw)
    seed,commit = g.seed()
    check(selection["files"]==r.identity() and selection["seed"]==commit)
    check(selection["columns"]==list(u.METHODS+u.MODES))
    r.sources()
    clock_raw = runtime.read_bytes()
    times = json.loads(clock_raw)
    aggregate = r.sha256()
    gains = gain_table()
    results = {}
    for name,n in g.PANEL.items():
        data = stream.read(n*r.PANEL_BYTES)
        aggregate.update(data)
        check(len(data)==n*r.PANEL_BYTES and x.digest(data)==selection["conditions"][name]["choices"])
        results[name] = group(data,seed,name,gains,times[name])
    check(stream.read(1)==b"" and aggregate.hexdigest()==selection["choices"])
    check(selection["files"]==r.identity() and raw==(r.HERE/"selection.json").read_bytes())
    primary = results[g.t.HIDDEN]["pairs"][u.PEER][u.SOLO]
    return dict(selection=x.digest(raw),runtime=x.digest(clock_raw),classes=results,
                observed_positive=Q(primary["delta"])>0,normal_positive=primary["normal_95"][0]>0,
                conservative_positive=primary["hoeffding_95"][0]>0)


if __name__=="__main__":
    with Path(sys.argv[1]).open("rb") as f:
        result = run(f,Path(sys.argv[2]) if len(sys.argv)>2 else r.HERE/"runtime.json")
    print(json.dumps(result,indent=2,sort_keys=True))
