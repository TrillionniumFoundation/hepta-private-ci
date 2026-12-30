"""Frozen synthetic-only experiment, no audio or named-speaker data files."""
import base64
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import random
import sys
import wave

import numpy as np

D = Path(__file__).resolve().parent
sys.path[:0] = [str(D.parent), str(D)]
import build
import reference as ref
from modal_voice import Voice, symbols, parse, score, wav
from modal_voice.source import render, unit, Q

PINS = {
    '__init__.py':'fdd84bb65679132a4d816b8442365dfc96586473c325434086cbd20654e275d4',
    'source.py':'7c170c5a064a555f3e5da0fa4ad513fdf82eba51625c68d986bf94b22ed891cd',
    'HEAD.json':'574151d62333329c2421235e438d8d8283389184fa40cda5eccaed103b63c5de',
    'build.py':'355f5b52eff1a3bb1f67ced5182aaa890934e3d4758e45d8fbcf949a678857ab',
    'reference.py':'49e219c15fd3cd7e0c6a68a0a7eb89d0ebadc851c7bc17ca3dcdca57d93e3e14',
    '../audio_weights.json':'e1f166207acf5fbe44a047f0bada30e8a35b2bc25dff188b2c6d14bdbe7c4150',
    '../audio_v2/weights.json':'abde07fd88913db6bc2459eee7b308e75138da07ff5c097a8687f893f9437e9b',
    '../voice_output/WEIGHTS.json':'7050469a43f02c0bd22ddf3035505bd586731fe685eb96cf180c9911d7fe9a2c',
}


def via_integer(a, b, t):
    return (a*(Q-t) + b*t) // Q


def inspect(raw):
    with wave.open(BytesIO(raw), 'rb') as w:
        assert w.getparams()[:3] == (1, 2, 16000)
        pcm = np.frombuffer(w.readframes(w.getnframes()), '<i2')
    assert pcm[0] == pcm[-1] == 0
    assert np.max(np.abs(pcm.astype(int))) == 26500
    return pcm


def reject_call(fn, arg):
    try:
        fn(arg)
    except ValueError:
        return 1
    raise AssertionError('accepted invalid sample')


def panel():
    rng = random.Random(983362)
    out = ['Mira Lake', 'Amber Crown', 'Novi-Z7', 'Q Q', 'X'*40, '19 48']
    for _ in range(24):
        def word():
            return ''.join(rng.choice('bcdfghjklmnprstvwxyz') + rng.choice('aeiou')
                           for _ in range(rng.randrange(1, 4))).capitalize()
        out.append(word() + ' ' + word())
    assert len(set(out)) == len(out)
    return out


def measure(voice, refs):
    labels = ref.LABELS
    signals = {}
    calls = 0
    for c in labels:
        acoustic = inspect(voice.spell(c))
        plan = parse(score(voice._weights, symbols(c)))
        assert plan == build.direct(c)
        target = plan[0]
        main, n = unit(target, voice._lerp, final=True)
        calls += n
        assert np.array_equal(main, acoustic)
        duplicate, _ = unit(target, via_integer, final=True)
        assert np.array_equal(duplicate, main)
        variants = dict(primary=main, reverse=main[::-1],
                        hold=unit(target, voice._lerp, final=True, hold=True)[0],
                        reverse_phones=unit(target[::-1], voice._lerp, final=True)[0],
                        higher=unit(target, voice._lerp, final=True, pitch=1.10)[0],
                        lower=unit(target, voice._lerp, final=True, pitch=.90)[0])
        for name, data in variants.items():
            signals.setdefault(name, {})[c] = ref.downsample(data)
    cross = {}
    digits = {}
    for name, group in signals.items():
        orders = [ref.classify(group[c], refs) for c in labels]
        ranks = [row.index(c) + 1 for c, row in zip(labels, orders)]
        cross[name] = dict(top1=ranks.count(1), top3=sum(i <= 3 for i in ranks),
                           letters=ranks[:26].count(1), digits=ranks[26:36].count(1),
                           dash=ranks[-1] == 1,
                           predicted=''.join(o[0] for o in orders))
        digits[name] = ref.graded_digits([group[str(i)] for i in range(10)])
    digits['legacy_direct'] = ref.graded_digits([ref.harmonic(str(i)) for i in range(10)])
    return dict(order=labels, acoustic_rank=cross, digit_readers=digits, native_calls=calls)


