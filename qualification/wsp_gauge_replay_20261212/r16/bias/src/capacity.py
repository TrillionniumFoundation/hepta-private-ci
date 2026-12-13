"""After-unblinding oracle only. Bound the fewest actions under the strict replay test."""
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path
import sys, json
from replay import (np, sha, SAMPLE, PIN, OUT, save_json, ACTIONS, FEES, LAGS, DAY, TOL)
from fresh import prediction
import audit

UNIT = 10**8
FEES_Q = [F(0), F(1, 10), F(1, 4), F(1, 2)]
GA = F(15, 16)
BOUND = F(1,10**10)


def load(k, features, path):
    committed = OUT / f'fresh_{k}_actions.json'
    audited = json.loads((OUT / f'fresh_{k}_audit.json').read_text())
    assert sha(path) == audited['label_source'] and sha(committed) == audited['actions']
    with np.load(SAMPLE, allow_pickle=False) as sample, np.load(features, allow_pickle=False) as x:
        p, doc = prediction(x, k, sample, audit.load())
        assert doc == json.loads(committed.read_text())
    with np.load(path, allow_pickle=False) as outcome:
        p.pay = outcome[k + '_pay'].astype(float)
        p.__post_init__()
    assert (doc['paths'][0]['regime'], doc['paths'][0]['family']) == ('v8','zero')
    reference = np.asarray(doc['paths'][0]['code'])
    return p, reference, {a:audited[a] for a in ('label_source','actions','feature_digest','seal')}


def masks(d):
    rows = []
    for count in (0, 1, 2):
        for drop in combinations(range(d), count):
            row = np.ones(d, dtype=int)
            row[list(drop)] = 0
            rows.append(row)
    return np.array(rows, dtype=np.int8)


