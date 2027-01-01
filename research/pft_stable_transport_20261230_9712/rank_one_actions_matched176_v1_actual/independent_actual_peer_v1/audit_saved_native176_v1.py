"""Stdlib saved-record audit, no product imports or numeric array decoding."""
import base64
import collections
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import stat
import time
import traceback
import zipfile
import zlib
from fractions import Fraction

BASE = Path('/workspace/scratch/9712401570d1/native176_actual_v1')
SAVED = BASE / 'science_archive'
SCI = SAVED / 'native/science'
PREPARED = BASE.parent / 'rank_one_actions_matched176_v1/source'
OUT = BASE / 'independent_actual_peer_v1/SAVED_ACTUAL_REVIEW_V1.json'
PINS = {
    'DOWNLOAD_READBACK.json': (12206, 'e7e18f5fc3fa695ed56a095262cc47c1575cc509c395f6bbe47b145acf005b09'),
    'PFT_Native176_Raw_53138931715.zip': (39049127, '0d449da25d0f58cca993f3d64129b232c114e5fecdb19ee83bb8bb9592eecf85'),
    'PFT_Native176_Delivery_53138931715.zip': (47988, '54830da38a29aefe4e9e5507a6e5ac0178ff6a02861242adc9c84b231a8c8502'),
    'raw/NATIVE_RESULTS_ARCHIVE.zip': (38726755, 'd38008a037073c8cddf6702c488161b516ca867515d64b29f7b5467c3dbf8fab'),
    'raw/RUN_RECEIPT.json': (45144, 'dec459f162db9a5ffdfb1684f615efd285a1d1a63e1b37c6e0daeb1693bf82e5'),
    'science_archive/native/OUTER_RECEIPT.json': (34473, '8ca18a3eb0396ed98bd884243d3d2e19bacf2b5d28ee26cac6997b745f0eaf00'),
    'science_archive/native/science/MATCHED_NATIVE_RESULTS.json': (1111164, '39ab3451f49791e4ab073f31374b56c13f29ef2210bc6c735643c182cc690fc2'),
    'science_archive/native/science/ROBUST_CONSTRUCTION.json': (1075036, 'f612d9b7f06b0119d9e389dd512d698a7452f7fe58e87b47285fd3feb0d2d1b9'),
    'science_archive/source/SOURCE_FREEZE_V1.json': (2852, '30ce92db90b202415855f09d7a880a752b9e7ca6cd7af8998cccb986a88a6047'),
}
TRACE = {
    'schema': 'pft.native176.independent-saved-record-review.v1',
    'status': 'entered', 'completed': False, 'checks': [], 'errors': [],
    'inputs_before': {}, 'inputs_after': {}, 'archive_members': {},
    'scope': {
        'new_product_imports': 0, 'new_model_forwards': 0,
        'new_gate_queries': 0, 'new_RNE_or_construction': 0,
        'new_NPZ_numeric_decodes': 0, 'new_tests_or_qualifications': 0,
        'private_download_configuration_opened': False,
        'root_numeric_audit_executed_or_used_as_oracle': False,
        'data_scope': 'already retained same-process Native176 records',
    },
}
SEEN = {}
WALL0, CPU0 = time.monotonic(), time.process_time()


def ident_bytes(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def clean_pin(pin):
    return {'bytes': pin['bytes'], 'sha256': pin['sha256']}


def label(path):
    try:
        return str(path.relative_to(BASE))
    except ValueError:
        return str(path)


def hash_file(path, remember=True):
    path = Path(path)
    if path.name == 'PRIVATE_DOWNLOAD_CONFIG.json':
        raise ValueError('PRIVATE_CONFIGURATION_FORBIDDEN')
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size > 64 * 1024 * 1024:
        raise ValueError('UNEXPECTED_FILE_TYPE_OR_SIZE:' + label(path))
    h, count = hashlib.sha256(), 0
    with path.open('rb') as f:
        while True:
            block = f.read(1024 * 1024)
            if not block:
                break
            count += len(block)
            h.update(block)
    result = {'bytes': count, 'sha256': h.hexdigest()}
    if count != st.st_size:
        raise ValueError('SIZE_CHANGED_DURING_READ:' + label(path))
    if remember:
        key = label(path)
        old = SEEN.get(key)
        if old is not None and old != result:
            raise ValueError('INPUT_CHANGED:' + key)
        SEEN[key] = result
    return result


def identity(path):
    key = label(Path(path))
    return SEEN[key] if key in SEEN else hash_file(path)


def no_duplicates(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError('DUPLICATE_JSON_KEY:' + k)
        d[k] = v
    return d


def parse(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))


def load(path):
    pin = identity(path)
    if pin['bytes'] > 3 * 1024 * 1024:
        raise ValueError('JSON_SIZE_CAP')
    raw = Path(path).read_bytes()
    if ident_bytes(raw) != pin:
        raise ValueError('JSON_CHANGED')
    return parse(raw)


def lines(path):
    pin = identity(path)
    if pin['bytes'] > 1024 * 1024:
        raise ValueError('JSONL_SIZE_CAP')
    raw = Path(path).read_bytes()
    if ident_bytes(raw) != pin:
        raise ValueError('JSONL_CHANGED')
    return [parse(line) for line in raw.splitlines()]


def check(name, condition, detail=None):
    row = {'id': name, 'passed': bool(condition)}
    if not condition:
        row['detail'] = detail
    TRACE['checks'].append(row)


def same(name, a, b):
    check(name, a == b, {'observed_repr': repr(a)[:4096], 'expected_repr': repr(b)[:4096]})


def rational(x):
    n, d = int(x['numerator']), int(x['denominator'])
    if d <= 0:
        raise ValueError('NONPOSITIVE_SAVED_RATIONAL_DENOMINATOR')
    return Fraction(n, d)


def rational_record(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator),
            'decimal_approximation_only': float(x)}


