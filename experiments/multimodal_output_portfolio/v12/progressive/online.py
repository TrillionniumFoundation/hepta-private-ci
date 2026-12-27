"""Forward generator with a bounded approximation and native HIA decisions."""
import sys
import json
import numpy as np
from pathlib import Path
from prefix import ROOT, torch, Portfolio, train, Prefix, MARGIN, qualities
from plan import EMPTY, CAP, MODES, TIERS, IDX, PROB, lattice
from model import train as spectral, losses

sys.path.insert(0, str(ROOT.parent/"runtime"))
from native import build
from guard import checked

S = 2**32
MIN_MOMENT = np.exp(-2.)
TOL = 1e-4
ROOT_NODE = (EMPTY, EMPTY)


def encode(candidates):
    """Upper bound on stop value; lower bounds on continuation values."""
    q = -.5*np.log(candidates)
    fixed = np.floor(q*S).astype(np.int64)
    fixed[0] = np.ceil(q[0]*S).astype(np.int64)
    return fixed


def backup(graph, terminal):
    # Columns are independent requests. Use HIA tie rules, and evaluate each
    # rounded decision in unrounded units before using it at its parent.
    rows = {}
    exact, chosen = {}, {}
    for node, edges in graph.items():
        stop = terminal[IDX[node[0]]]
        nxt = np.full((5,len(stop)),2.)
        nxt[0] = stop
        best = stop
        for m,p,a,b in edges:
            best = np.minimum(best,p*exact[a]+(1-p)*exact[b])
            nxt[m+1] = p*chosen[a]+(1-p)*chosen[b]
        q = encode(nxt)
        action = np.argmax(q,axis=0)
        rows[node] = q
        chosen[node] = np.take_along_axis(nxt,action[None],axis=0)[0]
        exact[node] = best
    return rows,exact[ROOT_NODE],chosen[ROOT_NODE]


def evaluate(graph, terminal, select):
    values = {}
    for node,edges in graph.items():
        v = terminal[IDX[node[0]]].copy()
        action = select(node)
        for m,p,a,b in edges:
            idx = (action==m+1)
            v[idx] = p*values[a][idx]+(1-p)*values[b][idx]
        values[node] = v
    return values[ROOT_NODE]


class Generator:
    def __init__(self, checkpoint, training, call):
        self.network = Portfolio(checkpoint)
        self.call = call
        raw = [t.double().numpy() for t in self.network.tables]
        x,y,k = training
        _,ref,_ = spectral([t.double().numpy() for t in x],[t.double().numpy() for t in y],k.numpy())
        self.decoder = Prefix(raw,MARGIN,ref)
        self.compile(ref)

    def compile(self, ref):
        u,_,_ = qualities(list(self.decoder.tiers()),ref)
        self.cost = np.exp(-2*u) # exit, chosen code, possible truth
        self.graph = lattice()
        diag = self.cost[:,np.arange(64),np.arange(64)]
        self.lookup, opt, rounded = backup(self.graph,diag)
        self.delta = np.maximum(rounded-opt,0.)

    def moments(self, code, p):
        return np.einsum("jis,is->ji",self.cost[:,code],p)

    def prepare(self, p):
        if (p.ndim != 2 or p.shape[1]!=64 or not np.isfinite(p).all()
            or np.any(p<0) or np.max(abs(p.sum(1)-1))>1e-10):
            raise ValueError("posterior")
        code = p.argmax(1)
        mass = p[np.arange(len(p)),code]
        regret = mass*self.delta[code]+(1-mass)*(1-MIN_MOMENT)
        bound = .5*np.log1p(regret/MIN_MOMENT)
        cheap = bound <= TOL
        hard = np.flatnonzero(~cheap)
        idx = np.where(cheap,code,np.cumsum(~cheap)-1)
        fallback = {}
        if len(hard):
            fallback, _, _ = backup(self.graph,self.moments(code[hard],p[hard]))
        def get(node,i):
            return (self.lookup if cheap[i] else fallback)[node][:,idx[i]]
        return code, cheap, bound, get

    def generate(self, i, code, get, attempt):
        visited = []
        def decide(x, f):
            remaining = CAP - sum(x)-sum(f)
            mask = sum(1<<m for m in MODES if x[m]<2)
            value = get((x,f),i)
            row = (remaining,0,0,mask,1,1,1,1,*value.tolist())
            _,action = checked(self.call,row)
            if action!=value.argmax():
                raise ArithmeticError("HIA disagreement")
            visited.append(action)
            return action-1
        media, done, failures = self.decoder.run(code,decide,attempt)
        return media,done,failures,visited

    @torch.no_grad()
    def __call__(self, inputs, attempt):
        # Inputs must be in text, audio, image, video order, each one-dimensional.
        if len(inputs)!=4:
            raise ValueError("expected four ports")
        observed = []
        for v,width in zip(inputs,(32,32,36,108),strict=True):
            v = torch.zeros(width) if v is None else torch.as_tensor(v,dtype=torch.float32)
            if v.shape!=(width,) or not v.isfinite().all():
                raise ValueError("input width or value")
            observed.append(v[None])
        posterior = self.network.net(observed,self.network.tables).double().softmax(1).numpy()
        code,cheap,_,get = self.prepare(posterior)
        media,x,f,events = self.generate(0,int(code[0]),get,attempt)
        return dict(outputs=media,code=int(code[0]),cached=bool(cheap[0]),success=x,expired=f,actions=events)


