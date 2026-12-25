"""First stdlib-only assembly: eight trees, two old models, one old observation."""
import argparse
import json
from pathlib import Path
import re
import zipfile
from tree400_codec import definitions, encode
from tree400_io import HERE, identity, make_request, manifest, model_bytes, pins, source_identity, write_json


def run(args):
    source = source_identity()
    if not re.fullmatch('[0-9a-f]{40}', args.source_commit):
        raise ValueError('An immutable complete-source Git commit is required')
    metadata = pins()
    raw = args.original_package.read_bytes()
    if identity(raw) != metadata['original_package']:
        raise ValueError('Original Prepared400 package differs')
    selected = {}
    names = ['PAYLOAD.json', 'observations/case00.hcsni']
    names += [f'models/{panel}/{name}' for panel in ('cold', 'warm') for name in metadata['models'][panel]]
    with zipfile.ZipFile(args.original_package) as archive:
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError('Duplicate original archive member')
        for name in names:
            selected[name] = archive.read(name)
    if identity(selected['PAYLOAD.json']) != metadata['original_payload']:
        raise ValueError('Original qualified matrix identity differs')
    previous = json.loads(selected['PAYLOAD.json'])
    if (previous['schema'] != 'hepta.prepared400.native-payload.v1'
            or previous['source_commit'] != metadata['prepared400_source_commit']):
        raise ValueError('Wrong original Prepared400 matrix')
    original = selected['observations/case00.hcsni']
    if identity(original) != {key: metadata['observation'][key] for key in ('bytes', 'sha256')}:
        raise ValueError('Original synthetic observed words differ')
    for panel in ('cold', 'warm'):
        for name, expected in metadata['models'][panel].items():
            if identity(selected[f'models/{panel}/{name}']) != expected:
                raise ValueError('Original qualified parameter words differ')
    args.output.mkdir(parents=True, exist_ok=False)
    for name in ('INPUT_PINS.json', 'SOURCE_MANIFEST.json', 'tree400_codec.py',
                 'tree400_io.py', 'run_native_tree400.py'):
        (args.output/name).write_bytes((HERE/name).read_bytes())
    for name, value in selected.items():
        destination = args.output/('ORIGINAL_PAYLOAD.json' if name == 'PAYLOAD.json' else name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(value)
    cases = []
    for panel in ('cold', 'warm'):
        artifacts, binding = model_bytes(args.output/'models', panel)
        control_digest = identity(artifacts['control.hcsnc'])['sha256']
        for index, nodes in enumerate(definitions()):
            name = f'case00_tree{index:02d}'
            request_path = f'requests/{panel}/{name}.hcsnb'
            tree_path = f'trees/{panel}/tree{index:02d}.hcsnt'
            request, tree = make_request(original), encode(nodes, control_digest, binding)
            for relative, value in ((request_path, request), (tree_path, tree)):
                destination = args.output/relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(value)
            cases.append({'panel': panel, 'name': name, 'tree_index': index, 'observation': 0,
                          'request_path': request_path, 'request': identity(request),
                          'tree_path': tree_path, 'tree': identity(tree)})
    if source_identity() != source:
        raise ValueError('Source changed during assembly')
    payload = {'schema': 'hepta.tree400.native-payload.v1', 'source_commit': args.source_commit,
               'source_manifest_sha256': source,
               'input_pins_sha256': identity((HERE/'INPUT_PINS.json').read_bytes())['sha256'],
               'original_package': identity(raw), 'original_members_read': names,
               'old_archive_scope': 'whole opaque ZIP identity; only eight listed members decompressed',
               'cases': cases, 'new_parameter_updates': 0, 'native_or_reference_forward_calls': 0,
               'dataset_rows_read': 0, 'old_56_or_350_or_1024_repeated': False}
    write_json(args.output/'PAYLOAD.json', payload)
    write_json(args.output/'FILE_MANIFEST.json', manifest(args.output))
    print(json.dumps({'payload': identity((args.output/'PAYLOAD.json').read_bytes()), 'cases': len(cases)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--original-package', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args())
