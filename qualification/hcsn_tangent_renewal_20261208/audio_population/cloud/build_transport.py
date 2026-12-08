"""Prepare immutable small official-source transfers without starting any run.

Base64-bearing generated files and the mother zip stay outside the repository.
The committed manifest binds their exact bytes to the frozen scientific bundle.
"""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save_immutable(path, data):
    path = Path(path)
    if path.exists():
        if path.read_bytes() != data:
            raise FileExistsError('Refuse to replace a different prepared transport file: '+path.name)
        return
    path.write_bytes(data)


def transfer_source(chunk, data, bundle_sha):
    return f'''"""Verified transfer only; no model/data decoding or training."""
import base64
import hashlib
import json
from pathlib import Path

data = base64.b64decode({base64.b64encode(data).decode()!r}, validate=True)
expected = {chunk['sha256']!r}
if len(data) != {chunk['bytes']} or hashlib.sha256(data).hexdigest() != expected:
    raise ArithmeticError('Embedded chunk hash mismatch.')
root = Path('/content/hcsn_audio_population_inputs')/{bundle_sha!r}
root.mkdir(parents=True, exist_ok=True)
target = root/{chunk['name']!r}
reused = target.exists()
if target.is_symlink():
    raise ValueError('Refuse a symlink transport target.')
if reused:
    if not target.is_file() or target.read_bytes() != data:
        raise ArithmeticError('Existing chunk has different bytes.')
else:
    with target.open('xb') as output:
        output.write(data)
if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
    raise ArithmeticError('Written chunk hash mismatch.')
receipt = {{'role': {chunk['role']!r}, 'bundle_sha256': {bundle_sha!r},
           'chunk_name': target.name, 'chunk_sha256': expected, 'chunk_bytes': len(data),
           'verified': True, 'reused_identical_content': reused, 'scientific_fit_started': False}}
Path({chunk['artifact']!r}).write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\\n')
print(json.dumps(receipt, sort_keys=True))
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    if arguments.output.resolve().is_relative_to(HERE.parents[2].resolve()):
        raise ValueError('Temporary base64 transfer files must remain outside the research tree.')
    protocol_bytes = (HERE/'EXECUTION_PROTOCOL.json').read_bytes()
    protocol = json.loads(protocol_bytes)
    blob = arguments.bundle.read_bytes()
    if len(blob) != protocol['bundle_bytes'] or sha(blob) != protocol['bundle_sha256']:
        raise ArithmeticError('Mother archive differs from the frozen scientific bundle.')
    arguments.output.mkdir(parents=True, exist_ok=True)
    chunks = []
    transport_rows = []
    size = protocol['transfer']['chunk_bytes_max']
    for index, offset in enumerate(range(0, len(blob), size)):
        data = blob[offset:offset+size]
        chunk = {'role': f'transfer_{index:02d}', 'name': f'part_{index:02d}.bin',
                 'bytes': len(data), 'sha256': sha(data),
                 'artifact': f'audio_transfer_{index:02d}.json'}
        source = transfer_source(chunk, data, protocol['bundle_sha256']).encode()
        ast.parse(source)
        if len(source) > protocol['transfer']['source_bytes_max']:
            raise ArithmeticError('Official source limit exceeded.')
        name = f'transfer_{index:02d}.py'
        save_immutable(arguments.output/name, source)
        chunks.append(chunk)
        transport_rows.append({**chunk, 'source_name': name, 'source_bytes': len(source),
                               'source_sha256': sha(source)})
    if len(chunks) != protocol['transfer']['expected_chunks']:
        raise ArithmeticError('Unexpected number of transfer chunks.')
    base_runner = (HERE/'seed_runner.py').read_text()
    scientific = protocol['scientific_runs']
    spec = {name: protocol[name] for name in ['bundle_sha256', 'bundle_bytes',
             'source_manifest_sha256', 'training_protocol_sha256']}
    spec.update({name: scientific[name] for name in ['seeds_in_order',
        'child_wall_timeout_seconds', 'interrupt_grace_seconds',
        'terminate_grace_seconds', 'kill_grace_seconds']})
    spec['chunks'] = chunks
    seed_rows = []
    for seed in scientific['seeds_in_order']:
        source = (base_runner+'\n\nrun_seed('+str(seed)+', '+repr(spec)+')\n').encode()
        ast.parse(source)
        if len(source) > protocol['transfer']['source_bytes_max']:
            raise ArithmeticError('Seed wrapper exceeds official source limit.')
        name = f'seed_{seed}.py'
        save_immutable(arguments.output/name, source)
        seed_rows.append({'role': f'seed_{seed}', 'seed': seed, 'source_name': name,
                          'source_bytes': len(source), 'source_sha256': sha(source),
                          'artifact': f'audio_population_seed_{seed}.zip',
                          'official_wall_cap_seconds': scientific['official_wall_cap_seconds']})
    manifest = {'scope': 'Prepared source identities only; no cloud dispatch or fitting occurred during preparation.',
                'bundle_sha256': protocol['bundle_sha256'], 'bundle_bytes': len(blob),
                'execution_protocol_sha256': sha(protocol_bytes),
                'helper_sha256': sha(Path(__file__).read_bytes()),
                'seed_runner_sha256': sha((HERE/'seed_runner.py').read_bytes()),
                'transfer_sources': transport_rows, 'scientific_sources': seed_rows,
                'provider_identities_omitted': True, 'temporary_sources_not_git_blobs': True}
    data = (json.dumps(manifest, indent=2, sort_keys=True)+'\n').encode()
    save_immutable(arguments.output/'TRANSPORT_MANIFEST.json', data)
    save_immutable(HERE/'TRANSPORT_MANIFEST.json', data)
    print(json.dumps({'prepared_files': 7, 'scientific_execution_started': False,
                      'manifest_sha256': sha(data),
                      'maximum_source_bytes': max(row['source_bytes'] for row in transport_rows+seed_rows)},
                     indent=2))


if __name__ == '__main__':
    main()
