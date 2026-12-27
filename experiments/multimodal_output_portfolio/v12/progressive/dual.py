"""Keep the neural checkpoint and budget. Fit validation anchors on training examples only."""
import json
import numpy as np
from prefix import ROOT, torch, Portfolio, train, Prefix, MARGIN, verify, Decoder, measure, PROB
from model import train as spectral


@torch.no_grad()
def run():
    torch.set_num_threads(1)
    net = Portfolio(ROOT.parent/"joint/checkpoint.json")
    raw = [t.double().numpy() for t in net.tables]
    x,y,k = train.make("train")
    _, ref, _ = spectral([t.double().numpy() for t in x],[t.double().numpy() for t in y],k.numpy())
    a = Prefix(raw,MARGIN)
    b = Prefix(raw,MARGIN,ref)
    templates = [t.double().numpy() for t in train.dictionary("cpu")[1]]
    out = dict(checkpoint=train.checksum(net.net.state_dict().values()),
               calibration=train.checksum(x+y+[k]), calibration_size=len(k),
               observed_codes=int(k.unique().numel()), compile=b.info,
               fitted=verify(list(b.tiers()),[Decoder.finish(m,t) for m,t in enumerate(raw)]),
               anchors=verify(list(b.tiers()),ref), external=verify(list(b.tiers()),templates))
    print(out["external"],flush=True)
    for i,split in enumerate(("seen","heldout")):
        x,y = train.dataset(2048,47492414+i,bool(i),"cpu")
        p = net.net(x,net.tables).double().softmax(1).numpy()
        truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
        out[split] = {}
        for name,decoder,pricing in [("original",a,None),("dual",b,None),("repriced",b,ref)]:
            result = measure(p,truth,raw,templates,PROB,decoder,pricing)
            out[split][name] = result
            print(split,name,result["methods"]["feedback"],flush=True)
    return out


if __name__ == "__main__":
    (ROOT/"dual_results.json").write_text(json.dumps(run(),indent=2,allow_nan=False)+"\n")
