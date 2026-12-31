"""Fresh, fully pinned recovery replay; never relabel lost receipts as originals."""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
METHODS = ['direct', 'CE', 'NDU']
COUNTS = {'unchanged': 2909, 'direct': 2987, 'CE': 3353, 'NDU': 3354}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def checked(record):
    raw = Path(record['path']).read_bytes()
    if len(raw) != record['bytes'] or sha(raw) != record['sha256']:
        raise ValueError('frozen input changed')
    return raw


def prepare(inputs, native, compiler):
    selected = {'parent': inputs / 'pen_original/real/pen_heads.npz',
                'pen': inputs / 'pen_original/real/pen.py',
                'quality': inputs / 'pen_experiment/weight_edit_core.py',
                'test': inputs / 'pendigits.tes',
                'manifest': inputs / 'pen_experiment/fit_v1/CANDIDATES.frozen.json',
                'features': inputs / 'pen_ablation/run_v1/baseline_features.f64le',
                'wrapper': native / 'native_chunks.py', 'runtime_guard': native / 'runtime_identity.py',
                'runtime_manifest': native / 'RUNTIME_DEPENDENCIES.v2.json',
                'hia': native / 'wsp_f64_replace_chunk_v1.hepta',
                'elf': native / 'build_v1/wsp_f64_replace_chunk_v1.so', 'driver': Path(__file__).resolve()}
    runtime = json.loads(selected['runtime_manifest'].read_bytes())
    for row in runtime['modules']:
        path = compiler / row['relative_path']
        if pin(path)['sha256'] != row['sha256']:
            raise ValueError('runtime dependency changed before freeze')
        selected[row['module']] = path
    for method in ['unchanged'] + METHODS:
        selected[method + '_logits'] = inputs / ('pen_ablation/run_v1/' + method + '.baseline.logits.f64le')
        selected[method + '_quality'] = inputs / ('pen_experiment/eval_v1/' + method + '.quality.json')
        if method != 'unchanged':
            selected[method + '_candidate'] = inputs / ('pen_experiment/fit_v1/' + method + '.candidate.npz')
    protocol = {'schema': 'hepta.wsp.actual-pen-recovery-replay.v3', 'date': '2026-12-30',
                'inputs': {key: pin(path) for key, path in selected.items()}, 'compiler_root': str(compiler),
                'reason': 'Fresh numbered replay after temporary storage loss; original raw receipts are unavailable.',
                'previous_observed_protocols': ['ad1cb18243932e3121360c1ac809c43d2bc611982f61602b6e3978f885157ba2',
                                               '586ace75c8f5e36b8a86d4929a3bc2d4b3eef012a8091bb3a881cb48090571dc'],
                'method_order': METHODS, 'correct_counts': COUNTS, 'samples': 3498, 'tensor_count': 13,
                'edited_shapes': {'mixed_W': [430, 160], 'mixed_b': [430]}, 'materialized_words_per_candidate': 69230,
                'native_calls': 39, 'full_forwards': 5, 'feature_passes': 1, 'threads': 1,
                'wall_deadline_seconds': 180, 'historical_test_exposed': True, 'new_fit_or_selection': False,
                'required_features_and_logits_match': 'bitwise',
                'failure': 'stale final expected word in NDU-to-parent inverse candidate, block start 65536',
                'publication': 'isolated offline full artifact after complete identity and forward checks',
                'rollback': 'offline selector returns to exact retained parent', 'production_changes': 0}
    out = ROOT / 'replay_v3'; out.mkdir(exist_ok=False)
    save(out / 'PROTOCOL.private.json', protocol)
    print(json.dumps({'status': 'FROZEN', 'protocol_sha256': sha((out / 'PROTOCOL.private.json').read_bytes())}))


