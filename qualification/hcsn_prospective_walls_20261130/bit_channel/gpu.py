"""Exact six-bit packet expectation. Offline fixture made by make_fixture.cjs."""
import json
import math
import time
import torch

def rng(seed):
    state = seed
    while True:
        state = (1664525 * state + 1013904223) % 4294967296
        yield state / 4294967296

def fit(split, features, arm, seed, device):
    x, y, held, truth = split
    d = x.shape[-1]
    classes = int(y.max().item()) + 1
    offset = 0 if arm == "raw" else d + 1
    width = 1 + d*6 if arm == "raw" else features.shape[1]
    gen = rng(seed)
    init = [(next(gen)-.5)*(.7/math.sqrt(d) if i<offset else .04)
            for i in range(offset + width*classes)]
    param = torch.tensor(init, dtype=x.dtype, device=device, requires_grad=True)
    word = torch.arange(64, device=device).unsqueeze(1)
    bits = (word >> torch.arange(6,device=device)) & 1
    bits = bits.bool()
    gain = .2935240822179327
    low,high = math.log1p(-gain),math.log1p(gain)
    opt = torch.optim.Adam([param], lr=.03)
    def evaluate(inputs, targets):
        if arm == "raw":
            rows = torch.cat((torch.ones_like(inputs[:,0,:1]), inputs.flatten(1)),1)
            logp = (rows @ param.view(width, classes)).log_softmax(-1)
            return -logp.gather(1,targets[:,None]).mean(), (logp.argmax(1)==targets).double().mean()
        sender = param[:offset].detach() if arm == "frozen" else param[:offset]
        prior = torch.zeros_like(inputs[:,0,0])
        qs=[]
        for row in inputs.unbind(1):
            u = row @ sender[:d] + sender[d] + .5 * prior
            prior = torch.log1p(gain*torch.tanh(u))
            qs.append((prior-low)/(high-low))
        q = torch.stack(qs,1)[:,None,:]
        mass = torch.where(bits, q, 1-q).prod(2)
        logits = features @ param[offset:].view(width,classes)
        ce = -logits.log_softmax(1)[:,targets].T
        hits = (targets[:,None]==logits.argmax(1)[None,:]).double()
        return (mass*ce).sum(1).mean(), (mass*hits).sum(1).mean()
    for _ in range(100):
        opt.zero_grad()
        loss,_ = evaluate(x,y)
        loss.backward()
        opt.step()
    with torch.no_grad():
        nll,acc=evaluate(held,truth)
    return {"seed":seed, "nll":nll.item(),"accuracy":acc.item(),
            "cuda_tensor":param.is_cuda,"adam_state_on_gpu":opt.state[param]["exp_avg"].is_cuda}
def main(payload):
    assert torch.cuda.is_available()
    device = torch.device("cuda:0")
    def tensor(a,dtype):
        return torch.tensor(a,device=device,dtype=dtype)
    split = [tensor(payload[key], dtype) for key,dtype in
             (("train",torch.float64),("y",torch.long),("test",torch.float64),("truth",torch.long))]
    torch.cuda.synchronize()
    start = time.perf_counter()
    results={}
    for arm in ("physical","frozen","plain","noFeedback","raw"):
        features=None if arm=="raw" else tensor(payload["receivers"]["physical" if arm=="frozen" else arm],torch.float64)
        results[arm]=[fit(split,features,arm,seed,device) for seed in (17,41,73)]
    torch.cuda.synchronize()
    record={"name":"BasicMotions","method":"exact_64_packet_autograd","device":torch.cuda.get_device_name(0),
            "version":torch.__version__,"timing_fit_and_held_seconds":time.perf_counter()-start,"arms":results}
    with open("result.json","w",encoding="utf8") as f:
        json.dump(record,f,sort_keys=True)
    print(json.dumps(record))
