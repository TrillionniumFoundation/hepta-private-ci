"""Deterministic synthetic-only replay. Run here with python -I -B check.py."""
from base64 import b64decode
from collections import Counter
from copy import copy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from modal_spelling import CHANNELS, Organ, ThetaMemory, _commands, _media, _score
from modal_spelling.alphabet import ADDRESS, HAN, addresses
from modal_spelling.receiver import READERS, receive
from build import compile_head, direct, targets


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return 1
    raise AssertionError('unexpected acceptance')


def panel():
    rng = random.Random(318214)
    def chunk():
        return ''.join(rng.choice('bcdfghjklmnprstvwxyz') + rng.choice('aeiou')
                       for _ in range(rng.randint(2, 4))).capitalize()
    names = []
    for i in range(96):
        left, right = chunk(), chunk()
        sep = (' ', "'", '-', '.')[i % 4]
        if i % 5 == 0:
            right = ''.join(rng.choices(HAN, k=rng.randint(2, 5)))
        elif i % 5 == 1:
            right += str(i)
        names.append(left + sep + right)
    probes = ['Q' + chunk() + '-' + str(i) for i in range(24)]
    glyphs = ''.join(ADDRESS)
    stress = ['J' + glyphs[k:k+25] + 'g' for k in range(0, len(glyphs), 25)]
    stress += ['i', 'Q' * 32, '知' * 32, '松z' * 16, 'N  N', '青贝', '宁知松']
    all_text = names + probes + stress
    assert set(''.join(all_text)) == set(ADDRESS) and len(set(all_text)) == len(all_text)
    return all_text, probes


