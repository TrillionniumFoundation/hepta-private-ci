"""Frozen negative-inequality study, with the prior model and acceptance protocol."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

import torch
from torch.nn import functional as fn

from ..joint.bank import bp, observe, solve, view
from ..joint.replay import inputs, metrics, scoring
from ..margin.update import advance
from ..replay import check, save, snapshot, timed
from ..solve import center, final, need, pre
from ..source import FILES, VERSIONS, load
from .gate import make_row

GATES = {"normalized":8,"raw":8,"loose":4,"tight":16}
METHODS = [*GATES, "equality", "bp"]


@torch.no_grad()
def column(net, frozen, row, target):
    norm = net.gpt_neox.final_layer_norm
    e = net.embed_out.weight
    scale = fn.gelu(torch.tensor(8.))
    ratio = fn.gelu(pre(frozen.x[:4], row))/scale
    d = torch.zeros(128)
    best = -float('inf')
    gaps = []
    violations = 0
    for it in range(65):
        v = torch.cat([row,d/scale])
        z = frozen.remainder[:4]+ratio*d
        raw = final(net,z)
        pos = raw[:,target].clone()
        raw[:,target] = -torch.inf
        scores, rivals = raw.max(-1)
        i = int((pos-scores).argmin())
        j = int(rivals[i])
        gap = float(pos[i]-scores[i])
        gaps.append(gap)
        if gap > best:
            best, chosen = gap, v
        if gap >= .5 or it == 64:
            break
        diff = e[target]-e[j]
        step = advance(center(z[i]), center(diff*norm.weight), diff@norm.bias,
                       ratio[i,0], norm.eps)
        need(step is not None)
        d += step
        after = final(net,frozen.remainder[i:i+1]+ratio[i:i+1]*d)
        violations += int(float(after[0,target]-after[0,j]) < .9999)
    return chosen, dict(steps=len(gaps)-1, best=best, violations=violations)


def build(net, data, targets, method):
    panel = observe(net,data)
    if method == 'bp':
        return bp(net, panel, targets, False)
    if method == 'equality':
        return solve(net, panel, targets, 'shared')
    n = net.gpt_neox.layers[5].post_attention_layernorm
    scale, offset = n.weight, n.bias
    if method == 'raw':
        scale, offset = torch.ones_like(scale), torch.zeros_like(offset)
    rows, certs = [], []
    for i,target in enumerate(targets):
        frozen = view(panel,i)
        w, evidence = make_row(frozen.x.numpy(),scale.numpy(),offset.numpy(),GATES[method])
        row = torch.from_numpy(w).float()
        gate = pre(frozen.x,row).flatten()
        evidence['actual_positive_error'] = float((gate[:4]-8).abs().max())
        evidence['actual_worst_negative'] = float(gate[4:].max())
        need(evidence['actual_positive_error'] <= 1e-3)
        need(evidence['actual_worst_negative'] <= -GATES[method]+1e-3)
        v, info = column(net, frozen, row, target)
        rows.append(v)
        certs.append(evidence | info)
    return torch.stack(rows), dict(units=certs, backward=0)


def diagnose(panel, bank):
    activation = panel.activations(bank)
    prompts = activation[:30].reshape(6,5,6)[:,1:,:]
    mask = torch.eye(6,dtype=torch.bool)[:,None,:].expand_as(prompts)
    return dict(desired_positive=int((prompts[mask]>0).sum()),
                others_positive=int((prompts[~mask]>0).sum()),
                keep_positive=int((activation[30:]>0).sum()),
                input_norms=bank[:,:128].norm(dim=1).tolist(),
                output_norms=bank[:,129:].norm(dim=1).tolist(),
                activations=activation.tolist())


def run(directory,repo):
    (net,tok,fixture,_,receipt),init = timed(lambda: load(directory,repo))
    targets = []
    for task in fixture["tasks"]:
        token, = tok(task["target_text"],add_special_tokens=False)["input_ids"]
        targets.append(token)
    data = inputs(tok, fixture, False)
    base = snapshot(net)
    models, timings = {}, []
    for i in range(4):
        order = METHODS[i:]+METHODS[:i]
        if i%2:
            order.reverse()
        rec = dict(order=order)
        for method in order:
            (v,info), rec[method] = timed(lambda: build(net,data,targets,method))
            if i:
                need(torch.equal(v,models[method][0]))
            else:
                models[method] = v,info
            check(net,base)
        timings.append(rec)
        print('round',i,flush=True)
    train, test_data = observe(net,data), inputs(tok,fixture,True)
    test = observe(net,test_data)
    original = metrics(test.original,test.original,targets)
    evidence, times = {}, {}
    for name,(bank,info) in models.items():
        dev = scoring(net,bank,data,train,targets)
        accepted = dev["hits"] == 6 and dev["kept"] >= 11
        raw = scoring(net,bank,test_data,test,targets)
        evidence[name] = dict(dev=dev, test=raw, deployed=raw if accepted else original,
                              accepted=accepted, info=info, gates=diagnose(test,bank))
        check(net,base)
        times[name] = {u: median(t[name][u] for t in timings[1:]) for u in ("cpu_ms","wall_ms")}
    selected = evidence["normalized"]
    m = selected["deployed"]
    flags = dict(accepted=selected['accepted'], targets=m["hits"]==6,
                 prefixes=m["prefixes"]>=18, kept=m["kept"]==12, kl=m["kl"]<=.005)
    root = Path(__file__).resolve().parents[1]
    code = {name: sha256((root/name).read_bytes()).hexdigest() for name in
            ("solve.py","source.py","replay.py","margin/update.py","joint/bank.py","joint/replay.py",
             "hull/gate.py","hull/replay.py")}
    return (dict(model=receipt['model'],revision=receipt['revision'],code=code,inputs=FILES,
                 versions=VERSIONS,methods=evidence,quality=flags,original=original,
                 restored=True,adoptions=0),
            dict(faster=times["normalized"]["cpu_ms"] < times["bp"]["cpu_ms"],
                 summary=times,rounds=timings,init=init))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("model",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--repository",default=".")
    args = p.parse_args()
    args.out.mkdir(exist_ok=False)
    r,t = run(args.model,args.repository)
    save(args.out/"results.json",r)
    save(args.out/"timing.json",t)
    print(r['quality'],t['faster'])
