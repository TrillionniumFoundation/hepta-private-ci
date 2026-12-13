"""Prequential context-dependent routing with a fixed outer update and independent series ledgers."""
from timeseries import *
from assess import read_bank
from judge import history, final_models, simulate, decisions, rollups, t

ETA = (2.,8.,32.)
STRATEGIES = ("global","local","family","prior","gate")
K = len(ETA)*len(STRATEGIES)
EXPERTS = [f"fixed_{j}" for j in ACTIONS] + ["raw","shrink","tree","v8"] + [f"program_{i}" for i in range(256)]
PRIOR = np.r_[np.full(6,1/18),np.full(4,1/12),np.full(256,1/768)]
PANELS = ("all","window4","window5","window6")
DELTA = .001


def observed(rows):
    x,y = [np.array([[int(r[p+str(j)])/int(r["n_"+s])for j in ACTIONS] for r in rows])
           for p,s in [("g","gate"),("a","audit")]]
    return x,y,np.array([int(r["n_gate"])for r in rows])


def context(x,n):
    trees = x[:,2:5]
    svc = x[:,[0,1,5]]
    return np.column_stack([(x.mean(1)-.75)*4, x.std(1)*10, np.log(n/80),
                            (trees.mean(1)-svc.mean(1))*10, (trees.max(1)-svc.max(1))*10])


def historic():
    # Only the 364 older projects. Each half uses a model trained on earlier halves.
    hx,hy,hn,init,batch = history(False)
    R = read_bank()
    vals = []
    for t in range(20):
        a = 4*(init+t*batch)
        sl = slice(a,a+4*batch)
        base = decisions((hx[:a],hy[:a],hn[:a]),(hx[sl],hn[sl]))
        y = hy[sl]
        pay = np.column_stack([y]+[y[np.arange(len(y)),base[k]] for k in EXPERTS[6:10]])
        vals.append(np.column_stack([pay.reshape(-1,4,10).mean(1),R[t].T]))
    c = context(hx[4*init:],hn[4*init:]).reshape(-1,4,5).mean(1)
    return c,np.vstack(vals)


def base_actions(gate,n):
    # Called before exposing any episode audit counts to the router.
    hx,hy,hn,*_ = history(False)
    direct = decisions((hx,hy,hn),(gate,n))
    _,ids = next(final_models(gate,n,[10],False))
    selected = simulate(read_bank())["self"][-1]["worker"]
    fixed = np.broadcast_to(np.arange(6),(len(gate),6))
    all_ids = np.column_stack([fixed,*[direct[k] for k in EXPERTS[6:10]],ids.T])
    assert all_ids.shape[1] == len(EXPERTS)
    return all_ids, ids[selected].T


def normalize(v):
    top = v-v.max(axis=-1,keepdims=True)
    e = np.exp(top)
    return e/e.sum(axis=-1,keepdims=True)


class Router:
    def __init__(self,initial,old):
        self.active = np.flatnonzero(initial > 0)
        self.start = np.log(initial[self.active]/initial.sum())
        self.old = old
        self.mem = []
        self.decisions = []
        self.rewards = []
        self.pending = None

    def propose(self,x,n,arms):
        # This signature cannot read any current or future audit labels.
        assert self.pending is None
        c = context(x[None],np.array([n]))[0]
        family = int(np.argmax(x) in [2,3,4])
        if self.mem:
            weights = [np.ones(len(self.mem)),
                       np.exp([-.5*np.sum((c-d)**2) for d,b in self.mem]),
                       np.array([family==b for d,b in self.mem],dtype=float)]
            pay = np.stack(self.rewards)
            pay = pay-pay.mean(1,keepdims=True)
            gain = [u@pay for u in weights]
        else:
            gain = [np.zeros(len(self.active))]*3
        # Fixed historical nearest neighbors; the historical bank is never revised using this panel.
        old_c,old_pay = self.old
        near = np.argsort(((old_c-c)**2).sum(1),kind="stable")[:24]
        past = old_pay[near][:,self.active].mean(0)
        now = x[arms[self.active]]
        gain += [gain[1]+3*(past-past.mean()),gain[1]+now-now.mean()]
        logits = np.stack([rate*g+self.start for g in gain for rate in ETA])
        policy = normalize(logits)
        meta = normalize(8.*np.sum(self.decisions,axis=0)) if self.decisions else np.full(K,1./K)
        vote = policy @ np.eye(6)[arms[self.active]]
        self.pending = (c,family,arms[self.active].copy(),vote)
        return {"learned":meta@vote,"frozen":vote.mean(0),
                **{name:vote[3*j+1] for j,name in enumerate(STRATEGIES)}}

    def settle(self,y):
        assert self.pending is not None
        c,family,arms,vote = self.pending
        self.mem.append((c,family))
        self.decisions.append(vote@y)
        self.rewards.append(y[arms])
        self.pending = None


