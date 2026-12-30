"""Synthetic finite reference. No generation, decoder or HIA imports."""
from itertools import product

SERVICES={
 'restaurant':('restaurant-bookday','restaurant-bookpeople','restaurant-booktime'),
 'hotel':('hotel-bookday','hotel-bookpeople','hotel-bookstay'),
 'train':('train-day','train-bookpeople')}
KEYS=tuple(k for group in SERVICES.values() for k in group)
LANGS=('en','zh')
ACTS=('ask','confirm','correct')


def alphabet(k):
    if k.endswith('day'):
        return tuple('monday tuesday wednesday thursday friday saturday sunday'.split())
    if k.endswith('time'):
        return tuple(f'{h:02d}:{m:02d}' for h in range(24) for m in range(60))
    if k=='train-bookpeople':
        return tuple('1 2 3 4 5 6 7 8 9 10 15'.split())
    return tuple('1 2 3 4 5 6 7 8'.split())


VALID={k:alphabet(k) for k in KEYS}


def expected(current,previous,service,act,lang):
    items={}
    for k in SERVICES[service]:
        now=current.get(k)
        was=previous.get(k)
        if act=='ask' and now is None:
            items[k]=('missing',None)
        if act=='confirm' and now is not None:
            items[k]=('present',now)
        if act=='correct' and now!=was:
            label='added' if was is None else ('removed' if now is None else 'changed')
            items[k]=(label,now)
    if not items:
        return None
    return dict(service=service,lang=lang,action=act,items=items)


def unary():
    # All single-field utterance meanings, even every valid minute and change.
    for d,scope in SERVICES.items():
        for k in scope:
            vals=VALID[k]
            for l in LANGS:
                yield {j:VALID[j][0] for j in scope if j!=k},{},d,'ask',l
                yield {},{k:vals[-1]},d,'correct',l
                for i,x in enumerate(vals):
                    yield {k:x},{},d,'confirm',l
                    yield {k:x},{},d,'correct',l
                    yield {k:x},{k:vals[i-1]},d,'correct',l


def snapshots():
    # Each filled slot has exactly three possible earlier states. Empty
    # slots have two. The current value does not disclose which one occurred.
    for d,scope in SERVICES.items():
        for sample in (0,1):
            for codes in product(range(5),repeat=len(scope)):
                old={}
                cur={}
                for j,(k,code) in enumerate(zip(scope,codes)):
                    vals=VALID[k]
                    i=(j+1 if sample else -1)
                    if code in (2,3,4):
                        cur[k]=vals[i]
                    if code in (1,4):
                        old[k]=vals[i-1]
                    if code==2:
                        old[k]=cur[k]
                yield d,sample,codes,cur,old


def perturb(d,sample,codes,current,previous):
    a,b=current.copy(),previous.copy()
    for k in KEYS:
        if k not in SERVICES[d]:
            a[k]=VALID[k][0]
            b[k]=VALID[k][-1]
    for j,(k,code) in enumerate(zip(SERVICES[d],codes)):
        if code in (1,4):
            i=(j+1 if sample else -1)
            b[k]=VALID[k][i-2]
    return a,b
