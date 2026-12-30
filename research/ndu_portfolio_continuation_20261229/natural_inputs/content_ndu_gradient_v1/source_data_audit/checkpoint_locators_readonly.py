import hashlib,json
from pathlib import Path
root=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
p=root/'execution/four_modal_ndu_tail_calls4_actual_rog_v1/public_review/RUN_RECEIPT.json'
r=json.loads(p.read_bytes());argv=r['command'];old=Path(argv[argv.index('--three-inputs')+1])
files={}
for name in ('image.pt','image.config.json','speech.pt','speech.config.json'):
 path=old/name
 if path.is_symlink() or not path.is_file() or path.stat().st_size>2000000:raise ValueError('frozen checkpoint/config location')
 raw=path.read_bytes();identity=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
 if identity!=r['input_before'][name]['identity']:raise ValueError('checkpoint identity mismatch')
 files[name]=dict(path=str(path),**identity)
out=dict(schema='hepta.content-gradient-readonly-checkpoint-locators.v1',files=files,source_receipt=dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()),checkpoint_deserialized=False,torch_imported=False)
target=root/'natural_inputs/content_ndu_gradient_source_audit_v1/CHECKPOINT_LOCATORS_V1.json'
payload=(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
with target.open('xb') as f:f.write(payload)
print(json.dumps(dict(report_identity=dict(path=str(target),bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest()),files=files),sort_keys=True))
