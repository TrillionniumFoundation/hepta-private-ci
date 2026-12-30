"""Before score release, submit every fixed arm over the unlabeled permutation."""
from pathlib import Path
import json,sys,time
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from story_organ import readouts,change,seal,PairCell,set_up,require,digest
from story_self import run
from story_weights import encode
from eventfield_build import ELF
TEST='8ae68715f422b7dd8b3bf4cf2d9c69470199fc128ef8b00fa2e2b680c7596ddd'
CHILD='1285074ffedf516e216d8ea950ac8f1d67f91fa781300e1054917f108f2cc582'
ARMS='seed visit main greedy early current static single ungrouped reset reverse host'.split()
def infer(elf,test,out):
    start=time.monotonic()
    require(not out.exists())
    # Synthesize before reading the corpus. No label input is supplied.
    field=ROOT/'story_field.json'
    head=ROOT/'lexical_head.json'
    table,record=run(elf,field,head)
    require(seal(table)==CHILD)
    models=set_up(field,head,elf,table)
    engine=models['main'].eng
    greedy=change(models['seed'].w,record['greedy_final']['block'],True)
    require(seal(greedy)==record['greedy_final']['sha'])
    models['greedy']=PairCell(greedy,engine,readouts(head)[0])
    del models['order']
    require(set(ARMS)==set(models))
    b=test.read_bytes()
    require(digest(b)==TEST)
    rows=list(map(json.loads,b.splitlines()))
    require(len(rows)==20000 and all(set(z)=={'story','question'}and
        type(z['question'])is str and type(z['story'])is list and
        all(type(s)is str for s in z['story'])for z in rows))
    out.mkdir(mode=0o700)
    outputs={}
    log={}
    for tag in ARMS:
        cell=models[tag]
        before=engine.rows
        results=[cell.infer(z['story'],z['question'],tag=='main')for z in rows]
        require(len(results)==20000 and all(type(y)is str for y in results))
        data=b''.join((json.dumps(s,ensure_ascii=False)+'\n').encode('utf-8')for s in results)
        p=out/(tag+'.jsonl')
        with p.open('xb')as f:f.write(data)
        outputs[tag]=digest(p.read_bytes())
        log[tag]=dict(empty=results.count(''),events=engine.rows-before,weights=seal(cell.w))
    require(outputs['main']==outputs['host'])
    deps='story_self.py story_organ.py story_cell.py story_weights.py story_field.json lexical_head.json lexical_projection.py core_small.py mq_synapse.py eventfield_build.py eventfield_native.py eventfield.hepta'.split()
    sig=dict(program=digest(Path(__file__).read_bytes()),input=TEST,outputs=outputs)
    with (out/'seal.json').open('xb')as f:f.write(encode(sig))
    return dict(seal=digest((out/'seal.json').read_bytes()),capture=sig,stats=log,
                physical={n:digest((ROOT/n).read_bytes())for n in deps},elf=ELF,
                n=len(rows),calls=engine.calls,events=engine.rows,elapsed=time.monotonic()-start,
                self_sha=digest(encode(record)),gpu=False)
if __name__=='__main__':print(json.dumps(infer(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
