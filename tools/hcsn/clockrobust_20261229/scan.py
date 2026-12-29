"""Exhaust the physical support. No index, no response rounding, no dictionary in inference."""
import argparse
import json
from pathlib import Path
import resource
import tempfile
from time import perf_counter as now
import numpy as np

from ..multihop_20261229.facts import PINS,encode,decode,check,codes,D,L,START,USED,PAGES
from ..multihop_20261229.native import Writer
from ..multihop_20261229.physical import destination
from ..standalone_20261228.hcsn import normalize,renewal
from .common import Graph,F,digest,outcomes,columns,MODES,LAYOUTS


def sparse(graph,q):
    t=now()
    h=encode(q)[:,0].copy()
    for i in range(L):
        g,p=divmod(i,PAGES)
        n=graph.sizes[p]
        order=np.r_[np.arange(n),np.arange(D-graph.refs,D)]
        cols=columns(g)
        live=graph.tensor(i,'drive.weight')[:,:USED]
        w=np.ascontiguousarray(live[np.ix_(order,cols)])
        b=graph.tensor(i,'drive.bias')[order]
        time=graph.tensor(i,'time.bias')[order]
        read=graph.tensor(i,'out.weight')
        out=np.ascontiguousarray(read[destination(g)][:,order])
        check(not np.any(graph.tensor(i,'gate.bias')) and
              not np.any(graph.tensor(i,'gate.weight')[:,:USED]) and
              not np.any(graph.tensor(i,'time.weight')[:,:USED]) and
              not np.any(graph.tensor(i,'out.bias')) and
              np.count_nonzero(read)==np.count_nonzero(out) and
              np.count_nonzero(live)==np.count_nonzero(w)==n*48,'invalid sparse support')
        for k in range(0,len(q),256):
            section=h[k:k+256]
            z=normalize(section)[:,cols]
            drive=z@w.T+b
            v,_=renewal(drive[:,None],time[None,None])
            section[:,destination(g)]+=L**-.5*((v[:,0]*.5)@out.T)
    check(np.isfinite(h).all(),'nonfinite residual')
    return h[:,:USED],now()-t


def observer(graph,q):
    h,heads,state=graph.m.forward(np.zeros((len(q),1,32),F),address=encode(q))
    check(len(graph.m.used)==208 and np.isfinite(h).all() and not np.any(h[:,:,USED:]),'dense')
    return h[:,0,:USED]


def compare(h,dense,q):
    a=decode(h[:,None],q)
    b=decode(dense[:,None],q)
    return dict(n=len(q),different_paths=sum(u!=v for u,v in zip(a,b,strict=True)),
                hidden_linf=float(abs(h-dense).max()),dense_sha256=digest(b),tensors=208)


def target(paths):
    labels=np.zeros((len(paths),4),dtype='<u8')
    for i,chain in enumerate(paths):
        labels[i,:len(chain)]=chain
    ideal=codes(labels.ravel(),32).reshape(len(paths),4,32)
    ideal[labels==0]=0
    return ideal


def paired(paths,original,reference):
    recover=sum(a==r and b!=r for a,b,r in zip(paths,original,reference,strict=True))
    regress=sum(a!=r and b==r for a,b,r in zip(paths,original,reference,strict=True))
    return dict(recovered=recover,regressed=regress)


def test_case(graph,layout,mode,original,expected,cache):
    graph.set_clock(mode)
    q=graph.q
    h,t=sparse(graph,q)
    paths=decode(h[:,None],q)
    readout=h[:,START+32:].reshape(len(q),4,32)
    delta=abs(readout-expected)
    rows=delta.max(axis=(1,2))
    ids=np.linspace(0,len(q)-1,48,dtype=int)
    observed=observer(graph,graph.samples)
    sample=compare(h[ids],observed,graph.samples)
    report=dict(mode=mode,outcome=outcomes(paths,graph.reference),seconds=t,path_sha256=digest(paths),
                max_bit_error=float(delta.max()),mean_case_linf=float(rows.mean()),
                p99_case_linf=float(np.quantile(rows,.99)),above_bit_tolerance=int((rows>.03).sum()),
                sample=sample)
    if layout=='plain':
        original[mode]=paths
    report['versus_plain']=paired(paths,original[mode],graph.reference)
    if mode=='plus10' and layout in ('plain','shared'):
        prefix=cache/f'dense-{graph.key}-{layout}'
        info=json.loads(Path(str(prefix)+'.json').read_bytes())
        check(graph.m.digest()==info['shifted_sha256'],'different physical model')
        with np.load(str(prefix)+'.npz',allow_pickle=False) as d:
            report['full']=compare(h,d['h'],q)
        check(report['full']['dense_sha256']==info['output_sha256'],'output SHA')
    return report


def run(kit,src,cache,key):
    with tempfile.TemporaryDirectory() as work:
        graph=Graph(kit,src,key,Writer(work))
        expected=target(graph.reference)
        results={}
        original={}
        for name in LAYOUTS:
            meta=graph.set_layout(name)
            tests={m:test_case(graph,name,m,original,expected,cache) for m in MODES}
            results[name]=dict(install=meta,cases=tests)
            print(key,name,{m:r['outcome']['exact'] for m,r in tests.items()},flush=True)
        graph.set_layout('plain')
        check(graph.m.digest()==results['plain']['install']['model_sha256'],'restoration')
        return dict(world=key,parent=graph.m.parent,queries=len(graph.q),tensors=len(graph.m.tensors),
                    keys_per_page=graph.sizes,parameters=graph.layout['scalars'],hia=graph.writer,
                    dictionary_sha256=digest(graph.reference),layouts=results,
                    numpy=np.__version__,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    threads=1,physical_restoration=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('kit','src','cache','result'):
        parser.add_argument(name,type=Path)
    parser.add_argument('key',choices=PINS)
    a=parser.parse_args()
    data=run(a.kit,a.src,a.cache,a.key)
    a.result.write_text(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n')
