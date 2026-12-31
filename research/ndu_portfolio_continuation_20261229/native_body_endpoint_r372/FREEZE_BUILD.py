"""Metadata-only packer. Does not import the candidate or generate model proposals."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def dump(name, value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode() + b'\n'
    with (ROOT / name).open('xb') as handle:
        handle.write(raw)
    return raw


names = sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file())
if any(name in names for name in ('SOURCE_FREEZE.json', 'REQUEST_TEMPLATE.json', 'BUNDLE.json')):
    raise ValueError('freeze output already exists')
files = {name: pin((ROOT / name).read_bytes()) for name in names}
static = json.loads((ROOT / 'STATIC_PREPARATION.json').read_bytes())
for row in static['python_files']:
    if files[row['path']] != {k: row[k] for k in ('bytes', 'sha256')}:
        raise ValueError('source changed after AST')
parent = json.loads((ROOT / 'PARENT_SOURCES.json').read_bytes())
for row in parent['entries']:
    name = ('source/' if row['name'].endswith('.py') else 'originals/') + row['name']
    if files[name] != {k: row[k] for k in ('bytes', 'sha256')}:
        raise ValueError('reused parent source differs')
freeze = dump('SOURCE_FREEZE.json', {'schema': 'hepta.native_body.endpoint_poll.source-freeze.v1',
    'source_only': True, 'candidate_imports_or_runs': 0, 'private_model_candidates_generated': 0,
    'files': files, 'full_valid_native_forward_count': 54, 'full_valid_native_ticks': 3168,
    'body_backward_calls': 0, 'normal_owner_qualification': 'pending V4, no inherited pass'})
request = {'schema': 'hepta.native_body.endpoint_poll.request-template.v1', 'status': 'SOURCE_ONLY_UNDISPATCHED',
    'source_freeze': pin(freeze),
    'argv': ['<qualified-python>', '-I', '-B', '<source-root>/source/run_body_endpoint.py',
             '--source-root', '<absolute-source-root>', '--inputs', '<absolute-four-file-private-input-root>',
             '--output', '<absolute-create-only-output>', '--source-freeze-sha256', pin(freeze)['sha256']],
    'science_shared_seconds': 180, 'each_native_child_seconds': 10,
    'normal_outer_profile_required': 'private-ml-cpu600-as16g-art96m-v1',
    'normal_full_lifecycle_seconds': 600,
    'normal_runtime_current_attestation': None, 'normal_owner_v4_source_pin': None,
    'ordinary_bytes': 24 << 20, 'final_reserve_bytes': 2 << 20, 'single_file_bytes': 4 << 20,
    'native_child_soft_fsize_bytes_at_most': 128 << 10,
    'suggested_future_archive': {'slots': 7, 'slot_bytes': 4 << 20, 'total_bytes': 28 << 20,
        'format': 'ZIP_STORED', 'successful_output_member_count': 120,
        'old_v3_7x2MiB_contract_not_reused': True},
    'new_normal_artifacts_must_include_final_OWNER_RESULT': True,
    'no_new_provider_authorization_in_this_template': True}
dump('REQUEST_TEMPLATE.json', request)
members = []
for path in sorted(ROOT.rglob('*')):
    if path.is_file():
        raw = path.read_bytes()
        members.append({'path': str(path.relative_to(ROOT)), **pin(raw), 'content': raw.decode('utf-8')})
bundle = dump('BUNDLE.json', {'schema': 'hepta.native_body.endpoint_poll.complete-source.v1',
    'status': 'SOURCE_ONLY_UNRUN', 'scientific_calls': 0, 'candidate_imports': 0,
    'private_data_included': False, 'ordinary_ref_writes': 0, 'members': members})
print(json.dumps({'bundle': pin(bundle), 'members': len(members),
                  'member_bytes': sum(x['bytes'] for x in members), 'freeze': pin(freeze)}))
