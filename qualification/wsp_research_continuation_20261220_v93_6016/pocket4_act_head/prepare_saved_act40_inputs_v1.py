"""Byte-only recovery of the original preselected ACT40; no float decoding."""
from pathlib import Path
import hashlib, io, json, os, resource, signal, time, zipfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=HERE/'inputs'
ARCHIVE=HERE/'retained_originals/Hepta_Pocket4_Historical_Taps_And_Fixed_Guard_Complete_20261221.private.zip'
PREFIX='frozen_prelaunch/prior_R7_complete/original_inputs/inputs/original72_capture/'
START,CPU=time.monotonic(),time.process_time()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def identity(x):return {k:x[k] for k in ('bytes','sha256')}
def main():
 os.umask(0o077)
 resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,)*2)
 resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,)*2)
 def expired(*unused):raise TimeoutError('10 second byte recovery cap')
 signal.signal(signal.SIGALRM,expired);signal.alarm(10)
 OUT.mkdir(mode=0o700,exist_ok=False)
 raw=ARCHIVE.read_bytes()
 assert pin(raw)=={'bytes':13937327,'sha256':'f2ea773ddf730311ea013c2d33fd9648a7c6539e3088df0c8886dec2af491a60'}
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  inner=z.read('complete_dependencies/Hepta_WSP_PRICE_PhaseA_Completed_R7_20261220.private.zip')
 assert pin(inner)=={'bytes':9109248,'sha256':'76a94d15eafd1e9b565e2e6b1bd149253f58934046f76279257aee4937407539'}
 prior=ROOT/'hia_pocket4_rank4_guard_source_v70/inputs'
 names=['capture_manifest.json','capture_started.json','head_manifest.json','current_adapter.safetensors','model_source.py','resident_model_source.py','common_source.py']
 copies={n:(prior/n).read_bytes() for n in names};source_pins={n:pin(b) for n,b in copies.items()}
 known={'capture_manifest.json':'275be5f17c125871fbc7cc319722336d00d0a53db55f8f86a9a0f92796284180','capture_started.json':'50b9702c4a70bddd3bee1f616bc17d5ebe8778c3bd95319aa8a8090345c4449b','head_manifest.json':'1616fd793dd7328364d0c854152231712320af3f6299ee05389c7f5a0913d8ac','current_adapter.safetensors':'94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'}
 assert all(source_pins[n]['sha256']==s for n,s in known.items())
 manifest=json.loads(copies['capture_manifest.json']);records={r['name']:r for r in manifest['records']}
 assert manifest['status']=='CAPTURE_COMPLETE_NOT_REPAIR' and manifest['complete_row_receipts']==72 and len(records)==937
 hidden,logits,receipts,rows=bytearray(),bytearray(),bytearray(),[]
 with zipfile.ZipFile(io.BytesIO(inner)) as z:
  assert len(z.namelist())==len(set(z.namelist()))==1322
  assert z.read(PREFIX+'MANIFEST.json')==copies['capture_manifest.json'] and z.read(PREFIX+'STARTED.json')==copies['capture_started.json']
  for i in range(32,72):
   name='%03d_receipt.json'%i;receipt=z.read(PREFIX+name);assert pin(receipt)==identity(records[name])
   r=json.loads(receipt)
   assert r['index']==i and r['kind']=='ACT' and type(r['parent_correct']) is bool and r['batch_rows']==1 and r['forward_mode']=='EVAL_NO_GRAD'
   tp={}
   for key,shape,size,buffer in [('act2_input',[1,256],1024,hidden),('action_logits',[1,2],8,logits)]:
    t=r['tensors'][key];assert t['name']=='%03d_%s.bin'%(i,key) and t['shape']==shape and t['dtype']=='torch.float32'
    b=z.read(PREFIX+t['name']);assert len(b)==size and pin(b)==identity(t)==identity(records[t['name']])
    buffer.extend(b);tp[key]=pin(b)
   receipts.extend(len(receipt).to_bytes(4,'little'));receipts.extend(receipt)
   rows.append({'ordinal':i,'group':'ACT_protection40','row_id':r['row_id'],'input_id':r['input_id'],'target':0 if r['parent_correct'] else 1,'parent_correct':r['parent_correct'],'receipt':pin(receipt),**tp})
 assert len(hidden)==40960 and len(logits)==320 and len(rows)==40
 hm=json.loads(copies['head_manifest.json']);tensors={x['name']:x for x in hm['tensors']}
 heads=ROOT/'root_wsp_v72/original_head_archive_v75/head_original_words'
 for name in ('base_act_head_2','parent_act_head_2','bias_act_head_2'):
  t=tensors[name];assert len(t['parts'])==1;b=(heads/t['parts'][0]['name']).read_bytes();assert pin(b)==identity(t);copies[name+'.f32le']=b
 assert copies['base_act_head_2.f32le']==copies['parent_act_head_2.f32le']
 copies.update({'ACT40_hidden256.f32le':bytes(hidden),'ACT40_logits2.f32le':bytes(logits),'ACT40_original_receipts.frames':bytes(receipts),'ACT40_rows.private.json':(json.dumps(rows,sort_keys=True,indent=2)+'\n').encode()})
 assert sum(map(len,copies.values()))<1048576
 for name,b in copies.items():
  with (OUT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 report={'schema':'wsp.pocket4.ACT40.byte-recovery.v1','complete':True,'outer':pin(raw),'inner':pin(inner),'input_files':{n:pin(b) for n,b in copies.items()},'source_pins':source_pins,'selected_ordinals':list(range(32,72)),'selection_rule':'all original40 ACT protection rows in original order; already exposed, no new split','original_40_row_payloads_CRC_SHA_verified':True,'original_parent_action_effective_weight_equals_frozen_base_bytes':True,'new_F32_decode_or_model_or_solver_or_training_calls':0,'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START}
 assert pin(ARCHIVE.read_bytes())==report['outer']
 (HERE/'INPUT_RECOVERY.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
 print(json.dumps({'complete':True,'files':len(copies),'bytes':sum(map(len,copies.values())),'rows':40,'new_numeric_calls':0,'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START}),flush=True)
 signal.alarm(0)
if __name__=='__main__':main()
