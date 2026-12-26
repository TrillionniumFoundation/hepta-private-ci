"""Scoped compatibility for this suite's equal-length zip on Python 3.9."""
from importlib import import_module
from itertools import zip_longest
import sys


def paired(*values,strict=False):
    if not strict:
        yield from zip(*values)
        return
    sentinel = object()
    for row in zip_longest(*values,fillvalue=sentinel):
        if any(v is sentinel for v in row):
            raise ValueError("input lengths do not agree")
        yield row


def local_compat():
    if sys.version_info < (3,10):
        for name in ("talk_design","talk_fit","talk_cover","talk_compact","talk_lex","talk_words",
                     "talk_words_eval","talk_circuit"):
            import_module(name).zip = paired
