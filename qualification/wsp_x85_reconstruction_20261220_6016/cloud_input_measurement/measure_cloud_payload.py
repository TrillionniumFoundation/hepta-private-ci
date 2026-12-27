#!/usr/bin/env python3
"""Size and hash fixed inputs; do not import numerical/model libraries."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
import zipfile

ROOT = Path('/tmp/wsp601614-x85-hidden-readback-preparation-20261220-v1')
LIMIT = 262144
PROTOCOL_SHA = '981326c064fba0adfbc34351ea83c8f2f944e970570392d11c62044b2aaa6e71'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def jbytes(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()

def pinned(spec):
    raw = Path(spec['path']).read_bytes()
    assert len(raw) == spec['bytes'] and sha(raw) == spec['sha256'], spec['path']
    return raw

protocol_raw = (ROOT / 'PROTOCOL_FOR_REVIEW.json').read_bytes()
assert sha(protocol_raw) == PROTOCOL_SHA
p = json.loads(protocol_raw)
all_inputs = {key: pinned(spec) for key, spec in p['inputs'].items()}
source = {key: pinned(spec) for key, spec in p['sources'].items()}
method = pinned(p['method'])
current_profile = pinned(p['current_profile'])
x = all_inputs['X85']
h49 = all_inputs['H49']
assert len(x) == 2288 * 85 * 8
assert len(h49) == 2288 * 49 * 8
h48 = b''.join(h49[i * 49 * 8 : (i * 49 + 48) * 8] for i in range(2288))
assert len(h48) == 2288 * 48 * 8

expected = {
    'schema': 'hepta.frozen2288.expected-h48-word-sha.v1',
    'source_H49': p['inputs']['H49'],
    'extraction': 'byte-slice first 48 F64LE words of each unchanged H49 row; no numerical calculation',
    'full': {'rows': 2288, 'bytes': len(h48), 'sha256': sha(h48)},
    'design': {'start': 0, 'stop': 1387, 'rows': 1387, 'bytes': 1387*48*8, 'sha256': sha(h48[:1387*48*8])},
    'fresh': {'start': 1387, 'stop': 2288, 'rows': 901, 'bytes': 901*48*8, 'sha256': sha(h48[1387*48*8:])},
    'identity': {'X85': p['inputs']['X85'], 'BP4': p['inputs']['BP4']},
    'mismatch_contract': 'Retain all actual H48/Z48 and retrieve complete original artifact through ordinary authorized output retrieval before locating differences. No adaptive input selection, profile changes, or rerun.',
    'hashes_are_integrity_checks_not_platform_equivalence': True,
}
expected_raw = jbytes(expected)
(ROOT / 'EXPECTED_H48_FULL_AND_DOMAIN_SHA.json').write_bytes(expected_raw)

common = {
    'source/hidden_readback_once.py': source['worker'],
    'source/numeric_profile.py': source['numeric_profile.py'],
    'source/f32_codec.py': source['f32_codec.py'],
    'source/tensor_io_source.py': source['tensor_io_source.py'],
    'inputs/X85.f64le': x,
    'inputs/BP4.safetensors': all_inputs['BP4'],
    'inputs/X85_RESULT.json': all_inputs['X85_result'],
    'reference/ORIGINAL_DESIGN_PROFILE.json': all_inputs['original_design_profile'],
    'reference/ORIGINAL_FRESH_PROFILE.json': all_inputs['original_fresh_profile'],
    'reference/CURRENT_LOCAL_PROFILE_NOT_CLOUD_GATE.json': current_profile,
    'reference/LOCAL_PROTOCOL_MEASUREMENT_ONLY.json': protocol_raw,
    'reference/METHOD_FOR_REVIEW_ZH.md': method,
}
variants = {
    'complete_expected_H49': dict(common, **{'inputs/BASELINE_H49.f64le': h49}),
    'full_and_domain_expected_H48_SHA': dict(common, **{'inputs/EXPECTED_H48_FULL_AND_DOMAIN_SHA.json': expected_raw}),
}

def zip_bytes(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, raw in sorted(files.items()):
            zi = zipfile.ZipInfo(name, date_time=(2026, 12, 20, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o600 << 16
            z.writestr(zi, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return out.getvalue()

def tgz_bytes(files):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w', format=tarfile.USTAR_FORMAT) as t:
        for name, raw in sorted(files.items()):
            ti = tarfile.TarInfo(name)
            ti.size = len(raw)
            ti.mtime = 0
            ti.mode = 0o600
            t.addfile(ti, io.BytesIO(raw))
    return gzip.compress(out.getvalue(), compresslevel=9, mtime=0)

def metric(raw):
    encoded = base64.b64encode(raw)
    return {'compressed_bytes': len(raw), 'sha256': sha(raw), 'base64_ascii_bytes': len(encoded),
            'over_reported_262144_limit_before_loader_or_json_overhead': len(encoded) > LIMIT,
            'excess_before_overhead': max(0, len(encoded)-LIMIT)}

result = {
    'schema': 'hepta.frozen2288.cloud-input-size-measurement.v1',
    'status': 'MEASURED_ONLY_NO_MODEL_NO_ROUTE_EXECUTION',
    'standard_inline_limit_reported_by_parent': LIMIT,
    'limit_was_not_independently_queried_by_this_script': True,
    'original_inputs_checked_against_prepared_protocol': True,
    'new_H_or_other_model_calls': 0,
    'expected_H_byte_extraction_only': True,
    'X85_alone_gzip9': metric(gzip.compress(x, compresslevel=9, mtime=0)),
    'required_raw_data_bytes': {'X85': len(x), 'BP4': len(all_inputs['BP4']), 'original_H49': len(h49), 'extracted_H48': len(h48)},
    'variants': {},
    'cloud_profile_contract': {
        'existing_local_profile_is_reference_only': True,
        'cloud_execution_requires_independently_observed_and_frozen_actual_profile': True,
        'claim_limit': 'finite 2288-input unchanged-BP4 agreement only; neither original-platform identity nor all-parameter equivalence',
        'operation': '2288 original per-row F64 GEMV then np.tanh; no batch GEMM; no represent/head/Actor/DP/backward',
        'input_rule': 'all 2288 rows in original order and unchanged complete BP4; no size-based selection or value substitution',
        'hash_only_expected_output_rule': expected['mismatch_contract'],
        'counts': p['planned_counts'],
    },
}
for variant, files in variants.items():
    zb, tb = zip_bytes(files), tgz_bytes(files)
    result['variants'][variant] = {
        'files': [{'name': n, 'bytes': len(b), 'sha256': sha(b)} for n, b in sorted(files.items())],
        'raw_total_bytes': sum(map(len, files.values())),
        'zip9': metric(zb), 'tar_gzip9': metric(tb),
    }
    if variant == 'full_and_domain_expected_H48_SHA':
        (ROOT / 'CLOUD_REQUIRED_HASHED_INPUTS_MEASUREMENT_ONLY.private.zip').write_bytes(zb)
(ROOT / 'CLOUD_PAYLOAD_MEASUREMENT.json').write_bytes(jbytes(result))
print(json.dumps({
    'X85_alone_gzip9': result['X85_alone_gzip9'],
    'variants': {k: {a: v[a] for a in ('raw_total_bytes', 'zip9', 'tar_gzip9')} for k, v in result['variants'].items()},
    'new_H_or_other_model_calls': 0,
    'execution_root_exists': Path(p['execution_root']).exists(),
}, sort_keys=True, indent=2))
