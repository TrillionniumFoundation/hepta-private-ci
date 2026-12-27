"""Exact intersection of the four protected sets in a common scalar shift."""
from robust import *
from paired import evaluate,summary
from itertools import product
from summary import load
import struct


def odd(x):return bool(struct.unpack('>Q',struct.pack('>d',x))[0]&1)


def pullback(bias,part):
    endpoints=[]
    for attr,step in [('lo_exact',-1),('hi_exact',1)]:
        t=F(bias)+F(part[attr])
        x=float(t)
        assert F(x)==t
        other=math.nextafter(x,-math.inf if step<0 else math.inf)
        cut=(t+F(other))/2-F(bias)
        k=(ceil_word if step<0 else floor_word)(cut,odd(x))
        assert (bias+number(k)-x)*step<=0
        assert (bias+number(k+step)-x)*step>0
        endpoints.append(max(k,bitkey(-1.))if step<0 else min(k,bitkey(1.)))
    return tuple(endpoints)


def verify(f,w,src,delta,ref,report):
    raw=pack(src)
    b=head(src)[0,48].item()
    target=b+number(delta)
    assert abs(F(target)-F(b))<=1
    payload=bytearray(raw)
    try:
        payload[:]=pack(replace_bias(src,target))
        data=evaluate(f,w,json.loads(payload))
        _,d=summary(f,ref,data)
        assert all(d[k]==0 for k in ('local_worse','mean_worse','risk_worse','calls_worse'))
        assert d['J']==report['J'] and d['world_changes']==report['flags']['worlds']
        for key,value in f.edits.items():
            world,tag,j=key.split(':')
            t=int(world),int(j)
            if ref[1].get(t)==value:assert data[1].get(t)==value
    finally:
        payload[:]=raw
        assert bytes(payload)==pack(src)==raw


def run():
    f,w=open_train()
    files=models(f)
    options={}
    for k,m in files.items():
        r=load('choices',k)['best']
        origin=r['commits']
        protected=r['anchored_components']
        assert origin['feasible']==1 and F(origin['lo_exact'])<=0<=F(origin['hi_exact'])
        assert origin['J']==0 and origin['index']!=protected['index']
        assert protected['feasible']==(3 if k=='E6'else 2)
        b=head(m)[0,48].item()
        options[k]=[(pullback(b,p),p)for p in (origin,protected)]
    # The Q46 union lies wholly within unchanged E6. E6's third
    # component-protected interval therefore cannot meet this intersection.
    p,q=options['E6'][0][0]
    assert all(p<=a<=b<=q for (a,b),row in options['Q46'])
    options['E6']=options['E6'][:1]
    refs={k:evaluate(f,w,m)for k,m in files.items()}
    output=[];calls=0
    for selected in product(*(options[k]for k in files)):
        low=max(pair[0]for pair,row in selected)
        high=min(pair[1]for pair,row in selected)
        if low>high:continue
        first=at(low-1);last=at(high+1)
        centre=min(high,max(low,bitkey(float((first+last)/2))))
        r=min(at(centre)-first,last-at(centre))
        assert r>0
        scores={}
        tests={low,high,centre}
        for n in range(61):
            z=1<<n
            a=math.ceil(at(low)*z);b=math.floor(at(high)*z)
            if a<=b:
                delta=bitkey(float(F(a,z)))
                assert low<=delta<=high
                tests.add(delta)
                break
        for k,(inter,record)in zip(files,selected,strict=True):
            scores[k]=record['J']
            for d in tests:
                verify(f,w,files[k],d,refs[k],record)
                calls+=1
        output.append(dict(lo_exact=str(at(low)),hi_exact=str(at(high)),lo=number(low),
                     hi=number(high),centre=number(centre),same_policy_supremum=float(r),
                     shift_grid_bits=n,on_grid=number(delta),gains=scores))
    out=dict(cells=output,reloads=calls,all_positive=any(min(d['gains'].values())>0 for d in output))
    print('shared',out,flush=True)
    save_local('shared.json',out)


if __name__=='__main__':run()
