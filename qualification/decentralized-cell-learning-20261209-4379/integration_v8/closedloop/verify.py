"""Offline receipt and arithmetic checks. Recompute no historical actions."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import csv,json,argparse

D=Path(__file__).resolve().parent


def verify():
    load=lambda k:json.loads((D/k).read_bytes())
    digest=lambda k:sha256((D/k).read_bytes()).hexdigest()
    r=load('REPORT.json')
    c=load('CHECK.json')
    a=load('RECOVERY.json')
    for name,expected in r['inputs']['pins'].items():assert digest(name)==expected
    assert a['reference_sha256']==digest('REPORT.json') and a['certification_sha256']==digest('CHECK.json')
    total=r['training']['demo_training_tool_calls']
    observations=0
    table=[]
    for split,s in r['reports'].items():
        limits=s['limits']
        total+=limits['reference_tape_preparation_calls']
        assert limits['episodes']==3*limits['profiles'] and limits['max_clean_minimal']<32
        for mode,actors in s['closed'].items():
            for name,x in actors.items():
                total+=x['calls']
                observations+=x['episodes']
                assert x['episodes']==limits['episodes']
                assert x['calls']==x['users']+x['orders']+x['products']
                assert x['strict']+x['early_return']+x['budget_stop']+x['unbound']==x['episodes']
                assert x['strict']<=min(x['exact'],x['complete'])
                assert x['strict']<=limits['strict_loss_forever_possible'] if mode=='lost_forever' else True
                if mode=='clean':
                    summed=Counter()
                    for per in s['clean_by_filter'].values():summed.update(per[name])
                    assert all(x[k]==summed[k] for k in summed)
                if mode!='clean':
                    pairs=s['paired_against_clean'][mode][name]
                    assert sum(pairs.values())==x['episodes']
                    assert pairs['both_success']+pairs['clean_only']==s['closed']['clean'][name]['strict']
                    assert pairs['both_success']+pairs['changed_only']==x['strict']
                table.append(dict(split=split,condition=mode,actor=name,**x))
    assert total==r['actual_tool_calls']
    proof=c['reference_fit']['records']
    assert len(proof)==10
    for row in proof:
        assert min(row['margins_q24'].values())==row['minimum_margin_q24']>0
    repeats=0
    for split,conditions in a['records'].items():
        for mode,actors in conditions.items():
            for name,strata in actors.items():
                expected=r['reports'][split]['closed'][mode][name]
                y=sum(map(Counter,strata.values()),Counter())
                assert y['success']==expected['strict'] and y['tasks']==expected['episodes']
                if mode=='lost_forever':assert y['deferred']==y['tasks'] and y['calls']<=expected['calls']
                else:assert not y['deferred'] and y['calls']==expected['calls']
                repeats+=y['calls']
    return table,dict(closed_episodes=observations,main_calls=total,additional_gate_calls=repeats,
                      minimum_q24_gap=min(row['minimum_margin_q24'] for row in proof))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--write-summary',action='store_true')
    args=p.parse_args()
    table,report=verify()
    if args.write_summary:
        with (D/'SUMMARY.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=table[0],lineterminator='\n')
            writer.writeheader()
            writer.writerows(table)
    else:
        with (D/'SUMMARY.csv').open() as f:
            assert [{k:str(v) for k,v in x.items()} for x in table]==list(csv.DictReader(f))
    print(json.dumps(report,sort_keys=True))
