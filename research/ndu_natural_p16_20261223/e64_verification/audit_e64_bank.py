"""Check collected E64 identities and F32 records without replaying a model."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct
import sys
import time
import zipfile

CLOSURE = '2f83386a2f486018be1b793da901604d87f682502c4fbd418cab38556ebd1b4b'
P_ARCHIVE = '9a6c0a2c7fc783ee5a11b23cb502d6d836e0899eed07da65b5c2a2bb4e7397fa'
P_MANIFEST = '6f812964bc86b880df96ba05a385d37f49e076e9a6de898f9b8fd33e3682d7c3'
P_RESULT = '69faf07aa92955feab6fa31543c538dd0b5e4ce7ec19568611ef70358a7b7c16'
LOCK = 'd42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623'
API = 'b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b'
REVISION = 'f9972ac22e696a105c482202646979e33e4b5a1e'
MODES = ('text', 'image', 'audio', 'video')
UNIT_TOLERANCE = 1e-5
F64_NORM_POINT_BOUND = 8 * 768 * sys.float_info.epsilon
F32_EPSILON = 2 ** -23
F32_MIN_SUBNORMAL = 2 ** -149
F32_DIRECTION_ROUNDING_FACTOR = 8


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result


def parse(raw):
    def reject(value):
        raise ValueError('nonfinite JSON: ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def unpack(path):
    envelope = parse(path.read_bytes())
    return parse(next(x['text'] for x in envelope['content'] if x['type'] == 'text'))


def archive(path, expected_sha, cap, count):
    raw = path.read_bytes()
    assert sha(raw) == expected_sha
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        assert len(entries) == count and len({x.filename for x in entries}) == count
        assert sum(x.file_size for x in entries) <= cap
        for item in entries:
            assert not item.is_dir() and 0 <= item.file_size <= 262144
            assert not item.filename.startswith('/')
            assert all(p not in ('', '.', '..') for p in item.filename.split('/'))
            assert (item.external_attr >> 16) & 0o170000 in (0, 0o100000)
        assert z.testzip() is None
        return {x.filename: z.read(x.filename) for x in entries}


def checked(bodies, item):
    assert set(item) == {'name', 'bytes', 'sha256'}
    raw = bodies[item['name']]
    assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
    return raw


def check_direction(raw, unit):
    """Check positive F32 rescaling, not the unrecorded pooling or Torch norm."""
    assert len(raw) == len(unit) == 768
    anchor = max(range(768), key=lambda i: abs(raw[i]))
    a, b = raw[anchor], unit[anchor]
    assert a != 0 and b != 0 and a * b > 0
    largest_fraction = 0.0
    largest_cross_error = 0.0
    for x, y in zip(raw, unit):
        assert x * y >= 0
        if x == 0:
            assert y == 0
        # Each product of two finite F32 words is representable exactly in F64.
        # Eight F32 epsilons conservatively cover two rounded divisions and
        # the anchor comparison; the subnormal term permits round-to-zero.
        left, right = y * a, x * b
        residual = abs(left - right)
        bound = F32_DIRECTION_ROUNDING_FACTOR * (
            F32_EPSILON * (abs(left) + abs(right)) +
            F32_MIN_SUBNORMAL * abs(a))
        assert residual <= bound
        largest_fraction = max(largest_fraction, residual / bound if bound else 0.0)
        largest_cross_error = max(largest_cross_error, residual)
    return largest_fraction, largest_cross_error


def main():
    started = time.monotonic()
    ap = argparse.ArgumentParser()
    ap.add_argument('--archive', type=Path, required=True)
    ap.add_argument('--archive-sha256', required=True)
    ap.add_argument('--p-archive', type=Path, required=True)
    ap.add_argument('--asset-identities', type=Path, required=True)
    ap.add_argument('--start-envelope', type=Path, required=True)
    ap.add_argument('--terminal-envelope', type=Path, required=True)
    ap.add_argument('--stdout', type=Path, required=True)
    ap.add_argument('--stderr', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    start, terminal = unpack(args.start_envelope), unpack(args.terminal_envelope)
    assert start['reused'] is False and start['launch']['ok'] is True
    assert start['job']['id'] == terminal['job_id']
    assert start['job']['request_digest'] == 'c464ce06a491cbc35cb4aa1bc7da78fe856748bceae998e4f115967e7ec9d104'
    assert terminal['state'] == 'succeeded' and terminal['exit_code'] == 0
    assert terminal['output_complete'] and terminal['output_durable']
    assert not terminal['timed_out'] and not terminal['cancelled'] and not terminal['automatic_retry']
    assert all(terminal['log_synced'].values()) and not any(terminal['log_truncated'].values())
    for name in ('stdout', 'stderr'):
        assert getattr(args, name).stat().st_size == terminal['log_bytes'][name]['stored']
    events = [parse(line) for line in args.stdout.read_bytes().splitlines()]
    assert len(events) == 2 and events[1] == {'exit_code': 0, 'completed_forwards': 64,
                                           'complete': True, 'accepted': False}
    intent = events[0]
    assert intent['stage'] == 'E' and intent['leaf_memory_max'] == '12884901888'
    assert intent['leaf_cpu_max'] == '100000 100000' and len(intent['affinity_after']) == 1
    assert intent['shim_sha256'] == '83b15971a73d74a5d541ddc934d5edb754060aa6f80aa0489dffce3cce65a3fc'
    assert intent['binding_sha256'] == 'c70b7508decce47fa96c8e4e3c33f7dda6a60c3e5f90cb6312c8cb98210d0a15'
    assert intent['source_manifest_sha256'] == CLOSURE
    assert intent['worker_sha256'] == '02cdcda3b556226ef3778584cc4be1a8af8ec90a4e58f048469c538555c68a79'
    bodies = archive(args.archive, args.archive_sha256, 8 * 1024 ** 2, 295)
    originals = archive(args.p_archive, P_ARCHIVE, 4 * 1024 ** 2, 152)
    report = parse(bodies['result.json'])
    assert report['complete'] and report['exit_code'] == 0 and report['bank_format_ready']
    assert report['source_unchanged'] and report['inputs_unchanged']
    assert report['forward_attempts'] == report['completed_forwards'] == 64
    assert report['completed_packets'] == 16
    assert report['accepted'] is False and report['training_executed'] is False
    assert report['model_parameters_changed'] is False
    assert report['natural_semantic_quality_established'] is False
    assert report['portfolio_improvement_established'] is False
    assert report['pending_forward'] is None and report['pending_output'] is None
    files = report['completed_files']
    assert len(files) == 294 and len({x['name'] for x in files}) == 294
    assert {x['name'] for x in files} | {'result.json'} == set(bodies)
    for item in files:
        checked(bodies, item)
    assert sum(x['bytes'] for x in files) == report['completed_file_bytes']
    identities = {'evidence/media_manifest.original.json': P_MANIFEST,
        'evidence/media_result.original.json': P_RESULT,
        'evidence/runtime_lock.original.json': LOCK,
        'evidence/model_api.original.json': API,
        'evidence/source_manifest.original.json': CLOSURE}
    for name, expected_sha in identities.items():
        assert sha(bodies[name]) == expected_sha
    assert bodies['evidence/media_manifest.original.json'] == originals['MEDIA_MANIFEST.json']
    assert bodies['evidence/media_result.original.json'] == originals['result.json']
    media = parse(originals['MEDIA_MANIFEST.json'])
    lock = parse(bodies['evidence/runtime_lock.original.json'])
    api = parse(bodies['evidence/model_api.original.json'])
    closure = parse(bodies['evidence/source_manifest.original.json'])
    assert closure['sources']['encode_epic64.py']['sha256'] == intent['worker_sha256']
    assert report['source_manifest_sha256'] == CLOSURE and report['runtime_lock_sha256'] == LOCK
    assert report['media_manifest_sha256'] == P_MANIFEST and report['media_result_sha256'] == P_RESULT
    assert report['model_revision'] == api['sha'] == REVISION
    assert report['parameters'] == 744371488
    assert report['transformer_sources'] == lock['transformers_sources']
    assert not any(report['loading_info'].get(k) for k in
                   ('missing_keys', 'unexpected_keys', 'mismatched_keys', 'error_msgs'))
    assert report['assets_before'] == report['assets_after']
    assert set(report['assets_before']) == {v['rfilename'] for v in api['siblings']}
    assert len(api['siblings']) == 15
    asset_bytes = args.asset_identities.read_bytes()
    assert sha(asset_bytes) == 'ec2955494a906d877df409b5f0c07d7a386f13043fbeccf07d044a63fa6d0ae7'
    expected_assets = {v['name']: {'bytes': v['bytes'], 'sha256': v['sha256']}
                       for v in parse(asset_bytes)['identities'] if v['kind'] == 'asset'}
    assert report['assets_before'] == expected_assets
    for item in api['siblings']:
        asset = report['assets_before'][item['rfilename']]
        assert asset['bytes'] == item['size']
        if 'lfs' in item:
            assert asset['sha256'] == item['lfs']['sha256']
    assert sum(v['bytes'] for v in report['assets_before'].values()) == 1525810627
    bank = parse(checked(bodies, report['bank_manifest']))
    assert bank['schema'] == 'epic16-neural-media-bank-v1'
    assert bank['actual_forward_count'] == 64 and bank['first12_synthetic_rows_used'] == 0
    assert bank['model_parameters_changed'] is False
    assert bank['natural_population_or_semantic_quality_established'] is False
    assert bank['media_manifest_sha256'] == P_MANIFEST and bank['runtime_lock_sha256'] == LOCK
    assert bank['source_manifest_sha256'] == CLOSURE and bank['model_revision'] == REVISION
    assert bank['candidate_manifest_git'] == media['candidate_manifest_git']
    assert len(bank['packets']) == len(media['packets']) == 16
    assert len({p['video_id'] for p in media['packets']}) == 16
    totals = {'vision': 0, 'audio': 0, 'language': 0}
    timings = {m: [] for m in MODES}
    norms = {m: [] for m in MODES}
    raw_norms = {m: [] for m in MODES}
    norm_point_errors, records, copied = [], [], []
    direction_fractions, direction_errors = [], []
    dtype_bytes = {'torch.int64': 8, 'torch.int32': 4, 'torch.float32': 4,
                   'torch.float64': 8, 'torch.float16': 2, 'torch.bfloat16': 2, 'torch.bool': 1}
    for i, (packet, original) in enumerate(zip(bank['packets'], media['packets'])):
        for key in ('video_id', 'participant_id', 'split', 'mask', 'inputs', 'targets', 'provenance', 'original'):
            assert packet[key] == original[key]
        assert packet['participant_id'] == packet['video_id'].split('_')[0]
        assert packet['split'] == ('eval' if i < 8 else 'train') and packet['mask'] == [1, 1, 1, 1]
        assert len(packet['inputs']) == len(packet['targets']) == len(packet['encoder_rows']) == 4
        for item in packet['inputs'] + packet['targets'] + [packet['provenance']]:
            assert checked(bodies, item) == checked(originals, item)
            copied.append(item['name'])
        units = []
        for mode, encoder in enumerate(packet['encoder_rows']):
            label = MODES[mode]
            assert encoder['modality'] == label
            assert encoder['input_sha256'] == packet['inputs'][mode]['sha256']
            record_item = encoder['forward_record']
            assert record_item['name'] == 'forwards/%02d_%s.json' % (i, label)
            raw_record = checked(bodies, record_item)
            assert sha(raw_record) == encoder['forward_record_sha256']
            record = parse(raw_record)
            assert record['index'] == 4 * i + mode and record['packet_index'] == i
            assert record['modality'] == label and record['input'] == packet['inputs'][mode]
            assert record['input_sha256'] == packet['inputs'][mode]['sha256']
            assert record['runtime_lock_sha256'] == LOCK and record['model_revision'] == REVISION
            assert record['hidden_and_processor_tensor_words_saved'] is False
            assert record['video_metadata_returned'] == (mode == 3)
            expected_calls = {'vision': int(mode in (1, 3)), 'audio': int(mode == 2), 'language': 1}
            assert record['tower_calls'] == expected_calls
            for key in totals:
                totals[key] += record['tower_calls'][key]
            ids, mask = record['input_ids'], record['attention_mask']
            assert len(ids) == len(mask) == 1 and 0 < len(ids[0]) <= 1024
            assert len(mask[0]) == len(ids[0]) and set(mask[0]) <= {0, 1} and sum(mask[0]) > 0
            assert record['hidden_shape'] == [1, len(ids[0]), 768]
            tensors = record['processor_tensors']
            special = (set(), {'pixel_values', 'image_position_ids'},
                {'input_features', 'input_features_mask'},
                {'pixel_values_videos', 'video_position_ids', 'num_frames_per_video'})[mode]
            assert special <= set(tensors)
            assert len({'pixel_values', 'pixel_values_videos', 'input_features'} & set(tensors)) == int(mode != 0)
            assert tensors['input_ids']['shape'] == tensors['attention_mask']['shape'] == [1, len(ids[0])]
            tensor_bytes = 0
            for value in tensors.values():
                assert all(type(n) is int and n >= 0 for n in value['shape'])
                assert len(value['sha256']) == 64 and all(c in '0123456789abcdef' for c in value['sha256'])
                tensor_bytes += math.prod(value['shape']) * dtype_bytes[value['dtype']]
            assert tensor_bytes <= 16 * 1024 ** 2
            vector_item = encoder['raw_and_unit_vectors']
            assert vector_item == record['vectors']
            assert vector_item['name'] == 'forwards/%02d_%s.f32le' % (i, label)
            words = checked(bodies, vector_item)
            assert len(words) == 6144 and record['vector_layout'] == '768 raw F32LE, then 768 unit F32LE'
            assert sha(words[:3072]) == record['raw_f32_sha256']
            assert sha(words[3072:]) == record['unit_f32_sha256'] == encoder['unit_f32_sha256']
            numbers = struct.unpack('<1536f', words)
            assert all(math.isfinite(x) for x in numbers)
            raw_norm = math.sqrt(math.fsum(x * x for x in numbers[:768]))
            unit_norm = math.sqrt(math.fsum(x * x for x in numbers[768:]))
            assert raw_norm > 0 and abs(unit_norm - 1) <= UNIT_TOLERANCE
            fraction, cross_error = check_direction(numbers[:768], numbers[768:])
            direction_fractions.append(fraction)
            direction_errors.append(cross_error)
            point_error = abs(unit_norm - record['unit_norm_f64_point'])
            assert point_error <= F64_NORM_POINT_BOUND
            elapsed = record['elapsed_seconds']
            assert math.isfinite(elapsed) and elapsed >= 0
            timings[label].append(elapsed)
            norms[label].append(unit_norm)
            raw_norms[label].append(raw_norm)
            norm_point_errors.append(point_error)
            records.append(record_item)
            units.append(words[3072:])
        assert checked(bodies, packet['embedding']) == b''.join(units)
        assert packet['embedding']['name'] == 'packets/%02d/unit4x768.f32le' % i
    assert len(copied) == len(set(copied)) == 144 and records == report['forward_records']
    assert totals == report['actual_tower_calls'] == {'vision': 32, 'audio': 16, 'language': 64}
    for name in ('whole_process_wall_seconds', 'wall_seconds', 'cpu_seconds', 'model_loading_seconds'):
        assert math.isfinite(report[name]) and report[name] >= 0
    local_seconds = sum(sum(values) for values in timings.values())
    assert local_seconds <= report['whole_process_wall_seconds'] + 1e-6
    assert report['host_available_memory_before'] >= 8589934592
    summary = {'schema': 'hepta.ndu.e64-collected-bank-audit.v1', 'all_checks_passed': True,
        'checker_sha256': sha(Path(__file__).read_bytes()),
        'archive_bytes': args.archive.stat().st_size, 'archive_sha256': args.archive_sha256,
        'uncompressed_bytes': sum(len(v) for v in bodies.values()),
        'original_members_verified': 295, 'copied_P_media_and_provenance_bytes_equal': 144,
        'input_P_archive_sha256': P_ARCHIVE, 'source_manifest_sha256': CLOSURE,
        'actual_forwards': 64, 'contexts': 16, 'split_counts': {'train': 8, 'eval': 8},
        'actual_tower_calls': totals, 'vectors_shape_per_forward': [2, 768],
        'unit_embeddings_shape_per_packet': [4, 768],
        'exact_packet_concatenations_verified': 16, 'finite_F32_words_verified': 64 * 1536,
        'unit_norm_tolerance': UNIT_TOLERANCE,
        'F64_record_norm_point_bound': F64_NORM_POINT_BOUND,
        'max_F64_record_norm_point_difference': max(norm_point_errors),
        'raw_to_unit_positive_scaling_vectors_verified': 64,
        'F32_direction_rounding_factor': F32_DIRECTION_ROUNDING_FACTOR,
        'F32_direction_epsilon': F32_EPSILON,
        'F32_direction_min_subnormal': F32_MIN_SUBNORMAL,
        'max_direction_bound_fraction': max(direction_fractions),
        'max_direction_cross_product_difference': max(direction_errors),
        'per_modality': {m: {'forwards': len(timings[m]),
            'elapsed_seconds_sum': sum(timings[m]), 'elapsed_seconds_mean': statistics.mean(timings[m]),
            'elapsed_seconds_min': min(timings[m]), 'elapsed_seconds_max': max(timings[m]),
            'unit_norm_min': min(norms[m]), 'unit_norm_max': max(norms[m]),
            'raw_norm_min': min(raw_norms[m]), 'raw_norm_max': max(raw_norms[m])} for m in MODES},
        'parameters_reported': report['parameters'],
        'model_revision': REVISION, 'assets_before_after_count': 15,
        'assets_before_after_bytes': 1525810627,
        'producer_whole_process_wall_seconds': report['whole_process_wall_seconds'],
        'producer_CPU_seconds': report['cpu_seconds'],
        'producer_peak_process_RSS_bytes': report['reported_process_peak_rss_bytes'],
        'producer_model_loading_seconds': report['model_loading_seconds'],
        'model_loading_timer_scope': 'processor and model construction, CPU setup and loading checks',
        'sum_of_64_local_forward_intervals_seconds': local_seconds,
        'producer_rss_scope': report['rss_scope'],
        'native_model_forwards_by_auditor': 0, 'training_executed': False,
        'semantic_quality_or_portfolio_gain_established': False,
        'per_context_data_published_by_auditor': False,
        'limits': ['No replay of model internals, processor words or hidden words; producer did not save them.',
            'Unit-vector and metadata checks are independent parsing, not a second neural implementation.',
            'Raw-to-unit direction is checked with a fixed F32 rounding bound, not by replaying pooling or Torch normalization.',
            'Actual forward/tower attribution relies on the frozen worker hooks and checked runtime identity.',
            'No parameter updates, generation quality, downstream gradient or NDU improvement is established.'],
        'audit_wall_seconds': time.monotonic() - started}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, sort_keys=True, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'all_checks_passed': True, 'forwards': 64,
                      'summary_sha256': sha(args.output.read_bytes())}, sort_keys=True))


if __name__ == '__main__':
    main()
