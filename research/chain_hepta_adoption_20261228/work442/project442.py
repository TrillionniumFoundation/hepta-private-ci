"""Make the small fixed comparison baseline without importing the model or reading the book."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent

def material(path,pin):
    content=path.read_bytes()
    if sha256(content).hexdigest()!=pin:
        raise ValueError("pinned upstream summary")
    return json.loads(content)

def main(aggregate,support):
    original=material(aggregate,"ebdcdec6443f5ea84cd94a5f6db8dfbfbf865d75a6e6cf63ccb701d87df15618")
    proof=material(support,"07d1477aa898f819eb95095989c1f086218fb42216d1502a7cb8ea8aadfe99ed")
    item=original['runs'][0]
    d=item['training']
    if (d['arm'],d['seed'],d['parameters'])!=("default_mean",2931,25088):
        raise ValueError("fixed default arm")
    test=d['test']
    ref=dict(aggregate_sha=sha256(aggregate.read_bytes()).hexdigest(),
             selection=d["selected_step"],config=item["profile_configuration"]["configuration_sha256"],
             validation=[[v['step'],v['validation']['nll_nats_per_byte']] for v in d['validation_history']],
             train=[[v['step'],v['train_objective_nats'],v['pre_clip_gradient_norm']] for v in d['validation_history'][1:]],
             nll=test['nll_nats_per_byte'],risk=test['chunk_entropic_risk_nats'],
             checkpoint=d['checkpoint_sha256'])
    main=proof['main']
    tape=dict(n=main['n_windows'],distinct=main['distinct_windows'],starts=main['starts'],
              exposure=main['visit_histogram'],prefixes=[v['starts'] for v in main['selected_prefixes']],
              locations=proof['gru_observed'][1]['location_digest'])
    return dict(historical=ref,expected_windows=tape,chapter_bytes=[d['bytes'] for d in original['source']['chapters']])

if __name__=='__main__':
    default=[BASE/'local420/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/results/MEMORY_AGGREGATE.json',
             BASE/'work438/results438.json']
    print(json.dumps(main(*(list(map(Path,sys.argv[1:])) or default)),indent=2,sort_keys=True))