def archive_check(path, pin, members, extracted_root):
    same('archive.identity:' + label(path), identity(path), clean_pin(pin))
    expected = {m['path']: clean_pin(m) for m in members}
    same('archive.expected_names_unique:' + label(path), len(expected), len(members))
    rows = []
    with zipfile.ZipFile(path, 'r') as z:
        infos = z.infolist()
        same('archive.roster:' + label(path), sorted(x.filename for x in infos), sorted(expected))
        for info in infos:
            name = info.filename
            pp = PurePosixPath(name)
            check('archive.path:' + label(path) + ':' + name,
                  not pp.is_absolute() and '..' not in pp.parts and not info.is_dir()
                  and not (info.flag_bits & 1))
            h, crc, length = hashlib.sha256(), 0, 0
            with z.open(info, 'r') as f:
                while True:
                    b = f.read(1024 * 1024)
                    if not b:
                        break
                    length += len(b)
                    h.update(b)
                    crc = zlib.crc32(b, crc)
            actual = {'bytes': length, 'sha256': h.hexdigest()}
            same('archive.member:' + label(path) + ':' + name, actual, expected[name])
            same('archive.crc:' + label(path) + ':' + name, crc & 0xffffffff, info.CRC)
            same('archive.central_size:' + label(path) + ':' + name, length, info.file_size)
            same('archive.extracted:' + label(path) + ':' + name,
                 identity(extracted_root / name), actual)
            rows.append(dict(path=name, **actual, crc32=info.CRC,
                             compression=info.compress_type))
    TRACE['archive_members'][label(path)] = rows


def custody():
    for name, (length, digest) in PINS.items():
        same('fixed_pin:' + name, identity(BASE / name), {'bytes': length, 'sha256': digest})
    downloads = load(BASE / 'DOWNLOAD_READBACK.json')
    same('download_complete', downloads['all_complete'], True)
    same('download_science_reexecution', downloads['scientific_reexecutions'], 0)
    same('download_archives', len(downloads['archives']), 3)
    for idx, (file_name, dest) in enumerate([
        ('PFT_Native176_Raw_53138931715.zip', BASE / 'raw'),
        ('PFT_Native176_Delivery_53138931715.zip', BASE / 'delivery'),
        ('raw/NATIVE_RESULTS_ARCHIVE.zip', SAVED),
    ]):
        a = downloads['archives'][idx]
        archive_check(BASE / file_name, a, a['members'], dest)
        same('archive.member_count:' + file_name, len(a['members']), [18, 2, 43][idx])
    run = load(BASE / 'raw/RUN_RECEIPT.json')
    outer = load(SAVED / 'native/OUTER_RECEIPT.json')
    seal = load(BASE / 'delivery/DELIVERY_SEAL.json')
    manifest = load(SAVED / 'ARCHIVE_MANIFEST.json')
    same('delivery.receipt_exact_copy', identity(BASE / 'delivery/artifacts/RUN_RECEIPT.json'), identity(BASE / 'raw/RUN_RECEIPT.json'))
    same('delivery.ready', seal['artifact_ready'], True)
    same('delivery.errors', seal['errors'], [])
    same('delivery.partial_downloads', seal['partial_downloads'], [])
    same('delivery.science_calls', seal['science_calls'], 0)
    same('delivery.member_roster', {x['path']: clean_pin(x) for x in seal['members']},
         {x['path']: clean_pin(x) for x in downloads['archives'][0]['members']})
    same('delivery.byte_total', seal['artifact_bytes'], sum(x['bytes'] for x in seal['members']))
    same('raw.artifact_inventory_count', len(run['artifact_inventory']), 17)
    for name, pin in run['artifact_inventory'].items():
        same('raw.artifact:' + name, identity(BASE / 'raw' / name), clean_pin(pin))
    same('raw.before_receipt_bytes', run['artifact_total_before_final_receipt'], sum(x['bytes'] for x in run['artifact_inventory'].values()))
    same('raw.total_including_receipt', run['artifact_total_before_final_receipt'] + identity(BASE / 'raw/RUN_RECEIPT.json')['bytes'], seal['artifact_bytes'])
    for name in ('completed', 'models_or_arrays_decoded', 'source_of_bytes', 'members'):
        same('inner.manifest:' + name, run['archive'][name], manifest[name])
    same('inner.archive_identity', run['archive']['archive_identity'], identity(BASE / 'raw/NATIVE_RESULTS_ARCHIVE.zip'))
    same('inner.member_roster', {x['path']: clean_pin(x) for x in manifest['members']},
         {x['path']: clean_pin(x) for x in downloads['archives'][2]['members'] if x['path'] != 'ARCHIVE_MANIFEST.json'})
    for k in ('completed', 'promoted_fsynced'):
        same('inner.' + k, run['archive'][k], True)
    same('outer.artifacts_count', len(outer['artifacts']), 18)
    for name, pin in outer['artifacts'].items():
        same('outer.artifact:' + name, identity(SAVED / 'native' / name), clean_pin(pin))
    for path in ('raw/logs/science.stdout', 'science_archive/provider/science.stdout'):
        same('outer.byte_copy:' + path, identity(BASE / path), identity(SAVED / 'native/OUTER_RECEIPT.json'))
    for path in ('science_archive/provider/INPUT_PATHS.json', 'science_archive/native/INTENT.json'):
        identity(BASE / path)
    same('input_manifest_copy', identity(SAVED / 'provider/INPUT_PATHS.json'), identity(BASE / 'raw/INPUT_PATHS.json'))
    return run, outer


