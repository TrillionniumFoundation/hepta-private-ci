"""Certify discrete optimality on retained four-state decision problems by exact comparisons."""
from fractions import Fraction as F
import hashlib,json,sys
from math import isqrt
from pathlib import Path

S=1<<192
def need(x):
    if not x:raise ValueError('corpus or enclosure')
def up(a,b):return -((-a)//b)

def logcosh(u):
    # Positive cosh series. End with term 80 (degree 160). Remaining ratios <= 1/2.
    need(abs(u)<=4)
    a=u.numerator**2;b=u.denominator**2
    lo=hi=term_l=term_h=S
    for k in range(1,81):
        denom=b*2*k*(2*k-1)
        term_l=term_l*a//denom
        term_h=up(term_h*a,denom)
        lo+=term_l;hi+=term_h
    hi+=term_h
    # Scale down by 64 via six nested roots, rounding each endpoint outwards.
    for _ in range(6):
        lo=isqrt(lo*S);hi=isqrt(hi*S)+1
    need(S<=lo<=hi<=2*S)
    # ln(y) = sum_{k>=1} (1-1/y)^k/k.
    a=S-up(S*S,lo);b=S-S*S//hi
    need(0<=a<=b and b*8<=S)
    l=h=0;pl=ph=S
    for k in range(1,65):
        pl=pl*a//S;ph=up(ph*b,S)
        l+=pl//k;h+=up(ph,k)
    # Remainder <= z^64 * z / ((1-z)*65), bounded here by z^64.
    return F(64*l,S),F(64*(h+ph),S)

def residual(row,u):
    d,r,l,b,m,cap=map(F,row['parameters'])
    c=row['counts'];v=list(map(F,row['values']))
    need(d>0 and r>l>=0 and m>0 and 0<=b*m<=1 and -cap<=F(row['reward'])<=0)
    need(0<len(c)==len(v)<=1024 and all(type(x)is int and 0<=x<2**32 for x in c) and 0<sum(c)<=10**9 and all(-m<=x<=0 for x in v))
    den=sum(c)
    mean=sum(w*x for w,x in zip(c,v))/den
    var=sum(w*(x-mean)**2 for w,x in zip(c,v))/den
    z=1+var/d
    root=isqrt(z.numerator*S*S//z.denominator)
    lo,hi=logcosh(u)
    center=(1+d*r)*u-mean-d*F(row['reward'])
    lower=center+d*l*lo+b*d*(F(root,S)-1)
    upper=center+d*l*hi+b*d*(F(root+1,S)-1)
    need(lower<=upper)
    return lower,upper

def one(model,records):
    d,r,l,b,m,cap=map(F,model['parameters'])
    need(0<m<=4 and 0<=cap and r>l>=0 and b>=0 and b*m<=1 and d>0)
    need(r*m-l*logcosh(m)[1]>=cap)
    low=1+d*(r-l);high=1+d*r
    contraction=1/low
    base,flip,zero=records
    need([x['case']for x in records]==[0,1,2]and all(x['model_id']==model['id']for x in records))
    x=list(map(F,base['values']));a=base['policy']
    need(len(x)==len(a)==len(model['rewards'])==len(model['counts'])==4)
    need(all(F(float(t))==t and -m<=t<=0 for t in x))
    need(x==list(map(F,flip['values']))and list(map(F,zero['values']))==[0]*4)
    need(zero['policy']==a and flip['policy']==[1-i for i in a])
    gaps=[];absolute=[]
    for i,(laws,rewards,u,pick)in enumerate(zip(model['counts'],model['rewards'],x,a)):
        need(len(laws)==len(rewards)==2 and pick in (0,1))
        both=[residual(dict(parameters=model['parameters'],counts=counts,values=x,reward=reward),u)
              for counts,reward in zip(laws,rewards)]
        # H(x_i) is common. Optimal backup uses min_j F_j(x_i).
        left=min(z[0]for z in both);right=min(z[1]for z in both)
        absolute.append(max(abs(left),abs(right))/low)
        gaps.append(both[1-pick][0]-both[pick][1])
    error=max(absolute)/(1-contraction)
    margins=[v-2*error for v in gaps]
    scale=10**18
    return dict(model=model['id'],profile=model['profile_id'],policy=a,
            error_up_1e18=up(error.numerator*scale,error.denominator),
            rhs_gap_down_1e18=[int(t*scale//1)for t in margins],
            strict_states=sum(v>0 for v in margins),strict_all=min(margins)>0,
            flipped_loss_lower_1e18=int(max(margins)/high*scale//1))
def main():
    import base64,zlib
    p=Path(__file__).resolve().parent
    raw=(p/'models531.json').read_bytes()
    need(hashlib.sha256(raw).hexdigest()=='2fd6a1f7c3a524fbaecc0e1d388de10cb0c774692da97a33f22433293467cd0e')
    data=json.loads(raw)
    anchors=json.loads(zlib.decompress(base64.b64decode((p/'anchors531.b64').read_bytes().strip(),validate=True)))
    need(len(data)==18 and [x['id']for x in data]==list(range(18))and len(anchors)==54)
    columns=json.loads((p/'returns531.json').read_bytes())
    need(len(columns)==54)
    for record,(identity,case,values,policy) in zip(anchors,columns,strict=True):
        need((record['model_id'],record['case'],record['policy'])==(identity,case,policy))
        need(list(map(F,record['values']))==[F(float(x))for x in values])
    results=[one(m,sorted([v for v in anchors if v['model_id']==m['id']],key=lambda x:x['case']))for m in data]
    return dict(units='1e-18',models=results,strict_models=sum(k['strict_all']for k in results),
        strict_states=sum(k['strict_states']for k in results),
        worst_error_upper=max(k['error_up_1e18']for k in results),
        smallest_action_gap_lower=min(min(k['rhs_gap_down_1e18'])for k in results),
        smallest_flipped_loss_lower=min(k['flipped_loss_lower_1e18']for k in results))
if __name__=='__main__':print(json.dumps(main(),indent=2,sort_keys=True))
