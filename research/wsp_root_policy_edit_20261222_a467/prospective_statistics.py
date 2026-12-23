"""Frozen root comparisons and paired inference for a complete epoch only."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import time
START = time.monotonic()
import resource
import signal
import sys
import traceback
from pathlib import Path
from fractions import Fraction as F
import prospective_common as c
import bootstrap_pmf as b
import root_eval


def descriptive(rows):
    result = {}
    for law in b.LAWS:
        result[law] = {}
        arms = list(rows[0]['laws'][law])
        risks = {}
        for arm in arms:
            pmfs = [{F(x['payoff']):F(x['mass']) for x in row['laws'][law][arm]['pmf']} for row in rows]
            risks[arm] = b.exact_tail(pmfs,[1]*len(rows))
        for arm in arms:
            values = [row['laws'][law][arm] for row in rows]
            record = dict(mean_utility=root_eval.record_mean([F(x['value']) for x in values]),
                pooled_CVaR95=root_eval.record_mean([risks[arm]]),
                mean_per_world_CVaR95=root_eval.record_mean([F(x['cvar95']) for x in values]),
                mean_calls=root_eval.record_mean([F(x['calls']) for x in values]),comparisons={})
            for base in dict.fromkeys(('e6','r3',b.ADAM,'C_own')):
                old = [row['laws'][law][base] for row in rows]
                gains = [F(a['value'])-F(z['value']) for a,z in zip(values,old)]
                record['comparisons'][base] = dict(mean_gain=root_eval.record_mean(gains),
                    negative_roots=sum(x<0 for x in gains),positive_roots=sum(x>0 for x in gains),
                    zero_roots=sum(x==0 for x in gains),worst_root_gain=str(min(gains)),
                    pooled_CVaR95_delta=root_eval.record_mean([risks[arm]-risks[base]]),
                    mean_calls_delta=root_eval.record_mean([F(a['calls'])-F(z['calls']) for a,z in zip(values,old)]),
                    per_world_CVaR95_increases=sum(F(a['cvar95'])>F(z['cvar95']) for a,z in zip(values,old)))
            record['root_gate_both_E6_R3'] = sum(F(row['laws'][law][arm]['value']) >= max(
                F(row['laws'][law][base]['value']) for base in ('e6','r3')) for row in rows)
            record['first_divergence'] = {key:root_eval.record_mean([F(x[key]) for x in values])
                for key in ('terminal_first','continuation_first','first_mass','terminal_advantage','continuation_advantage')}
            result[law][arm] = record
    return result


def main():
    c.limits()
    protocol_path = Path(sys.argv[1]).resolve()
    p = c.load(protocol_path)
    assert c.pin(c.read(protocol_path))['sha256'] == sys.argv[2]
    for name, expected in p['code_files'].items():
        c.read(Path(__file__).resolve().parent/name,expected)
    assert sys.version == p['runtime']['python'] and b.np.__version__ == p['runtime']['numpy']
    root = Path(p['output_root']).resolve()
    index = c.load(root/'ALL_EVALUATIONS.json')
    assert index['complete'] and len(index['records']) == p['sample']['worlds']
    assert index['protocol'] == c.pin(c.read(protocol_path))
    rows = [c.load(root/record['file'],record) for record in index['records']]
    rows.sort(key=lambda row:(row['split'],row['name']))
    assert len({row['name'] for row in rows}) == len(rows)
    result = dict(schema='hepta-neuron-confirmation-statistics-v1',completed=False,
        worlds=len(rows),mode=p['mode'],protocol=index['protocol'],
        candidate_reselection=False,production_adoption=False,
        entropy_calls=0,parameter_updates=0,Actor_predict_calls=0)
    try:
        draws, receipt = b.bootstrap(rows)
        result['bootstrap'] = receipt
        result['inference'] = b.intervals(draws,receipt,len(rows))
        result['descriptive'] = descriptive(rows)
        result['stratified_descriptive'] = {split:descriptive([row for row in rows if row['split']==split])
                                            for split in ('iid','ood')}
        result['bootstrap_draws'] = c.create(root,'BOOTSTRAP_DRAWS.f64le.gz',
            draws.astype('<f8').tobytes(order='C'),binary=True)
        result['completed'] = True
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        result.update(CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-START,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            full_PMF_tail_recomputations=80000 if result['completed'] else None)
        c.create(root,'STATISTICS_RESULT.json',result)
    print(c.encoded({k:result[k] for k in ('completed','worlds','CPU_seconds','wall_seconds')}).decode(),end='',flush=True)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    sys.exit(main())
