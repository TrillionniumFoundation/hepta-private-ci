"""Fixed split and retention test. Uses the same ear for every pronunciation."""
from hashlib import sha256
from pathlib import Path
import numpy as np
from modal_words.ear import PAIRS
from modal_words.tract import speech
from modal_words.assess import distance
from modal_prosody import Trial, PLANS
from modal_prosody.fresh_ear import Factory

ROOT = Path(__file__).resolve().parent
STARTS = sorted({x.split()[0] for x in PAIRS})
ENDS = sorted({x.split()[1] for x in PAIRS})
HELD = sorted((a+' '+b for a in STARTS for b in ENDS if a+' '+b not in PAIRS),
              key=lambda x: sha256(('prosody-1/'+x).encode()).digest())
STRESS = list(PAIRS) + HELD[:24]
OLD = ['phrases','pairs','words']
NEW = ['pairs','words']


def make(voice, label, condition):
    words, ask = voice._plan('Maybe '+label+'.')
    rate = {'dry':1., 'slow':.9, 'fast_noise':1.10}[condition]
    pcm, count = speech(words, ask, voice._lerp, rate=rate)
    assert count > 0
    if condition == 'fast_noise':
        seed = int.from_bytes(sha256(('noise-1/'+label).encode()).digest()[:8], 'big')
        noise = np.random.Generator(np.random.PCG64(seed)).integers(
            -380, 381, len(pcm), dtype=np.int32)
        pcm = (pcm.astype(np.int32)+noise).astype('<i2')
    return pcm


def measure(factory, voice, names, scopes, condition):
    results = {key:[] for key in scopes}
    digest = sha256()
    for name in names:
        pcm = make(voice, name, condition)
        digest.update(len(pcm).to_bytes(4, 'big')+pcm.tobytes())
        for key in scopes:
            results[key].append(factory.listen(key, pcm))
    return dict(stream=digest.hexdigest(), heard=results)


def flags(pair, text):
    words = text.split()
    return dict(marker=words[:1] == ['maybe'], exact=text == 'maybe '+pair,
                bare=text == pair, suffix=words[-2:] == pair.split(), empty=not text)


def totals(names, pred):
    assert len(names) == len(pred)
    rows = [flags(a,b) for a,b in zip(names,pred)]
    out = {k:sum(x[k] for x in rows) for k in rows[0]}
    out['word_edits'] = sum(distance(['maybe'] + n.split(), a.split()) for n, a in zip(names,pred))
    return out


def compare(names, parent, child):
    paired = [(flags(n, x), flags(n, y)) for n,x,y in zip(names, parent, child, strict=True)]
    return dict(old=totals(names, parent), new=totals(names, child),
                lost_exact=sum(x['exact'] and not y['exact'] for x,y in paired),
                lost_marker=sum(x['marker'] and not y['marker'] for x,y in paired),
                new_bare=sum(not x['bare'] and y['bare'] for x,y in paired),
                gained_exact=sum(not x['exact'] and y['exact'] for x,y in paired),
                gained_marker=sum(not x['marker'] and y['marker'] for x,y in paired))


def safe(diff):
    return not any(r['lost_exact'] or r['lost_marker'] or r['new_bare'] for r in diff.values())


def gain(diff):
    return sum(r['gained_exact'] + r['gained_marker'] for r in diff.values())


def rank(diff, change_count, index):
    return [diff['words']['new']['marker'], diff['pairs']['new']['exact'],
            diff['phrases']['new']['exact'], diff['words']['new']['exact'],
            -sum(r['new']['word_edits'] for r in diff.values()), -change_count, -index]


def decision(dev, results):
    clean = results['dry']['changes']
    tests = dict(development=dev['development_ok'],
                 all_pairs_retained=all(safe(v['changes']) for v in results.values()),
                 clean_pairs_better=clean['pairs']['new']['exact'] > clean['pairs']['old']['exact'],
                 clean_word_marker_better=clean['words']['new']['marker'] > clean['words']['old']['marker'])
    return dict(tests=tests, release=dev['selected'] if all(tests.values()) else 'parent')