def run(expected_protocol):
    out = ROOT / 'replay_v3'
    raw_protocol = (out / 'PROTOCOL.private.json').read_bytes()
    if sha(raw_protocol) != expected_protocol:
        raise ValueError('protocol hash mismatch')
    protocol = json.loads(raw_protocol); inputs = protocol['inputs']
    for record in inputs.values():
        checked(record)
    if not all(os.environ.get(name) == '1' for name in ['OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS']):
        raise ValueError('one-thread environment must be set before import')
    import numpy as np
    sys.path.insert(0, str(Path(inputs['wrapper']['path']).parent))
    from native_chunks import NativeF64Chunks, NativeRefusal
    native = None
    artifacts = out / 'artifacts'; artifacts.mkdir(exist_ok=False)
    stage = out / 'stage'; stage.mkdir()
    wall, cpu = time.monotonic(), time.process_time()
    result = {'schema': 'hepta.wsp.actual-pen-recovery-result.v3', 'status': 'FAILED_OR_PARTIAL',
              'protocol_sha256': expected_protocol, 'models': {}, 'materialized_artifacts': [],
              'native_calls': 0, 'full_forwards': 0, 'feature_passes': 0,
              'new_fit_or_selection': False, 'historical_test_exposed': True, 'production_changes': 0,
              'fresh_receipts_after_storage_loss': True, 'original_lost_receipts_claimed_recovered': False}
    journal = (out / 'EVENTS.private.jsonl').open('x')

    def event(kind, **details):
        journal.write(json.dumps({'event': kind, **details}, sort_keys=True, allow_nan=False) + '\n')
        journal.flush(); os.fsync(journal.fileno())

    def load(path):
        with np.load(path, allow_pickle=False) as archive:
            return {key: archive[key].copy() for key in archive.files}

    def import_source(name, record):
        checked(record)
        spec = importlib.util.spec_from_file_location(name, record['path'])
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        return module

    def raw(array):
        return np.ascontiguousarray(array).tobytes()

    def select(path, generation):
        temporary = out / (generation + '.selector.tmp')
        save(temporary, {'artifact': path.name, 'sha256': sha(path.read_bytes()),
                         'generation': generation, 'offline_only': True})
        os.replace(temporary, out / 'OFFLINE_SELECTOR.private.json')
        event('offline_selector', generation=generation, artifact_sha256=sha(path.read_bytes()))

    def materialize(source, expected, replacement, method, tensor):
        if len(source) != len(expected) or len(source) != len(replacement) or len(source) % 8:
            raise ValueError('tensor geometry differs')
        pieces = []
        for offset in range(0, len(source), 65536):
            end = min(offset + 65536, len(source))
            event('native_dispatch', method=method, tensor=tensor, start_word=offset // 8)
            try:
                piece = native.replace_chunk(source[offset:end], expected[offset:end], replacement[offset:end],
                                             start_word=offset // 8, total_words=len(source) // 8)
            except NativeRefusal:
                event('native_refusal', method=method, tensor=tensor, receipt=native.receipts[-1])
                raise
            pieces.append(piece)
            event('native_return', method=method, tensor=tensor, receipt=native.receipts[-1])
        output = b''.join(pieces)
        if output != replacement:
            raise ValueError('native tensor differs')
        return output

    def evaluate(bank, method, pen, core, features, labels):
        event('full_forward_started', method=method)
        scores = pen.logits(bank, 'mixed', features, quantized=False)
        result['full_forwards'] += 1
        if raw(scores) != checked(inputs[method + '_logits']):
            raise ValueError('historical logits do not match bitwise')
        quality = core.quality(scores, labels)
        previous = json.loads(checked(inputs[method + '_quality']))
        if quality['correct'] != COUNTS[method] or quality['predictions'] != previous['predictions']:
            raise ValueError('historical predictions differ')
        for key in ['mean_CE', 'mean_Brier', 'terminal_NDU']:
            if quality[key] != previous[key]:
                raise ValueError('historical quality differs')
        save(out / (method + '.actual_logits.private.f64le'), raw(scores))
        save(out / (method + '.actual_quality.private.json'), quality)
        metrics = {key: quality[key] for key in ['correct', 'samples', 'accuracy', 'mean_CE', 'mean_Brier', 'terminal_NDU']}
        metrics.update(all_logits_bitwise_match=True, maximum_absolute_logit_difference=0.0)
        event('full_forward_completed', method=method, **metrics)
        return metrics, scores

    def timeout(signum, frame):
        raise TimeoutError('fixed recovery replay wall budget exhausted')

    signal.signal(signal.SIGALRM, timeout); signal.alarm(protocol['wall_deadline_seconds'])
    try:
        pen = import_source('pen_recovery_v3', inputs['pen'])
        core = import_source('pen_quality_recovery_v3', inputs['quality'])
        parent_bytes = checked(inputs['parent'])
        parent_file = artifacts / 'parent-original.npz'; save(parent_file, parent_bytes)
        parent = load(parent_file)
        parent_ids = core.bank_identity(parent)
        if len(parent) != 13 or parent['mixed_W'].shape != (430, 160) or parent['mixed_b'].shape != (430,):
            raise ValueError('parent checkpoint geometry differs')
        save(out / 'PARENT_IDENTITY.private.json', parent_ids)
        select(parent_file, 'initial-parent')
        data = np.loadtxt(io.BytesIO(checked(inputs['test'])), delimiter=',', dtype=np.int64)
        if data.shape != (3498, 17):
            raise ValueError('historical dataset shape differs')
        features = pen.features(data[:, :16].reshape(3498, 8, 2).astype(np.float64))['mixed']
        result['feature_passes'] += 1
        if raw(features) != checked(inputs['features']):
            raise ValueError('historical actual-source features differ')
        result['features_bitwise_match'] = True
        result['models']['unchanged'], baseline = evaluate(parent, 'unchanged', pen, core, features, data[:, 16])
        declared = {row['method']: row for row in json.loads(checked(inputs['manifest']))['candidates']}
        with NativeF64Chunks(compiler_root=protocol['compiler_root']) as native:
            result['runtime_identity'] = native.runtime_identity
            event('runtime_bound', identity=native.runtime_identity)
            for method in METHODS:
                candidate = load(inputs[method + '_candidate']['path'])
                expected_ids = declared[method]['all_parameter_identities']
                if core.bank_identity(candidate) != expected_ids or declared[method]['sha256'] != inputs[method + '_candidate']['sha256']:
                    raise ValueError('candidate differs from historical frozen identity')
                if any(core.identity(candidate[key]) != value for key, value in parent_ids.items()
                       if key not in ['mixed_W', 'mixed_b']):
                    raise ValueError('candidate modified unselected tensor')
                materialized = {key: value.copy() for key, value in parent.items()}
                before = len(native.receipts)
                for key in ['mixed_W', 'mixed_b']:
                    old = raw(parent[key]); target = raw(candidate[key])
                    output = materialize(old, old, target, method, key)
                    materialized[key] = np.frombuffer(output, dtype='<f8').reshape(parent[key].shape).copy()
                if len(native.receipts) - before != 10:
                    raise ValueError('candidate call count differs')
                staged = stage / (method + '.npz')
                with staged.open('xb') as stream:
                    np.savez_compressed(stream, **materialized); stream.flush(); os.fsync(stream.fileno())
                reloaded = load(staged)
                if core.bank_identity(reloaded) != expected_ids or staged.read_bytes() != checked(inputs[method + '_candidate']):
                    raise ValueError('complete candidate readback differs')
                result['models'][method], _ = evaluate(reloaded, method, pen, core, features, data[:, 16])
                identity = sha(staged.read_bytes())
                published = artifacts / (method + '-' + identity + '.npz')
                if published.exists():
                    raise ValueError('immutable target exists')
                os.rename(staged, published)
                save(out / (method + '.full_tensor_identity.private.json'), core.bank_identity(reloaded))
                summary = {'method': method, 'sha256': identity, 'bytes': published.stat().st_size,
                           'all_13_tensors_match': True, 'other_11_tensors_unchanged': True,
                           'complete_artifact_byte_identical': True, 'native_calls': 10, 'materialized_words': 69230}
                result['materialized_artifacts'].append(summary)
                event('complete_candidate_published', **summary)
                last_candidate, last_artifact = reloaded, published
            select(last_artifact, 'offline-NDU')
            source = raw(last_candidate['mixed_W']); stale = bytearray(source); stale[-1] ^= 1
            before = len(native.receipts)
            try:
                materialize(source, bytes(stale), raw(parent['mixed_W']), 'fault-inverse', 'mixed_W')
                raise AssertionError('stale final word was accepted')
            except NativeRefusal as refusal:
                if refusal.receipt['core_status'] != 4 or refusal.receipt['start_word'] != 65536 or len(native.receipts) - before != 9:
                    raise ValueError('wrong refusal position or status')
                if len(list(artifacts.iterdir())) != 4 or list(stage.iterdir()):
                    raise ValueError('failed candidate became a full artifact')
                result['late_refusal'] = {'status': 4, 'start_word': 65536, 'native_calls': 9,
                                          'destination_owner_unchanged': True, 'failed_candidate_published': False}
            select(parent_file, 'rollback-parent')
            restored = load(parent_file)
            if parent_file.read_bytes() != parent_bytes or core.bank_identity(restored) != parent_ids:
                raise ValueError('original checkpoint rollback differs')
            restored_scores = pen.logits(restored, 'mixed', features, quantized=False)
            result['full_forwards'] += 1
            if raw(restored_scores) != raw(baseline):
                raise ValueError('rollback complete logits differ')
            result['rollback'] = {'original_artifact_bytes_restored': True, 'all_13_tensors_restored': True,
                                  'complete_logits_bitwise_restored': True, 'offline_selector_original': True}
            result['native_receipts'] = native.receipts; result['native_calls'] = len(native.receipts)
        for record in inputs.values():
            checked(record)
        if (result['native_calls'], result['full_forwards'], result['feature_passes']) != (39, 5, 1):
            raise ValueError('fixed execution counts differ')
        result.update(status='PASSED_FRESH_REAL_FULL_REPLAY_AND_ROLLBACK', inputs_unchanged=True)
    except BaseException as error:
        result['error'] = {'type': type(error).__name__, 'message': str(error)}
        if native is not None:
            result['native_receipts'] = native.receipts; result['native_calls'] = len(native.receipts)
        raise
    finally:
        signal.alarm(0); journal.close()
        result.update(wall_seconds=time.monotonic() - wall, cpu_seconds=time.process_time() - cpu)
        save(out / 'RESULT.private.json', result)
        print(json.dumps({key: value for key, value in result.items() if key not in ['native_receipts', 'runtime_identity']}, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['prepare', 'run'])
    parser.add_argument('--inputs', type=Path); parser.add_argument('--native', type=Path)
    parser.add_argument('--compiler', type=Path); parser.add_argument('--protocol-sha256')
    args = parser.parse_args()
    if args.action == 'prepare':
        if any(value is None for value in [args.inputs, args.native, args.compiler]):
            parser.error('prepare requires inputs, native and compiler paths')
        prepare(args.inputs.resolve(), args.native.resolve(), args.compiler.resolve())
    else:
        if args.protocol_sha256 is None:
            parser.error('run requires frozen protocol identity')
        run(args.protocol_sha256)