def sources_and_supply(run, outer, science):
    freeze = load(SAVED / 'source/SOURCE_FREEZE_V1.json')
    same('science.freeze_roster', len(freeze['files']), 19)
    for name, pin in freeze['files'].items():
        same('science.source_bytes:' + name, identity(SAVED / 'source' / name), pin)
    for owner, obj in [('science', science), ('outer', outer)]:
        same(owner + '.source_before', obj['source_before'], freeze['files'])
        same(owner + '.source_after', obj['source_after'], freeze['files'])
        same(owner + '.freeze_digest', obj['source_freeze_sha256'], identity(SAVED / 'source/SOURCE_FREEZE_V1.json')['sha256'])
    af = load(PREPARED / 'SOURCE_FREEZE_ACTIONS_V1.json')
    same('actions.freeze_identity', identity(PREPARED / 'SOURCE_FREEZE_ACTIONS_V1.json'),
         {'bytes': 4309, 'sha256': '75425d6429d3a03bd944bcfb59df8470b066f838903e50c042fb3e8a54a23f1c'})
    same('actions.source_roster', len(af['files']), 28)
    for name, pin in af['files'].items():
        same('actions.prepared_source:' + name, identity(PREPARED / name), pin)
    for k in ('source_before', 'source_after', 'science_sources_before'):
        same('actions.' + k, run[k], af['files'])
    same('actions.source_unchanged', run['source_unchanged'], True)
    same('science.root_modules_unchanged', science['root_module_before'], science['root_module_after'])
    same('science.reuse_modules_unchanged', science['module_before'], science['module_after'])
    for name, digest in science['root_module_before'].items():
        same('science.module_digest:' + name, identity(SAVED / 'source' / name)['sha256'], digest)
    for name, digest in science['module_before'].items():
        same('science.reuse_module_digest:' + name, identity(SAVED / 'source/reuse/science' / name)['sha256'], digest)
    protocol = load(SAVED / 'source/PROTOCOL_V1.json')
    same('science.inputs_before_protocol', science['input_before'], protocol['inputs'])
    same('science.inputs_unchanged', science['input_before'], science['input_after'])
    same('science.inputs_count', len(science['input_before']), 12)
    for obj, name, key in [(run, 'actions', 'scientific_input_manifest'),
                           (outer, 'outer', 'input_manifest_identity'),
                           (outer, 'outer_after', 'input_manifest_after'),
                           (science, 'science', 'input_manifest_identity')]:
        same(name + '.input_manifest', obj[key], identity(BASE / 'raw/INPUT_PATHS.json'))
    sw = load(SAVED / 'source/reuse/data/SOFTWARE_LOCK.json')
    same('science.software_full_lock', science['software'], sw)
    for name, pin in science['prior_capture_identities'].items():
        same('science.prior_capture_identity:' + name, pin['file'], science['input_before'][name])
    supply = load(PREPARED / 'ENVIRONMENT_SUPPLY_LOCK_V1.json')
    A, B, installed = [load(BASE / ('raw/logs/' + n + '.stdout')) for n in ('A', 'B', 'installed')]
    expected = [clean_pin(supply['python_source'])] + [clean_pin(x) for x in supply['wheels'] + supply['assets']]
    expected_multiset = collections.Counter((x['bytes'], x['sha256']) for x in expected)
    same('supply.expected_count', len(expected), 52)
    same('supply.expected_bytes', sum(x['bytes'] for x in expected), 335617260)
    for scope, records in [('after_install', run['supply_after_install']),
                           ('B_before', B['objects_before']), ('B_after', B['objects_after'])]:
        same('supply.' + scope, collections.Counter((x['bytes'], x['sha256']) for x in records), expected_multiset)
    same('supply.A_objects', len(A['objects']), 52)
    same('supply.A_pins', collections.Counter((x['expected_bytes'], x['expected_sha256']) for x in A['objects']), expected_multiset)
    for x in A['objects']:
        check('supply.A_complete:' + x['id'], x['fsynced'] and x['promoted'] and x['written_returned'] == x['expected_bytes'] and x['body_returned'] == x['expected_bytes'] and x['written_prefix_sha256'] == x['expected_sha256'])
    same('supply.A_body_gets', A['body_get_attempts'], 52)
    same('supply.A_body_bytes', A['http_body_bytes_returned'], 335617260)
    check('supply.A_HTTP_cap', A['http_open_attempted'] <= 56 and A['redirect_hops'] <= 4)
    for name, rec in [('A', A), ('B', B), ('installed', installed)]:
        same('supply.' + name + '.completed', rec['completed'], True)
        same('supply.' + name + '.errors', rec['errors'], [])
        same('supply.' + name + '.no_model_load', rec['model_loads'], 0)
        same('supply.' + name + '.lock', rec['lock_identity'], identity(PREPARED / 'ENVIRONMENT_SUPPLY_LOCK_V1.json'))
    for group, expected_count in [('metadata_roster_controls', 8), ('requirement_parser_controls', 12), ('tag_parser_controls', 12)]:
        same('supply.' + group + '.count', len(B[group]), expected_count)
        for entry in B[group]:
            same('supply.' + group + ':' + entry['name'], entry['passed'], True)
    same('supply.wheel_count', len(B['wheel_checks']), 39)
    for wheel in B['wheel_checks']:
        same('supply.wheel_validated:' + wheel['name'], wheel['validated'], True)
        same('supply.wheel_root_metadata:' + wheel['name'], wheel['root_dist_info_metadata_paths'], [wheel['selected_metadata_path']])
        same('supply.wheel_inventory_complete:' + wheel['name'], wheel['metadata_path_inventory_complete'], True)
    same('supply.installed_distribution_count', len(installed['distributions']), 39)
    same('supply.versions', installed['original_five_versions'], sw['packages'])
    same('supply.runtime_version', installed['runtime']['python'], sw['python'])
    same('supply.executable_before', run['base_executable_before'], installed['runtime']['base_executable_identity'])
    same('supply.venv_executable', installed['runtime']['base_executable_identity'], installed['runtime']['venv_executable_identity'])
    for rec in installed['class_files']:
        same('supply.installed_class:' + rec['declared_class'], rec['sha256'], sw['official_class_source_sha256'][rec['declared_class']])
    TRACE['supply_summary'] = {
        'objects': 52, 'wheels': 39, 'assets': 12, 'python_archive': 1,
        'body_gets': A['body_get_attempts'], 'http_opens': A['http_open_attempted'],
        'body_bytes_returned': A['http_body_bytes_returned'],
        'software': sw, 'setup_runtime': run['setup_runtime'],
        'installed_runtime': installed['runtime'],
        'installed_RECORD_targets_exhaustively_hashed': installed['RECORD_target_files_exhaustively_hashed'],
        'large_assets_rehashed_by_this_review': False,
    }
    return protocol


