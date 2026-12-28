"""Exact paired aggregate changes across simulation users, without disclosing identifiers."""
from pathlib import Path
from fractions import Fraction
from hashlib import sha256
import json
import csv

D=Path(__file__).resolve().parent


def summaries(data,controls):
    for base in ('Q','R'):
        for scope in ('train_first4','train_later','dev','test'):
            base_score=None
            for name in controls:
                subset=[v[base]['metrics'][scope][name] for v in data.values()]
                total=lambda field:sum(r[field] for r in subset)
                fields=['rows','active','correct','active_correct','args_changed','first_visit_changes',
                        'gains','losses','profiles','profile_wins','profile_losses']
                row={k:total(k) for k in fields}
                score=sum(Fraction(v['mass'],v['denominator'])*v['profiles'] for v in subset)/total('profiles')
                if name=='base':
                    base_score=score
                    prior_correct=row['correct']
                assert row['gains']-row['losses']==row['correct']-prior_correct
                assert row['first_visit_changes']==0
                yield dict(base=base,scope=scope,patch=name,**row,balanced=float(score),delta=float(score-base_score))


if __name__=='__main__':
    obj=json.loads((D/'GATED.json').read_bytes())
    plan=(D/'GATED_PLAN.json').read_bytes()
    assert obj['plan_sha256']==sha256(plan).hexdigest()
    rows=list(summaries(obj['domains'],json.loads(plan)['controls']))
    with (D/'GATED_SUMMARY.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
