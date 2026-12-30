"""Additional accounting by edit overlap, without changing the global counterfactual graph."""
import sys,json
from pathlib import Path
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from transfer import split,checked,NAME,inputs,normalize,sha,pack
from score import gold
from graph import Dictionary,manual,key
def group(old,new,out):
    rows,info=split(old,new)
    prev=checked((old/NAME).read_bytes())
    all_edited=inputs(rows)[0]
    train=set(inputs(prev)[0])
    parents={(key(a),r) for a,r,b in train}
    lex=Dictionary([*manual(),*all_edited])
    edit,_=lex.encode(all_edited)
    prior,_=lex.encode(manual())
    union={**prior,**edit}
    active={(a,r):v[0] for (a,r),v in union.items() if len(v)==1}
    seal=(out/'receipt.json').read_bytes()
    assert seal==(D/'FIRST_SEAL.json').read_bytes()
    p=json.loads(seal)
    raw=(out/'predicted.json').read_bytes()
    assert p['prediction']==sha(raw) and p['models']['base']['lex']==lex.digest
    seq=json.loads(raw)
    counts=Counter()
    panels=defaultdict(lambda:defaultdict(Counter))
    for i,row in enumerate(rows):
        updates=inputs([row])[0]
        prior_seen=sum(t in train for t in updates)
        addr_seen=sum((key(a),r) in parents for a,r,b in updates)
        frozen=[(lex.ids.get(key(x),0),int(r[1:]),lex.ids.get(key(y),0)) for x,r,y in updates]
        complete=all(active.get((a,r))==b for a,r,b in frozen)
        which=['all','seen_none' if prior_seen==0 else 'seen_every' if prior_seen==len(updates) else 'seen_some',
               'key_none' if addr_seen==0 else 'key_some','single_value' if complete else 'conflict']
        g=gold(row)
        for k in which:
            counts[k]+=1
            for m in ('base_plain','base_flat','base_agree','base_quiet','extra_agree'):
                pred=[d[0][m] for d in seq[3*i:3*i+3]]
                vs=[1 if y and normalize(y) in g else -1 if y else 0 for y in pred]
                z=panels[k][m]
                z.update(correct=vs.count(1),wrong=vs.count(-1),refused=vs.count(0),
                    any=int(1 in vs),all=int(all(v==1 for v in vs)),utility=vs.count(1)-4*vs.count(-1))
    assert counts['seen_none']==info['retained']-info['same_case_edit']
    return dict(counts=counts,results=panels,edit_clashes=sum(len(v)>1 for v in edit.values()))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    print(json.dumps(group(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