def records_and_routes(s, gate, protocol):
    expected_stages = {'parent_kl_teacher': 12, 'kl_teacher': 12,
                       'parent_kl_protect': 32, 'kl_protect': 32,
                       'parent_kl_new32': 32, 'kl_new32': 32,
                       'parent_kl_free': 12, 'kl_free': 12}
    same('calls.protocol_stages', protocol['stage_caps'], expected_stages)
    records = s['forward_records']
    same('calls.count', len(records), 176)
    same('calls.order', [x['call_id'] for x in records], list(range(1, 177)))
    stage_counts = collections.Counter(x['stage'] for x in records)
    same('calls.stage_counts', dict(stage_counts), expected_stages)
    positions = collections.Counter()
    byid = {x['call_id']: x for x in records}
    for row in records:
        cid = str(row['call_id'])
        same('call.length:' + cid, row['input_length'], len(row['input_ids']))
        positions[row['stage']] += len(row['input_ids'])
        for flag in ('finite', 'returned', 'validated', 'invocation_attempted'):
            same('call.' + flag + ':' + cid, row[flag], True)
        same('call.caches_disabled:' + cid, set(row['nonnull_cache_fields'].values()), {False})
    same('calls.total_positions', sum(positions.values()), 2272)
    for name, n in expected_stages.items():
        same('calls.stage_ledger:' + name, s['evaluator_counts']['by_stage'][name],
             {'attempted': n, 'invocations': n, 'returned': n, 'validated': n})
        same('calls.stage_positions:' + name, positions[name],
             438 if name.endswith('protect') else 458 if name.endswith('new32') else 120)
    for k in ('attempted', 'invoked', 'returned', 'native_schema_validated'):
        same('calls.global:' + k, s['forward_counts'][k], 176)
    for k in ('reserved_input_positions', 'invoked_input_positions', 'returned_input_positions', 'validated_input_positions'):
        same('calls.positions:' + k, s['forward_counts'][k], 2272)
    same('calls.parent_count', s['baseline_model_forward_calls'], 88)
    events = lines(SCI / 'FORWARD_EVENTS.jsonl')
    same('events.count', len(events), 352)
    for i, row in enumerate(records):
        start, end = events[2*i:2*i+2]
        same('events.started:' + str(i+1), start['event'], 'started')
        same('events.returned:' + str(i+1), end['event'], 'returned')
        same('events.completed_record:' + str(i+1), {k: v for k, v in end.items() if k != 'event'}, row)
        for k in ('call_id', 'input_ids', 'input_length', 'stage', 'label'):
            same('events.start_binding:' + str(i+1) + ':' + k, start[k], row[k])
        for k in ('returned', 'validated', 'invocation_attempted'):
            same('events.start_false:' + str(i+1) + ':' + k, start[k], False)
    route_events = lines(SCI / 'ROUTE_EVENTS.jsonl')
    links = s['routing_call_links']
    same('routes.events_count', len(route_events), 164)
    same('routes.links_count', len(links), 164)
    same('routes.hooks_count', len(gate['hooks']), 164)
    same('routes.query_count', len(gate['queries']), 88)
    same('routes.calls', [x['call_id'] for x in route_events], list(range(13, 177)))
    same('routes.work_equal', s['gate_work'], gate['work'])
    same('routes.work_literal', gate['work'], {
        'distance_coordinates': 135168, 'domain_word_inspections': 11264,
        'field_hooks': 88, 'hook_attempts': 164, 'hook_returns': 164,
        'logical_copy_bytes_returned': 251904, 'parent_reference_hooks': 76,
        'quantizations_returned': 11264, 'queries_attempted': 88,
        'queries_returned': 88, 'row_copy_attempts': 164, 'row_copy_returns': 164})
    query_byid = {x['query']: x for x in gate['queries']}
    same('routes.query_sequence', sorted(query_byid), list(range(1, 89)))
    for event, hook, link in zip(route_events, gate['hooks'], links):
        cid = event['call_id']
        row = byid[cid]
        same('route.hook_copy:' + str(cid), event['hook'], hook)
        same('route.link_call:' + str(cid), link['call_id'], cid)
        for key in ('route', 'cell_index', 'role', 'query', 'selected_rows_sha256', 'hidden_sha256'):
            same('route.link:' + str(cid) + ':' + key, link[key], hook[key])
        same('route.forward_hidden:' + str(cid), hook['hidden_sha256'], row['hidden_sha256'])
        same('route.input_shape:' + str(cid), hook['input_shape'], [1, row['input_length'], 128])
        same('route.link_shape:' + str(cid), link['head_input_shape'], hook['input_shape'])
        same('route.stage:' + str(cid), link['stage'], row['stage'])
        for flag in ('copy_attempted', 'copy_returned', 'returned'):
            same('route.' + flag + ':' + str(cid), hook[flag], True)
        same('route.copy_bytes:' + str(cid), hook['logical_rows_written_bytes'], 1536)
        if row['stage'].startswith('parent_'):
            same('route.parent_role:' + str(cid), hook['role'], 'parent')
            same('route.parent_query:' + str(cid), event['query'], None)
            same('route.parent_selected:' + str(cid), hook['route'], 0)
        else:
            same('route.candidate_role:' + str(cid), hook['role'], 'candidate')
            query = query_byid[hook['query']]
            same('route.query_record:' + str(cid), event['query'], query)
            for k in ('route', 'cell_index', 'hidden_sha256'):
                same('route.query_link:' + str(cid) + ':' + k, query[k], hook[k])
            check('route.query_complete:' + str(cid), query['valid_domain'] and query['returned'] and query['words_inspected'] == 128 and query['distance_coordinates'] == 1536 and len(query['quantized']) == 128 and len(query['distances']) == 12)
    TRACE['call_summary'] = {'model_calls': 176, 'parent_calls': 88, 'candidate_calls': 88,
        'input_positions': 2272, 'stage_calls': dict(stage_counts), 'stage_positions': dict(positions),
        'forward_events': 352, 'route_events': 164, 'gate_queries': 88,
        'parent_reference_hooks': 76, 'initial_parent_anchors_without_hook': 12}
    return byid


