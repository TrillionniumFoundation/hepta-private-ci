"""Select distinct subjects by the original tokenizer rule and precommit model bytes."""
from hashlib import sha256
import json
from pathlib import Path

from ..interval.train import digest
from ..replay import check,timed,save,snapshot
from ..scope.convert import identity,readback
from ..scope.registry import (Request,words,occurrences,mask,unique,choose,scope_table,
                              HERE as OLD,MANIFEST)
from ..scope.gates import Gates
from ..scope.train import args,tensors,adam
from ..solve import need
from ..source import load
from .bound import Table

HERE = Path(__file__).parent


def fresh(folder,tok,seed):
    previous = json.loads((OLD/"sealed.json").read_bytes())
    prior,templates,table,counts = choose(folder,tok,previous["seed"])
    need(counts==previous["counts"])
    excluded = {words(x.subject) for b in prior for x in b}
    data = readback(folder,"registry",MANIFEST)
    eligible = []
    for row in data["cases"]:
        q = row["requested_rewrite"]
        subject = q["subject"]
        if not words(subject) or words(subject) in excluded or q["prompt"].count("{}")!=1:
            continue
        text = q["prompt"].replace("{}",subject)
        if len(occurrences(words(text),words(subject)))!=1:
            continue
        new,old = (tok(" "+q[k]["str"],add_special_tokens=False)["input_ids"]
                   for k in ("target_new","target_true"))
        if len(new)==len(old)==1 and new!=old:
            eligible.append(Request(row["case_id"],text,q["prompt"],subject,q["relation_id"],new[0],old[0]))
    pool = list(unique(eligible,seed))
    chosen = pool[:512]
    names = {words(c.subject) for c in chosen}
    need(len(bytes.fromhex(seed))==16 and len(excluded)==256 and len(pool)==1490)
    need(len(chosen)==len(names)==512 and not names&excluded)
    scope = [table.get(mask(c.template),frozenset()) for c in chosen]
    info = dict(previous=len(excluded),remaining=len(pool),chosen=len(names),overlap=0,
                target_count=len({q.new for q in chosen}),relations=len({q.relation for q in chosen}),
                known=sum(bool(g) for g in scope),single=sum(g=={c.relation} for c,g in zip(chosen,scope,strict=True)),
                indices=identity([q.index for q in chosen]))
    return [chosen[i:i+32] for i in range(0,len(chosen),32)],prior,templates,table,info


def make(net,directions,targets):
    layer = net.gpt_neox.final_layer_norm
    return Table(net.embed_out.weight.numpy(),layer.weight.numpy(),layer.bias.numpy(),layer.eps,
                 directions.numpy(),targets)


def enroll(net,tok,table,block,number):
    x,y = [q.text for q in block],[q.new for q in block]
    gate,register = timed(lambda:Gates(block,table))
    for k in ("strict","member"):
        need([gate.predict(t)[k] for t in x]==list(range(32)))
    order = ["direction","adam"] if number%2==0 else ["adam","direction"]
    stats = dict(lexical=register)
    for name in order:
        if name=="direction":
            (cols,lower),stats[name] = timed(lambda:tensors(net,y))
        else:
            (control,loss),stats[name] = timed(lambda:adam(net,tok,x,y))
    primary = cols["main"]
    analytic,stats["prepare"] = timed(lambda:make(net,primary,y))
    record = dict(order=order,cases=identity([q.index for q in block]),main=digest(primary),
                  adam=digest(control),loss=loss,lower=lower,size=analytic.bytes,valid=int(analytic.valid.sum()),
                  inverse=sha256(analytic.inverse.astype("<f8").tobytes()).hexdigest(),
                  slope=sha256(analytic.slope.astype("<f8").tobytes()).hexdigest())
    return record,stats,(block,gate,primary,control,analytic)


def train(folder,model,repo):
    seed = (HERE/"seed.txt").read_text().strip()
    (net,tok,_,_,info),loading = timed(lambda:load(model,repo))
    base = snapshot(net)
    (blocks,prior,templates,table,pool),setup = timed(lambda:fresh(folder,tok,seed))
    reports,timing,banks = [],[],[]
    for i,b in enumerate(blocks):
        meta,cost,item = enroll(net,tok,table,b,i)
        check(net,base)
        reports.append(meta)
        timing.append(cost)
        banks.append(item)
        print("bank",i,meta["valid"],flush=True)
    files = ("PLAN.md","PROOF.md","bound.py","enroll.py","compare.py","score.py","test_bound.py","test_score.py",
             "../scope/sealed.json","../scope/results.json","../scope/score.py","../scope/convert.py",
             "../scope/registry.py","../scope/evaluate.py","../scope/train.py","../scope/gates.py",
             "../semantic/gate.py","../locality/project.py","../locality/radial.py","../separate/choose.py",
             "../joint/bank.py","../source.py","../solve.py","../replay.py")
    source = {f:sha256((HERE/f).read_bytes()).hexdigest() for f in files}
    saved = dict(seed=seed,banks=reports,pool=pool,source=source,revision=info["revision"],examples=0,
                 backward=dict(direction=0,adam=32))
    return saved,dict(load=loading,sample=setup,banks=timing),(net,base,tok,banks,prior,templates,table)


if __name__=="__main__":
    a,m,r,o = args()
    lock,cost,_ = train(a,m,r)
    save(o/"sealed.json",lock)
    save(o/"train.json",cost)
    print(lock["pool"])
