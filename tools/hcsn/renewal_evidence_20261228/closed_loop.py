"""Fixed synthetic partial-feedback trial. Scores never see unchosen rewards."""
import argparse
import json
from pathlib import Path
from time import perf_counter
import numpy as np

from .program import FAST, SLOW, AMPLITUDE, CONTRAST, encode
from .runtime import Reader, scan

METHODS = ("dense", "reset", "compact", "ema", "beta")
ARMS = METHODS + tuple(k+"_bonus" for k in METHODS)
N, T = 24, 48


def world():
    rng = np.random.default_rng(941894)
    rates = np.array([.12,.35,.65,.88])
    probs = np.stack([rng.permutation(rates) for _ in range(N)])
    mean = np.repeat(probs[:,None], T, axis=1)
    mean[8:16,24:,:] = probs[8:16,None,::-1]
    for t in range(8,T,8):
        mean[16:,t:t+8] = np.stack([rng.permutation(rates) for _ in range(8)])[:,None,:]
    return mean, (rng.random(mean.shape)<mean).astype(float), rng.uniform(.05,.6,mean.shape), rng.random(mean.shape)<.86


class Resident(Reader):
    """Retain the verified F32 arrays exactly once across interactive steps."""
    def load(self):
        self.saved = {k:super(Resident,self).weight(k) for k in self.tensors}
        self.used.clear()

    def weight(self, k):
        self.used.add(k)
        return self.saved[k]


class Policies:
    def __init__(self, model):
        self.model = model
        self.obs = np.zeros((10,N,4), dtype=np.float32)
        self.ema = np.full_like(self.obs,.5,dtype=float)
        self.count = np.zeros_like(self.ema)
        self.hits = np.zeros_like(self.ema)
        self.memory = {}
        self.state = None

    def compact(self, v):
        y = np.zeros_like(v)
        for dt in (FAST,SLOW):
            clock = np.float32(np.log((dt-.05)/(1-dt)))+4*(abs(v)-1)
            for sign in (1,-1):
                key = dt,sign
                trace, self.memory[key] = scan(sign*AMPLITUDE*v, clock, self.memory.get(key))
                y += sign*trace
        return .5+.125*y[:,0]/CONTRAST

    def decide(self, cost, legal):
        v = self.obs
        dense_rows = [0,1,5,6]
        readout = v[dense_rows].reshape(-1,1,4)
        x = encode(readout, abs(readout), np.tile(cost,(4,1))[:,None], np.tile(legal,(4,1))[:,None])
        if self.state is not None:
            for pair in self.state:
                for val in pair:
                    val.reshape(4,N,-1)[1::2] = .5
        _, y, self.state = self.model.forward(x,self.state)
        s = np.empty_like(self.ema)
        s[dense_rows] = y["ACT"].reshape(4,N,4)
        s[[2,7]] = self.compact(v[[2,7]].reshape(-1,1,4)).reshape(2,N,4)-cost
        s[[3,8]] = self.ema[[3,8]]-cost
        s[[4,9]] = (1+self.hits[[4,9]])/(2+self.count[[4,9]])-cost
        s[5:] += .4/np.sqrt(1+self.count[5:])
        if not np.isfinite(s).all():
            raise ArithmeticError("non-finite score")
        return np.argmax(np.concatenate([np.zeros_like(s[:,:,:1]),np.where(legal,s,-np.inf)],axis=2),axis=2)

    def observe(self, selected, reward):
        self.obs[:] = selected*(2*reward[:,:,None]-1)
        self.count += selected
        self.hits += selected*reward[:,:,None]
        self.ema += .2*selected*(reward[:,:,None]-self.ema)


def run(models, out, size):
    mean, outcomes, fees, allow = world()
    t0 = perf_counter()
    with Resident(models/size) as model:
        model.load()
        policy = Policies(model)
        t1 = perf_counter()
        record = np.zeros((len(ARMS),N,T),dtype=np.int8)
        for t in range(T):
            decision = policy.decide(fees[:,t],allow[:,t])
            selected = decision[:,:,None] == np.arange(1,5)
            if (selected & ~allow[:,t]).any():
                raise ValueError("veto")
            observed = (selected*outcomes[:,t]).sum(axis=2)
            policy.observe(selected,observed)
            record[:,:,t] = decision
        finished = perf_counter()
        if model.used!=set(model.tensors):
            raise RuntimeError("incomplete model")
        identity = model.identity
    mask = record[...,None] == np.arange(1,5)
    gain = (mask*(outcomes-fees)).sum(axis=-1)
    expected = (mask*(mean-fees)).sum(axis=-1)
    optimum = np.maximum(np.where(allow,mean-fees,-np.inf).max(axis=-1),0.)
    gap = (optimum-expected).mean(axis=-1)
    if np.min(gap)<-1e-12:
        raise ArithmeticError("invalid regret")
    metrics = {}
    for i,k in enumerate(ARMS):
        metrics[k] = dict(regret=float(gap[i].mean()), strata=gap[i].reshape(3,8).mean(axis=1).tolist(),
                          realized=float(gain[i].mean()), proposals=int((record[i]>0).sum()),
                          worlds_won={a:int((gap[i]<gap[j]).sum()) for j,a in enumerate(ARMS)},
                          per_world=gap[i].tolist())
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/"trial.npz",means=mean,outcomes=outcomes,fees=fees,allow=allow,
                        choices=record,arms=np.array(ARMS))
    res = dict(parent=identity,size=size,load_seconds=t1-t0,trial_seconds=finished-t1,arms=metrics)
    (out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False)+"\n")
    print(size,res["trial_seconds"],{k:round(m["regret"],5) for k,m in metrics.items()},flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("models",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("sizes",nargs="+")
    a = p.parse_args()
    for size in a.sizes:
        run(a.models,a.output/size,size)
