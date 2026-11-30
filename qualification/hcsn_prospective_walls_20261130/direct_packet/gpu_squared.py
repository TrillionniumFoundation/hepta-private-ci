"""Expected-square packet experiment on the physical 64-word alphabet."""
import hashlib
import json
import math
import os
import random
import time

ENTRY_TIME = time.perf_counter()
import torch


GAIN = .2935240822179327
LO = math.log1p(-GAIN)
SPAN = math.log1p(GAIN) - LO
RIDGE = .001
SEEDS = (17, 41, 73)


def sync(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def initial_sender(d, seed, like):
    state = seed
    values = []
    for _ in range(d + 1):
        state = (1664525 * state + 1013904223) % 2**32
        values.append((state / 2**32 - .5) * .7 / math.sqrt(d))
    return like.new_tensor(values)


def probs(x, w):
    # A leading candidate axis vectorizes forward line searches.
    v = x @ w[..., :-1].T + w[..., -1]
    previous = torch.zeros_like(v[:, 0])
    sequence = []
    for t in range(6):
        previous = torch.log1p(GAIN * torch.tanh(v[:, t] + .5 * previous))
        sequence.append((previous - LO) / SPAN)
    return torch.stack(sequence, 1).permute(2, 0, 1)


def word_mass(q, bits):
    return torch.where(bits, q.unsqueeze(-2), 1 - q.unsqueeze(-2)).prod(-1)


def solve_head(mass, features, y, penalty):
    counts = mass.T @ y / len(y)
    gram = features.T @ (counts.sum(1, keepdim=True) * features) + penalty
    return torch.linalg.solve(gram, features.T @ counts)


def tables(features, head, labels):
    score = features @ head
    sq = (score.square().sum(1)[:, None] + 1 - 2 * score).T[labels]
    return score, sq


def objective(mass, sq, head):
    return (mass * sq).sum(-1).mean(-1) + RIDGE * head[1:].square().sum()


def adam(param, grad, state, step):
    with torch.no_grad():
        m, v = state
        m.mul_(.9).add_(grad, alpha=.1)
        v.mul_(.999).addcmul_(grad, grad, value=.001)
        corrected = (m / (1-.9**step)) / ((v/(1-.999**step)).sqrt()+1e-8)
        return param.detach() - .03 * corrected


def interventions(q, sq, low_words, high_words, rest, other_bits):
    # For each time t enumerate the 32 remaining words, excluding bit t.
    probs_other = q[:, rest].unsqueeze(2)
    conditional = torch.where(other_bits, probs_other, 1 - probs_other).prod(-1)
    return (conditional * (sq[:, high_words] - sq[:, low_words])).sum(-1)


def design(x):
    return torch.cat((x, torch.ones_like(x[..., :1])), -1).flatten(0, 1)


def direct_step(x, y, w, head, features, bits, constants, controls):
    low, high, rest, other = constants
    rows, gram, steps, fractions = controls
    q = probs(x, w[None])[0]
    _, sq = tables(features, head, y.argmax(1))
    effect = interventions(q, sq, low, high, rest, other)
    odds = torch.logit(q.clamp(1e-10, 1-1e-10))
    desired = LO + SPAN * torch.sigmoid(odds - steps * effect).clamp(1e-9, 1-1e-9)
    prior = torch.cat((torch.zeros_like(desired[:, :, :1]), desired[:, :, :-1]), 2)
    target = torch.atanh(torch.expm1(desired) / GAIN) - .5 * prior
    rhs = rows.T @ target.flatten(1).T + 1e-7 * w[:, None]
    directions = torch.linalg.solve(gram, rhs).T - w
    candidates = torch.cat((w[None], (w + fractions * directions[:,None,:]).flatten(0,1)))
    mass = word_mass(probs(x, candidates), bits)
    losses = objective(mass, sq, head)
    winner = losses.argmin()
    return candidates.index_select(0,winner.view(1))[0]


def score_set(x, y, w, head, features, bits):
    with torch.no_grad():
        mass = word_mass(probs(x, w[None])[0], bits)
        labels = y.argmax(1)
        score, sq = tables(features, head, labels)
        mse = (mass * sq).sum(1).mean()
        penalty = RIDGE * head[1:].square().sum()
        ce = -score.log_softmax(1).T[labels]
        hit = score.argmax(1)[None] == labels[:,None]
        return {"obj":(mse+penalty).item(), "mse":mse.item(),
                "nll":(mass*ce).sum(1).mean().item(),
                "accuracy":(mass*hit).sum(1).mean().item()}


def fit(train, y, test, truth, features, seed, mode):
    device = train.device
    sync(device)
    start = time.perf_counter()
    bits = ((torch.arange(64,device=device)[:,None] >>
             torch.arange(6,device=device)[None,:]) & 1).bool()
    penalty = torch.eye(features.shape[1],dtype=train.dtype,device=device)*RIDGE
    penalty[0,0] = 0
    w = initial_sender(train.shape[-1],seed,train)
    start_w = w.clone()
    h = solve_head(word_mass(probs(train,w[None])[0],bits), features,y,penalty)
    first = score_set(train,y,w,h,features,bits)["obj"]
    if mode == "direct":
        word = torch.arange(64,device=device)
        low = torch.stack([word[(word & (1<<t)) == 0] for t in range(6)])
        high = low + (1<<torch.arange(6,device=device))[:,None]
        rest = torch.tensor([[j for j in range(6) if j!=t] for t in range(6)],device=device)
        other = bits[low].gather(2,rest[:,None,:].expand(-1,32,-1))
        row = design(train)
        gram = row.T @ row + 1e-7 * torch.eye(w.numel(),dtype=train.dtype,device=device)
        controls=(row,gram,train.new_tensor([1.,4.]).view(2,1,1),train.new_tensor([1.,.5,.25]).view(1,3,1))
        for _ in range(24):
            w = direct_step(train,y,w,h,features,bits,(low,high,rest,other),controls)
            h = solve_head(word_mass(probs(train,w[None])[0],bits), features,y,penalty)
    elif mode in ("BP","reducedBP"):
        joint = mode == "BP"
        state_w = torch.zeros_like(w),torch.zeros_like(w)
        state_h = torch.zeros_like(h),torch.zeros_like(h)
        for step in range(1,101 if joint else 25):
            w.requires_grad_(True)
            if joint:
                h.requires_grad_(True)
            mass = word_mass(probs(train,w[None])[0],bits)
            _,sq=tables(features,h,y.argmax(1))
            value=objective(mass,sq,h)
            g=torch.autograd.grad(value,(w,h) if joint else (w,))
            w=adam(w,g[0],state_w,step)
            if joint:
                h=adam(h,g[1],state_h,step)
            else:
                h=solve_head(word_mass(probs(train,w[None])[0],bits),features,y,penalty)
    elif mode != "frozen":
        raise ValueError(mode)
    tr=score_set(train,y,w,h,features,bits)
    he=score_set(test,truth,w,h,features,bits)
    movement=(w-start_w).norm().item()
    sync(device)
    return {"method":mode,"seed":seed,"initial":first,"train":tr,"held":he,"sender_move":movement,
            "fit_and_score_seconds":time.perf_counter()-start,
            "quality_pass":he["accuracy"]>=.75 and he["nll"]<=1.25,"sender_device":str(w.device)}


def main(payload, fixture_meta=None):
    device=torch.device(os.environ.get("HCSN_PACKET_DEVICE","cuda:0"))
    if device.type=="cuda" and not torch.cuda.is_available():
        raise RuntimeError("GPU run requested but no CUDA device available")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    start=time.perf_counter()
    if device.type=="cuda":
        torch.cuda.init()
    def on(data,dtype):
        return torch.tensor(data,dtype=dtype,device=device)
    x,test=(on(payload[k],torch.float64) for k in ("train","test"))
    f=on(payload["receivers"]["physical"],torch.float64)
    y,truth=(torch.nn.functional.one_hot(on(payload[k],torch.long),4).double() for k in ("y","truth"))
    sync(device)
    preparation=time.perf_counter()-start
    visits=[(s,m) for s in SEEDS for m in ("direct","reducedBP","BP","frozen")]
    random.Random(29117).shuffle(visits)
    rows=[]
    for trial,order in enumerate((visits,list(reversed(visits)))):
        for seed,mode in order:
            row=fit(x,y,test,truth,f,seed,mode)
            row["trial"]=trial+1
            rows.append(row)
    record={"dataset":"BasicMotions","device":str(device),"device_name":torch.cuda.get_device_name(device) if device.type=="cuda" else "CPU",
            "torch_version":str(torch.__version__),"fixture":fixture_meta,"input_and_device_initialization_seconds":preparation,
            "script_elapsed_including_torch_import_seconds":time.perf_counter()-ENTRY_TIME,
            "x_shape":list(x.shape),"test_shape":list(test.shape),"receiver_shape":list(f.shape),"rows":rows}
    text=json.dumps(record,sort_keys=True,allow_nan=False)
    with open("result.json","w",encoding="utf-8") as handle:
        handle.write(text+"\n")
    print(text)
