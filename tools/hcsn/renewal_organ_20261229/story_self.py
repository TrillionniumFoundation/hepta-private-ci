"""Direct finite self-edit. Create counterfactual pairs, never open an example or label file."""
from pathlib import Path
from itertools import permutations,combinations
from copy import deepcopy
from collections import Counter
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from story_organ import Engine,readouts,weights,require,PairCell,disable,seal,encode
from story_weights import ROOMS,OBJECTS,COLORS,NOUNS
CANDIDATES=('past','follow','relation','inherit')
def tests():
    for name in NOUNS[1:5]:
        for x,y,z in permutations(ROOMS[:6],3):
            def move(room):return f'{name} moved to the {room}.'
            start=[move(x),move(y)]
            yield 'visit',start,[move(z)],f'Where was {name} before the {y}?'
        for x,y in permutations(OBJECTS[:3],2):
            def take(obj):return f'{name} took the {obj}.'
            yield 'members',[take(x),take(y)],[f'{name} dropped the {x}.',take(x)],f'What is {name} carrying?'
        for x,y in permutations(COLORS,2):
            facts=['Greg is a frog.',f'Greg is {x}.',name+' is a frog.','Julius is a frog.',f'Julius is {y}.']
            yield 'inert',facts,['Lily is a swan.'],f'What color is {name}?'
def run(elf,field,lex):
    engine=Engine(elf)
    code,_=readouts(lex)
    seed=weights(field)
    disable(seed,*CANDIDATES)
    tutor=PairCell(seed,engine,code)
    data=[]
    for kind,start,end,question in tests():
        y=tutor.infer(start,question,True)
        require(y!='')
        data.append((kind,start,start+end,question,y))
    def trial(sel):
        w=deepcopy(seed)
        for name in sel:w['weights'][w['events'].index(name)][0]=1
        child=PairCell(w,engine,code)
        lost=0
        miss=Counter()
        for kind,start,whole,q,y in data:
            lost+=int(child.infer(start,q,True)!=y)
            miss[kind]+=int(child.infer(whole,q,True)!=y)
        return dict(block=list(sel),flips=len(sel),anchor_changes=lost,
            unstable=dict(miss),energy=sum(miss.values())+len(sel),sha=seal(w)),w
    search=[trial(c)for n in range(5)for c in combinations(CANDIDATES,n)]
    eligible=[(r,w)for r,w in search if not r['anchor_changes']]
    optimum=min(r['energy']for r,_ in eligible)
    solutions=[(r,w)for r,w in eligible if r['energy']==optimum]
    require(len(solutions)==1)
    best,table=solutions[0]
    cursor=set()
    greedy=[]
    while True:
        old=next(r for r,w in eligible if set(r['block'])==cursor)
        single=[r for r,_ in eligible if cursor<set(r['block'])and r['flips']==len(cursor)+1 and r['energy']<old['energy']]
        if not single:break
        pick=min(single,key=lambda v:(v['energy'],v['block']))
        greedy.append(pick['block'])
        cursor=set(pick['block'])
    recovered=deepcopy(table)
    for name in best['block']:disable(recovered,name)
    require(encode(recovered)==encode(seed))
    return table,dict(self_pairs=dict(Counter(x[0]for x in data)),seed=seal(seed),search=[r for r,w in search],
       winner=best,greedy=greedy,greedy_final=old,rollback=seal(recovered),events=engine.rows,calls=engine.calls,
       labels_read=0,gpu=False)
if __name__=='__main__':
    t,report=run(*map(Path,sys.argv[1:4]))
    with Path(sys.argv[4]).open('xb')as f:f.write(encode(t))
    print(json.dumps(report,sort_keys=True,indent=1))
