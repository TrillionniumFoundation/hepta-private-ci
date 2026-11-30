"""Check every raw score, split, sealed candidate digest, and paired subject comparison."""
import hashlib
import itertools
import json
from pathlib import Path
import sys
import numpy as np
from scipy.special import logsumexp


def verify(root):
    fs=json.loads((root/'seal.json').read_text())
    s=json.loads((root/'scores.json').read_text())
    if set(fs['dev_subjects']) & set(fs['train_subjects']):raise ValueError('subject leakage in fit')
    for name,h in fs['weights'].items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=h:raise ValueError(name)
    file=root/'held_logits.npz'
    assert hashlib.sha256(file.read_bytes()).hexdigest()==s['held_logits_sha256']
    z=np.load(file,allow_pickle=False);y=z['y'];u=z['subject'];subjects=sorted(set(u))
    assert len(y)==264 and list(subjects)==list(range(24,30))
    assert not set(u)&set(fs['train_subjects']+fs['dev_subjects'])
    arms=list(s['means']);per={}
    for arm in arms:
        groups=[]
        for seed in s['seeds']:
            a=z[f'{seed}_{arm}'];pred=a.argmax(1);m=s['per_seed'][str(seed)][arm]
            groups.append([np.mean(pred[u==id]==y[u==id]) for id in subjects])
            assert np.isclose(np.mean(logsumexp(a,axis=1)-a[np.arange(len(y)),y]),m['nll'],rtol=0,atol=1e-10)
            assert np.mean(pred==y)==m['accuracy']
            assert np.isclose(np.mean(groups[-1]),m['balanced_accuracy'],rtol=0,atol=1e-12)
        per[arm]=np.mean(groups,axis=0)
        assert np.isclose(np.mean(per[arm]),s['means'][arm]['balanced_accuracy'],rtol=0,atol=1e-12)
    pvals={}
    for arm,entry in s['primary'].items():
        d=per['supervised_american_put']-per[arm]
        ref=sum(abs(sum(sign*di for sign,di in zip(v,d)))>=abs(sum(d))-1e-12
                for v in itertools.product((-1,1),repeat=len(d)))/(2**len(d))
        assert np.max(np.abs(np.array(entry['deltas'])-d))<1e-12 and entry['p']==ref
        pvals[arm]=ref
    running=0
    for i,arm in enumerate(sorted(pvals,key=pvals.get)):
        running=max(running,min(1,pvals[arm]*(len(pvals)-i)))
        assert running==s['primary'][arm]['holm_p']
    return {'source_train_subjects':fs['train_subjects'],'source_dev_subjects':fs['dev_subjects'],'held_subjects':list(map(int,subjects)),
            'retained_held_clips':len(y),'recovered_prediction_arrays':len(arms)*len(s['seeds']),'sealed_original_members':len(fs['weights']),
            'independently_recomputed_holm_comparisons':len(pvals),'logits_sha256':s['held_logits_sha256']}


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1])),indent=2))
