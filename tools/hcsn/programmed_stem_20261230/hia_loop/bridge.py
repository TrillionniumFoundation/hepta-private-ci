"""Offset-only bridge. No draft or authority interface."""
from functools import lru_cache
from .native_loop import Decoder


@lru_cache(maxsize=1)
def default():
    return Decoder()


def extract(task,text):
    kernel = default()
    from loop_action.model import candidates
    from loop_field.bridge import as_spans
    n,h,pos = candidates(task,text)
    return as_spans(text,pos,kernel.decode(n,h))
