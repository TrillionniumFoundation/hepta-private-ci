"""Read-only V2 scoring diagnostics. No trial registration and no additional alpha allocation."""
from pathlib import Path
import sys,json
from fractions import Fraction as F
from math import prod
from collections import Counter
from functools import lru_cache
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'chain'))
from power import capital,chain_source

def order_ceiling(chain,values):
    import dev_clustered_usefulness as v2
    assert chain.MixtureEvidenceLedger is v2.MixtureEvidenceLedger
    # Every possible perfect-score multiset gives a fixed prefix count and sum.
    freq=Counter(values)
    gains=sorted(freq)
    @lru_cache(None)
    def value(remaining):
        seen=[freq[g]-n for g,n in zip(gains,remaining)]
        if not any(remaining):return F(1),()
        score=sum((g*n for g,n in zip(gains,seen)),F(0))*F(4,5)
        stake=v2.predictable_mixture_bet(sum(seen),score)
        opt=[]
        for i,n in enumerate(remaining):
            if n:
                v,path=value(remaining[:i]+(n-1,)+remaining[i+1:])
                opt.append(((1+stake*gains[i]*F(4,5))*v,(gains[i],)+path))
        return max(opt)
    adaptive,path=value(tuple(freq[g] for g in gains))
    fixed=[prod(1+k*g*F(4,5) for g in values) for k in v2.FIXED_BETS]
    best=(sum(fixed)+adaptive)/8
    assert capital(chain,path)[0]==best<20
    return dict(histogram={str(k):freq[k] for k in gains},states=value.cache_info().currsize,
                optimum=str(best),maximum=float(best),witness=list(map(str,path)))

def main(base):
    grouped=json.loads((D/'groups.json').read_text())
    original=json.loads((D/'results.json').read_text())
    chain=chain_source(base)
    records=[]
    for rows,trial in zip(grouped,original['runs'],strict=True):
        assert len(rows)==42 and all(type(row['n'])==int and row['n']>0 for row in rows)
        omitted=114-sum(r['n'] for r in rows)
        for name in ('keep','host','reason','keyword_reason'):
            assert omitted+sum(r[name][0] for r in rows)==trial['totals'][name][0]
            assert sum(r[name][1] for r in rows)==trial['totals'][name][2]
            assert all(0<=r[name][0]<=r['n'] and 0<=r[name][1]<=5*r['n'] for r in rows)
        def gains(name,fee):
            return [F(r[name][0]-r['keep'][0],r['n'])-fee*F(r[name][1],r['n']) for r in rows]
        # Best possible perfect answer on the same account stream. Ignore every cost.
        oracle=[F(r['n']-r['keep'][0],r['n']) for r in rows]
        if not records:
            ceiling_all=order_ceiling(chain,oracle)
        else:
            assert Counter(map(str,oracle))==Counter(ceiling_all['witness'])
        record={}
        for name,v in [('perfect',oracle)]+[(k+'_'+str(int(32*fee)),gains(k,fee))
                    for k in ('host','reason','keyword_reason') for fee in (F(0),F(1,32))]:
            assert all(-F(5,4)<=a<=b for a,b in zip(v,oracle))
            wealth,ceiling=capital(chain,v)
            bound=prod(1+2*max(g,F(0))/5 for g in v)
            assert isinstance(bound,F) and wealth<=ceiling==bound
            record[name]=dict(gain=str(sum(v)/len(v)),capital=float(wealth),upper=float(bound))
        records.append(record)
    assert len(records)==8
    return dict(all_orders=ceiling_all,trials_registered=0,rewards=False,rounds=records)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(main(sys.argv[1]),indent=2,sort_keys=True))
