"""Versioned proposal-only classifier. Reselecting field undoes the local projection."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from context_edit import guarded as G
from context_edit import context as C
from context_edit.context import F, need


@lru_cache(maxsize=1)
def config():
    w = json.loads((HERE/'FINAL_WEIGHTS.json').read_bytes())
    need(w['guard_lock']==G.verify() and w['schema']=='hepta.context.bound.v3')
    return w


def verify():
    raw = (HERE/'FINAL_LOCK.json').read_bytes()
    for n,h in json.loads(raw)['sha256'].items():
        need(sha256((HERE/n).read_bytes()).hexdigest()==h)
    need(G.verify()==config()['guard_lock'])
    return sha256(raw).hexdigest()


def frame(text):
    a,b = config()['spelling']
    s = C.form(text).replace(a,b)
    x = F.encode(s)
    return s, x, G.links(s,x)[0]


def bind(text, op, current):
    """When reversing an update, require a distinct nominal calendar referent.

    A verb homograph is insufficient to witness both object and operation.
    """
    w = config()
    if op and op[0]==w['overriding'] and current in w['rewrite']:
        _, terms = F.features(text)
        nouns = terms.get(w['object'],())
        overlap = terms.get(w['overlap'],())
        if not any(a!=b for a in nouns for b in overlap):
            return None
    return op


def project(text):
    s,x,op = frame(text)
    old = C.decide(x)
    selected = bind(s,op,old)
    return C.decide(G.apply(x,selected)) if selected else old


def classify(text, version='child'):
    if not isinstance(text,str) or len(text)>16384:
        raise ValueError('expected bounded string')
    if version=='child':
        idx = project(text)
    elif version=='guard':
        idx = G.classify(text)['index']
    elif version=='field':
        idx = C.decide(F.encode(text))
    else:
        raise ValueError('unknown version')
    return dict(index=idx,version=version,authority='DENY_ALL')
