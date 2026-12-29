"""Post-hoc prefix readout isolation on the same synthetic trajectories."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

from batches import HERE, verify, model, contract as c
import sys
sys.path.insert(0, str(HERE))
from compare import key_score, metrics, Q
from field import Field
from lexicon import encode


def prefixes(raw, op):
    """All-prefix outputs, maintaining both Q24 states and the running peak."""
    b=np.full((len(raw),8),3*Q//8,np.int64)
    a=np.full_like(b,22*Q//64)
    peak=np.full((len(raw),4),-np.inf)
    scores=[]
    for k,v in enumerate(raw.astype(np.float64).transpose(1,0,2)):
        q=tuple(model.word(p) for p in model.law(v[:,:8],v[:,8:]))
        b,a=op(q,b,a,-1,k)
        current=(64*(a/Q)-22)/6/(1-model.R**(k+1))
        peak=np.maximum(peak,current[:,4:])
        scores.append(model.calibrate(.65*current[:,:4]+.35*peak))
    return np.stack(scores,axis=1)


def isolated(raw,routes,parent,updates,op):
    """Emit a scoped score or the original score; never feed scores back."""
    f=Field(parent,'two-rate-control/explicit-prefix-v1',3)
    ledger=[f.patch(i,v) for i,v in enumerate(updates.T)]
    base=prefixes(raw,op)
    mixed=prefixes(f.apply(raw,routes,ledger),op)
    two=np.where((routes>=0)[...,None],mixed,base)
    chosen=base.copy()
    effects=[]
    for i,p in enumerate(ledger):
        stream=prefixes(f.apply(raw,routes,[p]),op)
        mask=routes==i
        chosen[mask]=stream[mask]
        effects.append(stream)
    return base,mixed,two,chosen,np.stack(effects)


def conservative(tokens):
    # Finite hand-written override. Without the original token stream,
    # negative evidence dropped during encoding cannot be reconstructed.
    if len(tokens)>12:
        return False
    for x,y in zip(tokens,tokens[1:]):
        if x in {'didn','haven','couldn','wasn'} and y=='t':
            return False
    return bool(np.any(c.slots([encode(tokens)])>=0))


def examples():
    sequences=[['test',verb,'t','fail'] for verb in ('didn','haven','couldn','wasn')]
    sequences += [['test','did','fail'],['test','wouldn','t','fail'],
                  ['test','never','failed'],['test']+['api']*11+['failed']]
    return [dict(tokens=x,encoded=encode(x),before=bool(np.any(c.slots([encode(x)])>=0)),
                 conservative=conservative(x)) for x in sequences]


def inspect(out,raw,routes,lens,w,updates):
    with TemporaryDirectory() as tmp:
        op=model.Native(tmp)
        base,mixed,two,chosen,by_slot=isolated(raw,routes,w,updates,op)
    with np.load(out/'fields.npz',allow_pickle=False) as f:
        index=(np.arange(len(raw)),lens-1)
        model.check(np.array_equal(base[index],f['unchanged_outputs']),'base mismatch')
        model.check(np.array_equal(mixed[index],f['conditional_outputs']),'mixed mismatch')
    live=np.arange(raw.shape[1])[None,:]<lens[:,None]
    on=routes>=0
    delayed=live&~on&(np.cumsum(on,axis=1)>0)
    cross=np.zeros_like(on)
    for j in range(3):
        cross|=(routes==j)&(np.cumsum(on&(routes!=j),axis=1)>0)
    model.check(np.array_equal(chosen[live&~on],base[live&~on]),'off-scope mismatch')
    # Independently index the single-concept reference at all triggered positions.
    batch,tick=np.where(on)
    expected=by_slot[routes[on],batch,tick]
    model.check(np.array_equal(expected,chosen[on]),'cross-scope mismatch')
    def stats(v):
        diff=v-base
        changes=(np.argmax(v,axis=-1)!=np.argmax(base,axis=-1))
        return dict(no_current=metrics(diff,live&~on), delayed=metrics(diff,delayed),
                    cross_compared_to_single=metrics(v-chosen,cross),
                    delayed_flips=int(np.count_nonzero(changes&delayed)),
                    unchanged_bytes=bool(v[live&~on].tobytes()==base[live&~on].tobytes()))
    result=dict(stage='same cases, post-hoc after delayed drift',mixed=stats(mixed),
                two=stats(two), four=stats(chosen),lexical_examples=examples(),
                native=op.report, by_slot_shape=list(by_slot.shape))
    with (out/'prefixes.npz').open('xb') as dest:
        np.savez_compressed(dest,base=base,mixed=mixed,two=two,chosen=chosen,
                            single=by_slot)
    result['prefixes_sha256']=model.sha(out/'prefixes.npz')
    model.save(out/'isolation.json',result)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('scratch',type=Path)
    ap.add_argument('results',type=Path)
    args=ap.parse_args()
    verify()
    capture=json.loads((args.results/'results.json').read_bytes())['capture']
    _,w=model.load_model('0.1B')
    with np.load(args.scratch/'cache.npz',allow_pickle=False) as data:
        h=data['h']
    model.check(model.digest(h)==capture['hidden'],'cache mismatch')
    with np.load(args.results/'fields.npz',allow_pickle=False) as weights:
        inspect(args.results,key_score(h,w),weights['scopes'],weights['lengths'],w,weights['columns'])
