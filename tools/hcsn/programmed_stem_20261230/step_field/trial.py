"""Revised subject-scope weights and comparisons against the original full rule."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import sys,json,re
import evaluate as initial
from source import HERE,DEV,TEST,read,need
from lex import vocab,clause,entities,ENTITY,query,translate
from field import direct,describe,compile_field


def tied(s):
    """One inhibitory gate before the reference token if another predicate governs it."""
    t=clause(s)
    if t is None:return t
    a,b,events,x,y=t
    if len(events)!=2:return t
    middle=entities(s)[1][0]
    text=s.lower()
    if ('degree angle' in text[:middle] or
        ('clock' in text[middle:] and re.search(r'\b(above|below)\b',text[:middle]))):
        return a,b,events[:1],x,y
    return t


def signature(r):
    names={}
    def replace(m):
        return '$'+str(names.setdefault(m[0],len(names)))
    return tuple(ENTITY.sub(replace,s) for s in [*r['story'],r['question']])


def bounds(groups):
    return dict(groups=len(groups),conflicts=sum(len(v)>1 for v in groups.values()),
                predictions_at_most=sum(max(v.values()) for v in groups.values()))


def one(k,rows,h,roles):
    previous=initial.clause
    try:
        initial.clause=tied
        result=initial.panel(k,rows,h,roles)
    finally:
        initial.clause=previous
    answers=[]
    changes=0
    for row in rows:
        q=query(row['question'])
        old=[]
        new=[]
        for s in row['story']:
            u=translate(clause(s),roles['hia48'])
            if u is not None:
                v=translate(tied(s),roles['hia48'])
                old.append(u)
                new.append(v)
                changes+=int(u!=v)
        newanswer=describe(direct(new,q))
        oldanswer=describe(direct(old,q)) if old!=new else newanswer
        answers.append((oldanswer,newanswer))
    fp=sha256(initial.oneline(answers)).hexdigest()
    oldok=newok=both=0
    raw=defaultdict(Counter)
    equivariant=defaultdict(Counter)
    for r,(a,b) in zip(rows,answers,strict=True):
        y=r['label']
        oldok+=a==y
        newok+=b==y
        both+=a==y and b==y
        raw[tuple(r['story'])+(r['question'],)][y]+=1
        equivariant[signature(r)][y]+=1
    need(newok==result['arms']['hia48']['correct'])
    result.update(raw=bounds(raw),equivariant=bounds(equivariant),
        scope=dict(old=oldok,new=newok,gain=newok-both,loss=oldok-both,edited_edges=changes,digest=fp))
    return result


def run(mode):
    roles,clock=vocab()
    group={'dev':DEV,'test':TEST}[mode]
    identity=None
    if mode=='test':
        raw=(HERE/'LOCK.json').read_bytes()
        identity=sha256(raw).hexdigest()
        for k,pin in json.loads(raw).items():need(sha256((HERE/k).read_bytes()).hexdigest()==pin)
    results=[one(k,*read(k),roles) for k in group]
    return dict(lock=identity,group=mode,clock=clock,reports=results,external_actions=0)


if __name__=='__main__':print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1))
