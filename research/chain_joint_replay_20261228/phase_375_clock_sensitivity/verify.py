"""Offline piecewise linear clock interpolation on disjoint ordered observation brackets."""
from fractions import Fraction as Q
from pathlib import Path
import json,hashlib,re
root=Path(__file__).resolve().parent
def ck(ok,why):
    if not ok:raise ValueError(why)
def read(p):return (root/p).read_bytes()
def load(p):return json.loads(read(p))
def collect(n):
    rec=load(n+'.json')
    ck(rec['exit']==0 and rec['state']=='succeeded' and rec['host']=='rog','job')
    stages=re.findall(r'^BATCH_CLOCK (\S+) (.*)$',rec['output'],re.M)
    ck([p for p,_ in stages]==['prepare_before','prepare_after','launch_before','launch_after','relay_return','child_return','reopen_before','reopen_after'],'stages')
    data=[]
    for stage,line in stages:
        batch=json.loads(line)
        ck(len(batch)==8,'count')
        for idx,x in enumerate(batch):
            ck(len(x)==7 and all(type(t)is int and t>=0 for t in x),'row')
            data.append((f'{n}.{stage}.{idx}',x))
    return data
def observations(data,column):
    rows=[(k,Q(v[column]),Q(v[6-column]),Q(v[3])) for k,v in data]
    ck(len(rows)>1 and all(a<=b for k,a,b,t in rows),'brackets')
    ck(all(z[2]<w[1] and z[3]<w[3]for z,w in zip(rows,rows[1:])),'order')
    return rows
def q(x):
    return Q(int(x[0]),int(x[1]))
def pairs(rows):
    for j,(v,a,b,w) in enumerate(rows):
        for u,x,y,z in rows[:j]:
            yield w-z,b-x,a-y,(u,v)
def interval_extend(rows,r,eps):
    # Use the smallest y(t) whose value at b_i is at least w_i - eps for every i.
    lo,hi=1-r,1+r
    ck(0<=r<1 and eps>=0,'domain')
    def envelope(x):
        return max(w-eps+(x-b)*(hi if x<b else lo) for _,a,b,w in rows)
    for key,a,b,w in rows:
        ck(envelope(a)<=w+eps and envelope(b)>=w-eps,'envelope')
def piecewise(rows,r,ref):
    margin=max([Q(0)]+[max(w-(1+r)*dx,(1-r)*mn-w)for w,dx,mn,pair in pairs(rows)])/2
    ck(margin==q(ref),'piecewise exact')
    if margin>0:
        (a,b,side)=ref[2:]
        [(w,dx,mn)]=[(w,dx,mn)for w,dx,mn,names in pairs(rows)if names==(a,b)]
        ck((w-(1+r)*dx if side=='high' else (1-r)*mn-w)==2*margin,'active constraint')
    interval_extend(rows,r,margin)
    return str(margin)
def affine(rows,ref):
    eps=q(ref['affine'])
    # Two active pairs give a lower bound that is independent of the candidate slope.
    pos={tuple(v):i for i,v in enumerate(ref['names'])}
    found={pos[p]:(w,dx,mn) for w,dx,mn,p in pairs(rows) if p in pos}
    x,m,_=found[0]
    y,_,n=found[1]
    ck(x*n-y*m==2*eps*(m+n) and eps>0,'optimality')
    rate=(x-2*eps)/m
    ck(rate==(y+2*eps)/n==q(ref['slope']) and rate>0,'optimal rate')
    offset=max(w-eps-rate*b for _,a,b,w in rows)
    ck(all(rate*a+offset<=w+eps and rate*b+offset>=w-eps for _,a,b,w in rows),'affine membership')
    return dict(eps_ns=str(eps),rate=str(rate),offset=str(offset))
def fit(rows):
    return max(Q(0),max(max(w/dx-1,1-w/mn) for w,dx,mn,k in pairs(rows)))
def main():
    for l in read('SHA256SUMS').decode().splitlines():
        h,name=l.split('  ',1)
        ck(name==Path(name).name and hashlib.sha256(read(name)).hexdigest()==h,'digest')
    for n,h in load('source.json').items():
        ck(hashlib.sha256(read(n)).hexdigest()==h,'fixed inputs')
    older=collect('334')+collect('366')
    later=collect('370')
    rr=fit(observations(older,1))
    ck(rr==Q(18651,1012905216),'previous sample fit')
    ck(older[-1][1][3]<later[0][1][3],'later')
    results=[]
    for data,z in zip((older,later,older+later),load('reference.json'),strict=True):
        rows=observations(data,1)
        ck(fit(observations(data,0))==fit(observations(data,2))==0,'other clocks')
        ck(rr==q(z['train']),'reference prior')
        r=fit(rows)
        ck((r>rr)==(data!=older),'drift')
        results.append(dict(points=len(rows),raw_best_rate_band=str(r),raw_ppm=round(float(r*1000000),9),
                unit_eps_ns=piecewise(rows,Q(0),z['unit']),
                previous_band_eps_ns=piecewise(rows,rr,z['earlier']),best_affine=affine(rows,z)))
    return results
if __name__=='__main__':
    out=main()
    if (root/'verified.json').exists():ck(load('verified.json')==out,'results')
    print(json.dumps(out,indent=2,sort_keys=True))