def names(voice, refs):
    digest = sha256()
    cases = []
    samples = 0
    calls = 0
    for text in panel():
        raw = voice.spell(text)
        pcm = inspect(raw)
        target, count = render(build.direct(text), via_integer)
        assert np.array_equal(target, pcm)
        calls += count
        samples += len(pcm)
        digest.update(len(raw).to_bytes(4, 'big') + raw)
        heard = ref.listen(pcm, refs)
        cases.append(dict(input=text, decoded=heard))
    ok = sum(d['input'].upper() == d['decoded'] for d in cases)
    matched_count = sum(len(d['input'].replace(' ','')) == len(d['decoded'].replace(' ',''))
                        for d in cases)
    return dict(entered=len(cases), direct_equal=len(cases), same_sound_count=matched_count,
                exact_uppercase=ok, samples=samples, native_calls_per_replay=calls,
                total_hash=digest.hexdigest(), cases=cases)


def edits(voice):
    t = build.targets()
    head = build.compile_head(t)
    assert head.tobytes() == voice._weights.tobytes()
    src, dest = map(ord, 'BD')
    target = t.transpose(2, 1, 0)
    base = score(head, range(128))
    assert np.min(base*target) > .94
    skip = score(head, range(128), reset=True)
    wrong = np.count_nonzero(skip*target <= 0)
    assert wrong > 0
    # Replace only the pronunciation of B. No lexical or rendering edits.
    replacement = t.copy()
    replacement[:, :, src] = t[:, :, dest]
    child = build.compile_head(replacement)
    assert np.flatnonzero((child != head).any(axis=(0,1))).tolist() == [src]
    assert np.min(score(child, range(128))*replacement.transpose(2,1,0)) > .94
    changed_f32 = int((child != head).sum())
    receipt = head[:, :, src].copy()
    moved = kept = 0
    trials = ['Bavi 8','Nebi', 'Boba', 'BB', 'B-d', 'Amber Crown',
              'Mira Lake','Davi 8','Q8 9','D','A-P','Lome']
    for name in trials:
        seq = parse(score(child, symbols(name)))
        modified = wav(render(seq, voice._lerp)[0])
        expected = name.upper().replace('B', 'D')
        assert modified == voice.spell(expected)
        changed = modified != voice.spell(name)
        assert changed == ('B' in name.upper())
        moved += changed
        kept += not changed
    child[:, :, src] = receipt
    assert child.tobytes() == head.tobytes()
    return dict(control_bits=t.size, output_f32_bytes=head.nbytes, table_packed_bytes=t.size//8,
                reset_wrong_bits=int(wrong), column_edit_f32=changed_f32,
                changed_as_requested=moved, retained_unchanged=kept, rollback=True,
                other_changed_control_bits=0)


def interface(voice):
    examples = ['Mira Lake', 'Amber Crown']
    records = []
    for text in examples:
        r = dict(answer=text, status='hypothesis', authority='DENY_ALL', external_actions=0)
        a = voice.from_answer(r)
        b = voice.from_answer(r, payload=True)
        raw = base64.b64decode(b.pop('base64'), validate=True)
        assert a == b and raw == voice.spell(text)
        assert sha256(raw).hexdigest() == a['digest']
        records.append(a)
    bad = [None, '', ' ', 'A ', ' A', 'A  B', 'a'*41, '青贝', 'é', 'A\nB', 27]
    errors = sum(reject_call(voice.spell, s) for s in bad)
    for patch in [dict(status='declined'), dict(status='conflict'), dict(authority='ALLOW'),
                  dict(external_actions=1), dict(external_actions=False), dict(answer=None)]:
        errors += reject_call(voice.from_answer, r | patch)
    return dict(invalid_rejected=errors, valid=records)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    for key, expected in PINS.items():
        assert sha256((D/key).read_bytes()).hexdigest() == expected
    voice = Voice()
    refs = ref.references()
    report = dict(interface=interface(voice), edits=edits(voice), single=measure(voice, refs),
                  stream=names(voice, refs), human_listeners=0, training_steps=0)
    print(json.dumps(report, sort_keys=True, indent=2))
