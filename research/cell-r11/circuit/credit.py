"""Independent scalar replay, including disagreement opportunities and credit shifts."""
from math import exp,fsum
import csv,hashlib,sys,json,gzip
from pathlib import Path
PERIODS=(1,2,3,4,6,7,12,24,48,52)
NAMES=['reset','meta','per_window','pooled','last']
def vote(bits,weights,tie):
    margin=fsum((2*v-1)*w for v,w in zip(bits,weights))
    return tie if abs(margin)<=1.e-13*fsum(weights) else int(margin>0)
def rollout(windows):
    diff=[0]*12
    normalized=[0.]*12
    opp=0
    prior=[[0.]*12 for _ in NAMES]
    for j,(n,h,training,gap) in enumerate(windows):
        raw=bytes.fromhex(h)
        full=[0]*16
        local=[[0]*16 for _ in range(4)]
        seen=[0]*4
        memory=[[0]*p for p in PERIODS]
        for i,x in enumerate(bytes.fromhex(training)):
            for mem in memory: mem[i%len(mem)]+=2*x-1
        correct=[0]*12
        hits=[0]*len(prior)
        disagreement=0
        changed=[0]*len(prior)
        recent=[]
        only=[]
        weights=[[exp(8*(v-max(u)))for v in u]for u in prior]
        for t,r in enumerate(raw):
            a=[int(c)for c in reversed(format(r&63,'06b'))]
            major=a[-1] if sum(a)==3 else int(sum(a)>3)
            key=major+2*((r>>6)&1)
            position=len(training)//2+gap+t
            for mem in memory:
                z=mem[position%len(mem)]
                a.append(int(z>0) if z else major)
            if t==n: only=full.copy()
            if t>=n:
                scores=[(full,t),([sum(q)for q in zip(*recent)],len(recent)),
                        ([x+2*y for x,y in zip(full,local[key])],t+2*seen[key]),(only,n)]
                votes=[]
                for v,den in scores:
                    for rate in (2,8,32):
                        w=[exp(rate*(u-max(v))/den)*(5 if k<6 else 3) for k,u in enumerate(v)]
                        votes.append(vote(a,w,major))
                disagreement+=int(len(set(votes))>1)
                answers=[vote(votes,w,major) for w in weights]
                changed=[z+(b!=answers[0]) for z,b in zip(changed,answers)]
            label=r>>7
            if t>=n:
                correct=[v+(b==label)for v,b in zip(correct,votes)]
                hits=[v+(b==label)for v,b in zip(hits,answers)]
            step=[int(v==label)for v in a]
            for m in memory:m[position%len(m)]+=2*label-1
            full=[v+u for v,u in zip(full,step)]
            seen[key]+=1
            local[key]=[v+u for v,u in zip(local[key],step)]
            recent=(recent+[step])[-32:]
        size=len(raw)-n
        delta=[v-hits[0]for v in correct]
        assert all(abs(v)<=disagreement for v in delta)
        opp+=disagreement
        diff=[x+y for x,y in zip(diff,delta)]
        prior[1]=[u+v/size for u,v in zip(prior[1],correct)]
        prior[2]=[u+v/max(1,disagreement) for u,v in zip(prior[2],delta)]
        prior[3]=[v/max(1,opp)for v in diff]
        prior[4]=[v/max(1,disagreement) for v in delta]
        yield [j+1,size,disagreement,*hits,*changed]
def rows_for(d):
    return [[g,s,*row]for g,s,ww in d for row in rollout(ww)]
def summary(d):
    table=rows_for(d)
    return dict(n=len(table),totals=[sum(v)for v in list(zip(*table))[3:]],
                sha256=hashlib.sha256(json.dumps(table,separators=(',',':')).encode()).hexdigest())
def run(blob):
    return json.dumps(summary(json.loads(gzip.decompress(blob))),sort_keys=True)
def report(name):
    import numpy as np
    from scipy.stats import t
    data=json.loads(gzip.decompress(Path(name+'.json.gz').read_bytes()))
    rows=rows_for(data)
    ref=list(csv.DictReader(open(name+'.second.csv')))
    for a,b in zip(rows,ref,strict=True):
        assert a[:3]==[b['cluster'],b['series'],int(b['window'])]
        assert a[3]==int(b['n']) and a[11]==int(b['changed'])
        assert [a[5],a[6]]==[round(float(b[k])*a[3])for k in ['reset','meta']]
    with open(name+'.credit.csv','w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['cluster','series','window','n','opportunities',*NAMES,*['changed_'+k for k in NAMES]]);w.writerows(rows)
    clusters=sorted({r[0]for r in rows})
    n=len(clusters)
    values=np.array([[np.mean([[k/r[3]for k in r[5:10]]for r in rows if r[0]==g and r[2]==j],axis=0)
                       for j in range(1,7)]for g in clusters])
    out=[]
    for j in [0,4,5,6]:
        z=values[:,j-1,:] if j else values.mean(1)
        for m in [2,3,4]:
            for k in [0,1]:
                d=z[:,m]-z[:,k]
                mu=d.mean();se=d.std(ddof=1)/np.sqrt(n)
                p=t.sf((mu-.001)/se,n-1) if se else float(mu<=.001)
                out.append([j,NAMES[m],NAMES[k],n,mu,mu-t.ppf(1-.05/24,n-1)*se,p,0])
    top=0
    for i,row in enumerate(sorted(out,key=lambda z:z[-2])):
        top=min(1.,max(top,row[-2]*(24-i)))
        row[-1]=top
    with open(name+'.credit.tests.csv','w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('window variant baseline clusters gain lower p holm'.split());w.writerows(out)
    print(name,values.mean((0,1)),sum(v[-1]<.05 for v in out),sum(r[4]for r in rows),flush=True)
if __name__=='__main__':
    for tag in sys.argv[1:]:report(tag)
