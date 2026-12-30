"""Verify a six-step Q24 spectral edit and its optimality using exact integers."""
import json,struct,sys,hashlib
from pathlib import Path
from itertools import accumulate
from fractions import Fraction as F
Q=1<<24
X=1<<34
N=151
B=1<<112
T=10**10
def need(x):
    if not x:raise ValueError("invalid certificate")
def sha(x):return hashlib.sha256(x).hexdigest()
def dot(w,v):return sum(a*b for a,b in zip(w,v))
def pack(w):return struct.pack('<'+'Q'*len(w),*w)
def enclose(a):
    # Return a rigorous enclosure of exp(-a) in multiples of 1/B.
    need(a>=0)
    if a>=40:
        # e > 27/10 by its positive power series.
        need(F(27,10)**40>2**56)
        return 0,B>>56
    s=term=F(1)
    for i in range(1,26):
        term*=-a/(64*i);s+=term
        if i==24:upper=s
    low=s
    u=low*B;v=upper*B
    l=u.numerator//u.denominator
    h=-((-v.numerator)//v.denominator)
    for i in range(6):
        l,h=(l*l)//B,(h*h+B-1)//B
    need(0<=l<=h<=B)
    return l,h
def recompute(d):
    w=d['weights'];g=d['features_q34'];x=list(map(F,d['features_f64']));t=F(d['anchor_target'])
    rates=d['rates'];need(len(rates)==len(x)==len(g)==N and len(w)==7)
    need(all(a<b for a,b in zip(rates,rates[1:])))
    need(all(g[i]>=g[i+1] for i in range(N-1)) and g[0]<=X and g[-1]>=0)
    need(sha(pack(w[0]))==d['paired_u64'] and sha(pack(w[-1]))==d['prefix_u64'])
    low=[];high=[]
    for a,q,f in zip(rates,g,x):
        arguments=(F(a)/5,F(a)*F(.2),F(a*.2))
        boxes=[enclose(u)for u in arguments]
        lo=min(v[0]for v in boxes);hi=max(v[1]for v in boxes)
        need((2*q-1)*B<2*X*lo<=2*X*hi<(2*q+1)*B)
        need(abs(f-F(lo,B))<F(1,10**14) and abs(f-F(hi,B))<F(1,10**14))
        low.append(lo);high.append(hi)
    c=[list(accumulate(u))for u in w]
    diff=[j-i for i,j in zip(c[0],c[-1])]
    need(min(diff)==-3 and max(diff)==6)
    # For radius at most 4/6 at the first step, these are componentwise lower bounds.
    floor=[c[0][j]-((4-diff[j])//6)for j in range(N)]
    floor[-1]=Q
    grad=[a-b for a,b in zip(g,g[1:]+[0])]
    impossible=dot(floor,grad)-t*Q*X
    need(impossible.denominator==1 and impossible*T>Q*X)
    steps=[];peak_abs=F(0);peak_interp=0;changed=0
    for i,row in enumerate(w):
        need(len(row)==N and all(type(a)is int and 0<=a<=Q for a in row) and sum(row)==Q)
        raw=dot(row,g);res=raw-t*Q*X
        need(res.denominator==1)
        f64gap=abs(dot(row,x)/Q-t)
        exactgap=max(abs(F(dot(row,v),B*Q)-t)for v in (low,high))
        integergap=abs(res/(Q*X));worst=max(f64gap,exactgap,integergap)
        need(worst*T<=1 and 0<=raw<=Q*X)
        peak_abs=max(peak_abs,worst)
        interp=max(abs(6*(a-b)-i*delta)for a,b,delta in zip(c[i],c[0],diff))
        peak_interp=max(peak_interp,interp)
        prev=max(i-1,0)
        move=max(abs(a-b)for a,b in zip(c[i],c[prev]))
        need(move==int(i!=0))
        packet=[z for a,b in zip(w[prev],row)for z in (a,b-a+Q)]
        changes=sum(a!=b for a,b in zip(w[prev],row));changed+=changes
        steps.append(dict(index=i,changed=changes,step_prefix_radius=move,interpolation_sixths=interp,
                         q34_dot=raw,q34_error_numerator=int(res),ordinary_gap=float(f64gap),
                         certified_exp_gap_bound=str(exactgap),u64_sha256=sha(pack(row)),
                         repair_packet_sha256=sha(pack(packet)) if i else None))
    need(peak_interp==5)
    return dict(prefix_range=[min(diff),max(diff)],peak_anchor_gap_upper=float(peak_abs),
                total_changed_coordinates=changed,optimal_steps=6,optimal_interpolation_sixths=peak_interp,
                impossible_numerator=int(impossible),denominator=Q*X,steps=steps)
def check_sources(fixture,selection,paired,prefix):
    def obj(path,digest,git=False):
        b=Path(path).read_bytes()
        v=hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest() if git else sha(b)
        need(v==digest);return json.loads(b)
    refs=fixture['source']
    u=obj(selection,refs['selection']);a=obj(paired,refs['git']['paired'],True);b=obj(prefix,refs['git']['prefix'],True)
    need(u['fixture']['rates']==fixture['rates'] and u['selected_id']=='ridge_1e-8')
    need(a['weights']==fixture['weights'][0] and b['weights']==fixture['weights'][-1])
    need(a['target']==[1,fixture['anchor_target']] and b['old_sha256']==sha(Path(paired).read_bytes()))
if __name__=='__main__':
    raw=Path(__file__).with_name('history_theta_bridge.json').read_bytes()
    need(sha(raw)=='c25d243c34bf4352346d91d3763214aa75b7fb26bfe646ab4b99572a7a244590')
    d=json.loads(raw)
    need(len(sys.argv)in (1,4))
    if len(sys.argv)==4:check_sources(d,*sys.argv[1:])
    print(json.dumps(recompute(d),separators=(',',':')))
