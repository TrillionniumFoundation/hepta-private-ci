import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'research/wsp_action_programming_20261225_e16e/'


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    assert options.output.is_dir()
    selected = {ROOT / name for name in ('RESEARCH_SYNTHESIS.zh.md', 'WEIGHT_SPACE_LITERATURE_20261225.zh.md',
                 'reports/prepare_publication_round6.py', 'population_gate/bound_gate.py',
                 'population_gate/BOUND_API.zh.md', 'population_gate/qualify_bound.py')}
    for directory in ('prospective_evaluation', 'prospective_evaluation/v2'):
        base = ROOT / directory
        listing = base / 'PUBLICATION_ALLOWLIST.json'
        for name, expected in json.loads(listing.read_bytes())['files'].items():
            path = base / name
            actual = identity(path.read_bytes())
            assert all(actual[key] == expected[key] for key in ('bytes', 'sha256')), str(path)
            selected.add(path)
        selected.add(listing)
        selected.add(base / 'QUALIFICATION_SEAL.json')
    for suffix in ('GATE', 'BOUND'):
        listing = ROOT / 'structural_methods' / ('TAIL_RISK_REVIEW_' + suffix + '_PUBLIC_ALLOWLIST.json')
        members = json.loads(listing.read_bytes())['members']
        if isinstance(members, dict):
            members = [dict(file=name, **expected) for name, expected in members.items()]
        assert isinstance(members, list)
        for item in members:
            path = listing.parent / item['file']
            actual = identity(path.read_bytes())
            assert all(actual[key] == item[key] for key in ('bytes', 'sha256')), str(path)
            selected.add(path)
        selected.add(listing)
    for directory in ('factor_arithmetic', 'population_gate/bound_run1'):
        selected.update(path for path in (ROOT / directory).rglob('*') if path.is_file()
                        and path.suffix in ('.cpp', '.py', '.md', '.json') and '__pycache__' not in path.parts)
    entries, blobs, pins = [], [], {}
    for path in sorted(selected):
        relative = str(path.relative_to(ROOT))
        assert '.private.' not in relative and '/future_v1/' not in relative
        raw = path.read_bytes()
        actual = identity(raw)
        binary = path.suffix == '.gz'
        if not binary:
            content = raw.decode('utf-8')
            assert not re.search(r'/(?:workspace/scratch|home/agent|tmp/wsp-)[A-Za-z0-9_/.-]+', content), relative
            assert not re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY', content), relative
            if path.suffix == '.py':
                ast.parse(content, filename=relative)
            if path.suffix == '.json':
                json.loads(content)
        pins[relative] = actual
        entry = dict(path=PREFIX + relative, mode='100644', type='blob')
        if binary or len(raw) > 32768:
            entry['sha'] = actual['git_blob']
            blobs.append(dict(path=relative, encoding='base64', content=base64.b64encode(raw).decode(), **actual))
        else:
            entry['content'] = content
        entries.append(entry)
    manifest = dict(schema='hepta.wsp.publication-round6.v1', date='2026-12-25', files=pins,
        scope=['Exact four-policy full-graph and reachable-branch evaluation on exposed512 only',
               'Strict design-bound numerical confidence API and independent review',
               'Binary32 unmerged-factor counterexamples and exact error enclosure',
               'Updated primary-source literature and source-attributed ICL T4/full-horizon results'],
        private_raw_data_included=False, future_scientific_samples_in_this_package=0,
        current_population_qualification=False, production_adoption=False,
        previous_manifests_retained=True,
        exclusions=['Raw checkpoints, rows, full PMFs, private paths and in-progress future protocols',
                    'Cloud staging and lifecycle integration still under qualification'])
    raw = (json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=False) + '\n').encode()
    manifest_path = ROOT / 'ROUND6_PUBLICATION_MANIFEST.json'
    with manifest_path.open('xb') as stream:
        stream.write(raw)
    entries.append(dict(path=PREFIX + manifest_path.name, mode='100644', type='blob', content=raw.decode()))
    for suffix, value in (('tree', entries), ('blobs', blobs)):
        with (options.output / ('ci_round6_' + suffix + '_payload.json')).open('x') as stream:
            json.dump(value, stream, ensure_ascii=True, separators=(',', ':'))
    print(json.dumps(dict(files=len(entries), blobs=len(blobs), blob_bytes=sum(value['bytes'] for value in blobs),
                         tree_payload_bytes=(options.output / 'ci_round6_tree_payload.json').stat().st_size,
                         blobs_payload_bytes=(options.output / 'ci_round6_blobs_payload.json').stat().st_size,
                         manifest=identity(raw)), sort_keys=True))


if __name__ == '__main__':
    main()
