"""One-release four-slot belief controller. Decisions never take labels or future readouts."""
from dataclasses import dataclass
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
V12 = next(p for p in (HERE.parents[1]/"v12", HERE.parents[1])
           if (p/"progressive"/"bundle.json").is_file())
sys.path.insert(0, str(V12/"progressive"))
from plan import IDX, EMPTY, PROB, CAP, MODES, open_plans, lattice, inc

ROOT = (EMPTY, EMPTY)
GRAPH = lattice()
COUNTS, RETRIES, _ = open_plans()
SMALL = 1e-14


@dataclass
class Plan:
    value: np.ndarray
    # In a batch, only the chosen edge is traversed for the actual request.
    actions: list
    choice: np.ndarray

    def event(self, row, signal):
        index = row if self.choice.ndim == 1 else (row, signal)
        if self.choice.ndim != 1 and signal is None:
            raise RuntimeError("review has not been purchased")
        action = self.actions[self.choice[index]]
        if action[0] == "reset":
            _, codes, arms, probs = action
            m = int(arms[index])
            return ("reset", int(codes[index]), m, probs[m] if m >= 0 else 0.)
        return action


def choose(pairs):
    """Each candidate consists of a conditional moment and an edge."""
    best = pairs[0][0].copy()
    idx = np.zeros(best.shape, np.int16)
    for j, (v, _) in enumerate(pairs[1:], 1):
        better = v < best - SMALL
        idx[better], best[better] = j, v[better]
    return Plan(best, [a for _, a in pairs], idx)


def posterior_service(state):
    x, f = state
    w = (PROB**x * (1-PROB)**f).prod(1)
    return (w / w.sum()) @ PROB


def attempt(m, p, yes, no):
    return p*yes.value+(1-p)*no.value, ("packet", m, p, yes, no)


def check_distribution(x):
    if (not np.isfinite(x).all() or (x < 0).any() or
            np.any(abs(x.sum(-1)-1) > 1e-10)):
        raise ValueError("invalid distribution")


class Solver:
    """Exact conditioned on the initial draft, finite observation kernel and service model.

    posterior[B,K], likelihood[K,S], cost[81,K,K], token[K], locked[B].
    After buying one signal, a single immediate global rewrite is allowed.
    Read and rewrite each cost one slot plus their utility fees.
    """
    def __init__(self, posterior, likelihood, cost, token, locked,
                 read_fee=0., reset_fee=0., code=None):
        p, law = np.asarray(posterior, float), np.asarray(likelihood, float)
        n, k = p.shape
        if (law.ndim != 2 or law.shape[0] != k or cost.shape != (len(IDX),k,k)
                or not np.isfinite(cost).all() or (cost <= 0).any()
                or np.shape(token) != (k,) or np.shape(locked) != (n,)
                or not np.isfinite([read_fee,reset_fee]).all() or min(read_fee,reset_fee) < 0):
            raise ValueError("dimensions, cost or fees")
        check_distribution(p)
        check_distribution(law)
        self.code = p.argmax(1) if code is None else np.asarray(code)
        if (self.code.shape != (n,) or self.code.dtype.kind not in "iu" or
                np.any((self.code<0) | (self.code>=k))):
            raise ValueError("invalid draft")
        self.locked, self.token = np.asarray(locked,bool), np.asarray(token)
        self.read_scale, self.reset_scale = np.exp(2*np.array([read_fee,reset_fee]))
        # W[i,s,y] retains the probability of s. No division for null observations.
        w = p[:,None,:]*law.T[None,:,:]
        self.nsignals = law.shape[1]
        self.weights = w.sum(-1)
        self.prior = np.einsum("jiy,iy->ij", cost[:,self.code], p)
        # Keep only reachable levels of an unchanged draft after review.
        self.after = {x: np.einsum("isy,iy->is", w, cost[j,self.code])
                      for x,j in IDX.items() if sum(x) <= CAP-1}
        # The reset draft discards all previous layers. At most one slot remains.
        self.fresh = [w @ cost[IDX[x]].T for x in [EMPTY]+[inc(EMPTY,m) for m in MODES]]
        same = self.code[:,None] == np.arange(k)
        blocked = self.token[None,:] != self.token[self.code,None]
        self.illegal = (same | (self.locked[:,None] & blocked))[:,None,:]
        self.keep_cache, self.buy_cache = {}, {}
        self.pure = {}
        for state, edges in GRAPH.items():
            actions = [(self.prior[:,IDX[state[0]]],("commit",))]
            for m,p1,y,z in edges:
                actions.append(attempt(m,p1,self.pure[y],self.pure[z]))
            self.pure[state] = choose(actions)
        self.before = {}

    def keep(self, state, left, retry=False):
        """Generation after retaining the original draft. Retry commits to a queue."""
        key = (state,left,retry)
        if key not in self.keep_cache:
            actions = [(self.after[state[0]], ("commit",))]
            if left:
                for m,p,y,z in GRAPH[state]:
                    if not retry or left == 1:
                        actions.append(attempt(m,p,self.keep(y,left-1),self.keep(z,left-1)))
                    else:
                        # Retry the same packet on failure. Preselect the second
                        # packet on success (or stop then). Two slots at most.
                        assert left == 2
                        py = self.keep(y,0)
                        pz = next(t for a,t,_,_ in GRAPH[z] if a == m)
                        fail = choose([attempt(m,pz,py,self.keep(z,0))])
                        actions.append(attempt(m,p,py,fail))
                        for a,q,yy,yz in GRAPH[y]:
                            yes = choose([attempt(a,q,self.keep(yy,0),self.keep(yz,0))])
                            actions.append(attempt(m,p,yes,fail))
            self.keep_cache[key] = choose(actions)
        return self.keep_cache[key]

    def buy(self, state, retry=False):
        key = (state,retry)
        if key in self.buy_cache:
            return self.buy_cache[key]
        left = CAP - sum(map(sum,state)) - 1
        if left not in (1,2):
            raise ValueError("late signal not available or too late to act")
        retain = self.keep(state,left,retry)
        probs = posterior_service(state)
        base = self.fresh[0]
        # Service evidence persists across a reset even though old packets do not.
        value = base.copy()
        arm = np.full(base.shape,-1,np.int8)
        if left == 2:
            for m, p in enumerate(probs):
                nxt = p*self.fresh[m+1] + (1-p)*base
                better = nxt < value-SMALL
                value[better], arm[better] = nxt[better], m
        value = np.where(self.illegal,np.inf,value)
        code = value.argmin(2)
        ix = (*np.indices(code.shape),code)
        reset = (value[ix]*self.reset_scale, ("reset",code,arm[ix],probs))
        tail = choose([(retain.value,("follow",retain)),reset])
        result = self.read_scale*tail.value.sum(1), ("read",tail,state,retry)
        self.buy_cache[key] = result
        return result

    def pre(self, state=ROOT, epoch=None, retry=False):
        """Adaptive or precommitted review time. No access to the realized signal."""
        key = (state,epoch,retry)
        if key in self.before:
            return self.before[key]
        depth = sum(map(sum,state))
        if epoch is None:
            actions = [(self.pure[state].value, ("follow",self.pure[state]))]
        else:
            actions = []
        if depth and epoch in (None,depth):
            actions.append(self.buy(state,retry))
        if depth < (2 if epoch is None else epoch):
            for m,p,y,z in GRAPH[state]:
                if retry and depth == 0 and epoch == 2:
                    # If the first attempt fails, the queue retries that arm.
                    a,q,yy,yz = next(e for e in GRAPH[z] if e[0]==m)
                    fail = choose([attempt(a,q,self.pre(yy,epoch,True),self.pre(yz,epoch,True))])
                    for b,r,yy,yz in GRAPH[y]:
                        yes = choose([attempt(b,r,self.pre(yy,epoch,True),self.pre(yz,epoch,True))])
                        actions.append(attempt(m,p,yes,fail))
                else:
                    actions.append(attempt(m,p,self.pre(y,epoch,retry),self.pre(z,epoch,retry)))
        self.before[key] = choose(actions)
        return self.before[key]

    def policies(self):
        fixed = {}
        for name, plans in [("counts",COUNTS),("retry",RETRIES)]:
            moments = self.prior @ plans.T
            idx = moments.argmin(1)
            fixed[name] = Plan(moments.min(1),[("fixed",plans[j]) for j in range(len(plans))],idx)
        forced = [self.pre(epoch=t) for t in (1,2)]
        retry = [self.pre(epoch=t,retry=True) for t in (1,2)]
        def best(options):
            return choose([(p.value,("follow",p)) for p in options])
        return {**fixed,"pure":self.pure[ROOT],"always_1":forced[0],"always_2":forced[1],
                "retry_review":best([fixed["retry"],*retry]),
                "precommit":best([self.pure[ROOT],*forced]),"adaptive":self.pre()}


