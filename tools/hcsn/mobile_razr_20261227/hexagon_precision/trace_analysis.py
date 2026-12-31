from pathlib import Path
import json,struct,hashlib
base=Path('/home/qq/hepta-razr-final-e20-20261229/leased-qnn-r5-device-root-r1')
paths=[base/'fp32io-a2/TRAJECTORY.jsonl',base/'fp16io-a1/TRAJECTORY.jsonl']
res={'scope':'offline trace comparison only; no runtime or phone execution','files':[],'dense_calls':0,'output_scalars':0,'fp32io_non_half_output_scalars':0,'dense_payload_differences':0,'event_result_differences':0,'per_slot':{}}
for p in paths:
 sha=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):sha.update(chunk)
 res['files'].append({'path':str(p),'bytes':p.stat().st_size,'sha256':sha.hexdigest()})
def ish(x):
 try:return x==struct.unpack('<e',struct.pack('<e',x))[0]
 except OverflowError:return False
with paths[0].open() as f,paths[1].open() as g:
 for a,b in zip(f,g,strict=True):
  a,b=json.loads(a),json.loads(b)
  assert (a['kind'],a['case'],a['event'])==(b['kind'],b['case'],b['event'])
  if a['kind']=='dense':
   assert a['code']==0 and b['code']==0
   r=res['per_slot'].setdefault(str(a['call']),{'calls':0,'scalars':0,'non_half':0,'payload_differences':0})
   ys=a['output_returned']
   non=sum(not ish(x) for x in ys)
   diff=a['input_f64_before_tensor_conversion']!=b['input_f64_before_tensor_conversion'] or ys!=b['output_returned']
   res['dense_calls']+=1;res['output_scalars']+=len(ys);res['fp32io_non_half_output_scalars']+=non;res['dense_payload_differences']+=diff
   r['calls']+=1;r['scalars']+=len(ys);r['non_half']+=non;r['payload_differences']+=diff
  elif a['kind']=='event_result':
   keys=['proposed_state','features','original_output','phone_output']
   res['event_result_differences']+=any(a[k]!=b[k] for k in keys)
print(json.dumps(res,separators=(',',':')))
