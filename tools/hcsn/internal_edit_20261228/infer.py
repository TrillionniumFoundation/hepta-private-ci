"""Test materialized drive changes. No lexical coefficients are read for prediction."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from time import monotonic

import numpy as np

from ..direct_stem_20261227.program import dct_basis
from ..renewal_evidence_20261228.runtime import Reader,FAMILIES,linear,scan
from ..renewal_evidence_20261228.program import FAST,SLOW,CONTRAST
from ..renewal_evidence_20261228.evaluate import scenarios, real_metrics
from .weights import SIZES,ALPHABET,DRIVE


def levels():
    # Single-event response without the weak contextual perturbations.
    u = DRIVE.astype(float)[:,None,None]
    def impulse(duration):
        t = np.full_like(u,np.log((duration-.05)/(1-duration)))
        return ((scan(u,t)[0]-scan(-u,t)[0])*.5/CONTRAST).ravel()
    return .9*impulse(FAST)+.1*impulse(SLOW)


class Installed(Reader):
    def __init__(self,parent,folder,pin):
        super().__init__(parent)
        self.folder = folder
        payload = (folder/'body.json').read_bytes()
        if sha256(payload).hexdigest()!=pin:
            raise ValueError('unrecognized body')
        self.m = m = json.loads(payload)
        if (self.identity!=m['parent'] or m['schema']!='renewal.phrase-drive.v1'
                or self.cfg.width!=m['width'] or len(m['edited'])!=self.cfg.layers):
            raise ValueError('body mismatch')
        self.modified = set()
        self.enabled = True

    def weight(self,name):
        if not self.enabled or not name.endswith('.drive.weight'):
            return super().weight(name)
        i = int(name.split('.')[1])
        entry = self.m['edited'][i]
        a = np.load(self.folder/f'drive_{i:02d}.npy',allow_pickle=False)
        if (entry['block']!=name or a.shape!=tuple(self.tensors[name]['shape']) or
                a.dtype!=np.float32 or sha256(a.tobytes()).hexdigest()!=entry['post']):
            raise ValueError('wrong or incomplete edited matrix')
        self.modified.add(name)
        self.used.add(name)
        return a

    def queries(self,addresses):
        # Add unit-norm address modes to the regular presence projection.
        d = self.cfg.width
        c = dct_basis(d)
        if min(addresses)<0 or max(addresses)+40>=d:
            raise ValueError('address out of range')
        x = np.zeros((len(addresses),1,32),dtype=np.float32)
        x[:,:,4:8] = 1
        h = linear(x,*self.pair('input_projection'))
        h += (math.sqrt(12*d)/8*c[:,40+addresses].T[:,None]).astype('<f4')
        for i in range(self.cfg.layers):
            pre = f'blocks.{i}.'
            z = h/np.sqrt((h*h).mean(axis=-1,keepdims=True)+self.cfg.rms_eps)
            drive,clock,gate = [linear(z,*self.pair(pre+k)) for k in ('drive','time','gate')]
            boundary,_ = scan(drive,clock)
            mixed = boundary/(1+np.exp(-gate))
            h += self.cfg.effective_residual_scale*linear(mixed,*self.pair(pre+'out'))
        heads = {k:linear(h,*self.pair('heads.'+k)) for k in FAMILIES}
        raw = heads['MEM'][:,0]+.9*heads['LEARN'][:,0]
        if not np.isfinite(raw).all():
            raise ArithmeticError('non-finite scores')
        nearest = np.argmin(abs(raw[:,:,None]-levels()),axis=-1)
        return raw,ALPHABET[nearest]


def run(models,installed,replays,pins,size,out):
    timer = monotonic()
    pin = {r['size']:r['manifest'] for r in map(json.loads,pins.read_text().splitlines())}[size]
    target = out/size
    target.mkdir(parents=True,exist_ok=False)
    with Installed(models/size,installed/size,pin) as model:
        n = len(model.m['vocabulary'])
        keys = np.arange(n+32)
        model.enabled = False
        before,blank = model.queries(keys)
        assert not model.modified
        model.used.clear()
        model.enabled = True
        raw,values = model.queries(keys)
        if len(model.used)!=len(model.tensors) or len(model.modified)!=model.cfg.layers:
            raise ValueError('unread layer during semantic replay')
        a = monotonic()
        model.used.clear()
        model.modified.clear()
        series,x,_ = scenarios()
        with np.load(replays/size/'predictions.npz',allow_pickle=False) as z:
            np.testing.assert_array_equal(z['x'],x)
            _,heads,_ = model.forward(x)
            if len(model.used)!=len(model.tensors) or len(model.modified)!=model.cfg.layers:
                raise ValueError('unread layer during event replay')
            def actions(y):
                ok = x[len(series):,:,12:16]>0
                v = np.where(ok,y[len(series):],-np.inf)
                return np.argmax(np.concatenate([np.zeros_like(v[:,:,:1]),v],axis=-1),axis=-1)
            stats = dict(positions=math.prod(x.shape[:2]),head_max_abs={
                k:float(abs(heads[k]-z[k]).max()) for k in FAMILIES},
                new_brier=real_metrics(series,heads['PRED'])['brier'],
                old_brier=real_metrics(series,z['PRED'])['brier'],
                threshold_flips=int(((heads['PRED']>=.5)!=(z['PRED']>=.5)).sum()),
                different_actions=int((actions(heads['ACT'])!=actions(z['ACT'])).sum()))
        decoded_hash = sha256(values[:n].tobytes()).hexdigest()
        np.savez_compressed(target/'replay.npz',scores=raw,decoded=values,original=before,
                            control=blank,**heads)
        return dict(size=size,body=pin,query_seconds=a-timer,replay_seconds=monotonic()-a,
                    terms=n,untouched=32,control_nonzero=int(np.count_nonzero(blank)),
                    untouched_nonzero=int(np.count_nonzero(values[n:])),
                    expected_hash=model.m['lexicon_sha256'],decoded_hash=decoded_hash,
                    exact=decoded_hash==model.m['lexicon_sha256'],used=len(model.used),
                    edited_matrices=len(model.modified),legacy=stats,
                    min_response_spacing=float(np.diff(levels()).min()),
                    peak_distance_to_level=float(abs(raw[:,:,None]-levels()).min(axis=2).max()))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('models','installed','replays','pins','out'):
        p.add_argument(name,type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    for s in a.sizes:
        result = run(a.models,a.installed,a.replays,a.pins,s,a.out)
        print(json.dumps(result,allow_nan=False),flush=True)
