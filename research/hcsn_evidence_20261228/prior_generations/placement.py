"""Compute payload-only lower bounds and construct numerical packing witnesses.

No real owners are assigned. No model, V1 artifact, authorization or signature is created.
"""
from argparse import ArgumentParser
import ast
from collections import Counter
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
CAP=64*1024**2
SIZES={
    '0.1B':'bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae',
    '0.5B':'d28185f4e1324b7e029e47f9ee3a74fb46e6d79cef5dcabaf76d126deca7d527',
    '1B':'e80302402571870144f07a384b2a02f950200b323f6460ea71a036df788505f9',
}


def need(ok,label):
    if not ok:raise ValueError(label)


def ceil(a,b):
    return (a+b-1)//b


def possible(items,bytes_per_scalar):
    """A feasible packing matching the lower bound proves the minimum in these instances."""
    sizes=[k*bytes_per_scalar for k in items]
    if max(sizes)>CAP:
        return {'indivisible_exceeds_cap':True}
    # Items larger than CAP/(j+1) cannot share a payload with more than j such items.
    lower=max([ceil(sum(sizes),CAP)]+[ceil(sum(v*(j+1)>CAP for v in sizes),j) for j in range(1,65)])
    bins=[]
    assignment=[-1]*len(sizes)
    for i in sorted(range(len(sizes)),key=lambda k:-sizes[k]):
        v=sizes[i]
        target=next((n for n,current in enumerate(bins) if current+v<=CAP),len(bins))
        if target==len(bins):bins.append(0)
        bins[target]+=v
        assignment[i]=target
    need(len(bins)==lower,'packing gap')
    need(all(0<v<=CAP for v in bins) and sum(bins)==sum(sizes),'capacity')
    for n,v in enumerate(bins):
        need(sum(sizes[i] for i,k in enumerate(assignment) if k==n)==v,'coverage')
    return dict(minimum=lower,hypothetical_bins_by_input_index=assignment,
                peak_payload_bytes=max(bins),total_unused_bytes=CAP*lower-sum(bins))


def read_chunks(directory,t,seen):
    digest=sha256()
    count=length=0
    for c in t['chunks']:
        name=c['file']
        need(re.fullmatch(r'chunk_[0-9]{8}\.npy',name) and name not in seen,'name')
        seen.add(name)
        path=directory/name
        need(not path.is_symlink() and path.stat().st_size==c['file_bytes']<=8*1024**2,'file extent')
        raw=path.read_bytes()
        need(raw[:8]==b'\x93NUMPY\x01\x00' and sha256(raw).hexdigest()==c['sha256'],'chunk identity')
        start=10+int.from_bytes(raw[8:10],'little')
        meta=ast.literal_eval(raw[10:start].decode('ascii'))
        need(meta==dict(descr='<f4',fortran_order=False,shape=(c['count'],)),'dtype')
        need(c['count']*4==len(raw)-start and c['offset']==count,'offset')
        digest.update(memoryview(raw)[start:])
        length+=len(raw)
        count+=c['count']
    need(count==t['numel'] and digest.hexdigest()==t['payload_sha256'],'tensor identity')
    return length


def inspect(directory,name):
    raw=(directory/'manifest.json').read_bytes()
    need(sha256(raw).hexdigest()==SIZES[name],'manifest')
    source=json.loads(raw)
    counts=source['counts']
    fields=source['tensors']
    by_owner=Counter()
    by_tensor=[]
    files=set()
    size=0
    for t in fields:
        need(t['dtype']=='<f4' and t['category']=='parameter' and prod(t['shape'])==t['numel'],'tensor')
        size+=read_chunks(directory,t,files)
        by_owner[t['owner']]+=t['numel']
        by_tensor.append(t['numel'])
    need(sorted(by_owner)==list(range(len(by_owner))),'logical owner indices')
    need(size==counts['physical_bytes'] and len(files)==counts['chunks'],'total bytes')
    need(sum(by_tensor)==counts['parameter_scalars']==counts['materialized_scalars'],'total scalars')
    n=sum(by_tensor)
    report=dict(manifest=SIZES[name],parameters=n,tensors=len(fields),logical_groups=len(by_owner),
                chunks=len(files),physical_bytes=size,payload_f32=n*4,header_bytes=size-n*4)
    for width in [4,8]:
        key='f32' if width==4 else 'f64_hypothetical'
        report[key]=dict(allow_scalar_splits=ceil(n*width,CAP),
                         whole_tensor=possible(by_tensor,width),
                         whole_logical_group=possible([by_owner[i] for i in sorted(by_owner)],width))
    return report


def measure(models):
    return {s:inspect(models/s,s) for s in SIZES}


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('models',type=Path)
    a=p.parse_args()
    results=measure(a.models)
    need(json.loads((HERE/'placement.json').read_bytes())==results,'placement')
    print('Matched physical payloads and exact numerical packing bounds')
