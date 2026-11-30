"""Certify sealed transfer weight integrity and scores, with paired record-level descriptions."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

def read(p):return json.loads(p.read_text())

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    p.add_argument('--result',type=Path,required=True);a=p.parse_args()
    seal=read(a.out/'seal.json');clocks=read(a.out/'score-clocks.json')
    assert len(seal)==len(clocks)==19
    rows=[];acc={};loss={};labels=None;max_error=0.
    for info in seal:
        seed,arm=info['seed'],info['arm']
        name=f'{seed}-{arm}';file=a.out/(name+('.npz' if arm=='ridge' else '.pt'))
        assert hashlib.sha256(file.read_bytes()).hexdigest()==info['sha256']
        f=read(a.out/(name+'-fit.json'));h=read(a.out/(name+'-score.json'))
        def risk(q):return q.get('dev',q)['nll']
        options=[(risk(v),float(k)) for k,v in f['checks'].items()]
        assert min(options)[1]==info['selected']
        z,y=np.array(h['logits']),np.array(h['labels'])
        assert z.shape==(152,4) and np.isfinite(z).all()
        if labels is None:labels=y
        assert np.array_equal(y,labels)
        chi=(z.argmax(1)==y);cross=np.logaddexp.reduce(z,axis=1)-z[np.arange(len(y)),y]
        acc[seed,arm]=chi.astype(float);loss[seed,arm]=cross
        max_error=max(max_error,abs(float(cross.mean())-h['nll']))
        cm=np.bincount(4*y+z.argmax(1),minlength=16).reshape(4,4)
        assert np.array_equal(cm,h['confusion']) and h['correct']==chi.sum()
        r=cm.diagonal()/cm.sum(1)
        assert h['gate']==bool(chi.mean()>=.75 and r.min()>=.5)
        score_sec=next(v['process_seconds'] for v in clocks if (v['seed'],v['arm'])==(seed,arm))
        rows.append(dict(seed=seed,arm=arm,selected=info['selected'],correct=int(chi.sum()),nll=float(cross.mean()),
                      recall=r.tolist(),macro=float(r.mean()),confusion=cm.tolist(),gate=h['gate'],
                      fit_dev_seconds=info['process_seconds'],cold_score_seconds=score_sec))
    for s in (41,83,127):
        bat=[x['batch_digest'] for x in seal if x['arm'] in ('banded','cache','small','wide','lif') and x['seed']==s]
        assert len(bat)==5 and len(set(bat))==1
    assert max_error<1e-12
    # The three runs use the identical records. Average seed contributions per record before resampling.
    rng=np.random.default_rng(290835);inds=np.concatenate([rng.choice(np.flatnonzero(labels==k),
        size=(10000,(labels==k).sum()),replace=True) for k in range(4)],axis=1)
    paired=[]
    for arm in ('cache','lif','small','wide','ridge','random'):
        for metric,values in [('accuracy',acc),('nll',loss)]:
            diff=np.stack([values[s,'banded']-values[0 if arm=='ridge' else s,arm] for s in (41,83,127)]).mean(0)
            draws=diff[inds].mean(1)
            paired.append(dict(comparator=arm,metric=metric,mean_banded_minus_comparator=float(diff.mean()),
                               stratified_record_percentiles_025_975=np.quantile(draws,[.025,.975]).tolist()))
    result=dict(rows=rows,held_class_count=np.bincount(labels).tolist(),paired=paired,
        audit=read(a.out/'0-ridge-fit.json')['audit'],max_independent_nll_error=max_error,
        note='Intervals condition on the trained seeds and class totals, recording exchangeability assumed. No subject IDs.')
    a.result.write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
