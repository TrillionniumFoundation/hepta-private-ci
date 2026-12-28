from pathlib import Path
import json,hashlib,os,time
p=Path('/tmp/wsp-neuron-a467-20261222/qp_resources_v1/DATASET.json')
root=Path('/home/qian-qi/.local/share/hepta-research/wsp601614-four-arm-full-policy-v96-v1')
r=json.loads((root/'evaluation/INPUT_READS.json').read_bytes())
a=p.lstat();b=p.read_bytes();c=p.lstat()
fields=['st_dev','st_ino','st_mode','st_nlink','st_size','st_atime_ns','st_mtime_ns','st_ctime_ns']
out={'schema':'saved-audit-first-read-diagnostic-v1','expected':{'bytes':485319,'sha256':'016596d4420ead50bd2b2491b28e34f5b7612675cb5bc26e9bad4dd60b27837f'},'observed':{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},'before':{k:getattr(a,k) for k in fields},'after':{k:getattr(c,k) for k in fields},'prior_actual_input_read':r[str(p)],'new_Actor_or_PMF_calls':0}
raw=(json.dumps(out,sort_keys=True,indent=2)+'\n').encode()
with (root/'SAVED_AUDIT_V1_INPUT_DIAGNOSTIC.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(raw.decode())
