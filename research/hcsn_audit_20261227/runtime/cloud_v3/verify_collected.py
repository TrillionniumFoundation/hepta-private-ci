"""Check complete retained temporal cloud artifacts, without rerunning science."""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import zipfile
import zlib


def verify(bundle, destination):
    bundle = Path(bundle)
    destination = Path(destination)
    lifecycle = json.loads((bundle / 'LIFECYCLE_PUBLIC.json').read_text())['response']['result']
    manifest = json.loads((bundle / 'SOURCE_MANIFEST.json').read_text())
    source = (bundle / 'qualification_source.py').read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    assert digest == manifest['source_sha256'] == lifecycle['intent']['source_sha256']
    assert lifecycle['state'] == 'COLLECTED'
    assert lifecycle['outcome']['compute_succeeded']
    assert lifecycle['receipts']['release']['phase'] == 'released'
    assert lifecycle['receipts']['observation']['cloud_execution_stopped']
    assert not lifecycle['outputs']['missing_expected_artifacts']
    files = {}
    for name in ('qualification.json', 'qualification_artifacts.zip', 'stdout', 'stderr'):
        path = bundle / 'colab' / (name + '.log' if name in ('stdout', 'stderr') else name)
        raw = path.read_bytes()
        row = lifecycle['artifact_manifest'][name]
        assert len(raw) == row['size'] and hashlib.sha256(raw).hexdigest() == row['sha256']
        files[path.name] = dict(bytes=len(raw), sha256=row['sha256'])
    report = json.loads((bundle / 'colab/qualification.json').read_text())
    assert report['passed'] and not report['errors']
    assert report['runner_source_sha256'] == digest
    assert report['source_commit'] == manifest['source_commit']
    assert all(report['source_binding_checks'].values())
    assert len(report['temporal']['checks']) == 30 and all(report['temporal']['checks'].values())
    assert not report['scope']['prior_v2_qualifications_reexecuted']
    assert not report['scope']['scaled_cascade_included']
    values = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ('PAYLOAD', 'EXPECTED_PAYLOAD'):
                values[node.targets[0].id] = ast.literal_eval(node.value)
    packed = base64.b64decode(values['PAYLOAD'], validate=True)
    assert hashlib.sha256(packed).hexdigest() == values['EXPECTED_PAYLOAD'] == report['payload_sha256']
    payload = json.loads(zlib.decompress(packed))
    assert payload['source_commit'] == report['source_commit']
    assert {name: row['sha256'] for name, row in payload['files'].items()} == report['source_hashes'] == manifest['files']
    for row in payload['files'].values():
        assert hashlib.sha256(base64.b64decode(row['base64'], validate=True)).hexdigest() == row['sha256']
    with zipfile.ZipFile(bundle / 'colab/qualification_artifacts.zip') as archive:
        assert archive.testzip() is None
        members = json.loads(archive.read('ARTIFACT_MANIFEST.json'))
        assert set(archive.namelist()) == set(members) | {'ARTIFACT_MANIFEST.json'}
        for name, row in members.items():
            raw = archive.read(name)
            assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
        assert archive.read('qualification.json') == (bundle / 'colab/qualification.json').read_bytes()
        assert json.loads(archive.read('temporal_qualification.json')) == report['temporal']
    result = dict(schema='hepta.hcsn.temporal-cloud-artifact-verification.v1', passed=True,
        source_commit=manifest['source_commit'], source_sha256=digest,
        files=files, frozen_source_members=len(payload['files']),
        source_binding_checks=len(report['source_binding_checks']), temporal_checks=30,
        science_elapsed_seconds=report['elapsed_seconds'], environment=report['environment'],
        work=report['temporal']['work'], resources_released=True,
        prior_v2_qualifications_reexecuted=False, scaled_cascade_included=False)
    with destination.open('x') as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write('\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.bundle, args.output)))
