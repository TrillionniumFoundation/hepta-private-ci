"""Cross-domain score summaries using exact profile-weighted masses."""
import csv
from fractions import Fraction
from pathlib import Path
from hashlib import sha256
import json

D=Path(__file__).resolve().parent


def aggregate(stats,base,signal,scope):
    models=[v['models'][base]['signals'][signal] for v in stats.values()]
    counts=[v['profiles'][scope] for v in stats.values()]
    rows=[m['metrics'][scope] for m in models]
    plus=lambda key:sum(r[key] for r in rows)
    def balanced(key):
        return sum(n*Fraction(r[key],r['mass_denominator']) for r,n in zip(rows,counts))/sum(counts)
    record=dict(base=base,signal=signal,scope=scope,rows=plus('rows'),keys=plus('keys'),
                training_key_matches=plus('training_key_matches'),micro_ceiling=plus('micro_ceiling'),
                unclipped_ceiling=plus('exact_signal_ceiling'),
                same_episode_errors=plus('residual_with_episode'),
                balanced_ceiling=float(balanced('balanced_ceiling_mass')),
                correct=plus('correct'),tie_rows=plus('ties'),balanced=float(balanced('balanced_mass')))
    if signal=='none':
        alias=list(csv.DictReader((D.parent/'adapter2'/'CEILINGS.csv').open()))
        proj={'Q':'hashed_q24','R':'runtime_168'}[base]
        check,=[r for r in alias if r['scope']==scope and r['domain']=='joint' and r['projection']==proj]
        assert int(check['rows'])==record['rows'] and int(check['hidden_keys'])==record['keys']
        assert int(check['hidden_max_correct'])==record['micro_ceiling']
        assert Fraction(int(check['hidden_max_mass']),int(check['mass_denominator']))==balanced('balanced_ceiling_mass')
    return record


if __name__=='__main__':
    result=json.loads((D/'COUNTERS.json').read_bytes())
    plan=(D/'COUNTER_PLAN.json').read_bytes()
    assert result['plan_sha256']==sha256(plan).hexdigest()
    allrows=[]
    for base in ('R','Q'):
        for scope in ('train_first4','train_later','dev','test'):
            for signal in json.loads(plan)['signals']:
                allrows.append(aggregate(result['domains'],base,signal,scope))
    with (D/'SUMMARY.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=allrows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(allrows)