def evaluate(gate,n,arms,selected,y,old):
    routes = {"full":PRIOR, "direct":PRIOR*(np.arange(len(PRIOR))<10),
              "programs":PRIOR*(np.arange(len(PRIOR))>=10)}
    agents = {name:Router(prior,old)for name,prior in routes.items()}
    values = []
    for j in range(WINDOWS):
        votes = {m:r.propose(gate[j],n[j],arms[j])for m,r in agents.items()}
        actions = dict(votes["full"])
        actions["direct_only"] = votes["direct"]["learned"]
        actions["programs_only"] = votes["programs"]["learned"]
        actions.update({key:np.eye(6)[arms[j,i]] for i,key in enumerate(EXPERTS[:10])})
        actions["old_best"] = np.eye(6)[arms[j,old[1].mean(0).argmax()]]
        actions["v10"] = np.eye(6)[selected[j]].mean(0)
        actions["mode"] = np.eye(6)[actions["learned"].argmax()]
        assert all(abs(v.sum()-1.) < 1e-10 and v.min()>=0. for v in actions.values())
        values.append(actions)
        for r in agents.values():
            r.settle(y[j])
    # Analytic regret certificate for the stationary, eta=8 lower-level learner.
    a = agents["full"]
    assert len(a.rewards)==WINDOWS
    meta = np.vstack(a.decisions)
    r = np.vstack(a.rewards)
    actual = sum(z["learned"]@u for z,u in zip(values,y))
    global_total = sum(z["global"]@u for z,u in zip(values,y))
    best = r.sum(0).argmax()
    oracle = r.sum(0)[best]
    width = (np.ptp(meta,axis=1)**2).sum()
    inside = (np.ptp(r,axis=1)**2).sum()
    b1 = np.log(K)/8.+width
    b2 = -np.log(PRIOR[best])/8.+inside
    assert global_total-actual <= b1+1e-12 and oracle-global_total<=b2+1e-12
    return values,[EXPERTS[best],actual,global_total,oracle,oracle-actual,b1+b2]


def infer(idx,results):
    methods = list(results)
    c = rollups(idx)
    out = []
    details = []
    m = (len(methods)-1)*len(PANELS)
    for tag,k in zip(PANELS,[None,3,4,5]):
        val = {method: c@(z.mean(1) if k is None else z[:,k]) for method,z in results.items()}
        for method,s in val.items():
            details.append([tag,method,s.mean()])
            if method == "learned":
                continue
            d = val["learned"]-s
            mean,se = d.mean(),d.std(ddof=1)/np.sqrt(len(d))
            p = t.sf((mean-DELTA)/se,len(d)-1) if se>1e-15 else float(mean<=DELTA)
            low = mean-t.ppf(1-.05/m,len(d)-1)*se
            out.append([tag,method,len(d),mean,se,low,p,None])
    prior = 0.
    for j,s in enumerate(sorted(out,key=lambda z:z[6])):
        prior = max(prior,min(1.,(m-j)*s[6]))
        s[7] = prior
    save(ROUTE/"tests.csv","sample vs clusters delta se lower p holm".split(),out)
    save(ROUTE/"means.csv","sample method macro".split(),details)


def run():
    idx = read(ROUTE/"index.csv")
    records = read(ROUTE/"episodes.csv.gz")
    x,y,n = observed(records)
    old = historic()
    arms,selected = base_actions(x,n)
    votes,ledger = [],[]
    for i,meta in enumerate(idx):
        sl = slice(WINDOWS*i,WINDOWS*(i+1))
        assert all(v["project"]==meta["project"] for v in records[sl])
        values,reg = evaluate(x[sl],n[sl],arms[sl],selected[sl],y[sl],old)
        ledger.append([meta["project"],*reg])
        votes.extend(values)
    scores = {}
    rows = []
    for name in votes[0]:
        z = np.stack([v[name]for v in votes])
        reward = (z*y).sum(1)
        scores[name] = reward.reshape(-1,WINDOWS)
        for j,item in enumerate(records):
            rows.append([item["project"],j%WINDOWS+1,name,*z[j],reward[j]])
    infer(idx,scores)
    save(ROUTE/"regret.csv","project best actual global oracle regret bound".split(),ledger)
    save(ROUTE/"policy.csv.gz",["project","window","method",*ACTIONS,"accuracy"],rows)
    save(ROUTE/"expert.csv.gz",[*EXPERTS,*[f"path{i}" for i in range(selected.shape[1])]],np.column_stack([arms,selected]))
    save(ROUTE/"past.csv.gz",[f"ctx{i}" for i in range(5)]+EXPERTS,np.column_stack(old))


if __name__=="__main__":
    run()
