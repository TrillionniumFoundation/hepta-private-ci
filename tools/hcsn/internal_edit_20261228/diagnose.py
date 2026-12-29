"""Audit stored task decisions and sequential replays. No optimization."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from ..renewal_evidence_20261228.evaluate import scenarios
from ..semantic_stem_20261228.score_clinc import scores
from ..semantic_stem_20261228.fields import compile_field
from .weights import SIZES


def analyze(root,run,tests,size):
    with np.load(root/'semantic'/(size+'.npz'),allow_pickle=False) as f:
        frozen = f['predictions'][-1]
    with np.load(root/'semantic/controls.npz',allow_pickle=False) as f:
        direct = f['sum'][-1]
    outcome = {}
    for arm in ('full','local'):
        data = json.loads((run/(size+'-'+arm+'.json')).read_bytes())
        main = np.array(data.pop('actions'),dtype=np.int8)
        simple = np.array(data.pop('lexical'),dtype=np.int8)
        outcome[arm] = dict(data,score=scores(tests,main.tolist()),direct=scores(tests,simple.tolist()),
                            changed=int((main!=frozen).sum()),direct_changed=int((simple!=direct).sum()),
                            decision_sha256=sha256(main.tobytes()).hexdigest())
    with np.load(root/'corrected'/size/'predictions.npz',allow_pickle=False) as f:
        orig = f['PRED']
    panel = scenarios()[0]
    def active(tensor):
        return np.concatenate([tensor[i,7:len(s['y'])-1,i%4] for i,s in enumerate(panel)])
    vocab,edits = compile_field()
    expected = edits.cumsum(axis=0)
    for arm,path in [('full',root/'internal_results'/size/'replay.npz'),
                     ('local',root/'local_results'/(size+'.npz'))]:
        with np.load(path,allow_pickle=False) as f:
            d = f['decoded']
            if d.shape!=(len(vocab)+32,4):
                raise ValueError('unexpected address count')
            sel = active(f['PRED'])
            outcome[arm].update(primary_n=len(sel),primary_class_flips=int(
                                ((sel>=.5)!=(active(orig)>=.5)).sum()),
                                wrong_values=int((d[:len(vocab)]!=expected[-1]).sum()),
                                blank_leakage=int(np.count_nonzero(d[len(vocab):])))
    journal = root/'supplement/journals'/(size+'.npz')
    with np.load(journal,allow_pickle=False) as f:
        data = f['values']
        np.testing.assert_array_equal(data[:,:len(vocab)],expected)
        np.testing.assert_array_equal(data[:,len(vocab):],0.)
        outcome['journal'] = dict(file_sha256=sha256(journal.read_bytes()).hexdigest(),
                decoded_sha256=sha256(data.tobytes()).hexdigest(),prefixes=len(data),
                unchanged_nonzero=int(((expected[1:]==expected[:-1]) & (expected[:-1]!=0)).sum()),
                unchanged_empty=int(((expected[1:]==0) & (expected[:-1]==0)).sum()),
                newly_written=int((expected[1:]!=expected[:-1]).sum()),
                skip_or_spurious_changes=0)
    return outcome


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('run',type=Path)
    p.add_argument('tests',type=Path)
    p.add_argument('sizes',nargs='+',choices=SIZES)
    a = p.parse_args()
    print(json.dumps({s:analyze(a.root,a.run,a.tests,s) for s in a.sizes},indent=2))
