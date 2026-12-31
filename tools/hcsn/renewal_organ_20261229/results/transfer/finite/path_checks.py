"""Recompute rational branch moments; exact ray test independent of candidate and reference."""
from pathlib import Path
import sys,json,hashlib
from collections import Counter
from fractions import Fraction as F
from itertools import product
sys.path.insert(0,str(Path(__file__).resolve().parent))
from finite_path import combine,certificate,at,series,times,scale,plus,exact_sign,need,Z
def direct(s,t):
    b=s['belief'];n=len(b)
    v=w=F()
    total=F()
    for y,C in enumerate(s['critics']):
        m=[]
        for j in range(n):
            a=F()
            for i in range(n):
                a+=(b[i]+s['belief_direction'][i]*t)*(s['kernel'][i][j][y]+s['kernel_direction'][i][j][y]*t)
            need(a>=0)
            m.append(a)
        q=sum(m);total+=q
        if q:
            p=[x/q for x in m]
            h=sum(p[i]*C[i][j]*p[j]for i,j in product(range(n),repeat=2))
            v+=q*h;w+=q*h*h
    need(total==1 and w>=v*v)
    return v,w,w-v*v
def compare(old,new,beta,c):
    # Direct comparison with two distinct radicals. Square in the order of larger variance.
    d=new[0]-old[0]-c
    if not beta or new[2]==old[2]:return int(d>0)-int(d<0)
    if new[2]<old[2]:return -compare(new,old,beta,-c)
    if d<=0:return -1
    u=d/beta
    z=new[2]-old[2]-u*u
    if z<0:return 1
    r=4*u*u*(1+old[2])-z*z
    return int(r>0)-int(r<0)
def witness(b0,b1,a,b,c,d):
    arrow=lambda x:tuple(F(i==x)for i in range(2))
    def cube(x):return tuple(tuple(F(2*i+j==x)for j in range(2))for i in range(2))
    def sub(x,y):
        if type(x)is F:return x-y
        return tuple(sub(a,b)for a,b in zip(x,y,strict=True))
    v,w=arrow(b0),arrow(b1)
    k=(cube(a),cube(b));l=(cube(c),cube(d))
    C=(((F(-1),F(-4)),(F(-2),F(-1,4))),((F(),F(-2)),(F(-1),F(-3))))
    return dict(belief=v,belief_direction=sub(w,v),kernel=k,kernel_direction=sub(l,k),critics=C,feasible_radius=F(1))
def cases():
    for x in product(range(2),range(2),*([range(4)]*4)):
        yield witness(*x)
def roundtrip(s,stats,examples,sample=False):
    m=combine(s)
    D,A,B,e,r=m
    old=direct(s,F())
    v=series(A,D);w=series(B,D);g=plus(w,scale(-1,times(v,v)))+Z*3
    need((v[0],w[0],g[0])==old)
    stats['paths']+=1
    for j in e:stats['branch_'+str(j)]+=1
    for i in range(1,9):
        t=r*i/8;x=direct(s,t);den=at(D,t)
        if den:
            need(x[:2]==(at(A,t)/den,at(B,t)/den))
            stats['mass_points']+=1
        else:
            need(t==r)
            stats['zero_endpoint']+=1
    results=[]
    for beta,fee in [(F(),Z),(F(1,4),Z),(F(1,4),(F(),F(1,8)))]:
        cert=certificate(m,r,beta,fee)
        need(cert is not None)
        cut=F(cert['radius'])
        for i in (1,3,5,8):
            t=cut*i/8
            need(cert['sign']==compare(old,direct(s,t),beta,at(fee,t)))
            stats['signed_points']+=1
        stats['result_'+str(cert['sign'])]+=1
        stats['order_'+str(cert['order'])]+=1
        stats['halved']+=int(cert['halves']>0)
        stats['max_halves']=max(stats['max_halves'],cert['halves'])
        whole=compare(old,direct(s,r),beta,at(fee,r))
        if whole*cert['sign']==-1:
            need(cut<r)
            stats['reversal']+=1
            if cert['sign']>0:stats['local_gain_end_loss']+=1
            if beta and cert['sign']>0 and len(fee)==2 and 'gain_lost'not in examples:
                examples['gain_lost']={'path':s,'base':old,'end':direct(s,r),'end_sign':whole,'beta':beta,'fee':fee,'certificate':cert}
            if 'reversal'not in examples:
                examples['reversal']={'path':s,'base':old,'end':direct(s,r),'end_sign':whole,'beta':beta,'fee':fee,'certificate':cert}
        results.append(cert)
    if sample:return dict(orders=e,mean=v,second=w,variance=g[:3],ranges=results)
def main(path):
    expected='ddadca6860c2ba0207d14da87413cc1ffcaa4af37543d6cf0c3634332a5d0920'
    raw=Path(path).read_bytes()
    need(hashlib.sha256(raw).hexdigest()==expected)
    scope={}
    exec(compile(raw,'fixed_fixtures','exec'),scope)
    examples={};grid=Counter();source=Counter()
    out={k[:3]:roundtrip(s,source,examples,True)for k,s in scope['positive_fixtures']()}
    need(len(out)==8 and out['P06']['orders']==[0,2])
    need(out['P06']['mean']==(F(-1,2),0,F(-1,2)) and out['P06']['variance']==(0,0,F(1,4)))
    need(out['P07']['mean'][:2]==(F(-5,8),F(-3,32)) and out['P07']['variance'][:2]==(F(9,64),0))
    for s in cases():roundtrip(s,grid,examples)
    need(grid['paths']==1024 and grid['reversal']>0)
    print(json.dumps(dict(fixture_sha256=expected,declared=source,results=out,deterministic=grid,examples=examples,
        candidate_calls=0,reference_calls=0,model_calls=0,production=False),indent=1,default=str,sort_keys=True))
if __name__=='__main__':main(sys.argv[1])
