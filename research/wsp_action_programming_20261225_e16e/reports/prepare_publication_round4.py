import argparse
import ast
import hashlib
import json
from pathlib import Path
import re


def identity(payload):
    return dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest(),
                git_blob=hashlib.sha1(b'blob ' + str(len(payload)).encode() + b'\0' + payload).hexdigest())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    root = options.root.resolve()
    selected = ['RESEARCH_SYNTHESIS.zh.md', 'WEIGHT_SPACE_LITERATURE_20261225.zh.md',
                'actual_schur/README.zh.md', 'reports/prepare_publication_round4.py']
    for relative in ('actual_schur_validation/PUBLICATION_MANIFEST.json',
                     'structural_methods/FULL_BP_PUBLICATION_MANIFEST.json'):
        manifest_path = root / relative
        manifest = json.loads(manifest_path.read_text())
        selected.append(relative)
        for entry in manifest['public_files']:
            path = manifest_path.parent / entry['file']
            observed = identity(path.read_bytes())
            assert all(observed[key] == entry[key] for key in ('bytes', 'sha256'))
            selected.append(str(path.relative_to(root)))
    selected += ['statistical_planning/' + name for name in
                 ('plan.py', 'PROTOCOL.json', 'FREEZE.json', 'RESULT.json', 'README.zh.md')]
    elements, identities = [], {}
    for relative in sorted(set(selected)):
        path = root / relative
        payload = path.read_bytes()
        content = payload.decode('utf-8')
        assert '.private.' not in relative
        assert not re.search(r'/(?:workspace/scratch|home/agent|tmp/wsp-)[A-Za-z0-9_/.-]+', content), relative
        assert not re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY', content), relative
        if path.suffix == '.py':
            ast.parse(content, filename=relative)
        if path.suffix == '.json':
            json.loads(content)
        identities[relative] = identity(payload)
        elements.append(dict(path='research/wsp_action_programming_20261225_e16e/' + relative,
                             mode='100644', type='blob', content=content))
    manifest = dict(schema='hepta.wsp.publication-round4.v1', date='2026-12-25', files=identities,
         scope=['Actual Schur per-state validation and102235 independent saved-record reconstructions',
                'Full4287parameter BP independent689world review,1464 scalar checks',
                'Exposed-pilot sample/resource planning only; original96-comparison family unchanged',
                'Updated synthesis with completed native integration and attributed concurrent research'],
         previous_manifest='ROUND3_PUBLICATION_MANIFEST.json retained unchanged as historical publication',
         private_raw_data_included=False, production_adoption=False,
         exclusions=['Checkpoints, worlds, PMFs, activations, private paths and native state',
                     'Private application source/audit/diagnostic fixes', 'Library account metadata'])
    manifest_content = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + '\n'
    with (root / 'ROUND4_PUBLICATION_MANIFEST.json').open('x') as stream:
        stream.write(manifest_content)
    elements.append(dict(path='research/wsp_action_programming_20261225_e16e/ROUND4_PUBLICATION_MANIFEST.json',
                         mode='100644', type='blob', content=manifest_content))
    with options.output.open('x') as stream:
        json.dump(elements, stream, ensure_ascii=True, separators=(',', ':'))
    print(json.dumps(dict(files=len(elements), payload=identity(options.output.read_bytes()),
                          manifest=identity(manifest_content.encode())), sort_keys=True))


if __name__ == '__main__':
    main()
