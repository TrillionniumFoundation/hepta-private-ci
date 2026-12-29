"""Independent read-only verification of the first frozen natural-text archive.

Uses NumPy and the standard library; never imports the training implementation,
loads arbitrary pickle globals, executes neural forwards, or retrains a model.
The restricted state reader only reconstructs retained CPU tensor storage.
"""
import argparse
import bisect
import collections
import hashlib
import io
import json
import math
from pathlib import Path
import pickle
import re
import sys
import time
import zipfile
import numpy as np

ARCHIVE_SHA = '08f9763ef352b8782e097a82e6073fc975c79ab9102916e1d13d325b890fbd85'
ARCHIVE_BYTES = 8595331
RESULTS_SHA = 'ac6d74d2495af39cc131191e8f87ce48470a4251c3c59e3cf79dd2ed9f04ebdb'
SOURCE_SHA = '01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e'
SEEDS = (2941, 2942, 2943, 2944)
LAMBDAS = (1e-6, 1e-4, .01, 1., 100.)
SOURCE_PINS = {
    'runner/run_text_comparison.py': '6488f7c285e2e64b54a862a4570d083148da3d24550d942f7b7d5028f754629a',
    'runner/ridge_readout.py': '8f5cf6a89707ae74bdcee3520ee42678358ab8cd77d38e83b7999e1be7d693a4',
    'runner/test_ridge_readout.py': '96d940360f6055a69ccbfe58acd8e4534d3cd83c299231217ec08663d42c1fab',
    'protocol/PROTOCOL.md': '2b8e969c69689c908aba8d60bb1b3eb847ccf3219955e1f4ffba0f5c4982a2a8',
    'protocol/build_cloud_wrapper.py': '5e0b2fc058d36912d703a41351d1460080c8df3066b0c95ecbafcc39cd2c12e1',
    'protocol/SOURCE_PINS.json': '31891b7c56b28ad771e0e4406ff30e3b6e4ffd1d30600472f056c674bcc2d9d3',
    'repo/tools/hcsn/direct_stem_20261227/upstream/model.py': '3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3',
    'repo/tools/hcsn/direct_stem_20261227/upstream/config.py': '82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e',
    'repo/research/ndu_portfolio_continuation_20261229/natural_inputs/corpus.py': '62eddb7af667ad14783b1a55980739dfb5e336128d7ecf241d21435043fa2285',
    'repo/research/ndu_portfolio_continuation_20261229/natural_inputs/text_models.py': 'a2f3f7593ef6db19eb5e5da38350c163e1d6111eb28fdd8ff3ddebe044b5d699',
}


