"""Namespace six source graphs before a single install. No gold objects used for packing."""
from hashlib import sha256
from ..multihop_20261229.facts import tables,records,questions,check,direct
from ..pathquestion_20261229.source import load,PAIR,OOV,UNKNOWN
from ..fact_feedback_20261229.source import support,bind

SIZES={'0.1B':(1024,24),'0.5B':(2048,30),'1B':(2560,38)}
NAMES=('CF-3k-v2','T',*PAIR)
COUNTS=(9648,1918,1130,2478,2968,3825)
MASK=2**29-1


def sources(mq,pq):
    for name in NAMES[:2]:
        rows=records(mq,name)
        queries=questions(rows)
        _,before,after=tables(rows)
        extra=support(mq,queries)[0] if name==NAMES[0] else {}
        yield name,{**extra,**before,**after},queries
    for name in NAMES[2:]:
        _,db,_,_,_,samples,meta=load(pq,name)
        check(not meta['inputs']['invalid'] and not meta['inputs']['unknown'],'invalid graph')
        yield name,db,[(s,rels) for line,h,s,rels in samples]


def tag(entity,i):
    check(1<=i<=6 and 1<=entity<=MASK,'entity capacity')
    return (i<<29)|entity


def priority(key):
    s,p=key
    return sha256(f'six\0{s}\0{p}'.encode('ascii')).digest(),s,p


def panel(mq,pq):
    all_db={}
    ordered={}
    for i,(name,db,q) in enumerate(sources(mq,pq),1):
        check(len(db)==COUNTS[i-1] and 0 not in db.values(),'source count')
        all_db.update({(tag(a,i),r):tag(b,i) for (a,r),b in db.items()})
        ordered[name]=[(tag(a,i),r) for a,r in q]
    keys=sorted(all_db,key=priority)
    queries=sorted({q for group in ordered.values() for q in group})
    check(len(all_db)==sum(COUNTS) and tuple(ordered)==NAMES,'namespace')
    return all_db,keys,queries,ordered


def describe(db,keys,q,order):
    return dict(keys=len(keys),programs=len(q),order_sha256=bind(keys),
            stored_sha256=bind([(k,db[k]) for k in keys]),input_sha256=bind(q),
            namespaces={name:dict(facts=sum(k[0]>>29==i for k in keys),rows=len(y),distinct=len(set(y)))
                        for i,(name,y) in enumerate(order.items(),1)})


def coverage(q,predicted,expected,order):
    output=dict(zip(q,predicted))
    ref=dict(zip(q,expected))
    metrics={}
    for i,(name,raw) in enumerate(order.items(),1):
        y=[output[x] for x in raw]
        metrics[name]=dict(n=len(y),completed=sum(len(a)==len(x[1]) for x,a in zip(raw,y)),
            equal_all_facts=sum(ref[x]==a for x,a in zip(raw,y)),paths_sha256=bind(y),
            outside=sum(any(obj>>29!=i for obj in a) for a in y))
    return metrics
