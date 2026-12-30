"""Frozen four-way task proposals and strict, local parameter readers."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
sys.path.insert(0,str(ENGINE))
from context_edit import audit as A
from context_edit import gate as G
from bilingual.lex import tokens, LABELS
from bilingual_slots import parse
from clock_spans import extract
from transport_eval.run import views

SPEC=json.loads((HERE/'SPEC.json').read_bytes())
NAMES=('compact','twice','field','child')


def need(x):
    if not x:
        raise ValueError('transfer invariant failed')


def pin():
    need(G.verify()==SPEC['gate'])
    for name,path,root,tag in [('pair',ENGINE/'context_edit/PAIR_LOCK.json',ENGINE,'sha256'),
                               ('clock',ENGINE/'clock_spans/LOCK.json',ENGINE/'clock_spans','sources')]:
        raw=path.read_bytes()
        need(sha256(raw).hexdigest()==SPEC[name])
        for fn,digest in json.loads(raw)[tag].items():
            need(sha256((root/fn).read_bytes()).hexdigest()==digest)


def key(text):
    return tuple(tokens(text))


def exclude(folder):
    # Existing MASSIVE test views and every other current local split.
    massive,_=views(folder)
    out={key(s) for batch in massive.values() for _,s,_,_ in batch}
    for name,rows,scope in A.panels(folder):
        out.update(key(s) for _,s,_ in rows)
    for split in ('train','val','test'):
        out.update(key(s) for s,_ in A.S.source(folder,split))
    for _,_,rows in A.S.read(folder/'mtop.zip'):
        out.update(key(s) for s,_ in rows)
    return out


def predict(text,parents):
    x,y=A.parent_scores(text,parents)
    z=G.classify(text,'field')
    c=G.classify(text)
    need(c['authority']==z['authority']=='DENY_ALL')
    return tuple(map(int,[x,y,z['index'],c['index']]))


def control(folder):
    pin()
    parents=A.compact()
    decisions={}
    n=0
    for name,rows,scope in A.panels(folder):
        block=[predict(text,parents) for _,text,_ in rows]
        n+=len(block)
        factor=3 if scope is not None else 1
        checks={}
        for k,col in zip(NAMES,zip(*block),strict=True):
            checks[k]=sha256(bytes((v//factor)%256 for v in col)).hexdigest()
        decisions[name]=checks
    need(n==18808 and decisions==SPEC['decisions'])
    pin()
    return dict(replayed=n,decisions=decisions,excluded_keys=len(exclude(folder)),
                authority='DENY_ALL',executed=False)


PLACE=re.compile(r"(?i)\b(in|near|around|at|for)\s+(?:the\s+city\s+of\s+)?")
WORD=re.compile(r"[A-Za-z]+(?:[-'’][A-Za-z]+)*")
BREAK=set(('a an my me the this that us next last coming from after by before at to on and or'
           ' for near around in during out of over right today tomorrow tonight yesterday now'
           ' morning noon afternoon evening day week month here there like weather forecast rain'
           ' sunny hot warm snow temperatures temperature cold windy storm clouds it will be is i'
           ' going with through any please as sometime time am pm').split())


def location(task,text,times):
    weather=task=='weather_query'
    if not weather and task!='calendar_set':
        return set()
    choices=[]
    for m in PLACE.finditer(text):
        prep=m[1].lower()
        if not weather and prep not in ('at','in','near'):
            continue
        start=m.end()
        cursor=right=start
        for _ in range(5):
            h=WORD.match(text,cursor)
            if not h or h[0].lower() in BREAK or any(a<=h.start()<b for _,a,b in times):
                break
            right=h.end()
            if right==len(text) or not text[right].isspace():
                break
            cursor=right+1
        if right<=start:
            continue
        choices.append((int(prep in ('in','near','around')),start,right))
    if not choices:
        return set()
    _,a,b=max(choices)
    return {('city' if weather else 'location',a,b)}


def params(code,text):
    need(code in range(7))
    task=LABELS[code]
    weather=code==6
    sensor=extract('calendar_query' if weather else task,text)
    spans={(a['slot'],a['start'],a['end']) for a in sensor if not weather or a['slot']=='date'}
    status='weather_offsets'
    minute=None
    if not weather:
        r=parse(task,text)
        need(r['authority']=='DENY_ALL' and r['executed'] is False)
        status=r['status']
        minute=r['slots'].get('time')
        spans.update((a['slot'],a['start'],a['end']) for a in r['spans'] if a['slot']=='title')
    spans.update(location(task,text,spans))
    return tuple(sorted(spans)),status,minute