@torch.no_grad()
def demo(backend):
    torch.set_num_threads(1)
    with build(backend) as (call,_,build_info):
        g = Generator(ROOT.parent/"joint/checkpoint.json",train.make("train"),call)
        out = dict(backend=build_info,regret_threshold=TOL,
                   quote_bytes=sum(a.nbytes for a in g.lookup.values()),cohorts={})
        templates = [z.double().numpy() for z in train.dictionary("cpu")[1]]
        for group, name in enumerate(["seen","heldout"]):
            obs,y = train.dataset(2048,47492416+group,bool(group),"cpu")
            p = g.network.net(obs,g.network.tables).double().softmax(1).numpy()
            truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
            code,cheap,bound,get = g.prepare(p)
            moment = g.moments(code,p)
            rows, exact, quant = backup(g.graph,moment)
            def policy(node):
                a = rows[node].argmax(0)
                a[cheap] = g.lookup[node][:,code[cheap]].argmax(0)
                return a
            live = evaluate(g.graph,moment,policy)
            gap = .5*np.log(live/exact)
            if gap.min() < -1e-11 or (gap[cheap] > bound[cheap]+1e-11).any() or gap.max()>TOL+1e-11:
                raise ArithmeticError("regret")
            rng = np.random.default_rng(9046+group)
            decisions = checks = failures = actual = 0
            losses_obs = []
            for i in range(len(p)):
                prob = PROB[rng.integers(2)]
                coins = rng.random(4)
                def callback():
                    it = iter(coins)
                    return lambda m:next(it)<prob[m]
                media,done,f,events = g.generate(i,int(code[i]),get,callback())
                decisions += len(events)
                failures += sum(f)
                score = losses([a[None] for a in media],templates)[0]
                if not np.all(score.argmin(1)==code[i]):
                    raise AssertionError("changed meaning")
                checks += 1
                actual += int(code[i]==truth[i])
                q = np.exp(-score[:,truth[i]])
                losses_obs.append(np.exp(-2*(.55*q.mean()+.45*q.prod())))
                if i < 128:
                    single = g([v[i] for v in obs],callback())
                    assert single["code"]==int(code[i]) and single["actions"]==events
                    for left,right in zip(single["outputs"],media,strict=True):
                        np.testing.assert_array_equal(left,right)
            out["cohorts"][name] = dict(requests=len(p), reused=int(cheap.sum()),
                worst_conditional_gap=float(gap.max()), max_cached_bound=float(bound[cheap].max()),
                worst_rounded_gap=float(.5*np.log(quant/exact).max()), correct=actual,
                consistent=checks, hia_decisions=decisions, expired=failures,
                sampled_ce=float(-.5*np.log(np.mean(losses_obs))), single_replays=128)
        return out


if __name__ == "__main__":
    print(json.dumps(demo(Path(sys.argv[1])),indent=2,allow_nan=False))
