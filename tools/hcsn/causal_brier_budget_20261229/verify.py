"""Audit the archival summaries and the discrete adversarial lower bound."""
from pathlib import Path
from math import fsum, log1p
import hashlib,json

P=Path(__file__).resolve().parent
Q=1<<24


def need(x):
    if not x:raise ValueError('ledger')


def run():
    r=json.loads((P/'RESULTS.json').read_bytes())
    need(hashlib.sha256((P/'protect.hepta').read_bytes()).hexdigest()==r['native']['source'])
    need(r['tests']==dict(edge=968,random=10000,order=6) and r['native']['negative']==9)
    need(r['native']['calls']==49057 and r['budget']==1/32)
    worse=0
    cases=0
    checked=0
    for tag,count,runs,repos in [('short',256,64,22),('long',2918,40,12)]:
        group=r['panels'][tag]
        need(set(group)=={'0.1B','0.5B','1B'})
        for size,table in group.items():
            need(set(table)=={'parent','four_half','four_adaptive','jeffreys_half','jeffreys_adaptive'})
            p=table['parent']
            for method,row in table.items():
                if method=='parent':continue
                need((row['steps'],row['runs'])==(count,runs))
                need(0<=row['max_prefix_excess']<=1/32)
                for head in ('guarded','nominal','previous_single_boundary'):
                    v=row[head]
                    need(len(v['by_repo'])==repos and abs(fsum(v['by_repo'])/repos-v['brier'])<1e-14)
                    need((v['fn'],v['fp'],v['alarm_flips'])==(p['fn'],p['fp'],0))
                worse+=int(row['guarded']['brier']>=p['brier'])
                cases+=1
                checked+=count
    need(checked==38088 and cases==24)
    T=2**32
    lower=T*(Q-1)/(2*Q*Q)
    upper=1+log1p(T/4)
    need(lower>upper)
    return dict(rows=cases,evaluations=checked,not_better_than_parent=worse,
                integer_lower=lower,real_upper=upper)


if __name__=='__main__':print(json.dumps(run(),sort_keys=True))
