"""Restrict edits to the first drive and read the signed physical response locally."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from time import monotonic

import numpy as np

from ..renewal_evidence_20261228.transfer import contexts
from .infer import (Installed,Reader,dct_basis,scan,linear,levels,ALPHABET,SIZES,
                    scenarios,real_metrics,CONTRAST,FAMILIES)


class Local(Installed):
    def weight(self,name):
        # Reuse the actual first installed F32 matrix. All later layers read
        # the unmodified parent chunks, including every later drive matrix.
        if name=='blocks.0.drive.weight':
            return super().weight(name)
        return Reader.weight(self,name)

    def probe(self,keys):
        d = self.cfg.width
        u = np.zeros((len(keys),1,32),np.float32)
        u[:,:,4:8] = 1
        h = linear(u,*self.pair('input_projection'))
        h += (math.sqrt(12*d)/8*dct_basis(d)[:,40+keys].T[:,None]).astype('<f4')
        z = h/np.sqrt((h*h).mean(axis=-1,keepdims=True)+self.cfg.rms_eps)
        t = [linear(z,*self.pair('blocks.0.'+k)) for k in ('drive','time')]
        boundary,_ = scan(*t)
        idx = np.arange(d)
        branch = (idx//2)%4
        time = np.where(idx%16<8,.9,.1)
        weight = (np.eye(4)[:,branch]*(1-2*(idx%2))*time/(2*CONTRAST*(d//16))).astype('<f4')
        out = boundary[:,0]@weight.T
        if not np.isfinite(out).all():
            raise ArithmeticError('invalid readout')
        closest = np.argmin(abs(out[:,:,None]-levels()),axis=-1)
        return out,ALPHABET[closest],weight


def retention(series,before,after):
    result = {}
    for k,p in [('parent',before),('local',after)]:
        result[k] = real_metrics(series,p)['brier']
    pp,qq = [np.concatenate([z[i,7:len(s['y'])-1,i%4] for i,s in enumerate(series)])
             for z in (before,after)]
    return dict(result,n=len(pp),max_abs=float(abs(pp-qq).max()),
                threshold_flips=int(np.sum((pp>=.5)!=(qq>=.5))))


def check(models,installed,saved,pins,size,out):
    timer = monotonic()
    pin = {r['size']:r['manifest'] for r in map(json.loads,pins.read_text().splitlines())}[size]
    with Local(models/size,installed/size,pin) as model:
        n = len(model.m['vocabulary'])
        values,decoded,weight = model.probe(np.arange(n+32))
        readout_count = len(model.used)
        model.used.clear()
        model.modified.clear()
        a = monotonic()
        streams,x,_ = scenarios()
        extra,real,_,_ = contexts()
        with np.load(saved/'corrected'/size/'predictions.npz',allow_pickle=False) as old:
            np.testing.assert_array_equal(x,old['x'])
            _,heads,_ = model.forward(x)
            def choose(y):
                mask = x[len(streams):,:,12:16]>0
                v = np.where(mask,y[len(streams):],-np.inf)
                return np.argmax(np.concatenate([np.zeros_like(v[:,:,:1]),v],axis=-1),axis=-1)
            changed = int((choose(heads['ACT'])!=choose(old['ACT'])).sum())
            delta = {k:float(abs(heads[k]-old[k]).max()) for k in FAMILIES}
            basic = retention(streams,old['PRED'],heads['PRED'])
        with np.load(saved/'transfer'/size/'replay.npz',allow_pickle=False) as other:
            _,control,_ = model.forward(real)
            further = retention(extra,other['dense'],control['PRED'])
        if len(model.used)!=len(model.tensors) or model.modified!={'blocks.0.drive.weight'}:
            raise ArithmeticError('unexpected layers')
        out.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(out/(size+'.npz'),weight=weight,scores=values,decoded=decoded,
                            transfer=control['PRED'],**heads)
        return dict(size=size,manifest=pin,query_seconds=a-timer,retention_seconds=monotonic()-a,
                    changed_coefficients=model.m['edited'][0]['changed'],local_readout=weight.size,
                    readout_sha256=sha256(weight.tobytes()).hexdigest(),probe_tensors=readout_count,
                    full_tensors=len(model.used),exact=sha256(decoded[:n].tobytes()).hexdigest()==model.m['lexicon_sha256'],
                    blank_nonzero=int(np.count_nonzero(decoded[n:])),
                    peak_distance_to_level=float(abs(values[:,:,None]-levels()).min(axis=2).max()),
                    head_max_abs=delta,actions_changed=changed,primary=basic,transfer=further)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('models','installed','saved','pins','out'):
        p.add_argument(name,type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    for s in a.sizes:
        print(json.dumps(check(a.models,a.installed,a.saved,a.pins,s,a.out),allow_nan=False),flush=True)
