"""Per-candidate integer signals. No answer records, identity features or training vocabulary."""
from collections import Counter
import re
import numpy as np
from unknown_api import KEYS, SCALE, need, tokens

WIDTH = 32
STOP = set("""a an the in is at as on i are it one of you we my by can to this of for from
              and or do that which with me want would could please will be how what all""".split())
SEPARATOR = re.compile(r"[,;?!]|\b(?:and|then|also|plus|next|after|before)\b", re.I)


def compound(text):
    return bool(SEPARATOR.search(text.strip(" \t\n?!.,")))


def words(text):
    term = re.sub("([a-z])([A-Z])", r"\1 \2", text)
    return tuple(w for w in tokens(term) if w not in STOP)


def stems(seq):
    return tuple(re.sub(r"(?:ies|ing|ed|es|s)$", "", k) if len(k) > 4 else k for k in seq)


def trigrams(ws):
    return set(t[i:i+3] for w in ws for t in ("^"+w+"$",) for i in range(len(t)-2))


def pairs(ws):
    return set(zip(ws, ws[1:]))


def ratio(a, b):
    return a/max(1, b)


def describe(ws, q, occurrences):
    a, b = set(ws), set(q)
    hits = a & b
    unique = {v for v in a if occurrences[v] == 1}
    matched = unique & b
    r, s = set(stems(ws)), set(stems(q))
    p, t = trigrams(ws), trigrams(q)
    f, g = pairs(ws), pairs(q)
    return [min(1, len(hits)/4), ratio(len(hits), len(a)), ratio(len(hits), len(b)),
            ratio(len(hits), len(a | b)), ratio(len(r & s), len(r | s)), ratio(len(p & t), len(p | t)),
            ratio(len(p & t), len(p)), ratio(len(matched), len(unique)), min(1, len(matched)/3),
            ratio(len(f & g), len(f | g)), float(bool(f & g)),
            float(bool(ws) and ws[0] in b), float(bool(ws) and ws[-1] in b),
            float(bool(q) and q[0] in a), max((1/(j+1) for j, w in enumerate(q) if w in hits), default=0),
            max((1/(j+1) for j, w in enumerate(q) if w in matched), default=0)]


def block(prompt, kind):
    column = KEYS.index(kind)
    parts = [words(s[column]) for s in prompt.options]
    q = words(prompt.question)
    first = words(SEPARATOR.split(prompt.question, maxsplit=1)[0])
    frequencies = Counter(w for p in parts for w in set(p))
    features = np.array([describe(p, q, frequencies)+describe(p, first, frequencies) for p in parts])
    need(features.shape == (len(parts), WIDTH) and np.all((features >= 0) & (features <= 1)), "features")
    return np.rint(SCALE*features).astype(np.int64)


class Blocks:
    """Compute a field only when selected. Cache lives in this benchmark process."""
    def __init__(self):
        self.cache = {}

    def fetch(self, prompt, kind):
        if kind not in KEYS:
            return np.column_stack([self.fetch(prompt, k) for k in kind])
        key = (prompt.question, tuple(s[KEYS.index(kind)] for s in prompt.options), kind)
        if key not in self.cache:
            self.cache[key] = block(prompt, kind)
        return self.cache[key]
