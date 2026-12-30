"""Developer replay only. Read the old CF prior triples and declared edits.
No question, reference endpoint, alternative chain or test prediction is used.
"""
from pathlib import Path
import sys,json
from hashlib import sha256
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_branch as b
PIN='f82091cbb668cef8f2537f79f1768af1840184450b347ff8c344336090ddc71e'

def load(path):
    data=path.read_bytes()
    b.check(sha256(data).hexdigest()==PIN,'input')
    A=json.loads(data)
    A.sort(key=lambda c:sha256(('hepta-mquake-v1:'+str(c['case_id'])).encode()).digest())
    b.check(len(A)==3000,'prior')
    D={}
    for c in A:
        for s,p,y in c['orig']['triples']:
            b.check(D.setdefault((s,p),y)==y,'parent consistency')
    tasks=[]
    for c in A[600:]:
        E={}
        for (s,p,y),m in zip(c['orig']['edit_triples'],c['requested_rewrite'],strict=True):
            b.check(p==m['relation_id'] and y==m['target_new']['id'],'action')
            b.check(E.setdefault((s,p),y)==y,'local consistency')
        triples=c['orig']['triples']
        x=triples[0][0];rels=tuple(t[1] for t in triples)
        pre,old=b.walk(D,{},x,rels)
        b.check(pre[1:]==tuple(t[2] for t in triples),'original path')
        after,new=b.walk(D,E,x,rels)
        tasks.append((x,rels,E,pre,old,after,new,b.union(E,new)))
    b.check(len(D)==3784 and len(tasks)==2400 and sum(len(z[2]) for z in tasks)==4925,'scope')
    return D,tasks

def summary(req):
    cert=b.solve(req,node_limit=3000)
    b.verify(req,cert)
    return dict(n=len(req),edges=cert['edges'],single_key=len(b.graph(req)[1]),
                clique=len(cert['clique']),lower=cert['lower'],upper=cert['upper'],
                optimal=cert['optimal'],search=cert['branches_visited'],
                proof_length=len(cert['excluded']['preorder']) if cert['excluded'] else 0),cert['colors']

def audit(D,tasks):
    metrics={};components={}
    for k,label in ((4,'prior'),(2,'writes'),(6,'reads'),(7,'reads_and_writes')):
        req=[t[k] for t in tasks]
        stats,colors=summary(req)
        metrics[label]=stats
        if k==7:
            groups=b.merge_groups([t[2] for t in tasks],colors)
            for i,(x,path,e,pre,old,after,new,full) in enumerate(tasks):
                trace,_=b.walk(D,groups[colors[i]],x,path)
                b.check(trace==after and b.matches(D,groups[colors[i]],full),'branch replay')
            stats['all_paths_verified']=True
            for rule,selector in [('shared',lambda t:0),('hops',lambda t:len(t[1])),
                                  ('first_relation',lambda t:t[1][0]),('relations',lambda t:t[1])]:
                verdict=b.partition(req,[selector(t) for t in tasks])
                verdict.pop('first_pair');components[rule]=verdict
    return dict(metrics=metrics,partitions=components)

def run(path):
    D,tasks=load(path)
    kept=[];E={};raw=Counter()
    for row in tasks:
        x,rels,e,pre,old,after,new,full=row
        raw['local_changed_trace']+=pre!=after
        raw['old_trace_conflicts_own_writes']+=not b.matches(D,e,old)
        raw['missing_after']+=after[-1] is None
        raw['unused_writes']+=len(set(e)-set(new))
        if all(k not in E or E[k]==v for k,v in e.items()):
            E.update(e);kept.append(row)
    test=Counter()
    for x,rels,e,pre,old,after,new,full in kept:
        current,_=b.walk(D,E,x,rels)
        agree=b.matches(D,E,full)
        b.check(agree==(current==after),'single-plan characterization')
        test['kept']+=1
        test['same_trace']+=agree
        test['different_trace_same_endpoint']+=not agree and current[-1]==after[-1]
        test['same_nonempty_endpoint_but_changed']+=not agree and current[-1] is not None and current[-1]==after[-1]
        test['changed_endpoint']+=current[-1]!=after[-1]
    return dict(prior_source=PIN,prior_keys=len(D),raw=dict(raw),full=audit(D,tasks),
                consistent_writes=len(E),consistent_application=dict(test),consistent=audit(D,kept))
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
