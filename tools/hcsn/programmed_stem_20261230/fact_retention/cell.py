"""Signed 16 x 128 HCSN head, two frozen events. A candidate is private until the regression gate passes."""
import sys,json
from pathlib import Path
from functools import lru_cache
from collections import Counter
import numpy as np
from stream import D,sha,checked,VALID,source,encode
HEAD=D.parent/'policy_head_v9'
for name,h in json.loads(checked(HEAD/'MANIFEST.json','8cb825fca67fc09e52e06e4167c988c390acc91f607d4230bc4293b227d36f8f')).items():checked(HEAD/name,h)
sys.path.insert(0,str(HEAD))
from runtime import Native,Store,Bank
from replay import raw,payload
from proof import exact,reference,factors,physical_score,events,request
def parent(root):
    old=D.parent/'fact_decision'
    digest=json.loads((old/'SEAL.json').read_bytes())['weights']
    b=checked(old/'WEIGHTS.json',digest)
    assert b==checked(root/'mq_gates/WEIGHTS.json',digest)
    return raw(json.loads(b)['heads']['either'])
def active(mask,a):return (mask>>a)&1
def words(x):return tuple((x>>(16*j))&65535 for j in range(128))
def on(x):
    out=[]
    while x:
        bit=x&-x
        out.append(bit.bit_length()-1)
        x^=bit
    return out
def toggles(xs):return sum(1<<i for i in set(xs))
BASE=toggles(a for a in range(2048) if source(a%16,a//16))
def cloned(k):
    z=BASE
    for a in VALID:
        for d in (2,3,4):
            t=encode(a,d,k)
            if active(z,t)!=active(BASE,a):z^=1<<t
    return z
AXES=factors(2048,30,16)
@lru_cache(maxsize=512)
def read(raw_bytes):
    w=np.frombuffer(raw_bytes,'<f4').reshape(16,128)
    y=physical_score(AXES,w)
    assert y.dtype==np.float32 and np.isfinite(y).all() and np.min(abs(y))>.94
    signs=int.from_bytes(np.packbits((y.T>0).ravel(),bitorder='little').tobytes(),'little')
    return signs,y
def resume(data,slots):
    # Pure consumption API. No feedback or truth supplied.
    mask,y=read(data)
    if data!=reference(words(mask)):raise ValueError("noncanonical head")
    event1,event2=events(16)
    w=np.frombuffer(data,'<f4').reshape(16,128)
    def accept(i,j,hops):
        if not(type(i)==type(j)==type(hops)==int and 0<=i<16 and 0<=j<128):raise ValueError('bad events')
        t=encode(i+16*j,hops,slots)
        v=request(2048,30,16,w,event1[t%16],event2[t//16])
        assert (v>0)==active(mask,t) and abs(v)>.94
        return bool(v>0)
    return accept
def norm(n):return round(float(n),6)
def difference(pre,post):
    x,p=read(pre.raw)
    y,q=read(post.raw)
    assert x!=y and post.serial==pre.serial+1
    patch=x^y
    cells=on(patch)
    col={a//16 for a in cells}
    b=np.frombuffer(pre.raw,'u1').reshape(16,128,4)!=np.frombuffer(post.raw,'u1').reshape(16,128,4)
    assert set(np.where(b.any(axis=(0,2)))[0])==col
    drift=np.abs(q.astype(float)-p.astype(float))
    diff=(q>0)!=(p>0)
    distant=[j for j in range(128) if j not in col]
    return dict(version=post.serial,xor=cells,digest=sha(post.raw),columns=len(col),
        changed_bytes=int(b.sum()),changed_f32=int(b.any(axis=2).sum()),score_drift_count=int((drift>0).sum()),
        unchanged_sign_max_drift=norm(drift[~diff].max(initial=0)),outside_column_max=norm(drift[:,distant].max(initial=0)),
        min_abs=norm(np.abs(q).min()))
class Circuit:
    def __init__(self,k,initial,slots):
        self.k=k
        self.slots=slots
        self.store=Store(k,initial,initial)
        self.idle=self.store.snapshot(1)
        self.stack=[]
        self.actions=[]
        self.footprint=Counter()
        self.mask=BASE
        self.check()
        self.update(cloned(slots),'pack')
        self.parent=self.mask
        assert all(active(self.mask,encode(a,d,slots))==active(BASE,a) for a in VALID for d in (2,3,4))
    def snap(self):return self.store.snapshot(0)
    def check(self):
        b=self.snap()
        m,y=read(b.raw)
        assert m==self.mask and self.k.read(b)==words(m) and self.store.snapshot(1)==self.idle
        return m
    def update(self,target,kind):
        old=self.snap()
        mask=self.mask^target
        if not mask:return
        result=self.store.edit(0,old,words(mask),mask.bit_count())
        self.stack.append((result,self.mask))
        self.mask=target
        assert result.current==self.snap() and result.words==words(self.check())
        detail=difference(old,self.snap())
        assert result.columns==detail['columns'] and result.price==len(detail['xor'])
        self.actions.append(dict(kind=kind,**detail))
        count=self.footprint
        count[kind+'_updates']+=1
        count[kind+'_bits']+=len(detail['xor'])
        count[kind+'_bytes']+=detail['changed_bytes']
    def pop(self):
        result,prev=self.stack.pop()
        now=self.snap()
        receipt=self.store.undo(0,now,result)
        assert receipt.current.serial==now.serial+1 and receipt.current.raw==result.previous.raw
        self.mask=prev
        self.check()
        return dict(serial=self.snap().serial,sha256=sha(self.snap().raw))
    def propose(self,wish,forbidden):
        before=self.snap()
        current=self.mask
        change=wish^current
        unsafe=change&forbidden
        if unsafe:
            self.update(wish,'rejected')
            assert (self.mask^current)&forbidden==unsafe
            self.actions[-1]['conflict']=on(unsafe)
            self.actions[-1]['restored']=self.pop()
            # Same parent bytes but a different serial. The old expectation must no longer work.
            try:self.store.edit(0,before,words(change),change.bit_count())
            except ValueError:self.footprint['stale_rejected']+=1
            else:raise AssertionError('stale update')
            assert self.snap().raw==before.raw and self.check()==current
        self.update(wish^unsafe,'issued')
        assert (self.mask^current)&forbidden==0
        return unsafe
    def close(self):
        end=self.snap()
        out=dict(F32=payload(end.raw),serial=end.serial,slots=self.slots)
        roll=[]
        while self.stack:roll.append(self.pop())
        assert self.snap().raw==self.idle.raw and self.mask==BASE and self.snap().serial==2*len(self.actions)
        return out,roll
