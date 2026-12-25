"""Bounded binary request and original-byte admission; no numerical imports."""
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
PROFILE = 'hepta.hcsn.qvi.prepared400.v1.same-carry.root15.AB16.caller-declared-tests.cap39'
ROUTES = ((), (1,), (2,), (1, 1), (1, 2), (2, 1), (2, 2))
BINDING_KEYS = ('checkpoint_digest', 'previous_checkpoint_digest',
                'run_identity_digest', 'output_model_digest')


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write_json(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n')


def pins():
    return json.loads((HERE/'INPUT_PINS.json').read_bytes())


def source_identity():
    raw = (HERE/'SOURCE_MANIFEST.json').read_bytes()
    manifest = json.loads(raw)
    repository = HERE.parents[2]
    for name, expected in manifest['repository_files'].items():
        if identity((repository/name).read_bytes()) != expected:
            raise ValueError('Frozen Prepared400 source differs: '+name)
    return identity(raw)['sha256']


def model_bytes(directory, panel):
    result = {}
    for name, expected in pins()['models'][panel].items():
        raw = (Path(directory)/panel/name).read_bytes()
        if identity(raw) != expected:
            raise ValueError('Previously qualified model bytes differ: '+panel+'/'+name)
        result[name] = raw
    binding = json.loads(result['expected_binding.json'])
    if (set(binding) != set(BINDING_KEYS)
            or binding['output_model_digest'] != identity(result['model.hcsno'])['sha256']):
        raise ValueError('Exact model binding fields differ')
    return result, binding


def make_request(original, route_index, tests, binding, control_digest):
    if (len(original) != 580 or original[:12] != b'HCSNI002'+struct.pack('>I', 2)
            or original[564:] != bytes(16)):
        raise ValueError('A frozen synthetic observed-only Emit request is required')
    if type(route_index) is not int or not 0 <= route_index < 7 or type(tests) is not int or not 0 <= tests <= 4:
        raise ValueError('Undeclared route or root-test charge')
    route = ROUTES[route_index]
    source, pixels, uniform = original[12:44], original[44:556], original[556:564]
    input_digest = hashlib.sha256(b'hepta.hcsn.qvi.observed-checkerboard.v1'+pixels).digest()
    expected = bytes.fromhex(control_digest)
    expected += b''.join(bytes.fromhex(binding[key]) for key in BINDING_KEYS)
    expected += source+input_digest
    result = (b'HCSNP400'+struct.pack('>III', 1, tests, len(route))
              +bytes(route)+bytes(4-len(route))+source+pixels+uniform+expected)
    if len(result) != 800:
        raise AssertionError('Prepared400 envelope length differs')
    return result


def checked_package(directory, payload_sha256):
    directory = Path(directory)
    raw = (directory/'PAYLOAD.json').read_bytes()
    if identity(raw)['sha256'] != payload_sha256:
        raise ValueError('Published payload digest differs')
    value = json.loads(raw)
    manifest = json.loads((directory/'FILE_MANIFEST.json').read_bytes())['files']
    actual = {str(p.relative_to(directory)) for p in directory.rglob('*') if p.is_file()}
    if actual != set(manifest)|{'FILE_MANIFEST.json'}:
        raise ValueError('Payload has missing or undeclared files')
    for name, expected in manifest.items():
        if identity((directory/name).read_bytes()) != expected:
            raise ValueError('Payload file differs: '+name)
    if (value['schema'] != 'hepta.prepared400.native-payload.v1' or len(value['cases']) != 56
            or value['input_pins_sha256'] != identity((HERE/'INPUT_PINS.json').read_bytes())['sha256']):
        raise ValueError('Wrong Prepared400 qualification payload')
    return value


def manifest(directory):
    directory = Path(directory)
    return {'files': {str(p.relative_to(directory)): identity(p.read_bytes())
                      for p in sorted(directory.rglob('*')) if p.is_file() and p.name != 'FILE_MANIFEST.json'}}
