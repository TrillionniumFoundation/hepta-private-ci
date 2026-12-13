"""Learning how to accept edits from all historical counterfactuals in the same budget."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from experiment import *
from sklearn.ensemble import ExtraTreesRegressor

MODES = ["self", "frozen", "external", "random", "cold"]
SWAPS = ["swap_top", "swap_judge", "swap_both", "swap_external"]
RSEED = 110272
ACTIONS_PER = 13
NR_TREES = 24


def history(pilot=False):
    _, x, y, n = load()
    if pilot:
        return x,y,n,29,9
    _, a,b,u = load(False)
    return np.vstack([x,a]),np.vstack([y,b]),np.r_[n,u],44,16


def predict_bank(X, Y, age, query, seed, both):
    """The controller controls a nonlinear worker family as well as linear readout variants."""
    w = rule.readout(X, Y, age)
    raw = rule.predict(query, w)
    ids = raw.argmax(-1)
    if not both:
        return ids
    x = X.reshape(-1, X.shape[-1])
    test = query.reshape(-1, query.shape[-1])
    for d in range(4):
        weight = np.repeat(rule.DECAY[d]**age, 6)
        valid = weight > 0.
        for j in range(4):
            y = rule.transform(Y[None],np.array([j]))[0].ravel()
            for m,leaf in [(2,12),(3,32)]:
                model = ExtraTreesRegressor(n_estimators=NR_TREES, min_samples_leaf=leaf,
                    max_features=.6, random_state=seed, n_jobs=1)
                model.fit(x[valid], y[valid], sample_weight=weight[valid])
                z = model.predict(test).reshape(len(query),6)
                for k,u in enumerate((0.,.2,.4,.6)):
                    code = 64*m+16*d+4*j+k
                    ids[code] = ((1-u)*z + u*query[:,:,0]).round(11).argmax(-1)
    return ids


def bank(pilot, both=True):
    gate,y,n,init,batch = history(pilot)
    X = rule.features(gate,n)
    Y = rule.center(y)/.04
    ages = np.repeat(np.r_[np.zeros(init,dtype=int), np.repeat(np.arange(1,21),batch)],4)
    rewards = []
    for k in range(20):
        a = (init+k*batch)*4
        sl = slice(a,a+4*batch)
        ids = predict_bank(X[:a],Y[:a],k-ages[:a],X[sl],RSEED+k,both)
        rewards.append(effects(y[sl],ids))
    return np.stack(rewards)


def final_models(gate,n,gens,pilot,both=True):
    x,y,hn,init,batch = history(pilot)
    X,Y = rule.features(x,hn),rule.center(y)/.04
    age = np.repeat(np.r_[np.zeros(init,dtype=int), np.repeat(np.arange(1,21),batch)],4)
    test = rule.features(gate,n)
    for g in gens:
        end = 4*(init+2*g*batch)
        yield g,predict_bank(X[:end],Y[:end],2*g-age[:end],test,RSEED+2*g,both)


def process(R, mode, g, state, tickets):
    """
    Each path has one independent parent. Every candidate judge sees the same 13
    workers and first 16 projects. No input for second-stage rewards until nomination.
    """
    worker, author, past, credit = state
    ta,tw = tickets
    external = mode in ("external","swap_external")
    top = "self"
    if mode in ("swap_top","swap_both","frozen","direct"):
        top = "frozen"
    elif external:
        top = "external"
    elif mode == "random":
        top = "uniform"
    if mode == "cold":
        credit,past = [],[]
    scores = rule.model_scores(credit,author,top)
    menu = rule.shortlist(author,ta)
    merit = np.take_along_axis(scores,menu[:,1:],1)
    order = np.argsort(-merit.round(11),axis=1,kind="stable")[:,:3]
    writers = np.column_stack([author,np.take_along_axis(menu[:,1:],order,1)])
    judges = writers.copy()
    if mode in ("frozen","swap_judge","swap_both"):
        judges[:,0] = rule.ROOT
    elif external:
        judges[:,0] = rule.UCB
    worker_ids = rule.shortlist(worker,tw)[:,:ACTIONS_PER]
    first = R[2*g][worker_ids]
    # Descriptors visible at the first-stage boundary.
    rel = rule.center(first,axis=1)
    A = np.stack([rel.mean(2)/.004,rel.std(2)/.02,(rel>0.).mean(2),
                  rel.min(2)/.04,rel.max(2)/.04],axis=2)
    design = np.concatenate([A,rule.PHI[worker_ids]],axis=2)
    proposal = predict_choices(design,past,judges)
    ix = np.arange(N)
    finalists = worker_ids[ix[:,None],proposal]
    # Only now may the second half be scored.
    second = R[2*g+1][worker_ids].mean(2).round(12)
    stamp = second[ix[:,None],proposal]
    winner = stamp.argmax(1)
    candidate = finalists[ix,winner]
    new_w = np.where(stamp[ix,winner]>second[:,0],candidate,worker)
    new_a = writers[ix,winner]
    if mode == "direct":
        ix_pool = (first.mean(2)+second).round(12).argmax(1)
        new_w = worker_ids[ix,ix_pool]
        new_a = author
    # The outer controller learns from eventual consequences. The admission judge
    # also learns counterfactuals for every menu item, not just its own nominee.
    updated = (new_w,new_a,
        past+[(design,rule.center(second)/.004)],
        credit+[(rule.PHI[writers],rule.center(stamp)/.004)])
    # Cheap direct controls on this same worker menu.
    local = worker_ids[ix,second.argmax(1)]
    pooled = worker_ids[ix,(first.mean(2)+second).round(12).argmax(1)]
    data = {"w":worker, "a":author,"writers":writers,"menu":worker_ids,
            "offers":finalists,"worker":new_w,"author":new_a,
            "last":local,"pooled":pooled}
    return updated,data


def predict_choices(design,past,judges):
    # A's four genes specify the admission learner, not a fixed threshold.
    if not past:
        return np.repeat(design[:,:,0].round(11).argmax(1)[:,None],judges.shape[1],1)
    m = judges.shape[1]
    X = np.repeat(np.stack([x for x,y in past],1),m,axis=0)
    y = np.repeat(np.stack([y for x,y in past],1),m,axis=0)
    p0 = np.tile(np.eye(X.shape[-1])[0],(len(X),1))
    params = rule.solve(X,y,np.arange(len(past)-1,-1,-1),judges.ravel(),p0)
    z = design @ params.reshape(len(judges),m,-1).transpose(0,2,1)
    return z.round(11).argmax(1)


def simulate(R, include_direct=False):
    modes = MODES+(["direct"] if include_direct else [])
    logs = {k:[]for k in modes+SWAPS}
    draws = np.random.default_rng(RSEED).random((G,2,N,256))
    for mode in modes:
        state = (np.full(N,rule.ROOT),np.full(N,rule.ROOT),[],[])
        for g in range(G):
            if mode == "self":
                for alt in SWAPS:
                    logs[alt].append(process(R,alt,g,state,draws[g])[1])
            state,item = process(R,mode,g,state,draws[g])
            logs[mode].append(item)
    return logs


def assess(logs,R,gen,ids):
    k = gen-1
    q = {m:v[k]["worker"] for m,v in logs.items()}
    for name,field in [("same_worker","w"),("last","last"),("pooled","pooled")]:
        q[name] = logs["self"][k][field]
    q["root"] = np.array([rule.ROOT])
    q["best"] = np.array([R[:gen*2].mean((0,2)).round(12).argmax()])
    return {m:ids[j]for m,j in q.items()}


def run_pilot(both):
    R = bank(True,both)
    logs = simulate(R)
    meta,x,y,n = load(False)
    c = rollups(meta)
    _,ids = next(final_models(x,n,[G],True,both))
    choices = assess(logs,R,G,ids)
    results = []
    for name,a in choices.items():
        val = (c@effects(y,a).mean(0)).mean()
        bias = (c@(a!=choices["self"]).reshape(N,-1,4).mean((0,2))).mean()
        results.append(["mixed" if both else "linear",name,val,bias])
        print(*results[-1],flush=True)
    return results


if __name__ == "__main__":
    save(HERE/"pilot.csv","bank method accuracy disagreement".split(),run_pilot(False)+run_pilot(True))
