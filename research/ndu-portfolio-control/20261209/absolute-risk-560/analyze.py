"""Invert ten registered exponential bounds for absolute conditional risk."""
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,sys,time
def read(p):return json.loads(p.read_bytes())
def dec(v):
    if isinstance(v,F):return D(v.numerator)/D(v.denominator)
    return D.from_float(v) if isinstance(v,float) else D(v)
def analyze(study):
    plan=read(study/'PLAN.json');low=D('-.5000000001');high=D('2.0000000001');width=high-low
    seen={};count=0;raw_count=[0,0,0]
    for s in range(4):
        folder=study/f'shard-{s}';end=read(folder/'RESULT.json');n0=0
        for i,n,archive in end['groups']:
            r=read(folder/f'group-{i:03d}.json')
            assert i not in seen and i==r['index'] and n==r['n']==len(r['scores']) and r['archive']==archive
            w=F(*map(int,r['prior']));assert n==-(-plan['allocation_base']*w//1)
            assert [x[0] for x in r['scores']]==list(range(n))
            seen[i]=r;n0+=n
            for j,key in enumerate(('members','raw_bytes','bytes')):raw_count[j]+=archive[key]
        assert n0==end['clusters'] and end['neural_paths']==2*n0 and end['media']==8*n0
        count+=n0
    assert set(seen)==set(range(560)) and sum(F(*map(int,r['prior'])) for r in seen.values())==1
    weights={i:dec(F(*map(int,r['prior']))/r['n']) for i,r in seen.items()}
    cmax=max(weights.values())*width
    center_sum=D(0);raw_sum=D(0);spent=F();terms=[]
    for i,r in sorted(seen.items()):
        alpha=weights[i];cen=min(high,max(low,dec(r['center'])))
        samples=[dec(x[1]) for x in r['scores']]
        assert min(samples)>=low and max(samples)<=high
        center_sum+=alpha*sum(samples);raw_sum+=alpha*sum(dec(x[2]) for x in r['scores'])
        ss=sum(((x-cen)/width)**2 for x in samples)
        spent+=F(*map(int,r['prior']))*(65,140,155)[r['option']//3]
        terms.append((alpha*width,ss))
    out=[]
    for f in plan['lambda_fractions']:
        lam=D(str(f))/cmax;v=D(0)
        for c,ss in terms:
            a=lam*c;assert 0<a<1
            v+=(-(1-a).ln()-a)*ss
        h=((D(10)/D('.05')).ln()+v)/lam
        out.append({'fraction':str(f),'lambda':str(lam),'variance_penalty':str(v),'radius':str(h)})
    radius=min(D(v['radius']) for v in out);eps=D('1e-9')
    return {'groups':560,'clusters':count,'paths':2*count,'physical_media':8*count,'raw_member_count':raw_count[0],
       'raw_bytes':raw_count[1],'compressed_bytes':raw_count[2],'risk_RB':str(center_sum),'risk_sampled':str(raw_sum),'exact_average_cost':str(spent),
       'joint_95_absolute_risk':[str(center_sum-radius-eps),str(center_sum+radius+eps)],'witnesses':out,'rounding_guard':str(eps)}
if __name__=='__main__':
    p=Path(sys.argv[1]);out=Path(sys.argv[2])
    with localcontext() as ctx:
        ctx.prec=80
        with out.open('x') as f:json.dump(analyze(p),f,indent=2);f.write('\n')
