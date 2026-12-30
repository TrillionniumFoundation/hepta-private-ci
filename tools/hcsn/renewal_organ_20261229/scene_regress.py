"""Post-seal structural regression. Facts only, no task number or labels."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from story_organ import set_up,change,readouts,seal
from story_scene import Scene,BLOCKS,require
from story_blind import TEST,digest
from story_weights import NOUNS,ROOMS,OBJECTS
from itertools import permutations

def mixed(old,safe,strict):
    stats={}
    def check(test,lines,q,ref):
        t=stats.setdefault(test,dict(n=0,legacy=0,separate=0,transfer=0))
        t['n']+=1
        for k,model in zip(['legacy','separate','transfer'],[old,safe,strict]):
            t[k]+=int(model.infer(lines,q,True)==ref)
    for x,y in permutations(ROOMS,2):
        for item in OBJECTS:
            start=[f'Emily went to the {x}.',f'Emily went to the {y}.']
            movers=NOUNS[1:9]
            start.extend(f'{a} moved to the {x}.' for a in movers)
            start.append(f'Mary picked up the {item}.')
            for a,b in zip(movers,movers[1:]):start.append(f'{a} gave the {item} to {b}.')
            check('ledger',start,f'Where was Emily before the {y}?',x)
            small=[f'Mary went to the {x}.',f'John went to the {y}.',f'Mary got the {item}.',f'Mary gave the {item} to John.']
            check('transfer',small,f'Where is the {item}?',y)
            relation=f'The {x} is north of the {y}.'
            check('spatial_first',[relation]+small,'What is north of the '+y+'?',x)
            check('people_first',small+[relation],'What did Mary give to John?',item)
            # id 0,1 are Mary and John, then 2,3,4,5,6,7,8,9 are grid names.
            # Spatial 6 -> 8 has legacy address 428, also the giver to John of football.
            if item in ('football','milk'):
                corners=[r for r in ROOMS if r not in (x,y)][:6]+[x,y]
                coords=[f'The {a} is north of the {b}.' for a,b in zip(corners[::2],corners[1::2])]
                dest=corners[6+(item=='milk')]
                conflict=f'The {dest} is south of the {corners[4]}.'
                check('edge_alias',small+coords+[conflict],f'Who gave the {item} to John?','Mary')
                check('pair_alias',small+coords+[conflict]+small[2:],f'Is the {dest} south of the {corners[4]}?','yes')
    for kind,d in stats.items():
        require(d['transfer']==d['n'])
        if kind!='transfer':require(d['separate']==d['n'])
    return stats

def run(elf,path,seal_path):
    head=ROOT/'lexical_head.json'
    models=set_up(ROOT/'story_field.json',head,elf)
    old=models['main']
    eng=old.eng
    exact,_=readouts(head)
    greedy=change(models['seed'].w,['relation'],True)
    require(digest(path.read_bytes())==TEST)
    reference=json.loads(seal_path.read_bytes())['outputs']
    models['greedy']=Scene(greedy,eng,exact)
    rows=list(map(json.loads,path.read_bytes().splitlines()))
    strict=Scene(old.w,eng,exact,True)
    safe=Scene(old.w,eng,exact)
    cases=mixed(old,safe,strict)
    results={}
    for k in ['seed','visit','main','greedy','early','current','static','single','ungrouped','transfer']:
        child=strict if k=='transfer' else Scene(models[k].w,eng,exact)
        arr=[child.infer(r['story'],r['question'],True)for r in rows]
        got=digest(b''.join((json.dumps(s)+'\n').encode()for s in arr))
        prev=reference['main' if k=='transfer' else k]
        results[k]=dict(id=got,same=got==prev,weights=seal(child.w))
    return dict(cases=cases,rows=len(rows),traces=eng.calls,events=eng.rows,arms=results,
            used=sum(map(len,BLOCKS.values())),files={k:digest((ROOT/k).read_bytes())for k in ('story_scene.py','scene_regress.py')},
            input=TEST,reference=digest(seal_path.read_bytes()))
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
