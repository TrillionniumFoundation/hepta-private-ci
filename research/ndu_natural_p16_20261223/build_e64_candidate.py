"""Build a new E-only launcher around the unchanged, collected P source closure."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

P_SHIM_SHA = 'a39538cdf5cb2e4ba93addc0056f10689b4deeba9fc29d744016fca0363fdc9b'
CLOSURE_SHA = '2f83386a2f486018be1b793da901604d87f682502c4fbd418cab38556ebd1b4b'
WORKER_SHA = '02cdcda3b556226ef3778584cc4be1a8af8ec90a4e58f048469c538555c68a79'
MEDIA_SHA = '6f812964bc86b880df96ba05a385d37f49e076e9a6de898f9b8fd33e3682d7c3'
RESULT_SHA = '69faf07aa92955feab6fa31543c538dd0b5e4ce7ec19568611ef70358a7b7c16'
MEMORY = 12 * 1024 ** 3
KEYS = ('media-root', 'media-manifest-sha256', 'media-result-sha256', 'model-dir',
        'model-api', 'runtime-lock', 'output-dir', 'source-manifest-sha256')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def assignment(tree, name):
    found = [v for v in tree.body if isinstance(v, ast.Assign)
             and len(v.targets) == 1 and isinstance(v.targets[0], ast.Name)
             and v.targets[0].id == name]
    if len(found) != 1:
        raise ValueError('unique top-level assignment: ' + name)
    return found[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--p16-package', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--request-key', required=True)
    args = ap.parse_args()
    if args.output.exists():
        raise ValueError('create-only candidate output')
    p_request_raw = (args.p16_package / 'P_PROCESS.private.json').read_bytes()
    if sha(p_request_raw) != '6fca7a538a9b7972443922b67b4085435075211d5fcc527a158621d02c7f1224':
        raise ValueError('frozen P request identity')
    p_request = json.loads(p_request_raw)
    p_binding = json.loads(p_request['stdin'])
    source = args.p16_package / 'source'
    closure = (source / 'SOURCE_MANIFEST.json').read_bytes()
    if sha(closure) != CLOSURE_SHA:
        raise ValueError('same preparation source closure')
    identities = json.loads(closure)['sources']
    for name, item in identities.items():
        body = (source / name).read_bytes()
        if len(body) != item['bytes'] or sha(body) != item['sha256']:
            raise ValueError('unchanged scientific source: ' + name)
    if identities['encode_epic64.py']['sha256'] != WORKER_SHA:
        raise ValueError('frozen E worker')
    old = (args.p16_package / 'p16_affinity_exec.py').read_bytes()
    if sha(old) != P_SHIM_SHA:
        raise ValueError('actual P launcher identity')
    tree = ast.parse(old.decode())
    base = Path(p_binding['arguments']['output-dir']).parent
    if Path(p_binding['arguments']['output-dir']).name != 'media_01':
        raise ValueError('fixed P output name')
    self_path = str(base / 'e64_affinity_exec.py')
    stage = {'E': ('encode_epic64.py', WORKER_SHA, KEYS)}
    lines = old.decode().splitlines(keepends=True)
    replacements = {'SELF': repr(self_path), 'STAGES': repr(stage)}
    for name, value in replacements.items():
        node = assignment(tree, name)
        if node.lineno != node.end_lineno:
            raise ValueError('one-line original binding')
        lines[node.lineno - 1] = name + ' = ' + value + '\n'
    launcher = ''.join(lines).encode()
    updated = ast.parse(launcher.decode())
    for name in replacements:
        assignment(tree, name).value = ast.Constant(None)
        assignment(updated, name).value = ast.Constant(None)
    if ast.dump(tree, include_attributes=False) != ast.dump(updated, include_attributes=False):
        raise ValueError('only SELF and STAGES can change')
    executable = p_request['executable']
    model_dir = None
    for node in ast.walk(updated):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value == 'model-dir' and isinstance(value, ast.Constant):
                    model_dir = value.value
    if not isinstance(model_dir, str) or not Path(model_dir).is_absolute():
        raise ValueError('original fixed model directory')
    binding = {'schema': 'epic16-normal-affinity-exec-binding-v2', 'stage': 'E',
        'memory_max_bytes': MEMORY, 'metadata_input_budget': None,
        'arguments': {'media-root': str(base / 'media_01'),
            'media-manifest-sha256': MEDIA_SHA, 'media-result-sha256': RESULT_SHA,
            'model-dir': model_dir, 'model-api': str(base / 'source/model_api.original.json'),
            'runtime-lock': str(base / 'source/runtime_lock.original.json'),
            'output-dir': str(base / 'bank_01'), 'source-manifest-sha256': CLOSURE_SHA}}
    binding_raw = encoded(binding)
    request = dict(p_request)
    request.update(args=['-I', '-S', '-B', '-u', self_path, sha(launcher), sha(binding_raw)],
        stdin=binding_raw.decode(), idempotency_key=args.request_key, memory_max_bytes=MEMORY)
    if request['idempotency_key'] == p_request['idempotency_key'] or not request['idempotency_key']:
        raise ValueError('new request identity')
    payloads = {'e64_affinity_exec.py': launcher, 'E64_BINDING.private.json': binding_raw,
                'E64_PROCESS.private.json': encoded(request)}
    receipt = {'schema': 'hepta.ndu.e64-candidate-build.v1',
        'builder_sha256': sha(Path(__file__).read_bytes()), 'scientific_execution': False,
        'P_source_and_output_modified': False, 'scientific_source_manifest_sha256': CLOSURE_SHA,
        'scientific_worker_sha256': WORKER_SHA, 'original_P_launcher_sha256': P_SHIM_SHA,
        'launcher_assignment_changes': ['SELF', 'STAGES'], 'allowed_stages': ['E'],
        'media_manifest_sha256': MEDIA_SHA, 'media_result_sha256': RESULT_SHA,
        'outer_timeout_seconds': 600, 'cooperative_seconds': 576,
        'memory_max_bytes': MEMORY, 'cpu_quota_percent': 100,
        'output_byte_cap': 8388608, 'output_file_count_cap': 295,
        'includes_media_or_provenance_bytes': False,
        'files': [{'name': name, 'bytes': len(body), 'sha256': sha(body)} for name, body in payloads.items()]}
    args.output.mkdir(parents=True)
    for name, body in payloads.items():
        (args.output / name).write_bytes(body)
    (args.output / 'BUILD_RECEIPT.json').write_bytes(encoded(receipt))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
