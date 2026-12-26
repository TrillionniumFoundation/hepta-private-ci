"""Pinned 30x30 maze. FP32 accumulation with explicit output storage boundaries."""
from __future__ import annotations
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'looped'))
from geometry import (source, csv_rows, verify, OFFSETS, SYMBOLS, digest, np,
                      csr_matrix, Counter, time, json, PINS, DATA)
from dataclasses import dataclass,asdict
from functools import lru_cache

if not __debug__:
    raise RuntimeError('run without -O')
PINS_LOCAL={
    '../looped/benchmark.py':'a82e68eecee08d086e3fbcc6b71000c7b65bd5007fe1041ad33b08eb00afc09d',
    '../looped/geometry.py':'2834cd72205cb43dae4c2c4a330e28c4b9ebd48ca2059a0492850fbbc8145a27',
    'PROTOCOL.md':'7b368e7cea6be0a3a3ceb79853f5206a4c2ac0970fbc3692d7808643b77341c9'}
assert all(digest((HERE/k).read_bytes())==v for k,v in PINS_LOCAL.items())
DEFAULT=Path('/tmp/loop-wsp-faa5fa4f')
R,C=np.divmod(np.arange(900),30)
I=np.arange(900)
GOALS=np.stack([(R+u).clip(0,29)*30+(C+v).clip(0,29) for u,v in OFFSETS])
SCALE=np.sqrt(np.float32(8.))


@dataclass(frozen=True)
class Spec:
    dtype:str
    position:str='original'
    score:str='low'
    key32:bool=False
    qk32:bool=False
    weight_only:bool=False


MODES={
 'fp32':Spec('fp32'),
 'b_storage':Spec('bf16',weight_only=True),
 'b_shift_storage':Spec('bf16','shift',weight_only=True),
 'b_original':Spec('bf16'),
 'b_shift':Spec('bf16','shift'),
 'b_shift_only_score32':Spec('bf16','shift','fp32'),
 'b_shift_only_key32':Spec('bf16','shift','low',True),
 'b_shift_allpos32':Spec('bf16','shift','fp32',True,True),
 'b_square':Spec('bf16','square'),
 'b_square_score32':Spec('bf16','square','fp32'),
 'b_square_center':Spec('bf16','square','center'),
 'b_scale':Spec('bf16','scale'),
 'b_gauge':Spec('bf16','gauge'),
 'b_gauge_raw':Spec('bf16','gauge','raw'),
 'h_original':Spec('fp16'),
 'h_original_score32':Spec('fp16','original','fp32'),
 'h_original_center':Spec('fp16','original','center'),
 'h_shift':Spec('fp16','shift'),
 'h_square':Spec('fp16','square'),
 'h_scale':Spec('fp16','scale'),
 'h_gauge':Spec('fp16','gauge'),
 'h_gauge_raw':Spec('fp16','gauge','raw'),
}


def roundto(array,mode):
    x=np.asarray(array,dtype=np.float32)
    if mode=='fp32':
        return x
    if mode=='bf16':
        u=x.view(np.uint32)
        bits=(u+np.uint32(0x7fff)+((u>>16)&1))&np.uint32(0xffff0000)
        return bits.view(np.float32)
    if mode=='fp16':
        with np.errstate(over='ignore'):
            return x.astype(np.float16).astype(np.float32)
    raise ValueError(mode)


@lru_cache(maxsize=1)
def base(root):
    _,runner=source(root)
    weights=runner.load()
    assert weights['L0.Wq'].shape==(35,32)
    assert not weights['L0.Wq'][4:].any() and not weights['L0.Wk'][4:].any()
    assert not weights['L0.Wo'][:,:4].any() and not weights['L0.W2'][:,:4].any()
    assert not weights['L0.b2'].any()
    for a in weights.values():
        a.setflags(write=False)
    return weights


def patch(original,spec):
    w={k:x.copy() for k,x in original.items()}
    if spec.position!='original':
        t=np.arange(30)-14
        for table,j in [('emb.row',1),('emb.col',2)]:
            w[table][:30,j]=t
            w[table][:30,3]=t*t-(112 if spec.position!='shift' else 0)
    if spec.position in ('scale','gauge'):
        gamma={'bf16':512,'fp16':64}[spec.dtype]
        for i,(dr,dc) in enumerate(OFFSETS):
            b=8*i
            W=w['L0.Wq']
            assert not W[:,b+3:].T[0].any() and not w['L0.Wk'][:,b+3].any()
            W[1,b],W[2,b+1]=2*gamma,2*gamma
            W[0,b],W[0,b+1],W[0,b+2]=2*gamma*dr,2*gamma*dc,-gamma
            if spec.position=='gauge':
                W[:4,b+3]=[-448*gamma,-2*dr*gamma,-2*dc*gamma,-gamma]
                w['L0.Wk'][0,b+3]=1
    return {k:roundto(x,spec.dtype) for k,x in w.items()}


def score_store(dot,mode,precision):
    assert dot.dtype==np.float32
    if mode=='raw':
        dot=roundto(dot,precision)
    scores=dot/SCALE
    if mode=='center':
        scores=scores-scores.max(axis=1,keepdims=True)
    if mode!='fp32':
        scores=roundto(scores,precision)
    assert scores.dtype==np.float32
    return scores


