"""Exact arithmetic implications, independent codec and deployment checks. No stored outcomes."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
from itertools import product
from math import comb
import numpy as np
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).parent))
import gp_bound as g
import gp_rank as rank
import gp_port as port

def check(x):
    if not x:raise AssertionError('verification')

def cert(out):
    v=json.loads((out/'gp_score.json').read_text())
    s=v['0'];n=s['rows']//2;first=F(s['net'],2);square=F(s['lost']+s['gained'],2)
    low=F(238,100000);high=F(915,100000)
    def test(mu,total,sign):
        return sign*(total-n*mu)/8-F(3,5)*(square-2*mu*total+n*mu*mu)/64
    check(test(low,first,1)>7 and test(high,square,-1)>7)
    report=json.loads((out/'gp_dual.json').read_text())
    limit=F(4174,1000000)
    check(limit>report['mixture']['majority'])
    residual=limit-low
    ordinary=low-F(4,100)*high
    check(residual<F(1,512)<ordinary)
    check(F(18,512)+F(12,1096)<F(1,20))
    wealth={}
    for file in ('gp_score.json','gp_edge.json'):
        item=json.loads((out/file).read_text())
        wealth[file]={i:[int(e>=512*(1<<80))for e in item[i]['final_q80']]for i in ('32','96','0')}
    return dict(gain_floor=float(low),change_ceiling=float(high),regret_ceiling=float(limit),
                remaining_bound=float(residual),robust_joint_lower=float(ordinary),
                log_bounds=[float(test(low,first,1)),float(test(high,square,-1))],
                family_risk_upper=float(F(18,512)+F(12,1096)),passed=wealth)

def functional():
    total=0
    for n in range(1,13):
        for k in range(n+1):
            ix=range(comb(n,k))
            rows=port.unpack(n,k,ix)
            check(all(rank.rank(r)==(k,j) for j,r in enumerate(rows)))
            total+=len(rows)
    sizes={}
    for n in (32,96):
        for policy in ('count','edge'):
            shape=port.shapes(n,policy)
            N=0;nominal=0;checked=0
            for neg in product(*(range(z+1) for z in shape)):
                q=1
                for w,k in zip(shape,neg):q*=comb(w,k)
                if 2*sum(neg)>=n:continue
                N+=q;nominal+=q//512
                if q>=512 and (checked<4 or (sum(neg)==n//4 and checked<8)):
                    b=q//512
                    x=port.group(n,neg,b//2,policy)
                    for j,row in enumerate(x):
                        check(port.code(row,policy)==(neg,b//2+j*b,b))
                    if policy=='count':check(np.array_equal(x,rank.peers(n,neg[0],b//2)))
                    checked+=1
            check(2*N+comb(n,n//2)==1<<n)
            sizes[str(n)+policy]=dict(strict_majority_words=N,winning_columns=nominal,checked=checked)
    row=np.array([1-2*((2684354563>>i)&1) for i in range(32)],'i1')
    values=g.stats(row[None,:],verify=1)[0]
    check(values[5]==1 and values[4]==0)
    receipt={}
    for policy in ('count','edge'):
        for sign in (-1,1):
            p,m=g.cb._integer(row*sign)
            for t in range(33):
                y=port.RankGate(32,policy)
                for symbol in row[:t]:y.feed(int(sign*symbol))
                y=port.RankGate.resume(y.snapshot())
                for symbol in row[t:]:y.feed(int(sign*symbol))
                check(y.address(sign)==port.code(row,policy))
            a,cost=y.finish(sign,int(values[7]),p,m,g.cells,g.c)
            check(a==(-sign if policy=='count' else sign))
            receipt[policy]=dict(address=y.address(sign),touches=cost)
    prob=F(2,5)**4*F(3,5)**2*F(19,20)**26
    check(prob>F(1,512))
    # Constrained replay of genuine v3 API against the rank voter, no target access.
    r=np.random.default_rng(1865930)
    sample=g.cd.draw(r,1024)
    checked=0
    for n in (32,96):
        _,x=g.cd.rows(sample,n)
        acts=g.stats(x,verify=len(x))
        for i in np.flatnonzero((acts[:,1]>0)&(acts[:,3]>.12))[:6]:
            v2=int(acts[i,5]);f=int(acts[i,7]);endpoint=port.RankGate(n)
            for symbol in x[i]:endpoint.feed(int(symbol))
            p,m=g.cb._integer(x[i])
            got,cost=endpoint.finish(v2,f,p,m,g.cells,g.c)
            changed,*_=rank.selected(x[i],v2,f)
            check(got==(-v2 if changed else v2))
            checked+=1
    check(checked==12)
    return dict(small_words=total,partitions=sizes,mask=2684354563,
                edge_counter_probability=float(prob),response=receipt,mirrored_restarts=132,
                official_select_rows=2048,streaming_decisions=checked)

def main(out):
    result=dict(certificate=cert(out),functional=functional())
    p=(json.dumps(result,sort_keys=True,indent=1)+'\n').encode()
    (out/'gp_check.json').write_bytes(p)
    print(result,flush=True)
    print(len(p),hashlib.sha256(p).hexdigest())
if __name__=='__main__':main(Path(sys.argv[2]))
