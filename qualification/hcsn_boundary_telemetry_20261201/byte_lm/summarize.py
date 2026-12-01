"""Aggregate estimates from sealed bytes and separately measured training clocks."""
import argparse
import json
import statistics
from pathlib import Path
from experiment import ARMS,SEEDS,sha,store


def report(root):
    tests=json.loads((root/'test.json').read_text())
    assert len(tests['models'])==15
    seal=json.loads((root/'validation_seal.json').read_text())
    assert tests['validation_seal_sha256']==sha(root/'validation_seal.json')
    by_arm={}
    for arm in ARMS:
        runs=[]
        for seed in SEEDS:
            record=json.loads((root/'runs'/f'{seed}-{arm}.json').read_bytes())
            assert sha(root/'runs'/f'{seed}-{arm}.json')==seal['workers'][f'{seed}-{arm}.json']
            test=next(r for r in tests['models'] if r['arm']==arm and r['seed']==seed)
            budgets={}
            for key,step in record['selected'].items():
                endpoint=test['checkpoints'][str(step)]
                clock=next(r for r in record['fit_records'] if r['step']==step)
                budgets[key]=dict(step=step,trained_byte_targets=step*512,train_wall=clock['fit_seconds'],
                                  train_cpu=clock['fit_cpu_seconds'],dev_bpc=record['validation_bpc'][str(step)],**endpoint)
            runs.append(dict(seed=seed,budgets=budgets,cold_worker_seconds=record['total_worker_wall_seconds'],
                             peak_worker_kib=record['process_peak_kib']))
        mean={}
        for key in runs[0]['budgets']:
            mean[key]={k:statistics.mean(r['budgets'][key][k] for r in runs)
                       for k in ('train_wall','train_cpu','trained_byte_targets','dev_bpc','test_bpc',
                                 'novel_full_string_bpc','supplied_32_bytes_novel_bpc')}
        by_arm[arm]=dict(seeds=runs,means=mean)
    return dict(arms=by_arm,target_coverage=tests['split'],source_hashes=seal['source_hashes'],
                full_count_baselines=json.loads((root/'counts.json').read_bytes()) if (root/'counts.json').exists() else None)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args()
    store(a.root/'summary.json',report(a.root))
