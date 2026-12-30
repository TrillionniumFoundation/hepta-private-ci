"""Signal-only tests. No imports from generator or classifier."""
import numpy as np


def fundamental(y):
    """Difference-function pitch of the most energetic 80 ms window."""
    width = 640
    frames = np.lib.stride_tricks.sliding_window_view(y, width)[::32]
    x = frames[np.argmax((frames*frames).mean(1))]
    d = np.array([np.square(x[k:]-x[:-k]).mean() for k in range(1, 128)])
    y = np.r_[1., d*np.arange(1., 128.)/(1.e-18+d.cumsum())]
    troughs = np.flatnonzero((y[1:-1] <= y[:-2]) & (y[1:-1] < y[2:]))+1
    candidates = [k for k in troughs if 26 <= k <= 120 and y[k] < .19]
    if not candidates:
        return 0.
    k = candidates[0]
    frac = .5*(y[k-1]-y[k+1])/(y[k-1]+y[k+1]-2*y[k])
    return float(8000/(k+frac))


def pair_choices(y):
    """Two separate forced choices using only the last ~22% of the waveform."""
    seg = y[round(.74*len(y)):round(.96*len(y))]
    s = np.abs(np.fft.rfft(np.hanning(len(seg))*seg, n=4096))**2
    f = np.fft.rfftfreq(4096, 1/8000)
    # Contrast /u/ versus /i/ with a 1st difference and two coarse bands.
    e = s*np.sin(np.pi*f/8000)**2
    back = e[(f >= 730) & (f < 1360)].sum()
    front = e[(f >= 1700) & (f < 2620)].sum()
    # Contrast final /s/ versus nasal by broadband unweighted high energy.
    return (2 if back > front else 3, 6 if s[f >= 2400].sum() > .25*s.sum() else 7)
