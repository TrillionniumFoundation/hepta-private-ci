"""Open the previously reserved second panel of human voltages after all driven parameters are bound."""
import concurrent.futures
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'allen_voltage'))
from acquire import hash_file, make_record

if __name__=='__main__':
    rows=json.loads((HERE/'seal.json').read_text())
    for n,h in rows['training_sources'].items():
        if hash_file(HERE/n)!=h:raise ValueError('sealed source changed')
    extra=HERE.parent/'allen_endpoint/additional_sources.json'; records=json.loads(extra.read_text())['records']
    orig=json.loads((HERE.parent/'allen_external/sources.json').read_text())['records']
    prior={(r['donor'],s['sweep']) for r in orig for s in r['sweeps']}
    group={(r['donor'],s['sweep']) for r in records for s in r['sweeps']}
    if prior&group:raise ValueError('reserved external sweeps overlap the original panel')
    cache=HERE/'working/external';cache.mkdir(parents=True,exist_ok=True)
    source=HERE.parent/'allen_endpoint/working/additional'
    with concurrent.futures.ThreadPoolExecutor(2) as workers:
        out=list(workers.map(lambda r:make_record(r,source,cache),records))
    (HERE/'external-sources.json').write_text(json.dumps(dict(parent_manifest_sha256=hash_file(extra),
        sealed_sha256=hash_file(HERE/'seal.json'),disjoint_sweeps=len(group),records=out),indent=2)+'\n')
    if any(r['status']!='ok' for r in out):raise RuntimeError('unavailable voltage records found')
