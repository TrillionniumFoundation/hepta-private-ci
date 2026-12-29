"""Cross-task readout writes on fixed, verified HCSN models. No raw messages in reports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from time import perf_counter_ns

import torch
from torch.nn import functional as F

import shared_tokens as h
from transfer_input import NAMES, blob, ordered, verify
from edit_solve import METHODS, REG, REPEATS, ensure, fit

PLAN = "37b09005374c09746a26ca95ae8b7233e0547172"
HERE = Path(__file__).resolve().parent


def gather(root,tag,teacher,blocked=frozenset()):
    pin = blob(tag,teacher)
    f=root/pin["name"]
    verify(f,pin)
    obj=json.loads(f.read_bytes())
    seen={str(t["id"]) for t in obj["tasks"]}
    eligible={}
    trials=set()
    for trial in obj["simulations"]:
        if trial["trial"]!=0:
            continue
        name=str(trial["task_id"])
        ensure(name in seen and name not in trials,"coverage")
        trials.add(name)
        for msg in trial["messages"]:
            s=msg.get("content")
            if (msg["role"]=="assistant" and not msg.get("tool_calls") and
                isinstance(s,str) and len(s.encode())>=65):
                eligible[name]=s.encode()[:65]
                break
    ensure(seen==trials and len(seen)==len(obj["tasks"]),"trials")
    picked=[eligible[k] for k in ordered(eligible)[:48]]
    used=[u for u in picked if u not in blocked]
    ensure(len(used)>0,"empty")
    sizes=dict(tag=tag,teacher=NAMES[teacher],blob=pin["git_blob"],total=len(seen),
               eligible=len(eligible),before=len(picked),used=len(used),removed=len(picked)-len(used),
               distinct=len(set(used)),positions=64*len(used))
    return used,sizes


def data(root):
    train=[gather(root,d,t) for d in ("airline","retail") for t in (1,3)]
    blocked=set().union(*(set(v) for v,_ in train))
    target=[gather(root,"telecom",t,blocked) for t in (0,2)]
    all_pairs=train+target
    blocks=[torch.tensor([list(b) for b in rows],dtype=torch.long) for rows,_ in all_pairs]
    counts=[row for _,row in all_pairs]
    overlap=[[len(set(x)&set(y)) for x,_ in all_pairs] for y,_ in all_pairs]
    ensure(all(not overlap[i][j] for i in range(4) for j in (4,5)),"leak")
    return blocks[:4],blocks[4:],dict(inputs=counts,overlap=overlap)


def head(model):
    m=model.lm_head
    return torch.cat([m.weight.T,m.bias[None,:]],dim=0).detach().double()


def body(model):
    return h.io.tensor_digest({k:v for k,v in model.state_dict().items() if not k.startswith("lm_head.")})


@torch.no_grad()
def install(model,w):
    model.lm_head.weight.copy_(w[:-1].T)
    model.lm_head.bias.copy_(w[-1])
    ensure(torch.equal(head(model),w.float().double()),"store")


@torch.no_grad()
def features(model,block):
    r=model(block[:,:-1].contiguous())
    h0=r["hidden"].reshape(-1,32).double()
    x=torch.cat([h0,torch.ones_like(h0[:,:1])],dim=1)
    diff=float((x@head(model)-r["logits"].flatten(0,1).double()).abs().max())
    ensure(diff<2e-5,"head identity")
    return (x,block[:,1:].reshape(-1)),diff


@torch.no_grad()
def test(model,block):
    prediction=model(block[:,:-1].contiguous())["logits"].reshape(-1,256).double()
    truth=block[:,1:].reshape(-1)
    loss=F.cross_entropy(prediction,truth,reduction="none").reshape(len(block),64)
    top=(prediction.argmax(-1)==truth).reshape(len(block),64)
    return dict(count=truth.numel(),nll=float(loss.mean()),hits=int(top.sum()),
                per_block_loss=loss.mean(-1).tolist(),per_block_hits=top.sum(-1).tolist())


@torch.no_grad()
def free(model,block,prior=None):
    prompt=block[:8,:16].contiguous()
    state=None
    tokens=[]
    for _ in range(16):
        r=model(prompt,state)
        state=r["state"]
        prompt=r["logits"][:,-1,:].argmax(dim=-1,keepdim=True)
        tokens.append(prompt)
    output=torch.cat(tokens,dim=1)
    same=output==block[:8,16:32]
    changed=0 if prior is None else int((output!=prior).any(dim=1).sum())
    return output,dict(count=output.numel(),matches=int(same.sum()),complete=int(same.all(1).sum()),
                       changed=changed,digest=h.io.tensor_digest([output]))


def trial(seed,train,target):
    model,_=h.io.load_baseline(h.layers,h.baseline_dir,seed,h.spec)
    original=head(model)
    trunk=body(model)
    frozen=h.io.tensor_digest(model.state_dict())
    start=perf_counter_ns()
    shards,diff=zip(*(features(model,block) for block in train),strict=True)
    cost=perf_counter_ns()-start
    deltas,info=fit(shards,original)
    scores={}
    original_generation=[]
    for kind,d in deltas.items():
        start=perf_counter_ns()
        install(model,original+d)
        ns=perf_counter_ns()-start
        pin=h.io.tensor_digest(model.state_dict())
        panels=[]
        for i,block in enumerate(target):
            begin=perf_counter_ns()
            summary=test(model,block)
            scoring=perf_counter_ns()-begin
            begin=perf_counter_ns()
            out,free_run=free(model,block,None if kind=="base" else original_generation[i])
            generation=perf_counter_ns()-begin
            if kind=="base":
                original_generation.append(out)
            panels.append(dict(**summary,free=free_run,score_ns=scoring,free_ns=generation))
        ensure(body(model)==trunk and h.io.tensor_digest(model.state_dict())==pin,"mutated")
        scores[kind]=dict(panels=panels,delta=h.io.tensor_digest([d]),model=pin,write_ns=ns)
    install(model,original)
    ensure(h.io.tensor_digest(model.state_dict())==frozen,"restore")
    return dict(seed=seed,source=frozen,frozen_body=trunk,features_ns=cost,head_diff=diff,
                fit=info,scores=scores,restored=True)


def main(args):
    h.setup(args.repo,args.private,args.image)
    ensure(list(h.spec["seeds"])==[2963,2965,2967],"models")
    start=perf_counter_ns()
    train,target,scope=data(args.corpus)
    extract=perf_counter_ns()-start
    records=[]
    for seed in h.spec["seeds"]:
        records.append(trial(seed,train,target))
        print("scored",seed,flush=True)
    sources=["edit_solve.py","edit_trial.py","EDIT_PLAN.md","edit_review.py","transfer_input.py",
             "transfer_collect.py","transfer_sources.json","shared_tokens.py","carry_host.py"]
    results=dict(plan=PLAN,reg=REG,repeats=REPEATS,training_only="lm_head",frozen=h.FREEZE,
                 threads=torch.get_num_threads(),torch=torch.__version__,python=platform.python_version(),
                 extraction_ns=extract,data=scope,records=records,consumers=0,independent_operators=0,
                 scripts={k:sha256((HERE/k).read_bytes()).hexdigest() for k in sources})
    with args.output.open("x") as handle:
        print(json.dumps(results,sort_keys=True,separators=(",",":"),allow_nan=False),file=handle)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("repo","private","image","corpus","output"):
        p.add_argument(name,type=Path)
    main(p.parse_args())
