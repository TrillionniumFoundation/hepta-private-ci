"""Shared original facts and deterministic public split. Data remain on the evaluator."""
from pathlib import Path
from hashlib import sha256,sha1
from collections import Counter,defaultdict
import json,sys,re
PIN='6cf0904341e9910ce702641c5a24547ce23ff1e2'
def check(ok,why):
    if not ok:raise ValueError(why)
def digest(x):return sha256(x).hexdigest()
def load(p):
    b=p.read_bytes()
    check(len(b)==15383628 and sha1(b'blob %d\0'%len(b)+b).hexdigest()==PIN,'blob')
    cases=json.loads(b)
    check(len(cases)==len({d['case_id'] for d in cases})==3000,'world ids')
    check(all(len(c['questions'])==3 for c in cases),'rewrites')
    return sorted(cases,key=lambda c:digest(('hepta-mquake-v1:'+str(c['case_id'])).encode()))
def graph(cases):
    table=defaultdict(set)
    names=defaultdict(set)
    rels=defaultdict(Counter)
    for c in cases:
        original=c['orig']
        for (u,r,v),(sub,pred,obj) in zip(original['triples'],original['triples_labeled'],strict=True):
            table[u,r].add(v)
            names[u].add(sub)
            names[v].add(obj)
            rels[r][pred]+=1
    return table,names,rels
def audit(path):
    cases=load(path)
    table,names,rels=graph(cases)
    dev=cases[:600]
    m=Counter()
    shapes=set()
    combinations=Counter()
    total=0
    for item in dev:
        p=item['orig']
        shapes.add(tuple(sorted(p)))
        combinations[tuple(v[1] for v in p['triples'])]+=1
        for t,e in zip(p.get('edit_triples',[]),item['requested_rewrite']):
            m['rel']+=t[1]==e['relation_id']
            m['before']+=t[2]==e['target_true']['id']
            m['after']+=t[2]==e['target_new']['id']
            m['known']+=e['subject'] in names.get(t[0],set())
            total+=1
        m['matched_len']+=len(p.get('edit_triples',[]))==len(item['requested_rewrite'])
    return dict(splits=[len(dev),len(cases[600:])],archive=digest(path.read_bytes()),
        relations={k:dict(v) for k,v in rels.items()},keys=len(table),ambiguous=sum(len(v)>1 for v in table.values()),
        entities=len(names),formats=sorted(shapes),requests=total,develop=dict(m),
        top_patterns=sorted(combinations.items(),key=lambda kv:-kv[1])[:22],
        request_schema=sorted(dev[0]['requested_rewrite'][0]))
if __name__=='__main__':print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=1))
