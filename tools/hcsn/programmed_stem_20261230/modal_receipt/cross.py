"""Independent native voice replay and fixed, closed-set acoustic checks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from compile import build
import numpy as np
from modal_voice import Voice, score, parse, wav
from modal_voice.source import render
from hia_theta import _native_lerp
from voice_output import synthesis as old
import audio_cell

# Fixed segmentation and spectral feature routines from modal_voice/reference.py.
def downsample(raw):
    # Low pass to 3.8 kHz before moving candidate PCM to the 8 kHz probes.
    u = np.arange(-32, 33)
    kernel = np.sinc(.475*u) * np.hanning(len(u))
    pcm = np.convolve(raw.astype(float), kernel/kernel.sum(), 'same')[::2]
    return np.rint(np.clip(pcm, -32768, 32767)).astype('<i2')


def segments(raw):
    """No count, label, boundary or intended pause supplied. 16 kHz in."""
    frames = np.pad(raw.astype(float), (0, -len(raw) % 80)).reshape(-1, 80)
    hits = np.flatnonzero(np.mean(frames**2, axis=1) > 220**2)
    if not len(hits):
        return []
    words = np.split(hits, np.flatnonzero(np.diff(hits) > 17) + 1)
    return [(max(0, int(j[0])-2)*80, min(len(raw), int(j[-1]+3)*80)) for j in words]


def vector(v):
    """Twelve time bins, twenty-four log-band energies. Ignore total duration."""
    x = v.astype(float)
    x = np.pad(x, (80, 160))
    win = np.lib.stride_tricks.sliding_window_view(x, 200)[::40]
    power = np.mean(win**2, axis=1)
    repeated = np.flatnonzero(power >= power.max()*1.e-3)
    use = slice(repeated[0], repeated[-1]+1)
    freq = np.fft.rfftfreq(256, 1/8000)
    centers = 700*np.expm1(np.linspace(0, np.log1p(4000/700), 26))
    left, mid, right = [centers[u:u+24] for u in range(3)]
    band = np.maximum(0., np.minimum((freq[:, None] - left)/(mid-left),
                                     (right - freq[:, None])/(right-mid)))
    p = np.abs(np.fft.rfft(win[use]*np.hanning(200), 256))**2 @ band
    logp = np.log(np.maximum(p / p.max(), 1.e-5))
    h = logp - logp.mean(axis=1, keepdims=True)
    loud = np.log(np.maximum(power[use]/power.max(), 1.e-4))
    h = np.column_stack([h, 2*loud])
    grid = np.linspace(0, len(h), 13)[:, None]
    ticks = np.arange(len(h))
    a = np.maximum(0., np.minimum(ticks+1, grid[1:]) - np.maximum(ticks, grid[:-1]))
    v = ((a / a.sum(axis=1, keepdims=True)) @ h).ravel()
    return v / np.linalg.norm(v)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--audio-root', type=Path, default=Path(__file__).resolve().parents[1])
    folder = cli.parse_args().audio_root
    audio_cell.WEIGHTS = folder/'audio_weights.json'
    audio_cell.LOCK = folder/'AUDIO_LOCK.json'
    assert sha256(audio_cell.WEIGHTS.read_bytes()).hexdigest() == 'e1f166207acf5fbe44a047f0bada30e8a35b2bc25dff188b2c6d14bdbe7c4150'
    assert sha256(audio_cell.LOCK.read_bytes()).hexdigest() == '9ab426fbcd064e432ebdc8c3a9b9f48ee8543e9d0a4f9c751ae710ea5fa68d61'
    trials = []
    results = json.loads(subprocess.check_output(
        ['node', str(Path(__file__).resolve().parent/'verify.mjs'), '--voice']))
    parent = Voice()
    old_weights, weights = build()
    old_scores = score(old_weights, range(128)) > 0
    new_scores = score(weights, range(128)) > 0
    changed = np.flatnonzero((old_scores != new_scores).any(axis=(1, 2)))
    assert set(changed) == set(map(ord, '@.+~=!%'))
    refs = np.stack([vector(old._render(i, stateful=False)) for i in range(10)])
    out = dict(unchangedColumns=128-len(changed), wavMatches=0, originalMatches=0,
               cues=0, lerpCalls=0, isolatedDigits=0, embeddedDigits=0,
               embeddedCorrect=0, embeddedErrorCounts={}, equalSegmentCount=0)
    for result in results:
        code = result['code']
        plan = parse(score(weights, list(map(ord, code))))
        pcm, calls = render(plan, _native_lerp())
        rendered = wav(pcm)
        assert sha256(rendered).hexdigest() == result['sha256']
        assert calls == result['calls']
        out['lerpCalls'] += calls
        out['wavMatches'] += 1
        if code.isdigit():
            assert parent.spell(code) == rendered
            out['originalMatches'] += 1
        if len(segments(pcm)) == len(code):
            out['equalSegmentCount'] += 1
        offset = 0
        for i, (unit, token, cue) in enumerate(zip(plan, code, result['cues'], strict=True)):
            start = offset + (1920 if i else 0)
            offset = start + (30+sum(length for _, length in unit))*16
            assert cue == dict(start=start, end=offset, token=token)
            out['cues'] += 1
            if token.isdigit():
                sound = downsample(pcm[start:offset])
                if len(code) == 1 or not code.isdigit():
                    trials.append((sound, int(token), 'single' if len(code) == 1 else 'phrase'))
                probe = vector(sound)
                pick = str(int(np.argmax(refs@probe)))
                if len(code) == 1:
                    out['isolatedDigits'] += int(pick == token)
                elif not code.isdigit():
                    out['embeddedDigits'] += 1
                    if pick == token:
                        out['embeddedCorrect'] += 1
                    else:
                        key = token+'->'+pick
                        counts = out['embeddedErrorCounts']
                        counts[key] = counts.get(key, 0)+1
        assert offset == len(pcm)
    n = len(trials)
    x = np.zeros((n, 4096), np.float32)
    sizes = np.array([len(v) for v, _, _ in trials], np.int32)
    assert max(sizes) <= x.shape[1]
    for j, (signal, _, _) in enumerate(trials):
        x[j, :len(signal)] = signal / 32768.
    observed = np.argmax(audio_cell.logits(x, sizes, 'full'), axis=1)
    for tag in ('single', 'phrase'):
        hits, errors = 0, {}
        for (_, target, kind), label in zip(trials, observed, strict=True):
            if kind == tag:
                if target == label:
                    hits += 1
                else:
                    code = f'{target}->{label}'
                    errors[code] = errors.get(code, 0)+1
        out['audioCell_'+tag] = dict(correct=hits, errors=errors)
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
