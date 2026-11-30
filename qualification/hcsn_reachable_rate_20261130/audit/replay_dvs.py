"""Independently recover every primary DVS contrast from the sealed score archive."""
import argparse
import hashlib
import io
import itertools
import json
import zipfile
from pathlib import Path

import numpy as np


def replay(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != 'a642f8f832c51ad6a169d46b9d7ac47ff546092f3f1f5d4140088eb39d6cf039':
        raise ValueError('unexpected GitHub artifact digest')
    with zipfile.ZipFile(path) as archive:
        expected = json.loads(archive.read('RESULTS.json'))
        arrays = np.load(io.BytesIO(archive.read('held_logits.npz')),allow_pickle=False)
        test = json.loads(archive.read('test.json'))
    y, subjects = arrays['y'], arrays['subjects']
    ids = sorted(set(subjects))
    if not (len(y) == 264 and len(ids) == 6 and len(set(arrays['ids'])) == len(y)):
        raise ValueError('invalid held identities')
    means, by_subject, comparisons = {}, {}, {}
    for arm in ('credit_loss','american_put','off','lif','attention','ridge'):
        rows = []
        for seed in (71,137,263):
            scores=arrays[f's{seed}_{arm}'].astype(np.float64)
            scores -= np.max(scores,axis=1,keepdims=True)
            hit = np.argmax(scores,axis=1) == y
            subject_accuracy = [hit[subjects==person].mean() for person in ids]
            nll = np.mean(np.log(np.exp(scores).sum(axis=1))-scores[np.arange(len(y)),y])
            rows.append((np.mean(hit), np.mean(subject_accuracy), nll, subject_accuracy))
        means[arm] = dict(zip(['accuracy','subject_balanced_accuracy','nll'],
                             (float(np.mean([row[i] for row in rows])) for i in range(3))))
        by_subject[arm]=np.mean([row[3] for row in rows],axis=0)
        for key, v in means[arm].items():
            if not np.isclose(v,expected['mean'][arm][key],rtol=0,atol=1e-8):
                raise ValueError((arm,key,v,expected['mean'][arm][key]))
    for arm in means:
        if arm == 'american_put':
            continue
        d=by_subject['american_put']-by_subject[arm]
        null=np.array([np.abs(np.mean(d*sign)) for sign in itertools.product([-1,1],repeat=6)])
        p=np.mean(null>=abs(d.mean())-1e-12)
        comparisons[arm]={'difference':float(d.mean()),'exact_p':float(p)}
    adjusted=0
    for i,arm in enumerate(sorted(comparisons,key=lambda a:comparisons[a]['exact_p'])):
        c=comparisons[arm]
        adjusted=max(adjusted,min(1,(len(comparisons)-i)*c['exact_p']))
        c['holm_p']=adjusted
        if not np.isclose(adjusted,expected['pairwise'][arm]['holm_p']):
            raise ValueError((arm,adjusted))
    return {'run_id':46329600657,'artifact_id':15336844461,'clips':len(y),'subjects':len(ids),'readouts':18,'subject_balanced_seed_mean':means,'put_minus_comparator':comparisons,'held_real_events':test['events']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    print(json.dumps(replay(parser.parse_args().archive),indent=2))
