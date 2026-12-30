"""Resolve only the development choice. No held-out utterances are sent to ASR."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

D = Path(__file__).resolve().parent
sys.path[:0] = [str(D.parent), str(D)]
from protocol import OLD, PAIRS, PLANS, Trial, measure, Factory, safe, gain, rank, compare
from modal_words import scores


def run(path):
    parent = Trial('parent')
    ref_scores = scores(parent._weights, range(128))
    j = parent._ids['maybe']
    scales = ['__init__.py', 'protocol.py', 'fresh_ear.py', 'develop.py', 'verify.py', 'PLAN_ZH.md']
    pins = {f:sha256((D/f).read_bytes()).hexdigest() for f in scales}
    factory = Factory(path)
    try:
        before = measure(factory, parent, PAIRS, OLD, 'dry')
        history = json.loads((D.parent/'modal_words/FRESH.json').read_bytes())
        for key in ('phrases','words'):
            assert before['heard'][key] == history['scopes'][key]['main']['heard'][14:28]
        records = {}
        for i, name in enumerate(PLANS):
            child = Trial(name)
            weights = child._weights
            assert np.flatnonzero((weights != parent._weights).any(axis=(0,1))).tolist() == [j]
            changed = int((weights != parent._weights).sum())
            score = scores(weights, range(128))
            bits = np.count_nonzero((score > 0) != (ref_scores > 0), axis=(1,2))
            assert np.flatnonzero(bits).tolist() == [j] and np.min(abs(score)) > .94
            actual = measure(factory, child, PAIRS, OLD, 'dry')
            diff = {scope:compare(PAIRS, before['heard'][scope], actual['heard'][scope]) for scope in OLD}
            records[name] = dict(head=child.head, changed_f32=changed, changed_bits=int(bits[j]),
                                 media=actual, changes=diff, eligible=safe(diff) and gain(diff) > 0,
                                 ranking=rank(diff, changed, i))
        good = [k for k, v in records.items() if v['eligible']]
        selected = max(good or list(records), key=lambda x:records[x]['ranking'])
        return dict(pins=pins, labels=PAIRS, parent=before, variants=records, selected=selected,
                    development_ok=bool(good), decoder_starts=factory.calls)
    finally:
        factory.close()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    print(json.dumps(run(sys.argv[1]), sort_keys=True, indent=2))
