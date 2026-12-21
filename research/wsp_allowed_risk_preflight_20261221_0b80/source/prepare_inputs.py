"""Identity-only extraction of allowed files; no graph expansion or scoring."""
from pathlib import Path
import hashlib
import json
import os
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parent
DELIVERY = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT.parent / 'six_arm_delivery'
SOURCES = (
    ('fixed241', 'Hepta_Interval_Endpoint_JointQ_241_20261221_0b80.private.zip',
     '6187668bfe2542863ececf386aaa4d7326e8300d863e0a71af0cabb593335466'),
    ('confirmation64', 'Hepta_Interval_Endpoint_JointQ_Confirm64_20261221_0b80.private.zip',
     '360598408e5a1cdff01e97eb2cb732018da15f0035178656a32ed8c1a3a77382'),
)


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write_private(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)


def main():
    started = time.process_time()
    destination = ROOT / 'prepared_allowed'
    destination.mkdir(mode=0o700, exist_ok=False)
    cases, inputs, sources = [], {}, []
    target = destination / 'allowed305.zip'
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        for stage, filename, digest in SOURCES:
            path = DELIVERY / filename
            with path.open('rb') as stream:
                actual_digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if actual_digest != digest:
                raise ValueError('source archive identity: ' + filename)
            sources.append({'filename': filename, 'sha256': digest, 'bytes': path.stat().st_size})
            with zipfile.ZipFile(path) as archive:
                files = {r['path']: r for r in json.loads(archive.read('BUNDLE_MANIFEST.json'))['files']}
                source = json.loads(archive.read(files['CANDIDATE_INPUT_MANIFEST.json']['object']))
                for case in source['cases']:
                    base = 'candidate/' + case['output_name'] + '/'
                    members = {'world': 'ALLOWED_WORLD.json.gz', 'graph': 'C_RAW_OWN_GRAPH.json.gz',
                               'e6': 'e6_ACTIONS.u8', 'r3': 'r3_ACTIONS.u8'}
                    row = {'index': len(cases), 'source_stage': stage, 'source_case':
                           {k: case[k] for k in ('case_id', 'output_name', 'ordinal', 'group', 'split', 'states')},
                           'files': {}, 'source_members': {}}
                    for key, name in members.items():
                        source_path = base + name
                        record = files[source_path]
                        raw = archive.read(record['object'])
                        if identity(raw) != {k: record[k] for k in ('bytes', 'sha256')}:
                            raise ValueError('source object identity: ' + source_path)
                        logical = 'inputs/case_' + str(row['index']).zfill(4) + '/' + name
                        row['files'][key] = logical
                        row['source_members'][key] = source_path
                        inputs[logical] = identity(raw)
                        info = zipfile.ZipInfo(logical, (1980, 1, 1, 0, 0, 0))
                        info.external_attr = 0o100600 << 16
                        info.compress_type = zipfile.ZIP_DEFLATED
                        output.writestr(info, raw)
                    cases.append(row)
    os.chmod(target, 0o600)
    manifest = {'schema': 'allowed-risk-preflight-inputs-v1', 'cases': cases, 'inputs': inputs,
                'source_archives': sources, 'no_evaluation_inputs': True}
    write_private(destination / 'PREFLIGHT_INPUTS.json', jb(manifest))
    if len(cases) != 305 or sum(x['source_case']['states'] for x in cases) != 134211:
        raise ValueError('fixed case axes')
    receipt = {'schema': 'allowed-risk-preparation-v1', 'cases': len(cases), 'states': 134211,
               'input_files': len(inputs), 'source_archives': sources,
               'package': identity(target.read_bytes()),
               'manifest': identity((destination / 'PREFLIGHT_INPUTS.json').read_bytes()),
               'cpu_seconds': time.process_time() - started,
               'support_expansions': 0, 'actor_calls': 0, 'value_DP': 0, 'risk_oracles': 0}
    write_private(destination / 'PREPARATION_RECEIPT.json', jb(receipt))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
