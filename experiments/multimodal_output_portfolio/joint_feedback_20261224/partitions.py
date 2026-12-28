"""All balanced splits. Batched CPU implementation of the prospectively fixed sensitivity check."""
import os
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
import json
import time
import zipfile

import numpy as np

from analyze import SCHEDULES, COST, schedule, TRAIN
from prepare import bound, BANK, BANK_JSON
from saved import check, decode, quality
from residual import text_options

C = np.array(COST)
N = 12870
ACTIONS = np.zeros((21,73))
for i,s in enumerate(SCHEDULES):
    for j,p in schedule(s).items():
        ACTIONS[i,j] = p
SLOTS = np.zeros((73,4), dtype=int)
for j in range(1,73):
    m = ((j-1)%8)//2
    SLOTS[j] = SLOTS[(j-1)//8]
    SLOTS[j,m] = 2 if SLOTS[j,m] else 1+(j-1)%2


def text_bank(draft,target,eligible,case):
    # A row's own clean record never participates, including on the training split.
    vocab = b" abcdefghijklmnopqrstuvwxyz"
    check(all(set(y)<=set(vocab) for i,y in enumerate(target) if case!=i), "fixed alphabet")
    check(not eligible[:,case].any(), "own target in corpus")
    def aggregate(counter):
        vectors = np.array([counter(t) if j!=case else [0]*len(vocab)
                            for j,t in enumerate(target)],dtype=float)
        return eligible@vectors
    counts = aggregate(lambda s:[s.count(b) for b in vocab])
    prior = (counts+1)/(counts.sum(axis=1,keepdims=True)+len(vocab))
    char = np.tile(np.frombuffer(draft,np.uint8),(N,1))
    for i,ch in enumerate(draft):
        if ch!=95:
            continue
        left = draft[i-1] if i else 32
        right = draft[i+1] if i+1<len(draft) else 32
        p = prior.copy()
        if left!=95:
            transitions = aggregate(lambda s:[Counter(zip(b" "+s,s+b" "))[left,b] for b in vocab])
            p *= (transitions+4*p)/p
        if right!=95:
            transitions = aggregate(lambda s:[Counter(zip(b" "+s,s+b" "))[b,right] for b in vocab])
            p *= (transitions+.1)/(counts+2.)
        char[:,i] = np.frombuffer(vocab,np.uint8)[p.argmax(1)]
    lex = char.copy()
    matched = np.zeros(N)
    words = [Counter(s.split()) if j!=case else Counter() for j,s in enumerate(target)]
    begin = 0
    for token in draft.split(b" "):
        if 95 in token:
            legal = sorted({w for d in words for w in d if len(w)==len(token)
                            and all(x==95 or x==y for x,y in zip(token,w))})
            if legal:
                count = eligible@np.array([[d[w] for w in legal] for d in words],float)
                ok = count.max(axis=1)>0
                matched[ok] += token.count(95)
                ids = count[ok].argmax(axis=1)
                lex[ok,begin:begin+len(token)] = np.array([list(w) for w in legal],np.uint8)[ids]
        begin += len(token)+1
    rate = matched/len(draft)
    for i in [0,1,23,127,5011,7651,N-1]:
        x,confidence = text_options(draft,[target[j] for j in np.where(eligible[i])[0]])
        check((draft,char[i].tobytes(),lex[i].tobytes())==x and rate[i]==confidence, "reference proposals")
    return char,lex,rate


def dataset(bank,media):
    train = np.array(list(combinations(range(16),8)))
    check(train.shape==(N,8),"split count")
    test = np.stack([np.setdiff1d(np.arange(16),a) for a in train])
    mask = np.zeros((N,16),float)
    np.put_along_axis(mask,train,1.,axis=1)
    check(np.all(np.take_along_axis(mask,test,axis=1)==0),"complements")
    with zipfile.ZipFile(bank) as z:
        bound(bank.read_bytes(),BANK)
        cases = json.loads(bound(z.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
        check(len({p["participant_id"] for p in cases})==16, "one participant per context")
        def get(x):
            return bound(z.read(x["name"]),x["sha256"])
        e = np.array([np.frombuffer(get(p["embedding"]),"<f4").reshape(4,768)
                      for p in cases],float)
        distance = np.square(e[:,None,:,:]-e[None,:,:,:]).sum(axis=(2,3))/4
        labels = [get(p["targets"][0]) for p in cases]
        confidence = np.zeros((N,16))
        scores = np.empty((N,16,4,3))
        same = np.empty((N,16,4),bool)
        for i,p in enumerate(cases):
            keep = mask.copy()
            keep[:,i] = 0
            draft = get(p["inputs"][0])
            char,word,confidence[:,i] = text_bank(draft,labels,keep,i)
            same[:,i,0] = (char==word).all(axis=1)
            with zipfile.ZipFile(media/f"media_{i:02d}.zip") as actual:
                check(actual.read("m0_v1")==char[-1].tobytes() and
                      actual.read("m0_v2")==word[-1].tobytes(),"original split exact text")
                for m in (1,2,3):
                    data = [actual.read(f"m{m}_v{k}") for k in range(3)]
                    check(data[0]==get(p["inputs"][m]),"input identity")
                    y = decode(m,get(p["targets"][m]))
                    scores[:,i,m] = [float(quality(m,decode(m,x),y)) for x in data]
                    same[:,i,m] = data[1]==data[2]
            memo = {}
            def value(x):
                if x not in memo:
                    memo[x] = float(quality(0,x,labels[i]))
                return memo[x]
            scores[:,i,0,0] = value(draft)
            scores[:,i,0,1] = [value(row.tobytes()) for row in char]
            scores[:,i,0,2] = [value(row.tobytes()) for row in word]
    check(tuple(train[-1])==TRAIN,"index")
    return train,test,distance,scores,same,confidence


def feedback(pred,true,same):
    """Choose on forecasts and observable equality only, then evaluate against true losses."""
    # Predicted costs per first innovation, pooling the indistinguishable first states.
    shape = pred.shape[:-1]
    def children(x):
        fee_stop = x[...,1:9,None]
        second = x[...,9:].reshape(*shape,8,4,2).mean(axis=-1)
        return np.concatenate([fee_stop,second],axis=-1)
    z = children(pred)
    pooled = z.reshape(*shape,4,2,5).mean(axis=-2)
    z = np.where(same.repeat(2,axis=-1)[...,None],pooled.repeat(2,axis=-2),z)
    for m in range(4):
        # Both second signs repeat proposal 2. Repaying after proposal 2 is dominated.
        z[...,2*m+1,m+1] = np.inf
        z[...,2*m,m+1] = np.where(same[...,m],np.inf,z[...,2*m,m+1])
    last = z.argmin(axis=-1)
    y = np.take_along_axis(z,last[...,None],axis=-1)[...,0]
    first = np.concatenate([pred[...,:1],y.reshape(*shape,4,2).mean(axis=-1)],axis=-1).argmin(-1)
    pay = np.take_along_axis(children(true),last[...,None],axis=-1)[...,0]
    final = np.concatenate([true[...,:1],pay.reshape(*shape,4,2).mean(axis=-1)],axis=-1)
    return np.take_along_axis(final,first[...,None],axis=-1)[...,0]


def batch(train,test,distance,scores,same,confidence):
    n = len(train)
    idx = np.arange(n)[:,None]
    q = np.stack([scores[:,:,m,SLOTS[:,m]] for m in range(4)],axis=-1)
    g = q.sum(-1)/8+q.min(-1)/2
    loss = C-g
    z = np.exp(loss)
    actual = z[idx,test]
    donors = z[idx,train]
    v = np.mean(donors,axis=1)
    fixed = (v@ACTIONS.T).argmin(1)
    fixed73 = v.argmin(1)
    match = same[idx,test]
    def take(x,p):
        return np.take_along_axis(x,np.broadcast_to(p,x.shape[:2])[...,None],axis=-1)[...,0]
    st = dict(copy=actual[...,0],fixed=(actual*ACTIONS[fixed,None,:]).sum(-1),
              informed=feedback(actual,actual,match))
    ex = dict(copy=actual[...,0],fixed=take(actual,fixed73[:,None]),informed=actual.min(-1))
    delta = loss[idx,train]-loss[idx,train,:1]
    dis = distance[test[:,:,None],train[:,None,:]]
    conf = confidence[idx,test][:,:,None]-confidence[idx,train][:,None,:]
    local = np.exp(-dis-64*conf**2)
    local /= local.sum(axis=-1,keepdims=True)
    for tag,weight,signal in (("uniform",np.full_like(local,1/8),np.exp(delta)),
                              ("local",local,np.exp(delta)),("neutral",local,delta)):
        pred = weight@signal
        st[tag] = feedback(pred,actual,match)
        ex[tag] = take(actual,pred.argmin(-1))
    for d in (st,ex):
        check(all(np.all(d["informed"]<=a+1e-14) for a in d.values()), "oracle")
    return st,ex


def report(data):
    z = {k:np.concatenate([x[k] for x in data]) for k in data[0]}
    ce = {k:-np.log(a.mean(1)) for k,a in z.items()}
    def contrast(x,y):
        d = ce[x]-ce[y]
        return dict(mean=float(d.mean()),original=float(d[-1]),minimum=float(d.min()),maximum=float(d.max()),
                    quantiles=np.quantile(d,[.05,.25,.5,.75,.95]).tolist(),wins=int((d>1e-12).sum()),
                    ties=int((abs(d)<=1e-12).sum()),losses=int((d< -1e-12).sum()))
    return dict(mean_fold={k:float(a.mean()) for k,a in ce.items()},
                mixture={k:-float(np.log(a.mean())) for k,a in z.items()},
                original={k:float(a[-1]) for k,a in ce.items()},
                contrasts={x+"_minus_"+y:contrast(x,y) for x,y in (("local","fixed"),
                 ("local","uniform"),("local","neutral"),("informed","fixed"),("uniform","fixed"))})


def compute(bank,media):
    start = time.monotonic()
    tr,te,d,q,s,c = dataset(bank,media)
    fitted = time.monotonic()
    stochastic,expanded = [],[]
    for a in range(0,N,256):
        ix = slice(a,a+256)
        x,y = batch(tr[ix],te[ix],d,q[ix],s[ix],c[ix])
        stochastic.append(x)
        expanded.append(y)
    st,ex = report(stochastic),report(expanded)
    for k,want in [("fixed",.6617556296096053),("copy",.609515751083506),
                   ("informed",.6716690804894184)]:
        check(abs(st["original"][k]-want)<1e-13,"original archive replay")
    return dict(folds=N,people=16,train_size=8,evaluations=N*8,proposal_rows=N*16,
                possible_terminals=N*16*73,scalar_text_checks=16*7,original_byte_checks=16*2,
                numpy=np.__version__,reconstruction_s=fitted-start,wall_s=time.monotonic()-start,
                stochastic=st,expanded=ex)


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for name in ("bank","media","result"):
        ap.add_argument(name,type=Path)
    a = ap.parse_args()
    answer = compute(a.bank,a.media)
    with a.result.open("x") as f:
        print(json.dumps(answer,sort_keys=True,allow_nan=False,indent=2),file=f)
