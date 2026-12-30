"""Partition the full corpus by overlap, without new-chain or answer access."""
from pathlib import Path
import sys,json
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_remainder_filter import read,clean,req,tm as t
from mq_runner import check,file,requests,baseline,norm,facts
def split(full,v2,tem):
    all_items=read(full)
    past=facts.load(v2)+t.load(tem)
    oldchains={clean(c) for c in past}
    oldpaths={baseline(c) for c in past}
    oldsets={req(c) for c in past}
    oldfacts=set().union(*oldsets)
    oldtext={norm(q) for c in past for q in c['questions']}
    take=[]
    for c in all_items:
        if clean(c) in oldchains or baseline(c) in oldpaths or req(c) in oldsets:continue
        if not all(norm(q) not in oldtext for q in c['questions']):continue
        take.append(c)
    check(len(take)==4767 and sum(len(c['questions']) for c in take)==14301,'extent')
    return all_items,take,oldfacts

def tasks(items):
    out=[]
    for c in items:
        actions,labels,error=requests(c)
        check(not error and len(actions)>0,'incompatible edits')
        # Remove the entire grading context before passing to the predictor.
        out.append((tuple(c['questions']),actions,labels))
    return out
def structure(src):
    full,items,old=split(*src)
    table,names,obs=facts.graph(full)
    vs=defaultdict(set)
    for c in items:
        for k,v in req(c):vs[k].add(v)
    return dict(sources=[file(p) for p in src],n=len(items),no_prior_atom=sum(not old.intersection(req(c)) for c in items),
        old_keys=len(table),ambiguous=sum(len(v)!=1 for v in table.values()),
        unique_edit_sets=len({req(c) for c in items}),request_keys=len(vs),distinct_key_target=sum(map(len,vs.values())),
        disagreements=sum(len(v)>1 for v in vs.values()),alternatives=max(map(len,vs.values())),
        physical_changes=sum(len(d) for q,d,n in tasks(items)),widths=dict(Counter(len(req(c)) for c in items)))
if __name__=='__main__':print(json.dumps(structure(list(map(Path,sys.argv[1:]))),sort_keys=True))
