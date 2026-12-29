"""Freeze -> train/seal -> fresh evaluate; no test-driven candidate selection."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import time
import numpy as np

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(BASE.parent / 'stem_aliasing'))
from diagnostic import TorchStem, SOURCES
from checks import check_adapter
from models import (fit_head, grammar, mechanism_states, predictions, queries,
                    read_features, scores, source_stem_features, train_gate)
from streams import data_identity, training_stream


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    data = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n'
    if len(data.encode()) > 512000:
        raise ValueError('public artifact exceeds blob budget')
    with path.open('x') as stream:
        stream.write(data)


def now():
    return datetime.now(timezone.utc).isoformat()


def freeze():
    names = ['PLAN.json', 'CONTRACT.md', 'NATIVE_ABI.json', 'adapter.py', 'streams.py',
             'models.py', 'checks.py', 'run.py', 'evaluation.py', 'replay.py']
    files = [BASE / n for n in names] + sorted((BASE / 'source_review').glob('*'))
    files += [ROOT / p for p in SOURCES] + [BASE.parent / 'stem_aliasing/diagnostic.py']
    report = dict(schema='hepta.memory-hold.preexecution-freeze.v1', created_utc=now(),
        source_sha256={str(p.relative_to(ROOT)): sha(p) for p in files},
        test_streams_generated=0, choices='Methods, seeds, horizons and optimizer fixed before evaluation.')
    write(BASE / 'PREEXECUTION_FREEZE.json', report)
    return dict(freeze_sha256=sha(BASE / 'PREEXECUTION_FREEZE.json'), files=len(files))


def check_freeze():
    value = json.loads((BASE / 'PREEXECUTION_FREEZE.json').read_text())
    for path, expected in value['source_sha256'].items():
        if sha(ROOT / path) != expected:
            raise ValueError('frozen source changed: ' + path)
    return sha(BASE / 'PREEXECUTION_FREEZE.json')


def train(plan):
    frozen, started, clock = check_freeze(), now(), time.perf_counter()
    x, lengths, y, hidden_kind = training_stream(plan)
    gate = train_gate(x, lengths, y, plan['training'])
    states = mechanism_states(x, lengths, gate, plan['input_contract'])
    query = queries(x, lengths)
    stem = TorchStem()
    direct = source_stem_features(stem, x, lengths, plan['execution']['evaluation_chunk_tokens'])
    p = plan['training']
    heads = dict(
        hard=fit_head(read_features(states['hard'], query), y, p['head_refit_ridge_per_example']),
        oracle=fit_head(read_features(states['oracle'], query), y, p['head_refit_ridge_per_example']),
        temporal=fit_head(grammar(states['temporal'], query), y, p['baseline_ridge_per_example']),
        direct=fit_head(grammar(direct, query), y, p['baseline_ridge_per_example']),
        query=fit_head(grammar(x[np.arange(len(x)), lengths - 1], query), y, p['baseline_ridge_per_example']))
    artifact = dict(schema='hepta.memory-hold.training-artifact.v1', gate=gate, heads=heads,
        freeze_sha256=frozen, input=data_identity(x, lengths, y), source_consumer_receipt=stem.receipt,
        no_event_kind_supervision=True, test_streams_generated=0)
    pred = predictions(states, x, lengths, artifact, direct)
    artifact['training_scores'] = {k: scores(v, y) for k, v in pred.items()}
    mask = hidden_kind >= 0
    artifact['postfit_training_gate_diagnostic'] = dict(
        false_positives=int((states['gates'] & (hidden_kind != 1) & mask).sum()),
        false_negatives=int((~states['gates'] & (hidden_kind == 1)).sum()),
        smallest_absolute_logit=float(np.min(np.abs(states['logits'][mask]))))
    write(BASE / 'TRAINED_MODEL.json', artifact)
    seal = dict(schema='hepta.memory-hold.training-seal.v1', started_utc=started,
        sealed_utc=now(), freeze_sha256=frozen, model_sha256=sha(BASE / 'TRAINED_MODEL.json'),
        elapsed_seconds=time.perf_counter() - clock, test_streams_generated=0,
        python=platform.python_version(), numpy=np.__version__, torch=gate['torch_version'],
        cpu_threads=1, device='cpu', process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        training_input=artifact['input'], adapter_checks=check_adapter())
    write(BASE / 'TRAINING_SEAL.json', seal)
    stem.temporary.cleanup()
    return seal


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['freeze', 'check', 'train', 'evaluate'])
    args = parser.parse_args()
    plan = json.loads((BASE / 'PLAN.json').read_text())
    if args.stage == 'freeze':
        value = freeze()
    elif args.stage == 'check':
        value = check_adapter()
    elif args.stage == 'train':
        value = train(plan)
    else:
        from evaluation import evaluate
        value = evaluate(plan)
    print(json.dumps(value, indent=2, sort_keys=True))
