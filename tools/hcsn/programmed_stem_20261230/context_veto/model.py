"""Ordered role evidence on the prior seven channels, proposal-only."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json,sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from context_transfer import model as M
from context_edit.gate import C,G,F,need
from context_edit import gate as E
from bilingual.lex import tokens

ARMS=('compact','field','child','hard','unscoped','no_extension','veto',
      'compensation','recover_only','agree')


@lru_cache(maxsize=1)
def weights():
    w=json.loads((HERE/'WEIGHTS.json').read_bytes())
    need(w['schema']=='hepta.context.veto.v1' and w['authority']=='DENY_ALL')
    need(all(x in F.load()['groups'] for row in w['evidence'].values() for x in row))
    vocab={}
    for role,words in w['roles'].items():
        for word in words:
            key=tuple(tokens(word))
            need(1<=len(key)<=4)
            vocab.setdefault(key,set()).add(role)
    return w,vocab


def verify():
    raw=(HERE/'LOCK.json').read_bytes()
    for name,digest in json.loads(raw)['sha256'].items():
        need(sha256((HERE.parent/name).read_bytes()).hexdigest()==digest)
    M.pin()
    return sha256(raw).hexdigest()


@lru_cache(maxsize=1)
def parents():
    return M.A.compact()


def roles(s):
    w,vocab=weights()
    s=s.translate(str.maketrans(dict(w['aliases'].split())))
    words=tokens(s.translate(F.assets()[0]))
    x,terms=F.features(s)
    r={k:set() for k in w['roles']}
    for i in range(len(words)):
        for j in range(max(i-3,0),i+1):
            for role in vocab.get(tuple(words[j:i+1]),()):
                r[role].add(i)
    for name,groups in w['evidence'].items():
        r[name]=set().union(*(terms.get(k,()) for k in groups))
    return r,x


def detect(r,x,compact,scoped=True):
    w,_=weights()
    def near(a,b):
        return bool(a and b) and (not scoped or any(0<abs(i-j)<=w['radius'] for i in a for j in b))
    def earlier(a,b):
        return bool(a and b) and (not scoped or any(0<j-i<=w['radius'] for i in a for j in b))
    temporal=r['temporal']|r['search']
    listing=r['listed']|r['pass']
    item=listing|r['business']|r['activity']
    weak=not np.any(x[:,1]>=w['threshold'])
    rules={
        'pass_transaction': near(r['pass'],r['trade']|temporal|r['listed']|r['commerce']),
        'public_listing': near(r['listed'],temporal|r['commerce']|r['trade']),
        'external_visit': earlier(r['trade'],r['business']) or near(r['business'],r['commercial']),
        'date_extension': compact<0 and weak and near(r['activity'],temporal)
    }
    marks={k:v for k,v in w['strength'].items() if rules[k]}
    private={
        'diary': bool(r['diary']),
        'reminder': earlier(r['reminders'],item|r['trade']),
        'ownership': earlier(r['ownership']|r['personal'],item)
    }
    shield=max([0]+[v for k,v in w['protect'].items() if private[k]])
    return marks,shield


def evaluate(text,prior=None):
    if type(text) is not str or len(text)>16384:
        raise ValueError('expected bounded text')
    p=prior if prior is not None else M.predict(text,parents())
    compact,_,field,child=p
    s,x,op=E.frame(text)
    z=G.apply(x,E.bind(s,op,C.decide(x)))
    need(C.decide(z)==child)
    w,_=weights()
    r,lex=roles(s)
    scoped,shield=detect(r,lex,compact)
    loose,guard=detect(r,lex,compact,False)
    def block(marks,protect):
        return child>=0 and max(marks.values(),default=0)>protect
    denied=block(scoped,shield)
    if denied:
        proposal=z.copy()
        proposal[0]=np.maximum(proposal[0],w['inject'])
        need(C.decide(proposal)==-1 and np.array_equal(z[:,:6],proposal[:,:6]))
    # A limited compact-parent read can restore an unambiguous alarm or weather
    # result. No service-marked or multi-object request qualifies.
    alarm=bool(r['alarm'])
    weather=bool(r['weather'])
    direct=alarm!=weather and ((alarm and 0<=compact<3) or (weather and compact==6))
    recover=child==-1 and direct and not (scoped or r['hard'] or r['commerce'] or r['diary']
                                          or r['reminders'] or r['business'] or r['trade'])
    veto=-1 if denied else child
    scores=(compact,field,child,-1 if block(scoped,0) else child,
            -1 if block(loose,guard) else child,
            -1 if block({k:v for k,v in scoped.items() if k!='date_extension'},shield) else child,
            veto,compact if recover else veto,compact if recover else child,
            child if compact==child else -1)
    info=[*sorted(scoped)]
    if denied:
        info.append('denied')
    if scoped and shield>=max(scoped.values()):
        info.append('protected')
    if recover:
        info.append('recovered')
    return dict(zip(ARMS,scores,strict=True)),info


def classify(text,version='compensation'):
    if version not in ARMS:
        raise ValueError('invalid version')
    scores,marks=evaluate(text)
    return dict(index=int(scores[version]),version=version,marks=marks,
                authority='DENY_ALL',executed=False)
