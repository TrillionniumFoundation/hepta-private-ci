"""Complete the original Shakespeare nonfinancial reference at the 980-update endpoint."""
import argparse
import json
from pathlib import Path
import torch
from torch import nn
from torch.nn import functional as F
from lm import Model,T,evaluate,split,stream_ids
from long_run import reference_table


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("raw",type=Path);p.add_argument("seed",type=int);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    (rows,val,test),src=split(a.raw.read_bytes());v=len(src["vocab"])
    torch.manual_seed(a.seed);m=Model("hepta",reference_table(),v)
    opt=torch.optim.AdamW(m.parameters(),lr=.002,weight_decay=.01,foreach=False)
    g=stream_ids(len(rows),32,a.seed)
    for step in range(980):
        x=rows[next(g)].long()
        opt.zero_grad(set_to_none=True)
        F.cross_entropy(m(x[:,:-1]).reshape(-1,v),x[:,1:].reshape(-1)).backward()
        nn.utils.clip_grad_norm_(m.parameters(),1.);opt.step()
    m.eval()
    out={"seed":a.seed,"arm":"reference","targets":1003520,"source":src,"validation":evaluate(m,val,torch.device("cpu")),"test":evaluate(m,test,torch.device("cpu"))}
    a.out.write_text(json.dumps(out,separators=(",",":"),allow_nan=False)+"\n")
