"""Recreate the full census, forwarding only original batches with a protected activation."""
from hashlib import sha256
from pathlib import Path
import torch
from ..ceil.direct import intervene
from ..context.train import HERE as PARENT,read,args,sample,Clause
from ..directory.panel import evidence
from ..scope.evaluate import examples,held
from ..directory.population import enrolled
from ..directory.routing import FULL,Directory,encode,entry,EMPTY
from ..joint.bank import observe
from ..replay import timed,save
from ..scope.score import tally,POS
from ..solve import batch,need
from ..source import load
from .lower import propose,certificate,SCALE

HERE = Path(__file__).parent
LIMIT = 8*SCALE//5


def relaxed(costs):
    total = sum(costs)
    for n,c in enumerate(sorted(costs,reverse=True)):
        if total<=LIMIT:
            return n
        total -= c
    return len(costs)


@torch.no_grad()
def check(folder,model,repo,record=None):
    net,tok,*_ = load(model,repo)
    last = read(PARENT/"sealed.json")
    banks,history,patterns,table,stats = sample(folder,tok,last["seed"])
    need(stats==last["pool"])
    all_banks = [b for group,s in history for b in group]+banks
    new = torch.tensor([c.new for b in all_banks for c in b])
    ext,sig = held(folder)
    need(sig==read(PARENT/"results.json")["examples"])
    queries,gates = [],[]
    for group,seed in history+[(banks,last["seed"])]:
        for bank in group:
            i = len(gates)
            gates.append(Clause(bank,table))
            for k,part in examples(bank,ext,patterns,table,seed).items():
                queries.extend((i,k,s,32*i+j if k in POS else -1) for s,j in part)
    idx = Directory(FULL,[encode(FULL,i,1,g) for i,g in enumerate(gates)])
    scope = dict.fromkeys(range(54),1)
    choices = []
    for i,_,text,_ in queries:
        peers = idx.peers(i,text,scope)|{i}
        choices.append({j:z for j in sorted(peers) if (z:=entry(gates[j],j,text))!=EMPTY})
    need(evidence(queries,choices)==read(PARENT.parent/"directory"/"panel.json"))
    old = read(PARENT.parent/"ceil"/"results.json")["banks"]["all"]["projection"]
    reproduced = [dict(active=0,changed=0,kl=0.) for _ in gates]
    stats = [[] for _ in gates]
    batches = 0
    h = sha256()
    for start in range(0,len(queries),8):
        part = queries[start:start+8]
        i,k,_,_ = part[0]
        need(len(part)==8 and all(r[:2]==(i,k) for r in part))
        if k!="near":
            continue
        ids = torch.tensor([enrolled(x)[0] for x in choices[start:start+8]])
        if not bool((ids>=0).any()):
            continue
        raw = observe(net,batch(tok,[r[2] for r in part])).original
        batches += 1
        fixed = intervene(raw,ids,new,True)
        z = tally(fixed,raw,ids,k,torch.arange(8),None,None)
        rep = reproduced[i]
        rep["active"] += z["active"]
        rep["changed"] += 8-z["kept"]
        rep["kl"] += z["sum_kl"]
        for j in torch.where(ids>=0)[0].tolist():
            t = int(new[ids[j]])
            x = raw[j].numpy()
            lam = propose(x,t)
            amount = certificate(x,t,lam)
            if record is not None:
                record(i,int(ids[j])//32,amount,x,fixed[j].numpy(),t)
            stats[i].append(amount)
            h.update(x.tobytes()+t.to_bytes(4,"little")+amount.to_bytes(8,"little"))
    banks = []
    for i,(prior,rep,s) in enumerate(zip(old,reproduced,stats,strict=True)):
        row = prior["near"]
        need(len(s)==row["active"]==rep["active"] and row["kept"]==320-rep["changed"])
        need(abs(row["sum_kl"]-rep["kl"])<=1e-10 and sum(s)/SCALE<=rep["kl"]+1e-10)
        banks.append(dict(index=i,calls=len(s),lower=sum(s),drop_at_least=relaxed(s),
                          forced=sum(s)>LIMIT,projection_failure=not prior["passed"]))
    return dict(denominator=SCALE,limit=LIMIT,conditional_batches=batches,digest=h.hexdigest(),
                count=sum(map(len,stats)),banks=banks,lower=sum(b["lower"] for b in banks),
                forced=[b["index"] for b in banks if b["forced"]],
                drop_at_least=sum(b["drop_at_least"] for b in banks),adoptions=0)


if __name__=="__main__":
    f,m,r,o = args()
    result,cost = timed(lambda:check(f,m,r))
    save(o/"results.json",result)
    save(o/"time.json",cost)
    print(result["forced"],result["drop_at_least"])
