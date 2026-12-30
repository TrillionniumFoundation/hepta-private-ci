"""One pass of fixed process models and frozen statistical controls, no access to labels."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_search import start,search
from process_readout import *
import propara_prior as prior
DEV='caefb8ab58aee04406d19df25e7fc63a1b1ac6dca1cd7482796d203d25692c96'
COUNTS='d56b2f547354644a4d5a5a04800a11bfc76502667c3925298cd1325efd56ade7'
NAMES='seed short greedy causal selfedit online policy host clockoff reverse muted absent unknown name order retrieval blend'.split()
PAIRS='policy/seed policy/short policy/selfedit policy/greedy policy/online policy/host policy/clockoff policy/reverse policy/muted policy/absent policy/unknown policy/name policy/order policy/retrieval policy/blend selfedit/seed selfedit/greedy greedy/seed causal/seed online/seed online/short online/causal short/seed'.split()
def setup():
    parent,p,e=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    child,rec=search(parent,p,e)
    require(digest(encode(child))=='8e181edb4a3ec7d7d506fc74b0e542193718dfee5df96370d6cd5406a1b1961d')
    v,checks=grid(ROOT/'process_readout.json')
    direct=tuple(sum(a*((k>>j)&1)for j,a in enumerate(COEFS))for k in range(4096))
    require(tuple(v)==direct)
    _,erased=readouts(ROOT/'lexical_head.json')
    reset=Parser(parent,tuple(map(int,erased)))
    flip=Parser(parent,tuple(p.code[i//64+64*(i%64)]for i in range(4096)))
    models=dict(seed=Tracker(p,e,parent),short=Tracker(p,e,variant(parent,24),False),
        greedy=Tracker(p,e,variant(parent,rec['greedy'][-1])),causal=Tracker(p,e,child,False),
        selfedit=Tracker(p,e,child),online=Gate(parent,p,e,v,False),policy=Gate(parent,p,e,v),
        host=Gate(parent,Parser(parent,range(4096)),e,direct),
        clockoff=Gate(parent,reset,e,v),reverse=Gate(parent,flip,e,v),muted=Gate(parent,p,e,[0]*4096))
    return models,e,rec
def infer(models,row,counts):
    require(set(row)=={'participants','sentence_texts'} and all(type(a)is list and len(a)and all(type(t)is str for t in a)for a in row.values()))
    ans={k:m.predict(row)for k,m in models.items()}
    require(ans['host']==ans['policy'] and ans['short']==ans['muted'])
    for tag,value in [('absent','-'),('unknown','?')]:
        ans[tag]=[[value]*(len(row['sentence_texts'])+1)for _ in row['participants']]
    ans.update(prior.all_predictions(row,lambda k:counts.get(k,{})))
    require(set(ans)==set(NAMES))
    for z in ans.values():
        require(len(z)==len(row['participants']) and all(len(x)==1+len(row['sentence_texts']) and all(type(s)is str and s.strip()for s in x)for x in z))
    return ans
def run(src,stats,dst,pin=DEV):
    require(not dst.exists())
    models,e,rec=setup()
    counts=prior.load_counts(stats,COUNTS)
    raw=src.read_bytes()
    require(digest(raw)==pin)
    outputs={k:bytearray()for k in NAMES}
    n=m=p=0
    for row in map(json.loads,raw.splitlines()):
        n+=1;p+=len(row['participants']);m+=len(row['participants'])*len(row['sentence_texts'])
        for k,a in infer(models,row,counts).items():
            outputs[k].extend((json.dumps(a,ensure_ascii=False,separators=(',',':'))+'\n').encode())
    if pin==DEV:require((n,m,p)==(32,857,128))
    dst.mkdir(mode=0o700)
    hashes={}
    for k,b in outputs.items():
        path=dst/(k+'.jsonl')
        with path.open('xb')as f:f.write(b)
        hashes[k]=digest(path.read_bytes())
    seal=dict(program=digest(Path(__file__).read_bytes()),input=pin,outputs=hashes)
    with (dst/'seal.json').open('xb')as f:f.write(encode(seal))
    used='process_field.py process_tracker.py process_readout.py process_readout.json process_search.py story_admitted.json lexical_head.json lexical_projection.py core_small.py mq_synapse.py eventfield.b64 eventfield_native.py propara_prior.py'.split()
    return dict(seal=digest((dst/'seal.json').read_bytes()),capture=seal,counts=COUNTS,
        paragraphs=n,entities=p,post=m,comparisons=PAIRS,events=e.rows,calls=e.calls,search=digest(encode(rec)),
        files={k:digest((ROOT/k).read_bytes())for k in used},gpu=False)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
