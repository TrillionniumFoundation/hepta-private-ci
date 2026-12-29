"""Post-hoc empirical ceilings for functions of the frozen four-bin signal alone."""
import json
from pathlib import Path
import sys

import numpy as np

from .score_sequence import intake


def bound(group,truth):
    keys,inv = np.unique(group,return_inverse=True)
    counts = np.zeros((len(keys),5),dtype=np.int64)
    np.add.at(counts,(inv,truth),1)
    mixed = (counts!=0).sum(axis=1)>1
    mode = counts.max(axis=1)
    return dict(patterns=len(keys),mixed=int(mixed.sum()),rows_in_mixed=int(counts[mixed].sum()),
                unavoidable_errors=int(len(truth)-mode.sum()),
                max_accuracy=float(mode.sum()/len(truth)),
                max_macro_recall=float((counts/counts.sum(axis=0)).max(axis=1).sum()/5),
                largest_equivalence_class=counts[counts.sum(axis=1).argmax()].tolist())


def calculate(root,out):
    manifest = json.loads((root/'manifest.json').read_bytes())
    truth = intake(root,'gold.json',manifest)
    with np.load(out/'1B.npz',allow_pickle=False) as z:
        index = z['indices']
        return {str(k):bound(index[k],truth) for k in range(0,61,10)}


if __name__=='__main__':
    print(json.dumps(calculate(*map(Path,sys.argv[1:])),indent=2,allow_nan=False))
