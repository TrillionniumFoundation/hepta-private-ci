"""Scope projection onto the existing seven role channels. No effect port."""
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0,str(ENGINE))
from action_field import field as F
from bilingual.lex import tokens

ARMS = ('field', 'spelling_only', 'without_binding', 'without_query', 'without_declaration',
        'no_spelling', 'unscoped', 'static', 'no_theta', 'child')


def need(ok):
    if not ok:
        raise ValueError('context projection invariant failed')


@lru_cache(maxsize=1)
def weights():
    w = json.loads((HERE/'WEIGHTS.json').read_bytes())
    need(w['schema']=='hepta.context.local.v1' and w['generation']==1)
    need(all(group in F.load()['groups'] for z in w['roles'].values() for group in z))
    for row in w['projection'].values():
        for key in ('cap','add'):
            need(len(row[key])==7 and all(0<=v<=16 and type(v) is int for v in row[key]))
    return w


def form(text):
    w = weights()
    x = text.translate(F.assets()[0]).translate(str.maketrans(dict(w['script'].split())))
    for k, v in w['question_alias'].items():
        x = x.replace(k,v)
    return x


def resolve(text, field, unscoped=False):
    """Return an operator and its anchor. The caller supplies no tag or locale."""
    w = weights()
    seq = tokens(text.translate(F.assets()[0]))
    _, found = F.features(text)
    def take(role):
        return set().union(*(found.get(group,()) for group in w['roles'][role]))
    def seen(group):
        return found.get(group,set())
    def around(a,b):
        return any(abs(i-j)<=w['link_limit'] for i in a for j in b)
    timed, ask, soft = take('time'), take('open'), take('weak_query')
    blocked = take('reserve') | take('deny')
    reminders = seen('remind')
    if reminders and not take('safety'):
        for anchor in sorted(reminders):
            if not unscoped and any(i<anchor for i in take('reject_prefix')):
                continue
            linked = any(0 <= anchor-i <= w['link_limit'] for i in take('release'))
            recipient = anchor+1 < len(seq) and seq[anchor+1] in w['recipient']
            head = anchor <= w['frame_start'] and bool(timed) and not (ask or soft)
            payload = len(seq)-anchor-1 >= w['suffix_min']+int(recipient)
            if unscoped:
                return 'request',anchor
            if recipient and seq[anchor+2:anchor+3]==['的']:
                continue
            if not (recipient or linked or head):
                continue
            if not payload and not (timed or linked and len(seq)>=3):
                continue
            # Explicit mentions of negation or a second object are never erased.
            if take('deny') or (ask and not recipient) or (soft and head):
                continue
            if not recipient and (ask or soft) and not seen('first_person_request'):
                continue
            if not recipient and (take('other') or field[:,6].max()>=12):
                continue
            if recipient and any(i<anchor for i in np.flatnonzero(field[:,6]>=12)):
                continue
            if head and not recipient and not linked and take('actor'):
                continue
            return 'request',anchor
    if blocked or take('other') or field[:,6].max()>=12:
        return None
    evidence = take('inspect')
    owners = take('actor')
    possessive = {i for i in range(len(seq)) for length in (1,2,3)
                  if ''.join(seq[max(0,i-length+1):i+1]) in w['owner']}
    if (ask or soft) and evidence:
        question = ask | soft
        related = around(question,evidence)
        ownership = around(owners | possessive, evidence)
        if related and (ownership or timed or seen('reference')) and not seen('invite'):
            if not take('write') or (ask and min(ask)<min(take('write'))):
                return 'inspect',min(question)
    if (ask and timed and possessive and seen('commitment_query') and
            not take('write') and around(ask,possessive)):
        return 'inspect',min(ask)
    event = take('objects')
    if event and not ask and not soft:
        creation = take('write') | seen('first_person_event') | seen('future_request')
        if creation and around(event,creation) and (timed or owners or seen('planner')):
            return 'declaration',min(creation)
    return None


def project(x, anchor):
    if not anchor:
        return x
    role, i = anchor
    p = weights()['projection'][role]
    z = np.minimum(x, p['cap'])
    z[i] = np.maximum(z[i],p['add'])
    return z


def decide(x,arm='clock'):
    return int(F.choose(x,F.infer(x,arm),F.assets()[3]))


def evaluate(text):
    raw = F.encode(text)
    p = decide(raw)
    canonical = form(text)
    field = F.encode(canonical) if text!=canonical else raw
    scoped = resolve(canonical,field)
    marks = [scoped[0]] if scoped else []
    if not np.array_equal(field,raw):
        marks.append('spelling')
    x = project(field,scoped)
    old = p if field is raw else decide(field)
    selected = old if x is field else decide(x)
    out = dict(field=p, spelling_only=old, child=selected,
               no_spelling=decide(project(raw,resolve(text,raw))) if text!=canonical else selected,
               unscoped=decide(project(field,resolve(canonical,field,True))),
               static=decide(x,'static'), no_theta=decide(x,'no_theta'))
    for k,role in [('binding','request'),('query','inspect'),('declaration','declaration')]:
        out['without_'+k] = old if scoped and scoped[0]==role else selected
    return out,marks


def classify(text):
    if not isinstance(text,str) or len(text)>16384:
        raise ValueError('unsupported request')
    canonical = form(text)
    field = F.encode(canonical)
    op = resolve(canonical,field)
    return dict(index=decide(project(field,op)), operation=op[0] if op else None, authority='DENY_ALL')


def verify():
    from hashlib import sha256
    raw = (HERE/'LOCK.json').read_bytes()
    manifest = json.loads(raw)
    for name,h in manifest['sha256'].items():
        need(sha256((ENGINE/name).read_bytes()).hexdigest()==h)
    return sha256(raw).hexdigest()
