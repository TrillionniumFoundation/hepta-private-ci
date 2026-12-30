"""Post-hoc readout only. No synthesis, pronunciation or head changes."""
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import check
import reference as ref
from modal_voice import Voice


def novel():
    r = random.Random(548350)
    for i in range(48):
        sounds = list('TVPZ') + r.choices('ABCDEFGHIKLMNORSUWXY', k=3)
        r.shuffle(sounds)
        yield ''.join(sounds[:3]) + ' ' + ''.join(sounds[3:])


def band_vote(raw, letter):
    """Use previously discarded high frequencies in the initial frication."""
    if letter not in 'PV':
        return letter
    # At most 25 ms of the initial stop or 60 ms of the voiced fricative.
    active = np.flatnonzero(np.abs(raw.astype(float)) > 450)
    if not len(active):
        return letter
    i = active[0]
    x = raw[i:i+(400 if letter == 'P' else 960)].astype(float)
    power = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1024))**2
    total = power[128:].sum()
    if total > 0 and power[256:].sum() > .45 * total:
        return 'T' if letter == 'P' else 'Z'
    return letter


def both(raw, refs):
    old, new = '', ''
    last = None
    for a, b in ref.segments(raw):
        if last is not None and a-last > 16*270:
            old += ' '
            new += ' '
        fragment = raw[a:b]
        picked = ref.classify(ref.downsample(fragment), refs)[0]
        old += picked
        new += band_vote(fragment, picked)
        last = b
    return old, new


def test(texts, voice, refs, choices):
    r = np.random.Generator(np.random.PCG64(23034))
    counts = {str(level):dict(rows=0, primary=0, extra_band=0, gained=0, lost=0, count_ok=0)
              for level in choices}
    digest = sha256()
    for text in texts:
        d = voice.spell(text)
        digest.update(len(d).to_bytes(4,'big') + d)
        clean = check.inspect(d)
        for level in choices:
            x = clean if not level else (clean.astype(np.int32) + r.integers(
                -level, level+1, len(clean), dtype=np.int32)).astype('<i2')
            old, new = both(x, refs)
            a, b = old == text.upper(), new == text.upper()
            h = counts[str(level)]
            h['rows'] += 1
            h['primary'] += a
            h['extra_band'] += b
            h['gained'] += b and not a
            h['lost'] += a and not b
            h['count_ok'] += len(old.replace(' ', '')) == len(text.replace(' ', ''))
    return dict(trials=counts, clean_media=digest.hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    for name, pin in check.PINS.items():
        assert sha256((HERE/name).read_bytes()).hexdigest() == pin
    original = json.loads((HERE/'RESULTS.json').read_bytes())
    fresh = list(novel())
    assert len(set(fresh)) == 48 and set(fresh).isdisjoint(check.panel())
    voice = Voice()
    refs = ref.references()
    prior = test(check.panel(), voice, refs, (0,))
    assert prior['clean_media'] == original['stream']['total_hash']
    assert prior['trials']['0']['primary'] == original['stream']['exact_uppercase']
    other = test(fresh, voice, refs, (0, 140, 750))
    print(json.dumps(dict(prior=prior, focused=other), sort_keys=True, indent=2))
