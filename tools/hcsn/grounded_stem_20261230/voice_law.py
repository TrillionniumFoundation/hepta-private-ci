"""Handwritten English sound hypotheses. No recordings or fitted parameters."""
import numpy as np

# Keys distinguish vowel targets, approximants, nasal, voiced/unvoiced
# friction and stop gap. Acoustic targets are my rough prior guesses.
# F1, F2, F3 Hz, level below peak dB, periodicity, sibilance, bass, shape gain.
SOUNDS = {
    "i": (310, 2260, 2960, 5, .80, .06, .65, 1.),
    "I": (430, 1960, 2580, 4, .79, .07, .44, 1.),
    "e": (490, 2030, 2630, 4, .80, .05, .34, 1.),
    "E": (590, 1770, 2500, 3, .80, .05, .24, 1.),
    "A": (700, 1240, 2500, 3, .80, .04, .18, 1.),
    "a": (765, 1320, 2550, 3, .80, .05, .17, 1.),
    "o": (515, 940, 2520, 4, .80, .04, .35, 1.),
    "u": (345, 1080, 2410, 5, .79, .04, .65, 1.),
    "w": (280, 800, 2290, 11, .73, .04, .80, .8),
    "r": (420, 1300, 1740, 7, .74, .05, .48, 1.),
    "n": (275, 1660, 2480, 10, .75, .04, .81, .55),
    "f": (0, 0, 0, 19, .27, .52, .17, 0.),
    "v": (0, 0, 0, 15, .52, .24, .47, 0.),
    "s": (0, 0, 0, 14, .23, .90, .03, 0.),
    "z": (0, 0, 0, 14, .46, .65, .27, 0.),
    "t": (0, 0, 0, 17, .27, .65, .14, 0.),
    "_": (0, 0, 0, 29, .31, .25, .38, 0.),
}
# Phones, nominal occupancy in percent, word length in seconds.
WORDS = (
    ("zirou", (18, 23, 18, 23, 18), .54),
    ("wAn", (19, 46, 35), .37),
    ("tfu", (11, 11, 78), .32),
    ("fri", (19, 25, 56), .39),
    ("for", (19, 48, 33), .40),
    ("faIv", (18, 37, 26, 19), .47),
    ("sI_s", (24, 31, 14, 31), .46),
    ("sEvEn", (21, 24, 11, 19, 25), .56),
    ("ei_t", (41, 29, 17, 13), .34),
    ("naIn", (21, 33, 26, 20), .44),
)
CLOCKS = (.90, 1., 1.13)  # common frequency scale, per candidate, not a speaker ID
CENTERS = np.arange(200, 3401, 100)
PRIORS = np.array(list(SOUNDS.values()))
N = 32
READOUT = (-8, -1)


def atom(freq):
    """Three hand-specified broad resonances in dB, independently of input."""
    f = np.asarray(freq)[..., None, None]
    poles = PRIORS[:, :3] * f
    offsets = (CENTERS - poles[..., None]) / np.array([130, 170, 220])[:, None]
    z = (-10*np.log10(1 + offsets**2)).sum(axis=-2)
    # Mirror poles of the real resonator to model broad high-frequency slope.
    plus = (CENTERS + poles[..., None]) / np.array([130, 170, 220])[:, None]
    z -= (10*np.log10(1 + plus**2)).sum(axis=-2)
    return centered(z)


def centered(y):
    """Remove broadband gain and tilt, keep local peaks and valleys."""
    axis = np.linspace(-1, 1, len(CENTERS))
    v = y-y.mean(-1, keepdims=True)
    v = v - (v @ axis)[..., None] * axis / (axis @ axis)
    return v / np.sqrt(4 + (v*v).mean(-1, keepdims=True))


def fingerprint():
    return atom(CLOCKS)
