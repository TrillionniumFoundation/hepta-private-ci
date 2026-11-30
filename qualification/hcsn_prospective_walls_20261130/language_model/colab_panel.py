"""Auditable equal-token and equal-wall character modeling with physical wires."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import time
from collections import Counter

import torch
from torch import nn
from torch.nn import functional as F


GAIN = .2935240822179327
LO = math.log1p(-GAIN)
SPAN = math.log1p(GAIN)-LO
T = 32
CORPUS_HASH = "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"


def split(raw):
    assert hashlib.sha256(raw).hexdigest() == CORPUS_HASH
    cuts = [0, len(raw)*9//10, len(raw)*95//100, len(raw)]
    vocab = sorted(set(raw[:cuts[1]]))
    ids = {c:i for i,c in enumerate(vocab)}
    stream = torch.tensor([ids[c] for c in raw], dtype=torch.uint8)
    parts = []
    covered = []
    for lo,hi in zip(cuts,cuts[1:]):
        rows = stream[lo:hi].unfold(0,T+1,T)
        parts.append(rows)
        targets = (lo+1, lo+(len(rows)*T))
        assert targets[1] < hi and (not covered or covered[-1][1] < targets[0])
        covered.append(targets)
    return parts, {"target_ranges_inclusive":covered,"chars":len(raw),"cuts":cuts,
                   "vocab":vocab,"blocks":[len(p) for p in parts],"sha256":CORPUS_HASH}


def bern(q):
    p = torch.ones_like(q[...,:1])
    for i in range(3):
        v = q[...,i:i+1]
        p = torch.cat((p*(1-v),p*v),-1)
    return p


class Sender(nn.Module):
    def __init__(self, width, hidden, outputs):
        super().__init__()
        self.norm = nn.LayerNorm(width)
        self.temporal = nn.Conv1d(width,width,T,groups=width)
        self.ff = nn.Sequential(nn.Linear(width,hidden),nn.GELU(),nn.Linear(hidden,width))
        self.drive = nn.Linear(width,outputs)

    def forward(self,x):
        x = self.norm(x)
        temporal = self.temporal(F.pad(x.transpose(1,2),(T-1,0))).transpose(1,2)
        return self.drive(x + temporal + self.ff(x))


class Hepta(nn.Module):
    def __init__(self, table):
        super().__init__()
        self.sender = Sender(32,64,8)
        self.mix = nn.Linear(32,32)
        # Word index t=0 is least significant. Use four terminal physical quotes.
        self.register_buffer("table",table.reshape(8,8,4).permute(1,0,2).reshape(8,32))

    def forward(self,x):
        q = (torch.log1p(GAIN * self.sender(x).tanh())-LO)/SPAN
        windows = F.pad(q.transpose(1,2),(5,0),value=-LO/SPAN).unfold(-1,6,1)
        first = bern(windows[...,:3])
        last = bern(windows[...,3:])
        physical = ((first @ self.table).unflatten(-1,(8,4))*last.unsqueeze(-1)).sum(-2)
        return self.mix(physical.transpose(1,2).flatten(2))


class LIF(nn.Module):
    def __init__(self):
        super().__init__()
        self.sender = Sender(32,52,32)
        self.mix = nn.Linear(32,32)
        self.leak = nn.Parameter(torch.full((32,),math.log(4.)))

    def forward(self,x):
        drive = self.sender(x)
        v = torch.zeros_like(drive[:,0])
        leak = self.leak.sigmoid()
        out = []
        for inp in drive.unbind(1):
            v = leak*v+inp
            smooth = (4*(v-.5)).sigmoid()
            z = smooth+((v>=.5).to(v.dtype)-smooth).detach()
            v = v - .5*z
            out.append(z)
        return self.mix(torch.stack(out,1))


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.ln1 = nn.LayerNorm(24)
        self.ln2 = nn.LayerNorm(24)
        self.qkv = nn.Linear(24,72)
        self.out = nn.Linear(24,24)
        self.ff = nn.Sequential(nn.Linear(24,96),nn.GELU(),nn.Linear(96,24))

    def forward(self,x):
        b,t,d = x.shape
        q,k,v = self.qkv(self.ln1(x)).view(b,t,3,4,6).permute(2,0,3,1,4).unbind(0)
        y = F.scaled_dot_product_attention(q,k,v,is_causal=True)
        h = x + self.out(y.transpose(1,2).contiguous().view(b,t,d))
        return h + self.ff(self.ln2(h))


class Model(nn.Module):
    def __init__(self,arm,table,vocab):
        super().__init__()
        d = 24 if arm=="transformer" else 32
        self.embed = nn.Embedding(vocab,d)
        self.pos = nn.Parameter(torch.zeros(T,d))
        make = (lambda: Hepta(table)) if arm in ("hepta","direct") else (Attention if arm=="transformer" else LIF)
        self.blocks = nn.Sequential(make(),make())
        self.norm = nn.LayerNorm(d)
        self.head = nn.Linear(d,vocab)

    def features(self,x):
        return self.norm(self.blocks(self.embed(x)+self.pos[:x.shape[1]]))

    def forward(self,x):
        return self.head(self.features(x))


def sync(device):
    if device.type=="cuda": torch.cuda.synchronize(device)


def stream_ids(total, b, seed):
    gen = torch.Generator().manual_seed(93871+seed)
    while True:
        perm = torch.randperm(total,generator=gen)
        yield from perm[:len(perm)//b*b].reshape(-1,b)


def torch_copy(model):
    return {key:value.detach().clone() for key,value in model.state_dict().items()}


def metrics(losses, correct):
    n = losses.numel()
    nll = losses.double().mean().item()
    return {"n":n,"nll":nll,"bpc":nll/math.log(2),"ppl":math.exp(nll),"acc":correct.double().mean().item(),
            "chunk_nll":losses.double().mean(1).tolist()}


def head_ridge(G,R):
    penalty = torch.eye(len(G),device=G.device,dtype=G.dtype)*(.001*G[-1,-1])
    penalty[-1,-1] = 0.
    return torch.linalg.solve(G+penalty,R)


def direct_logits(h,H):
    feat = torch.cat((h,torch.ones_like(h[...,:1])),-1).double()
    return (feat@H).clamp_min(1e-4).log()


@torch.no_grad()
def evaluate(model,rows,device,head=None):
    losses,correct = [],[]
    for r in rows.split(64):
        r=r.to(device=device,dtype=torch.long)
        logits=model(r[:,:-1]) if head is None else direct_logits(model.features(r[:,:-1]),head)
        loss=F.cross_entropy(logits.flatten(0,1),r[:,1:].reshape(-1),reduction="none").reshape(-1,T)
        losses.append(loss.cpu())
        correct.append((logits.argmax(-1)==r[:,1:]).cpu())
    return metrics(torch.cat(losses),torch.cat(correct))


@torch.no_grad()
def causal(model,rows,device,V,head=None):
    x=rows[:3,:-1].to(device=device,dtype=torch.long)
    dist=lambda x: ((model(x) if head is None else direct_logits(model.features(x),head)).log_softmax(-1))
    a=dist(x)
    errors=[]
    for cut in (1,7,16,31):
        z=x.clone()
        z[:,cut:] = (z[:,cut:]+17)%V
        errors.append(float((a[:,:cut]-dist(z)[:,:cut]).abs().max()))
    assert max(errors)<1e-4
    return errors


def run_arm(raw,table,arm,seed,device,panel):
    boot=time.perf_counter()
    parts,source=split(raw)
    V=len(source["vocab"])
    rows,validation,test=parts
    if panel:
        def sample(data):
            return data[torch.linspace(0,len(data)-1,128).round().long()]
        validation,test=sample(validation),sample(test)
    b,seconds=(16,8.) if panel else (32,30.)
    fixes=48 if panel else len(rows)//b
    torch.manual_seed(seed)
    if device.type=="cuda":torch.cuda.manual_seed_all(seed)
    model=Model(arm,table,V).to(device)
    initial={n:p.detach().clone() for n,p in model.named_parameters()}
    count=sum(p.numel() for p in model.parameters())
    direct=arm=="direct"
    if direct:
        model.requires_grad_(False)
        G=torch.zeros(33,33,dtype=torch.float64,device=device)
        R=torch.zeros(33,V,dtype=torch.float64,device=device)
    else:
        opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
    if device.type=="cuda": torch.cuda.reset_peak_memory_stats(device)
    sync(device)
    init_seconds=time.perf_counter()-boot
    t0=time.perf_counter()
    marks={}
    step=0
    previous_elapsed=0.
    previous_state=None
    def save():
        return (G.clone(),R.clone()) if direct else torch_copy(model)
    for idx in stream_ids(len(rows),b,seed):
        block=rows[idx].to(device=device,dtype=torch.long)
        X,Y=block[:,:-1],block[:,1:]
        if direct:
            with torch.no_grad():
                h=model.features(X).flatten(0,1).double()
                h=torch.cat((h,torch.ones_like(h[:,:1])),-1)
                G.addmm_(h.T,h)
                R.T.index_add_(0,Y.reshape(-1),h)
                # Every finished direct update deploys a solved head; count it in fit time.
                direct_head=head_ridge(G,R)
        else:
            opt.zero_grad(set_to_none=True)
            z=model(X)
            loss=F.cross_entropy(z.reshape(-1,V),Y.reshape(-1))
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),1.)
            opt.step()
        sync(device)
        elapsed=time.perf_counter()-t0
        step+=1
        if step==fixes: marks["tokens"]=(save(),step,elapsed)
        if elapsed<=seconds:
            previous_state=save()
            previous_elapsed=elapsed
        elif "wall" not in marks:
            if previous_state is None:
                raise RuntimeError("No update fit inside the prespecified wall budget")
            marks["wall"]=(previous_state,step-1,previous_elapsed)
            previous_state=None
        if len(marks)==2: break
    end_fit=time.perf_counter()-t0
    results={}
    eval_started=time.perf_counter()
    for key,(state,n,elapsed) in marks.items():
        head=None
        if direct:head=head_ridge(*state)
        else:model.load_state_dict(state)
        model.eval()
        delta=lambda prefix: math.sqrt(sum(float((p.detach()-initial[name]).double().square().sum()) for name,p in model.named_parameters() if name.startswith(prefix)))
        results[key]={"sender_or_block_displacement":delta("blocks."),"gradient_head_displacement":delta("head."),
                      "direct_head_frobenius":float(head.norm()) if direct else None,
                      "updates":n,"train_tokens":n*b*T,"fit_seconds":elapsed,
                      "causal_suffix_max_errors":causal(model,validation,device,V,head),
                      "validation":evaluate(model,validation,device,head),
                      "test":evaluate(model,test,device,head)}
    sync(device)
    return {"arm":arm,"seed":seed,"parameters":count,"gradient_parameters":0 if direct else count,
            "direct_written_coefficients":33*V if direct else 0,
            "device":str(device),"torch":torch.__version__,"hardware":torch.cuda.get_device_name(device) if device.type=="cuda" else platform.processor(),
            "cuda_version":torch.version.cuda,"peak_allocated_bytes":torch.cuda.max_memory_allocated(device) if device.type=="cuda" else None,
            "init_seconds":init_seconds,"total_fit_seconds":end_fit,"total_eval_seconds":time.perf_counter()-eval_started,
            "runtime_seconds":time.perf_counter()-boot,"source":source,"budgets":results}


def table_tensor(rows):
    return torch.tensor([row[-4:] for row in rows],dtype=torch.float32)


def command():
    ap=argparse.ArgumentParser()
    ap.add_argument("corpus",type=Path)
    ap.add_argument("table",type=Path)
    ap.add_argument("arm",choices=("hepta","lif","transformer","direct"))
    ap.add_argument("seed",type=int)
    ap.add_argument("out",type=Path)
    ap.add_argument("--device",default="cpu")
    ap.add_argument("--panel",action="store_true")
    a=ap.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    device=torch.device(a.device)
    if device.type=="cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA is required by this language-model panel")
    raw=a.corpus.read_bytes()
    table=table_tensor(json.loads(a.table.read_text()))
    out=run_arm(raw,table,a.arm,a.seed,device,a.panel)
    a.out.write_text(json.dumps(out,separators=(",",":"),allow_nan=False)+"\n")



TERMINAL_FEATURES=[[-1.0509030957533778,-0.733999390805085,1.249130189444238,-0.6045180897036543],[-1.0508009257841757,-0.7329543574078796,1.2198561528012857,-0.585684419125702],[-1.0507062632207316,-0.7314468436647149,1.1732448807324551,-0.5557503393638048],[-1.0508064101530528,-0.7328943918975769,1.2194224090697656,-0.5854294840644131],[-1.0508164951440393,-0.7295368593209148,1.0735567644912862,-0.4910649114863691],[-1.0508136637534005,-0.7293786229200058,1.0592886089625067,-0.4818312598414193],[-1.0508721170923647,-0.7324771811783901,1.2058503291232516,-0.5765723597110672],[-1.0508743438416503,-0.7325997379478469,1.2094356961596855,-0.5788840225049373],[-1.0491401624800745,-0.7325102842484355,0.8349023725595844,-0.3287808434250869],[-1.049040354897291,-0.7324984851937036,0.8141517912131199,-0.3154363256183106],[-1.0488937361577833,-0.7324948808703337,0.7859877684283607,-0.2974285265548174],[-1.049107293933107,-0.7325055852239959,0.8278787834387231,-0.32425760876059406],[-1.050319629274774,-0.7334958001869682,1.1600236927859098,-0.5431547642225061],[-1.050458001917169,-0.7337798097139617,1.212607385704141,-0.5785054866708377],[-1.0503348031173945,-0.7335693462007644,1.1722015016077183,-0.5514099005479518],[-1.0500443654865812,-0.7330942862345544,1.070709033314645,-0.48352329678866024],[-0.9027124731320902,-0.733225777953077,0.14553525281671817,0.26440196326709137],[-0.8989292784861443,-0.733327181051976,0.1153186836701648,0.2883349648841176],[-0.8915827840066343,-0.7335041210957447,0.056820892257502774,0.3346649032523246],[-0.8989214059151827,-0.7333217837579179,0.11515894158123759,0.2884387313600114],[-0.8790577871550107,-0.7338175235515392,-0.04095236488441048,0.4124000496403332],[-0.8744963530088988,-0.7339209169685097,-0.0763184919991033,0.44054171854316915],[-0.902253329794137,-0.7332505699866152,0.14211811624105702,0.2671621007895092],[-0.9024533803147943,-0.7332459919920388,0.1437309751899049,0.26588817646833157],[-1.000728461370462,-0.7340799670786652,1.0665707410337266,-0.4400728791362551],[-1.0071322375968166,-0.7340982398742434,1.1322606564188864,-0.4897695495209177],[-1.0161537569695724,-0.7341224695904816,1.2264548476459347,-0.5608741091277623],[-1.0030909970812605,-0.7340836994876531,1.090647106310888,-0.45830727617128253],[-1.0049165888276594,-0.7332675789025355,1.091169273994945,-0.46161978611679],[-1.0049189102006608,-0.7331575341826022,1.0884220064469776,-0.4599705435376146],[-0.9756616856151052,-0.7332659309335232,0.8028441030550468,-0.24229606732530923],[-0.9816184651217078,-0.7335162318360173,0.8657575835654547,-0.2893580203443779],[0.9567968698928179,1.5311177132173879,-1.4319170303960316,-0.6845796749045032],[0.9569090096374696,1.5564243353521667,-1.4331620285889752,-0.7420710266644326],[0.9570128468104265,1.6010281464617073,-1.4363929898273937,-0.8417989319359737],[0.9569029918840749,1.5567519646187713,-1.4332488616701995,-0.7427045083087253],[0.956891925545729,1.7083439079687903,-1.4486557377422682,-1.0748110844435268],[0.9568950325214979,1.725707915767659,-1.4503788652324736,-1.1129122207748765],[0.9568308788728314,1.5685680447592847,-1.4353012808360432,-0.7672858131723632],[0.9568284345191351,1.5653172525680874,-1.4350060556673108,-0.7601096751127703],[0.9587220424809927,1.9004883831436798,-1.4661695500205398,-1.49941696731865],[0.9588304169430316,1.937986120889115,-1.4705249475720998,-1.5805452227653707],[0.9589895011391405,1.9944303199546307,-1.477243856664551,-1.7023570498974125],[0.9587577395414226,1.9128041676496286,-1.4675983898738425,-1.5260688825382958],[0.9574363289808538,1.533879060535246,-1.4298227507513943,-0.6950756601791926],[0.9572848837773851,1.4972972097736184,-1.4266703748072516,-0.613911994467278],[0.95741972786558,1.5283334356370566,-1.4290295055102673,-0.6832152131858381],[0.9577372173057965,1.6085465654113997,-1.4362488903921913,-0.860618907659346],[1.068709018183213,-0.23388073949564006,0.03633826496828474,1.2888185507267438],[1.0706585610053136,-0.28811216202302964,0.07672658638646908,1.3583631881811133],[1.0743575816031257,-0.3856362508537361,0.1519050039607859,1.4801492996341754],[1.0706625857208212,-0.2862139184187463,0.07603845959297122,1.354937701440531],[1.0804124827982078,-0.5529490750587237,0.2790930732194577,1.6922163937319694],[1.0825426528409732,-0.6102734895157619,0.32417025039593445,1.7629283456698994],[1.0689472779646105,-0.24354180506835005,0.041843222320995827,1.3036208963417688],[1.0688435239035279,-0.24102275691454775,0.039871097714380334,1.3005169719415397],[1.0045476613588773,-0.2989997762915763,-0.3984632558378604,2.0171444564098566],[0.9991736025857365,-0.2981194684366996,-0.4246847688222337,2.0489798226331097],[0.991279486900959,-0.2982925164994412,-0.459443411361134,2.093875504517623],[1.002586421355822,-0.2962715522737916,-0.40959149253268495,2.0254606652103146],[1.0010538827591167,0.27201323247576575,-0.7281096216610358,1.1843391436489574],[1.0010519244623022,0.3339425737252848,-0.7567836706526915,1.0849372219670288],[1.0239359839620001,0.1353943562466895,-0.5097044607155937,1.1951834063600877],[1.0195510614803138,0.02138018595233785,-0.48561984460481145,1.4186785263793933]]

def gpu_bundle():
    import base64,zlib
    root=Path("/kaggle/working") if Path("/kaggle/working").is_dir() else Path.cwd()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required by preregistered character LM training panel")
    device=torch.device("cuda:0")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.cuda.init()
    from urllib.request import urlopen
    path=root/"tinyshakespeare-86c4e6aa.txt"
    if path.is_file():
        raw=path.read_bytes()
    else:
        url="https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
        with urlopen(url,timeout=45) as stream:
            raw=stream.read(1115395)
        assert len(raw)==1115394 and hashlib.sha256(raw).hexdigest()==CORPUS_HASH
        path.write_bytes(raw)
    assert hashlib.sha256(raw).hexdigest()==CORPUS_HASH
    table=torch.tensor(TERMINAL_FEATURES,dtype=torch.float32)
    result={"source_sha256":CORPUS_HASH,"device":torch.cuda.get_device_name(device),
        "compute_capability":list(torch.cuda.get_device_capability(device)),
        "torch":torch.__version__,"cuda":torch.version.cuda,"models":[]}
    print(json.dumps({k:v for k,v in result.items() if k!="models"}),flush=True)
    for arm in ("hepta","lif","transformer","direct"):
        record=run_arm(raw,table,arm,17,device,True)
        result["models"].append(record)
        (root/"partial_lm.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False))
        print(arm,{k:(v["train_tokens"],v["validation"]["bpc"]) for k,v in record["budgets"].items()},flush=True)
    (root/"result.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
    print("completed panel",hashlib.sha256((root/"result.json").read_bytes()).hexdigest(),flush=True)

if __name__=="__main__": gpu_bundle()
