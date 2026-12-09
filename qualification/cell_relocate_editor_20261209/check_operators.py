"""Read the old twelve concrete witnesses and independently materialize every tested tour."""
import hashlib
import itertools
import json
import math
from pathlib import Path
from domain import D,I,NATIVE,coins,enc,euclidean,tour_value

Q=Path(__file__).resolve().parent


def materialize(route,op,i,j):
    if op==1:
        a,b=sorted((i,j));return route[:a+1]+route[a+1:b+1][::-1]+route[b+1:]
    x,anchor=route[i],route[j];order=[v for v in route if v!=x];p=order.index(anchor)+1
    return order[:p]+[x]+order[p:]


def matrix(d):
    n=len(d);return (I*(n*n))(*(v for row in d for v in row))


def one(d,t,i,j,op):
    n=len(t);native=(I*n)(*t);work=(I*12)();gain=NATIVE.move_witness(n,matrix(d),native,op,i,j,work)
    actual=materialize(t,op,i,j);assert list(native)==actual
    assert gain==tour_value(d,t)-tour_value(d,actual) and work[1]==(4 if op==1 else 6)
    return gain,actual,list(work)


def exact_minor_oracle():
    pts=[(0,0),(7,2),(11,0),(16,8),(13,15),(4,16),(0,10),(8,9)]
    d=euclidean(pts);cases=0
    for p in itertools.permutations((2,4,6,7)):
        t=[0,p[0],1,p[1],3,p[2],5,p[3]]
        for i in range(8):
            for j in range(8):
                if i==j or (i-j)%8 in (1,7):continue
                for op in (1,2):one(d,t,i,j,op);cases+=1
    assert cases==1920
    t=(I*8)(*range(8))
    for op,i,j in [(1,0,7),(2,7,0),(2,2,2)]:
        w=(I*12)();assert NATIVE.move_witness(8,matrix(d),t,op,i,j,w)==-2147483647 and list(w)==[0]*12
    return cases


def reference_search(d,start,mode,q,seed64,slots):
    n=len(start);near=[sorted((b for b in range(n) if b!=a),key=lambda b:(d[a][b],b)) for a in range(n)]
    r=seed64;mask=2**64-1
    work=[0]*12
    def take():
        nonlocal r
        r=(r+0x9e3779b97f4a7c15)&mask;x=r;x=((x^(x>>30))*0xbf58476d1ce4e5b9)&mask
        x=((x^(x>>27))*0x94d049bb133111eb)&mask;work[8]+=1;return x^(x>>31)
    t=start[:];best=t[:];value=tour_value(d,t);bv=value;stale=0
    for _ in range(slots):
        work[0]+=1;stale+=1;x=take()%n
        y=near[x][take()%min(n-1,[4,8,12,20,n-1][q%5])];i=t.index(x);j=t.index(y)
        if (i-j)%n in (0,1,n-1):j=(i+2+take()%(n-3))%n;work[10]+=1
        moves={op:materialize(t,op,i,j) for op in ((1,) if mode==1 else (2,) if mode==2 else (1,2))}
        gain={op:value-tour_value(d,v) for op,v in moves.items()}
        a,b=gain.get(1,0),gain.get(2,0)
        work[1]+=sum(4 if op==1 else 6 for op in gain);work[2]+=1 in gain;work[3]+=2 in gain
        work[11]+=a>0 and b>0
        active=[op for op,v in gain.items() if v>0]
        if not active:continue
        if len(active)==1:op=active[0]
        elif mode==3:op=2 if stale>=n else 1
        else:
            ix=q//5
            right=(True,b*2>a,b>a,b>2*a,False)[ix];op=2 if right else 1
        t=moves[op];value-=gain[op];stale=0;work[3+op]+=1
        work[7]+=abs(j-i) if op==1 else abs(j-i)+int(i<j)
        if value<bv:bv=value;best=t[:];work[6]+=1
    return t,best,value,bv,stale,work,near


def dispatch_checks():
    t=[0,4,1,5,7,3,6,2];d=euclidean([(0,0),(7,2),(11,0),(16,8),(13,15),(4,16),(0,10),(8,9)]);count=0
    for mode in range(4):
        for q in (0,7,12,19,24):
            z=92381+q
            st,bt,v,b,stale,w,near=reference_search(d,t,mode,q,z,24)
            c=(I*195)();cw=(I*12)();n=len(t)
            for k,x in enumerate(t):c[k]=c[96+k]=x
            c[192]=c[193]=tour_value(d,t)
            nh=(I*(n*(n-1)))(*(v for row in near for v in row))
            assert NATIVE.search_moves(n,matrix(d),nh,c,mode,q,z,24,cw)==0
            assert (list(c[:n]),list(c[96:96+n]),c[192],c[193],c[194],list(cw))==(st,bt,v,b,stale,w)
            count+=1
    return count



def kick_checks():
    d=euclidean([(0,0),(7,2),(11,0),(16,8),(13,15),(4,16),(0,10),(8,9)])
    best=[0,4,1,5,7,3,6,2];n=len(best)
    for z in (0,1,19,788):
        r=z;cuts=set();draws=0
        while len(cuts)<4:
            r=(r+0x9e3779b97f4a7c15)%(2**64);v=r
            v=((v^(v>>30))*0xbf58476d1ce4e5b9)%(2**64);v=((v^(v>>27))*0x94d049bb133111eb)%(2**64)
            cuts.add(1+(v^(v>>31))%(n-1));draws+=1
        a,b,c,e=sorted(cuts);t=best[:a]+best[c:e]+best[b:c]+best[a:b]+best[e:]
        state=(I*195)();cost=(I*12)()
        for k,v in enumerate(best):state[k]=state[96+k]=v
        state[192]=state[193]=tour_value(d,best);state[194]=7
        assert NATIVE.fixed_kick(n,matrix(d),state,z,cost)==0
        assert list(state[:n])==t and state[192]==tour_value(d,t) and state[194]==0
        out=t if state[192]<tour_value(d,best) else best
        assert list(state[96:96+n])==out and state[193]==tour_value(d,out)
        assert cost[1]==n and cost[8]==draws and cost[9]==1
    return 4

def main():
    original=(Q/'ARCHIVED_12.json').read_bytes();assert hashlib.sha256(original).hexdigest()=='765681179f457812f39019bbbafeefe7ea2d2e547098e2d14356546928d0eaa0'
    paid=0;prior=[]
    for r in json.loads(original)['rows']:
        tab=euclidean(r['pts']);tour=list(bytes.fromhex(r['source_route']));assert tour_value(tab,tour)==r['L']
        g,out,w=one(tab,tour,*r['ij'],2)
        assert g==-r['delta'] and 500*g>r['L0'] and bytes(out).hex()==r['expected_route']
        prior.append([r['i'],g,w[1]]);paid+=w[1]
    minor=exact_minor_oracle();dispatch=dispatch_checks()
    assert len(prior)==12 and paid==72 and dispatch==20
    result=dict(ok=True,old_witnesses=prior,old_native_distance_queries=paid,independent_fixed_kicks=kick_checks(),
                independent_materializations=minor,invalid_witness_controls=3,independent_dispatches=dispatch,
                native_dispatch_slots=dispatch*24,new_graphs_for_training=0)
    (Q/'operator-check.json').write_bytes(enc(result));print(json.dumps(result),flush=True)


if __name__=='__main__':main()
