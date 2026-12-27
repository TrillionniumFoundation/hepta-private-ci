"""Independently read back the complete CPU28 result and stage public-only rows."""
from pathlib import Path
import json,sys,gzip,base64,ast
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-recovery-v1')
OUT=ROOT/'cpu_public_qualification_v1'
spec=json.load(sys.stdin)
OUT.mkdir(mode=0o700,exist_ok=False)
def raw(p,maximum,want=None):
 p=Path(p);assert p.is_absolute() and all(not q.is_symlink() for q in (p,*p.parents))
 st=p.stat();assert p.is_file() and st.st_nlink==1 and st.st_size<=maximum
 b=p.read_bytes();after=p.stat()
 assert all(getattr(st,k)==getattr(after,k) for k in ('st_dev','st_ino','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))
 if want is not None:assert pin(b)=={k:want[k] for k in ('bytes','sha256')}
 return b
def pin(b):return {'bytes':len(b),'sha256':__import__('hashlib').sha256(b).hexdigest()}
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def write(p,b):
 p=Path(p);p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();__import__('os').fsync(f.fileno())
 assert raw(p,len(b))==b
 return {'path':str(p),**pin(b)}
packet=json.loads(gzip.decompress(raw(spec['source_packet']['path'],2<<20,spec['source_packet'])))
files={n:base64.b64decode(v,validate=True) for n,v in packet['files'].items()}
mfraw=files['SOURCE_MANIFEST.json'];mf=json.loads(mfraw)
assert pin(mfraw)['sha256']==spec['source_manifest_sha256']
assert set(files)==set(mf['files'])|{'SOURCE_MANIFEST.json'}
source=OUT/'source';source.mkdir()
for name,b in files.items():
 assert Path(name).name==name and name not in ('','..','.')
 if name!='SOURCE_MANIFEST.json':assert pin(b)==mf['files'][name]
 if name.endswith('.py'):ast.parse(b,filename=name)
 write(source/name,b)
normal={}
for key,text in spec['cpu_normal'].items():
 assert key in ('request','start','status','logs')
 normal[key]=write(OUT/'normal'/('NORMAL_'+key.upper()+'.json'),text.encode())
assert set(normal)=={'request','start','status','logs'}
transfer=json.loads(raw(ROOT/'cpu_actual_transport_v1/TRANSFER_RESULT.json',1<<20,spec['transfer_result']))
assert transfer['passed'] is True and transfer['scientific_calls']==0
byname={r['name']:r['destination'] for r in transfer['files']}
binding={'schema':'ndu.modal4.cpu-encoder-consumer-binding.v1','backend':'desktop-cpu-f32',
 'reader_source_root':str(source),'source_manifest_sha256':spec['source_manifest_sha256'],
 'normal':normal,'job_id':'1a2b8b0b459-49c7-7e5',
 'profile_receipt':byname['CPU_PROFILE_RECEIPT.json'],
 'controls_archive':byname['CPU_CONTROLS.original.zip'],
 'scientific_archive':byname['CPU_ENCODER.original.zip']}
binding_pin=write(OUT/'CPU_ACTUAL_BINDING.json',canonical(binding))
sys.path.insert(0,str(source))
from admit_encoder import admit_encoder
admitted=admit_encoder(binding,OUT/'independent_readback')
assert admitted['passed'] is True and admitted['new_scientific_calls']==0
assert admitted['runtime_recovery']['fixed_scientific_method_and_cardinality_unchanged'] is True
qual=json.loads(raw(ROOT/'public_window_qualification_v1/RESULT.json',16384,
 {'bytes':5097,'sha256':'6b6a783b6577d72208dbf4b3406286d634e4a5256b8baa25c5306c04822f8c40'}))
window=json.loads(raw(qual['window_admission']['path'],2<<20,qual['window_admission']))
public_pin=window['public_manifest']
public=json.loads(raw(public_pin['path'],1<<20,public_pin))
assert len(public['rows'])==len(admitted['rows'])==7
assert admitted['preparation_plan_identity']==qual['preparation_plan']['identity']
assert admitted['model_freeze_identity']==public['model_freeze_identity']
staged=ROOT/'public_transport_v1/collect'
rows=[];copied=[]
identity=('episode_id','participant_id','source_asset_identity','window_identity','public_producer_identity')
for i,(original,encoded) in enumerate(zip(public['rows'],admitted['rows'])):
 assert all(original[k]==encoded[k] for k in identity)
 row={k:original[k] for k in identity};row['private_descriptor_commitment']=original['private_descriptor_commitment']
 row['observed']=[];row['embeddings']=[]
 for mode,name in enumerate(('text','image','audio','video')):
  obs=original['observed'][mode]
  body=raw(staged/('public/observed/%02d_%d.raw'%(i,mode)),65536,obs)
  dest=write(OUT/('public/observed/%02d_%d.raw'%(i,mode)),body)
  row['observed'].append(dest);copied.append({'kind':'observed','source':obs,'destination':dest})
  emb=encoded['embeddings'][name]
  assert emb['mode']==mode and emb['input_sha256']==obs['sha256']
  f32=raw(emb['file']['path'],6144,emb['file'])
  assert len(f32)==6144 and pin(f32[:3072])['sha256']==emb['raw_f32_sha256'] and pin(f32[3072:])['sha256']==emb['unit_f32_sha256']
  dest=write(OUT/('public/embeddings/%02d_%s.f32'%(i,name)),f32)
  row['embeddings'].append({k:emb[k] for k in ('mode','input_sha256','raw_f32_sha256','unit_f32_sha256')}|{'file':dest})
  copied.append({'kind':'embedding','source':emb['file'],'destination':dest})
 rows.append(row)
transfer_pin=write(OUT/'PUBLIC_TRANSFER_RECEIPT.json',canonical({
 'schema':'ndu.modal4.n7.public-staging.v2','model_freeze_identity':public['model_freeze_identity'],
 'accepted_rows':rows,'original_window_manifest':public_pin,'accepted_distinct_files':56,'private_body_files':0,
 'actual_cpu_archive_transfer':spec['transfer_result'],'complete_independent_CPU_readback':admitted['readback'],
 'copies':copied,'source_bytes_original_not_regenerated':True,'new_model_or_codec_calls':0}))
upstream={'preparation_plan':qual['preparation_plan'],'plan_pins':qual['plan_pins'],
 'window_collect':json.loads(raw(qual['window_collect_binding']['path'],1<<20,qual['window_collect_binding'])),
 'selection_normal_originals':qual['selection_normal_originals'],'selection_publication':qual['selection_publication'],
 'cpu_actual':binding,'staged_rows':rows,'public_transfer_receipt':transfer_pin}
upstream_pin=write(OUT/'UPSTREAM_BINDING.json',canonical(upstream))
admission_pin={'path':str(OUT/'independent_readback/ADMISSION.json'),
               **pin(raw(OUT/'independent_readback/ADMISSION.json',4<<20))}
result={'schema':'ndu.n7.cpu28-public-qualification.v1','passed':True,'CPU_binding':binding_pin,
 'CPU_full_independent_admission':admission_pin,'upstream':upstream_pin,'staged_files':56,
 'new_encoder_model_codec_generation_scoring_calls':0,'target_payloads_transferred_or_read':0,
 'complete_source_manifest_sha256':spec['source_manifest_sha256']}
resultpin=write(OUT/'RESULT.json',canonical(result))
print(json.dumps({'passed':True,'result':resultpin,'CPU_binding':binding_pin,'upstream':upstream_pin,
                  'staged_files':56,'new_scientific_calls':0},sort_keys=True,separators=(',',':')))
