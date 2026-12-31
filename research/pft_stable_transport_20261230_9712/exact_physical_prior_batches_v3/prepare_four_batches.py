"""Freeze version-only delta. Reads bytes/contracts; executes no scientific function."""
import copy,hashlib,io,json,re,stat,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OLD=ROOT/'original_v2'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def write_new(path,b):
 path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with path.open('xb') as f:f.write(b)
 path.chmod(0o600)
 assert path.read_bytes()==b
def main():
 old_bytes=(OLD/'frozen-sources.zip').read_bytes()
 assert pin(old_bytes)=={'bytes':76411,'sha256':'49ece419743a1d961e902d94a8faa3bd752c049a70f37b19410e26177a604417'}
 with zipfile.ZipFile(io.BytesIO(old_bytes)) as z:
  original=json.loads(z.read('SOURCE_ARCHIVE_MANIFEST.json'))
  assert set(z.namelist())==set(original['files'])|{'SOURCE_ARCHIVE_MANIFEST.json'}
  sources={n:z.read(n) for n in original['files']}
  for n,b in sources.items():assert pin(b)==original['files'][n]
 before=dict(sources)
 sources['run_real_prior_batch.py']=(ROOT/'run_real_prior_batch.py').read_bytes()
 assert pin(sources['run_real_prior_batch.py'])=={'bytes':15181,'sha256':'6967edf9c87a5dfe3162f7a63b87966e988d559a65b97699f4001c63d236eafd'}
 assert [n for n in sources if sources[n]!=before[n]]==['run_real_prior_batch.py'] and len(sources)==23
 manifest={'schema':original['schema'],'files':{n:pin(b) for n,b in sorted(sources.items())},'total_bytes':sum(map(len,sources.values()))}
 contents={**sources,'SOURCE_ARCHIVE_MANIFEST.json':canonical(manifest)}
 stream=io.BytesIO()
 with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for n,b in sorted(contents.items()):
   zi=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));zi.create_system=3;zi.external_attr=(stat.S_IFREG|0o600)<<16;zi.compress_type=zipfile.ZIP_DEFLATED
   z.writestr(zi,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
 archive=stream.getvalue()
 with zipfile.ZipFile(io.BytesIO(archive)) as z:
  for n,b in contents.items():assert z.read(n)==b
 write_new(ROOT/'frozen-sources.zip',archive);write_new(ROOT/'SOURCE_MANIFEST.json',canonical(manifest))
 runtime=json.loads((ROOT/'EXPECTED_RUNTIME.private.json').read_bytes())
 assert pin(canonical(runtime))=={'bytes':27577,'sha256':'e2332e3eff7825cde8c6077af6b61735b6fc25db325d92a4fd5a010be30ee7e9'}
 template=(OLD/'cloud_source.template.py').read_text()
 old_id="SOURCE_ARCHIVE_ID={'bytes':76411,'sha256':'49ece419743a1d961e902d94a8faa3bd752c049a70f37b19410e26177a604417'}"
 assert template.count(old_id)==1
 template=template.replace(old_id,'SOURCE_ARCHIVE_ID='+repr(pin(archive)))
 write_new(ROOT/'cloud_source.template.py',template.encode())
 evidence={n:pin((ROOT/'observed_metadata'/n).read_bytes()) for n in
   ('RUNTIME_METADATA.json','hepta-process-resources.json','hepta-input-attestation.json')}
 records=[]
 for parent in ('configured_parent','latest_retained'):
  for index in (0,1):
   old_path=OLD/'protocols'/(parent+'.batch'+str(index)+'.owner-prepared.private.json')
   old_protocol_raw=old_path.read_bytes();p=json.loads(old_protocol_raw);old=copy.deepcopy(p)
   p['schema']='pft.real-physical-prior-normal-owner-contract.v2'
   p['state']='FROZEN_OWNER_RECEIPTS_REQUIRED'
   p['expected_runtime']=runtime
   p['runtime_binding_status']='FULL_METADATA_EXPECTATION_FROZEN_DYNAMIC_OWNER_RECEIPTS_REQUIRED'
   p['runtime_expectation_provenance']={'schema':'pft.runtime-expectation-provenance.v3','observed_metadata_request':'pft-colab-runtime-metadata-v2-debb7f791085-20261231',
     'files':evidence,'metadata_observation_is_not_current_allocation_admission':True,
     'actual_import_versions_checked_by_science_worker':True}
   p['sources']=manifest['files'];p['source_archive']['identity']=pin(archive);p['source_archive']['manifest']=manifest
   assert all(p[k]==old[k] for k in ('input','implementation','static_work','batch_limits','worker_limits',
     'requested_resource_profile','request_identity','owner_expectations','profile_limits'))
   request=p['request_identity'];scope='/home/qian-qi/.local/state/hepta-scoped-deployments/'+request
   dest=ROOT/'batches'/(parent+'.batch'+str(index))
   raw=canonical(p);assert len(raw)<=131072
   write_new(dest/'private_inputs/batch-protocol.json',raw)
   write_new(dest/'private_inputs/frozen-sources.zip',archive)
   inventory=[{'name':'frozen-sources.zip',**pin(archive)},
     {'name':'original-basis.npz',**p['input']['basis']['identity']}]
   for kind,leaf in (('global_contract','global-contract.json'),('batch_contract','batch-contract.json')):
    item=p['input'][kind];b=(OLD/item['path']).read_bytes();assert pin(b)==item['identity']
    write_new(dest/'private_inputs'/leaf,b);inventory.append({'name':leaf,**pin(b)})
   inventory.append({'name':'batch-protocol.json',**pin(raw)})
   flat=[{'name':r['name'],'path':scope+'/private_inputs/'+r['name'],'bytes':r['bytes'],'sha256':r['sha256']} for r in sorted(inventory,key=lambda z:z['name'])]
   assert len(flat)==5 and all(0<r['bytes']<=4<<20 for r in flat) and sum(r['bytes'] for r in flat)<=8<<20
   private_manifest={'schema':'hepta-private-input-manifest-v1','owning_task':request,'is_private':True,
     'license_name':'Task-Owned','total_bytes':sum(r['bytes'] for r in flat),'files':flat}
   mb=canonical(private_manifest);assert len(mb)<=131072
   write_new(dest/'private-input-manifest.json',mb)
   entry=template.replace('FROZEN_PROTOCOL_SHA256=None',"FROZEN_PROTOCOL_SHA256="+repr(pin(raw)['sha256']))
   entry=entry.replace('EXPECTED_PRIVATE_MANIFEST_SHA256=None',"EXPECTED_PRIVATE_MANIFEST_SHA256="+repr(pin(mb)['sha256']))
   compile(entry,'cloud_source.py','exec');eb=entry.encode();write_new(dest/'cloud_source.py',eb)
   science='prior_science_'+parent+'_'+str(index);attempt=science+'/attempt_'+parent+'_'+str(index)
   artifacts=[science+'/OWNER_RECEIPTS.before.private.json']+[attempt+'/'+n for n in
    ('RESULT.private.json','PRIOR_CACHE.private.bin','EVENTS.private.jsonl','PROCESS_START.private.json','PROCESS_STATUS.private.json','STDOUT.txt','STDERR.txt')]+['hepta-input-attestation.json','hepta-process-resources.json']
   # Exact ZIP_STORED envelope byte count for the five known names/sizes; no B decode or matrix read.
   total=sum(x['bytes'] for x in flat)+sum(30+len(x['name'].encode())+46+len(x['name'].encode()) for x in flat)+22
   assert total<=9<<20
   records.append({'parent':parent,'batch_index':index,'request_identity':request,'resource_profile':p['requested_resource_profile'],
     'remote_scope':scope,'source':{'path':scope+'/cloud_source.py',**pin(eb)},
     'private_input_manifest':{'path':scope+'/private-input-manifest.json',**pin(mb)},
     'protocol':{'path':scope+'/private_inputs/batch-protocol.json',**pin(raw)},
     'private_input_total_bytes':private_manifest['total_bytes'],'private_input_file_count':5,
     'zip_stored_five_file_envelope_bytes_excluding_normal_attestation':total,
     'private_inputs':flat,'artifacts':artifacts,'static_work':p['static_work'],
     'local_basis_materialization':'OMITTED_USE_ORIGINAL_BOUND_NPZ_BYTES',
     'old_preparation_protocol':pin(old_protocol_raw)})
 handoff={'schema':'pft.four-prior-runtime-multiset-freeze.v3','state':'FROZEN_AWAITING_NORMAL_ADMISSION',
   'source_archive':pin(archive),'source_manifest':pin(canonical(manifest)),
   'changed_science_sources':['run_real_prior_batch.py'],'unchanged_science_source_count':22,
   'runtime_expectation':pin(canonical(runtime)),'original_owner_protocol_sha256':'1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9',
   'normal_requests_created':0,'science_batches_started':0,'four_batches':records,
   'model_forwards':0,'new_SVD_calls':0,'physical_distributed_workers':0,
   'all_four_Gram_multiply_add':336774144,'all_four_original_Work':342551472,
   'qualification_only':{'result':pin((ROOT/'actual_attempt1/RESULT.json').read_bytes()),
      'normal_H_job_id':'1a2ce141359-13a23-5e20','dependency_imports':0}}
 write_new(ROOT/'FOUR_BATCH_HANDOFF.private.json',canonical(handoff))
 print(json.dumps({'source_archive':handoff['source_archive'],'runtime_expectation':handoff['runtime_expectation'],
   'batches':[{k:v for k,v in r.items() if k in ('parent','batch_index','source','protocol','private_input_manifest','private_input_total_bytes')} for r in records],
   'science_batches_started':0},sort_keys=True))
if __name__=='__main__':main()
