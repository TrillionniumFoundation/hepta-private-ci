"""Second, explicitly post-hoc series. Keep first-round files unchanged."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

D = Path(__file__).resolve().parent
sys.path[:0] = [str(D.parent), str(D)]
from protocol import HELD, NEW, Trial, PLANS, Factory, compare, safe
from modal_words.tract import speech
import develop

JOIN = {
    'link': 'M:65:21 EY:105:33 B:20:11 IY:110:13',
    'small_stop': 'M:95:21 EY:85:33 IH:25:23 sil:10:00 B:15:11 IY:95:22',
    'brisk': 'M:80:11 EY:80:33 IH:35:23 sil:20:00 B:20:10 IY:85:12',
    'labial': 'M:85:11 EY:100:23 IY:30:12 M:25:01 B:15:00 IY:105:12',
    'extended_m': 'M:140:31 EY:125:33 IH:55:23 sil:35:00 B:35:20 IY:125:22',
    'tied': 'M:90:21 EY:80:33 IH:20:22 B:40:11 IY:90:12',
    'lift': 'M:85:21 EH:65:33 EY:65:23 B:20:11 IY:110:12',
}


def shifted(child, label, condition):
    units, question = child._plan('Maybe '+label+'.')
    if condition == 'pitch':
        return speech(units, question, child._lerp, pitch=.94, rate=1.04)[0]
    if condition != 'echo':
        raise ValueError('unknown condition')
    src = speech(units, question, child._lerp)[0].astype(float)
    echo = src.copy()
    echo[496:] += .21 * src[:-496]
    return np.rint(echo*(26900 / np.max(abs(echo)))).astype('<i2')


def confirm(root, pins):
    raw = (D/'JOIN_DEV.json').read_bytes()
    dev = json.loads(raw)
    assert dev['stage_pins'] == pins
    for file, pin in dev['pins'].items():
        assert sha256((D/file).read_bytes()).hexdigest() == pin
    child = Trial(dev['selected'])
    assert child.head == dev['variants'][dev['selected']]['head']
    parent = Trial('parent')
    labels = HELD[24:60]
    factory = Factory(root)
    results = {}
    try:
        for mode in ('pitch','echo'):
            data = {}
            for who, engine in [('parent',parent),('child',child)]:
                digest = sha256()
                out = {key:[] for key in NEW}
                for text in labels:
                    v = shifted(engine, text, mode)
                    digest.update(sha256(v.tobytes()).digest())
                    for key in NEW:
                        out[key].append(factory.listen(key,v))
                data[who] = dict(heard=out, pcm_digest=digest.hexdigest())
            data['changes'] = {key:compare(labels, data['parent']['heard'][key],
                                     data['child']['heard'][key]) for key in NEW}
            results[mode] = data
    finally:
        factory.close()
    def net(scope, metric):
        return sum(x['changes'][scope]['new'][metric] - x['changes'][scope]['old'][metric]
                   for x in results.values())
    conditions = dict(development=dev['development_ok'],
                      retained=all(safe(r['changes']) for r in results.values()),
                      words_marker=net('words','marker') > 0, pairs_exact=net('pairs','exact') > 0)
    assert child.rollback()._weights.tobytes() == parent._weights.tobytes()
    return dict(dev_sha256=sha256(raw).hexdigest(), labels=labels, conditions=results,
                gate=conditions, selected=dev['selected'], decoder_starts=factory.calls,
                release=dev['selected'] if all(conditions.values()) else 'parent')


def main(root, branch):
    pins = {f:sha256((D/f).read_bytes()).hexdigest() for f in
            ('JOIN_ZH.md','joined.py','DEVELOPMENT.json')}
    # Temporary catalog for this run. Restore the first family even on error.
    before = PLANS.copy()
    try:
        PLANS.clear()
        PLANS.update(JOIN)
        if branch == 'dev':
            data = develop.run(root)
            assert data['parent'] == json.loads((D/'DEVELOPMENT.json').read_bytes())['parent']
            return dict(stage_pins=pins, **data)
        if branch == 'hold':
            return confirm(root, pins)
        raise ValueError('expected dev or hold')
    finally:
        PLANS.clear()
        PLANS.update(before)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    print(json.dumps(main(sys.argv[1], sys.argv[2]), sort_keys=True, indent=2))
