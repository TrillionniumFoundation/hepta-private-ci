"""Evaluate all primary panel rows before reporting any ranking."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

import numpy as np

from .controller import propose
from ..internal_edit_20261228.local import Local
from ..internal_edit_20261228.weights import SIZES
from ..renewal_evidence_20261228.program import encode


def inputs(panel):
    y = np.zeros((len(panel),128,4),np.float32)
    allow = np.zeros_like(y)
    for i,stream in enumerate(panel):
        vals = np.array(stream['y'])
        if (not np.isin(vals,[0,1]).all() or not 48<=len(vals)<=128 or
                len(set(stream['run_ids']))!=len(vals) or
                stream['t']!=sorted(set(stream['t'])) or len(stream['t'])!=len(vals)):
            raise ValueError('invalid series')
        y[i,:len(vals),i%4] = 2*vals-1
        allow[i,:,i%4] = 1
    return encode(y,abs(y),np.zeros_like(y),allow)


def evaluate(h,pred,mem,learn,panel):
    scores = []
    weights,offsets,probability = [],[],[]
    forecasts = {}
    for i,series in enumerate(panel):
        y = np.array(series['y'],int)
        lane = i%4
        prior,p,b,prob = propose(y[:-1],h[i,:len(y)-1],mem[lane],learn[lane])
        prior['unmodified'] = pred[i,:len(y)-1,lane]
        prior['mean_unseen'] = np.full(len(y)-1,y[:8].mean())
        weights.append(p)
        offsets.append(b)
        probability.append(prob)
        truth = y[8:]
        score = {}
        for name,all_p in prior.items():
            v = all_p[7:].clip(0,1)
            if not np.isfinite(v).all() or v.shape!=truth.shape:
                raise ValueError('forecast')
            forecasts.setdefault(name,[]).append(v)
            score[name] = float(np.mean((v-truth)**2))
        scores.append(dict(repo=series['repo'],workflow=series['workflow'],n=len(truth),
                           stem_mass=float(prob[7:].sum(axis=1).mean()),loss=score))
    all_scores = {name:np.concatenate(v) for name,v in forecasts.items()}
    return scores,dict(weight=np.concatenate(weights),bias=np.concatenate(offsets),
                       mass=np.concatenate(probability),**all_scores)


def summary(scores):
    out = {}
    repos = sorted({s['repo'] for s in scores})
    n = sum(s['n'] for s in scores)
    for name in scores[0]['loss']:
        def cluster(repo,k):
            return float(np.mean([s['loss'][k] for s in scores if s['repo']==repo]))
        x = np.array([cluster(repo,name) for repo in repos])
        y = np.array([cluster(repo,'inside') for repo in repos])
        d = y-x
        out[name] = dict(pooled=sum(s['n']*s['loss'][name] for s in scores)/n,
                         stream_mean=float(np.mean([s['loss'][name] for s in scores])),
                         repository_mean=float(x.mean()),inside_minus=float(d.mean()),
                         inside_wins=int((d < -1e-10).sum()),inside_losses=int((d>1e-10).sum()),
                         leave_one_out=[float((d.sum()-v)/(len(d)-1)) for v in d] if len(d)>1 else [])
    return dict(repos=repos,n=n,methods=out,streams=scores)


def run(models,installed,ledger,panel_path,output,size):
    panel = json.loads(panel_path.read_bytes())
    x = inputs(panel)
    t = monotonic()
    pin = {r['size']:r['manifest'] for r in map(json.loads,ledger.read_text().splitlines())}[size]
    with Local(models/size,installed/size,pin) as m:
        h,heads,_ = m.forward(x)
        if m.used!=set(m.tensors) or m.modified!={'blocks.0.drive.weight'}:
            raise ValueError('incomplete local path')
        mem,learn = (m.weight('heads.'+k+'.weight') for k in ('MEM','LEARN'))
        scores,a = evaluate(h,heads['PRED'],mem,learn,panel)
        info = summary(scores)
        a.update(h=h,mem=mem,learn=learn,base= heads['PRED'])
        info.update(parent=m.identity,pin=pin,size=size,positions=int(np.prod(x.shape[:2])),
                    seconds=monotonic()-t,parameters_per_edit=m.cfg.width+1,
                    proposals=len(a['weight']),paired_max=float(abs(a['inside']-a['outside']).max()),
                    panel=sha256(panel_path.read_bytes()).hexdigest(),
                    outputs={k:sha256(v.tobytes()).hexdigest() for k,v in a.items()})
        np.savez_compressed(output/(size+'.npz'),**a)
        (output/(size+'.json')).write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')
        print(size,len(panel),len(info['repos']),info['n'],info['methods']['inside']['repository_mean'],
              info['seconds'],flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for n in ['models','installed','pins','panel','out']:
        p.add_argument(n,type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    for size in a.sizes:
        run(a.models,a.installed,a.pins,a.panel,a.out,size)