def scientific_state(s, gate, c, byid):
    same('science.status', s['status'], 'completed_matched_pass_historical_drift')
    for flag in ('completed', 'all_stages_completed', 'matched_scientific_gates_passed',
                 'parent_restored_bitwise', 'candidate_frozen_before_first_candidate_forward',
                 'all_input_assets_present_and_hashed_before_numeric_imports'):
        same('science.true:' + flag, s[flag], True)
    for flag in ('historical_gates_passed', 'combined_gates_passed',
                 'native_arithmetic_contract_verified', 'automatic_retry',
                 'general_knowledge_or_fresh_holdout_claim'):
        same('science.false:' + flag, s[flag], False)
    for flag in ('optimizer_or_backprop_calls', 'solver_calls', 'HIA_calls', 'tokenizer_operations', 'radius_changes'):
        same('science.zero:' + flag, s[flag], 0)
    for flag in ('parent_restore_attempted', 'parent_restore_completed',
                 'capture_constructor_attempted', 'capture_constructor_returned',
                 'capture_close_attempted', 'capture_close_returned',
                 'gate_constructor_attempted', 'gate_constructor_returned',
                 'gate_install_attempted', 'gate_install_returned',
                 'gate_remove_attempted', 'gate_remove_returned'):
        same('science.once:' + flag, s[flag], 1)
    same('science.cleanup_errors', s['cleanup_errors'], [])
    same('science.capture_cleanup_errors', s['native_capture_cleanup_details'], [])
    same('science.all_matched_gates', set(s['matched_scientific_gates'].values()), {True})
    same('science.matched_gate_count', len(s['matched_scientific_gates']), 8)
    same('science.history_gate', s['historical_gates'], {'historical_actual_hidden_and_unedited_logits_bitwise': False})
    same('state.parent_fields', len(s['parent_parameter_state']), 76)
    same('state.restoration', s['restored_parent_state'], s['parent_parameter_state'])
    same('state.observation_count', len(s['parameter_state_observations']), 7)
    for rec in s['parameter_state_observations']:
        same('state.observation:' + rec['label'], {k: rec[k] for k in ('attempted', 'completed', 'fields', 'raw_memory_bytes_hashed')},
             {'attempted': 1, 'completed': 1, 'fields': 76, 'raw_memory_bytes_hashed': 56270848})
    same('state.stage_count', len(s['stage_parameter_states']), 4)
    head = 'lm_head.weight'
    for stage in s['stage_parameter_states']:
        name = stage['label']
        same('state.stage_roster:' + name, set(stage['state']), set(s['parent_parameter_state']))
        for key, pin in stage['state'].items():
            expected = stage['expected_head_identity'] if key == head else s['parent_parameter_state'][key]
            same('state.stage:' + name + ':' + key, pin, expected)
        same('state.stage_selected_gate:' + name, stage['matches_bound_selected_state'], True)
        if stage['last_route'] == 0:
            same('state.parent_selected_head:' + name, stage['expected_head_identity'], s['parent_parameter_state'][head])
    graph = s['native_graph_contract']
    same('graph.fullhead', graph['head_shape'], [50304, 128])
    same('graph.class', graph['head_forward_class'], 'torch.nn.Linear')
    for key in ('head_forward_replaced', 'separate_three_row_matmul', 'hardware_kernel_graph_introspection'):
        same('graph.false:' + key, graph[key], False)
    for key in ('candidate_route_uses_only_actual_hidden', 'capture_is_readonly', 'exclusive_serial_model_owner', 'one_full_body_per_model_call', 'cache_disabled', 'explicit_parent_counterfactual_role'):
        same('graph.true:' + key, graph[key], True)
    loader = load(SCI / 'LOAD_SCHEMA.private.json')
    same('loader.copy', s['loader_schema'], loader)
    for key in ('checkpoint_inspections_attempted', 'checkpoint_inspections_completed', 'expected_inspections_attempted', 'expected_inspections_completed', 'mapping_object_checks'):
        same('loader.' + key, loader[key], 76)
    for key in ('checkpoint_schema', 'expected_schema', 'key_mapping', 'dtype_copy_semantics'):
        same('loader.roster:' + key, len(loader[key]), 76)
    same('loader.head_alias_count', loader['actual_output_parameter_alias_count'], 1)
    same('loader.head_key', loader['actual_output_parameter_key'], head)
    same('loader.unique_rename', loader['key_mapping']['embed_out.weight'], head)
    for k, v in loader['key_mapping'].items():
        same('loader.mapping:' + k, v, head if k == 'embed_out.weight' else k)
    same('loader.shape_mismatches', loader['shape_mismatches'], [])
    for key, val in s['load_counts'].items():
        same('loader.once:' + key, val, 1)
    same('construction.identity', s['construction_record'], identity(SCI / 'ROBUST_CONSTRUCTION.json'))
    same('construction.trace_copy', s['construction_work'], c['trace'])
    same('construction.candidate_identity', s['candidate_rows_identity'], c['candidate'])
    candidate = base64.b64decode(c['candidate_base64'], validate=True)
    same('construction.opaque_candidate_bytes', ident_bytes(candidate), c['candidate'])
    same('construction.bundle_bytes', len(candidate), 18432)
    same('construction.reserve', rational(c['reserve_parameter']), Fraction(1, 64))
    same('construction.count', s['candidate_constructions'], 1)
    same('construction.RNE_records_count', sum(len(x['rounding_records']) for x in c['cells']), 1536)
    same('construction.trace_RNE', (c['trace']['rne_attempted'], c['trace']['rne_returned']), (1536, 1536))
    same('construction.cells', len(c['cells']), 12)
    for i, cell in enumerate(c['cells']):
        same('construction.cell_index:' + str(i), cell['cell'], i)
        check('construction.completed:' + str(i), cell['completed'] and cell['conditional_certificate_passed'])
        same('construction.anchor_call:' + str(i), cell['parent_call_id'], i+1)
        same('construction.anchor_hash:' + str(i), cell['anchor_hidden']['sha256'], byid[i+1]['hidden_sha256'])
        same('construction.anchor_logits:' + str(i), cell['parent_native_logits']['sha256'], byid[i+1]['logits_sha256'])
        same('construction.patch_segment:' + str(i), ident_bytes(candidate[1536*i:1536*(i+1)]), clean_pin(cell['absolute_patch']))
    same('construction.not_native_contract', c['native_arithmetic_contract_verified'], False)
    same('construction.protection_unused', c['protection_data_used_in_construction'], False)
    same('construction.geometry_unchanged', c['geometry_changed'], False)
    same('gate.body_identity', gate['body'], s['gate_body_identity'])
    same('gate.candidate_identity', gate['candidate'], c['candidate'])
    same('gate.installed', gate['installed'], True)
    same('gate.removed', gate['removed'], True)
    TRACE['construction_summary'] = {
        'reserve': c['reserve_parameter'], 'candidate': c['candidate'],
        'trace': c['trace'], 'numerical_RNE_or_certificate_recomputed_here': False,
        'native_arithmetic_contract_verified': False,
        'no_protection_inputs_used_in_construction': not c['protection_data_used_in_construction'],
    }


