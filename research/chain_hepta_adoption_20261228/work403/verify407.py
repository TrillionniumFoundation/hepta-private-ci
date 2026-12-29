"""Compare both priorities with exhaustive schedules and with independent support bounds."""
from pathlib import Path
import runpy,unittest,collections,json
p=Path(__file__).resolve().parent
ops=runpy.run_path(str(p/'minimize_roles.py'))
small=runpy.run_path(str(p.parent/'work405/test405.py'))
verify=runpy.run_path(str(p/'verify403.py'))
minimize=ops['minimize_roles']
summary=ops['summarize']
ck=ops['require']
m=collections.Counter()
class Collect(small['Exhaustive']):
    def compare(self,family,b,h,links,rows,data=None):
        best=small['enumerate_plans'](b,h,links,rows)
        r,a=minimize(b,h,links,rows)
        ns,masks=r
        report=summary(r,h)
        optimum=min(best.values())
        ck(a["certified"] and optimum==best[tuple(masks)]==(ns,report["roles"],sum(q*b for _,q in rows)+report["control_bytes"]),"lexicographic objectives")
        m["examples"]+=1
        m["schedules"]+=len(best)
        m["saved_bytes"]+=a['baseline']['control_bytes']-report['control_bytes']
        m["paid_improvements"]+=a['baseline']['control_bytes']>report['control_bytes']
        m["role_improvements"]+=a['baseline']['roles']>report['roles']
        m["budget_exhaustions"]+=minimize(b,h,links,rows,budget=0)[1]['reason']=='budget'
        return super().compare(family,b,h,links,rows,data)


def independent_minimum(d,t):
    size,fee,links,stripes=d
    counts=collections.Counter((a,r) for a,r in stripes if r)
    n=len(links)
    # Enumerate the capacity of each lane from actual finish times.
    caps=[sum((j*size+fee)*10**9 <= (t-lat)*rate for j in range(1,len(stripes)+1))
          for rate,lat in links]
    totals=[0]
    for c in caps:totals+= [v+c for v in totals]
    forced=[sum(k*max(0,r-(a&(~u)).bit_count()) for (a,r),k in counts.items())for u in range(1<<n)]
    # A proposed support is infeasible when any one of these inequalities fails.
    valid=[s for s in range(1<<n) if all(totals[s&u]>=f for u,f in enumerate(forced))]
    ck(valid,'support exists')
    return min(s.bit_count() for s in valid),len(valid)


def large():
    allcases=verify['check_route']()
    sample=runpy.run_path(str(p/'cuts402.py'))['sample']
    grid=[(n,k,s) for n in range(3,9) for k in (1,6,64,257,1024) for s in range(6)]
    records=[]
    stat=collections.Counter()
    for g,expected in zip(grid,allcases['answers'],strict=True):
        d=sample(*g)
        r,a=minimize(*d)
        row=verify['verify'](d,r,expected)
        stat[row["status"]]+=1
        if r is not None:
            o=summary(r,d[1])
            limit,ways=independent_minimum(d,r[0])
            ck(o["roles"]==limit and a["certified"],'dual optimum')
            stat["supports_checked"]+=1<<g[0]
            stat["supports_feasible"]+=ways
            stat["old_roles"]+=a["baseline"]["roles"]
            stat["new_roles"]+=o["roles"]
            stat["saved_bytes"]+=a["baseline"]["control_bytes"]-o["control_bytes"]
            stat["roles_reduced"]+=a["baseline"]["roles"]>o["roles"]
        records.append([g,a,row])
    return dict(metrics=dict(stat),sha256=verify['sha'](verify['compact'](records)))


if __name__=='__main__':
    suit=unittest.defaultTestLoader.loadTestsFromTestCase(Collect)
    outcome=unittest.TextTestRunner().run(suit)
    if not outcome.wasSuccessful():raise SystemExit(1)
    ck(m['examples']==1447 and m['schedules']==19062 and m['paid_improvements']==18 and m['saved_bytes']==411,'same cases')
    print(json.dumps(dict(small=dict(m),registered=large()),indent=2,sort_keys=True))
