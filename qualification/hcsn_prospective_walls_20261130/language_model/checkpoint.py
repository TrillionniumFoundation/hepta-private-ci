"""Deterministically recreate the prespecified seed-17 equal-token BP checkpoint."""
import argparse
import json
from pathlib import Path
import torch
from torch import nn
from torch.nn import functional as F
from lm import Model,T,evaluate,split,stream_ids,table_tensor


def main():
    p=argparse.ArgumentParser();p.add_argument("raw",type=Path);p.add_argument("table",type=Path)
    p.add_argument("record",type=Path);p.add_argument("out",type=Path);p.add_argument("check",type=Path)
    a=p.parse_args();raw=a.raw.read_bytes();(rows,val,test),src=split(raw)
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(17)
    table=table_tensor(json.loads(a.table.read_text()));V=len(src["vocab"])
    model=Model("hepta",table,V)
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
    feed=stream_ids(len(rows),32,17)
    for _ in range(len(rows)//32):
        row=rows[next(feed)].long()
        opt.zero_grad(set_to_none=True)
        F.cross_entropy(model(row[:,:-1]).reshape(-1,V),row[:,1:].reshape(-1)).backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.)
        opt.step()
    ck={"arm":"hepta","weights":model.state_dict(),"vocab":src["vocab"],"training":"joint_bp",
        "seed":17,"tokens":len(rows)//32*32*T}
    torch.save(ck,a.out)
    from generate import restore
    model,vocab,_=restore(a.out)
    assert vocab==src["vocab"]
    expected=json.loads(a.record.read_text())["budgets"]["tokens"]
    out={}
    for part,rr in (("validation",val),("test",test)):
        actual=evaluate(model,rr,torch.device("cpu"))
        e=max(abs(x-y) for x,y in zip(actual["chunk_nll"],expected[part]["chunk_nll"]))
        assert e==0 and actual["acc"]==expected[part]["acc"]
        out[part]={"chunk_nll_max_difference":e,"top1_matches":True,"bpc":actual["bpc"],"n":actual["n"]}
    a.check.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")

if __name__=="__main__":main()