class Options:
    def __init__(self,p,ref):
        self.p,self.ref = p,ref
        self.days,self.index = np.unique(p.days, return_inverse=True)
        self.keep = masks(len(self.days))
        self.n = (ACTIONS != 0).sum(1)
        self.quoted = np.zeros(p.slots, dtype=bool)
        self.quoted[p.ix] = np.isfinite(p.pay[p.ix]).all((1,2))
        self.usable = ((ACTIONS[None] == 0) | self.quoted.reshape(-1,1,4)).all(2) & (self.n<=2)
        self.hours,self.codes = np.where(self.usable & (self.n>0))
        self.D = self.index[self.hours]
        self.counts = self.n[self.codes]
        self.A = np.arange(p.hours)[:,None] == self.hours
        self.scores = np.stack([p.payouts(f)[1][self.hours,self.codes] for f in FEES]).transpose(0,2,1).reshape(12,-1)
        self.cash = np.stack([p.payouts(f)[0][self.hours,self.codes] for f in FEES]).transpose(0,2,1).reshape(12,-1)
        self.baseline = np.stack([p.payouts(f)[2][np.arange(p.hours),ref] for f in FEES]).transpose(0,2,1).reshape(12,-1)
        assert np.isfinite(self.baseline).all() and np.isfinite(self.scores).all()
        self.right = (self.keep[:, self.index] @ self.baseline.T).T
        self.max_upper = self.right.max()

    def minimize(self):
        # Dual prices are suggestions only. The integer verifier below needs
        # no solver, and rechecks every admissible four-slot action pattern.
        from scipy.optimize import linprog
        from scipy.sparse import csr_array
        # Negative NDU paths cannot be useful if weakly negative in every
        # scenario, and the relaxed minimization ignores the two-side gate.
        pos = (self.scores.max(0) > 0)
        mat = self.scores[:,pos]
        base = self.A[:,pos].astype(float)
        active = set()
        obj = self.counts[pos]
        for _ in range(100):
            which = sorted(active)
            extra = [-mat[i]*self.keep[j,self.D[pos]] for i,j in which]
            A = np.vstack([base,*extra])
            b = np.r_[np.ones(self.p.hours),[-self.right[i,j] for i,j in which]]
            result = linprog(obj,A_ub=csr_array(A), b_ub=b, method='highs')
            assert result.success, result.message
            lag_day = (mat*result.x) @ self.keep[:,self.D[pos]].T - self.right
            for i, row in enumerate(lag_day):
                active.update((i,int(j)) for j in np.argsort(row)[:5] if row[j] < -1.e-8)
            if len(active) == len(which):
                assert lag_day.min() > -1.e-7
                multipliers = [[i,j,round(-float(t)*1.e8)] for (i,j),t in
                                zip(which,result.ineqlin.marginals[self.p.hours:], strict=True) if t < -1.e-8]
                return result.fun, multipliers
        raise RuntimeError('constraint generation did not converge')

    def realize(self):
        from scipy.optimize import milp, LinearConstraint, Bounds
        from scipy.sparse import csr_array
        # Restrict this constructive search to one profitable action per hour.
        # Any feasible certificate remains feasible in the full program.
        for single in (True, False):
            select = (self.cash.min(0)>0) & (self.scores.min(0)>0)
            if single:
                select &= (self.counts==1)
            x = self.scores[:,select]
            if not x.size:
                continue
            obj = self.counts[select]
            h = self.hours[select]
            code = self.codes[select]
            pos = self.D[select]
            sides = np.stack([(ACTIONS[code]==s).any(1) for s in (1,-1)])
            a = np.vstack((self.A[:,select].astype(float),-sides.astype(float)))
            b = np.r_[np.ones(self.p.hours),-1.,-1.]
            # Require the strongest of absolute and relative NDU for every
            # retained set. Positive pathwise cash then follows from select.
            m = np.maximum(self.right, 0.)
            ids = [(i,j) for i in range(12) for j in range(len(self.keep))]
            a = np.vstack([a,*[-x[i]*self.keep[j,pos] for i,j in ids]])
            b = np.r_[b,[-m[i,j]-1.e-5 for i,j in ids]]
            result = milp(obj, integrality=np.ones(len(obj)), bounds=Bounds(0,1),
                          constraints=LinearConstraint(csr_array(a), -np.inf, b),
                          options={'mip_rel_gap':0.})
            if not result.success:
                continue
            selected = result.x > .5
            path = np.zeros(self.p.hours,dtype=int)
            path[h[selected]] = code[selected]
            assert self.n[path].sum() == round(result.fun)
            return path.tolist()
        raise RuntimeError('no constructive path')

    def payoff(self, hour, code, state):
        f, lag = divmod(int(state),3)
        cash, ndu = F(0), F(0)
        for j in range(3,-1,-1):
            a = int(ACTIONS[int(code), j])
            raw, cost = self.p.pay[4*hour+j, lag]
            if a and not np.isfinite(raw):
                # Only the unmodified reference may lack an execution quote.
                assert code == self.ref[hour]
                ndu = F(4)
                continue
            reward = a*F(float(raw)) - F(float(cost)) - FEES_Q[f] if a else F(0)
            cash += reward
            ndu = min(F(4), max(F(-4),reward + GA*ndu))
        return cash, ndu

    def upper(self, prices, budget):
        # For any common action path, the weighted sum of its retained-set
        # NDUs must exceed the corresponding sum of reference upper NDUs.
        for i,j,t in prices:
            assert all(type(n) is int for n in (i,j,t))
            assert 0<=i<12 and 0<=j<len(self.keep) and 0<t<10**16
        assert len(prices) > 0
        need = 0
        dp = [0]*(budget+1)
        for h in range(self.p.hours):
            rate = {}
            for i,j,t in prices:
                if self.keep[j,self.index[h]]:
                    rate[i] = rate.get(i,0) + t
            if not rate:
                continue
            def value(code):
                return sum(self.payoff(h,code,i)[1]*m for i,m in rate.items())*UNIT
            need += value(self.ref[h]).__floor__()
            best = [0,0,0]
            for code in np.flatnonzero(self.usable[h]):
                if code:
                    count = self.n[code]
                    best[count] = max(best[count], value(code).__ceil__())
            dp = [max(dp[b-n]+best[n] for n in range(min(b,2)+1)) for b in range(budget+1)]
        # Rounding is outward in the feasible direction. A zero score fails
        # the strict comparison, so a non-strict upper bound suffices.
        gap = need-dp[-1]
        return gap, float(F(gap, UNIT*sum(t for i,j,t in prices)))

    def check(self, path):
        assert len(path)==self.p.hours and all(type(x) is int and 0<=x<81 for x in path)
        assert np.all(self.usable[np.arange(len(path)),path])
        calls,puts = [int((ACTIONS[path]==s).sum()) for s in (1,-1)]
        assert min(calls,puts)>0
        margin = [F(10**12)]*3
        for i in range(12):
            stats = [[F(0)]*len(self.days) for _ in range(3)]
            for h,code in enumerate(path):
                c,v = self.payoff(h,code,i)
                _,u = self.payoff(h,self.ref[h],i)
                for k,total in enumerate((c,v,v-u)):
                    stats[k][self.index[h]] += total
            for k,row in enumerate(stats):
                total = sum(row)-sum(sorted((x for x in row if x>0),reverse=True)[:2])
                margin[k] = min(margin[k],total)
                assert total > BOUND
        # Validate the exact replay against the separate floating evaluation.
        values = np.array(list(map(float,margin)))
        trial = np.asarray(path,dtype=int)[None,:]
        out = []
        for f in FEES:
            c,lo,m,counts,rel = self.p.metrics(trial,f,self.ref)
            assert np.all(m==0) and np.array_equal(counts[0],[calls,puts])
            out.append([c.min(),lo.min(),rel.min()])
        assert np.max(np.abs(values-np.min(out,axis=0))) < TOL
        return dict(calls=calls,puts=puts,margin_cash=values[0],margin_ndu=values[1],margin_rel=values[2])


def run(key,features,outcome,generate=False):
    assert __debug__ and key in ('B','C','F')
    p,ref,binding = load(key,features,outcome)
    opts = Options(p,ref)
    binding['source'] = sha(__file__)
    file = OUT / f'capacity_{key}.json'
    if generate:
        lower, prices = opts.minimize()
        print(key,'fractional',lower,'prices',prices,flush=True)
        candidate = opts.realize()
        print(key,'integer',opts.n[candidate].sum(),flush=True)
        doc = dict(prices=prices,path=candidate,binding=binding)
        save_json(file,doc)
    else:
        doc = json.loads(file.read_text())
        assert doc['binding']==binding
    check = opts.check(doc['path'])
    n = check['calls']+check['puts']
    gap,normalized = opts.upper(doc['prices'],n-1)
    summary = dict(check, key=key, observed=p.n, quoted=int(opts.quoted.sum()),
                   missing_by_lag=(~np.isfinite(p.pay[p.ix,:,0])).sum(0).tolist(),
                   n_dates=len(opts.days), upper_reference=float(opts.max_upper),
                   crude_floor=int(np.floor(opts.max_upper/4))+1,
                   upper_count=n, rejected_budget=n-1, gap=gap,
                   normalized_gap=normalized, active_duals=len(doc['prices']), certificate=sha(file))
    print(summary,flush=True)
    assert gap >= 0
    save_json(OUT / f'capacity_{key}_summary.json',summary)


if __name__=='__main__':
    run(*sys.argv[1:4],generate='--generate' in sys.argv[4:])
