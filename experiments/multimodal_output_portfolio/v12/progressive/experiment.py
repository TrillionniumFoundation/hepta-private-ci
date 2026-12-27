"""Integrate all machine states. Only input-dependent preferences enter solve()."""
import json
import sys
from pathlib import Path
import numpy as np
import torch
from plan import PROB, MODES, TIERS, IDX, EMPTY, Decoder, open_plans, lattice, solve

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent/"structure"), str(ROOT.parent/"joint")]
from model import losses
from serve import Portfolio, train


def qualities(tiers, targets):
    # Each head has three possible prefix arrays, each with 64 proposed codes.
    loss = np.stack([losses([t[j] for t in tiers], targets) for j in range(3)])
    chosen = np.stack([loss[np.array(TIERS)[:,m], :, m, :] for m in MODES], axis=0)
    q = np.exp(-chosen)
    avg = q.mean(0)
    u = .55*avg+.45*q.prod(0)
    return u, avg, chosen.argmin(-1)


def delta(x, y, seed=123456):
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(20):
        ix = rng.integers(len(x),size=(200,len(x)))
        vals.extend(-.5*np.log(x[ix].mean(1)/y[ix].mean(1)))
    return [float(-.5*np.log(x.mean()/y.mean())),*np.quantile(vals,[.025,.975]).tolist()]


def measure(prior, truth, tables, templates, service, decoder=None, reference=None):
    code = prior.argmax(1)
    decoder = Decoder(tables) if decoder is None else decoder
    tiers = list(decoder.tiers())
    # Planning and scoring have physically separate targets.
    learned = [Decoder.finish(m,t) for m,t in enumerate(tables)]
    u, add, _ = qualities(tiers, learned if reference is None else reference)
    actual, _, decoded = qualities(tiers, templates)
    def predict(value):
        return np.einsum("kis,is->ik",np.exp(-2*value)[:,code,:],prior)
    joint = predict(u)
    score = np.exp(-2*actual[:,code,truth].T)
    hit = (decoded[:,:,code] == truth[None,None,:]).all(0).T
    outcome = np.stack([score,hit,np.zeros_like(score)],axis=-1)
    counts, retry, equal = open_plans(service)
    graph = lattice(service)
    strategy = {}
    strategy["draft"] = outcome[:,0]
    strategy["equal"] = np.einsum("j,ijk->ik", equal, outcome)
    strategy["equal"][:,2] = 4
    predictions = {}
    for label, plans in [("counts",counts),("retry",retry)]:
        v = joint @ plans.T
        idx = v.argmin(1)
        predictions[label] = v.min(1)
        strategy[label] = np.einsum("ij,ijk->ik",plans[idx],outcome)
        # We reserve the four slots for both plans. Actual occupied slots can be lower.
        strategy[label][:,2] = 4
    for name, value in [("greedy",joint), ("additive",predict(add)), ("feedback",joint)]:
        best, strategy[name], chosen = solve(graph,value,outcome,greedy=name=="greedy",capture=128 if name=="feedback" else 0)
    gap = {k:float(np.min(p-best)) for k,p in predictions.items()}
    if min(gap.values()) < -1e-10:
        raise ArithmeticError("finite plan dominates feedback")
    # Execute 128 requests through independent callables. An execution knows neither the
    # service regime nor the unpurchased outcomes nor the scoring templates.
    rng = np.random.default_rng(47492711)
    transactions = 0
    for i in range(min(len(code),128)):
        prob = service[rng.integers(2)]
        seen = []
        def dispatch(m):
            seen.append(m)
            return rng.random()<prob[m]
        arrays,x,f = decoder.run(code[i],lambda x,f:int(chosen[x,f][i]),dispatch)
        assert len(seen)==sum(x)+sum(f)<=4
        transactions += len(seen)
        for m in MODES:
            np.testing.assert_allclose(arrays[m], tiers[m][x[m],code[i]],rtol=1.e-11,atol=1.e-12)
        loss = losses([a[None] for a in arrays],templates)[0,:,truth[i]]
        q = np.exp(-loss)
        np.testing.assert_allclose(np.exp(-2*(.55*q.mean()+.45*q.prod())),score[i,IDX[x]],atol=1e-12)
    summary = {k:dict(ce=float(-.5*np.log(v[:,0].mean())), joint_accuracy=float(v[:,1].mean()),
                      mean_debits=float(v[:,2].mean())) for k,v in strategy.items()}
    comparison = {k:delta(strategy["feedback"][:,0],v[:,0]) for k,v in strategy.items() if k!="feedback"}
    return dict(n=len(code), states=len(graph), schedules=len(counts), queues=len(retry),
                predicted_feedback_ce=float(-.5*np.log(best.mean())), min_model_advantage=gap,
                first=np.bincount(chosen[EMPTY,EMPTY].astype(int)+1,minlength=5).tolist(),
                checked=min(len(code),128), checked_calls=transactions, methods=summary, feedback_minus=comparison)


@torch.no_grad()
def experiment():
    torch.set_num_threads(1)
    model = Portfolio(ROOT.parent/"joint/checkpoint.json")
    raw = [t.double().numpy() for t in model.tables]
    templates = [x.double().numpy() for x in train.dictionary("cpu")[1]]
    report = dict(checkpoint=train.checksum(model.net.state_dict().values()), service=PROB.tolist(), results={})
    for i,k in enumerate(("seen","heldout")):
        x, y = train.dataset(2048,47492410+i,bool(i),"cpu")
        p = model.net(x, model.tables).double().softmax(1).numpy()
        truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
        for mode, law in [("stochastic", PROB),("perfect",np.ones_like(PROB))]:
            r = measure(p,truth,raw,templates,law)
            print(k,mode,r["methods"]["feedback"],file=sys.stderr,flush=True)
            report["results"][k+"_"+mode] = r
    return report


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2, allow_nan=False))
