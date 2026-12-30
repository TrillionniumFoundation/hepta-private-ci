"""Post-hoc sensitivity to the UNKNOWN continuation in the reference only."""
import sys,json
import capacity
from capacity import Options, UNIT, F, GA, np, FEES, ACTIONS, load, OUT, save_json, sha, BOUND


class Alternative(Options):
    def __init__(self,p,ref,value):
        super().__init__(p,ref)
        assert type(value) is int and -4 <= value <= 4
        self.value = value
        rhs = []
        for state in range(12):
            rhs.append([self.reference(h,state) for h in range(p.hours)])
        self.rhs = rhs
        self.baseline = np.asarray(rhs,dtype=float)
        self.right = (self.keep[:, self.index] @ self.baseline.T).T
        self.max_upper = self.right.max()

    def reference(self,h,state):
        f,lag = divmod(state,3)
        value = F(0)
        for j in range(3,-1,-1):
            a = int(ACTIONS[self.ref[h],j])
            raw,cost = self.p.pay[4*h+j,lag]
            if a and not np.isfinite(raw):
                value = F(self.value)
            else:
                reward = a*F(float(raw)) - F(float(cost)) - capacity.FEES_Q[f] if a else F(0)
                value = min(F(4),max(F(-4),reward + GA*value))
        return value

    def validate(self,path):
        assert len(path)==self.p.hours and all(type(x) is int and 0<=x<81 for x in path)
        assert np.all(self.usable[np.arange(len(path)),path])
        calls,puts = [int((ACTIONS[path]==s).sum()) for s in (1,-1)]
        assert min(calls,puts)>0
        margin = [F(10**12)]*3
        for i in range(12):
            stats = [[F(0)]*len(self.days) for _ in range(3)]
            for h,code in enumerate(path):
                c,v = self.payoff(h,code,i)
                for k,total in enumerate((c,v,v-self.rhs[i][h])):
                    stats[k][self.index[h]] += total
            for k,row in enumerate(stats):
                total = sum(row)-sum(sorted((x for x in row if x>0),reverse=True)[:2])
                margin[k] = min(margin[k],total)
                assert total > BOUND
        return dict(calls=calls,puts=puts,margin_cash=float(margin[0]),margin_ndu=float(margin[1]),
                    margin_rel=float(margin[2]))

    def upper_daily(self,state,budget):
        assert type(state) is int and 0<=state<12
        out = []
        for day in range(len(self.days)):
            dp = [0]*(budget+1)
            rhs = 0
            for h in np.flatnonzero(self.index==day):
                rhs += (self.rhs[state][h]*UNIT).__floor__()
                best = [0,0,0]
                for code in np.flatnonzero(self.usable[h]):
                    if code:
                        n = self.n[code]
                        value = (self.payoff(h,code,state)[1]*UNIT).__ceil__()
                        best[n] = max(best[n],value)
                dp = [max(dp[b-n]+best[n] for n in range(min(b,2)+1)) for b in range(budget+1)]
            # A necessary condition for strict relative performance at this
            # lag and fee. Daywise maximization relaxes all other scenarios.
            out.append([s-rhs for s in dp])
        return out


def trimmed_max(days,budget):
    # Sum of all retained day values in the worst deletion equals
    # max_{u >= 0} sum_d min(z_d,u) - 2u. Enumerate all possible knots.
    best = None
    for u in sorted({0,*(x for day in days for x in day if x>0)}):
        dp = [0]*(budget+1)
        for row in days:
            clipped = [min(z,u) for z in row]
            dp = [max(dp[b-n]+clipped[n] for n in range(b+1)) for b in range(budget+1)]
        total = dp[-1] - 2*u
        best = total if best is None else max(best,total)
    return best


def run(key,features,outcome,generate):
    assert __debug__ and key in ('B','C','F')
    p,ref,binding = load(key,features,outcome)
    binding.update(script=sha(__file__),dependency=sha(capacity.__file__))
    file = OUT / f'sensitivity_{key}.json'
    if generate:
        doc = dict(binding=binding,paths={})
    else:
        doc = json.loads(file.read_text())
        assert doc['binding']==binding
    rows = []
    for v in (-4,0,1,2,3,4):
        opt = Alternative(p,ref,v)
        if generate:
            doc['paths'][str(v)] = opt.realize()
        path = doc['paths'][str(v)]
        check = opt.validate(path)
        n = check['calls']+check['puts']
        if n==3:
            # Removing two whole days always defeats two or fewer actions.
            state,gap = -1,0
        elif len(opt.days)==3:
            # Each day can be the only retained one and must be positive.
            # Count the per-day minima across all lag and fee constraints.
            each = []
            for d in range(3):
                upper = max(sum(row[h] for h in np.flatnonzero(opt.index==d)) for row in opt.rhs)
                each.append(max(1,int(upper//4)+1))
            assert sum(each)==n
            state,gap = -2,0
        else:
            state = 2
            dp = opt.upper_daily(state,n-1)
            gap = -trimmed_max(dp,n-1)
        row=dict(check,unknown=v,minimum=n,state=state,integer_slack=gap)
        print(key,row,flush=True)
        rows.append(row)
    assert all(r['integer_slack']>=0 for r in rows)
    if generate:
        save_json(file,doc)
    save_json(OUT / f'sensitivity_{key}_summary.json',dict(rows=rows,certificate=sha(file)))


if __name__=='__main__':
    run(*sys.argv[1:4],generate='--generate' in sys.argv[4:])
