"""Check all readout variants on counterfactuals, verify activation and invalid transitions."""
import sys,json
from pathlib import Path
from random import Random
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from story_blind import ARMS,CHILD
from story_self import run,tests
from story_organ import *
from eventfield_native import bank
def test(elf):
    field=ROOT/'story_field.json'
    head=ROOT/'lexical_head.json'
    winner,report=run(elf,field,head)
    require(seal(winner)==CHILD)
    models=set_up(field,head,elf,winner)
    engine=models['main'].eng
    greedy=change(models['seed'].w,report['greedy_final']['block'],True)
    models['greedy']=PairCell(greedy,engine,readouts(head)[0])
    del models['order']
    require(set(ARMS)==set(models))
    n=0
    unstable={k:0 for k in ARMS}
    for kind,x,d,q in tests():
        ref=models['seed'].infer(x,q,True)
        out={k:models[k].infer(x+d,q,True)for k in ARMS}
        require(out['host']==out['main']==ref)
        for k in ARMS:unstable[k]+=int(out[k]!=ref)
        n+=1
    e=Engine(elf)
    r=Random(527)
    for length in [1,4096]+[r.randint(2,199)for _ in range(256)]:
        w=bank([[r.randrange(2),r.randrange(2)]for j in range(32)])
        stream=[(r.randrange(32),r.randint(1,14),r.randint(0,14),r.randrange(4),r.choice([0,0,r.randrange(15)]),j)for j in range(length)]
        e.step(stream,w,True)
    rejects=0
    w=bank([[1,0],[1,1]]+[[0,0]]*30)
    stream=[(0,1,3,0,0,1),(0,1,3,0,0,2),(1,2,1,0,0,3),(0,1,4,0,0,4),(0,2,4,1,3,5)]
    s=e.step(stream,w,True)
    require(s[3:9]==[4,3,4,3,0,3])
    for op,d,v,k,c in [(32,1,3,0,0),(0,0,0,0,0),(0,512,1,0,0),(1,2,512,0,0),(1,1,1,512,0),(0,3,0,1,512)]:
        try:e.step(stream+[(op,d,v,k,c,1)],w)
        except ValueError:rejects+=1
    require(rejects==6)
    return dict(anchors=n,unstable=unstable,model=CHILD,greedy=seal(greedy),differential=e.calls-rejects,
       rows=e.rows,malformed=rejects,qa_calls=engine.calls,source=digest(Path(__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=1))
