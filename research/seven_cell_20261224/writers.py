"""Cross-writer transfer: one logged stream, then a separate full-information audit."""
import argparse
import ctypes as ct
from hashlib import sha256
import io
import json
from pathlib import Path

import numpy as np

from views import MASKS, features, load_data, loss, votes

SHIFT = 1 << 22
SCALE = 1 << 14
PRICE = 7
TRA = "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd"
ROW, COL = np.indices((8,8))
VIEWS = tuple(a.ravel() for a in (ROW < 4, ROW >= 4, COL < 4, (ROW+COL)%2 == 0))
FULL = np.ones(64, dtype=bool)


def ensure(ok, name):
    if not ok:
        raise ValueError(name)


def identity(x):
    return sha256(np.asarray(x, dtype="<i8").tobytes()).hexdigest()


class Kernel:
    def __init__(self, folder):
        self.info = {}
        self.calls = 0
        self.updates = 0
        for name, func, arity in (("credit","mem_credit_step",6), ("view_gate","view_gate",5)):
            f = (folder/(name+".so")).resolve(strict=True)
            self.info[name] = sha256(f.read_bytes()).hexdigest()
            method = getattr(ct.CDLL(str(f)),func)
            method.argtypes = [ct.c_uint64]*arity
            method.restype = ct.c_uint64
            setattr(self,func,method)

    def gain(self, outcomes, prior=0, weight=0):
        n = int(outcomes.size)
        if not n:
            return prior
        total = int(outcomes.sum())*SCALE
        gap = total-n*prior
        d = (abs(gap)+(n+weight-1)//2)//(n+weight)
        expected = prior + (d if gap >= 0 else -d)
        ensure(n <= 4096 and np.max(np.abs(outcomes)) <= 196, "update support")
        got = self.mem_credit_step(SHIFT+prior,n,n*SHIFT+total,0,weight,2*SHIFT)-SHIFT
        self.updates += 1
        ensure(expected == got, "native gain")
        return got

    def decisions(self, scores, coins=None):
        logging = int(coins is not None)
        toss = np.zeros_like(scores) if coins is None else coins
        raw = np.fromiter((self.view_gate(SHIFT+int(v),PRICE,logging,int(r),0)
                           for v,r in zip(scores.flat,toss.flat,strict=True)),
                          dtype=np.int64,count=scores.size).reshape(scores.shape)
        self.calls += scores.size
        ordinary = scores > PRICE*SCALE
        mixed = (logging == 1) & (~ordinary)
        expected = np.where(mixed,toss,ordinary.astype(int))
        take, inv = raw & 1, 1+((raw >> 2)&1)
        ensure(np.array_equal(raw,expected*(8*PRICE+1)+ordinary*2+mixed*4), "gate word")
        ensure(np.array_equal(inv,1+mixed), "gate propensity")
        return take, inv

    def controls(self):
        checks = 0
        for p in range(99):
            for v in [0,2*SHIFT,SHIFT+p*SCALE-1,SHIFT+p*SCALE,SHIFT+p*SCALE+1]:
                for mode in (0,1):
                    for coin in (0,1):
                        hi = int(v > SHIFT+p*SCALE)
                        random = mode*(1-hi)
                        expected = (hi+random*coin)*(8*p+1)+hi*2+random*4
                        ensure(self.view_gate(v,p,mode,coin,0) == expected, "gate boundary")
                        checks += 1
        for index, invalid in enumerate((2*SHIFT+1,99,2,2,1)):
            for bad in (invalid,2**64-1):
                row = [SHIFT,7,1,1,0]
                row[index] = bad
                ensure(self.view_gate(*row)==1024, "gate reject")
                checks += 1
        return checks


class Exemplars:
    def __init__(self, x, y):
        self.x, self.y = x[:800], y[:800]

    def predict(self, images, mask):
        ensure(mask.sum() in (32,64), "pixel count")
        return votes(np.concatenate((self.x,images)), self.y, mask, None)

    def first(self, images):
        return np.stack([self.predict(images,m) for m in VIEWS])


def fit(kernel, views, top, gains):
    empirical = np.zeros((4,8), dtype=np.int64)
    hierarchical = np.zeros_like(empirical)
    pooled = np.zeros_like(empirical)
    for t in range(1,8):
        group = top == t
        pooled[:,t] = kernel.gain(gains[group])
        for v in range(4):
            here = group & (views==v)
            direct = gains[here]
            empirical[v,t] = kernel.gain(direct)
            prior = kernel.gain(gains[group & ~here])
            hierarchical[v,t] = kernel.gain(direct,prior,16)
    return empirical, hierarchical, pooled


def initialize(kernel, clf, images, labels):
    partial = clf.first(images)
    full = clf.predict(images,FULL)
    gains = loss(partial,labels)-loss(full,labels)
    top = features(partial)[0]
    control = np.zeros((4,8),dtype=np.int64)
    cutoffs = []
    for j in range(4):
        cutoff = max(range(-1,8),key=lambda t:(gains[j,top[j]<=t]-PRICE).sum())
        cutoffs.append(cutoff)
        control[j] = (np.arange(8)<=cutoff)*(PRICE+1)*SCALE
    old = [np.repeat(np.arange(4),len(images)), top.ravel(), gains.ravel()]
    pooled = fit(kernel,*old)[2]
    return control, pooled, old, cutoffs


class Stream:
    """Isolated simulated effects, authoritatively priced once per image in this log."""
    def __init__(self, clf, images, labels):
        self.clf = clf
        self.images = images
        self.labels = labels
        self.seen = set()
        self.acquired = 0
        self.log = sha256()

    def observe(self, kernel, control, indices, view, coins):
        ids = set(map(int,indices))
        ensure(len(ids)==len(indices) and not self.seen.intersection(ids), "duplicate effect")
        # The policy sees only one initial view of each logged example.
        counts = np.zeros((len(indices),10),dtype=np.int64)
        for j,mask in enumerate(VIEWS):
            inside = view==j
            counts[inside] = self.clf.predict(self.images[indices[inside]],mask)
        top = counts.max(axis=1)
        take, inv = kernel.decisions(control[view,top],coins)
        chosen = take.astype(bool)
        self.seen.update(ids)
        self.acquired += int(take.sum())
        # First read of the other pixels. No hidden score if the rule abstains.
        bought = self.clf.predict(self.images[indices[chosen]], FULL)
        truth = self.labels[indices]
        response = np.zeros(len(indices),dtype=np.int64)
        response[chosen] = (loss(counts[chosen],truth[chosen])-loss(bought,truth[chosen]))*inv[chosen]
        rows = np.column_stack((indices,view,top,take,inv,PRICE*take,response))
        self.log.update(rows.astype("<i8").tobytes())
        tally = {"events":len(indices),"purchased":int(take.sum()),"logging_extras":int((take*(inv-1)).sum()),
                 "probability_one":int((inv==1).sum()),"paid_units":int(take.sum())*PRICE}
        return [view,top,response],tally


def decisions(kernel, clf, x, y, control, old):
    rng = np.random.default_rng(134215)
    ordered = rng.permutation(len(y))
    view = rng.integers(0,4,len(y))
    coins = rng.integers(0,2,len(y))
    stream = Stream(clf,x,y)
    def observe(start,end):
        return stream.observe(kernel,control,ordered[start:end],view[start:end],coins[start:end])

    current = control.copy()
    epochs = []
    for i in range(2):
        start = i*1536
        new, history_cost = observe(start,start+1024)
        old = [np.concatenate((a,b)) for a,b in zip(old,new,strict=True)]
        empirical, candidate, _ = fit(kernel,*old)
        check, decision_cost = observe(start+1024,start+1536)
        v,t,gain = check
        alt,_ = kernel.decisions(candidate[v,t])
        inc,_ = kernel.decisions(current[v,t])
        paired = (alt-inc)*(gain-PRICE)
        mean = float(paired.mean())/98
        se = float(paired.std(ddof=1)/np.sqrt(len(paired)))/98
        accept = mean>1.645*se
        previous = identity(current)
        if accept:
            current = candidate.copy()
        epochs.append({"epoch":i+1,"training":history_cost,"selection":decision_cost,
                       "paired_estimate":mean,"paired_se":se,"differ":int((alt!=inc).sum()),
                       "decision":"adopt" if accept else "hold","previous":previous,
                       "proposal":identity(candidate),"current":identity(current)})
    # Refuse a repeated id before doing any effect, with no ledger mutation.
    before = (len(stream.seen),stream.acquired,stream.log.hexdigest())
    try:
        observe(0,1)
    except ValueError as err:
        ensure(str(err)=="duplicate effect","duplicate cause")
    else:
        raise ValueError("duplicate succeeded")
    ensure(before==(len(stream.seen),stream.acquired,stream.log.hexdigest()),"replayed")
    ensure(not set(ordered[3072:]).intersection(stream.seen),"target reuse")
    info = {"epochs":epochs,"events":len(stream.seen),"paid":stream.acquired,
            "half_pixels":stream.acquired*32,"bill":stream.acquired*PRICE/98,
            "feedback_log_digest":stream.log.hexdigest(),"duplicate_refused":True,
            "order":identity(ordered),"final_ids":identity(ordered[3072:])}
    return info,ordered[3072:],{"empirical":empirical,"hierarchical":candidate,"gated":current}


def evaluate(gates, cheap, full, labels):
    l0 = loss(cheap,labels)
    l1 = loss(full,labels)
    risks = {k:np.where(a,l1+PRICE,l0) for k,a in gates.items()}
    output = {}
    for k,r in risks.items():
        amt = (risks["vote"]-r)
        avg = amt.mean(axis=0)/98
        mean = float(avg.mean())
        se = float(avg.std(ddof=1)/np.sqrt(len(avg)))
        by_view = (amt.mean(axis=1)/98).tolist()
        output[k] = {"purchases":int(gates[k].sum()),"paid_loss":float(r.mean())/98,
                     "votes_minus_policy":mean,"paired_se":se,"nominal_95":[mean-1.96*se,mean+1.96*se],
                     "view_savings":by_view,"positive":int((avg>0).sum()),"negative":int((avg<0).sum()),
                     "zero":int((avg==0).sum()),"decision_digest":identity(gates[k]),
                     "risk_sum_units":int(r.sum()),"passes":mean>1.96*se and min(by_view)>=0}
    return output


def study(file, folder):
    buf = file.read_bytes()
    ensure(sha256(buf).hexdigest()==TRA, "UCI digest")
    raw = np.loadtxt(io.BytesIO(buf),delimiter=",",dtype=np.int64)
    ensure(raw.shape==(3823,65), "unexpected cohort")
    x,y = raw[:,:64],raw[:,64]
    kernel = Kernel(folder)
    edges = kernel.controls()
    src, truth = load_data()
    clf = Exemplars(src,truth)
    control,pool,old,cutoffs = initialize(kernel,clf,src[800:1300],truth[800:1300])
    stream, final, cast = decisions(kernel,clf,x,y,control,old)
    # After the stream policies are frozen, do a separate outcome audit.
    partial = clf.first(x)
    top = features(partial)[0]
    view = np.arange(4)[:,None]
    primary = {"stop":np.zeros_like(top),"buy":np.ones_like(top)}
    for k,table in (("vote",control),("pooled",pool)):
        primary[k] = kernel.decisions(table[view,top])[0]
    secondary = {k:a[:,final] for k,a in primary.items()}
    for k,table in cast.items():
        secondary[k] = kernel.decisions(table[view,top[:,final]])[0]
    full = clf.predict(x,FULL)
    fixed = evaluate(primary,partial,full,y)
    future = evaluate(secondary,partial[:,final],full[final],y[final])
    for k in cast:
        mean = future[k]["votes_minus_policy"]
        future[k]["exposures_to_cover_log_only"] = int(np.ceil(stream["bill"]/mean)) if mean>0 else None
    return {"target_sha256":TRA,"images":len(y),"final_images":len(final),"price_units":PRICE,
            "training_ids":"800:1300","original_exemplars":800,"pixel_masks":MASKS,"vote_cutoffs":cutoffs,
            "native":kernel.info,"native_gate_calls":kernel.calls,"native_numerical_calls":kernel.updates,
            "separate_gate_checks":edges,"common_stream":stream,"frozen":fixed,"remaining":future,
            "audit_full_evaluations":len(x),"audit_first_views":4*len(x),
            "production_promotion":False}


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination",type=Path)
    parser.add_argument("native",type=Path)
    args = parser.parse_args()
    print(json.dumps(study(args.destination,args.native),indent=2,sort_keys=True,allow_nan=False))
