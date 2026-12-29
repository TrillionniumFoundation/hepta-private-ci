"""Only already scored development files and the previously scored transfer files."""
from pathlib import Path
import json
import argparse
import numpy as np
from local import (HERE,TRANSFER,GROUPS,check_ledger,frozen,verified,development,
                   trajectory,model,need)

GROUP_NAMES=('development',*GROUPS)


def streams(dev,cache):
    check_ledger(HERE,HERE/'DESIGN.sha256')
    check_ledger(TRANSFER,TRANSFER/'RESULTS.sha256')
    roster=frozen()['groups']
    for row,blocks in development(dev):
        yield 'development',row['blob'],blocks
    for name in GROUPS:
        for row in roster[name]['files']:
            blocks=verified(cache,row)
            order=np.argsort(row['positions'])
            yield name,row['blob'],[blocks[j] for j in order]


def build(dev,cache,temporary):
    weights,receipt=model()
    temporary.mkdir(exist_ok=False)
    for i,(group,blob,blocks) in enumerate(streams(dev,cache)):
        labels,scores=zip(*(trajectory(b,weights) for b in blocks))
        # This temporary object contains per-step derivatives and is never distributed.
        with (temporary/f'{i:02}.npz').open('xb') as fp:
            np.savez(fp,group=group,blob=blob,roles=np.stack(labels),p=np.stack(scores))
        if (i+1)%10==0:print('processed',i+1,flush=True)
    need(i==50,'all 51 files')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dev',type=Path)
    p.add_argument('cache',type=Path)
    p.add_argument('temporary',type=Path)
    a=p.parse_args()
    build(a.dev,a.cache,a.temporary)
