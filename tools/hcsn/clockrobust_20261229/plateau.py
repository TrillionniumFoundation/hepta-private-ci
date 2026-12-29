"""A separate fixed +24 clock design. No calibration against observed data or drift."""
import argparse
import json
from pathlib import Path
import tempfile
from time import perf_counter as now
import numpy as np

from ..multihop_20261229.facts import PINS,encode,decode,check,D,L,START,USED,PAGES
from ..multihop_20261229.native import Writer
from ..multihop_20261229.physical import destination,CLOCK
from ..standalone_20261228.hcsn import normalize,renewal
from .common import Graph,F,digest,outcomes,columns,MODES
from .dense import forward
from .scan import target,compare,paired

SAT=np.float32(24)
EXTRA=('global_low','global_high','wide','outside')


def calibration():
    drive=np.array([[[-24,24]]],F)
    output,_=renewal(drive,np.full_like(drive,SAT))
    low,high=map(float,output[0,0])
    gain=np.float32(2*np.sqrt(float(L))/(high-low))
    return dict(clock=float(SAT),miss=low,match=high,gain=float(gain))


class Fixed(Graph):
    def __init__(self,kit,source,key,writer):
        super().__init__(kit,source,key,writer)
        self.constants=calibration()
        self.wide=np.random.default_rng(290732).uniform(-4.,4.,(L,D)).astype(F)
        for j in range(L):
            g,p=divmod(j,PAGES)
            w=self.tensor(j,'out.weight')[destination(g),:self.sizes[p]]
            check(np.all(w!=0),'expected native signs')
            w[:]=np.sign(w)*np.float32(self.constants['gain'])

    def set_clock(self,mode):
        if mode in MODES:
            super().set_clock(mode)
        for j in range(L):
            b=self.tensor(j,'time.bias')
            if mode=='fp16':
                b.fill(np.float32(np.float16(SAT)))
            elif mode in MODES:
                b[:]=SAT+(b-CLOCK)
            elif mode=='wide':
                b[:]=SAT+self.wide[j]
            else:
                b.fill({'global_low':20,'global_high':28,'outside':4}[mode])

    def lag(self,mode):
        self.set_clock(mode)
        clock=np.stack([self.tensor(j,'time.bias') for j in range(L)])
        lag=.05+.95/(1+np.exp(-clock))
        check(lag.dtype==np.float32,'time precision')
        return dict(min_clock=float(clock.min()),max_clock=float(clock.max()),
                    min_step=float(lag.min()),max_step=float(lag.max()),
                    steps_equal_one=int(np.count_nonzero(lag==1)),fields=int(lag.size))


def readout(h,graph,ideal):
    chains=decode(h[:,None],graph.q)
    error=abs(h[:,START+32:USED].reshape(len(h),4,32)-ideal)
    return dict(outcome=outcomes(chains,graph.reference),path_sha256=digest(chains),
                max_bit_error=float(np.max(error)),above_bit_tolerance=int((error.max((1,2))>.03).sum()))


def full_scan(graph,ideal):
    t=now()
    h=encode(graph.q)[:,0]
    low=-np.inf
    high=np.inf
    hits=0
    for j in range(L):
        g,p=divmod(j,PAGES)
        n=graph.sizes[p]
        idx=np.r_[np.arange(n),np.arange(D-graph.refs,D)]
        cols=columns(g)
        w=np.ascontiguousarray(graph.tensor(j,'drive.weight')[np.ix_(idx,cols)])
        b=graph.tensor(j,'drive.bias')[idx]
        time=graph.tensor(j,'time.bias')[idx]
        out=np.ascontiguousarray(graph.tensor(j,'out.weight')[destination(g)][:,idx])
        check(not np.any(graph.tensor(j,'time.weight')[:,:USED]) and
              not np.any(graph.tensor(j,'gate.weight')[:,:USED]) and
              not np.any(graph.tensor(j,'gate.bias')) and not np.any(graph.tensor(j,'out.bias')),
              'outside subspace')
        for i in range(0,len(h),256):
            section=h[i:i+256]
            drive=normalize(section)[:,cols]@w.T+b
            value,_=renewal(drive[:,None],time[None,None])
            section[:,destination(g)]+=L**-.5*((value[:,0]*.5)@out.T)
            pos=drive>0
            hits+=int(pos.sum())
            if np.any(pos):
                high=min(high,float(drive[pos].min()))
            if not np.all(pos):
                low=max(low,float(drive[~pos].max()))
    return h[:,:USED],dict(seconds=now()-t,min_positive=high if hits else None,max_negative=low,
                            positive_rows=hits,**readout(h,graph,ideal))


def run(kit,src,key):
    with tempfile.TemporaryDirectory() as work:
        graph=Fixed(kit,src,key,Writer(work))
        ideal=target(graph.reference)
        settings={m:graph.lag(m) for m in MODES+EXTRA}
        result=dict(world=key,queries=len(graph.q),parent=graph.m.parent,calibration=graph.constants,
                    dictionary_sha256=digest(graph.reference),time_checks=settings,
                    hia=graph.writer,threads=1,numpy=np.__version__,layouts={})
        for layout in ('plain','shared'):
            meta=graph.set_layout(layout)
            graph.set_clock('wide')
            post=graph.m.digest()
            h,dense=forward(graph)
            print(key,layout,'wide dense',dense['outcome'],flush=True)
            dense.update(readout(h,graph,ideal))
            paths=decode(h[:,None],graph.q)
            if layout=='plain':
                baseline=paths
            else:
                dense['versus_plain']=paired(paths,baseline,graph.reference)
            measured={}
            for mode in ('zero','aligned','wide','outside'):
                graph.set_clock(mode)
                z,stats=full_scan(graph,ideal)
                if mode=='zero':
                    start=z.copy()
                stats['bitwise_vs_zero']=z.tobytes()==start.tobytes()
                if mode=='wide':
                    stats['versus_dense']=compare(z,h,graph.q)
                measured[mode]=stats
            result['layouts'][layout]=dict(installation=meta,wide_sha256=post,dense=dense,
                                           measured=measured)
        return result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('kit','src','result'):
        cli.add_argument(name,type=Path)
    cli.add_argument('key',choices=PINS)
    a=cli.parse_args()
    a.result.write_text(json.dumps(run(a.kit,a.src,a.key),sort_keys=True,indent=2,
                                    allow_nan=False)+'\n')
