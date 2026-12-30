"""After prediction only. Cross-check path eligibility and names against the chosen row and all scopes."""
import sys,json
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from worlds import *
from score import normalize,gold
from graph import key
def score(rows,src,dst,tag):
    groups=batches(rows)
    assert json.loads(pack(groups))==json.loads((src/(tag+'_batch.json')).read_bytes())
    prompts=inputs(rows)[1]
    seal=json.loads((dst/(tag+'_seal.json')).read_bytes())
    data=(dst/(tag+'_answers.json')).read_bytes()
    assert sha(data)==seal['predictions'] and sha(pack(prompts))==seal['questions']
    pred=json.loads(data)
    assert len(pred)==len(rows)*3
    edges=inputs(rows)[0]
    lex=Dictionary([*manual(),*edges])
    base,_=lex.encode(manual())
    stats=defaultdict(Counter)
    own=Counter()
    tm=defaultdict(Counter)
    for i,r in enumerate(rows):
        golds=gold(r)
        facts,_=lex.encode(inputs([r])[0])
        ref=tuple((lex.ids.get(key(x),0),int(rel[1:]),lex.ids.get(key(y),0))
              for (x,_,y),(_,rel,_) in zip(r['orig']['new_triples_labeled'],r['orig']['new_triples'],strict=True))
        votes=defaultdict(list)
        for sample in pred[3*i:3*i+3]:
            for v,(p,d) in sample.items():
                for k,label in p.items():
                    n=v+'_'+k
                    val=0 if not label else 1 if normalize(label) in golds else -1
                    votes[n].append(val)
                    stats[n][{0:'silent',1:'correct',-1:'wrong'}[val]]+=1
                if v!='bound':continue
                if not p['agree']:continue
                right=normalize(p['agree']) in golds
                status='correct' if right else 'wrong'
                t=tuple(map(tuple,d['winner']))
                assert p['agree']==lex.labels[t[-1][2]]
                own_support=all(facts.get((a,b),base.get((a,b)))==(c,) for a,b,c in t) and any((a,b) in facts for a,b,c in t)
                own[status+'_local']+=int(own_support)
                own[status+'_foreign']+=int(not own_support)
                own[status+'_reference_path']+=int(t==ref)
                own[status+'_single_transaction']+=int(d['winning']==1)
                tm[len(ref)][status]+=1
        for name,case in votes.items():
            stats[name].update(any=int(1 in case),all=int(all(x==1 for x in case)))
    for c in stats.values():
        c['utility']=c['correct']-4*c['wrong']
        assert c['correct']+c['wrong']+c['silent']==len(pred)
    return dict(arms=stats,source=own,hops=tm)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    old,new,src,dst=map(Path,sys.argv[1:])
    print(json.dumps(dict(dev=score(checked((old/NAME).read_bytes()),src,dst,'dev'),
                          new=score(split(old,new)[0],src,dst,'new')),sort_keys=True,indent=1))
