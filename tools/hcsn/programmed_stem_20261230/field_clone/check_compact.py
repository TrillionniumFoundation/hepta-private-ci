"""Locked input and score checks, without opening feedback."""
import sys
from pathlib import Path
import run as R
from compact import Gate,SELECTED
from observe import readarray,verify_file

def replay(root,tag):
    D=R.prep(root,tag)
    manifest=R.load('DEV.json' if tag=='dev' else 'BLIND.json')
    assert manifest['observe']==R.commitment(D)
    graph=Gate(list(readarray(root/'mq_world_input'/(tag+'_batch.json'))))
    paths=[root/'mq_features'/(tag+'_input.json'),root/'mq_world_input'/(tag+'_questions.json'),
           root/'mq_world_blind'/(tag+'_answers.json')]
    logits=[]
    missing=0
    columns=0
    mask=sum(1<<(i-1) for i in SELECTED)
    table=set()
    for a,q,c in zip(*(readarray(f) for f in paths),strict=True):
        value,key=graph.sample(a,q,c)
        if not a:
            assert key is None and value is None
            missing+=1
            continue
        full=D[2][len(logits)]
        assert full&mask==key
        table.add(key)
        logits.append(value)
    assert len(logits)==len(D[1]) and R.digest(logits)==manifest['logits']['triplet']
    return dict(full=len(logits)+missing,no_candidate=missing,candidates=len(logits),
            distinct_six_bit=len(table),scores=R.digest(logits),trace_cache=len(graph.world.cache))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(R.pack({k:replay(Path(sys.argv[1]).resolve(),k) for k in ('dev','new')}).decode())
