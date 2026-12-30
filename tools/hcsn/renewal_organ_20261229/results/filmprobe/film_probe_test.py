"""Exhaustive synthetic cross-check. No graph or route files read."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_probe_edit import *
from itertools import product

def reject(call):
    try:call()
    except (ValueError,TypeError):return
    raise RuntimeError('accepted invalid transaction')

def test():
    words=[''.join(p) for n in (1,2,3) for p in product('Aa',repeat=n)]
    all_edges=[(x,'A',y) for x in range(3) for y in range(3)]
    empty=Version.image([{}, {}, {}]);probes_total=0;transactions=0
    for subset in range(512):
        selected={all_edges[i] for i in bits(subset)}
        g=empty.edit(add=selected)
        starts=list(range(3))
        vector=probes(g,starts,words)
        quick=[read(g,x,w) for x in starts for w in words]
        check(vector==quick,'prefix and slow oracle')
        touched,seen,responsible,pairs=deletion_map(g,starts,words)
        for e in all_edges:
            step=g.edit(remove=[e]) if e in selected else g.edit(add=[e])
            actual=disagreements(vector,probes(step,starts,words))
            predicted=sum(1<<(x*len(words)+j) for x,j in affected(g,step,words))
            check(actual==predicted,'affected signals')
            if e in selected:
                check(actual==responsible.get(e,0),'single deletion critical edges')
            check(step.rollback() is g,'rollback')
            transactions+=1;probes_total+=len(vector)
    # Root is erased after each hop. A first-step self-loop is invisible.
    loop=empty.edit(add=[(1,'A',1)])
    check(probes(loop,range(3),words)==probes(empty,range(3),words),'isolated loop')
    reject(lambda:loop.edit(add=[(1,'A',1)]))
    reject(lambda:empty.edit(remove=[(0,'A',1)]))
    reject(lambda:empty.edit(add=[(0,'a',1)]))
    reject(lambda:empty.edit(add=[(3,'A',1)]))
    reject(lambda:empty.edit(add=[(0,'A',1)],remove=[(0,'A',1)]))
    reject(lambda:Version.image([{'A':{1}},{}]))
    reject(lambda:setattr(loop,'size',1))
    # Duplicate mentions in a single transaction have set semantics.
    edge=(0,'A',1);trial=empty.edit(add=[edge,edge])
    check(trial.writes==1 and trial[1]['a']=={0} and trial[0]['A']=={1},'duplicates')
    return dict(images=512,programs=len(words),transactions=transactions,
                paired_checks=probes_total,invalid_rejected=7,isolated_loop_hidden=True)

if __name__=='__main__':print(json.dumps(test(),sort_keys=True,indent=1))
