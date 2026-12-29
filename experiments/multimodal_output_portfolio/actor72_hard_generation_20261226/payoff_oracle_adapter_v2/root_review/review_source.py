"""Root source/manifest and declared-budget review, without candidate import."""
import ast
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE / 'ndu_actor72_payoff_oracle_adapter_v2'


def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def main():
    raw = (ROOT / 'SOURCE_PACKET.json').read_bytes()
    assert pin(raw) == {'bytes': 117959, 'sha256': '1548a88b7bb595eba84e7f34d3737f7697e9769af0a393662cf54d106e8d5910'}
    packet = json.loads(raw)
    manifest_raw = (ROOT / 'source/SOURCE_MANIFEST.json').read_bytes()
    manifest = json.loads(manifest_raw)['files']
    assert pin(manifest_raw)['sha256'] == '5ffb8004ccec189ec55e0cef85e071193f54416e929365c492cb2e032f300fde'
    assert set(packet['source_files']) == set(manifest) | {'SOURCE_MANIFEST.json'}
    members = {}
    for name, text in packet['source_files'].items():
        b = (ROOT / 'source' / name).read_bytes()
        assert b == text.encode()
        if name in manifest:
            assert pin(b) == manifest[name]
        if name.endswith('.py'):
            ast.parse(b.decode(), filename=name)
        members[name] = pin(b)
    assert (ROOT / 'source/hard_payoff_oracle.py').read_bytes() == (BASE / 'root_hard_payoff_oracle_v1/hard_payoff_oracle.py').read_bytes()
    request = json.loads((ROOT / 'PENDING_SCIENCE_REQUEST.json').read_text())
    assert request['timeout_seconds'] == 90 and request['memory_max_bytes'] == 512 << 20
    assert request['cpu_quota_percent'] == 100 and request['nice'] == 15
    result = {'schema': 'ndu.oracle.root-source-review.v2', 'passed': True,
        'members': members, 'python_AST_only': 7, 'inherited_interval_oracle_byte_identical': True,
        'manual_review': ['Exact normalized real-p law distinguished from original IEEE log-mass law.',
            'All 21 terminal nets and 10 conditional probabilities per context required.',
            'Original G failure preserved and distinct complete readonly audit required.',
            'Path fees already included in saved net; common saved F64 extra fee deducted exactly once.',
            'Five planned top-level returns and eight converter cases retained before next step.',
            '45 second work, 90 second normal and 512 MiB fixed before any numerical run.'],
        'actual_oracle_calls_at_source_review': 0, 'synthetic8_runs_at_source_review': 0,
        'new_target_model_codec_C0_gradient_calls': 0}
    out = Path(__file__).with_name('ROOT_SOURCE_REVIEW.json')
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
    prepare = {'host': 'rog', 'executable': '/usr/bin/python3.14',
        'args': ['-I', '-S', '-B', '-c', Path(__file__).with_name('prepare_remote_source.py').read_text()],
        'cwd': str(Path(packet['root']).parent), 'stdin': raw.decode(),
        'idempotency_key': 'ndu-actor72-oracle-v2-source-prepare-29c216-20261226',
        'timeout_seconds': 60, 'cpu_quota_percent': 100, 'memory_max_bytes': 256 << 20, 'nice': 15}
    Path(__file__).with_name('PREPARE_REQUEST.json').write_text(json.dumps(prepare, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'passed': True, 'members': len(members), 'python_AST_only': 7}))


if __name__ == '__main__':
    main()
