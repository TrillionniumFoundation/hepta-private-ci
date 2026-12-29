from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent
ROOT='/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v6'
META='/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-replay-admission-29c21622-v2'
MF='3e7cd4b459033deaa4e36bbb0fe4515db5c2812b175ae1559b289a74458a0553'
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def obj(x):
 assert x.get('isError') is not True
 return x.get('structuredContent') or json.loads(next(y['text'] for y in x['content'] if y['type']=='text'))
def pin(path,b):return {'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
d=json.loads((P/'ALL10_ADMIT_SOURCE.v2.json').read_text())
rr=obj(d['receipts_original']);assert not rr['truncated'] and len(rr['files'])==10
receipts={x['path']:x for x in rr['files']}
files=[];plans=[]
for c in d['cases']:
 u,col=c['unit'],c['column'];base=f'{ROOT}/unit_{u}/replay_{col}';prefix=f'R_{u}_{col}.'
 meta=f'{META}/R_{u}_{col}';status,logs,start=(obj(c[k+'_original']) for k in ('status','logs','start'))
 jid=c['job'] if isinstance(c['job'],str) else c['job']['id']
 assert status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable']
 assert start['job']['id']==logs['job_id']==status['job_id']==jid
 assert not logs['stderr']['text'] and logs['stderr']['eof'] and logs['stdout']['eof']
 r=receipts[base+'/replay_once_v1.RECEIPT.json'];receipt_raw=r['text'].encode()
 assert r['eof'] and len(receipt_raw)==r['size'] and hashlib.sha256(receipt_raw).hexdigest()==r['sha256']
 assert logs['stdout']['text'].encode()==receipt_raw+b'\n'
 receipt=json.loads(receipt_raw);assert receipt['passed'] and receipt['artifact']['complete_readback']
 normal={}
 for typ in ('start','status','logs'):
  b=canon(c[typ+'_original']);path=meta+'/'+typ.upper()+'.original.json';normal[typ]=pin(path,b);files.append({**normal[typ],'text':b.decode()})
 rq_raw=d['expected']['contents'][prefix+'NORMAL_REQUEST.expected.json'].encode()
 assert json.loads(rq_raw)==c['request']
 normal['request']=pin(base+'/replay.NORMAL_REQUEST.json',rq_raw)
 br=d['expected']['contents'][prefix+'BINDING.expected.json'].encode()
 actual={'job_id':jid,'normal':normal,'unit_binding':pin(base+'/replay.BINDING.json',br),'receipt':pin(r['path'],receipt_raw),
         'archive':{k:receipt['artifact'][k] for k in ('path','bytes','sha256')}}
 intent={'schema':'ndu.desktop-projection.admit-intent.v1','stage':'replay','unit_id':u,'column':col,'actual':actual}
 raw=canon(intent);ip=meta+'/ADMIT_INTENT.actual-bytes.v2.json';files.append({**pin(ip,raw),'text':raw.decode()})
 output=ROOT+f'/control_admit_replay_{u}_{col}_actual_bytes_v2'
 rq={'host':'desktop','executable':'/usr/bin/python3','args':['-I','-B','-u',ROOT+'/source/CONTROL.py','--action','admit',
     '--source-sha256',MF,'--input',ip,'--input-sha256',hashlib.sha256(raw).hexdigest(),'--output',output],
     'cwd':ROOT,'idempotency_key':f'ndu-replay-admit-{u}-{col}-actual-bytes-v2-child-not-H-dispatched',
     'timeout_seconds':120,'memory_max_bytes':1<<30,'cpu_quota_percent':100,'nice':15}
 plans.append({'unit':u,'column':col,'request_template':rq,'actual':actual,'result_path':output+'/RESULT.json',
               'execution_kind':'unchanged CONTROL CLI subprocess of one durable metadata-only batch; no child H job claimed'})
 target=P/'actual_bytes_v2'/('R_'+u+'_'+col);target.mkdir(parents=True,exist_ok=True)
 for name,body in [('ADMIT_INTENT.actual-bytes.v2.json',raw),('ACTUAL_RECEIPT.original.json',receipt_raw),
                   ('REQUEST.original.json',rq_raw),('CONTROL_REQUEST.template.json',canon(rq))]:
  (target/name).write_bytes(body)
 for typ in ('start','status','logs'):(target/(typ.upper()+'.original.json')).write_bytes(canon(c[typ+'_original']))
packet={'schema':'ndu.root.ten-replay-actual-byte-admission.v2','root':META,'files':files,'plans':plans,
        'scientific_reexecution':False,'previous_failed_metadata_attempts_preserved':True,
        'correction':'Receipt descriptors use actual complete file bytes; stdout includes one additional newline.'}
raw=canon(packet);(P/'ALL10_ADMIT_PACKET.v2.json').write_bytes(raw);(P/'ALL10_ADMIT_PLAN.v2.json').write_bytes(canon(plans))
print(json.dumps({'files':len(files),'cases':len(plans),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'root':META}))

