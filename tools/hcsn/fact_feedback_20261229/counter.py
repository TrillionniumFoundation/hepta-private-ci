"""Matched acquisition controls after the original panel was scored. Diagnostic only."""
from collections import Counter
from random import Random
from time import perf_counter as now
import json,sys,tempfile
from pathlib import Path
from .lineage import ROOT,INPUT,initial,measure,Writer
from .source import support,bind,first_unanswered,choose
from .write import append,restore
from .judge import Parser,program,rederive,grade,records,direct,number,check

STORE=ROOT/'hcsn_fact_feedback_20261229'


def frequency(source,skip):
    # The support extractor has already read and pinned the very same full source.
    unique=set()
    for row in json.loads((Path(source)/'MQuAKE-CF.json').read_bytes()):
        triples=tuple((number(a,'Q'),number(b,'P'),number(c,'Q')) for a,b,c in row['orig']['triples'])
        if (triples[0][0],tuple(p for q,p,o in triples)) not in skip:
            unique.add(triples)
    freq=Counter()
    for path in unique:freq.update(set((q,p) for q,p,o in path))
    return freq,len(unique)


def score_diff(response,old):
    return dict(correct=response.count(1),wrong=response.count(-1),net=sum(response),
                net_change=sum(response)-sum(old),n=len(response),
                lost=sum(x==1 and y!=1 for x,y in zip(old,response)),
                newly_correct=sum(x!=1 and y==1 for x,y in zip(old,response)))


def report(kit,source,writer):
    start=now()
    lineage=json.loads((STORE/'LINEAGE.json').read_bytes())
    study=json.loads((STORE/'JUDGE.json').read_bytes())
    model,_,db,x=initial(kit,source,writer)
    extra,amb,info=support(source,x)
    check(info==lineage['source'],'full source')
    actual=rederive(db,x,extra,amb,lineage)
    merged={k:v for d in actual for k,v in d.items()}
    n=len(merged)
    rows=records(source,INPUT)
    parser=Parser.from_folder(source)
    en=[[program(parser.parse(z)) for z in r['questions']] for r in rows]
    union=sorted(set(x)|{q for line in en for q in line if q})
    frozen,old=measure(model,union)
    check(old['paths']==study['seals'][0]['physical']['paths'] and frozen==direct(db,union),'frozen')
    index=dict(zip(union,frozen))
    stale={}
    per_group=[]
    for g in range(4):
        prompts=[q for q in x if q[0]%10==g]
        missing=first_unanswered(prompts,[index[q] for q in prompts])
        proposed,_=choose(missing,db,extra,amb)
        per_group.append(dict(group=g,initial_count=len(proposed),new_if_frozen=len(proposed.keys()-stale.keys()),
            sequential_only_this_round=len(actual[g].keys()-proposed.keys()),
            repeated=len(proposed.keys()&stale.keys())))
        stale.update(proposed)
    pooled=dict(sorted(list(stale.items())[:n]))
    positions=[j for j,q in enumerate(x) if q[0]%10>=6]
    arms=[[(i,x[i]) for i in positions],[(i,q) for i in positions for q in en[i]]]
    probes=sorted({q for block in arms for i,q in block if q})
    gold=[number(row['orig']['new_triples'][-1][2],'Q') for row in rows]
    names=['structured','english']
    refs=[([q for i,q in block],[gold[i] for i,q in block]) for block in arms]
    initial_y=[grade(qs,index,labels) for qs,labels in refs]
    def score(tab):
        return {name:score_diff(grade(qs,tab,ys),base) for name,(qs,ys),base in zip(names,refs,initial_y)}
    def cheap(add):
        return score(dict(zip(probes,direct({**db,**add},probes))))
    def physical(add):
        checkpoint=model.digest()
        trace,cost=append(model,dict(sorted(add.items())),writer)
        digest=model.digest()
        out,perf=measure(model,probes)
        check(out==direct({**db,**add},probes),'counterfactual physical')
        restore(model,trace)
        check(model.digest()==checkpoint,'restore')
        return dict(score=score(dict(zip(probes,out))),physical=perf,writes=cost,digest=digest,restored=True)
    arm=physical(pooled)
    print('stale physical',len(pooled),flush=True,file=sys.stderr)
    final=cheap(merged)
    deletions=[]
    for i,k in enumerate(sorted(merged)):
        reduced={a:b for a,b in merged.items() if a!=k}
        res=cheap(reduced)
        loss={name:{metric:final[name][metric]-res[name][metric] for metric in ('correct','wrong','net')}
              for name in names}
        deletions.append(dict(ordinal=i,omit_sha256=bind(k),loss=loss))
    concentration={}
    seen={}
    for name in names:
        ordered=sorted(deletions,key=lambda r:(-r['loss'][name]['net'],r['ordinal']))
        ids=[item['ordinal'] for item in ordered[:3]]
        def minus(count):
            return {a:b for i,(a,b) in enumerate(sorted(merged.items())) if i not in ids[:count]}
        if ids[0] not in seen:
            seen[ids[0]]=physical(minus(1))
        single=seen[ids[0]]
        check(single['score']==cheap(minus(1)),'largest removal')
        concentration[name]=dict(ids=ids,single=single,remove_top3_jointly=cheap(minus(3)),
                                  useful=sum(row['loss'][name]['net']>0 for row in deletions))
    freq,num=frequency(source,set(x))
    pool=sorted(extra.keys()-db.keys())
    check(len(pool)==study['all_extra']['optional_keys'] and set(pool)<=freq.keys(),'pool')
    ranked=sorted(pool,key=lambda k:(-freq[k],k))
    def select(keys):
        return cheap({k:extra[k] for k in keys[:n]})
    rng=Random(20261229)
    rand=[select(rng.sample(pool,n)) for _ in range(1000)]
    controls={}
    for name in names:
        vals=sorted(s[name]['net_change'] for s in rand)
        controls[name]=dict(mean=sum(vals)/len(vals),range=[vals[0],vals[-1]],median=vals[499],
               ge_sequential=sum(y>=final[name]['net_change'] for y in vals),net_histogram=dict(Counter(vals)))
    return dict(feedback_seal=lineage['seal'],initial=old,per_group=per_group,pooled_all=len(stale),
          pooled_used=len(pooled),sequential_only=len(merged.keys()-pooled.keys()),
          pooled_only=len(pooled.keys()-merged.keys()),same_assignments=pooled==merged,one_shot=arm,
          pooled_unlimited=cheap(stale),sequential=final,concentration=concentration,removals=deletions,
          other_paths=num,pool=len(pool),frequency=select(ranked),id_order=select(pool),random_1000=controls,
          random_sha256=bind(rand),seconds=now()-start)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(report(Path(sys.argv[1]),Path(sys.argv[2]),Writer(tmp)),indent=2))
