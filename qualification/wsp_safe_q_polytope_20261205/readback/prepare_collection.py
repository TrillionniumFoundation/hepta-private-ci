"""Seal a no-forward archive readback, without running it."""
from datetime import datetime, timezone
from pathlib import Path
import ast
import base64
import gzip
import hashlib
import io
import json
import tarfile

HERE = Path(__file__).resolve().parent
REMOTE = '/home/qian-qi/.local/state/wsp-train64-safe-action-evidence-20261204-v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    with (HERE / name).open('xb') as stream:
        stream.write(raw)
    return raw


def main():
    files = ['PLAN.md', 'collect_once.py', 'reconstruct_candidate.py', 'prepare_collection.py']
    sources = []
    for name in files:
        raw = (HERE / name).read_bytes()
        if name.endswith('.py'):
            ast.parse(raw)
        sources.append({'path': REMOTE + '/' + name, 'bytes': len(raw), 'sha256': sha(raw)})
    native_plan = json.loads((HERE.parent / 'native_qualification/PLAN.json').read_bytes())
    owner_plan = json.loads((HERE.parent / 'owner_qualification/PLAN.json').read_bytes())
    wanted = {
        '/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/artifacts/TRAINED_MODEL.json',
        '/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1/output/PROPOSAL_MODEL.json',
        '/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1/output/RESULT.json',
        '/home/qian-qi/.local/state/wsp-train64-safe-action-native-20261204-v1/output/RESULT.json',
    }
    inputs = {}
    for row in native_plan['inputs'] + owner_plan['inputs']:
        if row['path'] in wanted:
            if row['path'] in inputs:
                assert inputs[row['path']] == row
            inputs[row['path']] = row
    assert set(inputs) == wanted
    for name in ['RESULT.json', 'OWNER_RECEIPT.json']:
        raw = (HERE.parent / 'owner_qualification' / name).read_bytes()
        remote = '/home/qian-qi/.local/state/wsp-train64-safe-action-owner-20261204-v1/output/' + name
        inputs[remote] = {'path': remote, 'bytes': len(raw), 'sha256': sha(raw)}
    plan = {'schema': 'hepta.fit53.safe-action.read-only-collection-plan.v1',
            'frozen_utc': datetime.now(timezone.utc).isoformat(), 'remote': REMOTE,
            'model_calls': 0, 'optimizer_calls': 0, 'new_draws': 0, 'sources': sources,
            'inputs': list(inputs.values()), 'limits': {'cpu_seconds': 120, 'wall_seconds': 150,
            'outer_timeout_seconds': 180, 'memory_bytes': 512*1024**2, 'max_input_bytes': 2*1024**3, 'max_files': 2000}}
    plan_raw = save('PLAN.json', plan)
    files.append('PLAN.json')
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w') as arc:
        for name in files:
            raw = (HERE / name).read_bytes(); info = tarfile.TarInfo(name)
            info.size = len(raw); info.mode = 0o600; info.mtime = 0
            arc.addfile(info, io.BytesIO(raw))
    tar = gzip.compress(buf.getvalue(), mtime=0)
    with (HERE / 'source.tar.gz').open('xb') as stream:
        stream.write(tar)
    stage = {'remote': REMOTE, 'files': files, 'bytes': len(tar), 'sha256': sha(tar),
             'plan_sha256': sha(plan_raw), 'base64': base64.b64encode(tar).decode()}
    save('STAGE.json', stage)
    print(json.dumps({k:v for k,v in stage.items() if k != 'base64'}))


if __name__ == '__main__':
    main()