def pairs_and_gates(s, byid):
    pairs = s['matched_pairs']
    same('pairs.count', len(pairs), 88)
    same('pairs.cover_all_calls', sorted([x[k] for x in pairs for k in ('candidate_call_id', 'parent_call_id')]), list(range(1, 177)))
    for x in pairs:
        cid, pid = x['candidate_call_id'], x['parent_call_id']
        a, b = byid[pid], byid[cid]
        for k in ('input_ids', 'input_length', 'hidden_sha256', 'label'):
            same('pair.forward:' + str(cid) + ':' + k, a[k], b[k])
        same('pair.stage:' + str(cid), a['stage'], 'parent_' + b['stage'])
        for k in ('same_input_ids', 'same_raw_hidden', 'same_unedited_logits', 'all_unmodified_competitor_logits_bitwise'):
            same('pair.true:' + str(cid) + ':' + k, x[k], True)
        for rec, digest_key in [('hidden', 'hidden_sha256'), ('logits', 'logits_sha256')]:
            same('pair.before_sha:' + str(cid) + ':' + rec, x[rec]['before_sha256'], a[digest_key])
            same('pair.after_sha:' + str(cid) + ':' + rec, x[rec]['after_sha256'], b[digest_key])
        same('pair.hidden_bitwise:' + str(cid), x['hidden']['full_bitwise_equal'], True)
        same('pair.unedited_bitwise:' + str(cid), x['logits']['unexcluded_bitwise_equal'], True)
        same('pair.unedited_changed:' + str(cid), x['logits']['changed_unexcluded_bit_patterns'], 0)
        if x['route'] == 0:
            same('pair.parent_route_full_equal:' + str(cid), x['logits']['full_bitwise_equal'], True)
        if b['stage'] != 'kl_teacher':
            same('pair.parent_immediately_before:' + str(cid), pid, cid-1)
    same('teacher.count', len(s['teacher']), 12)
    teacher_margins = []
    for i, row in enumerate(s['teacher']):
        cid = row['call_id']
        same('teacher.call:' + str(i), cid, i+13)
        same('teacher.parent_call:' + str(i), row['parent_call_id'], i+1)
        same('teacher.cell:' + str(i), (row['cell_index'], row['expected_cell_index'], row['route']), (i, i, i+1))
        same('teacher.argmax:' + str(i), row['argmax'], row['target'])
        m = rational(row['margin_exact']); teacher_margins.append(m)
        check('teacher.unit_margin:' + str(i), m >= 1 and row['margin_at_least_one'] and row['compressed_margin_exactly_matches'])
        same('teacher.record_label:' + str(i), row['id'], byid[cid]['label'])
    same('protection.count', len(s['exposed64_protection']), 64)
    protected_margins = []
    for i, row in enumerate(s['exposed64_protection']):
        cid = row['call_id']
        same('protection.index:' + str(i), row['index'], i)
        same('protection.parent_route:' + str(i), (row['route'], row['cell_index']), (0, None))
        same('protection.parent_call:' + str(i), row['parent_call_id'], cid-1)
        same('protection.same_hash:' + str(i), row['before_sha256'], row['after_sha256'])
        same('protection.before_record:' + str(i), row['before_sha256'], byid[cid-1]['logits_sha256'])
        same('protection.after_record:' + str(i), row['after_sha256'], byid[cid]['logits_sha256'])
        for k in ('passed', 'argmax_unchanged', 'full_bitwise_equal', 'full_vocabulary_parent_bitwise_equal', 'max_difference_at_most_1_over_5000'):
            same('protection.true:' + str(i) + ':' + k, row[k], True)
        same('protection.width:' + str(i), row['width'], 50304)
        same('protection.changed_words:' + str(i), row['changed_bit_patterns'], 0)
        m = rational(row['max_abs_difference_exact']); protected_margins.append(m)
        same('protection.exact_max:' + str(i), m, Fraction(0))
        same('protection.exact_KL_upper:' + str(i), rational(row['parent_to_candidate_kl_upper_exact']), Fraction(0))
        kl = row['full_vocabulary_KL']
        check('protection.KL_scope:' + str(i), kl['used_complete_vocabulary'] and kl['vocabulary'] == 50304 and kl['temperature'] == 1 and kl['is_acceptance_gate'] is False and kl['strict_real_softmax_interval'] is None)
        same('protection.reported_KL:' + str(i), kl['parent_to_candidate_KL_F64'], 0.0)
    same('free.sequence_count', len(s['free']), 4)
    free_margins = []
    for i, chain in enumerate(s['free']):
        same('free.generated:' + str(i), chain['generated_ids'], [2502, 4797, 0])
        same('free.target:' + str(i), chain['target_ids'], chain['generated_ids'])
        same('free.steps:' + str(i), len(chain['steps']), 3)
        same('free.calls:' + str(i), chain['forward_calls'], 3)
        same('free.cap:' + str(i), chain['generation_cap'], 3)
        check('free.terminal:' + str(i), chain['exact_sequence_including_eos'] and chain['stopped_on_eos'] and not chain['other_early_stop_conditions_used'])
        for j, step in enumerate(chain['steps']):
            cid = step['call_id']; rec = byid[cid]
            same('free.step_index:' + str(cid), step['step'], j)
            same('free.argmax:' + str(cid), step['argmax'], chain['generated_ids'][j])
            same('free.expected_target:' + str(cid), step['target'], chain['target_ids'][j])
            same('free.inputlength:' + str(cid), step['input_length'], rec['input_length'])
            same('free.teacher_prefix:' + str(cid), step['matched_target_prefix_before_step'], True)
            if j:
                prev = byid[chain['steps'][j-1]['call_id']]
                same('free.actual_recursion:' + str(cid), rec['input_ids'], prev['input_ids'] + [chain['generated_ids'][j-1]])
            m = rational(step['margin_exact']); free_margins.append(m)
            check('free.unit_margin:' + str(cid), m >= 1 and step['margin_at_least_one'] and step['compressed_margin_exactly_matches'])
    histories = s['historical_comparisons']
    same('history.count', len(histories), 88)
    same('history.candidate_roster', sorted(x['call_id'] for x in histories), sorted(x['candidate_call_id'] for x in pairs))
    for h in histories:
        cid = h['call_id']
        same('history.actual_hidden:' + str(cid), h['hidden']['after_sha256'], byid[cid]['hidden_sha256'])
        same('history.actual_logits:' + str(cid), h['logits']['after_sha256'], byid[cid]['logits_sha256'])
        same('history.gate_definition:' + str(cid), h['historical_bitwise_gate'], h['hidden']['full_bitwise_equal'] and h['logits']['unexcluded_bitwise_equal'])
        same('history.reference_available:' + str(cid), h['reference_available_for_actual_prefix'], True)
        same('history.retained:' + str(cid), h['retained_as_independent_adverse_or_positive_evidence'], True)
        same('history.edited_values_not_gate:' + str(cid), h['historical_edited_values_are_a_gate'], False)
    same('history.all_bitwise_gates_failed', sum(x['historical_bitwise_gate'] for x in histories), 0)
    for stage, info in s['stage_artifacts'].items():
        n = sum(x['stage'] == stage for x in byid.values())
        same('stage.identity:' + stage, identity(SCI / info['path']), clean_pin(info))
        for name, dtype, shape, size in [('call_ids', 'int64', [n], n*8), ('hidden', 'float32', [n, 128], n*128*4), ('logits', 'float32', [n, 50304], n*50304*4)]:
            a = info['arrays'][name]
            same('stage.array_schema:' + stage + ':' + name, (a['dtype'], a['shape'], a['bytes']), (dtype, shape, size))
        same('stage.payload_sum:' + stage, info['raw_payload_bytes'], sum(x['bytes'] for x in info['arrays'].values()))
        same('stage.container_size:' + stage, info['bytes'], info['raw_payload_bytes'] + info['header_and_zip_bytes'])
        if not stage.startswith('parent_'):
            same('stage.paired_hidden_SHA:' + stage, info['arrays']['hidden'], s['stage_artifacts']['parent_' + stage]['arrays']['hidden'])
        if stage in ('kl_protect', 'kl_new32'):
            same('stage.paired_logits_SHA:' + stage, info['arrays']['logits'], s['stage_artifacts']['parent_' + stage]['arrays']['logits'])
    same('stage.array_count', sum(len(x['arrays']) for x in s['stage_artifacts'].values()), 24)
    TRACE['scientific_summary'] = {
        'status': s['status'], 'matched_gates': s['matched_scientific_gates'],
        'matched_scientific_gates_passed': True, 'historical_gates_passed': False,
        'combined_gates_passed': False, 'teacher_count': 12,
        'teacher_minimum_saved_exact_margin': rational_record(min(teacher_margins)),
        'free_count': 4, 'free_minimum_saved_exact_margin': rational_record(min(free_margins)),
        'protection_count': 64, 'maximum_saved_protection_error': rational_record(max(protected_margins)),
        'history_comparisons': 88, 'history_bitwise_passes': 0,
        'history_hidden_bitwise_passes': sum(x['hidden']['full_bitwise_equal'] for x in histories),
        'history_unedited_logits_bitwise_passes': sum(x['logits']['unexcluded_bitwise_equal'] for x in histories),
        'parent_restored_fields': 76, 'fresh_holdout': False,
        'numeric_NPZ_margin_recomputation_here': False,
    }


