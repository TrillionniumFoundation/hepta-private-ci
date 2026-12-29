"""Read pinned original triples only. A conflicting key is not a fact."""
from pathlib import Path
from hashlib import sha1,sha256
import json
from collections import defaultdict
from ..multihop_20261229.facts import number,check,questions,CAPACITY

GIT='86f8c0d357f55173fc80a1d040e3eb480e2e76a7'
EMPTY=[(1,(65535,)),(2**32-1,(65535,)),(1,(65534,))]


def bind(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def deduplicate(triples,forbidden):
    values=defaultdict(set)
    dropped=kept=count=0
    for path in triples:
        check(path,'absent original path')
        terms=[(number(q,'Q'),number(r,'P'),number(o,'Q')) for q,r,o in path]
        if (terms[0][0],tuple(r for q,r,o in terms)) in forbidden:
            dropped+=1
            continue
        kept+=1
        for q,r,o in terms:
            values[q,r].add(o)
            count+=1
    unique={k:next(iter(v)) for k,v in values.items() if len(v)==1}
    ambiguous=set(values)-unique.keys()
    return unique,ambiguous,dict(excluded_records=dropped,kept_records=kept,triples=count,
                 distinct_keys=len(values),ambiguous=len(ambiguous),unambiguous=len(unique),
                 unique_sha256=bind(sorted(unique.items())),ambiguous_sha256=bind(sorted(ambiguous)))


def support(folder,exclude):
    data=(Path(folder)/'MQuAKE-CF.json').read_bytes()
    check(sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==GIT,'CF source')
    original=(row['orig']['triples'] for row in json.loads(data))
    unique,amb,info=deduplicate(original,set(exclude))
    info.update(git=GIT,bytes=len(data),sha256=sha256(data).hexdigest())
    return unique,amb,info


def first_unanswered(queries,responses):
    check(len(queries)==len(responses),'record count')
    misses=[]
    for (subject,relations),prefix in zip(queries,responses):
        n=len(prefix)
        check(n<=len(relations),'step bound')
        if n<len(relations):
            misses.append((prefix[-1] if n else subject,relations[n]))
    return misses


def choose(misses,active,unique,ambiguous):
    distinct=set(misses)
    allowed=distinct-active.keys()
    check(not (ambiguous & unique.keys()),'support overlap')
    eligible=sorted(allowed & unique.keys())
    limit=CAPACITY-len(active)
    check(limit>=0,'capacity')
    return {k:unique[k] for k in eligible[:limit]},dict(misses=len(misses),distinct=len(distinct),
           already_active=len(distinct)-len(allowed),eligible=len(eligible),ambiguous=len(allowed & ambiguous),
           unknown=len(allowed-ambiguous-unique.keys()),capacity_drop=max(0,len(eligible)-limit),
           miss_keys_sha256=bind(sorted(misses)))
