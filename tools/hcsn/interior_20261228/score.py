"""Read labels only for scoring an already materialized set of predictions."""
import argparse
import json
from pathlib import Path

import numpy as np
from field import require,dig,file_hash
from route import EXPERIMENTS,reg
from tools.hcsn.intent77_20261228.field import features,decide
from tools.hcsn.intent77_20261228.evaluate import acquire,stats,GAP


def differences(primary,reference,y):
    left,margin=decide(primary)
    right,other=decide(reference)
    left=left[:,0]
    right=right[:,0]
    switched=left!=right
    own=(left==y)&switched
    their=(right==y)&switched
    errors=np.max(abs(primary-reference),axis=1)
    return dict(changed=int(switched.sum()),changed_reference_clear=int((switched&(other>GAP)).sum()),
                changed_both_clear=int((switched&(other>GAP)&(margin>GAP)).sum()),
                gained=int(own.sum()),lost=int(their.sum()),
                different_vectors=int(np.count_nonzero(errors)),
                max_error=float(errors.max()),mean_max_error=float(errors.mean()),
                coordinate_rmse=float(np.mean((primary-reference)**2)**.5))


def score(args):
    record=reg(args)
    traj=json.loads((args.report/'TRAJECTORY.json').read_bytes())
    require(traj['model']==record['edited'] and
            traj['script']==file_hash(Path(__file__).with_name('route.py')) and
            traj['probe']==file_hash(Path(__file__).with_name('probe.py')),'program')
    with np.load(args.archive,allow_pickle=False) as f:
        scores={k:f[k] for k in f.files}
    require(set(scores)==set(EXPERIMENTS)|{'first','compact'} and
            {k:dig(v) for k,v in scores.items()}==traj['score_sha256'],'score archive')
    names,queries,y=acquire(args.data)
    require(dig(features(queries))==traj['inputs'] and len(y)==3080,'input provenance')
    baseline=json.loads((args.repo/'research/hcsn_intent77_20261228/scored.json').read_bytes())
    rows={k:stats(y,v) for k,v in scores.items()}
    require(rows['first']==baseline['summary']['0.1B'] and
            rows['compact']==baseline['summary']['compact'],'first and compact regeneration')
    diffs={k:differences(scores['full'],v,y) for k,v in scores.items() if k!='full'}
    return dict(scores=rows,full_vs=diffs,script=file_hash(Path(__file__)),
                trajectory=file_hash(args.report/'TRAJECTORY.json'),features=traj['inputs'],
                gap=GAP,classes=len(names),primary='full',
                beats_first=rows['full']['correct']>rows['first']['correct'],
                beats_compact=rows['full']['correct']>rows['compact']['correct'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('repo','report','data','archive'):
        p.add_argument(key,type=Path)
    print(json.dumps(score(p.parse_args()),indent=2,allow_nan=False,sort_keys=True))
