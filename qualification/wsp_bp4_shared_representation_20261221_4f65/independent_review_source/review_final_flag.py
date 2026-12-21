"""Only the exact reviewed flag transition; never launches scientific work."""
from pathlib import Path
import datetime, hashlib, json, os, time

base=Path('/workspace/scratch/4f65de059a71/owner_inputs/bp4_shared_representation_preparation')
out=Path(__file__).resolve().parent/'final_flag'
c=time.process_time();w=time.monotonic()
out.mkdir(exist_ok=False)
old=(base/'PROTOCOL_FOR_REVIEW.json').read_bytes();raw=(base/'PROTOCOL_FROZEN.json').read_bytes()
assert hashlib.sha256(old).hexdigest()=='fdbaeecbea3a1b026ed2e96a7b610757c125a32802a0ebfa586a5f503b59f2ae'
assert len(raw)==210811 and hashlib.sha256(raw).hexdigest()=='ac69607869f70fc6d2e3c37da64acb597c35c7bc45d2230a92b134e92cc1834e'
a=json.loads(old);b=json.loads(raw)
assert a['review_complete'] is False and b['review_complete'] is True
a['review_complete']=True
assert a==b and not Path(b['execution_root']).exists()
for pin in b['source_pins'].values():
 data=Path(pin['path']).read_bytes()
 assert len(data)==pin['bytes'] and hashlib.sha256(data).hexdigest()==pin['sha256']
s=os.statvfs(base)
r=dict(review_status='PASS_FINAL_FLAG_DELTA',protocol_sha256=hashlib.sha256(raw).hexdigest(),
 scientific_key=b['scientific_key'],preexecution_review_sha256='a1e6f55971e7b8f7d7cd51fef13e1586cb3e2ec03f28c0b3fbcd13f2fa217e95',
 only_review_flag_changed=True,source_pins_unchanged=11,scientific_execution_absent=True,
 launch_still_requires_original_free_space_gate=True,observed_free_bytes=s.f_bavail*s.f_frsize,required_free_bytes=134217728,
 new_H_or_Q_decodes=0,new_model_DP_Actor_head_native_solver_training_calls=0,
 CPU_seconds=time.process_time()-c,wall_seconds=time.monotonic()-w,observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
with (out/'PROTOCOL_FROZEN.json').open('xb') as f:f.write(raw)
data=(json.dumps(r,indent=2,sort_keys=True)+'\n').encode()
with (out/'INDEPENDENT_REVIEW.json').open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
print(json.dumps(dict(path=str(out/'INDEPENDENT_REVIEW.json'),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),result=r)))
