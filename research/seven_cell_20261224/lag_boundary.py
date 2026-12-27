"""All nonnegative integer prior strengths for the fixed children. Descriptive only."""
from collections import Counter
import sys

from lag_native import P,Native,rnd
from lag_review import combine
from room_data import check,digest,encode
from site_data import HERE,read


def boundary(n,s,b):
    # Half-up Q20 and high on equality. Return the first strength that agrees.
    a=2*P*s-(P-1)*n
    d=2*b-P+1
    if n==0 or (a>=0)==(d>0):
        return 0
    return (-a+d-1)//d if d>0 else a//(-d)+1


def child(n,s,b,k):
    return rnd(P*s+k*b,n+k) if n+k else b


def outcome(a,n,s):
    return s if a else n-s


def loss(p,n,s):
    return s*(P-p)**2+(n-s)*p**2


def verify(rows,total,api):
    cells=[]
    count=Counter()
    for idx in range(28):
        group=rows[idx*4:idx*4+4]
        n=sum(row[0] for row in group)
        s=sum(row[1] for row in group)
        p=api.call("niche_word",n+(s<<16),0)>>32
        for j,(m,y,missing,low,high) in enumerate(group):
            check(0<=y<=m and min(missing,low,high)>=0,"counts")
            q=api.call("lag_shrink",m+(y<<16),p)
            threshold=boundary(m,y,p)
            for k in {0,1,32,threshold,max(0,threshold-1),threshold+1,10**9}:
                crossed=(2*child(m,y,p,k)>=P)!=(2*p>=P)
                check(crossed==(k<threshold),"threshold")
            check(q==child(m,y,p,32),"same shrinkage")
            t=low+high
            count["all"]+=missing+t
            count["high"]+=high
            count["valid"]+=t
            count["parent"]+=loss(p,t,high)
            count["direction"]+=loss(q,t,high)
            switched=(2*p>=P)!=(2*q>=P)
            count["available"]+=int(t>0)
            count["moved"]+=int(p!=q and t>0)
            count["revised"]+=int(switched and t>0)
            count["different"]+=int(p!=q)*t
            count["possible"]+=int(threshold>0 and t>0)
            count["switches"]+=int(switched)*t
            gain=outcome(2*q>=P,t,high)-outcome(2*p>=P,t,high)
            count["gain"]+=gain
            if t and threshold:
                cells.append([idx,j,threshold,t,t-2*outcome(2*p>=P,t,high)])
    check([count[k] for k in ("all","valid","high","direction","parent","gain","switches")]==
          total[:3]+[total[3][0],total[3][3],total[4][0]-total[4][3],total[8][3]+total[9][3]],
          "exact aggregate")
    return {k:count[k] for k in ("available","moved","revised","different","possible","gain","switches")},cells


def upper(rows,decisions,total):
    def best(group):
        cuts={0,*(r[2] for r in group)}
        return max(sum(r[4] for r in group if k<r[2]) for k in cuts)
    site=best(decisions)
    parent=sum(best([r for r in decisions if r[0]==i]) for i in range(28))
    independent=sum(max(0,r[4]) for r in decisions)
    unconstrained=sum(max(r[3],r[4]) for r in rows)-total[4][3]
    check(0<=site<=parent<=independent<=unconstrained,"nested classes")
    return dict(site=site,parent=parent,child=independent,free=unconstrained)


def run(word,lag):
    cells=read(HERE/"lag_cells.json")
    freeze=read(HERE/"lag_freeze.json")
    scores=read(HERE/"lag_months.json")["records"]
    check(cells["source"]==freeze["source"] and set(cells["records"])==set(scores),"provenance")
    api=Native(word,lag)
    sites,decisions={},{}
    for name,rows in cells["records"].items():
        check(len(rows)==112 and sum(x[0] for x in rows)==freeze["records"][name]["train"],"fit")
        total=combine(scores[name].values())
        sites[name],decisions[name]=verify(rows,total,api)
        sites[name]["upper"]=upper(rows,decisions[name],total)
    cuts=sorted({0,*(r[2] for values in decisions.values() for r in values)})
    intervals=[]
    for i,k in enumerate(cuts):
        gains=[sum(r[4] for r in values if k<r[2]) for values in decisions.values()]
        intervals.append([k,cuts[i+1]-1 if i+1<len(cuts) else None,sum(gains),
                          sum(g>0 for g in gains),sum(g<0 for g in gains)])
    check(any(a<=32 and (b is None or b>=32) and s==180 and w==8 and l==0
              for a,b,s,w,l in intervals),"prescribed")
    return dict(posthoc=True,source=digest(encode(cells)),sites=sites,intervals=intervals,
                max_wins=max(r[3] for r in intervals),max_gain=max(r[2] for r in intervals),
                oracle={k:[sum(z["upper"][k] for z in sites.values()),
                           sum(z["upper"][k]>0 for z in sites.values())]
                        for k in ("site","parent","child","free")},
                native=api.report())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*sys.argv[1:])))
