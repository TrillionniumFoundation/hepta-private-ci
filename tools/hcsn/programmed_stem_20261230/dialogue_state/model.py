"""Bounded causal English calendar hypotheses. No frame or annotation argument."""
from dataclasses import dataclass
from pathlib import Path
from collections import defaultdict
import json
from . import read as A,normalize as N
from dialogue_ask import replay as prior

W=json.loads(Path(__file__).with_name('WEIGHTS.json').read_bytes())
Q=1<<24
FIELDS=('date','time','title','location')
MODES=('edited','direct','strict','no_carry','no_offer','no_cross','no_wild','explicit','unguarded')
EMPTY=(None,)*4


@dataclass(frozen=True)
class Pointer:
    slot:int
    j:int
    a:int
    b:int
    kind:str
    origin:str
    asked:int
    unique:int

    def flags(self):
        return (self.kind,self.origin,*(['request'] if self.asked else []),*(['unique'] if self.unique else []))


def score(p,direct=False):
    if direct:
        # Independent equivalent arithmetic, with no vector or Q24 scaling.
        return (W['units'][p.kind]+W['units'][p.origin]+
                W['units']['request']*p.asked+W['units']['unique']*p.unique)
    # Input is the sparse set of activated addresses of a 0/1 column.
    value=sum(Q*W['units'][f] for f in p.flags())
    if value%Q or abs(value)>=2**31:
        raise ArithmeticError('outside exact bound')
    return value//Q


def readout(i,best,units):
    prob=next(p for lower,p in W['forecast'] if units>=lower)
    return (best.j,best.a,best.b,best.kind,best.origin,units,prob)


def candidates(history,text,old):
    turns=(*history,('USER',text))
    now=len(history)
    if now>=64:
        return (),False
    last=-1
    link=-1
    end=-1
    for j,(r,x) in enumerate(turns):
        if r!='USER':
            continue
        prev=turns[j-1][1] if j and turns[j-1][0]=='SYSTEM' else ''
        if A.DECLINE.search(x) or A.A.stop(x):
            last=link=-1
            end=j
        elif A.opener(x) or (A.ACCEPT.search(x) and A.opener(prev)):
            if A.RESET.search(x):
                end=j-1
            if last<0 or A.RESET.search(x) or j-last>W['history']:
                last=j
                link=j if A.REFER.search(x) or A.ACCEPT.search(x) else -1
        elif A.OUT.search(x) and not A.question(prev):
            last=link=-1
    gate=bool(old and old['full'][0][0]==4)
    prev=history[-1][1] if history and history[-1][0]=='SYSTEM' else ''
    owner=last>=0 and now-last<=W['history']
    route=not A.DECLINE.search(text) and not A.A.stop(text) and (
        gate or (owner and (last==now or A.question(prev) and not A.OUT.search(text))))
    if not route:
        return (),False
    if not owner:
        last=now
        link=-1
    out=[]
    for j in range(max(end+1,last-W['context']),now+1):
        speaker,x=turns[j]
        before=turns[j-1][1] if j and turns[j-1][0]=='SYSTEM' else ''
        mask=A.question(before) if speaker=='USER' else 0
        scoped=j>=last and speaker=='USER'
        if j==now:
            src='current'
        elif scoped:
            src='retained'
        elif speaker=='SYSTEM' and j+1<len(turns) and turns[j+1][0]=='USER' and A.ACCEPT.search(turns[j+1][1]):
            src='assented'
        elif j<last and link==last:
            src='reference'
        else:
            src='unchecked'
        parts=A.parts(x,mask,scoped)
        if scoped and A.MISSING.search(x) and (mask&8 or A.VENUED.search(x)) and 'know' not in x.lower():
            hit=A.MISSING.search(x)
            parts=(*parts,(3,*hit.span(),'wildcard'))
        distinct=defaultdict(set)
        for i,a,b,k in parts:
            distinct[i].add(N.norm(x[a:b]))
        for i,a,b,k in parts:
            origin=src
            if src=='unchecked' and j<last and i in (0,3) and (owner or gate):
                origin='context_user' if speaker=='USER' else 'context_assistant'
            out.append(Pointer(i,j,a,b,k,origin,int(bool(mask&(1<<i))),int(len(distinct[i])==1)))
    return tuple(out),True


def choose(turns,proposals,mode):
    options=[[] for _ in FIELDS]
    threshold=W['cutoff'] if mode!='strict' else W['strict']
    for p in proposals:
        if ((p.origin=='unchecked' and mode!='unguarded')
            or (mode=='no_offer' and p.origin=='assented')
            or (mode=='no_cross' and p.origin in ('reference','context_user','context_assistant'))
            or (mode=='explicit' and p.origin in ('context_user','context_assistant'))
            or (mode=='no_carry' and p.origin!='current')
            or (mode=='no_wild' and p.kind=='wildcard')):
            continue
        s=score(p,direct=mode=='direct')
        if s>=threshold:
            options[p.slot].append((s,p))
    rows=[]
    for i,v in enumerate(options):
        if not v:
            rows.append(None)
            continue
        s,p=max(v,key=lambda z:(z[0],z[1].j,-z[1].a))
        def text(ptr):
            return 'dontcare' if ptr.kind=='wildcard' else N.norm(turns[ptr.j][1][ptr.a:ptr.b])
        conflict=any(q.j==p.j and u==s and text(q)!=text(p) for u,q in v)
        rows.append(None if conflict else readout(i,p,s))
    return tuple(rows)


def old_rows(old,mode):
    if not old or old[mode][0][0]!=4:
        return False,EMPTY
    rows=[None]*4
    for field,j,a,b in old[mode][0][1]:
        rows[FIELDS.index(field)]=(j,a,b,'old','prior',0,0)
    return True,tuple(rows)


def run(history,text,old):
    turns=(*history,('USER',text))
    evidence,active=candidates(history,text,old)
    out={m:(active,choose(turns,evidence,m) if active else EMPTY) for m in MODES}
    if out['edited']!=out['direct']:
        raise ArithmeticError('branch disagrees')
    for mode in ('full','guard','direct'):
        out['old_'+mode]=old_rows(old,mode)
    return out


def propose(history,text):
    if type(history) not in (list,tuple) or len(history)>=64:
        raise ValueError('history')
    history=tuple(history)
    for r,x in (*history,('USER',text)):
        if r not in ('SYSTEM','USER'):
            raise ValueError('speaker')
        A.A.validate(x)
    old=prior.run(history,text)
    active,fields=run(history,text,old)['edited']
    verify=tuple(FIELDS[i] for i,row in enumerate(fields) if row and row[4] not in ('current','retained'))
    return dict(task=4 if active else -1,fields=fields,complete=bool(active and all(fields)),
                review=verify,confirmed=False,
                authority='DENY_ALL',executed=False)
