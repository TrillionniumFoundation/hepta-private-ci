"""Causal event-order replay of cached public demonstrations; no live user stream."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
import numpy as np

ROOT = Path(__file__).resolve().parent
Q = 1 << 24
SEEDS = (7, 19, 41, 73, 101)
BLOCKS = ((0, 16), (16, 32), (32, 48), (48, 60))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def reference(x, indices, targets):
    design = x[np.asarray(indices)]
    rhs = np.eye(60)[np.asarray(targets)]
    a = design.T @ design + 4 * np.eye(64)
    return np.linalg.solve(a, design.T @ rhs), np.linalg.solve(a, np.eye(64))


class Learner:
    def __init__(self, x, indices, targets):
        self.indices, self.targets = list(indices), list(targets)
        self.w, self.p = reference(x, self.indices, self.targets)
        self.update_ns = 0
        self.check_ns = 0
        self.maximum_coefficient_discrepancy = 0.0
        self.minimum_denominator = None
        self.wrong_admissions = 0

    def update(self, x, i, target, truth):
        tick = time.perf_counter_ns()
        z = x[i]
        v = self.p @ z
        denominator = float(1 + z @ v)
        if not np.isfinite(denominator) or denominator <= 0:
            raise ValueError('RLS denominator is not finite and positive')
        residual = np.eye(60)[target] - z @ self.w
        self.w += np.outer(v / denominator, residual)
        self.p -= np.outer(v, v) / denominator
        self.indices.append(int(i))
        self.targets.append(int(target))
        self.wrong_admissions += int(target != truth)
        self.minimum_denominator = denominator if self.minimum_denominator is None else min(self.minimum_denominator, denominator)
        self.update_ns += time.perf_counter_ns() - tick

    def check(self, x):
        tick = time.perf_counter_ns()
        expected, _ = reference(x, self.indices, self.targets)
        difference = float(np.max(np.abs(expected - self.w)))
        self.maximum_coefficient_discrepancy = max(difference, self.maximum_coefficient_discrepancy)
        self.check_ns += time.perf_counter_ns() - tick
        if difference > 1e-9 or not np.isfinite(difference):
            raise ValueError(f'RLS reference discrepancy {difference}')
        return expected


def majority(proposals):
    valid = [int(v) for v in proposals if 0 <= v < 60]
    if not valid:
        return None
    return max(dict.fromkeys(valid), key=lambda value: valid.count(value))


def native_check(binary, mode, learner, data, provenance, xq, x, out):
    tick = time.perf_counter_ns()
    dev = np.flatnonzero(data['split'] == 1)
    heads = []
    for block, (lo, hi) in enumerate(BLOCKS):
        head = {
            'encoder_digest': digest([provenance['encoder_source'], provenance['feature_axes']]),
            'feature_schema_digest': digest(['MASSIVE-m-frozen-PCA', 63]),
            'normalization_digest': digest(['int8/31 -> Q24 nearest even', 1]),
            'target_units_digest': digest('one-hot action utility in common score units'),
            'generation': 1, 'feature_width': 63,
            'action_ids': data['action_ids'][lo:hi].tolist(), 'lambda': 4.0,
            'prior_parameters': [0.0] * ((hi-lo)*64),
            'cell_id': f'online-{mode}-block-{block}',
            'template_weights_q24': [0] * (63*(hi-lo+2)),
            'template_bias_q24': [0] * (hi-lo+2), 'abstain_threshold_q24': 0,
            'shards': []}
        for language in range(10):
            shard = []
            for i, target in zip(learner.indices, learner.targets):
                if data['language'][i] != language:
                    continue
                shard.append({
                    'sample_id': digest([provenance['panel_sha256'], int(data['source_id'][i]),
                                         str(data['locales'][language])]),
                    'features_q24': xq[i, :-1].tolist(),
                    'targets_q24': [Q*int(target == action) for action in range(lo, hi)]})
            if shard:
                head['shards'].append(shard)
        heads.append(head)
    request = json.dumps({'heads': heads, 'query_features_q24': xq[dev, :-1].tolist()}, separators=(',', ':')).encode()
    prepared_ns = time.perf_counter_ns() - tick
    tick = time.perf_counter_ns()
    process = subprocess.run([str(binary)], input=request, capture_output=True, timeout=60, check=False)
    process_ns = time.perf_counter_ns() - tick
    tick = time.perf_counter_ns()
    record = {'mode': mode, 'request_sha256': hashlib.sha256(request).hexdigest(),
              'request_bytes': len(request), 'reply_bytes': len(process.stdout),
              'preparation_ns': prepared_ns, 'process_ns': process_ns,
              'returncode': process.returncode, 'stderr': process.stderr.decode(errors='replace')}
    if process.returncode:
        record['status'] = 'refused'
        record['stdout'] = process.stdout.decode(errors='replace')
        write(out/f'native_{mode}_failure.json', record)
        return record
    reply = json.loads(process.stdout)
    record['parse_ns'] = time.perf_counter_ns() - tick
    (out/f'native_{mode}.json.gz').write_bytes(gzip.compress(process.stdout, mtime=0))
    if len(reply['heads']) != 4 or reply['encoder_invocations'] != len(dev) or reply['head_evaluations'] != 4*len(dev):
        raise ValueError('Unexpected native head or actual execution counts')
    tick = time.perf_counter_ns()
    expected, _ = reference(x, learner.indices, learner.targets)
    maximum_error, all_scores = 0.0, []
    for head, (lo, hi) in zip(reply['heads'], BLOCKS):
        actual = np.asarray(head['parameters_f64']).reshape(hi-lo, 64).T
        maximum_error = max(maximum_error, float(np.max(np.abs(expected[:,lo:hi]-actual))))
        weights = np.asarray(head['weights_q24'], dtype=object).reshape(hi-lo+2, 63)[:hi-lo]
        biases = np.asarray(head['bias_q24'], dtype=object)[:hi-lo]
        accumulator = xq[dev,:-1].astype(object) @ weights.T + biases*Q
        reference_scores = np.sign(accumulator)*(np.abs(accumulator)//Q)
        measured = np.asarray(head['query_action_scores_q24'], dtype=object)
        if not np.array_equal(reference_scores, measured):
            raise ValueError('Independent native integer score mismatch')
        all_scores.append(np.asarray(measured, dtype=np.int64))
    scores = np.column_stack(all_scores)
    if maximum_error > 1e-9:
        raise ValueError('Native coefficient mismatch')
    record.update(status='passed', maximum_parameter_difference=maximum_error,
                  native_development_correct=int(np.sum(scores.argmax(axis=1)==data['labels'][dev])),
                  development_n=int(len(dev)), encoder_invocations=reply['encoder_invocations'],
                  head_evaluations=reply['head_evaluations'], qualification_ns=time.perf_counter_ns()-tick)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--native-binary', required=True, type=Path)
    parser.add_argument('--out', type=Path, default=ROOT/'results/online')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    binary_digest = hashlib.sha256(args.native_binary.read_bytes()).hexdigest()
    validation = json.loads((ROOT/'native_batch_validation/manifest.json').read_text())
    expected_binary = next(row['sha256'] for row in validation['binaries'] if row['name']=='head_ridge_batch')
    if binary_digest != expected_binary:
        raise ValueError('Native executable differs from the retained validated build')
    data = dict(np.load(ROOT/'massive_fixture.npz', allow_pickle=False))
    provenance = json.loads((ROOT/'fixture_provenance.json').read_text())
    xq = np.column_stack([np.rint(data['features_int8'].astype(float)/31*Q).astype(np.int64), np.full(len(data['labels']),Q)])
    x = xq.astype(float)/Q
    initial = np.flatnonzero((data['split']==0)&(data['support']!=0))
    replay = np.flatnonzero((data['split']==2)&~data['repeated'])
    cluster_ids = np.unique(data['source_id'][replay])
    assert not set(data['source_id'][initial]) & set(cluster_ids)
    cluster_rows = {int(k):replay[data['source_id'][replay]==k] for k in cluster_ids}
    baseline, _ = reference(x, initial, data['labels'][initial])
    input_ns = time.perf_counter_ns()-started
    records, native = [], []
    for seed in SEEDS:
        tick = time.perf_counter_ns()
        order = np.random.default_rng(seed).permutation(cluster_ids)
        models = {mode:Learner(x,initial,data['labels'][initial]) for mode in ('validated','unvalidated')}
        trace = []
        for position, cluster_id in enumerate(order):
            rows = cluster_rows[int(cluster_id)]
            predictions = {'frozen':(x[rows]@baseline).argmax(axis=1).tolist()}
            predictions.update({mode:(x[rows]@model.w).argmax(axis=1).tolist() for mode,model in models.items()})
            # Release this entire cluster's outcomes only after all its predictions.
            truth = data['labels'][rows]
            before = {mode:len(model.indices) for mode,model in models.items()}
            for i, label in zip(rows,truth):
                proposals = data['teachers'][i]
                if np.any(proposals==label):
                    models['validated'].update(x,int(i),int(label),int(label))
                selected = majority(proposals)
                if selected is not None:
                    models['unvalidated'].update(x,int(i),selected,int(label))
            trace.append({'source_id':int(cluster_id),'rows':rows.tolist(),'truth':truth.tolist(),
                          'predictions_before_feedback':predictions,'training_rows_before':before,
                          'training_rows_after':{mode:len(model.indices) for mode,model in models.items()}})
            if (position+1)%32==0:
                for model in models.values(): model.check(x)
        for model in models.values(): model.check(x)
        record = {'seed':seed,'cluster_count':len(trace),'instances':int(len(replay)),
                  'replay_and_validation_ns':time.perf_counter_ns()-tick,'methods':{}}
        for mode in ('frozen','validated','unvalidated'):
            counts = [sum(p==y for p,y in zip(event['predictions_before_feedback'][mode],event['truth'])) for event in trace]
            result = {'pre_feedback_correct':sum(counts),
                      'equal_cluster_accuracy':float(np.mean([c/len(event['rows']) for c,event in zip(counts,trace)]))}
            if mode!='frozen':
                model=models[mode]
                result.update(admitted_after_initial=len(model.indices)-len(initial),
                              wrong_admissions=model.wrong_admissions, update_ns=model.update_ns,
                              batch_check_ns=model.check_ns, maximum_coefficient_discrepancy=model.maximum_coefficient_discrepancy,
                              minimum_rls_denominator=model.minimum_denominator)
            record['methods'][mode]=result
        records.append(record)
        (args.out/f'events_seed_{seed}.json.gz').write_bytes(gzip.compress(json.dumps(trace,separators=(',', ':')).encode(),mtime=0))
        if seed==41:
            native=[native_check(args.native_binary,mode,model,data,provenance,xq,x,args.out) for mode,model in models.items()]
    result={'schema':'hepta.public-prequential-replay.v1','status':'completed',
            'fixture_sha256':hashlib.sha256((ROOT/'massive_fixture.npz').read_bytes()).hexdigest(),
            'runner_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'protocol_sha256':hashlib.sha256((ROOT/'ONLINE_PROTOCOL.md').read_bytes()).hexdigest(),
            'native_binary_sha256':binary_digest,
            'initial_training_rows':int(len(initial)),'input_preparation_ns':input_ns,
            'runs':records,'native':native,'all_native_passed':all(x['status']=='passed' for x in native),
            'wall_through_result_assembly_ns':time.perf_counter_ns()-started,
            'scope':'Historical clustered prequential simulation; idealized benchmark validator; cached teachers/features; no live users, fresh hidden test, production adoption or BP speed comparison.'}
    write(args.out/'RESULT.json',result)
    print(json.dumps({'runs':[{ 'seed':r['seed'],'correct':{k:v['pre_feedback_correct'] for k,v in r['methods'].items()}} for r in records],
                      'native':native,'result':str(args.out/'RESULT.json')}))


if __name__=='__main__':
    main()