def execute(plan, row, code, decoder, attempt_service, read_signal, locked, nsignals, refine=None, guard=None):
    """Online policy. The delayed sensor is invoked only after deciding to pay for it."""
    s, events, x = None, [], EMPTY
    def init(c):
        return [decoder.update(m,c,0) for m in MODES]
    media = init(code)
    def first():
        return int(decoder.finish(0,media[0])[:8].argmax())
    token = first() if locked else None
    def check(action):
        if guard is not None:
            phase = 0 if s is None else (1 if events[-1][0]=="read" else 2)
            mask = sum(1<<m for m in MODES if x[m]<2)
            if guard(action,CAP-len(events),mask,phase,int(code),int(locked)) != action:
                raise ArithmeticError("protocol action rejected")
    def packet(m):
        nonlocal x
        check(m+1)
        if m not in MODES or x[m] >= 2:
            raise ValueError("unavailable packet")
        ok = attempt_service(m)
        if not isinstance(ok,(bool,np.bool_)):
            raise ValueError("completion or packet level")
        events.append(("packet",int(m),bool(ok)))
        if ok:
            x = inc(x,m)
            media[m] = decoder.update(m,code,x[m],media[m])
        return ok
    while True:
        if len(events) > CAP:
            raise ArithmeticError("budget")
        act = plan.event(row,s)
        if act[0] == "follow":
            plan = act[1]
        elif act[0] == "commit":
            break
        elif act[0] == "packet":
            plan = act[3] if packet(act[1]) else act[4]
        elif act[0] == "read":
            if s is not None or not events:
                raise ArithmeticError("read timing")
            check(5)
            s = read_signal()
            if not isinstance(s,(int,np.integer)) or not 0 <= s < nsignals:
                raise ValueError("discrete signal")
            events.append(("read",int(s)))
            if refine is None:
                plan = act[1]
            else:
                # Re-optimize the post-buy choice using the full observed measurement.
                plan, s = refine(act[2],act[3]), 0
        elif act[0] == "reset":
            check(8+act[1])
            code, m = act[1:3]
            events.append(("reset",code))
            x,media = EMPTY,init(code)
            if m >= 0:
                packet(m)
            break
        else:
            raise ValueError("distribution-only baseline")
    check(0)
    if len(events)>CAP or (locked and first()!=token):
        raise ArithmeticError("budget or immutable token")
    return dict(outputs=[decoder.finish(m,media[m]) for m in MODES],
                code=code, levels=x, events=events, committed=token)
