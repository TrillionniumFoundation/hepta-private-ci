"""Evaluate six graphs using fixed inputs after checking the physical output binding."""
from collections import defaultdict
from pathlib import Path
import json,sys
from .panel import panel,NAMES,SIZES,tag,check,bind,direct,MASK
from ..pathquestion_20261229.judge import gold,pinned
from ..pathquestion_20261229.source import load
from ..multihop_20261229.facts import records,number


def answers(mq,pq):
    out={}
    for i,name in enumerate(NAMES,1):
        if i<3:
            out[name]=[{tag(number(r['orig']['new_triples'][-1][2],'Q'),i)} for r in records(mq,name)]
        else:
            ids=load(pq,name)[0]
            out[name]=[{tag(ids[z],i) for z in terms} for terms in gold(pinned(pq,name))]
    return out


def score(q,y,gold,namespace):
    check(len(q)==len(y)==len(gold),'row count')
    done=[j for j,r in enumerate(y) if len(r)==len(q[j][1])]
    correct=sum(y[j][-1] in gold[j] for j in done)
    return dict(n=len(q),correct=correct,wrong=len(done)-correct,missing=len(q)-len(done),
                cross=sum(any(x>>29!=namespace for x in r) for r in y))


def judge(mq,pq,raw):
    db,keys,q,order=panel(mq,pq)
    labels=answers(mq,pq)
    evals={}
    def assess(method,out):
        response=dict(zip(q,out))
        by_graph={n:score(xs,[response[x] for x in xs],labels[n],i) for i,(n,xs) in enumerate(order.items(),1)}
        evals[method]=dict(total={k:sum(a[k] for a in by_graph.values())
                for k in ('n','correct','wrong','missing','cross')},by_graph=by_graph)
    for size in [*SIZES,'loop','snap']:
        w=size if size!='snap' else 'loop'
        rec=json.loads((raw/(w+'.json')).read_text())
        outputs=json.loads((raw/(size+'.paths')).read_bytes())
        check(len(outputs)==len(q) and rec['panel']['input_sha256']==bind(q),'programs')
        check(rec['snapped' if size=='snap' else 'paths']==bind(outputs),'sealed')
        assigned=keys[:rec['slots']]
        table=direct({k:db[k] for k in assigned},q)
        check(rec['panel']['stored_sha256']==bind([(k,db[k]) for k in assigned]),'installation')
        check(bind(table)==bind(outputs),'same-budget match')
        assess(size,outputs)
    assess('all_facts_table',direct(db,q))
    # Per-graph separate loading at each capacity, counting no swapping cost.
    for size,(width,layers) in SIZES.items():
        separate={}
        for i in range(1,7):
            a=[k for k in keys if k[0]>>29==i]
            separate.update({k:db[k] for k in a[:width*(layers//4)]})
        assess('separate_'+size,direct(separate,q))
    # Deliberate namespace erasure. Lower namespace number wins a duplicate. No labels affect it.
    clean={}
    for (s,r),o in sorted(db.items()):
        clean.setdefault((s&MASK,r),o)
    y=[]
    for s,rs in q:
        row=[]
        for p in rs:
            s=clean.get((s&MASK,p))
            if s is None:break
            row.append(s)
        y.append(row)
    assess('tag_erasure',y)
    return evals


if __name__=='__main__':
    print(json.dumps(judge(*map(Path,sys.argv[1:4])),indent=2))
