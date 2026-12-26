"""Select an engineering budget on the exposed panel. Compute only active rows here."""
from collections import Counter
import json
import torch
from ..analytic.enroll import HERE as OLD,fresh
from ..joint.bank import observe
from ..locality.radial import gap
from ..replay import timed,save
from ..scope.evaluate import examples,held
from ..scope.gates import Gates
from ..scope.train import args
from ..solve import batch,final,need
from ..source import load
from .direct import affine,directions,Compact


def inputs(net):
    last = net.gpt_neox.final_layer_norm
    return affine(net.embed_out.weight.numpy(),last.weight.numpy(),last.bias.numpy())


@torch.no_grad()
def run(folder,model,repo):
    net,tok,*_ = load(model,repo)
    seed = (OLD/"seed.txt").read_text().strip()
    blocks,_,patterns,table,info = fresh(folder,tok,seed)
    need(info==json.loads((OLD/"sealed.json").read_bytes())["pool"])
    ext,sig = held(folder)
    need(sig==json.loads((OLD/"results.json").read_bytes())["examples"])
    eps = net.gpt_neox.final_layer_norm.eps
    paid = Counter()
    report = {}
    traces = {}
    for number,cases in enumerate(blocks):
        gates = Gates(cases,table)
        y = [q.new for q in cases]
        (a,c),cost = timed(lambda:inputs(net))
        paid["affine"] += cost["cpu_ms"]
        ready = {}
        for stop in (3,5,8,12):
            (cols,trace),cost = timed(lambda:directions(a,c,y,stop))
            traces.setdefault(stop,[]).append(trace["width"])
            paid["fit"+str(stop)] += cost["cpu_ms"]
            for w in (0,64,512):
                name = str(stop)+"_"+str(w)
                t,cost = timed(lambda:Compact(a,c,eps,cols,y,w))
                paid["table"+name] += cost["cpu_ms"]
                ready[name] = t,torch.from_numpy(cols)
                r = report.setdefault(name,Counter())
                r["bytes"] = t.bytes
                r["valid"] += int(t.valid.sum())
        for kind,rows in examples(cases,ext,patterns,table,seed).items():
            active = [(s,gates.predict(s)["member"]) for s,j in rows if gates.predict(s)["member"]>=0]
            for start in range(0,len(active),8):
                strings,index = zip(*active[start:start+8])
                idx = torch.tensor(index)
                p = observe(net,batch(tok,list(strings)))
                key = torch.tensor(y)[idx]
                raw = p.original
                for name,(t,v) in ready.items():
                    def predict():
                        scale,ok = t.values(p.base.numpy(),raw.numpy(),idx.numpy())
                        return final(net,p.base+torch.from_numpy(scale)[:,None]*v[idx]),ok
                    (z,ok),clock = timed(predict)
                    paid["query"+name] += clock["cpu_ms"]
                    row = report[name]
                    row["active"] += len(idx)
                    row["failed"] += int((~ok).sum())
                    row["short"] += int((gap(z,key)<1).sum())
                    b,q = raw.double().log_softmax(1),z.double().log_softmax(1)
                    row[kind] += float((b.exp()*(b-q)).sum())
        print("bank",number,flush=True)
    return dict(traces=traces,rows=report),paid


if __name__=="__main__":
    f,m,r,o = args()
    report,cpu = run(f,m,r)
    save(o/"trial.json",report)
    save(o/"trial_time.json",cpu)
