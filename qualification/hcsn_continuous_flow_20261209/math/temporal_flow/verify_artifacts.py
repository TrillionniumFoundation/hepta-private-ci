"""Check the distributed snapshot and identify expected original outcomes."""
from pathlib import Path
import json
from .replay import verify,digest,HERE


def check():
    _,rows=verify()
    summary=json.loads((HERE/'REPLAY_REPORT.json').read_text())
    if not summary['all_reproduced']:raise ValueError('incomplete isolated replay')
    for old,new in zip(rows,summary['stages'],strict=True):
        if old['reference']!=new['recomputed'] or old['snapshot']!=new['snapshot']:
            raise ValueError('replay snapshot '+old['module'])
    artifact=json.loads((HERE/'ARTIFACTS_SHA256.json').read_text())
    for k,h in artifact['sources'].items():
        if digest(HERE.parent/k)!=h:raise ValueError('artifact checksum '+k)
    pins=sorted(HERE.glob('*MANIFEST.json'))
    for f in pins:
        for k,h in json.loads(f.read_text())['sources'].items():
            if digest(HERE.parent/k)!=h:raise ValueError('manifest dependency '+k)
    results=[]
    for f in sorted(HERE.glob('*RESULT.json')):
        r=json.loads(f.read_text())
        target=f.name.replace('RESULT.json','MANIFEST.json')
        if f.name=='RESULT.json':target='SOURCE_MANIFEST.json'
        if digest(HERE/target)!=r['manifest']:raise ValueError('result reference '+f.name)
        if r['passed']!=(f.name!='KNOT_RESULT.json'):raise ValueError('unexpected status '+f.name)
        results.append(f.name)
    return dict(verified=True,artifact_sources=len(artifact['sources']),
                checked_manifests=len(pins),checked_studies=len(results),
                expected_failed_snapshot='KNOT_RESULT.json',replayed_studies=len(rows))


if __name__=='__main__':print(json.dumps(check(),indent=2))

