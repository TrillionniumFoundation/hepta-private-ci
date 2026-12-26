"""Exact admission for the new 16-case matrix; no scientific imports."""
import hashlib
import json
from pathlib import Path
import struct
from tree400_codec import BINDING_KEYS, definitions, encode

HERE = Path(__file__).resolve().parent
PROFILE = 'hepta.hcsn.qvi.tree400.v1.same-carry.root15.rust-finite-le.actual-tests.cap39'


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write_json(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n')


def pins():
    return json.loads((HERE/'INPUT_PINS.json').read_bytes())


def confined(root, name):
    path = root/name
    if Path(name).is_absolute() or '..' in Path(name).parts or path.is_symlink():
        raise ValueError('Noncanonical artifact path')
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('Artifact escapes its source root')
    return path


def source_identity():
    raw = (HERE/'SOURCE_MANIFEST.json').read_bytes()
    repository = HERE.parents[2]
    for name, expected in json.loads(raw)['repository_files'].items():
        if identity(confined(repository, name).read_bytes()) != expected:
            raise ValueError('Frozen Tree400 source differs: '+name)
    return identity(raw)['sha256']


def model_bytes(directory, panel):
    artifacts = {}
    for name, expected in pins()['models'][panel].items():
        raw = (Path(directory)/panel/name).read_bytes()
        if identity(raw) != expected:
            raise ValueError('Previously qualified model bytes differ: '+panel+'/'+name)
        artifacts[name] = raw
    binding = json.loads(artifacts['expected_binding.json'])
    if (set(binding) != set(BINDING_KEYS)
            or binding['output_model_digest'] != identity(artifacts['model.hcsno'])['sha256']):
        raise ValueError('Exact model binding differs')
    return artifacts, binding


def make_request(original):
    if (len(original) != 580 or original[:12] != b'HCSNI002'+struct.pack('>I', 2)
            or original[564:] != bytes(16)):
        raise ValueError('Frozen synthetic observed-only Emit request required')
    return b'HCSNB400'+struct.pack('>II', 1, 0)+original[12:564]


def manifest(directory):
    directory = Path(directory)
    return {'files': {str(p.relative_to(directory)): identity(p.read_bytes())
                      for p in sorted(directory.rglob('*')) if p.is_file() and p.name != 'FILE_MANIFEST.json'}}


def check_manifest(directory):
    directory = Path(directory)
    value = json.loads((directory/'FILE_MANIFEST.json').read_bytes())['files']
    actual = {str(p.relative_to(directory)) for p in directory.rglob('*') if p.is_file()}
    if actual != set(value)|{'FILE_MANIFEST.json'}:
        raise ValueError('Missing or undeclared artifact files')
    for name, expected in value.items():
        if identity(confined(directory, name).read_bytes()) != expected:
            raise ValueError('Artifact file differs: '+name)
    return value


def checked_package(directory, payload_sha256):
    directory = Path(directory)
    check_manifest(directory)
    raw = (directory/'PAYLOAD.json').read_bytes()
    if identity(raw)['sha256'] != payload_sha256:
        raise ValueError('Published payload digest differs')
    value = json.loads(raw)
    metadata = pins()
    if (value['schema'] != 'hepta.tree400.native-payload.v1'
            or value['input_pins_sha256'] != identity((HERE/'INPUT_PINS.json').read_bytes())['sha256']
            or value['source_manifest_sha256'] != identity((HERE/'SOURCE_MANIFEST.json').read_bytes())['sha256']
            or len(value['cases']) != 16):
        raise ValueError('Wrong Tree400 source or qualification payload')
    repository_files = json.loads((HERE/'SOURCE_MANIFEST.json').read_bytes())['repository_files']
    prefix = 'experiments/multimodal_output_portfolio/native_bounded_tree400_20261225/'
    for name in ('INPUT_PINS.json', 'tree400_codec.py', 'tree400_io.py', 'run_native_tree400.py'):
        if identity((directory/name).read_bytes()) != repository_files[prefix+name]:
            raise ValueError('Portable native runner source differs: '+name)
    if identity((directory/'ORIGINAL_PAYLOAD.json').read_bytes()) != metadata['original_payload']:
        raise ValueError('Pinned prior qualification payload differs')
    original = (directory/'observations/case00.hcsni').read_bytes()
    if identity(original) != {key: metadata['observation'][key] for key in ('bytes', 'sha256')}:
        raise ValueError('Original observation differs')
    expected_order = [(panel, index) for panel in ('cold', 'warm') for index in range(8)]
    if [(c['panel'], c['tree_index']) for c in value['cases']] != expected_order:
        raise ValueError('Fixed prospective matrix changed')
    for case in value['cases']:
        panel, index = case['panel'], case['tree_index']
        name = f'case00_tree{index:02d}'
        if (case['name'] != name or case['observation'] != 0
                or case['request_path'] != f'requests/{panel}/{name}.hcsnb'
                or case['tree_path'] != f'trees/{panel}/tree{index:02d}.hcsnt'):
            raise ValueError('Canonical matrix path differs')
        artifacts, binding = model_bytes(directory/'models', panel)
        tree = encode(definitions()[index], identity(artifacts['control.hcsnc'])['sha256'], binding)
        request = make_request(original)
        if ((directory/case['tree_path']).read_bytes() != tree
                or (directory/case['request_path']).read_bytes() != request
                or identity(tree) != case['tree'] or identity(request) != case['request']):
            raise ValueError('Original-bound tree or request bytes differ')
    return value
