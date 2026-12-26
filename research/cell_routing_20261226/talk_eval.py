"""Read the locked public ToolTalk material as static JSON, without tools or service credentials."""
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import csr_matrix

from dialogue_data import VOCAB,lexical,read,tokens
from dialogue_eval import rates,trials
from lexical_eval import frozen
from lexical_fit import predict
from moment import evaluate
from moment_eval import recover
from prefix import HERE,require

MANIFEST = "6ff89e35c57eff19273faf03488c1693f68b432b23f38ed688510f9a845f095b"
SEED = 52830
PAIRS = (("raw_spectral_square_joint","raw_random_square_joint"),
         ("raw_spectral_square_joint","bp"),("scaled_spectral_relu_joint","scaled_random_relu_joint"),
         ("scaled_spectral_relu_joint","bp"),("scaled_spectral_relu_joint","logistic512"),
         ("bp","logistic512"))


def steps(turns,join):
    previous = ""
    users = []
    for t in turns:
        role = t["role"]
        if role=="user":
            require(type(t["text"]) is str,"user")
            users.append(t["text"])
            continue
        require(role=="assistant" and users,"nonempty history")
        current = " ".join(users) if join else users[-1]
        columns = lexical(tokens(current),tokens(previous))
        # The response label and text are read after projection, in this order.
        apis = t.get("apis",[])
        require(type(apis) is list and all(isinstance(row,dict) for row in apis),"API list")
        yield columns,int(bool(apis))
        require(type(t["text"]) is str,"assistant")
        previous = t["text"]
        users = []


def panel(root,join):
    b = (HERE/"talk_sources.json").read_bytes()
    require(sha256(b).hexdigest()==MANIFEST,"ToolTalk file manifest")
    files = json.loads(b)["objects"]
    indices,ptr,truth,groups,easy = [],[0],[],[],[]
    require(len(files)==len(set(f[0] for f in files))==78,"file count")
    for j,spec in enumerate(files):
        d = read(root,spec)
        before = len(truth)
        for row,label in steps(d["conversation"],join):
            indices.extend(row)
            ptr.append(len(indices))
            truth.append(label)
            groups.append(j)
            easy.append(spec[0].startswith("data/easy/"))
        require(len(truth)>before,"no assistant position")
    x = csr_matrix((np.ones(len(indices)),np.array(indices),np.array(ptr)),shape=(len(truth),VOCAB+1))
    y,g,k = np.array(truth),np.array(groups),np.array(easy)
    require(len(y)==230 and k.sum()==53 and y[k].sum()==28 and y[~k].sum()==136,"profile")
    return x,y,g,k


def sign(a,b):
    won = int((a&~b).sum())
    lost = int((~a&b).sum())
    n = won+lost
    count = min(2**n,2*sum(comb(n,i) for i in range(min(won,lost)+1)))
    return dict(won=won,lost=lost,ties=len(a)-n,numer=count,denom=2**n,p=count/2**n)


def comparisons(y,g,pred):
    n = int(max(g))+1
    def by_episode(z):
        return np.bincount(g,weights=z,minlength=n)
    counts = [by_episode(y),by_episode(1-y)]
    pairs = []
    for a,b in PAIRS:
        d = pred[a].astype(int)-pred[b].astype(int)
        counts.extend((by_episode(d*y),by_episode(-d*(1-y))))
        pairs.append(dict(left=a,right=b,delta=rates(y,pred[a])["balanced"]-rates(y,pred[b])["balanced"],
                          episodes=sign(by_episode(pred[a]!=y)==0,by_episode(pred[b]!=y)==0)))
    matrix = np.stack(counts,axis=1)
    rng = np.random.default_rng(SEED)
    groups = rng.integers(n,size=(10000,n))
    summed = np.stack([np.bincount(d,minlength=n) for d in groups])@matrix
    valid = (summed[:,:2]>0).all(1)
    stats = summed[valid]
    require(len(stats)>0,"valid resamples")
    ba = .5*(stats[:,2::2]/stats[:,0:1]+stats[:,3::2]/stats[:,1:2])
    q = np.quantile(ba,[.025,.975],axis=0)
    for i,record in enumerate(pairs):
        record.update(lower=float(q[0,i]),upper=float(q[1,i]))
    return dict(pairs=pairs,invalid=int((~valid).sum()),draws=len(valid),seed=SEED)


def score(z,y,g):
    _,ids = np.unique(g,return_inverse=True)
    m = trials(y,z,ids.ravel())
    a = rates(y,z)
    return [a["false_call"],a["miss"],a["balanced"],m["perfect"]]


def infer(x,lex,models):
    meta,p = lex
    pred = {}
    for name,info in meta.items():
        pred[name] = predict(name,x,p[name,"picked"])>=info["chosen"]["threshold"]/100
    for name,(params,activation,threshold) in models.items():
        values = evaluate(x,params,activation)
        require(np.isfinite(values).all(),"finite")
        pred[name] = values>=threshold/100
    require(len(pred)==23,"frozen programs")
    return pred


def report(work,root):
    lex,models = frozen(work),recover(work)
    x,y,g,easy = panel(root,False)
    alt,ay,ag,ae = panel(root,True)
    require(all(np.array_equal(p,q) for p,q in ((y,ay),(g,ag),(easy,ae))),"same labels")
    diff = int(((x!=alt).getnnz(1)>0).sum())
    require(diff==1,"one alternate context")
    pred = infer(x,lex,models)
    alt_pred = infer(alt,lex,models)
    groups = {}
    for split,take in (("all",np.ones(len(y),bool)),("easy",easy),("hard",~easy)):
        groups[split] = dict(positions=int(take.sum()),calls=int(y[take].sum()),
                             dialogues=len(np.unique(g[take])),
                             methods={k:score(z[take],y[take],g[take]) for k,z in pred.items()})
    locks = ("TALK_PLAN.md","TALK_SCHEMA.md","talk_eval.py","talk_sources.json",
             "lexical_eval.py","moment_eval.py","moment.py","dialogue_data.py","dialogue_eval.py")
    return dict(locks={p:sha256((HERE/p).read_bytes()).hexdigest() for p in locks},
                order=["false_call","miss","balanced","perfect"],groups=groups,
                paired=comparisons(y,g,pred),changed_contexts=diff,
                changed_predictions=[k for k in sorted(pred) if not np.array_equal(pred[k],alt_pred[k])])


if __name__=="__main__":
    print(json.dumps(report(*(Path(p) for p in sys.argv[1:])),sort_keys=True,indent=2))
