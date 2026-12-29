"""Supplementary live replay. One resident checkpoint follows all 968 revisions."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import tempfile
from time import perf_counter_ns

import numpy as np
from carrier import (modules,codec,cases,generator,basis,original,dig,Q24,D,LEX,
                     scripts,sha,require)
from weights import Model,Bank,D0,T0,merge
from simulate import parser,rejects
from phase import compare,comparison,run_body
from tools.hcsn.retain_20261228.protocol import operations,Dictionary


class Resident(Model):
    """No pointer swap on role changes. The live first layer is held by reference."""
    def __init__(self,args):
        super().__init__(args)
        self.live={}
        for k in self.tensors:
            self.live[k]=super().weight(k)
        require(len(self.live)==208,'weight count')

    def weight(self,k):
        self.used.add(k)
        return self.live[k]


def controls(m,q,state,legal):
    m.used.clear()
    h,heads,terminal=m.forward(q.astype('<f4')/np.float32(Q24),states=state)
    require(len(m.used)==208,'control coverage')
    return h,heads,terminal,original.proposals(heads,legal)


def request(m,c,coder,packet,previous,expected):
    """A private-state numerical call, no production dispatch or concurrent writers."""
    live=m.current
    require(type(expected)==int and live.version==expected,'stale request')
    require(m.live[D0] is live.w and m.live[T0] is live.t,'one loaded model')
    fields,_=coder.unpack_packet(packet)
    mask,_,_,lex,key,q=fields
    terms,gap=live.physical(original.normalize(coder.source.memory[lex].astype('<f4')),True)
    ids,margin=live.read(key)
    require((ids>=0).all() and min(gap,margin)>0,'code')
    x=np.column_stack((np.ones(len(mask)),mask,np.sqrt(74.-mask.sum(axis=1))))
    intent,_=run_body(m,c,x,True)
    signals=controls(m,q[:,None],previous,q[:,None,12:16]==Q24)
    require(live.version==expected,'revision changed')
    return terms,ids,intent,signals


def as_arrays(trace):
    hidden,heads,states,acts=zip(*trace)
    return (np.concatenate(hidden,axis=1),{k:np.concatenate([v[k] for v in heads],axis=1)
           for k in heads[0]},np.stack([np.asarray(v) for v in states]),np.concatenate(acts,axis=1))


def run(args):
    start=perf_counter_ns()
    reference=json.loads((args.report/'MEMORY.json').read_bytes())
    stages={s['revision']:s for s in reference['checks']}
    j,ctrl=modules(args)
    x=cases(args.data)
    c=basis(D)
    coder=codec(j,c)
    q,legal=ctrl.events()
    components=generator(x,q,32)
    packet=coder.synthesize(*components).reshape(2,16,D)
    with tempfile.TemporaryDirectory(dir=args.work) as tmp:
        core=j.WideOuter(tmp)
    oracle=Dictionary()
    with Resident(args) as model:
        size=sum(w.nbytes for w in model.live.values())
        require(model.full_hash()==reference['base'],'predecessor')
        old=[]
        baseline=[]
        state=None
        for t in range(16):
            before=controls(model,q[:,t:t+1],state,legal[:,t:t+1])
            old.append(before)
            state=before[2]
            baseline.append(run_body(model,c,x[[t,t+16]],True)[0])
        bank=Bank(model,c,core)
        failures=[rejects(lambda:request(model,c,coder,packet[:,0],None,9))]
        words=bank.physical(original.normalize(coder.source.memory.astype('<f4')),True)[0]
        require(dig(words)==LEX,'legacy')
        receipt=sha256()
        snapshots=[]
        stream=iter(operations())
        active=[]
        actual=[]
        state=None
        reads=[]
        for t,rev in enumerate(ctrl.STEPS):
            while bank.version<rev:
                _,who,k,op,value=next(stream)
                require(bank.write(who,k,op,value,bank.version)==oracle.put(who,k,op,value),'update')
            if rev in stages:
                require(all(stages[rev][k]==v for k,v in bank.bind().items()),'memory checkpoint')
            tick=perf_counter_ns()
            lexical,answers,banking,now=request(model,c,coder,packet[:,t],state,rev)
            reads.append(perf_counter_ns()-tick)
            i=np.array([t,t+16])
            idx,keys=components[3][i],components[4][i]
            expected=np.asarray(oracle.full()).reshape(3,80).T[keys]
            require(np.array_equal(expected,answers) and np.array_equal(words[idx],lexical)
                    and all(merge(a)==oracle.lookup(k) for a,k in zip(answers,keys)),'roles')
            state=now[2]
            active.append(now)
            actual.append(banking)
            for v in (packet[:,t],lexical,answers,banking,now[0],np.asarray(state),now[3]):
                receipt.update(np.ascontiguousarray(v).data)
            snapshots.append(dict(step=t+1,revision=rev,drive=dig(bank.w),rolling=receipt.hexdigest()))
        require(bank.version==core.calls==968 and model.full_hash()==stages[968]['model'],'final')
        failures.append(rejects(lambda:request(model,c,coder,packet[:,0],None,0)))
    return dict(samples=32,steps=snapshots,stale_rejections=failures,
              control=comparison(as_arrays(old),as_arrays(active)),
              semantic=compare(np.vstack(baseline),np.vstack(actual)),
              updates=core.calls,final=stages[968]['model'],transcript=receipt.hexdigest(),
              resident_weight_bytes=size,request_ns=reads,elapsed_ns=perf_counter_ns()-start,
              max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              source=scripts('session','carrier','simulate','phase','weights'),
              memory=sha(args.report/'MEMORY.json'))


if __name__=='__main__':
    print(json.dumps(run(parser().parse_args()),indent=2,allow_nan=False,sort_keys=True))
