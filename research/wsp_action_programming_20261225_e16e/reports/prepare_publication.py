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
    selected = ['ANALYTIC_CONTROL_DERIVATION.zh.md', 'WEIGHT_SPACE_LITERATURE_20261225.zh.md',
                'RESEARCH_SYNTHESIS.zh.md']
    directories = ('fresh_evaluation_v2', 'fresh_evaluation_v2_replay', 'actual_schur',
                   'full_bp_baseline', 'full_bp_evaluation')
    for directory in directories:
        for path in sorted((root / directory).iterdir()):
            if path.is_file() and path.suffix in ('.py', '.md', '.json') and '.private.' not in path.name:
                selected.append(str(path.relative_to(root)))
    for manifest_name in ('FRESH2_PUBLICATION_MANIFEST.json', 'ACTUAL_SCHUR_PUBLICATION_MANIFEST.json'):
        manifest_path = root / 'structural_methods' / manifest_name
        manifest = json.loads(manifest_path.read_text())
        selected.append(str(manifest_path.relative_to(root)))
        for entry in manifest['public_files']:
            path = root / 'structural_methods' / entry['file']
            observed = identity(path.read_bytes())
            assert all(observed[key] == entry[key] for key in ('bytes', 'sha256'))
            selected.append(str(path.relative_to(root)))
    selected += ['reports/build_figures.py', 'reports/build_bp_comparison.py',
                 'reports/prepare_publication.py']
    elements = []
    identities = {}
    for relative in sorted(set(selected)):
        path = root / relative
        payload = path.read_bytes()
        content = payload.decode('utf-8')
        assert not re.search(r'/(?:workspace/scratch|home/agent|tmp/wsp-)[A-Za-z0-9_/.-]+', content), relative
        assert not re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY', content), relative
        if path.suffix == '.py':
            ast.parse(content, filename=relative)
        if path.suffix == '.json':
            json.loads(content)
        identities[relative] = identity(payload)
        elements.append(dict(path='research/wsp_action_programming_20261225_e16e/' + relative,
                             mode='100644', type='blob', content=content))
    manifest = dict(schema='hepta.wsp.publication-round3.v1', date='2026-12-25',
                    files=identities, private_raw_data_included=False,
                    scope=['Second independent512-world confirmation and its independent review',
                           'Explicit-source replay with1026 byte-equal records; historical omitted pin retained',
                           'Actual48plan Schur readout mechanism and independent calibration review',
                           'Frozen full4287parameter BP fit and completed689world secondary evaluation',
                           'Analytic derivation, primary-source literature review and complete synthesis'],
                    pending_separate_evidence=['Schur per-state validation replay',
                                               'Independent completed BP outcome review',
                                               'Combined native fresh2 owner integration'],
                    exclusions=['Private runtime observations and private application source audit',
                                'Raw checkpoints, per-world actions, hidden states and full PMFs',
                                'All private input descriptors and Library account metadata'],
                    force_push=False, new_branches_created=0)
    manifest_content = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + '\n'
    (root / 'ROUND3_PUBLICATION_MANIFEST.json').write_text(manifest_content)
    elements.append(dict(path='research/wsp_action_programming_20261225_e16e/ROUND3_PUBLICATION_MANIFEST.json',
                         mode='100644', type='blob', content=manifest_content))
    options.output.write_text(json.dumps(elements, ensure_ascii=True, separators=(',', ':')))
    print(json.dumps(dict(files=len(elements), payload=identity(options.output.read_bytes()),
                          manifest=identity(manifest_content.encode())), sort_keys=True))


if __name__ == '__main__':
    main()
