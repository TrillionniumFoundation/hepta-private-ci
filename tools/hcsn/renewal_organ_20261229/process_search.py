"""Before reading any corpus, choose a compound gate by relational self-consistency."""
import sys,json,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_tracker import *
from itertools import permutations
def probes():
    for name in ('copper','parcel','ticket','marble'):
        x=name.capitalize()
        for a,b in permutations(('pad','drawer','box','shelf','cart'),2):
            at=f'{x} is in the {a}.'
            to=f'{x} moved into the {b}.'
            filler='The bell rings.'
            yield 'delay',name,[at],-1,[at,filler],-1
            yield 'refer',name,[to],-1,[at,f'It moved into the {b}.'],-1
            yield 'alternate',name,[to],-1,[at,f'{x} moved to the {b}.'],-1
            yield 'change',name,[f'{x} disappears.'],-1,[at,f'{x} turns into a souvenir.'],-1
            yield 'prior',name,[at],-1,[f'{x} moves from the {a} into the {b}.'],0
            yield 'inert',name,[at],-1,[filler,at],-1
def search(parent,parser,engine):
    base=Tracker(parser,engine,parent,verify=True)
    samples=[]
    for role,n,x,i,y,j in probes():
        ref=base.track(x,n)[i]
        if role!='change':require(ref not in ('-','?'))
        else:require(ref=='-')
        samples.append((role,n,x,i,y,j,ref))
    def trial(m):
        w=variant(parent,m)
        child=Tracker(parser,engine,w,verify=True)
        lost=0
        errors={}
        for role,n,x,i,y,j,ref in samples:
            lost+=child.track(x,n)[i]!=ref
            errors[role]=errors.get(role,0)+(child.track(y,n)[j]!=ref)
        return dict(mask=m,cost=sum(errors.values())+m.bit_count(),errors=errors,lost=lost,sha=digest(encode(w)))
    tests=list(map(trial,range(64)))
    feasible=[i for i in range(64)if tests[i]['lost']==0]
    best=min(tests[i]['cost']for i in feasible)
    arg=[i for i in feasible if tests[i]['cost']==best]
    require(len(arg)==1)
    winner=arg[0]
    greedy=[0]
    while True:
        z=greedy[-1]
        choices=[i for i in feasible if i|z==i and (i^z).bit_count()==1 and tests[i]['cost']<tests[z]['cost']]
        if not choices:break
        greedy.append(min(choices,key=lambda i:(tests[i]['cost'],i)))
    child=variant(parent,winner)
    require(encode(variant(child,0))==encode(parent))
    return child,dict(seed=tests[0],greedy=greedy,greedy_final=tests[greedy[-1]],winner=tests[winner],
          contrasts=len(samples),trials=tests,labels=0,rollback=digest(encode(variant(child,0))),calls=engine.calls,events=engine.rows)
def start(path,lex,elf):
    parent=author(path)
    code,_=readouts(lex)
    parser=Parser(parent,tuple(map(int,code)))
    engine=Engine(elf)
    return parent,parser,engine
if __name__=='__main__':
    child,rec=search(*start(*map(Path,sys.argv[1:4])))
    with Path(sys.argv[4]).open('xb') as out:out.write(encode(child))
    with Path(sys.argv[5]).open('xb') as out:out.write(encode(rec))
    del rec['trials']
    print(json.dumps(rec,indent=1,sort_keys=True))
