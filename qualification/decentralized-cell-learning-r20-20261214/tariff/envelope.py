"""Exact finite-panel frontiers and conditional upper bounds. Uses no individual outcomes."""
from fractions import Fraction as Q
from itertools import combinations
from pathlib import Path
import csv,json,sys
D=Path(__file__).resolve().parent
N=15607
U=51200
PRICES=(0,1,2,5,10,20)
ARMS=('wsp','words_now','words','average_now','average','joint_now','joint')
COSTS=(318,513,1025,831,1343,830,1342)
MARKUP=(0,0,0,128,128,128,128)

def load(name):
    with (D/name).open()as f:return list(csv.DictReader(f))

def fixed(rows,adjusted,central):
    label=''if adjusted else 'raw_'
    price={k:sum(c)for k,c in zip(ARMS,zip(COSTS,(0,)*len(ARMS)if central else MARKUP))}
    out={}
    for k in ARMS:
        values=rows[0,label+k]
        assert all(rows[p,label+k]['net']==values['net']for p in PRICES)
        out[k]=(int(values['net'])*U,-price[k]*N)
    return out

def lines(rows,name):
    return {name+'_'+str(p):(int(rows[p,name]['net'])*U,-int(rows[p,name]['units']))for p in PRICES}

def value(pair,p):
    return pair[0]+pair[1]*p

def best(f,p):
    return max(f,key=lambda k:(value(f[k],p),f[k][1],k))

def breaks(f,lo,hi):
    xs={Q(lo),Q(hi)}
    for (a,b),(c,d) in combinations(f.values(),2):
        if b!=d:
            pos=Q(c-a,b-d)
            if lo<pos<hi:xs.add(pos)
    return sorted(xs)

def frontier(f,lo,hi):
    spans=[];xs=breaks(f,lo,hi)
    for l,r in zip(xs,xs[1:]):
        name=best(f,(l+r)/2)
        if spans and spans[-1]['winner']==name:spans[-1]['right']=str(r)
        else:spans.append(dict(left=str(l),right=str(r),winner=name))
    return spans

def segment(f,l,r,bl,br):
    slope=Q(br-bl,r-l);intercept=Q(bl)-slope*l
    sec=(intercept,slope)
    def margin(x):return value(sec,x)-max(value(row,x)for row in f.values())
    xs=breaks(f,l,r)
    peak=max((margin(x),x)for x in xs)
    left,right=Q(l),Q(r)
    for a,b in f.values():
        d=slope-b;c=intercept-a
        if d>0:left=max(left,-c/d)
        if d<0:right=min(right,-c/d)
        if not d and c<=0:left=right=Q(r);break
    if peak[0]<=0:
        assert left>=right
        possible=None
    else:
        assert left<right and margin((left+right)/2)>0
        possible=dict(left=str(left),right=str(right),include_left=margin(left)>0,include_right=margin(right)>0)
    return dict(left=l,right=r,maximum_gap_credits=str(peak[0]/U),price_at_peak=str(peak[1]),
                strictly_positive_not_excluded=possible)

def report(f,bnd):
    segments=[segment(f,l,r,bnd[l],bnd[r])for l,r in zip(PRICES,PRICES[1:])]
    return dict(frontier=frontier(f,0,20),segments=segments,
        point_gap_credits={str(p):str(Q(bnd[p]-max(value(row,p)for row in f.values()),U))for p in PRICES})

def run():
    rows={(int(r['price']),r['method']):r for r in load('totals.csv')if r['domain']=='all'}
    entries=load('bounds.csv')
    bnd={p:sum(int(r['route_upper'])for r in entries if int(r['price'])==p)for p in PRICES}
    slopes=[Q(bnd[b]-bnd[a],b-a)for a,b in zip(PRICES,PRICES[1:])]
    assert slopes==sorted(slopes)
    pools={choice+'_'+kind:fixed(rows,choice=='adjusted',kind=='central')
         for choice in ('raw','adjusted')for kind in ('central','remote')}
    pools['local_fold_choices']=lines(rows,'local_fixed')
    pools['remote_fold_choices']=lines(rows,'fixed')
    pools['remote_best_fixed']={tag+'_'+k:v for tag in ('raw_remote','adjusted_remote')for k,v in pools[tag].items()}
    pools['central_best_fixed']={tag+'_'+k:v for tag in ('raw_central','adjusted_central')for k,v in pools[tag].items()}
    for p in PRICES:
        assert max(value(row,p)for row in lines(rows,'route').values())<=bnd[p]
    out={k:report(f,bnd) for k,f in pools.items()}
    return (json.dumps(out,indent=2,sort_keys=True)+'\n').encode()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    raw=run();path=D/'envelope.json'
    if sys.argv[1:]==['--write']:path.write_bytes(raw)
    assert path.read_bytes()==raw
    print('Exact price envelopes checked')