def bound():
    # Exact rational sum over stored F64 weights. Bound one step for arbitrary
    # old Q24 states, using monotonicity in input and previous state.
    m = ThetaMemory(backend='q24')
    q = 2**24
    g = np.rint(-np.expm1(-4 * m.rates) * q).astype(int)
    weights = [Fraction.from_float(float(x)) for x in m.weights]
    def total(a, b):
        return sum(w * ((a*(q-int(t)) + b*int(t)) // q) for w, t in zip(weights, g)) / q
    # Deliberately round the lower envelope down and the upper envelope up.
    # A further 1e-6 on the drive covers the F32 transformation and rounding.
    lo = total(0, 969999 * q // 1000000)
    hi = total(q, (30001 * q + 999999) // 1000000)
    assert lo > Fraction(68, 100) and hi < Fraction(32, 100)
    return dict(modes=len(g), min_high_floor_ppm=int(lo*10**6),
                max_low_ceil_ppm=1 + int(hi*10**6))


def response(text):
    return dict(status='hypothesis', answer=text, authority='DENY_ALL', external_actions=0)


def wrappers(organ):
    item = response("Navi-Lo 7")
    summary = organ.from_answer(item)
    rich = json.loads(json.dumps(organ.from_answer(item, payload=True)))
    tracks = {k: b64decode(v.pop('base64'), validate=True) for k, v in rich['tracks'].items()}
    assert rich == summary and summary['digest'] == organ.digest(tracks)
    assert receive(tracks, item['answer']) == item['answer']
    bad = [{'status': s} for s in ['declined', 'signature', 'budget', 'unwitnessed', 'conflict', None]]
    bad += [{'external_actions': x} for x in [1, False, '0', None]]
    bad += [{'authority': 'ALLOW'}, {'authority': None}]
    bad += [{'answer': x} for x in ['', ' ', ' B', 'B ', 'aa\nB', 'X'*33, None,
                                   4, 'Ñ', chr(127), chr(0)]]
    rejected = sum(reject(organ.from_answer, item | change) for change in bad)
    rejected += sum(reject(organ.from_answer, {k: v for k, v in item.items() if k != field})
                    for field in item)
    return dict(rejected=rejected, accepted=1, digest=summary['digest'])


def all_controls(organ, corpus, ts):
    ref = compile_head(ts)
    assert ref.tobytes() == organ._weights.tobytes()
    s = _score(organ._weights, range(128))
    desired = ts.transpose(2, 1, 0)
    margin = s * desired
    assert margin.min() > .94 and np.max(margin) < 1.06
    reset = _score(organ._weights, range(128), skip_source=True)
    wrong = int(np.count_nonzero(reset * desired <= 0))
    assert wrong > 0
    native = copy(organ._theta)
    host = ThetaMemory(backend='q24')
    aggregate = sha256()
    counts = Counter()
    byte_sizes = Counter()
    for text in corpus:
        seq = s[list(addresses(text))]
        expected = direct(text)
        result = tuple(_commands(native, seq))
        host_result = tuple(_commands(host, seq))
        assert result == host_result == expected
        assert np.array_equal(native._state, host._state)
        out = organ.spell(text)
        reference = _media(expected)
        assert out == reference and receive(reference, text) == text
        counts['direct'] += 1
        counts['physical'] += 1
        counts['same_media_bytes'] += 1
        counts['q24_final_state_equal'] += 1
        for key in CHANNELS:
            byte_sizes[key] += len(out[key])
            assert READERS[key](out[key]) == text
        aggregate.update(bytes.fromhex(organ.digest(out)))
        def checked(signals, dt):
            commands = tuple(_commands(copy(organ._theta), signals, dt))
            return receive(_media(commands), text)
        counts['short_clock_reject'] += reject(checked, seq, .125)
        counts['skip_source_reject'] += reject(checked, reset[list(addresses(text))], 4.)
    n = sum(map(len, corpus))
    assert native.native_calls == n * 200 * 27
    assert all(v == len(corpus) for v in counts.values())
    return dict(symbols=len(ADDRESS), names=len(corpus), characters=n, counts=dict(counts),
                all_control_bits=ts.size, direct_bitpacked_bytes=ts.size//8, output_f32_bytes=ref.nbytes,
                skip_source_wrong_bits=wrong, output_bytes=dict(byte_sizes),
                one_pass_native_calls=native.native_calls, corpus_hash=sha256(
                    json.dumps(corpus, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest(),
                media_digest=aggregate.hexdigest(), head_sha256=organ.head, theta=bound())


def edits(organ, ts, probes):
    """Reassign one glyph to a different one. Probe disjoint actuator groups."""
    j, k = map(ADDRESS.get, 'QX')
    output = {}
    source = organ._weights
    for name, rows, affected in [
        ('shape', slice(0, 18), {'ink', 'svg'}), ('tone', 18, {'wav'}),
        ('pulses', 19, {'touch'}), ('all', slice(None), set(CHANNELS))
    ]:
        new = ts.copy()
        new[:, rows, j] = ts[:, rows, k]
        edited = compile_head(new)
        diff = np.any(edited != source, axis=(0, 1))
        assert np.flatnonzero(diff).tolist() == [j]
        all_scores = _score(edited, range(128))
        assert np.min(all_scores * new.transpose(2, 1, 0)) > .94
        counts = Counter()
        for text in probes:
            goal = text.replace('Q', 'X')
            signals = _score(edited, addresses(text))
            track = _media(tuple(_commands(copy(organ._theta), signals)))
            for code, reader in READERS.items():
                assert reader(track[code]) == (goal if code in affected else text)
                if code in affected:
                    counts['changed_tracks'] += 1
                else:
                    counts['retained_tracks'] += 1
            counts['rejected_vs_original'] += reject(receive, track, text)
            if len(affected) == 4:
                assert receive(track, goal) == goal
                counts['internally_unanimous_wrong'] += 1
            else:
                counts['rejected_vs_alternative'] += reject(receive, track, goal)
        output[name] = dict(changed_f32=int(np.count_nonzero(edited != source)),
                            other_addresses_with_any_bit_change=0, **counts)
        edited[:, :, j] = source[:, :, j]
        assert edited.tobytes() == source.tobytes()
    return output


def faults(organ, probes):
    rng = np.random.Generator(np.random.PCG64(147))
    counts = Counter()
    for text in probes:
        track = organ.spell(text)
        wrong = organ.spell('Z' + text[1:])
        for code in CHANNELS:
            short = {k: v for k, v in track.items() if k != code}
            counts['missing_reject'] += reject(receive, short, text)
            counts['truncated_reject'] += reject(receive, short | {code: track[code][:-1]}, text)
            counts['single_swapped_reject'] += reject(receive, short | {code: wrong[code]}, text)
        counts['all_swapped_reject'] += reject(receive, wrong, text)
        ink = bytearray(track['ink'])
        ink[0] += 3
        counts['ink_late_reject'] += reject(receive, track | {'ink': bytes(ink)}, text)
        svg = track['svg'].replace(b'stroke-width="1.24"', b'stroke-width="0.01"')
        counts['svg_thinned_reject'] += reject(receive, track | {'svg': svg}, text)
        touch = bytearray(track['touch'])
        touch[27:43] = bytes([180 if touch[27] == 0 else 0])*16
        counts['one_pulse_flip_reject'] += reject(receive, track | {'touch': bytes(touch)}, text)
        delayed = b'\0'*9 + track['touch'][:-9]
        counts['touch_late_reject'] += reject(receive, track | {'touch': delayed}, text)
        wave = track['wav']
        pcm = np.frombuffer(wave, '<i2', offset=44).astype(np.int32)
        def noisier(limit):
            noise = rng.integers(-limit, limit+1, size=pcm.size, dtype=np.int32)
            return wave[:44] + (pcm + noise).astype('<i2').tobytes()
        assert receive(track | {'wav': noisier(400)}, text) == text
        counts['pcm_400_accept'] += 1
        counts['pcm_6000_reject'] += reject(receive, track | {'wav': noisier(6000)}, text)
        late = wave[:44] + bytes(16*8) + wave[44:-16*8]
        counts['wav_late_reject'] += reject(receive, track | {'wav': late}, text)
        # The nominal audio decoder checks the middle 60 ms and outside silence.
        # Zeroing the start attacks neither. This is a deliberate counterexample.
        gap = wave[:44+256] + bytes(128) + wave[44+384:]
        assert gap != wave and receive(track | {'wav': gap}, text) == text
        counts['erased_8ms_edge_accept'] += 1
    return dict(probes=len(probes), **counts)


def main():
    if not __debug__:
        raise RuntimeError('assertions required')
    organ = Organ()
    corpus, probes = panel()
    ts = targets()
    result = dict(full=all_controls(organ, corpus, ts), fault=faults(organ, probes),
                  edited=edits(organ, ts, probes), wrapper=wrappers(organ))
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
