"""Finite risks with measured ordered-event shifts. Only TRAIN data are used."""
from pathlib import Path
import sys,itertools,json
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from openpi_forward import load
from openpi_edit import TOP
from openpi_dev import train,core
from openpi_model import run
def ck(x):
    if not x:raise ValueError('certificate')
def score(x):
    h,d=x
    return F(2*h,d)if d else None
def plus(x,y):
    return tuple(a+b for a,b in zip(x,y))
def diff(r,s):
    return s[0]*r[1]-r[0]*s[1]
def cross(r,s,x,y):
    return s[0]*x[1]+y[0]*r[1]-r[0]*y[1]-x[0]*s[1]
def sum_rows(rows):
    return tuple(map(sum,zip(*rows)))
def summarize(data,p,q):
    x=[r[p]for _,r in data];y=[r[q]for _,r in data]
    a=sum_rows(x);b=sum_rows(y)
    before=[];after=[]
    for t in TOP:
        before.append(sum_rows(u for (s,_),u in zip(data,x)if s==t))
        after.append(sum_rows(u for (s,_),u in zip(data,y)if s==t))
    coeff=[[0]*3 for _ in TOP]
    for i,(u,v)in enumerate(zip(before,after)):
        coeff[i][i]=diff(u,v)
        for j in range(i):
            coeff[j][i]=cross(u,v,before[j],after[j])
    ck(all(v>=0 for row in coeff for v in row))
    ck(sum(map(sum,coeff))==diff(a,b))
    won=lost=equal=0;small=None
    for i,(u,v)in enumerate(zip(x,y)):
        d=diff(u,v)
        won+=d>0;lost+=d<0;equal+=d==0
        # Add k copies of ONE world to the empirical frequency vector.
        # D(k)=c0+c1*k+c2*k^2. Solve exactly with monotone interval bracketing.
        h=diff(a,b);l=cross(a,b,u,v)
        def poly(k):return h+k*(l+k*d)
        if d<0 or (d==0 and l<0):
            cap=1
            while poly(cap)>=0:cap*=2
        elif d>0 and l<0:
            center=-l//(2*d)
            cap=min((center,center+1),key=poly)
            if poly(cap)>=0:continue
        else:continue
        lo=0
        while cap-lo>1:
            z=(lo+cap)//2
            if poly(z)<0:cap=z
            else:lo=z
        ck(poly(lo)>=0 and poly(cap)<0)
        r=plus(a,[cap*z for z in u]);s=plus(b,[cap*z for z in v])
        ck(diff(r,s)==poly(cap))
        if small is None or small['extra']>cap:
            small=dict(extra=cap,index=i,topic=data[i][0],base=a,candidate=b,row=[u,v],delta=[h,l,d],
                 new_before=str(score(r)),new_after=str(score(s)),
                 TV=str(F(cap*(len(x)-1),len(x)*(cap+len(x)))))
    # Bound the effect of *any* change of mass on these same complete worlds.
    # Use the tighter dual-norm span of the actual residual.
    rates=[];modulus=[];drop=[]
    for total,values in ((a,x),(b,y)):
        s=score(total);rates.append(str(s))
        h=[2*r-s*d for r,d in values]
        ck(sum(h)==0)
        modulus.append((max(h)-min(h))*len(h)/total[1])
        d=[v[1]for v in values]
        drop.append(F((max(d)-min(d))*len(d),total[1]))
    margin=score(b)-score(a)
    rho=margin/(sum(modulus)+margin*max(drop))
    ck(max(drop)*rho<1 and rho*sum(modulus)/(1-max(drop)*rho)==margin)
    if small:ck(rho<=F(small['TV']))
    return dict(ports=[p,q],base=a,after=b,F1=rates,margin=str(margin),
          upper_triangle=coeff,strict_topics=[TOP[i]for i in range(3)if coeff[i][i]>0],
          local=[won,lost,equal],minimum_repeat=small,modulus=list(map(str,modulus)),denominator_sensitivity=list(map(str,drop)),
          sufficient_tv_open=str(rho),sufficient_tv_decimal=float(rho))
def illustration():
    cases=[]
    for d in (2,12,26):
        eps=F(1,2**d)
        # Z=0,1 both initially fair. O=1 is rare. Its posterior is reversed.
        p=[F(1,2),0,F(1,2)-eps,eps]
        q=[F(1,2)-eps,eps,F(1,2),0]
        def value(v,pi):
            return sum(z for i,z in enumerate(v)if pi[i%2]==i//2)
        paths=list(itertools.product((0,1),repeat=2))
        val=[value(p,pi)for pi in paths];compare=[value(q,pi)for pi in paths]
        e=max(abs(u-v)for u,v in zip(val,compare))
        regret=max(val)-val[compare.index(max(compare))]
        ck(regret<=2*e)
        cases.append(dict(mass=str(eps),conditional_tv='1',joint_tv=str(sum(abs(a-b)for a,b in zip(p,q))/2),
              uniform_error=str(e),regret=str(regret)))
    return cases
def derive(root):
    records=[]
    banks=load()
    for topic,p in train(root):
        names=p['participants'];z={}
        for arm in ('initial','first','edited'):
            out,_=run(p['sentence_texts'],banks[arm])
            hit=0;den=0
            for events,labels in zip(out['events'],p['locations'],strict=True):
                den+=len(events)+len(labels)
                for i,y in events:
                    hit+=core(y) in {core(t)for _,t in labels.get(names[i],())}
            z[arm]=(hit,den)
        records.append((topic,z))
    return dict(n=len(records),axes=TOP,cases=illustration(),gates=[summarize(records,*pair)for pair in
        [('initial','first'),('first','edited'),('initial','edited')]])
if __name__=='__main__':print(json.dumps(derive(Path(sys.argv[1])),sort_keys=True,indent=1))