def sha(value):
    return hashlib.sha256(value).hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def npz(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as obj:
        return {name: obj[name].copy() for name in obj.files}


def digest_arrays(*arrays):
    h = hashlib.sha256()
    for arr in arrays:
        h.update(json.dumps([str(arr.dtype), list(arr.shape)], separators=(',', ':')).encode())
        h.update(arr.tobytes(order='C'))
    return h.hexdigest()


class StorageKind:
    def __init__(self, dtype):
        self.dtype = np.dtype(dtype)


class TensorStorage:
    def __init__(self, raw, dtype, count):
        self.raw, self.dtype, self.count = raw, dtype, count


def rebuild_tensor(storage, offset, size, stride, requires_grad=False, hooks=None, metadata=None):
    require(isinstance(storage, TensorStorage), 'unsupported tensor storage')
    require(requires_grad is False, 'state_dict unexpectedly requires gradients')
    require(not hooks and metadata in (None, {}), 'unexpected tensor metadata or hooks')
    require(isinstance(offset, int) and offset >= 0, 'negative storage offset')
    require(len(size) == len(stride), 'shape/stride mismatch')
    require(all(isinstance(v, int) and v >= 0 for v in (*size, *stride)), 'invalid shape/stride')
    maximum = offset + sum((n - 1) * s for n, s in zip(size, stride) if n)
    require(maximum < storage.count or math.prod(size) == 0, 'tensor storage bounds')
    arr = np.ndarray(tuple(size), dtype=storage.dtype, buffer=storage.raw,
                     offset=offset * storage.dtype.itemsize,
                     strides=tuple(s * storage.dtype.itemsize for s in stride)).copy(order='C')
    require(np.isfinite(arr).all(), 'nonfinite retained tensor')
    return arr


class RestrictedStateReader(pickle.Unpickler):
    KINDS = {'FloatStorage': '<f4', 'DoubleStorage': '<f8', 'HalfStorage': '<f2',
             'LongStorage': '<i8', 'IntStorage': '<i4', 'ByteStorage': 'u1',
             'BoolStorage': '?'}

    def __init__(self, stream, archive, prefix):
        super().__init__(stream)
        self.archive, self.prefix = archive, prefix
        self.storage_cache = {}

    def find_class(self, module, name):
        if (module, name) == ('collections', 'OrderedDict'):
            return collections.OrderedDict
        if module == 'torch._utils' and name in ('_rebuild_tensor_v2', '_rebuild_tensor'):
            return rebuild_tensor
        if module == 'torch' and name in self.KINDS:
            return StorageKind(self.KINDS[name])
        raise pickle.UnpicklingError('unapproved pickle global: ' + module + '.' + name)

    def persistent_load(self, pid):
        require(isinstance(pid, tuple) and len(pid) == 5 and pid[0] == 'storage', 'persistent storage schema')
        _, kind, key, location, count = pid
        require(isinstance(kind, StorageKind) and location == 'cpu', 'only declared CPU numeric storage')
        require(isinstance(key, str) and re.fullmatch('[0-9]+', key), 'invalid storage key')
        require(isinstance(count, int) and 0 <= count <= 1000000, 'bounded storage size')
        if key not in self.storage_cache:
            raw = self.archive.read(self.prefix + 'data/' + key)
            require(len(raw) == count * kind.dtype.itemsize, 'storage byte count mismatch')
            self.storage_cache[key] = TensorStorage(raw, kind.dtype, count)
        storage = self.storage_cache[key]
        require(storage.count == count and storage.dtype == kind.dtype, 'conflicting storage identity')
        return storage


def checkpoint_hash(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as inner:
        picks = [name for name in inner.namelist() if name.endswith('/data.pkl')]
        require(len(picks) == 1, 'single tensor pickle expected')
        prefix = picks[0][:-len('data.pkl')]
        require(inner.read(prefix + 'byteorder') == b'little', 'only retained little-endian tensor format')
        state = RestrictedStateReader(io.BytesIO(inner.read(picks[0])), inner, prefix).load()
        require(isinstance(state, collections.OrderedDict), 'state_dict mapping expected')
        h = hashlib.sha256()
        for name, array in sorted(state.items()):
            require(isinstance(name, str) and isinstance(array, np.ndarray), 'state entry is not a numeric tensor')
            h.update(json.dumps([name, str(array.dtype), list(array.shape)], separators=(',', ':')).encode())
            h.update(array.tobytes(order='C'))
        return {'state_sha256': h.hexdigest(), 'tensor_count': len(state),
                'stored_state_elements': sum(x.size for x in state.values())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    begin = time.perf_counter()
    report = {'schema': 'hepta.natural-text-retention-independent-verification.v1',
              'archive_sha256': ARCHIVE_SHA, 'checks': [], 'failures': [],
              'scope': 'artifact and source identity, independent numeric target replay and restricted tensor-byte hashing; no neural forward re-execution or training',
              'neural_training_repeated': False, 'neural_forward_repeated': False,
              'new_alpha': 0, 'adoption_changed': False,
              'verifier_sha256': sha(Path(__file__).read_bytes()),
              'environment': {'python': sys.version, 'numpy': np.__version__}}

    def check(name, function):
        try:
            value = function()
            report['checks'].append({'name': name, 'passed': True, 'evidence': value})
            return value
        except Exception as error:
            record = {'name': name, 'passed': False, 'error_type': type(error).__name__, 'message': str(error)}
            report['checks'].append(record)
            report['failures'].append(record)
            return None

    raw = Path(args.archive).read_bytes()
    require(len(raw) == ARCHIVE_BYTES and sha(raw) == ARCHIVE_SHA, 'fixed archive identity')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        m = json.loads(z.read('MANIFEST.json'))
        result_bytes = z.read('run/RESULTS.json')
        require(sha(result_bytes) == RESULTS_SHA, 'fixed results identity')
        r = json.loads(result_bytes)
        source = z.read('private_data/pg11.txt')
        require(len(source) == 174311 and sha(source) == SOURCE_SHA, 'fixed public source identity')

        def archive_check():
            require(len(z.namelist()) == 90 and len(set(z.namelist())) == 90, 'member count or duplicates')
            require(set(z.namelist()) == {'MANIFEST.json'} | set(m['retained_files']), 'complete manifest member set')
            for name, pin in m['retained_files'].items():
                data = z.read(name)
                require(len(data) == pin['bytes'] and sha(data) == pin['sha256'], 'manifest mismatch ' + name)
                require(not name.startswith('/') and '..' not in Path(name).parts, 'unsafe member name')
            for name, expected in SOURCE_PINS.items():
                require(sha(z.read(name)) == expected, 'frozen scientific source changed ' + name)
            require(r['completed'] and m['overall_consistent'] and not m['failures'], 'declared scientific failure')
            require(r['seeds'] == list(SEEDS) and len(r['runs']) == 16, 'all fixed seeds and arms')
            require(not m['raw_cli_account_receipts_included'], 'private control receipts must be excluded')
            require(all(r['config'][k] == v for k,v in {'width':32,'layers':2,'steps':100,'batch':8,'length':64,'threads':2,'soft_deadline_seconds':520}.items()), 'frozen scientific configuration')
            require(r['environment']['device']=='cpu', 'CPU execution contract')
            require(r['selection_before_any_test_features'] and all(x['selection_complete'] for x in r['runs']), 'selection completeness')
            require(m['frozen_commit'] == '428200f5e990abfddf3dda73795091ed79646dfd', 'freeze identity')
            require(m['working_file_bytes'] < 1073741824 and len(raw) < 33554432, 'fixed resource bytes')
            return {'members': 90, 'retained_file_hashes': 89, 'frozen_source_pins': len(SOURCE_PINS),
                    'all_members_matched': True, 'raw_cli_receipts_included': m['raw_cli_account_receipts_included']}
        check('archive_manifest_and_frozen_source', archive_check)

        chapters = {}
        for c in r['source']['chapters']:
            data = source[c['offset']:c['end']]
            require(len(data) == c['bytes'] and sha(data) == c['sha256'], 'chapter range bytes')
            chapters[c['chapter']] = np.frombuffer(data, dtype=np.uint8).astype(np.int64)
        # The frozen corpus contract emits ALL full 64-target rows first,
        # batched by eight, then the two chapter tails.  It does not concatenate
        # whole chapters in natural order.  Derive positions independently and
        # prove unique source-position coverage before reading retained labels.
        full_positions, tail_positions, tail_lengths = [], [], []
        full_row_count = 0
        for chapter in (11, 12):
            targets = len(chapters[chapter]) - 1
            full_targets = (targets // 64) * 64
            full_positions.extend((chapter, offset) for offset in range(1, full_targets + 1))
            full_row_count += targets // 64
            if targets > full_targets:
                tail_positions.extend((chapter, offset) for offset in range(full_targets + 1, targets + 1))
                tail_lengths.append(targets - full_targets)
        positions = full_positions + tail_positions
        expected_positions = {(chapter, offset) for chapter in (11, 12)
                              for offset in range(1, len(chapters[chapter]))}
        require(len(positions) == len(set(positions)) == 23638
                and set(positions) == expected_positions, 'each held-out source target occurs exactly once')
        expected_chunk_lengths = [min(8, full_row_count - i) * 64
                                  for i in range(0, full_row_count, 8)] + tail_lengths
        test_targets = np.array([chapters[c][offset] for c, offset in positions], dtype=np.int64)
        test_previous = np.array([chapters[c][offset - 1] for c, offset in positions], dtype=np.int64)
        report['evaluation_order_contract'] = {
            'source_sha256': SOURCE_PINS['repo/research/ndu_portfolio_continuation_20261229/natural_inputs/corpus.py'],
            'ordering': 'all full 64-target rows across both chapters in groups of eight, then chapter tails',
            'unique_source_positions': len(expected_positions),
            'chunk_lengths': expected_chunk_lengths,
            'v1_oracle_failure_retained': 'v1 assumed natural chapter concatenation; experiment and retained arrays unchanged'}
        test_arrays = {}
        metrics_records = [*r['runs'], dict(method='bigram_full_train', seed=None, test=r['full_training_bigram']['test'])]
        require(len({x['test']['per_target_output']['file'] for x in metrics_records})==17, '17 distinct retained test streams')
        for record in metrics_records:
            name = record['test']['per_target_output']['file']
            def test_check(record=record, name=name):
                metric = record['test']; pin = metric['per_target_output']; data = z.read('run/' + name)
                require(len(data) == pin['bytes'] and sha(data) == pin['sha256'], 'test NPZ identity')
                a = npz(data)
                require(set(a) == {'target','predicted','brier','nll','correct','chunk_lengths'}, 'exact retained fields')
                for key, dtype in [('target','int64'),('predicted','int64'),('brier','float64'),('nll','float64'),('correct','uint8')]:
                    require(a[key].shape == (23638,) and str(a[key].dtype) == dtype, 'target array schema ' + key)
                require(np.array_equal(a['target'], test_targets), 'test target order/identity')
                require(np.all((a['predicted'] >= 0) & (a['predicted'] < 256)), 'prediction vocabulary')
                require(np.array_equal(a['correct'], (a['target'] == a['predicted']).astype(np.uint8)), 'retained correctness')
                require(np.isfinite(a['brier']).all() and np.all((a['brier'] >= 0) & (a['brier'] <= 2)), 'Brier bounds')
                require(np.isfinite(a['nll']).all() and np.all((a['nll'] >= 0) & (a['nll'] <= -math.log(1e-6 / 256) + 1e-12)), 'mixed probability NLL bounds')
                lengths = a['chunk_lengths']
                require(lengths.ndim == 1 and str(lengths.dtype) == 'int64' and np.all(lengths > 0) and int(lengths.sum()) == 23638, 'complete chunk boundaries')
                require(lengths.tolist() == expected_chunk_lengths, 'exact frozen full-rows-before-tails chunk boundaries')
                h = hashlib.sha256(); position = 0
                for length in lengths:
                    end = position + int(length)
                    for key, dtype in [('target','<i8'),('brier','<f8'),('nll','<f8')]:
                        h.update(a[key][position:end].astype(dtype, copy=False).tobytes())
                    position = end
                require(h.hexdigest() == metric['target_loss_digest_sha256'], 'exact chunked target/loss digest')
                calculated = {'brier_per_target': math.fsum(a['brier']) / 23638,
                              'nll_nats_per_byte': math.fsum(a['nll']) / 23638,
                              'accuracy': int(a['correct'].sum()) / 23638}
                calculated['bits_per_byte'] = calculated['nll_nats_per_byte'] / math.log(2)
                deltas = {key: abs(value - metric[key]) for key, value in calculated.items()}
                require(max(deltas.values()) <= 2e-12, 'independent fsum metric mismatch')
                test_arrays[name] = a
                return {'targets': 23638, 'chunk_count': len(lengths), 'digest_exact': True,
                        'maximum_metric_absolute_difference': max(deltas.values()), 'metrics': calculated}
            check('per_target/' + name, test_check)

        expected_checkpoints = {}
        for seed in SEEDS:
            records = {x['method']: x for x in r['runs'] if x['seed'] == seed}
            def window_check(seed=seed, records=records):
                windows = npz(z.read(f'run/windows_{seed}.npz')); x, y = windows['x'], windows['y']
                require(x.shape == (100,8,64) and y.shape == x.shape and x.dtype == np.int64 and y.dtype == np.int64, 'window shapes/dtypes')
                ledger = json.loads(z.read(f'run/window_ledger_{seed}.json'))
                require(len(ledger['rows']) == 800 and digest_arrays(x,y) == ledger['exact_input_target_sha256'], 'complete window ledger identity')
                boundaries = []; running = 0
                for chapter in range(1,9):
                    running += len(chapters[chapter]) - 64; boundaries.append(running)
                generator = np.random.Generator(np.random.PCG64(seed + 100000))
                draws = generator.integers(0, running, size=(100,8))
                unique = set()
                for index, row in enumerate(ledger['rows']):
                    step, batch = divmod(index,8); draw = int(draws[step,batch])
                    slot = bisect.bisect_right(boundaries,draw); chapter = slot + 1
                    offset = draw - (boundaries[slot-1] if slot else 0)
                    require((row['step'],row['batch_index'],row['draw'],row['chapter'],row['input_offset'],row['length']) == (step+1,batch,draw,chapter,offset,64), 'source draw/row correspondence')
                    require(np.array_equal(x[step,batch],chapters[chapter][offset:offset+64]) and np.array_equal(y[step,batch],chapters[chapter][offset+1:offset+65]), 'actual public source window bytes')
                    require(digest_arrays(x[step,batch],y[step,batch]) == row['input_target_sha256'], 'row digest')
                    unique.update((chapter, offset+t) for t in range(1,65))
                require(len(unique) == ledger['unique_source_target_offsets'], 'unique source targets')
                for record in records.values():
                    require(record['exact_window_stream_sha256'] == ledger['exact_input_target_sha256'] and record['train_target_updates'] == 51200, 'same stream/exposure across arms')
                stats = npz(z.read(f'run/ridge_statistics_{seed}.npz'))
                require(int(stats['count']) == 51200 and np.array_equal(stats['counts'],np.bincount(y.ravel(),minlength=256)), 'ridge target sufficient statistics')
                return {'ledger_rows':800,'target_updates':51200,'unique_targets':len(unique),'source_byte_correspondence':True,'pcg64_draws_exact':True}
            check(f'window_source_correspondence/{seed}', window_check)

            def selection_check(records=records):
                neural = [records[k] for k in ('zero_bp_ridge','full_bp_brier','full_bp_ce')]
                require(len({x['initial_state_sha256'] for x in neural}) == 1, 'paired initial state mismatch')
                ridge = records['zero_bp_ridge']; candidates = ridge['regularizer_candidates']
                require(tuple(c['regularizer'] for c in candidates) == LAMBDAS and all(c['completed'] for c in candidates), 'five frozen regularizers')
                best = min(enumerate(candidates),key=lambda p:(p[1]['validation']['brier_per_target'],p[0]))[1]
                require(ridge['selected_regularizer'] == best['regularizer'] and ridge['validation'] == best['validation'], 'ridge validation-only selection')
                require(ridge['backward_calls'] == 0 and ridge['encoder_parameters_require_grad'] is False and ridge['encoder_unchanged'], 'zero BP/frozen declarations')
                require(ridge['encoder_frozen_hash'] == ridge['checkpoint']['state_sha256'] == ridge['initial_state_sha256'], 'zero BP encoder state identity')
                expected_checkpoints[ridge['checkpoint']['file']] = ridge['checkpoint']
                for method in ('full_bp_brier','full_bp_ce'):
                    record = records[method]; history = record['validation_history']
                    require([h['step'] for h in history] == [0,50,100], 'frozen BP validation steps')
                    best = min(history,key=lambda h:(h['metrics']['brier_per_target'],h['step']))
                    require(record['selected_step'] == best['step'] and record['validation'] == best['metrics'] and record['checkpoint'] == best['checkpoint'], 'BP validation-only selection')
                    require(record['backward_calls'] == record['last_completed_step'] == 100, 'all full BP steps')
                    require(record['first_gradient']['all_three_groups_receive_gradient'] and record['parameter_change']['all_three_groups_changed'], 'full parameter groups actual gradient and change')
                    require(history[0]['checkpoint']['state_sha256'] == record['initial_state_sha256'], 'BP actual step0 state')
                    for h in history: expected_checkpoints[h['checkpoint']['file']] = h['checkpoint']
                require(all(x['cold_reload_verified'] for x in neural), 'actual cold model stage incomplete')
                return {'common_initial_state_sha256': neural[0]['initial_state_sha256'],
                        'ridge_selected_regularizer':ridge['selected_regularizer'],
                        'bp_selected_steps':[records[k]['selected_step'] for k in ('full_bp_brier','full_bp_ce')],
                        'test_selection_repeated':False, 'cold_reload_flags_all_true':True}
            check(f'selection_and_training_controls/{seed}', selection_check)

            def ridge_check(seed=seed, records=records):
                stats=npz(z.read(f'run/ridge_statistics_{seed}.npz')); head=npz(z.read(f'run/ridge_readout_{seed}.npz'))
                n=int(stats['count']); mu=stats['x']/n; labels=stats['counts']/n
                cov=stats['xx']/n - np.outer(mu,mu); cov=(cov+cov.T)/2
                const=stats['minimum']==stats['maximum']; cov[const,:]=0;cov[:,const]=0
                scale=np.sqrt(np.maximum(np.diag(cov),1e-12)); gram=cov/np.outer(scale,scale)
                cross=(stats['xy']/n-np.outer(mu,labels))/scale[:,None];cross[const,:]=0
                require(np.array_equal(head['mean'],mu) and np.array_equal(head['scale'],scale) and np.array_equal(head['label_mean'],labels), 'stored normalization/statistics')
                lam=float(head['regularizer']);require(lam==records['zero_bp_ridge']['selected_regularizer'],'selected ridge payload')
                residual=float(np.linalg.norm((gram+lam*np.eye(32))@head['weight']-cross)/np.linalg.norm(cross))
                require(residual<1e-10,'stored analytic solution does not solve retained normal equations')
                return {'relative_normal_equation_residual':residual,'features':32,'targets':n,'hidden_features_reexecuted':False}
            check(f'analytic_payload/{seed}',ridge_check)

        check('checkpoint_inventory',lambda: require(len(expected_checkpoints)==28,'all retained checkpoint identities collected'))
        for name,pin in sorted(expected_checkpoints.items()):
            def state_check(name=name,pin=pin):
                data=z.read('run/'+name);require(len(data)==pin['bytes'] and sha(data)==pin['sha256'],'checkpoint bytes')
                parsed=checkpoint_hash(data);require(parsed['state_sha256']==pin['state_sha256'],'independent tensor state digest')
                return parsed
            check('checkpoint_tensor_bytes/'+name,state_check)

        # Independently rebuild the five count models using bincount, not the
        # training module's indexed-add implementation, and replay every target.
        for seed in (None,*SEEDS):
            def bigram_check(seed=seed):
                if seed is None:
                    prev=np.concatenate([chapters[c][:-1] for c in range(1,9)]);truth=np.concatenate([chapters[c][1:] for c in range(1,9)])
                    name='test_bigram_full_train.npz'
                else:
                    w=npz(z.read(f'run/windows_{seed}.npz'));prev,truth=w['x'].ravel(),w['y'].ravel();name=f'test_bigram_matched_windows_{seed}.npz'
                counts=np.bincount(prev*256+truth,minlength=65536).reshape(256,256).astype(np.float64)+.1
                p=counts/counts.sum(axis=1,keepdims=True);p=(1-1e-6)*(p/p.sum(axis=1,keepdims=True))+1e-6/256
                if seed is not None:
                    saved=npz(z.read(f'run/matched_bigram_{seed}.npz'))['probabilities']
                    require(np.allclose(saved,counts/counts.sum(axis=1,keepdims=True),rtol=0,atol=2e-15),'independent count model')
                probs=p[test_previous];truth_p=probs[np.arange(23638),test_targets]
                loss=np.sum(probs*probs,axis=1)-2*truth_p+1;nll=-np.log(truth_p)
                retained=test_arrays[name];errors={'brier':float(np.max(np.abs(loss-retained['brier']))),'nll':float(np.max(np.abs(nll-retained['nll'])))}
                require(max(errors.values())<2e-12 and np.array_equal(np.argmax(probs,axis=1),retained['predicted']),'independent bigram per-target prediction/loss')
                return {'training_transitions':int(truth.size),'test_targets':23638,'maximum_per_target_difference':errors}
            check('independent_bigram_replay/'+str(seed),bigram_check)

    report['passed']=not report['failures'];report['elapsed_seconds']=time.perf_counter()-begin
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'passed':report['passed'],'checks':len(report['checks']),'failures':report['failures'],'elapsed_seconds':report['elapsed_seconds']}))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
