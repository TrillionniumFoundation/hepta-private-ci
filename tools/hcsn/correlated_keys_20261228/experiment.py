"""A finite three-arm edit experiment. No requests or labels enter the experiment."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from time import monotonic

import numpy as np

from ..internal_edit_20261228.infer import Reader,dct_basis,linear,scan,CONTRAST,levels
from ..internal_edit_20261228.weights import SIZES,DRIVE,ALPHABET
from ..semantic_stem_20261228.fields import compile_field


def token_key(word,bins):
    token = '^'+word+'$'
    v = np.zeros(bins)
    for i in range(len(token)-2):
        a,b,c = map(ord,token[i:i+3])
        v[(257*(257*a+b)+c)%bins] += 1
    return v/np.linalg.norm(v)


def geometry(vocab,d):
    n = len(vocab)
    q = d-40
    if q<=n:
        raise ValueError('not enough directions')
    b = np.stack([token_key(term,q-n) for term in vocab])
    x = np.column_stack([.5*np.eye(n),math.sqrt(.75)*b])
    g = x@x.T
    if abs(np.diag(g)-1).max()>1.e-10:
        raise ArithmeticError('keys not normalized')
    order = np.argsort(-np.max(g-np.eye(n),axis=1),kind='stable')
    dual = np.linalg.solve(g,x)
    if abs(x@dual.T-np.eye(n)).max()>1.e-10:
        raise ArithmeticError('ill-conditioned dual')
    return x,dual,g,order


def edit(u,key,direction,desired,old=None):
    current = u@key if old is None else old
    change = (desired-current)[:,None]*direction
    u += change
    return float(np.sum(change**2))


class Physical:
    def __init__(self,model,x):
        self.d = d = model.cfg.width
        self.basis = dct_basis(d)[:,40:]
        private = x@self.basis.T
        query = np.zeros((len(x),1,32),np.float32)
        query[:,:,4:8] = 1
        h = linear(query,*model.pair('input_projection'))
        h += (math.sqrt(12*d)/8*private[:,None]).astype(np.float32)
        self.z = h/np.sqrt((h*h).mean(axis=-1,keepdims=True)+model.cfg.rms_eps)
        self.w,self.bias = model.pair('blocks.0.drive')
        self.clock = linear(self.z,*model.pair('blocks.0.time'))
        j = np.arange(d)
        self.lanes = j//2%4
        self.sgn = (1-2*(j%2)).astype(np.float32)
        self.read = (np.eye(4)[:,self.lanes]*self.sgn*np.where(j%16<8,.9,.1)
                     /(2*CONTRAST*(d//16))).astype(np.float32)

    def evaluate(self,u):
        delta = (u@self.basis.T/math.sqrt(.75*self.d)).astype(np.float32)
        active = self.w+self.sgn[:,None]*delta[self.lanes]
        drive = linear(self.z,active,self.bias)
        v,_ = scan(drive,self.clock)
        scores = v[:,0]@self.read.T
        if not np.isfinite(scores).all():
            raise ArithmeticError('nonfinite local scores')
        return np.argmin(abs(scores[:,:,None]-levels()),axis=2),float(abs(drive).max())


def collect(root,size,dest):
    timer = monotonic()
    vocab,writes = compile_field()
    idx = np.searchsorted(ALPHABET,writes.sum(axis=0))
    source = DRIVE[idx].astype(float)
    with Reader(root/size) as m:
        x,dual,gram,order = geometry(vocab,m.cfg.width)
        hot,cold = order[:64],order[64:]
        target = source.copy()
        for i in hot:
            c = np.argmax(abs(source[i])>0)
            target[i,c] = DRIVE[0] if source[i,c]>0 else DRIVE[-1]
        first = (source.T@dual).astype(np.float32)
        circuit = Physical(m,x)
        profiles = {}
        saved = dict(x=x.astype('<f4'),dual_directions=dual.astype('<f4'),order=order,
                     source=source.astype('<f4'),revised=target.astype('<f4'),first=first)
        def check(u,truth):
            decoded,peak = circuit.evaluate(u)
            linear_score = x@u.T
            approx = np.argmin(abs(linear_score[:,:,None]-DRIVE),axis=2)
            desired = np.searchsorted(DRIVE,truth)
            if not np.array_equal(DRIVE[desired],truth):
                raise ValueError('unknown target level')
            err = (decoded!=desired).any(axis=1)
            return dict(peak_drive=peak,hot_wrong=int(err[hot].sum()),cold_wrong=int(err[cold].sum()),
                        linear_wrong=int(np.sum((approx!=desired).any(axis=1))),
                        max_target_error=float(abs(linear_score-truth).max()),
                        max_matrix_drift=float(abs(u-first).max()),
                        changed_scalars=int(np.sum(u!=first))),decoded
        initial,start_codes = check(first,source)
        saved['initial'] = start_codes
        for arm in ('coupled','old_value','dual'):
            u = first.copy()
            records,history = [],[]
            for cycle in range(8):
                for phase,want,prior in [('overwrite',target,source),('restore',source,target)]:
                    energy = 0.
                    for i in hot:
                        energy += edit(u,x[i],dual[i] if arm=='dual' else x[i],want[i],
                                       prior[i] if arm=='old_value' else None)
                    card,read = check(u,want)
                    history.append(read)
                    records.append(dict(cycle=cycle+1,phase=phase,proposal_energy=energy,**card))
            profiles[arm] = records
            saved[arm] = np.stack(history)
            saved[arm+'_final'] = u
        np.savez_compressed(dest/(size+'.npz'),**saved)
        return dict(size=size,parent=m.identity,used=sorted(m.used),
                    keys=len(vocab),hot=len(hot),cold=len(cold),steps_per_arm=1024,
                    first_sha256=sha256(first.tobytes()).hexdigest(),
                    hot_sha256=sha256(hot.astype('<i8').tobytes()).hexdigest(),
                    peak_offset=float((gram-np.eye(len(x))).max()),
                    gram_condition=float(np.linalg.cond(gram)),dual_bytes=dual.nbytes,
                    max_dual_norm=float(np.linalg.norm(dual,axis=1).max()),
                    initial=initial,arms=profiles,seconds=monotonic()-timer)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    a.output.mkdir(exist_ok=False,parents=True)
    for s in a.sizes:
        r = collect(a.root,s,a.output)
        (a.output/(s+'.json')).write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
        print(s,r['seconds'],r['initial'],{k:v[-1] for k,v in r['arms'].items()},flush=True)
