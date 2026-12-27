"""Read-only source/binding review; imports no scientific worker."""
from pathlib import Path
import ast
import hashlib
import json
import zipfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'neuron_confirmation_v100'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(name, expected=None):
    raw = (SOURCE / name).read_bytes()
    if expected is not None:
        assert pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, name
    return raw


freeze_raw = read('SOURCE_FREEZE.json')
freeze = json.loads(freeze_raw)
assert len(freeze['files']) == 31
assert sum(x['bytes'] for x in freeze['files']) == freeze['total_bytes'] == 694637
for item in freeze['files']:
    raw = read(item['name'], item)
    if item['name'].endswith('.py'):
        ast.parse(raw, filename=item['name'])
protocol_raw = read('PROTOCOL_FROZEN.json')
protocol = json.loads(protocol_raw)
config_raw = read('frozen_G/CONFIG_FROZEN.private.json')
config = json.loads(config_raw)
assert config['protocol_sha256'] == pin(protocol_raw)['sha256']
literals = {}
for node in ast.parse(read('frozen_G/CLOUD_FROZEN.py')).body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        name = node.targets[0].id
        if name in ('CONFIG_RAW', 'CONFIG_PIN', 'SOURCE'):
            literals[name] = ast.literal_eval(node.value)
assert literals['CONFIG_RAW'] == config_raw and literals['CONFIG_PIN'] == pin(config_raw)
for name, expected in protocol['own_source_members'].items():
    raw, length, sha = literals['SOURCE'][name]
    assert raw == read(name, expected)
    assert pin(raw) == {'bytes': length, 'sha256': sha} == expected
original_members = protocol['original_source_members']
with zipfile.ZipFile(SOURCE / 'prepared_inputs/ORIGINAL_SOURCES.private.zip') as archive:
    assert len(archive.infolist()) == len(original_members) == 20
    assert set(archive.namelist()) == set(original_members)
    for name, expected in original_members.items():
        raw = archive.read(name)
        assert pin(raw) == expected
        if name.endswith('.py'):
            ast.parse(raw, filename=name)
closure = json.loads(read('SOURCE_CLOSURE.json'))
for role, item in closure['G_inputs'].items():
    assert pin(Path(item['local_path']).read_bytes()) == {k: item[k] for k in ('bytes', 'sha256')}
    assert config['inputs'][role] == {k: item[k] for k in ('name', 'bytes', 'sha256')}
assert len(config['inputs']) == 5
assert protocol['predeclared_statistics']['events'] == 28
assert protocol['predeclared_statistics']['tail_bound_known_vacuous'] is True
assert protocol['scientific_caps']['accepted_worlds_per_domain'] == 32
assert protocol['scientific_caps']['owned_entropy_calls'] == 1

review = {
    'schema': 'fresh64-v100-root-full-source-review-v1',
    'source_freeze': pin(freeze_raw), 'protocol': pin(protocol_raw),
    'cloud_G': pin(read('frozen_G/CLOUD_FROZEN.py')),
    'frozen_files_verified': 31, 'frozen_bytes_verified': 694637,
    'original_source_members_verified': 20, 'complete_original_ZIP_CRC_verified': True,
    'five_actual_local_input_pins_verified': True,
    'embedded_source_and_config_literals_equal_frozen_files': True,
    'reviewed_new_verifier': ['complete normalized saved-edge PMFs', 'exact backward/forward identities',
        'candidate-occupancy performance difference identities', 'first-disagreement range bounds',
        'world-level 12 W1 plus 8 mean plus 8 call events', 'two-domain mixture inherits uniform bounds'],
    'statistics': {'units': '32 accepted independent worlds per domain under fixed Q conditional outside H5520',
        'H5520_is_only_known_exposure_union': True, 'state_or_atom_pseudoreplication': False,
        'pooled_CVaR_population_interval_vacuous': True, 'no_population_risk_closure': True},
    'stage_binding': 'Original terminal, complete collected artifacts, source, input phase and release required before E/V binding',
    'runtime_blocker': 'Original device/inode gate retained; V99/V101 observations require a separately reviewed corrected runtime identity contract',
    'dispatch_authorized_by_this_review': False,
    'science_calls': {'entropy': 0, 'Actor': 0, 'DP': 0, 'PMF': 0, 'optimizer': 0},
    'AST_parsing_not_scientific_execution': True,
}
target = HERE / 'NEURON_V100_FULL_SOURCE_ROOT_REVIEW.json'
with target.open('x') as stream:
    json.dump(review, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
print(json.dumps({'result': target.name, **pin(target.read_bytes()), 'scientific_calls': 0}))
