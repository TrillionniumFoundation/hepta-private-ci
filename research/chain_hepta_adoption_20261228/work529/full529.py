"""Pointwise real-equation error certificates for one fixed F64 corpus, via outward integer bounds."""
from fractions import Fraction as F
import hashlib,json,sys
from math import isqrt
from pathlib import Path

S=1<<192
HASHES={'INPUTS.json':'6e256d7df0c7bae0244971ee6c023dbcd82a19c2b6a443b63b03c7798aa657e0',
        'RUST_OUTPUT.tsv':'cc520113cdf4185a638e0f7f01111ad781a11c80e85ffc0e168c6aea5b46adca',
        'QUALIFICATION.json':'e607577e73d4dd4b6234fd8997e26a181134124cb719e10df649c1e1373da776',
        'RANGE_QUALIFICATION.json':'743e09bbd5a05ca3fdf8eec608d8269eb12368c6c933a711fd53ec2b47880aa8'}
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

def interval(row,u):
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
    amplitude=max(abs(lower),abs(upper))
    return mean,var,amplitude,amplitude/(1+d*(r-l)),upper-lower
def certify(directory):
    def read(k):
        raw=(directory/k).read_bytes()
        need(hashlib.sha256(raw).hexdigest()==HASHES[k])
        return raw
    i=json.loads(read('INPUTS.json'));q=json.loads(read('QUALIFICATION.json'));r=json.loads(read('RANGE_QUALIFICATION.json'))
    rows=read('RUST_OUTPUT.tsv').decode('ascii').splitlines()
    need(len(rows)==len(i['queries'])==832 and i['queries'][:256]==i['cases'])
    need(q['passed']and r['passed']and r['scalar_result_sha256']==HASHES['QUALIFICATION.json'])
    need(len(q['base_results'])==256 and len(q['derivative_results'])==len(i['checks'])==192)
    names=['mean','variance','residual','root','interval_width']
    high={n:(F(0),-1)for n in names};counts={};values=[];steps=[]
    for k,(line,row)in enumerate(zip(rows,i['queries'])):
        parts=line.split()
        need(len(parts)==8 and int(parts[0])==k and 0<int(parts[6])<=128)
        u,a,v=map(lambda x:F(float(x)),parts[1:4])
        values.append(u);steps.append(int(parts[6]))
        mean,var,amp,err,width=interval(row,u)
        if k<256:
            entry=q['base_results'][k]
            need(entry['base_id']==k and F(entry['rust_value'])==u)
        group=str(row['profile_id'])
        counts[group]=counts.get(group,0)+1
        for name,n in zip(names,(abs(a-mean),abs(v-var),amp,err,width)):
            if n>high[name][0]:high[name]=(n,k)
    seen=set()
    for a,b in zip(i['checks'],q['derivative_results']):
        need(all(a[k]==b[k]for k in ('base_id','query_ids','atom','uplift','epsilon')))
        indices=a['query_ids']
        need(len(indices)==3 and not seen.intersection(indices))
        seen.update(indices)
    need(seen==set(range(256,832)))
    ceilings={key:dict(row=idx,ceil_times_1e30=up(n.numerator*10**30,n.denominator))for key,(n,idx)in high.items()}
    return dict(bound_units='1e-30',maxima=ceilings,profiles=counts,all_rows=len(values),scale_bits=192,steps=[min(steps),max(steps)],
        below_1e_12=high['root'][0]<F(1,10**12),inputs=HASHES,scope='fixed modeled F64 inputs and retained Rust outputs only')
if __name__=='__main__':print(json.dumps(certify(Path(sys.argv[1])),sort_keys=True,indent=2))