def terminal_and_cost(run, outer, s):
    meta = load(BASE / 'RUN_METADATA.json')
    identity(BASE / 'ORIGINAL_JOB_LOG.txt')
    same('actions.run_id', meta['run']['id'], 53138931715)
    same('actions.head', meta['run']['head_sha'], '69484581c57cac09b493b52e65925f0df83f0212')
    same('actions.run_status', (meta['run']['status'], meta['run']['conclusion'], meta['run']['run_attempt']), ('completed', 'success', 1))
    jobs = meta['jobs']['jobs']
    same('actions.job_count', len(jobs), 1)
    same('actions.job_terminal', (jobs[0]['id'], jobs[0]['status'], jobs[0]['conclusion']), (164552028040, 'completed', 'success'))
    for a in meta['artifacts']['artifacts']:
        file_name = 'PFT_Native176_Delivery_53138931715.zip' if 'delivery' in a['name'] else 'PFT_Native176_Raw_53138931715.zip'
        same('actions.artifact_bytes:' + str(a['id']), a['size_in_bytes'], identity(BASE / file_name)['bytes'])
        same('actions.artifact_digest:' + str(a['id']), a['digest'], 'sha256:' + identity(BASE / file_name)['sha256'])
    same('actions.context_head', run['actions_context']['head_sha'], meta['run']['head_sha'])
    same('actions.context_run', str(run['actions_context']['run_id']), str(meta['run']['id']))
    same('actions.context_repository', run['actions_context']['repository'], 'TrillionniumFoundation/hepta-private-ci')
    for flag in ('completed', 'environment_metadata_passed', 'scientific_completed', 'matched_scientific_gates_passed', 'inventory_complete'):
        same('actions.true:' + flag, run[flag], True)
    for flag in ('terminal_unknown', 'historical_gates_passed', 'combined_gates_passed', 'scientific_gates_passed', 'automatic_retry', 'old_cloud_request_replayed', 'normal_hepta_compute_request'):
        same('actions.false:' + flag, run[flag], False)
    same('actions.errors', run['errors'], [])
    same('actions.phase_roster', [x['name'] for x in run['phases']], ['A', 'B', 'venv', 'install', 'pip_check', 'installed', 'science'])
    phase_costs = []
    for phase in run['phases']:
        name = phase['name']
        for flag in ('start_attempted', 'handle_returned', 'primary_terminal_received', 'completed', 'owned_tree_empty', 'complete_owned_cost_available'):
            same('phase.true:' + name + ':' + flag, phase[flag], True)
        for flag in ('terminal_unknown', 'automatic_retry'):
            same('phase.false:' + name + ':' + flag, phase[flag], False)
        same('phase.exit:' + name, phase['primary_exit_code'], 0)
        same('phase.errors:' + name, phase['errors'], [])
        same('phase.cleanup_errors:' + name, phase['cleanup_errors'], [])
        for stream in ('stdout', 'stderr'):
            same('phase.stream:' + name + ':' + stream, identity(BASE / ('raw/logs/' + name + '.' + stream)), phase[stream])
            check('phase.stream_cap:' + name + ':' + stream, phase[stream]['bytes'] <= phase[stream + '_cap'])
        if 'worker_file_identity' in phase:
            same('phase.file_stdout_identity:' + name, phase['worker_file_identity'], phase['stdout'])
            same('phase.file_stdout_preserved:' + name, phase['worker_file_content_preserved_as_stdout'], True)
        cpu = sum(x['user_seconds'] + x['system_seconds'] for x in phase['wait4'])
        rss = max(x['peak_rss_kib'] for x in phase['wait4'])
        check('phase.whole_CPU:' + name, math.isclose(cpu, phase['whole_owned_cpu_seconds'], abs_tol=1e-12, rel_tol=0))
        check('phase.raw_CPU:' + name, math.isclose(cpu, phase['raw_wait4_cpu_sum_seconds'], abs_tol=1e-12, rel_tol=0))
        same('phase.whole_RSS:' + name, rss, phase['raw_wait4_peak_rss_max_kib'])
        for rec in phase['wait4']:
            same('phase.wait4_exit:' + name + ':' + str(rec['pid']), rec['exit_code'], 0)
        check('phase.cpu_cap:' + name, cpu < phase['limits']['cpu_seconds'][0])
        phase_costs.append({'phase': name, 'pid': phase['pid'], 'wait4_records': len(phase['wait4']),
                            'whole_owned_cpu_seconds': cpu, 'wall_seconds_through_cleanup': phase['wall_seconds_through_cleanup'],
                            'maximum_recorded_peak_RSS_KiB': rss})
    for flag in ('child_terminal_received', 'child_handle_available', 'complete_child_cost_available', 'completed', 'scientific_completed', 'cleanup_completed', 'inventory_complete'):
        same('outer.true:' + flag, outer[flag], True)
    for flag in ('terminal_unknown', 'retention_incomplete', 'automatic_retry'):
        same('outer.false:' + flag, outer[flag], False)
    same('outer.status', outer['status'], 'accepted_scientific_terminal')
    same('outer.exit', outer['child_exit_code'], 0)
    same('outer.errors', outer['errors'], [])
    same('outer.cleanup_errors', outer['cleanup_errors'], [])
    same('outer.start', (outer['child_start_attempted'], outer['child_handle_returned']), (1, 1))
    same('outer.kill_not_needed', (outer['cleanup_kill_attempted'], outer['cleanup_kill_sent']), (0, 0))
    usage = outer['observed_wait4_usage']
    check('outer.CPU_sum', math.isclose(usage['cpu_user_seconds'] + usage['cpu_system_seconds'], outer['whole_child_tree_cpu_seconds'], rel_tol=0, abs_tol=1e-12))
    same('outer.RSS', usage['peak_rss_kib'], outer['waited_process_peak_rss_kib'])
    same('outer.child_result_pin', outer['child_result_identity'], identity(SCI / 'MATCHED_NATIVE_RESULTS.json'))
    for key, value in outer['child_reported'].items():
        if key in s:
            same('outer.result_projection:' + key, value, s[key])
    same('outer.no_reported_failure', outer['child_reported']['failure'], None)
    same('outer.actions_identity', run['scientific_outer_receipt_identity'], identity(SAVED / 'native/OUTER_RECEIPT.json'))
    stdout = load(SAVED / 'native/native.stdout')
    same('science.stdout_result_pin', stdout['result'], identity(SCI / 'MATCHED_NATIVE_RESULTS.json'))
    for k in ('status', 'completed', 'forward_counts', 'matched_scientific_gates_passed', 'historical_gates_passed', 'combined_gates_passed'):
        same('science.stdout_projection:' + k, stdout[k], s[k])
    stderr = (SAVED / 'native/native.stderr').read_bytes()
    same('science.stderr_identity', ident_bytes(stderr), identity(SAVED / 'native/native.stderr'))
    same('science.stderr_literal', stderr.decode('utf-8'), '[transformers] `past_key_values`/`cache_params` are deprecated. Use `cache` instead.\n')
    science_bytes = sum(pin['bytes'] for name, pin in outer['artifacts'].items() if name.startswith('science/'))
    check('budget.science_48MiB', science_bytes <= 48 * 1024 * 1024)
    check('budget.inner_52MiB', identity(BASE / 'raw/NATIVE_RESULTS_ARCHIVE.zip')['bytes'] <= 52 * 1024 * 1024)
    check('budget.raw_64MiB', run['artifact_total_before_final_receipt'] + identity(BASE / 'raw/RUN_RECEIPT.json')['bytes'] <= 64 * 1024 * 1024)
    check('budget.science_envelope', run['scientific_envelope']['wall_seconds_through_archive'] <= 600)
    check('budget.outer_wall', outer['whole_child_tree_wall_seconds'] <= 480)
    check('budget.model_CPU', outer['whole_child_tree_cpu_seconds'] < 450)
    same('process_limits_saved', s['limits'], load(SCI / 'PROCESS_LIMITS.json'))
    TRACE['cost_summary'] = {
        'phase_costs': phase_costs,
        'phase_CPU_sum_excludes_Actions_setup_and_owner': sum(x['whole_owned_cpu_seconds'] for x in phase_costs),
        'scientific_child': {'whole_CPU_seconds': outer['whole_child_tree_cpu_seconds'],
                            'whole_wall_seconds': outer['whole_child_tree_wall_seconds'],
                            'peak_RSS_KiB': outer['waited_process_peak_rss_kib']},
        'scientific_child_prefix': s['cost_before_receipt'],
        'scientific_outer_prefix': outer['parent_cost_before_final_receipt'],
        'actions_owner_prefix': run['owner_cost_before_final_receipt'],
        'setup_python_cpu_rss': run['setup_python_cpu_rss_download_attempts'],
        'monetary': run['provider_cost_or_monetary_cost'],
        'nested_scientific_costs_must_not_be_added_to_science_phase': True,
        'RSS_maxima_are_not_simultaneous_process_sum': True,
        'science_file_bytes': science_bytes,
        'stderr_utf8': stderr.decode('utf-8'),
    }


