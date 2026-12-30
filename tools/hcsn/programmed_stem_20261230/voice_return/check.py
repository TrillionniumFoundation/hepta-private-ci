"""Replay synthetic digit diagnostics. No audio files or external requests."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
LOCK = '75df74e4b52c3d7971d34b68767279e8c3d42a387bd697cd75fa26665b07ef5b'


def require(flag):
    if not flag:
        raise ValueError('voice_return replay mismatch')


def verify():
    raw = (HERE / 'LOCK.json').read_bytes()
    require(sha256(raw).hexdigest() == LOCK)
    lock = json.loads(raw)
    for name, digest in lock['files'].items():
        require(sha256((ENGINE / name).read_bytes()).hexdigest() == digest)
    return lock


def conditions():
    speeds = (.94, 1.06)
    pitches = (.92, 1.08)
    snrs = (20, 30)
    return ([(s, 1., None) for s in speeds] + [(1., p, None) for p in pitches] +
            [(1., 1., n) for n in snrs] + list(product(speeds, pitches, snrs)))


def add_noise(pcm, db, seed):
    x = pcm.astype(np.float64)
    noise = np.random.Generator(np.random.PCG64(seed)).standard_normal(len(x))
    rms = lambda a: np.sqrt(np.mean(a * a))
    noise *= rms(x) / (10. ** (db / 20) * rms(noise))
    z = np.rint(x + noise)
    out = np.clip(z, -32768, 32767)
    return out.astype('<i2'), int(np.count_nonzero(z != out))


def development():
    from voice_return.model import _make
    from voice_return.edits import TRIALS
    from audio_v2 import transfer
    cases = [(0, d) for d in range(10)] + [(k, d) for k in TRIALS for d in TRIALS[k]]
    points = [(1., 1.), (1., .98), (1., 1.02), (.98, 1.), (1.02, 1.)]
    waves = [_make(d, speed=s, pitch=p, trial=k) for k, d in cases for s, p in points]
    x = np.zeros((len(waves), 4096), np.float32)
    lengths = np.array(list(map(len, waves)), np.int32)
    for i, w in enumerate(waves):
        x[i, :len(w)] = w.astype(np.float32) / 32768.
    z = transfer.logits(x, lengths).reshape(len(cases), len(points), 10)
    rows = []
    for (k, d), scores in zip(cases, z, strict=True):
        gap = scores[:, d] - np.max(np.delete(scores, d, axis=1), axis=1)
        rows.append([k, d, int(np.sum(gap > 0)), round(float(gap[0]), 6),
                     round(float(gap.min()), 6)])
    return dict(order=['manual_trial', 'digit', 'positive_of_5', 'clean_gap', 'minimum_gap'],
                points_speed_pitch=points, rows=rows, comparisons=len(waves))


def common_pitch(digit):
    """Revert contour, independently reconstruct source and check the factored renderer."""
    from voice_return.model import _apply, render, src
    cfg = src._parameters()
    original = cfg['pitch_hz']
    parts = _apply(cfg, digit, None)
    edge = ('sil', cfg['edge_ms'])
    tr = src._trajectory([edge] + parts + [edge], cfg)
    amp = src._envelope(tr[:, 4:6], cfg)
    noise = src._turbulence(tr[:, 6], tr[:, 7], cfg['seed'])
    width = cfg['edge_ms'] * 8
    fade = np.sin(np.linspace(0, np.pi / 2, width))**2
    def synth():
        voiced = src._voiced(np.linspace(0, 1, len(tr), endpoint=False), tr[:, :4], cfg, 1.)
        x = voiced * amp[:, 0] + noise * amp[:, 1]
        x[:width] *= fade
        x[-width:] *= fade[::-1]
        x = .15 * np.diff(x, prepend=0.) + x
        x[-1] = 0.
        return np.rint(x / np.max(abs(x)) * cfg['pcm_peak']).astype('<i2')
    require(np.array_equal(synth(), render(digit)))
    cfg['pitch_hz'] = original
    return synth()


def run():
    lock = verify()
    from run_stem import Offline, Record
    from voice_return.model import render, _make
    from voice_return.edits import CHOSEN
    from voice_output import synthesize
    m = Offline('balanced')
    require(m.models['voice'] == lock['reader'])
    require({str(k): v for k, v in CHOSEN.items()} == lock['chosen'])
    dev = development()
    for bad in (-1, 10, True, False, 'one', 1., None, [4], np.array([0])):
        try:
            render(bad)
        except ValueError:
            continue
        raise ValueError('invalid input accepted')

    def read(items):
        if not items:
            return dict(n=0, correct=0, missed=[])
        for _, wave in items:
            require(wave.ndim == 1 and wave.dtype == np.dtype('<i2') and 200 <= len(wave) <= 4096)
        result = m.observe([Record(voice=x) for _, x in items])
        require(all(set(r) == {'voice'} and r['voice']['model'] == lock['reader'] for r in result))
        missed = [d for (d, _), r in zip(items, result, strict=True) if r['voice']['leader'] != d]
        return dict(n=len(items), correct=len(items) - len(missed), missed=missed)

    base = [synthesize(d) for d in range(10)]
    edited = [render(d) for d in range(10)]
    for d, x in enumerate(edited):
        require(np.array_equal(_make(d, original=True), base[d]))
        require(np.array_equal(x, render(d)) and not np.shares_memory(x, render(d)))
        require(x[0] == x[-1] == 0 and np.max(abs(x.astype(int))) == 27000)
        require(np.array_equal(x, base[d]) == (d not in CHOSEN))
    controls = {
        'original': read(list(enumerate(base))),
        'edited': read(list(enumerate(edited))),
        'edited_reverse': read([(d, x[::-1].copy()) for d, x in enumerate(edited)]),
        'edited_without_recurrent_envelope': read([(d, _make(d, stateful=False)) for d in range(10)]),
        'edited_common_pitch': read([(d, common_pitch(d)) for d in range(10)])
    }
    # Verify unbatched, ordinary single-record reads as well.
    for d, a in enumerate(edited):
        require((read([(d, a)])['correct'] == 0) == (d in controls['edited']['missed']))
    summaries = {}
    for name in ('original', 'edited'):
        rows = []
        for j, (speed, pitch, snr) in enumerate(conditions()):
            items, overflow, clipped = [], 0, 0
            for d in range(10):
                try:
                    x = _make(d, original=(name == 'original'), speed=speed, pitch=pitch)
                except OverflowError:
                    overflow += 1
                    continue
                if snr is not None:
                    x, n = add_noise(x, snr, 20261230 + 10*j + d)
                    clipped += n
                items.append((d, x))
            rows.append(dict(speed=speed, pitch=pitch, snr_db=snr, overflow=overflow,
                             clipped_samples=clipped, **read(items)))
        require(len(rows) == 14)
        totals = {k: sum(row[k] for row in rows)
                  for k in ('n', 'correct', 'overflow', 'clipped_samples')}
        require(totals['n'] + totals['overflow'] == 140)
        summaries[name] = dict(totals=totals, rows=rows)
    require(verify() == lock)
    return dict(lock=LOCK, development=dev, reader=lock['reader'], numpy=np.__version__,
                controls=controls, holdout=summaries, rejected_inputs=9, changed_digits=sorted(CHOSEN),
                edited_lengths=list(map(len, edited)), observed_individual=10, human_ratings=0,
                files_with_recordings=0, authority='DENY_ALL', native_sample_rate=8000)


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
