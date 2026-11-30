"""Independently select dev minima, reload checkpoints, and recompute all primary metrics."""
import argparse
from pathlib import Path
import hashlib
import json
import numpy as np
from scipy.special import logsumexp
import torch
import controls as c

def check(ref, labels):
    z=np.array(ref['logits'])
    np.testing.assert_array_equal(ref['labels'],labels)
    err=abs(float(np.mean(logsumexp(z,axis=1)-z[np.arange(len(labels)),labels]))-ref['nll'])
    assert err<1e-10
    confusion=np.zeros((4,4),dtype=int);np.add.at(confusion,(labels,z.argmax(1)),1)
    assert ref['confusion']==confusion.tolist() and confusion.trace()==ref['correct']
    return err

def main():
    p=argparse.ArgumentParser()
    for name in ('train','test','out'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    xy=c.old.get_data(a.train,a.test);labels=xy[2][1].numpy()
    seals=json.loads((a.out/'seal.json').read_text())
    assert len(seals)==10
    rows=[];errors=[]
    for sealed in seals:
        seed,arm=sealed['seed'],sealed['arm'];name=f'{seed}-{arm}'
        fit=json.loads((a.out/(name+'-selection.json')).read_text())
        held=json.loads((a.out/(name+'-held.json')).read_text())
        if arm=='ridge':
            for key in ['ridge','ridge12']:
                choice=fit['choices'][key];met=held[key];errors.append(check(met,labels))
                dev=[r for r in fit['dev'] if key=='ridge12' or r['scale']==4]
                best=min(dev,key=lambda x:(x['dev']['nll'],x['lam'],x['scale']))
                assert len(dev)==choice['candidates'] and best['lam']==choice['ridge'] and best['scale']==choice['scale']
                f=a.out/(key+'.npz');assert hashlib.sha256(f.read_bytes()).hexdigest()==choice['sha256']
                v=np.load(f);z=v['scale']*((c.features(xy[2][0])-v['mu'])/v['sd']@v['W']+v['intercept'])
                assert np.array_equal(z,met['logits'])
                rows.append(dict(arm=key,seed=0,selected_lambda=best['lam'],selected_scale=best['scale'],
                                 nll=met['nll'],correct=met['correct'],class_correct=np.array(met['confusion']).diagonal().tolist(),
                                 fit_dev_process_seconds=sealed['process_seconds'],fit_and_dev_seconds=fit['fit_and_dev_seconds']))
            continue
        checks=fit['checks']
        step=min(checks,key=lambda x:(checks[x]['dev']['nll'],int(x)))
        assert int(step)==sealed['selected']==held['selected']
        for k,r in checks.items():
            file=a.out/f'{name}-{k}.pt'
            assert hashlib.sha256(file.read_bytes()).hexdigest()==sealed['digests'][k]==r['sha256']
        net=c.model(arm,seed).eval()
        for k,ref in held['outcomes'].items():
            errors.append(check(ref,labels))
            net.load_state_dict(torch.load(a.out/f'{name}-{k}.pt',weights_only=True))
            with torch.no_grad():z=net(xy[2][0]).numpy()
            assert np.array_equal(z,ref['logits'])
        met=held['outcomes'][step]
        rows.append(dict(arm=arm,seed=seed,selected=int(step),n_params=fit['n_params'],
                         correct=met['correct'],nll=met['nll'],class_correct=np.array(met['confusion']).diagonal().tolist(),
                         train_to_step=checks[step]['fit_seconds'],all_384_optim_seconds=fit['optim_seconds'],
                         fit_dev_process_seconds=sealed['process_seconds']))
    return dict(rows=rows,max_independent_score_error=max(errors),replayed_held_logits='exact')
if __name__=='__main__':print(json.dumps(main(),indent=2))
