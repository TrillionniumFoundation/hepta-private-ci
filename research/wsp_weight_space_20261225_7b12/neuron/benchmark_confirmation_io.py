"""Storage-only old-data replay; no new worlds or model operations."""
import resource,sys,time
from pathlib import Path
import io_tools as c
from cloud_evidence import Evidence
HERE=Path(__file__).resolve().parent
root=HERE/'qualification_io_v1';root.mkdir(exist_ok=False)
science=root/'science';science.mkdir()
sys.path.insert(0,str(HERE/'reference/evaluation'));import prospective_common as common
summary=dict(schema='hepta-confirmation-storage-only-qualification-v1',completed=False,counts={},
    new_worlds=0,original_model_forwards=0,gradient_steps=0,source=c.pin(c.read(HERE/'cloud_evidence.py')))
resource.setrlimit(resource.RLIMIT_CPU,(100,120))
start=time.process_time();wall=time.monotonic();evidence=Evidence(root,summary)
evidence.bind_writes(science,common,c)
d=c.load(HERE/'development_inputs_v1/DATASET.json')
for i in range(256):
    c.save(science,'proposals/%04d.json'%i,dict(synthetic_storage_replay=True,public=d['cases'][i%177]['public']))
for i in range(256):
    case=d['cases'][i%177]
    common.create(science,'graphs/%04d.json.gz'%i,c.read(HERE/'development_inputs_v1'/case['world']['file'],case['world']),binary=True)
for i in range(256):
    case=d['cases'][i%177]
    common.create(science,'evaluation/%04d.json.gz'%i,c.read(HERE/'matched_development_evaluation_v1/evaluation'/(case['name']+'.json.gz')),binary=True)
c.save(science,'SYNTHETIC_BOOTSTRAP_CAPACITY.bin',bytes(20000*12*8),binary=True)
summary.update(completed=True,CPU_seconds=time.process_time()-start,wall_seconds=time.monotonic()-wall,
    scientific_file_writes=769,synthetic_nonstatistical=True,
    scope='actual frozen writer/fsync/manifests/create scans, old177 bytes repeated to256; no sampling/inference')
c.save(science,'RESULT.json',summary)
print(c.save(root,'BENCHMARK_RESULT.json',summary));print(summary['CPU_seconds'],summary['wall_seconds'])
