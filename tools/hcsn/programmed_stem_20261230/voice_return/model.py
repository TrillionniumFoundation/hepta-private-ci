"""Fixed English digit source-filter renderer. Never loads a recognizer or recording."""
from .edits import TRIALS, CHOSEN

import numpy as np
from voice_output import synthesis as src


def _check(digit):
    if type(digit) is not int or not 0 <= digit < 10:
        raise ValueError("one integer digit required")


def _make(digit, *, speed=1.0, pitch=1.0, original=False, trial=None, stateful=True):
    _check(digit)
    if not (.94 <= speed <= 1.06 and .92 <= pitch <= 1.08):
        raise ValueError("outside declared synthesis domain")
    cfg = src._parameters()
    parts = cfg['segments_ms'][digit] if original else _apply(cfg, digit, trial)
    timed = [(k, max(1, round(ms / (4*speed))) * 4) for k, ms in parts]
    edge = ('sil', cfg['edge_ms'])
    traj = src._trajectory([edge, *timed, edge], cfg)
    if not 200 <= len(traj) <= 4096:
        raise OverflowError('digit duration outside sensor domain')
    clock = np.arange(len(traj), dtype=float) * (1.0 / len(traj))
    amp = src._envelope(traj[:, 4:6], cfg) if stateful else traj[:, 4:6]
    v = src._voiced(clock, traj[:, :4], cfg, pitch)
    n = src._turbulence(traj[:, 6], traj[:, 7], cfg['seed'])
    wave = v * amp[:, 0] + n * amp[:, 1]
    width = cfg['edge_ms'] * src.RATE // 1000
    fade = np.sin(np.linspace(0, np.pi/2, width))**2
    wave[:width] *= fade
    wave[-width:] *= fade[::-1]
    wave += .15 * np.diff(wave, prepend=0.)
    wave[-1] = 0.
    peak = np.max(np.abs(wave))
    if not np.isfinite(peak) or peak <= 1e-9:
        raise ArithmeticError('nonfinite or silent voice')
    return np.rint(wave / peak * cfg['pcm_peak']).astype('<i2')


def render(digit):
    """Synthesize one anonymous English digit as 8 kHz mono signed int16."""
    return _make(digit)

def _apply(cfg, digit, trial):
    choice = CHOSEN.get(digit, 0) if trial is None else trial
    edits = TRIALS.get(choice, {})
    if digit not in edits:
        return cfg["segments_ms"][digit]
    parts, phones, *acoustics = edits[digit]
    if acoustics:
        cfg.update(acoustics[0])
    for name, patch in phones.items():
        if isinstance(patch,tuple):
            source,patch = patch
            cfg["phones"][name] = cfg["phones"][source].copy()
        for column,value in patch.items():
            cfg["phones"][name][column] = value
    return parts
