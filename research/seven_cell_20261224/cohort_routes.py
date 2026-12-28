"""Diagnostic only. Upper bounds for fixed expert choice and delayed feedback routing."""
from collections import defaultdict
import gzip
import json

from cohort_review import ARMS,HERE,collect,read,digest,check,P


def gate(a,b):
    return a[0]<b[0] and a[1]<b[1]


def best_constant(scores,controls):
    """A site can select any entire existing expert, using even the future outcome."""
    limits=tuple(min(sum(site[j][d] for site in scores) for j in controls) for d in (0,1))
    table={(0,)*len(controls):{0:(0,())}}
    peak=1
    for i,site in enumerate(scores):
        options=defaultdict(dict)
        for j,value in enumerate(site):
            delta=tuple(int(gate(value,site[c])) for c in controls)
            for counts,frontier in table.items():
                updated=tuple(min(9,k+n) for k,n in zip(counts,delta,strict=True))
                if min(updated)+len(scores)-i-1<9:
                    continue
                group=options[updated]
                for reads,(error,prior) in frontier.items():
                    r,e=reads+value[1],error+value[0]
                    if r<limits[1] and e<limits[0] and (r not in group or e<group[r][0]):
                        group[r]=(e,prior+(j,))
        table={}
        for counts,affected in options.items():
            last=None
            keep={}
            for r,(e,prior) in sorted(affected.items()):
                if last is None or e<last:
                    keep[r]=(e,prior)
                    last=e
            if keep:
                table[counts]=keep
        peak=max(peak,sum(map(len,table.values())))
    bounds={ARMS[c]:sum(any(gate(value,site[c]) for value in site)
                       for site in scores) for c in controls}
    result=dict(sitewise_max=bounds,feasible=bool(table),max_retained_per_layer=peak)
    if table:
        best=table[(9,)*len(controls)]
        calls=min(best)
        error,choice=best[calls]
        used=[site[c] for site,c in zip(scores,choice,strict=True)]
        check(sum(v[0] for v in used)==error<limits[0] and sum(v[1] for v in used)==calls<limits[1]
              and all(sum(gate(v,s[c]) for v,s in zip(used,scores,strict=True))>=9
                      for c in controls),"feasible witness")
        result.update(choice=choice,reads=calls,squared=error)
    return result


def summarize(stations):
    scores=[]
    yearly=[]
    months=defaultdict(int)
    delayed=[]
    free=[]
    comparisons=[0,0,0]
    for station,blocks in sorted(stations.items()):
        r=collect(blocks.values())
        yearly.append(r)
        scores.append(list(zip(r[3],r[4],strict=True)))
        last=0
        response=[0,0]
        oracle=[0,0]
        for key,m in sorted(blocks.items()):
            options=list(zip(m[3],m[4],strict=True))
            for j in range(2):
                response[j]+=options[last][j]
                oracle[j]+=min(x[j] for x in options)
            last=min(range(len(ARMS)),key=lambda i:(options[i][1],options[i][0],i))
            difference=m[4][4]-m[4][0]
            months[key]+=difference
            comparisons[1+(difference>0)-(difference<0)]+=1
        delayed.append(response)
        free.append(oracle)
    total=collect(yearly)
    def performance(values):
        return dict(reads=sum(v[1] for v in values),brier=sum(v[0] for v in values)/(P*P*total[1]),
                    joint_vs_local=sum(gate(v,s[4]) for v,s in zip(values,scores,strict=True)))
    return dict(order=sorted(stations),month_savings_vs_local=dict(months),
                site_month_loss_tie_win=comparisons,previous_month=performance(delayed),
                independent_hindsight_lower_bounds=performance(free),
                transfer=best_constant(scores,(4,5)),same_history=best_constant(scores,(1,2,3)))


def check_frontier():
    from itertools import product
    import random
    rng=random.Random(541)
    for n in (9,10):
        for shift in (0,3,8):
            costs=[[(rng.randrange(1,10),rng.randrange(1,10)),
                    (rng.randrange(1,10)+shift,rng.randrange(1,10)+shift),
                    (rng.randrange(1,10)+shift,rng.randrange(1,10)+shift)] for _ in range(n)]
            expected=None
            for route in product(range(3),repeat=n):
                actual=[t[j] for t,j in zip(costs,route,strict=True)]
                if all(sum(gate(u,v[c]) for u,v in zip(actual,costs,strict=True))>=9 and
                       all(sum(u[k] for u in actual)<sum(v[c][k] for v in costs) for k in range(2))
                       for c in (1,2)):
                    reads=sum(x[1] for x in actual)
                    expected=min(reads,expected) if expected is not None else reads
            result=best_constant(costs,(1,2))
            check(result.get("reads")==expected and result["feasible"]==(expected is not None),
                  "frontier versus exhaustive assignments")


def run():
    check_frontier()
    audit=read(HERE/"cohort_review.json")
    out={}
    for key,d in audit["tasks"].items():
        raw=gzip.decompress((HERE/("cohort_"+key+".json.gz")).read_bytes())
        check(digest(raw)==d["panel_sha256"],"frozen scores")
        out[key]=summarize(json.loads(raw)["sites"])
        check(sum(out[key]["month_savings_vs_local"].values())==d["comparison"]["local"]["saved"],
              "paired net reads")
    return out


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
