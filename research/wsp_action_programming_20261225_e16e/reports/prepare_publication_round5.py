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
    selected = [ROOT / name for name in ('RESEARCH_SYNTHESIS.zh.md', 'WEIGHT_SPACE_LITERATURE_20261225.zh.md', 'reports/prepare_publication_round5.py')]
    for directory in ('tail_risk_admission', 'domain_support_audit', 'population_gate'):
        selected.extend(path for path in (ROOT / directory).rglob('*')
                        if path.is_file() and '__pycache__' not in path.parts
                        and '.private.' not in path.name
                        and path.suffix in ('.py', '.md', '.json', '.jsonl', '.npz', '.gz'))
    for pattern in ('TAIL_RISK_REVIEW*', 'STATISTICAL_PLANNING_REVIEW*'):
        selected.extend(path for path in (ROOT / 'structural_methods').glob(pattern)
                        if path.is_file() and '.private.' not in path.name
                        and path.suffix in ('.py', '.md', '.json'))
    entries, blobs, pins = [], [], {}
    for path in sorted(set(selected)):
        relative = str(path.relative_to(ROOT))
        raw = path.read_bytes()
        actual = identity(raw)
        binary = path.suffix in ('.npz', '.gz')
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
    manifest = dict(schema='hepta.wsp.publication-round5.v1', date='2026-12-25', files=pins,
        scope=['Joint mean/CVaR/calls/J future-bound derivation and independent source/implementation review',
               'Source state-machine support and finite loss-alphabet planning versions, all historical results retained',
               'Outward interval and exact integer/rational finite-sample-bound implementation on exposed512 PMFs',
               'Updated source-attributed full-horizon and persistent-generation research progress'],
        complete_aggregate_replay_inputs_included=True,
        binary_files='Only compressed own source snapshots and aggregate statistical moments/ranges; no checkpoints, rows or per-world PMFs',
        private_raw_data_included=False, future_scientific_samples_launched_by_these_packages=0,
        current_population_qualification=False, production_adoption=False,
        previous_manifests_retained=True,
        exclusions=['Model parameter bytes, raw worlds/PMFs/features, private application source and device/account metadata',
                    'Private preflight traceback retained only in the authorized evidence bundle'])
    manifest_content = json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=False) + '\n'
    manifest_path = ROOT / 'ROUND5_PUBLICATION_MANIFEST.json'
    with manifest_path.open('x') as stream:
        stream.write(manifest_content)
    entries.append(dict(path=PREFIX + manifest_path.name, mode='100644', type='blob', content=manifest_content))
    for suffix, value in (('tree', entries), ('blobs', blobs)):
        with (options.output / ('ci_round5_' + suffix + '_payload.json')).open('x') as stream:
            json.dump(value, stream, ensure_ascii=True, separators=(',', ':'))
    print(json.dumps(dict(files=len(entries), blobs=len(blobs), blob_bytes=sum(value['bytes'] for value in blobs),
                         tree_payload_bytes=(options.output / 'ci_round5_tree_payload.json').stat().st_size,
                         blobs_payload_bytes=(options.output / 'ci_round5_blobs_payload.json').stat().st_size,
                         manifest=identity(manifest_content.encode())), sort_keys=True))


if __name__ == '__main__':
    main()
