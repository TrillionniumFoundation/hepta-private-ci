"""Post hoc grouped costs for sealed decisions. No speaker identities leave the grader."""
from pathlib import Path
import sys,json
from hashlib import sha256
import numpy as np

PIN='884a3306f227e91186a91fe7d3d6e6da0aaa5d0bab18f9c15b2f2cc75e9844a6'
VOTES='844b3eec299673662aa4c74d9a08cfc7e5ebea431c75d8938669cd68ec84ab69'
ARMS=('parent','negative1','negative4','spectrum','blind','positive','round4')
def check(v):
    if not v:raise ValueError('sealed decisions')
def stats(y,a,b):
    good=a==y;old=b==y
    q=(good&~old).sum(1)
    loss=(~good&old).sum(1)
    changed=(a!=b).sum(1)
    net=q-2*loss-5
    check(np.all(q+loss<=changed))
    return dict(gains=int(q.sum()),losses=int(loss.sum()),changes=int(changed.sum()),
        higher_accuracy=int((q>loss).sum()),benefit_groups=int((net>0).sum()),
        harm_groups=int((net<0).sum()),breakeven_groups=int((net==0).sum()),
        net=int(net.sum()),best=int(net.max()),worst=int(net.min()),median=float(np.median(net)))
def measure(root):
    check(sha256((root/'seal.json').read_bytes()).hexdigest()==PIN)
    check(sha256((root/'votes.npz').read_bytes()).hexdigest()==VOTES)
    y=[]
    for i in range(60):
        keys=sorted((f'{d}_{i+1:02d}_{j}.wav' for d in range(10) for j in range(50)),
                    key=lambda x:sha256(x.encode('ascii')).digest())
        y.append([int(k[0]) for k in keys])
    y=np.array(y)
    with np.load(root/'votes.npz',allow_pickle=False) as f:
        vs={k:f[k].reshape(60,500) for k in ARMS}
    check(all((b>=0).all() and (b<=9).all() for b in vs.values()))
    return dict(pin=PIN,votes=VOTES,correct_gain=1,regression_cost=2,
        cost_per_group=5,recordings_per_group=500,
        result={k:stats(y,v,vs['parent']) for k,v in vs.items() if k!='parent'},
        last_vs_first=stats(y,vs['negative4'],vs['negative1']))
if __name__=='__main__':print(json.dumps(measure(Path(sys.argv[1])),sort_keys=True,indent=2))
