"""Guard the inherited context projection with local object and complement evidence."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
from context_edit import context as V1
from context_edit.context import F, need, tokens

ARMS = ('field','child_v1','spelling','no_object','no_complement','without_query',
        'without_request','no_spelling','static','no_theta','child')


@lru_cache(maxsize=1)
def weights():
    w = json.loads((HERE/'GUARD_WEIGHTS.json').read_bytes())
    need(w['schema']=='hepta.context.local.v2' and V1.verify()==w['scope_v1_sha256'])
    return w


def verify():
    raw = (HERE/'GUARD_LOCK.json').read_bytes()
    for name,digest in json.loads(raw)['sha256'].items():
        need(sha256((HERE/name).read_bytes()).hexdigest()==digest)
    need(V1.verify()==weights()['scope_v1_sha256'])
    return sha256(raw).hexdigest()


def apply(field, op):
    if not op:
        return field
    role, i = op
    p = weights()['binding_projection' if role!='inspect' else 'query_projection']
    out = np.minimum(field,p['cap'])
    out[i] = np.maximum(out[i],p['add'])
    return out


def links(text, field):
    w = weights()
    ts = tokens(text.translate(F.assets()[0]))
    old, tags = F.features(text)
    v = V1.resolve(text,field)
    def union(k):
        return set().union(*(tags.get(t,()) for t in w[k]))
    banned = union('screen')
    nominal = union('nominal')
    temporal = union('time')
    interrogative = union('ask')
    strong = tags.get('strong_set',set())
    owner = union('personal')
    typed = set.intersection(*(tags.get(g,set()) for g in w['explicit_reminder']))
    bound = None
    object_ok = complement_ok = False
    if v and v[0]=='request':
        i = v[1]
        object_ok = i in typed and old[i,1] >= w['support']
        recipient = i+1 < len(ts) and ts[i+1] in V1.weights()['recipient']
        infinitive = recipient and i+3<len(ts) and ts[i+2] in w['link']
        # Only a temporal frame or a directed verbal complement licenses
        # discarding the embedded object's veto. No global whitelist.
        complement_ok = bool(temporal or infinitive)
        if object_ok and complement_ok:
            bound = v
    elif not banned and field[:,6].max() < w['support']:
        # Distinguish an operator from an overlapping nominal use.
        verbs = strong - nominal
        if nominal and interrogative and not verbs and (temporal or owner):
            linked = [(i,j) for i in nominal for j in interrogative
                      if abs(i-j)<=w['attachment_band'] and old[i,1]>=w['support']]
            if linked:
                bound = 'inspect', min(j for i,j in linked)
        if bound is None and v and v[0]=='declaration' and nominal and temporal and strong:
            bound = v
            object_ok = bool(max(old[:,1])>=w['support'])
            if not object_ok:
                bound = None
    loose = v if v and v[0]=='inspect' else (v if v and v[0]=='request' and complement_ok else bound)
    ungated = v if v and v[0]=='request' and object_ok else bound
    return bound, loose, ungated


def classify(text):
    text = V1.form(text)
    field = F.encode(text)
    operation = links(text,field)[0]
    return dict(index=V1.decide(apply(field,operation)),
                operation=operation[0] if operation else None, authority='DENY_ALL')


def evaluate(text):
    x = F.encode(text)
    base = V1.decide(x)
    c = V1.form(text)
    field = F.encode(c) if c!=text else x
    parent = V1.decide(field) if field is not x else base
    op, loose, ungated = links(c,field)
    prior = V1.resolve(c,field)
    def decide(edit):
        return V1.decide(apply(field,edit)) if edit else parent
    z = apply(field,op)
    v1 = V1.decide(V1.project(field,prior)) if prior else parent
    y = V1.decide(z) if op else parent
    return dict(field=base, child_v1=v1, spelling=parent, no_object=decide(loose),
                no_complement=decide(ungated), child=y,
                without_query=parent if op and op[0]=='inspect' else y,
                without_request=parent if op and op[0]=='request' else y,
                no_spelling=V1.decide(apply(x,links(text,x)[0])) if c!=text else y,
                static=V1.decide(z,'static'), no_theta=V1.decide(z,'no_theta')), (
                ([op[0]] if op else []) + ([] if np.array_equal(x,field) else ['spelling']))
