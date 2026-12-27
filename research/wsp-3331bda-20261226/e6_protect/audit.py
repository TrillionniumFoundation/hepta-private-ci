"""Post-hoc aggregation audit. Read the sealed candidate set, no refit choices."""
from fractions import Fraction as F
from collections import Counter
import pairs as e
import evaluate as ev
import run
from pairs import HERE,check,np

Q=2**64
S=10**12

def floor(x,m):
    return x.numerator*m//x.denominator

class Acc:
    def __init__(self):
        self.hist=Counter()
        self.samples=0
        self.lo=self.hi=0
    def add(self,data):
        hist,lo,hi,mean=data
        self.hist.update(hist)
        self.lo+=lo
        self.hi+=hi
        self.samples+=1
    def bounds(self):
        total=Q*self.samples
        missing=total-sum(self.hist.values())
        check(0<=missing<total,'mass floor')
        def side(anchor,calls):
            dist=dict(self.hist)
            dist[anchor]+=missing
            # Keep zero-count endpoints. Costs are charged at their exact stored values.
            pmf={r:F(m,total) for r,m in dist.items()}
            n=F(calls,total)
            return e.worlds.summary.metrics(pmf,n,F(0))['J']
        return side(min(self.hist),self.hi),side(max(self.hist),self.lo)

def row(dist,sums):
    calls,fees,hits,reads,repairs,submit=sums
    return {r:floor(m,Q) for r,m in dist.items()},floor(calls,Q),-floor(-calls,Q),2*hits-fees-submit

def signs(x):
    return (x>0)-(x<0)

def audit(records,original):
    actors=ev.get_actors(records)
    cases=e.worlds.sample(e.TEST,512,'protect')
    check(e.sha(e.pack(cases))==original['worlds'],'worlds')
    laws=ev.load_scoring()
    arms=list(ev.arms())
    per={arm:[Acc(),Acc()] for arm in arms}
    directions={arm:[0]*5 for arm in arms}
    differs=Counter()
    keys=[]
    for p in cases:
        t=ev.Plans(p,actors)
        paths,stats=t.policies()
        keys.append(e.sha(e.pack([e.sha(e.pack(v)) for v in paths])))
        plans=dict(zip(arms,paths,strict=True))
        for key,action in plans['threshold','clean','zero']:
            q=e.BASE.predict(p,t.states[key])['q']
            check(action==e.action(np.asarray(q),t.mask[key]),'source decision')
        results=[]
        for law in laws:
            oracle=e.CTX.Oracle(p,law,e.MODEL['confusion'])
            results.append({v:row(*ev.payoff(t,oracle,v)) for v in dict.fromkeys(paths)})
        for arm,plan in plans.items():
            tag,mode,method=arm
            if method in ('gradient','distill','paper'):
                differs['/'.join(arm)]+=int(plan!=plans[tag,mode,'soft'])
            baseline=plans[tag,mode,'zero']
            sign=[]
            for i,value in enumerate(results):
                per[arm][i].add(value[plan])
                sign.append(signs(value[plan][3]-value[baseline][3]))
                if sign[-1]:
                    directions[arm][i*2+int(sign[-1]<0)]+=1
            directions[arm][4]+=int(sign[0]*sign[1]<0)
    check(e.sha(e.pack(keys))==original['plan_sha'],'plan digest')
    output={}
    max_error=F(0)
    for arm,pair in per.items():
        name='/'.join(arm)
        base=original['rows'][name]
        bounds=[]
        for law,acc in zip(ev.LAWS,pair,strict=True):
            lo,hi=acc.bounds()
            check(lo<=hi and hi-lo<F(1,10**12),'precision')
            score=F(base[law][0])
            max_error=max(max_error,abs(lo-score),abs(hi-score))
            bounds.append([floor(lo,S),-floor(-hi,S)])
        output[name]=bounds
    check(max_error<F(1,10**12),'aggregation discrepancy')
    return dict(J_pico=output,mean_vs_zero={'/'.join(k):v for k,v in directions.items()},
                mean_order=['own_up','own_down','independent_up','independent_down','opposite'],
                J_law_order=ev.LAWS,plans_differ_vs_soft=dict(differs),
                max_abs_difference_J_atto=-floor(-max_error,10**18))

if __name__=='__main__':
    records,seal=run.freeze()
    check((HERE/'seal.json').read_bytes()==seal,'candidate set')
    data=(HERE/'results.json').read_bytes()
    original=e.json.loads(data)
    check(e.sha(seal)==original['seal'],'calibration')
    result=audit(records,original)
    print(e.pack(dict(result,results=e.sha(data),program=e.sha(e.Path(__file__).read_bytes()))).decode())
