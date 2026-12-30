"""Second, separately locked extension. Its design used TRAIN.json, never evaluation labels."""
from edit import HERE,SEEDS,compile_models,relation_graph,direct_graph,seed,decode,version,sha,json,Counter
from train import locked
from argparse import ArgumentParser
from pathlib import Path

def old_pair_risk(old,new,names):
    return sum(len((old.get(s,set())^new.get(s,set()))&names) for s in names)
def overlap(new,w):
    return any(new.startswith(s+' ') for r,s in w)
def recruit(field,global_guard,project,single):
    active=seed()
    values=field.read(active)
    graph=relation_graph(field.forms,values)
    report=[]
    while True:
        candidates=field.proposals(active,True)
        if not candidates:break
        count=Counter()
        for patch in candidates:
            w=active.copy()
            for key in patch:w[key]=field.ticks[2]
            if global_guard and overlap(patch[0][1],active):
                count['reject_global']+=1
                continue
            affected=set.union(*(field.post.get(key,set()) for key in patch))
            y=values.copy()
            for i in affected:y[i]=decode(field.forms[i],w)
            if any(values[i] is not None and y[i]!=values[i] for i in affected):
                assert not global_guard
                count['reject_slot']+=1
                continue
            next_graph=relation_graph(field.forms,y)
            delta=old_pair_risk(graph,next_graph,{s for r,s in active})
            if project and delta:
                count['reject_existing_membership']+=1
                continue
            count['old_membership_changes']+=delta
            count['extended_old_rows']+=sum(1 for u in graph if graph[u]!=next_graph.get(u,set()))
            count['accepted']+=1
            count['new_pairs']+=sum(int(values[i] is None and y[i] is not None) for i in affected)
            values,active,graph=y,w,next_graph
        assert field.read(active)==values and direct_graph(field.forms,values)==graph
        report.append(dict(metrics=dict(count),role_entries=len(active),
              answered=sum(v is not None for v in values),version=version(active)))
        if not count['accepted'] or single:break
    return active,report

def encode(w):
    # Do not publish the source utterances or token strings.
    return {sha(k.encode()):[w.get((0,k),0),w.get((1,k),0)] for k in sorted({v for r,v in w})}

def extra(field,models):
    logs={}
    for name,global_rule,project,single in [
            ('old_pairs_once',False,True,True),('old_pairs',False,True,False),
            ('all_prefixes',True,False,False),('all_prefixes_pairs',True,True,False)]:
        models[name],logs[name]=recruit(field,global_rule,project,single)
    return logs

def freeze():
    locked()
    return {s:sha((HERE/s).read_bytes()) for s in ['LOCK.json','TRAIN.json','EXTENSION_ZH.md',
        'extended.py','compare.py','readout.py']}
def compile_extra(path):
    assert freeze()==json.loads((HERE/'EXTEND_LOCK.json').read_bytes())
    field,models,rep=compile_models(path)
    assert rep['fingerprints']==json.loads((HERE/'TRAIN.json').read_bytes())['fingerprints']
    logs=extra(field,models)
    return dict(journal=logs,rows={k:encode(w) for k,w in models.items() if k!='raw'},
        versions={k:version(w) for k,w in models.items()},lock=sha((HERE/'EXTEND_LOCK.json').read_bytes()))

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--freeze',action='store_true')
    a=p.parse_args()
    print(json.dumps(freeze() if a.freeze else compile_extra(a.folder),sort_keys=True,indent=1))
