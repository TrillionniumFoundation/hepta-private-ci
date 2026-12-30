"""Compare frozen SHA1 inventories and count adapters that share a tree."""
import sys
from pathlib import Path
import json,csv,subprocess,hashlib
HERE=Path(__file__).resolve().parent
PRIOR=HERE.parents[1]/'decentralized-cell-learning-r15-20261213'/'audit'
sys.path.insert(0,str(PRIOR))
import coexist
coexist.HERE=HERE
def branches(base,name):
    with (base/'updated'/(name+'_tips.csv')).open() as f:
        return {r['ref']:r['commit'] for r in csv.DictReader(f)}
def scan(repo,name,files):
    old,new=(branches(p,name) for p in (PRIOR,HERE))
    both=old.keys()&new.keys()
    change={k:len(s) for k,s in [
        ('added',new.keys()-old.keys()),('removed',old.keys()-new.keys()),
        ('moved',[i for i in both if new[i]!=old[i]]),
        ('added_commit',set(new.values())-set(old.values()))]}
    main='refs/heads/main'
    change.update(old=old[main],current=new[main])
    if name=='hepta':
        b=subprocess.check_output(['git','--no-lazy-fetch','-C',repo,'diff','--no-renames','--numstat',old[main],new[main]])
        assert b==(HERE/'main.tsv').read_bytes()
        a,d=zip(*(tuple(map(int,r.split(b'\t')[:2])) for r in b.splitlines()))
        change.update(paths=len(a),added_lines=sum(a),deleted_lines=sum(d))
    else:
        assert old[main]==new[main]
    return dict(delta=change,interface=coexist.table(name,repo,files))
if __name__=='__main__':
    t='codex-rs/hepta-'
    a=dict(coexist.HEPTA,head=t+'neuron/src/cell_head.rs',encoder=t+'neuron/src/shared_encoder.rs',
           state_split=t+'neuron/src/cell_split.rs',coordinator=t+'learning-artifacts/src/learning_iteration.rs',
           rollout=t+'ndu/src/generation_rollout.rs',split_projection=t+'plasticity/src/cell_split_topology.rs',
           terminal='qualification/decentralized-cell-learning-r17-20261214/native/native_blocks.rs')
    b=dict(coexist.CHAIN)
    print(json.dumps(dict(hepta=scan(sys.argv[1],'hepta',a),chain=scan(sys.argv[2],'chain',b)),indent=2,sort_keys=True))
