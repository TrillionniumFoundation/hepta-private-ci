"""Cases independent of all empirical panels, including near-miss exclusions."""
import json
import sys


def build():
    cases=[]
    for d in range(10):
        q=1<<d
        other=1023^q
        x,y,z=[a & other for a in (585,146,292)]
        assert x|y|z==other
        for p in (0,q):
            for a,b,c in [(x,y,z),(z,x,y),(other,other,other),(0,0,0)]:
                cases.append((p,q,a,b,c))
            for j in range(10):
                if d==j: continue
                fit=1023^(1<<j)
                cases.append((p,q,x&fit,y&fit,z&fit))
                cases.append((p,q,other&fit,other&fit,other&fit))
        cases.extend([(q,0,0,0,0),(0,0,x,y,z),(q,0,1023,0,0),(0,q,1023,0,0)])
    def oracle(p,q,a,b,c):
        if p: return p
        for j in range(10):
            if all((w>>j)&1==0 for w in (q,a,b,c)): return 0
        return q
    rows=[dict(function='protect',arguments=list(r),expected=dict(status='returned',values=[oracle(*r)]))
          for r in cases]
    return dict(schema='hepta.hia.agent.workload.v1',cases=rows,warmup_iterations=1,repetitions=4)


if __name__=='__main__':
    sys.stdout.write(json.dumps(build(),separators=(',',':')))
