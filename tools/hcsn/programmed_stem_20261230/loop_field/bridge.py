"""Frozen lexical candidates in, offset-only readout out. No decoder call."""
from functools import lru_cache
from bilingual_slots import TASKS
from clock_spans import Sensor
from clock_spans.patterns import fold
from .network import Network

LEXER = Sensor()


def candidates(task, text):
    if type(task) is not str or task not in TASKS or type(text) is not str:
        return 0, [], []
    if not 1 <= len(text) <= 1024 or not text.strip() or not text.isprintable():
        return 0, [], []
    folded, positions = fold(text)
    return len(folded), LEXER._hits(task, folded), positions


def as_spans(text, positions, hits):
    out = []
    for h in hits:
        a, b = positions[h.left], positions[h.right-1]+1
        out.append(dict(slot=h.slot, start=a, end=b, weight=h.weight, value=text[a:b]))
    return out


@lru_cache(maxsize=1)
def default():
    return Network()


def extract(task, text):
    length, hits, positions = candidates(task, text)
    return as_spans(text, positions, default().decode(length, hits))
