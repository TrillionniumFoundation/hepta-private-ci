"""Handwritten HIA grammar. This module never reads development scripts."""
from collections import Counter,defaultdict
import json
import math
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'causal_lag_audit_20261229'))
from replica import validate,replay,need,digest

DEPTH=22
NUMBER=35
DIGITS=np.array([19,18,14,10,9,7,8,5,6,4],float)
DIGITS/=DIGITS.sum()
TYPES={'u64':30,'u32':19,'u8':9,'usize':14,'bool':15,'readbuf':9,'mutbuf':16,
       'u16':2,'i32':1,'i64':3,'i8':1}
OPS={'const':32,'call':16,'int.cast':10,'buffer.len':7,
     'int.add.wrap':7,'int.sub.wrap':5,'int.mul.wrap':4,'int.div.wrap':2,
     'int.rem.wrap':2,'int.add.checked':3,'int.sub.checked':2,
     'int.mul.checked':1,'int.div.checked':1,'int.rem.checked':1,
     'bit.and':2,'bit.or':2,'bit.xor':2,'bit.shl':2,'bit.shr':2,'bool.and':3,'bool.or':3,
     'compare.eq':12,'compare.ne':5,'compare.lt':7,'compare.gt':5,'compare.le':4,'compare.ge':4,
     'buffer.load':7,'buffer.load.u32.le':3,'buffer.load.u64.le':3,'buffer.load.u16.le':1}


def rules():
    # Weight families, not observed frequencies. '#' is a decimal field, including identifiers.
    yield 2,'hia-asm.v1 hepta.hia.program.v9 '
    yield 2,'hia-asm.v1 hepta.hia.program.v8 '
    yield 4,'end\nfn f#('
    for n,a in [(0,2),(1,8),(2,15),(3,14),(4,8),(6,5),(8,2)]:
        args=','.join(['v#']*n)
        yield a,'  jump b#('+args+')\nblock b#('
        yield a,'  branch v# b#('+args+') b#('+args+')\nblock b#('
        yield a,'  v#:u32 = call('+args+') {"function":"f#"}'
    for mode,weight in [('wrap',19),('checked',2)]:
        yield weight,'  v#:usize = int.cast(v#) {"mode":"'+mode+'"}'
    for op,w in OPS.items():
        suffix='v#,v#)'
        if op=='const':suffix=') {"value":#}'
        elif op=='buffer.len':suffix='v#)'
        elif op=='int.cast':suffix='v#) {"mode":"wrap"}'
        elif op=='call':suffix='v#,v#) {"function":"f#"}'
        result='bool' if op.startswith(('compare','bool')) else (
            'usize' if op=='buffer.len' else 'u8' if op=='buffer.load' else 'u64')
        yield 3*w,'  v#:'+result+' = '+op+'('+suffix
    for ty,mass in TYPES.items():
        yield mass*2,'block b#(v#:'+ty+',v#:'
        yield mass,',v#:'+ty+',v#:'+ty+')'
        yield mass,'fn f#(v#:'+ty+') -> (u32) effects(read,write,trap) entry(b#)'
        if ty not in ('mutbuf','readbuf'):
            yield mass,'  v#:'+ty+' = const() {"value":#}'
            yield mass,'  v#:'+ty+' = int.cast(v#) {"mode":"wrap"}'
            yield mass,'  v#:'+ty+' = call(v#,v#) {"function":"f#"}'
    for opcode,w in [('buffer.store',18),('buffer.store.u32.le',6),('buffer.store.u64.le',5),
                     ('buffer.store.u16.le',2),('buffer.copy',2)]:
        yield w,'  _ = '+opcode+'(v#,v#,v#)'
    yield 24,'  ret(v#)\nend'
    yield 6,'  ret()\nend'
    yield 1,'  trap()\nend'
    yield 20,'block b#(v#:readbuf,v#:mutbuf,v#:mutbuf,v#:u64)'
    yield 8,'fn f#(v#:readbuf,v#:mutbuf,v#:mutbuf) -> (u32) effects(read,write,trap) entry(b#)'
    # Weight line-start categories separately from the number of templates.
    yield 125,'  v#:'
    yield 36,'  branch v# b#('
    yield 36,'  jump b#('
    yield 25,'  ret(v#)'
    yield 40,'block b#(v#:'
    yield 14,'  _ = buffer.store('


def authored():
    counts=defaultdict(Counter)
    for mass,template in rules():
        line=b'\n'+template.encode('ascii')+b'\n'
        for i in range(1,len(line)):
            for width in range(min(DEPTH,i)+1):
                counts[line[i-width:i]][line[i]]+=mass
    # Templates ending in incomplete openers are useful only up to the opener.
    for ctx,y in list(counts.items()):
        if ctx.endswith((b'(',b':',b',',b' = ',b'.v8 ',b'.v9 ')):
            y.pop(10,None)
        if not y:del counts[ctx]
    def expanded(row):
        v=np.zeros(256)
        for sym,freq in row.items():
            if sym==NUMBER:v[48:58]+=DIGITS*freq
            else:v[sym]+=freq
        return v/v.sum()
    broad=expanded(counts[b''])
    slot={}
    table=[]
    mapping={}
    for ctx in sorted(counts,key=lambda k:(len(k),k)):
        row=counts[ctx]
        common=math.gcd(*row.values())
        canonical=tuple(sorted((x,m//common) for x,m in row.items()))
        if canonical not in slot:
            v=expanded(row)
            # Grammar is advisory; arbitrary bytes have nonzero support.
            p=.987*v+.012*broad+.001/256
            slot[canonical]=len(table)
            table.append(p)
        mapping[ctx]=slot[canonical]
    need(len(table)<=1024 and np.max(abs(np.sum(table,axis=1)-1))<1e-12,'lexical table')
    return mapping,np.asarray(table)


def softmax(z):
    v=np.exp(z-z.max(axis=1,keepdims=True))
    return v/v.sum(axis=1,keepdims=True)


def project():
    # No English head or data-frequency fitting. Solve constraints on the active pulse keys.
    mapping,table=authored()
    meta=validate()
    raw=replay(meta)
    h=raw[:len(table)+1].astype(np.float64)
    y=np.log(np.vstack([table[0],table]))
    y-=y.mean(axis=1,keepdims=True)
    # Resting key has unit bias coordinate. Fix bias there, solve minimum-norm displacements.
    a=h[1:,:-1]-h[:1,:-1]
    delta=y[1:]-y[0]
    wt=a.T@np.linalg.solve(a@a.T,delta)
    bias=y[0]-h[0,:-1]@wt
    head=np.ascontiguousarray(np.vstack([wt,bias]).T,dtype=np.float32)
    z=raw[:len(table)+1]@head.T
    error=float(np.max(abs(z-y)))
    need(np.isfinite(head).all() and error<1e-4,'HIA lexical head')
    actual=softmax(z[1:].astype(float))
    receipt=dict(profile='0.1B',body=meta['identity']['base'],key_bank=meta['keys'],
                 head=digest(head),head_count=int(head.size),head_shape=list(head.shape),
                 contexts=len(mapping),active_keys=len(table),prior=digest(table),
                 max_logit_error=error,max_prob_error=float(abs(actual-table).max()))
    return mapping,table,actual,head,receipt


def cache(head,folder):
    folder.mkdir(exist_ok=True)
    for k in range(0,256,32):
        with (folder/f'rows{k:03}.npy').open('xb') as f:
            np.save(f,head[k:k+32],allow_pickle=False)


if __name__=='__main__':
    print(len(authored()[0]),len(authored()[1]))
