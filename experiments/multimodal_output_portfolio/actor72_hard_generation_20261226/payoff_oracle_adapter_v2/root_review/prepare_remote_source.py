"""Create only a frozen finite-oracle source tree; imports no candidate code."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path('/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1/followup_actor72_hard_generation_v1/payoff_oracle_adapter_v2')
PACKET_SHA = '1548a88b7bb595eba84e7f34d3737f7697e9769af0a393662cf54d106e8d5910'
MANIFEST_SHA = '5ffb8004ccec189ec55e0cef85e071193f54416e929365c492cb2e032f300fde'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    raw = sys.stdin.buffer.read(262145)
    assert len(raw) == 117959 and pin(raw)['sha256'] == PACKET_SHA
    p = json.loads(raw)
    assert p['root'] == str(ROOT) and p['source_manifest_sha256'] == MANIFEST_SHA
    source = p['source_files']
    assert len(source) == 12 and all(Path(n).name == n for n in source)
    mfraw = source['SOURCE_MANIFEST.json'].encode()
    assert pin(mfraw)['sha256'] == MANIFEST_SHA
    mf = json.loads(mfraw)['files']
    assert set(source) == set(mf) | {'SOURCE_MANIFEST.json'}
    checks = {}
    for name, text in source.items():
        b = text.encode()
        if name in mf:
            assert pin(b) == mf[name]
        if name.endswith('.py'):
            ast.parse(text, filename=name)
        checks[name] = pin(b)
    ROOT.mkdir(exist_ok=False)
    (ROOT / 'source').mkdir()
    for name, text in source.items():
        with (ROOT / 'source' / name).open('xb') as f:
            f.write(text.encode()); f.flush(); os.fsync(f.fileno())
    for name, item in checks.items():
        assert pin((ROOT / 'source' / name).read_bytes()) == item
    report = {'schema': 'ndu.oracle.source-only-preparation.v1', 'passed': True,
        'root': str(ROOT), 'packet': pin(raw), 'source_manifest_sha256': MANIFEST_SHA,
        'members': checks, 'AST_python_files': 7, 'candidate_imports': 0,
        'scientific_calls': 0, 'source_only': True}
    b = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()
    with (ROOT / 'STATIC_SOURCE_READBACK.json').open('xb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    print(json.dumps({'passed': True, 'members': 12, 'static_report': pin(b),
                      'candidate_imports': 0, 'scientific_calls': 0}), flush=True)


if __name__ == '__main__':
    main()
