"""Use only first-book train and validation chapters to freeze the readout."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np
import torch
from torch.nn import functional as F

from memory_count import Table,ALPHAS,MIX,fused,score,check

PLAN = "46aa34bcf00df1ae6caa8865e690bd240e61769b"
SOURCE = "545b2234906ebfb2ba8ebf2c8fa475076a459fdcb10e676642f8e9b71300a531"
SEAL = "5f7c0ff695b3f9bde93a2adbabae0314c9266dd06ee4b439ce37335b19c975b0"
HERE = Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path,obj):
    with path.open("x") as f:
        print(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False),file=f)


def sources(root):
    repo = root/"science_repo"
    folder = repo/"research/ndu_portfolio_continuation_20261229/useful_memory"
    sys.path.insert(0,str(folder))
    import run
    check(Path(run.__file__).resolve()==folder/"run.py","runner")
    freeze,h = run.verify_freeze(repo)
    check(h==SOURCE,"original")
    training = root/"private_results/TRAINING_SEAL.json"
    check(digest(training)==SEAL,"seal")
    past = json.loads(training.read_bytes())
    check(not past["confirmation_read"] and past["source_freeze_sha256"]==h and
          [(x["seed"],x["arm"]) for x in past["training"]]==
          [(s,m) for s in run.SEEDS for m in run.ARMS],"sealed entries")
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    paths = json.loads((root/"PREPARATION.json").read_bytes())
    chapters,_ = run.load_book(paths["training_source"]["path"],freeze["training_source_sha256"])
    check(run.SPLITS["train"]==tuple(range(1,9)) and run.SPLITS["validation"]==(9,10),"splits")
    bigram = run.fit_bigram(chapters)
    start = clock()
    bank = Table([chapters[i].astype(np.uint8).tobytes() for i in range(1,9)],bigram)
    elapsed = clock()-start
    return run,run.hcsn_types(repo),past["training"],bank,chapters,elapsed


def restore(root,source,classes,r):
    checkpoint = root/"private_results"/r["checkpoint"]
    check(digest(checkpoint)==r["checkpoint_sha256"] and r["selected_trained"],"train")
    state = torch.load(checkpoint,weights_only=True,map_location="cpu")
    model = source.restore(classes,r["metadata"],state)
    model.eval()
    model.requires_grad_(False)
    return model


def chunks(chapters,ids):
    from corpus import evaluation_batches
    batches = list(evaluation_batches(chapters,ids,8,256))
    check(sum(len(chapters[i])-1 for i in ids)==sum(a.size for a,b in batches),"coverage")
    return batches


def cache_scores(bank,batches,alpha):
    rows = []
    for a,b in batches:
        check(np.array_equal(a[:,1:],b[:,:-1]),"shift")
        for r in np.column_stack((a,b[:,-1])):
            rows.append(bank.block(r.astype(np.uint8).tobytes(),alpha))
    return np.concatenate(rows,axis=0)


def losses(logits,y):
    return F.cross_entropy(logits.reshape(-1,256),y.reshape(-1),
                           reduction="none").reshape_as(y)


@torch.no_grad()
def neural(model,batches):
    v,tot = [],0.
    for a,b in batches:
        logits = model(torch.from_numpy(a))["logits"]
        x = losses(logits,torch.from_numpy(b))
        tot += float(x.sum())
        v.append(x.flatten().double().numpy())
    all_losses = np.concatenate(v)
    prob = np.exp(-all_losses)
    return prob,tot/len(prob)


def run(root,out):
    source,classes,weights,bank,chapters,fit_ns = sources(root)
    rows = []
    batches = chunks(chapters,(9,10))
    val = []
    for alpha in ALPHAS:
        p = cache_scores(bank,batches,alpha)[:,1]
        val.append(score(p))
        if len(val)==1 or val[-1]<min(val[:-1]):
            best = alpha
            q = p
    for r in weights:
        model = restore(root,source,classes,r)
        g,_ = neural(model,batches)
        grid = [score(fused(q,g,b)) for b in MIX]
        rows.append(dict(key=r["arm"],seed=r["seed"],check=r["checkpoint_sha256"],
                         grid=grid,beta=MIX[int(np.argmin(grid))]))
        print(r["seed"],r["arm"],rows[-1]["beta"],flush=True)
    save(out,dict(plan=PLAN,seal=SEAL,source=SOURCE,targets=len(q),alpha=best,validation=val,
         keys=len(bank.global_table),training_ns=fit_ns,rows=rows,alphas=ALPHAS,mix=MIX,
         scripts={k:digest(HERE/k) for k in ("memory_fit.py","memory_count.py")},
         production=False,settlement=False))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
