"""Post hoc, fixed-panel routing diagnostic. No per-query data leave this process."""
from collections import Counter,defaultdict
from math import fsum,isclose
from hashlib import sha256
from pathlib import Path
import torch

from ..context.run import distributed,replay
from ..context.train import HERE as OLD,args,read,train
from ..context.route import global_routes
from ..joint.bank import observe
from ..locality.project import project
from ..replay import check,timed,save
from ..scope.evaluate import examples,held
from ..scope.score import POS,KEEP
from ..solve import batch,need
from .index import Index
from .groups import similarity,analyse

HERE = Path(__file__).parent


def kl(x,y):
    a,b = x.double().log_softmax(0),y.double().log_softmax(0)
    return float((a.exp()*(a-b)).sum())


def compare(gates,allrows):
    queries = [(i,s) for i,row in enumerate(allrows) for part in row.values() for s,_ in part]
    index,t0 = timed(lambda:Index(gates))
    texts = [s for _,s in queries]
    scope = tuple(range(len(gates)))
    def scan(seq):
        return {i:[index.lookup(s,i,scope) for s in x] for i,x in seq}
    by = defaultdict(list)
    for i,s in queries:
        by[i].append(s)
    clocks = defaultdict(list)
    expected = None
    for order in [("serial","indexed"),("indexed","serial")]:
        for kind in order:
            if kind=="serial":
                got,t = timed(lambda:global_routes(gates,texts))
            else:
                per,t = timed(lambda:scan(by.items()))
                got = [z for x in per.values() for z in x]
            if expected is None:
                expected = got
            need(expected==got)
            clocks[kind].append(t)
    need(all(n<=1 for _,n in expected))
    need(all(index.lookup(s,i,reversed(scope))==x for (i,s),x in zip(queries,expected,strict=True)))
    need(all(index.lookup(s,i)==(x if x[0]//32==i else (-1,0))
             for (i,s),x in zip(queries,expected,strict=True)))
    return index,dict(build=t0,times=clocks,checked=len(expected))


@torch.no_grad()
def run(folder,model,repo):
    with torch.enable_grad():
        lock,_,assets = train(folder,model,repo)
    need(lock==read(OLD/"sealed.json"))
    net,tok,original,blocks,gates,_,patterns,table = assets
    prior = read(OLD/"results.json")
    ext,sig = held(folder)
    need(sig==prior["examples"])
    profiles = similarity([b[0] for b in blocks])
    allrows = [examples(b[0],ext,patterns,table,lock["seed"]) for b in blocks]
    idx,clock = compare(gates,allrows)
    positive = defaultdict(Counter)
    new = torch.tensor([c.new for b in blocks for c in b[0]])
    cols = torch.cat([b[2] for b in blocks])
    pool = range(len(blocks))
    for i,row in enumerate(allrows):
        for k in POS:
            for s,j in row[k]:
                positive[s][int(new[32*i+j])] += 1
                need(idx.lookup(s,i,pool)[0] in (-1,32*i+j))
    edges = []
    costs = Counter()
    both = set()
    answers = {s:v.copy() for s,v in positive.items()}
    for i,rows in enumerate(allrows):
        for k in KEEP:
            for start in range(0,len(rows[k]),8):
                texts = [s for s,_ in rows[k][start:start+8]]
                ids = torch.tensor([idx.lookup(s,i,pool)[0] for s in texts])
                need((ids//32!=i).all())
                if (ids<0).all() and not any(s in positive for s in texts):
                    continue
                data = batch(tok,texts)
                panel = observe(net,data)
                z = distributed(net,panel,ids,blocks,new)
                (full,_,fail),_ = replay(net,data,ids,cols,z)
                need(not fail.any())
                costs["checked"] += len(texts)
                for q,(s,j) in enumerate(zip(texts,ids.tolist(),strict=True)):
                    raw = panel.original[q].double()
                    top = int(raw.argmax())
                    if s in positive:
                        both.add(s)
                        answers[s][top] += 1
                        costs["protected_shared"] += 1
                        need(len(positive[s])==1)
                        target, = positive[s]
                        free,_ = project(raw.numpy(),target,1.)
                        costs["forced_kl"] += kl(raw,torch.from_numpy(free))
                        costs["opposite"] += int(target!=top)
                    if j>=0:
                        need(k=="near" and int(full[q].argmax())==int(new[j])!=top)
                        edges.append((i,j//32,kl(raw,full[q])))
                        costs["exact_activations"] += int(s in positive)
    check(net,original)
    costs["positive_conflicts"] = sum(len(v)>1 for v in positive.values())
    costs["literal_overlap"] = len(both)
    costs["min_errors"] = sum(sum(v.values())-max(v.values()) for v in answers.values())
    need(len(edges)==prior["rows"]["merged"]["near"]["active"]==19)
    need(isclose(fsum(x for _,_,x in edges),prior["rows"]["merged"]["near"]["sum_kl"],abs_tol=1.e-10,rel_tol=0))
    need(costs["literal_overlap"]==prior["same_text"]["near"])
    groups = [analyse(len(blocks),w,edges,profiles) for w in (1,2,7,14)]
    costs.update(direction_pairs=len({(a,b) for a,b,_ in edges}),unique_pairs=len({tuple(sorted((a,b))) for a,b,_ in edges}))
    return dict(registered=448,near=4480,checked=clock["checked"],edges=len(edges),details=costs,
                analysis=groups,examples=sig,prior=sha256((OLD/"results.json").read_bytes()).hexdigest()),clock


if __name__=="__main__":
    f,m,r,o = args()
    result,time = run(f,m,r)
    save(o/"results.json",result)
    save(o/"time.json",time)
    print(result["details"])
