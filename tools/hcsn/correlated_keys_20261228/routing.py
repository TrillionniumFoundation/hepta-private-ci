"""Post-hoc functional test. Compare the decoded table to the currently intended one."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import csr_matrix

from ..semantic_stem_20261228.fields import compile_field,decide
from ..internal_edit_20261228.route import matches
from ..internal_edit_20261228.weights import DRIVE,ALPHABET,SIZES
from ..semantic_stem_20261228.score_sequence import intake


def panel(root,vocab):
    manifest = json.loads((root/'manifest.json').read_bytes())
    requests = intake(root,'requests.json',manifest)
    gold = intake(root,'gold.json',manifest)
    table = {v:j for j,v in enumerate(vocab)}
    length = max(len(v.split()) for v in vocab)
    indices,rows = [],[0]
    for text in requests:
        for phrase,b in set(matches(text,table,length)):
            indices.append(phrase)
        rows.append(len(indices))
    x = csr_matrix((np.ones(len(indices)),indices,rows),shape=(len(requests),len(vocab)))
    return x,gold


def report(root,repaired):
    vocab,writes = compile_field()
    x,gold = panel(root,vocab)
    def action(coefficients):
        return decide(x@coefficients,1.,.5)
    baseline = action(writes.sum(0))
    results = {}
    for size in SIZES:
        with np.load(repaired/(size+'.npz'),allow_pickle=False) as z:
            src = ALPHABET[np.searchsorted(DRIVE,z['source'])]
            replacement = ALPHABET[np.searchsorted(DRIVE,z['revised'])]
            np.testing.assert_array_equal(src,writes.sum(0))
            hot = z['order'][:64]
            unaffected = np.asarray(x[:,hot].sum(axis=1)==0).ravel()
            profiles = {}
            for arm in ('coupled','old_value','dual'):
                points = []
                for t,decoded in enumerate(z[arm]):
                    expected = action(src if t%2 else replacement)
                    read = action(ALPHABET[decoded])
                    wrong = read!=expected
                    points.append(dict(step=(t+1)*64,wrong=int(wrong.sum()),
                                  changed_by_design=int((baseline!=expected).sum()),
                                  collateral=int((wrong&unaffected).sum()),
                                  regression_vs_original=int((wrong & (baseline==gold) & (read!=gold)).sum())
                                      if t%2 else None,
                                  original_correct=int((read==gold).sum()) if t%2 else None))
                profiles[arm] = points
            results[size] = dict(original_correct=int((baseline==gold).sum()),
                              requests_without_edited_terms=int(unaffected.sum()),
                              queries=len(gold),hash=sha256(baseline.tobytes()).hexdigest(),arms=profiles)
    return results


if __name__=='__main__':
    print(json.dumps(report(*map(Path,sys.argv[1:])),indent=2,allow_nan=False))