def main():
    try:
        identity(Path(__file__))
        run, outer = custody()
        s = load(SCI / 'MATCHED_NATIVE_RESULTS.json')
        gate = load(SCI / 'GATE_TRACE.json')
        c = load(SCI / 'ROBUST_CONSTRUCTION.json')
        protocol = sources_and_supply(run, outer, s)
        byid = records_and_routes(s, gate, protocol)
        scientific_state(s, gate, c, byid)
        pairs_and_gates(s, byid)
        terminal_and_cost(run, outer, s)
        TRACE['completed'] = True
    except Exception as exc:
        TRACE['errors'].append({'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()})
    finally:
        TRACE['inputs_before'] = dict(SEEN)
        for name, pin in list(SEEN.items()):
            path = Path(name) if name.startswith('/') else BASE / name
            try:
                current = hash_file(path, remember=False)
                TRACE['inputs_after'][name] = current
                same('review.input_unchanged:' + name, current, pin)
            except Exception as exc:
                TRACE['errors'].append({'type': type(exc).__name__, 'message': str(exc), 'path': name})
        TRACE['checks_attempted'] = len(TRACE['checks'])
        TRACE['checks_passed'] = sum(x['passed'] for x in TRACE['checks'])
        TRACE['all_passed'] = TRACE['completed'] and not TRACE['errors'] and TRACE['checks_passed'] == TRACE['checks_attempted']
        TRACE['status'] = 'SAVED_RECORD_REVIEW_PASSED' if TRACE['all_passed'] else 'SAVED_RECORD_REVIEW_FAILED_OR_INCOMPLETE'
        TRACE['review_cost_prefix'] = {'self_CPU_seconds': time.process_time()-CPU0,
                                      'wall_seconds': time.monotonic()-WALL0,
                                      'scope': 'This read-only review only; excludes final JSON serialization and process exit.'}
        OUT.parent.mkdir(exist_ok=True)
        with OUT.open('x', encoding='utf-8') as f:
            json.dump(TRACE, f, ensure_ascii=False, sort_keys=True, indent=2)
            f.write('\n')
        print(json.dumps({'status': TRACE['status'], 'checks': TRACE['checks_attempted'],
                          'passed': TRACE['checks_passed'], 'errors': TRACE['errors'],
                          'failed_checks': [x for x in TRACE['checks'] if not x['passed']],
                          'output': str(OUT)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
