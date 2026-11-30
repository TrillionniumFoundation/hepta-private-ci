"""Recover three original heads and construct the predeclared GD eighth once.

No checkpoint inference, fitting, policy evaluation, graph build or sampling.
Private inputs are CLI paths. The public seal contains only hashes and scalars.
"""
import ast
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import zipfile

START, CPU = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
signal.alarm(45)
if not sys.dont_write_bytecode or sys.byteorder != 'little' or 0 not in os.sched_getaffinity(0):
    raise RuntimeError('explicit -B, little-endian CPU0 required')
os.sched_setaffinity(0, {0})
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'

ROOT, OUT = map(Path, sys.argv[1:])
OUT.mkdir(exist_ok=False)
WORK = dict(original_bundles_authenticated=0, whole_members_authenticated=0,
    original_owner_chains_authenticated=0, original_frames_authenticated=0,
    original_head_bytes_recovered=0, new_damped_head_constructions=0,
    new_model_serializations=0, model_decodes=0, complete_head_checks=0,
    protected_model_checks=0, exact_ball_checks=0, hidden_calls=0,
    readout_calls=0, DP_calls=0, solver_calls=0, training_steps=0,
    study_entropy_calls=0, new_worlds=0, GEN_quality_calls=0)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def parsed(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                raise ValueError('duplicate JSON key')
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda s: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def checked(raw, expected):
    if pin(raw) != expected:
        raise ValueError('complete original bytes disagree with frozen pin')
    return raw


def save(name, raw):
    if Path(name).name != name:
        raise ValueError('flat output only')
    with (OUT / name).open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    if (OUT / name).read_bytes() != raw:
        raise IOError('complete output readback')
    return pin(raw)


def members(raw, manifest_name):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or z.testzip() is not None:
            raise ValueError('complete archive CRC and unique names')
        if any(n.startswith('/') or '..' in Path(n).parts for n in names):
            raise ValueError('unsafe archive member')
        manifest = parsed(z.read(manifest_name))
        if set(names) != set(manifest) | {manifest_name}:
            raise ValueError('exact manifest coverage')
        result = {n: checked(z.read(n), p) for n, p in manifest.items()}
    WORK['whole_members_authenticated'] += len(result)
    return result


def npy(raw):
    if raw[:6] != b'\x93NUMPY' or raw[6:8] not in (b'\x01\x00', b'\x02\x00', b'\x03\x00'):
        raise ValueError('bounded original NPY')
    start = 10 if raw[6] == 1 else 12
    n = struct.unpack('<H' if start == 10 else '<I', raw[8:start])[0]
    if n > 16384 or start + n > len(raw):
        raise ValueError('bounded NPY header')
    info = ast.literal_eval(raw[start:start+n].decode('utf8' if raw[6] == 3 else 'latin1'))
    if set(info) != {'descr', 'fortran_order', 'shape'} or info['fortran_order'] is not False:
        raise ValueError('complete C-order primitive array')
    return info, raw[start+n:]


def original_head_frame(stream, item):
    at = item['offset']; n = struct.unpack('>Q', stream[at:at+8])[0]
    body = stream[at+40:at+40+n]
    if stream[:8] != b'HBFQ1\r\n\x00' or n != item['payload_bytes'] or len(body) != n:
        raise ValueError('original frame extent')
    if pin(body)['sha256'] != item['payload_sha256'] or stream[at+8:at+40].hex() != item['payload_sha256']:
        raise ValueError('original complete frame SHA')
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        if len(z.namelist()) != len(set(z.namelist())) or z.testzip() is not None:
            raise ValueError('complete NPZ CRC')
        record_info, record_raw = npy(z.read('_record.npy'))
        if record_info['descr'] != '|u1' or record_info['shape'] != (len(record_raw),):
            raise ValueError('original byte record')
        record = parsed(record_raw); arrays = {}
        if set(z.namelist()) != {k+'.npy' for k in record['arrays']} | {'_record.npy'}:
            raise ValueError('all original frame arrays')
        for name, expected in record['arrays'].items():
            info, words = npy(z.read(name+'.npy'))
            if dict(dtype=info['descr'], shape=list(info['shape']), **pin(words)) != expected:
                raise ValueError('original complete NPY words')
            arrays[name] = words
    if (record['fit'], record['stage']) != (item['fit'], item['stage']):
        raise ValueError('original frame identity')
    WORK['original_frames_authenticated'] += 1
    return record, arrays


def owner_chain(bundle, prefix, protocol_raw):
    request = bundle[prefix+'REQUEST.json']; final = parsed(bundle[prefix+'owner/OWNED_FINAL.json'])
    process = parsed(bundle[prefix+'owner/PROCESS_RESULT.json']); outer = parsed(bundle[prefix+'OUTER_EXIT.json'])
    if (final['terminal'] != 'SUCCEEDED' or final['process'] != process or not final['scientific_complete']
        or final['readback_error'] is not None or final['request_sha256'] != pin(request)['sha256']
        or final['protocol_sha256'] != pin(protocol_raw)['sha256']
        or process['child_exit_code'] != 0 or process['child_signal'] is not None
        or any(process[k] is not True for k in ('child_reaped','all_children_absent_echild','cleanup_certain','scientific_cost_complete'))
        or process['unexpected_descendants'] or process['errors'] or process['timed_out']
        or outer['exit_code'] != 0 or outer['request_sha256'] != pin(request)['sha256']
        or outer.get('error') is not None or outer.get('cleanup_certain', True) is not True
        or outer.get('timeout', False) or outer['waited_cpu_seconds'] > 120 or outer['wall_seconds'] > 150):
        raise ValueError('original actual owner and external termination required')
    body = checked(bundle[prefix+'owner/RESULTS.zip'], {k:final['archive'][k] for k in ('bytes','sha256')})
    science = members(body, 'ARTIFACT_MEMBERS.json')
    if parsed(science['RESULT.json'])['status'] != 'COMPLETE':
        raise ValueError('original complete science')
    WORK['original_owner_chains_authenticated'] += 1
    return science, dict(request=pin(request), protocol=pin(protocol_raw), final=pin(bundle[prefix+'owner/OWNED_FINAL.json']),
        process=pin(bundle[prefix+'owner/PROCESS_RESULT.json']), external=pin(bundle[prefix+'OUTER_EXIT.json']),
        archive=pin(body), result=pin(science['RESULT.json']),
        original_inclusive_waited_cpu_seconds=outer['waited_cpu_seconds'], original_inclusive_wall_seconds=outer['wall_seconds'])


def load_source(name, raw):
    path = OUT / (name+'.py')
    save(path.name, raw)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


try:
    ray_root = ROOT / 'neuron_audit/fixed_b_ndu_ray_actual_20261130_v1'
    calibration_root = ROOT / 'neuron_audit/fixed_b_calibration_actual_20261130_v1'
    ray_raw = checked((ray_root/'Hepta_F64_NDU_four_ray_originals_20261130.zip').read_bytes(),
        dict(bytes=23964363, sha256='a815ea11d92a4cf0ba989a5239823d9b70216cc6d107c94e490e9d3c0fc3749e'))
    calibration_raw = checked((calibration_root/'Hepta_fixed_B_calibration_original_20261130.zip').read_bytes(),
        dict(bytes=20248849, sha256='6d97f1c55b44ae62b60e4d1a9aa63bde73720a247932876e4b23e4632d0ae057'))
    ray = members(ray_raw, 'COMPLETE_MEMBERS.json'); calibration = members(calibration_raw, 'BUNDLE_MEMBERS.json')
    WORK['original_bundles_authenticated'] = 2
    rp = parsed(ray['frozen_source/PROTOCOL.json'])
    ray_science, ray_owner = owner_chain(ray, 'fit_53/', ray['frozen_source/PROTOCOL.json'])
    cal_science, cal_owner = owner_chain(calibration, '', calibration['source/PROTOCOL.json'])
    sources = {}
    for name, relative in [('ray_interval','ray_interval.py'), ('data_contract','reference/data_contract.py'), ('fresh_io','reference/fresh_io.py')]:
        raw = checked(ray['frozen_source/'+relative], rp['source_files'][relative])
        sources[name+'.py'] = pin(raw)
    R = load_source('ray_interval', ray['frozen_source/ray_interval.py'])
    D = load_source('data_contract', ray['frozen_source/reference/data_contract.py'])
    F = load_source('fresh_io', ray['frozen_source/reference/fresh_io.py'])
    import numpy as np
    reader = ROOT/'root/archived_originals/original_all170/numerical/mxcsr.so'
    reader_sha = '1d1a3b0b1f702e2959483055e4a91ec4c52a401a2a59ceebb00a9d5afce364ec'
    old_numeric = parsed(ray_science['NUMERIC_BEFORE.json'])['capsule']
    normal = lambda c: {k:v for k,v in c.items() if k != 'mxcsr_hex'}
    before = F.runtime_record(reader, reader_sha)
    if normal(before) != normal(old_numeric):
        raise ValueError('original primary numeric capsule required for fixed constructor')
    index = parsed(cal_science['FRAME_INDEX.json'])['frames']; endpoints = {}; endpoint_provenance = {}
    for item in index:
        if item['fit'] != 53 or item['stage'] != 'SAVED_CANDIDATE':
            continue
        record, arrays = original_head_frame(cal_science['FIT_53.frames'], item)
        arm = record['metadata']['arm']; expected = rp['endpoint_models']['53'][arm]
        if pin(arrays['head'])['sha256'] != expected['head_sha256'] or pin(arrays['model_gzip'])['sha256'] != expected['model_sha256']:
            raise ValueError('original endpoint whole pins')
        endpoints[arm] = arrays
        endpoint_provenance[arm] = dict(frame=item, head=pin(arrays['head']), model=pin(arrays['model_gzip']))
    if set(endpoints) != {'KEEP','RAW_DIRECT','RAW_GD','ALIGNED_DIRECT','ALIGNED_GD'}:
        raise ValueError('complete original endpoint family')
    old_seal = parsed(ray['SELECTED_FIT_53/SEAL.json'])
    selected_head = checked(ray['SELECTED_FIT_53/HEAD.f64'], old_seal['head196'])
    selected_model = checked(ray['SELECTED_FIT_53/MODEL.json.gz'], old_seal['model'])
    for name, raw in [('HEAD.f64',selected_head),('MODEL.json.gz',selected_model)]:
        if (ray_root/'SELECTED_FIT_53'/name).read_bytes() != raw:
            raise ValueError('original standalone selected byte identity')
    with zipfile.ZipFile(io.BytesIO(ray_science['BEST.zip'])) as z:
        if z.read('CURRENT_13_MODEL.json.gz') != selected_model:
            raise ValueError('original best model identity')
    parent_raw = checked((ROOT/'root/archived_originals/original_all170/models/fit_53.json.gz').read_bytes(),
        dict(bytes=172562, sha256='b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24'))
    base = parsed(gzip.decompress(parent_raw)); WORK['model_decodes'] += 1
    keep = D.head(base)
    if keep.tobytes() != endpoints['KEEP']['head']:
        raise ValueError('original parent196 words')
    heads = dict(KEEP=keep.tobytes(), EDIT=selected_head, GD128_FULL=endpoints['RAW_GD']['head'])
    models = dict(KEEP=parent_raw, EDIT=selected_model, GD128_FULL=endpoints['RAW_GD']['model_gzip'])
    WORK['original_head_bytes_recovered'] = sum(map(len, heads.values()))
    for arm in heads:
        save(arm+'.HEAD.f64', heads[arm]); save(arm+'.MODEL.json.gz', models[arm])
    damped = R.head_at(keep, np.frombuffer(heads['GD128_FULL'], dtype='<f8').reshape(4,49),
        4593671619917905920, WORK, lambda: None)
    WORK['new_damped_head_constructions'] = 1
    heads['GD128_EIGHTH'] = damped.tobytes(); save('GD128_EIGHTH.HEAD.f64', heads['GD128_EIGHTH'])
    candidate, _ = D.model_with_head(base, damped, 'Q'); WORK['exact_ball_checks'] += 1
    D.save(OUT/'GD128_EIGHTH.MODEL.json.gz', candidate); WORK['new_model_serializations'] += 1
    models['GD128_EIGHTH'] = (OUT/'GD128_EIGHTH.MODEL.json.gz').read_bytes()
    verified = {}
    for arm in ('KEEP','EDIT','GD128_FULL','GD128_EIGHTH'):
        model = parsed(gzip.decompress(models[arm])); WORK['model_decodes'] += 1
        head = D.head(model); WORK['complete_head_checks'] += 1
        if head.shape != (4,49) or head.tobytes() != heads[arm] or head[3].tobytes() != keep[3].tobytes():
            raise ValueError('complete serialized head and Belief49 protection')
        model['network']['w2'] = base['network']['w2']; model['network']['b2'] = base['network']['b2']
        WORK['protected_model_checks'] += 1
        if encoded(model) != encoded(base):
            raise ValueError('complete typed canonical nonhead protection')
        radius = D.exact_radius(keep, head); WORK['exact_ball_checks'] += 1
        if not radius['within_shared_ball']:
            raise ValueError('actual common196-word ball')
        verified[arm] = dict(head196=pin(heads[arm]), model_gzip=pin(models[arm]), radius=radius,
            B49_equal=True, nonhead_typed_canonical_equal=True,
            custody='NEW_FIXED_DYADIC_CONSTRUCTION' if arm=='GD128_EIGHTH' else 'ORIGINAL_BYTES_RECOVERED')
    after = F.runtime_record(reader, reader_sha)
    if normal(before) != normal(after):
        raise ValueError('numeric capsule changed during constructor')
    head_file = save('HEADS.f64', b''.join(heads[k] for k in ('KEEP','EDIT','GD128_FULL','GD128_EIGHTH')))
    seal = dict(schema='hepta-fit53-four-head-cohort-v1', status='FROZEN_HEADS_ONLY_NO_FRESH_AUTHORITY',
        fit=53, arms=['KEEP','EDIT','GD128_FULL','GD128_EIGHTH'], heads=head_file,
        arm_records=verified, exact_damped_alpha=dict(numerator=1,denominator=8),
        construction_source=sources, original_bundles=dict(ray=pin(ray_raw),calibration=pin(calibration_raw)),
        original_owner_chains=dict(ray=ray_owner,calibration=cal_owner),
        original_endpoint_frames=endpoint_provenance, original_selected_seal=pin(ray['SELECTED_FIT_53/SEAL.json']),
        current_numeric_before=before, current_numeric_after=after, work=WORK,
        old_control_reexecutions=0, fresh_schedules_generated=0, fresh_quality_verified=False,
        provider_qualified=False, production_adoption=False,
        cost=dict(process_cpu_seconds=time.process_time()-CPU, wall_seconds=time.monotonic()-START,
            scope='This byte recovery and fixed147-word construction only; excludes final seal/fsync/exit tail'),
        original_cost_scope='Old ray/calibration inclusive costs are provenance, not newly incurred and not summed twice')
    seal_pin = save('COHORT_SEAL.json', encoded(seal))
    fd=os.open(OUT, os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    print(json.dumps(dict(status='COMPLETE',seal=seal_pin,arms={a:{'head196':v['head196'],'model_gzip':v['model_gzip']} for a,v in verified.items()},work=WORK,cost=seal['cost']),sort_keys=True))
except BaseException as error:
    save('FAILURE.json', encoded(dict(schema='hepta-fit53-cohort-failure-v1',error=dict(type=type(error).__name__,message=str(error)),
        work=WORK,automatic_retry=False,process_cpu_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-START)))
    raise
