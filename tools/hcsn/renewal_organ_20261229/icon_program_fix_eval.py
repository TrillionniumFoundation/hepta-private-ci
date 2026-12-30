"""Post-freeze shape analysis, typed implementation and regression.
All utterances are serialized synthetic integer expressions.
"""
from hashlib import sha256
from itertools import product
from random import Random
from pathlib import Path
from collections import Counter
import json
import icon_program as old
import icon_program_exact as new
import icon_program_ref as ref

SEED=837512


def demand(ok,msg):
    if not ok:
        raise ValueError(msg)


def count_forms():
    # Before the fix, count ASTs by the scalar resource certificate.
    # Shapes of height <= 4 automatically fit both lexical size caps.
    previous=Counter({1:7})
    totals=[7]
    for _ in range(4):
        nxt=Counter({1:7})
        for a,n in previous.items():
            nxt[a]+=n
            for times in (2,3):
                if a*times<=10:
                    nxt[a*times]+=n
            for b,k in previous.items():
                if a+b<=10:
                    nxt[a+b]+=n*k
                nxt[max(a,b)]+=7*n*k
        previous=nxt
        totals.append(sum(previous.values()))
    return totals


def regression():
    for j,t in enumerate(ref.shallow()):
        for l in (0,1):
            yield ref.render(t,l),j%7+1,ref.interpret(t,j%7+1)
    for _,t in ref.unseen():
        for l in (0,1):
            for k in ref.ID:
                yield ref.render(t,l),k,ref.interpret(t,k)
    for pair in ref.scope_pairs():
        for l in (0,1):
            for t in pair:
                yield ref.render(t,l),1,ref.interpret(t,1)
    for s,k in ref.invalid():
        yield s,k,[]


def family(p,q,left_long,right_long,symbols):
    a,b,c,d,e,f=symbols
    left=('copies',3,('cat',a,b))
    right=('copies',3,('cat',d,e))
    return ('cat',('case',p,left,c) if left_long else ('case',p,c,left),
                  ('case',q,right,f) if right_long else ('case',q,f,right))


def main():
    engine=new.h.CarryNative()
    digest=sha256()
    scores=Counter()
    def add(*record):
        digest.update(json.dumps(record,ensure_ascii=False,separators=(',',':')).encode())
    for text,k,answer in regression():
        out=new.propose(text,k,engine)
        key='regression_valid' if answer else 'regression_invalid'
        scores[key]+=1
        scores[key+'_exact']+=int(out==answer)
        add(text,k,answer,out)
    rng=Random(SEED)
    safe_templates=0
    all_templates=0
    for p,q,i,j in product(ref.ID,ref.ID,(False,True),(False,True)):
        all_templates+=1
        # One fixed six-leaf draw per predicate/placement combination.
        t=family(p,q,i,j,rng.choices(ref.ID,k=6))
        actual=[ref.interpret(t,k) for k in ref.ID]
        safe=max(map(len,actual))<=10
        predicted=(i!=j and p==q) or (i and j and p!=q)
        demand(predicted==safe and ref.worst(t)==12,'family proof')
        safe_templates+=int(safe)
        key='safe' if safe else 'overflow_possible'
        for lang in (0,1):
            text=ref.render(t,lang)
            for k,plan in enumerate(actual,1):
                want=plan if safe else []
                before=old.propose(text,k,engine)
                after=new.propose(text,k,engine)
                scores[key]+=1
                scores[key+'_old_exact']+=int(before==want)
                scores[key+'_new_exact']+=int(after==want)
                if not safe and len(plan)<=10:
                    scores['refused_due_to_other_focus']+=1
                add(text,k,want,before,after)
    forms=count_forms()
    demand(forms[1]==420 and safe_templates==56 and all_templates==196,'structural count')
    example=family(1,1,True,False,(1,2,3,4,5,6))
    sample=ref.render(example,0)
    witness=dict(text=sample,old=old.propose(sample,1,engine),
                 new_if_1=new.propose(sample,1,engine),new_if_2=new.propose(sample,2,engine))
    print(json.dumps(dict(seed=SEED,weights=new.PIN,backend=engine.backend,native_calls=engine.calls,
                      old_ast_counts_at_most_depth=forms,score=dict(scores),
                      safe_templates=safe_templates,total_templates=all_templates,
                      symbolic_new_safe_asts=safe_templates*7**6,
                      symbolic_overflow_asts=(all_templates-safe_templates)*7**6,
                      witness=witness,case_digest=digest.hexdigest(),
                      pins={p.name:sha256(p.read_bytes()).hexdigest() for p in
                            [Path(__file__),Path(old.__file__),Path(new.__file__),Path(ref.__file__)]}),
                     indent=2,sort_keys=True))


if __name__=='__main__':
    main()