def inspect(scores,goal,dtype):
    peaks=scores.max(1)
    ok=np.isfinite(peaks)
    winning=scores[I,goal]
    multiple=(scores==peaks[:,None]).sum(1)>1
    target=(winning==peaks)&ok
    scores[I,goal]=-np.inf
    margin=winning[ok]-scores[ok].max(1)
    scores[I,goal]=winning
    if np.any(ok):
        min_margin=float(np.min(margin))
        if not np.isfinite(min_margin):
            min_margin=None
    else:
        min_margin=None
    calc=scores.copy()
    calc[~ok]=0.
    shifted=calc-calc.max(1,keepdims=True)
    with np.errstate(under='ignore'):
        prob=np.exp(shifted)
        prob=roundto(prob/prob.sum(1,keepdims=True),dtype)
    assert prob.dtype==np.float32 and np.isfinite(prob).all()
    prob[~ok]=0.
    exact=ok & (prob[I,goal]==1.) & (np.count_nonzero(prob,axis=1)==1)
    counts=dict(unique=int((target&~multiple).sum()),tied=int((target&multiple).sum()),
                wrong=int((ok&~target).sum()),invalid=int((~ok).sum()),
                any_ties=int((multiple&ok).sum()),onehot=int(exact.sum()),
                pos_inf=int(np.isposinf(scores).sum()),neg_inf=int(np.isneginf(scores).sum()))
    assert sum(counts[k] for k in ('unique','tied','wrong','invalid'))==900
    fail=np.flatnonzero(~(target&~multiple))
    witness=None
    if len(fail):
        i=int(fail[0])
        witness=dict(query=i,expected=int(goal[i]),maxima=np.flatnonzero(scores[i]==peaks[i])[:8].tolist(),
                     target_score=float(winning[i]) if np.isfinite(winning[i]) else None,
                     peak=float(peaks[i]) if ok[i] else None)
    return csr_matrix(prob),dict(counts=counts,min_margin=min_margin,first_bad=witness)


def w_hash(w):
    return digest(b''.join(w[k].astype('<f4').tobytes() for k in sorted(w)))


class Runner:
    def __init__(self,root,mode):
        self.name=mode
        spec=self.spec=MODES[mode]
        params=base(root)
        w=self.w=patch(params,spec)
        self.dtype=d='fp32' if spec.weight_only else spec.dtype
        positions=w['emb.row'][R]+w['emb.col'][C]
        self.init=roundto(positions,'fp32' if spec.key32 else d)
        assert (w['emb.char'][:4,:4]==w['emb.char'][0,:4]).all()
        h=self.init+w['emb.char'][0]
        q=roundto(h@w['L0.Wq'],'fp32' if spec.qk32 else d)
        k=roundto(h@w['L0.Wk'],'fp32' if spec.key32 else d)
        self.attention=[]
        reports=[]
        counts=Counter()
        for j,goal in enumerate(GOALS):
            block=slice(8*j,8*j+8)
            qk=q[:,block]@k[:,block].T
            scores=score_store(qk,spec.score,d)
            att,report=inspect(scores,goal,d)
            self.attention.append(att)
            counts.update(report['counts'])
            reports.append(report)
        stored={k:roundto(x,spec.dtype) for k,x in params.items()}
        changed={k:int(np.count_nonzero(w[k]!=stored[k])) for k in w if not np.array_equal(w[k],stored[k])}
        target=R*R+C*C if spec.position=='original' else (R-14)**2+(C-14)**2-(0 if spec.position=='shift' else 224)
        self.report=dict(spec=asdict(spec),weights=w_hash(w),changed=changed,heads=reports,counts=dict(counts),
                         square_mismatch=int(np.count_nonzero(self.init[:,3]!=target)))
        self.valid=not counts['invalid']

    def embedded(self,text):
        w=self.w
        h=self.init+w['emb.char'][[SYMBOLS.index(t) for t in text]]
        assert np.isfinite(h).all() and h.dtype==np.float32
        return h

    def step(self,h):
        w=self.w
        d=self.dtype
        value=roundto(h@w['L0.Wv'],d)
        pooled=np.concatenate([a@value[:,8*j:8*j+8] for j,a in enumerate(self.attention)],axis=1)
        projected=roundto(roundto(pooled,d)@w['L0.Wo'],d)
        hidden=roundto(h+projected,d)
        relu=np.maximum(roundto(hidden@w['L0.W1']+w['L0.b1'],d),0.)
        update=roundto(relu@w['L0.W2']+w['L0.b2'],d)
        result=roundto(hidden+update,d)
        if self.spec.key32:
            result[:,:4]=h[:,:4]
        assert result.dtype==np.float32
        return result

    def solve(self,text,trace=None):
        if not self.valid:
            return '',0,'score_overflow'
        h=self.embedded(text)
        with np.errstate(over='raise',invalid='raise',under='ignore'):
            for i in range(1,1801):
                nxt=self.step(h)
                if not np.isfinite(nxt).all():
                    return '',i,'nonfinite_state'
                if trace is not None:
                    trace(h,nxt,i)
                if np.array_equal(nxt,h):
                    break
                h=nxt
            logits=roundto(h@self.w['out.W']+self.w['out.b'],self.dtype)
        if not np.isfinite(logits).all():
            return '',i,'nonfinite_output'
        return ''.join(SYMBOLS[j] for j in logits.argmax(1)),i,'ok'
