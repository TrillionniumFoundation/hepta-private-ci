"""Seal all eight registered primary snapshot sets before audit randomization."""
import datetime
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'plasticity'))
from experiment import CONDITIONS, LESIONS, source_manifest
from merge import merge_selection


def sha(data):
    return hashlib.sha256(data).hexdigest()


if __name__ == '__main__':
    folder = HERE / 'selections'
    assert not folder.exists(), 'sealed primary sets cannot be overwritten'
    assert not (HERE / 'audit-plans').exists(), 'selection sealing must precede audit randomization'
    scientific = HERE.parent / 'plasticity'
    for name, expected in json.loads((scientific / 'MANIFEST.json').read_text()).items():
        assert sha((scientific / name).read_bytes()) == expected
    grouped = {}
    manifests = ['manifest.json', 'remaining-manifest.json', 'recovery-manifest.json']
    for manifest in manifests:
        for job in json.loads((HERE / 'jobs' / manifest).read_text()):
            artifact_path = HERE / 'artifacts' / job['request_id'] / 'result.json'
            receipt = json.loads(artifact_path.with_name('attempt.json').read_text())
            raw = artifact_path.read_bytes()
            assert receipt['source_sha256'] == job['source_sha256']
            assert receipt['status'] == 'terminated' and receipt['returncode'] == 0 and receipt['complete']
            assert receipt['artifact_sha256'] == sha(raw)
            artifact = json.loads(raw)
            assert artifact['sources'] == source_manifest() and artifact['numpy'] == '2.3.5'
            assert artifact['phase'] == 'selection' and artifact['complete']
            key = job['task'], job['replicate']
            assert key == (artifact['result']['task'], artifact['result']['replicate'])
            assert artifact['result']['profile'] == 'registered'
            provenance = dict(request_id=job['request_id'], execution_id=artifact['execution_id'],
                              artifact_sha256=sha(raw), source_commit=receipt['source_commit'],
                              source_sha256=job['source_sha256'], conditions=artifact['result']['condition_subset'])
            grouped.setdefault(key, []).append((artifact, provenance))
    assert set(grouped) == {(task, rep) for task in ('CartPole-v1','MountainCar-v0') for rep in range(4)}
    prepared = []
    for (task, rep), inputs in sorted(grouped.items()):
        artifacts, provenance = zip(*inputs)
        result = merge_selection(artifacts)
        assert set(result['conditions']) == set(CONDITIONS + LESIONS)
        # Composite artifacts identify every physical source; their snapshots
        # retain the exact verified scientific output and complete root costs.
        artifact = dict(artifacts[0], complete=True, result=result,
                        elapsed_seconds=sum(a['elapsed_seconds'] for a in artifacts),
                        source_attempts=list(provenance),
                        execution_python_versions=sorted({a['python'] for a in artifacts}))
        raw = (json.dumps(artifact, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
        name = ('cp' if task == 'CartPole-v1' else 'mc') + f'-rep{rep}.json'
        prepared.append((name,raw,dict(task=task,replicate=rep,file=name,sha256=sha(raw),
                         conditions=len(result['conditions']), root_snapshot_digest=result['root_snapshot_digest'],
                         snapshots={k:v['snapshot_digest'] for k,v in result['conditions'].items()},
                         source_attempts=list(provenance))))
    folder.mkdir()
    for name, raw, _ in prepared:
        with (folder/name).open('xb') as output:
            output.write(raw)
    index = dict(schema='cell-r12-all-primary-selections-v1',
                 created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                 audit_randomization_generated=False, scientific_manifest_sha256=sha((scientific/'MANIFEST.json').read_bytes()),
                 snapshot_sets=[row for _,_,row in prepared])
    (folder/'index.json').write_text(json.dumps(index,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'sealed_snapshot_sets':len(prepared),'conditions_per_set':12,
                      'index_sha256':sha((folder/'index.json').read_bytes())}))
