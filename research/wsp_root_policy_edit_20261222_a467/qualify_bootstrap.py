"""Fixed development144 qualification of inference mechanics, not confirmation."""
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import time
import resource
from fractions import Fraction as F
import common as c
import bootstrap_pmf as b


def main():
    wall, cpu = time.monotonic(), time.process_time()
    c.bounds(120, 180)
    rows, inputs = [], {}
    for path in sorted((c.HERE/'audit_v1/worlds').glob('*.json.gz')):
        old = c.load(path)
        if old['split'] not in ('iid', 'ood'):
            continue
        inputs[str(path.relative_to(c.HERE))] = c.pin(path.read_bytes())
        row = dict(name=old['name'] if 'name' in old else path.stem, split=old['split'], laws={})
        for law in b.LAWS:
            row['laws'][law] = {}
            for arm in (b.PRIMARY, b.ADAM, 'e6'):
                value = old['laws'][law][arm]
                row['laws'][law][arm] = dict(value=value['value'], calls=value['calls'],
                    pmf=value['payoff'])
        rows.append(row)
    rows.sort(key=lambda row: (row['split'], row['name']))
    assert len(rows) == 144
    out = c.HERE/'bootstrap_qualification_v1'
    c.save(out/'INPUTS.json', dict(files=inputs,
        source={name:c.pin((c.HERE/name).read_bytes()) for name in ('bootstrap_pmf.py', 'qualify_bootstrap.py')},
        new_worlds=0, new_entropy=0, model_updates=0, scope='same fixed development144; no claim of independent evidence'))
    draws, receipt = b.bootstrap(rows)
    inference = b.intervals(draws, receipt, len(rows))
    result = dict(schema='hepta-neuron-bootstrap-qualification-v1', completed=True,
        development_worlds=144, new_worlds=0, new_entropy=0, model_updates=0,
        draw_rows=draws.shape[0], full_PMF_tail_recomputations=draws.shape[0]*4,
        actual_Actor_predict_calls=0, receipt=receipt, inference=inference,
        CPU_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        population_inference_claim=False, candidate_reselection=False)
    c.save(out/'DRAWS.f64le.gz', draws.astype('<f8').tobytes(order='C'))
    c.save(out/'RESULT.json.gz', result)
    c.save(c.HERE/'BOOTSTRAP_QUALIFICATION_RECEIPT.json', {key: result[key] for key in
        ('schema','completed','development_worlds','new_worlds','new_entropy','model_updates',
         'draw_rows','full_PMF_tail_recomputations','actual_Actor_predict_calls','CPU_seconds',
         'wall_seconds','peak_rss_kib','population_inference_claim','candidate_reselection')})
    print({key: result[key] for key in ('completed','draw_rows','CPU_seconds','wall_seconds')}, flush=True)


if __name__ == '__main__':
    main()
