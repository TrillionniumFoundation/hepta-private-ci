"""Read-only aggregate validation and optional compact table."""
from hashlib import sha256
from pathlib import Path
from fractions import Fraction
import argparse
import json
import csv
D=Path(__file__).resolve().parent


def validate():
    sha=lambda name:sha256((D/name).read_bytes()).hexdigest()
    primary=json.loads((D/'QUOTES.json').read_bytes())
    holdout=json.loads((D/'OVERLAP.json').read_bytes())
    assert holdout['prior_sha256']==sha('QUOTES.json')
    assert holdout['extension_sha256']==sha('OVERLAP_PLAN.json')
    for k,v in primary['pins'].items():assert sha(k)==v
    actual=sum(primary['training_acquisition'].values())
    repeated=sum(holdout['repeated_acquisition'].values())
    table=[]
    for s in ('train','dev','test'):
        block=primary['reports'][s]
        exp=block['diagnostics']
        policies=block['policy']
        groups=block['groups']
        hx=holdout['reports'][s]
        a=hx['totals']
        repeated+=a['prefix_calls']+a['main_product_replays']
        lower=policies['first']['lower_bound']
        assert exp['queries']==9*exp['profiles']==a['eligible_queries']
        assert exp['queries']==sum(groups[k]['queries'] for k in ('empty','no_hit','all_hit','opportunity'))
        assert exp['answer']==groups['all_hit']['queries']+groups['opportunity']['queries']
        assert lower==exp['answer']+groups['no_hit']['fresh_lower']
        assert lower<=Fraction(*exp['uniform_cost'])<=exp['maximum']<=exp['candidates']
        assert a['total_possible_gain']==policies['count_cheapest']['product_calls']-lower
        assert a['distinct_known']==a['distinct_lower']<=a['distinct_static']
        m=a['profiles_with_possible_gain']
        assert Fraction(*hx['minimum_two_sided_without_losses'])==min(Fraction(1),Fraction(2,1<<m))
        for mode,z in policies.items():
            actual+=z['total_calls']
            assert z['product_calls']+z['prefix_calls']==z['total_calls']
            assert z['queries']==z['strict']==exp['queries']
            assert z['product_calls']==z['lower_bound']+z['gap'] and z['gap']>=0
            assert z['product_calls']==sum(groups[k]['costs'][mode] for k in ('empty','no_hit','all_hit','opportunity'))
            if mode not in ('local_profile','fixed_snapshot','snapshot_and_local'):assert z['lower_bound']==lower
            q=z['paired_against_count_cheapest']
            assert q['profile_wins']+q['profile_losses']+q['profile_ties']==exp['profiles']
            assert q['total_saved']==policies['count_cheapest']['product_calls']-z['product_calls']
            assert q['conditional_two_sided'][1]==1<<exp['profiles']
            table.append(dict(split=s,method=mode,queries=z['queries'],strict=z['strict'],
                prefix=z['prefix_calls'],products=z['product_calls'],all_calls=z['total_calls'],
                product_lower=z['lower_bound'],gap=z['gap'],saved=q['total_saved'],
                wins=q['profile_wins'],ties=q['profile_ties'],losses=q['profile_losses'],
                lower95=q['percentile_95'][0],upper95=q['percentile_95'][1],
                signflip=float(Fraction(*q['conditional_two_sided']))))
    assert actual==primary['total_calls'] and repeated==holdout['calls']
    return table,dict(policies=len(table)//3,main_calls=actual,overlap_recheck_calls=repeated)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--write-summary',action='store_true')
    args=parser.parse_args()
    table,totals=validate()
    if args.write_summary:
        with (D/'SUMMARY.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=table[0],lineterminator='\n')
            w.writeheader()
            w.writerows(table)
    else:
        with (D/'SUMMARY.csv').open() as f:assert list(csv.DictReader(f))==[{k:str(v) for k,v in z.items()} for z in table]
    print(json.dumps(totals,sort_keys=True))
