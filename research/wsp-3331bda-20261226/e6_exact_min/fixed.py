"""Executable finite comparison contract. The score grid and checks use integers."""
from source import *
from proof_read import altered,PARENT,M,base_data,prediction,verify
from moving import decode


def finite_scores(bounds,bits):
    assert bits in (17,18,24,36)
    scale=1<<bits
    q=[]
    for lo,hi in bounds:
        v=round((lo+hi)*scale/2)
        if not (v-1<=lo*scale<=hi*scale<=v+1):
            raise ArithmeticError('refine interval before decoding')
        q.append(v)
    return q


def score_table(key,x):
    p,t,states=base_data(key)
    dest,moves,cost=altered(x)
    assert cost<=RAD**2
    h=array(dest[196:].reshape(48,86))
    w=array(dest[:196].reshape(4,49))
    result=[]
    for row,pre,mask,a,state in states:
        # Re-evaluate every hidden dot product, without incremental deltas.
        z=[sum(v*u for v,u in zip(line,row,strict=True))for line in h]
        result.append((prediction(z,w),mask,a))
    return result


def contract(table,bits):
    threshold=1<<(bits-15)
    gaps=[]
    actions=[]
    for bounds,valid,expected in table:
        q=finite_scores(bounds,bits)
        gap=q[expected]-max(q[i]for i,v in enumerate(valid) if v and i!=expected)
        gaps.append(gap)
        actions.append(max((i for i,v in enumerate(valid)if v),key=q.__getitem__))
    return dict(scale_bits=bits,required=threshold,minimum=min(gaps),passed=min(gaps)>=threshold,
                bad_order=[j for j,g in enumerate(gaps)if g<=0],
                bad_margin=[j for j,g in enumerate(gaps)if g<threshold],actions=tag(actions))


def read_records(key):
    plans=[]
    for file,name in [('upper.json','few_hidden'),('moving.json','few_total')]:
        doc=json.loads((HERE/file).read_bytes())
        assert all(digest(HERE/k)==v for k,v in doc['source'].items())
        row=doc['results'][key]
        x=decode(row['patch'])
        info=row['adapted_fp16' if name=='few_hidden' else 'repaired']
        assert info==verify(key,x) and info['accepted']
        plans.append((name,x))
    return plans


def main():
    report={}
    for key in ('627','10'):
        report[key]={}
        for name,x in read_records(key):
            table=score_table(key,x)
            rows=[contract(table,b)for b in (17,18,24,36)]
            assert rows[-1]['passed']
            report[key][name]=rows
    return dict(results=report,source={f:digest(HERE/f)for f in (
                    'source.py','proof_read.py','upper.json','moving.json','fixed.py')})


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True))
