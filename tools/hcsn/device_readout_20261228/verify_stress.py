"""Replay all scores and recompute the single- and two-lane metrics."""
import argparse
import base64
import json
from pathlib import Path
import zlib
import numpy as np
from .device import proposals
from .emit import SIZES,dig
from .interval import certified
from .margin import TOL,OFFSETS,summarize,cases
from .tie import paired_inputs


def require(condition):
    if not condition:
        raise ValueError('inconsistent stress record')


def unpack(text,shape):
    raw=zlib.decompress(base64.b64decode(text,validate=True))
    a=np.frombuffer(raw,'<f4').reshape(shape)
    require(np.isfinite(a).all())
    return a


def summarize_single(root,size,reference):
    result=[]
    for mode in ('','refined_'):
        row=json.loads((root/f'margins_{mode}{size}.json').read_bytes())
        require(row['size']==size and row['facts']==json.loads((root/(size+'.json')).read_bytes())['facts'])
        values=unpack(row['raw'],(156,7))
        summary=summarize(values)
        require(summary==row['summary'])
        if mode:
            require(row['reference']==reference['digest']==dig(values[:,:5]))
            require(np.array_equal(values[:,:5],np.array(reference['rows'],'<f4')))
            require(reference['inputs']==row['input_digest']==dig(cases(
                values[:,0].astype(int),values[:,1],values[:,2])))
        summary['min_abs_act']=float(np.min(abs(values[:,3])))
        summary['max_gap_verify']=float(np.max(abs(values[:,4].astype(float)-values[:,6])))
        result.append(summary)
    return result


def decide(a,v,legal):
    return proposals(dict(ACT=a,VERIFY=v),legal),certified(a,v,legal)


def summarize_tie(root,size):
    cpu,gpu=[json.loads((root/f'tie_{device}_{size}.json').read_bytes()) for device in ('cpu','gpu')]
    fees=np.array(cpu['fees'],'<f4')
    require(np.array_equal(fees.reshape(18,13),np.clip(fees[::13,None]+OFFSETS,0.,1.)))
    x,i,j,legal=paired_inputs(fees)
    raw=[]
    choices=[]
    resolved=[]
    r=np.arange(len(i))
    for source in (cpu,gpu):
        require(size==source['size'] and dig(x)==source['inputs'])
        data=unpack(source['raw'],(234,4))
        require(dig(data)==source['sha256'])
        raw.append(data.astype(float))
        a=np.zeros_like(legal,float)
        v=np.zeros_like(a)
        a[r,i],a[r,j],v[r,i],v[r,j]=data.T
        p,q=decide(a,v,legal)
        require(np.all((q<0)|(p==q)))
        choices.append(p)
        resolved.append(q)
    flips=choices[0]!=choices[1]
    gap=abs(raw[0]-raw[1]).max(axis=-1)
    da,db=[x<0 for x in resolved]
    require(not (flips&(~da|~db)&(gap<=TOL)).any())
    ordinary=unpack(cpu['normal'],(8,16,12))
    p,q=decide(*np.split(ordinary,3,axis=-1))
    require(np.all((q<0)|(q==p)))
    require(cpu['normal_count']==p.size and cpu['normal_defer']==int((q<0).sum()))
    return dict(total=len(i),flips=int(flips.sum()),indices=r[flips].tolist(),
                cpu_defer=int(da.sum()),gpu_defer=int(db.sum()),any_defer=int((da|db).sum()),
                cpu_unflagged=int((flips&~da).sum()),gpu_unflagged=int((flips&~db).sum()),
                max_error=float(gap.max()),over=int((gap>TOL).sum()),
                min_abs_act=float(np.min(np.abs(raw[0][:,:2]))),
                min_rival_gap=float(np.min(np.abs(raw[0][:,0]-raw[0][:,1]))),
                positive_both=int((raw[0]>0).all(axis=1).sum()),
                normal_count=p.size,normal_defer=int((q<0).sum()))


def verify(root,sizes):
    inputs={r['size']:r for r in map(json.loads,(root/'margin_local.jsonl').read_text().splitlines())}
    labels={r['size']:r for r in map(json.loads,(root/'refine_local.jsonl').read_text().splitlines())}
    report={}
    for size in sizes:
        ref=labels[size]
        require(ref['source']==inputs[size]['digest']==dig(np.array(inputs[size]['data'],'<f4')))
        first,near=summarize_single(root,size,ref)
        report[size]=dict(initial=first,refined=near,tie=summarize_tie(root,size))
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('sizes',nargs='*')
    args=p.parse_args()
    print(json.dumps(verify(args.root,args.sizes or SIZES),allow_nan=False,indent=2))
