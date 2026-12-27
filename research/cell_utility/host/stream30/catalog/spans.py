"""Offsets over the three pinned JSON files. Unknown fields and strings are never decoded.

This is a selective reader for known, valid snapshots. It is not a general JSON validator.
"""
import re

STEP = re.compile(br'["{}\[\]]')
TOKEN = re.compile(br'[^\x20\t\r\n]')
END = re.compile(br'[,\x20\t\r\n}\]]')
PRODUCT = re.compile(br'"[0-9]{10}"')
NUMBER = re.compile(br'[0-9]+')


def ensure(ok):
    if not ok:
        raise ValueError("unexpected archive layout")


def start(raw, idx):
    return TOKEN.search(raw, idx).start()


def string(raw, idx):
    pos = idx+1
    while True:
        pos = raw.find(b'"', pos)
        ensure(pos >= 0)
        n = pos-1
        while n > idx and raw[n] == 92:
            n -= 1
        pos += 1
        if (pos-n) % 2 == 0:
            return pos


def end(raw, idx):
    ch = raw[idx]
    if ch == 34:
        return string(raw, idx)
    if ch not in (91, 123):
        return END.search(raw, idx).start()
    depth = 1
    pos = idx+1
    while depth:
        pos = STEP.search(raw, pos).start()
        if raw[pos] == 34:
            pos = string(raw, pos)
        else:
            depth += 1 if raw[pos] in (91, 123) else -1
            pos += 1
    return pos


def same(raw, span, token):
    if span is None:
        return False
    a, b = span
    return b-a == len(token) and raw.find(token, a, b) == a


def match(raw, a, b):
    if a is None or b is None or raw[a[0]] != 34 or a[1]-a[0] <= 2:
        return False
    return memoryview(raw)[slice(*a)] == memoryview(raw)[slice(*b)]


def fields(raw, idx, *wanted, exact=False):
    selected = {}
    ensure(raw[idx] == 123)
    pos = start(raw, idx+1)
    while raw[pos] != 125:
        ensure(raw[pos] == 34)
        stop = string(raw, pos)
        name = next((k for k in wanted if same(raw, (pos, stop), k)), None)
        colon = start(raw, stop)
        ensure(raw[colon] == 58)
        first = start(raw, colon+1)
        last = end(raw, first)
        if name is not None:
            ensure(name not in selected)
            selected[name] = (first, last)
        elif exact:
            return {}
        pos = start(raw, last)
        if raw[pos] == 44:
            pos = start(raw, pos+1)
        else:
            ensure(raw[pos] == 125)
    return selected


def array(raw, span):
    if span is None or same(raw, span, b'null'):
        return
    pos = span[0]
    ensure(raw[pos] == 91)
    pos = start(raw, pos+1)
    while raw[pos] != 93:
        yield pos
        pos = start(raw, end(raw, pos))
        if raw[pos] == 44:
            pos = start(raw, pos+1)
        else:
            ensure(raw[pos] == 93)


def approved_item(raw, args):
    if not args or raw[args[0]] != 123:
        return None
    item = fields(raw, args[0], b'"product_id"', exact=True).get(b'"product_id"')
    return item if item and PRODUCT.fullmatch(raw, *item) else None
