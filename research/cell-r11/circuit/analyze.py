import csv,sys,gzip,json
from pathlib import Path
import online
from scipy.stats import t
import numpy as np
def audit(name):
    blob=Path(name+'.json.gz').read_bytes()
    data=json.loads(gzip.decompress(blob))
    rows=online.score(data)
    methods=online.NAMES
    with open(name+'.csv','w')as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['cluster','series','window','n','author',*methods])
        w.writerows(rows)
    Path(name+'.target').write_text(online.run(blob))
    weights=sorted(set(r[0]for r in rows))
    n=len(weights)
    a=np.array([[np.mean([[k/r[3] for k in r[5:]]for r in rows if r[0]==g and r[2]==j],axis=0) for j in range(1,7)]for g in weights])
    d=4*(len(methods)-1)
    table=[]
    for q in (0,4,5,6):
        scores=a[:,q-1] if q else a.mean(1)
        for i,h in enumerate(methods):
            if h=='inherited':continue
            diff=scores[:,methods.index('inherited')]-scores[:,i]
            avg=diff.mean()
            err=diff.std(ddof=1)/np.sqrt(n)
            p=t.sf((avg-.001)/err,n-1) if err else float(avg<=.001)
            table.append([q,h,n,scores[:,i].mean(),avg,avg-t.ppf(1-.05/d,n-1)*err,p,0])
    assert len(table)==d
    peak=0.
    for i,z in enumerate(sorted(table,key=lambda row:row[-2])):
        peak=min(1.,max(peak,(d-i)*z[-2]))
        z[-1]=peak
    with open(name+'.tests.csv','w')as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('window baseline clusters baseline_mean gain lower p holm'.split())
        w.writerows(table)
    print(name,'panels',n,'passed',sum(r[-1]<.05 for r in table),'of',len(table))
    print(dict(zip(methods,a.mean((0,1)).round(6).tolist())))
if __name__=='__main__':
    for name in sys.argv[1:]:audit(name)
