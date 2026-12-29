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
def pass_through(rows,rho):
    ck(0<=rho<1,'domain')
    low,high=1-rho,1+rho
    previous=None
    ranges=[]
    for _,a,b,w in rows:
        if previous is not None:
            elapsed=w-previous
            a=max(a,ranges[-1][0]+elapsed/high)
            b=min(b,ranges[-1][1]+elapsed/low)
        if a>b:return None
        ranges.append((a,b))
        previous=w
    x=[ranges[-1][0]]
    for i in reversed(range(len(rows)-1)):
        dw=rows[i+1][3]-rows[i][3]
        x.append(max(ranges[i][0],x[-1]-dw/low))
    x.reverse()
    ck(all(a<=t<=b for t,(_,a,b,w)in zip(x,rows)),'membership')
    rates=[(r[3]-l[3])/(v-u)for l,r,u,v in zip(rows,rows[1:],x,x[1:])]
    ck(min(rates)>=low and max(rates)<=high,'slopes')
    return x,ranges
def bounds(rows):
    # All interval pairs are considered. Keep the first occurrence of a tie.
    lower=Q(0);upper=None;lp=up=None
    for j,(name,a,b,w)in enumerate(rows):
        for k,u,v,t in rows[:j]:
            l,h=(w-t)/(b-u),(w-t)/(a-v)
            if l>lower:lower=l;lp=[k,name]
            if upper is None or h<upper:upper=h;up=[k,name]
    return lower,upper,lp,up
def verify_group(data,col,ref):
    rows=observations(data,col)
    lo,hi,lp,up=bounds(rows)
    rho=max(Q(0),lo-1,1-hi)
    ck(rho==Q(int(ref['n']),int(ref['d'])),'independent integer computation')
    x,ranges=pass_through(rows,rho)
    ck(len(ranges)==len(ref['intervals'])==ref['rows'],'size')
    for (l,h),(a,b)in zip(ranges,ref['intervals']):
        ck(l==Q(int(a),int(ref['d'])+int(ref['n'])) and h==Q(int(b),int(ref['d'])-int(ref['n'])),'independent recurrence')
    if rho:
        ck(pass_through(rows,rho*Q(999999,1000000)) is None,'strictly smaller band')
    if lo<=hi:
        off=max(w-lo*b for name,a,b,w in rows)
        ck(all(a<=(w-off)/lo<=b for name,a,b,w in rows),'global model')
    return dict(count=len(rows),clock=ref['clock'],lower_rate=str(lo),lower_pair=lp,upper_rate=str(hi),upper_pair=up,one_affine_model=lo<=hi,rho=str(rho),minimum_ppm=round(float(rho*1000000),9),witness=[str(t)for t in x])
def main():
    for line in read('SHA256SUMS').decode().splitlines():
        h,f=line.split(maxsplit=1)
        ck(Path(f).name==f and hashlib.sha256(read(f)).hexdigest()==h,'content')
    refs=load('reference.json')
    groups=[collect('334'),collect('366')]
    groups.append(groups[0]+groups[1])
    all_results=[[verify_group(rows,c,refs[i][c])for c in range(3)]for i,rows in enumerate(groups)]
    for group in all_results:
        ck([r['one_affine_model']for r in group]==[True,False,True],'affine')
    print(json.dumps(all_results,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
