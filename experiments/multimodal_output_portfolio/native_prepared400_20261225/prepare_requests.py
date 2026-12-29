"""Copy existing model words and four original observations into 56 new requests."""
import argparse
import json
from pathlib import Path
import zipfile
from prepared400_io import HERE, identity, make_request, manifest, model_bytes, pins, source_identity, write_json


def run(args):
    source = source_identity()
    metadata = pins()
    archive = args.old_public_archive.read_bytes()
    if identity(archive) != metadata['old_public_archive']:
        raise ValueError('Original qualified synthetic-input archive differs')
    originals = []
    with zipfile.ZipFile(args.old_public_archive) as zipped:
        for entry in metadata['observations']:
            raw = zipped.read(entry['archive_member'])
            if (identity(raw) != {key: entry[key] for key in ('bytes', 'sha256')}
                    or raw != zipped.read(entry['archive_member'].replace('/cold/', '/warm/'))):
                raise ValueError('The two original panels no longer share exact observed words')
            originals.append(raw)
    admitted = {panel: model_bytes(args.models, panel) for panel in ('cold', 'warm')}
    args.output.mkdir(parents=True, exist_ok=False)
    for name in ('INPUT_PINS.json', 'SOURCE_MANIFEST.json', 'prepared400_io.py', 'run_native_prepared400.py'):
        (args.output/name).write_bytes((HERE/name).read_bytes())
    (args.output/'observations').mkdir()
    for i, raw in enumerate(originals):
        (args.output/'observations'/f'case{i:02d}.hcsni').write_bytes(raw)
    cases = []
    for panel, (artifacts, binding) in admitted.items():
        model_directory = args.output/'models'/panel
        model_directory.mkdir(parents=True)
        for name, raw in artifacts.items():
            (model_directory/name).write_bytes(raw)
        requests = args.output/'requests'/panel
        requests.mkdir(parents=True)
        control_digest = identity(artifacts['control.hcsnc'])['sha256']
        for i, original in enumerate(originals):
            for route in range(7):
                tests = (i+route) % 5
                raw = make_request(original, route, tests, binding, control_digest)
                name = f'case{i:02d}_route{route:02d}'
                relative = f'requests/{panel}/{name}.hcsnp'
                (args.output/relative).write_bytes(raw)
                cases.append({'name': name, 'panel': panel, 'observation': i, 'route_index': route,
                              'caller_declared_root_tests': tests, 'request_path': relative, **identity(raw)})
    if source_identity() != source:
        raise ValueError('Source changed during preparation')
    payload = {'schema': 'hepta.prepared400.native-payload.v1', 'source_commit': args.source_commit,
               'source_manifest_sha256': source, 'input_pins_sha256': identity((HERE/'INPUT_PINS.json').read_bytes())['sha256'],
               'cases': cases, 'old_archive_scope': 'opaque whole ZIP identity plus eight selected original request members',
               'parameter_retraining': False, 'reference_or_native_forward_calls': 0,
               'old_350_test_or_1024_replay_repeated': False}
    write_json(args.output/'PAYLOAD.json', payload)
    write_json(args.output/'FILE_MANIFEST.json', manifest(args.output))
    print(json.dumps({'payload': identity((args.output/'PAYLOAD.json').read_bytes()), 'cases': len(cases)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--models', type=Path, required=True)
    parser.add_argument('--old-public-archive', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args())
