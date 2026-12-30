"""Read-only source and train-only metadata audit. No Torch, model, native or payload decode."""
import hashlib,json,struct,sys,zipfile
from pathlib import Path
config=json.loads(sys.stdin.read())
root=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
destination=Path(config['destination'])
def identity(path,limit=5000000):
 p=Path(path)
 if p.is_symlink() or not p.is_file() or p.stat().st_size>limit:
  raise ValueError('bounded regular source required: '+str(p))
 raw=p.read_bytes()
 return dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
source_records=[]
for row in config['sources']:
 actual=identity(row['path'])
 if actual!=row:raise ValueError('frozen source mismatch '+row['path'])
 source_records.append(actual)
specifications={
 'image':('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/fashion-20261229-v1/fashion_subset.zip',1148663,'db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84'),
 'speech':('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/fsdd-20261229-v3/prepared_subset_v1/fsdd_subset.zip',1944999,'a3b4cd020fba3a776e2a5ade622128e0dfabc9312881ffc92e2892cb4418cbf9')}
datasets={}
for kind,(path,size,digest) in specifications.items():
 container_identity=None
 if kind=='image':
  import io
  container=root/'execution/image_state_actual_rog_v1/image_state_private_results.zip'
  container_identity=identity(container)
  if (container_identity['bytes'],container_identity['sha256'])!=(4935850,'4013e3658c21cf8fe0aaffcfa248cee5e13375852ad555eaff37f3e803cf3e0b'):
   raise ValueError('original image package identity')
  with zipfile.ZipFile(container) as parent:
   if parent.getinfo('data/fashion_subset.zip').file_size!=size:raise ValueError('nested image archive size')
   archive_bytes=parent.read('data/fashion_subset.zip')
  if len(archive_bytes)!=size or hashlib.sha256(archive_bytes).hexdigest()!=digest:raise ValueError('nested image subset identity')
  actual=dict(container_path=str(container),member='data/fashion_subset.zip',bytes=size,sha256=digest)
  archive_location=io.BytesIO(archive_bytes)
 else:
  actual=identity(path)
  if actual!={'path':path,'bytes':size,'sha256':digest}:raise ValueError(kind+' original subset mismatch')
  archive_location=path
 with zipfile.ZipFile(archive_location) as archive:
  infos=archive.infolist()
  if len(infos)!=len({i.filename for i in infos}) or any(i.filename.startswith('/') or '..' in Path(i.filename).parts for i in infos):
   raise ValueError('archive member inventory')
  if archive.getinfo('manifest.json').file_size>300000:raise ValueError('manifest cap')
  manifest_raw=archive.read('manifest.json')
  manifest=json.loads(manifest_raw)
  metadata_members_read=['manifest.json']
  splits={}
  for split,row in manifest['splits'].items():
   for name,declared in row['files'].items():
    if archive.getinfo(name).file_size!=declared['bytes']:raise ValueError('member declared size mismatch')
   splits[split]={k:row[k] for k in ('count','speakers','official_split','valid_samples','clipped_utterances','discarded_tail_samples') if k in row}
  if kind=='image':
   chosen=[0,1,2,3]
   index_raw=archive.read('train.indices.u32le')
   metadata_members_read.append('train.indices.u32le')
   row=manifest['splits']['train']['files']['train.indices.u32le']
   if row!=dict(bytes=len(index_raw),sha256=hashlib.sha256(index_raw).hexdigest()):raise ValueError('train index identity')
   indices=struct.unpack('<'+'I'*2048,index_raw)
   selected=[dict(training_row=i,official_train_index=indices[i]) for i in chosen]
   choice='first four fixed training rows, before any new pixel/gradient evaluation'
   license_name=manifest['license']
  else:
   chosen=[0,64,128,192]
   rows=manifest['splits']['train']['records']
   if len(rows)!=256 or [rows[i]['speaker'] for i in chosen]!=['george','jackson','lucas','nicolas']:
    raise ValueError('speaker-first fixed rows mismatch')
   selected=[dict(training_row=i,**rows[i]) for i in chosen]
   choice='first fixed training row of each of four frozen training speakers; no waveform-dependent choice'
   license_name=manifest['source_license']
  datasets[kind]=dict(archive=actual,container_identity=container_identity,original_standalone_entry_exists=Path(path).exists(),manifest_identity=dict(bytes=len(manifest_raw),sha256=hashlib.sha256(manifest_raw).hexdigest()),
   schema=manifest['schema'],publisher_repository=manifest['publisher_repository'],publisher_commit=manifest['publisher_commit'],
   license=license_name,normalization=manifest['normalization'],splits=splits,selected_training_rows=selected,selection_rule=choice,
   metadata_members_read=metadata_members_read,uncompressed_pixel_or_pcm_members_read=False,
   central_directory=[dict(name=i.filename,bytes=i.file_size,compressed_bytes=i.compress_size,crc32=f'{i.CRC:08x}') for i in infos],
   original_archive_previously_qualified=True,old_test_is_not_new_confirmatory_data=True)
quality={}
for stage in ('image_state_actual_rog_v1','speech_state_actual_rog_v2'):
 p=root/'execution'/stage/'public_review'/'results'/'AGGREGATE.json'
 data=json.loads(p.read_bytes())
 quality[stage]=dict(aggregate_identity=identity(p),completed=data['completed'],limitations=data['limitations'],
  runs=[dict(kind=v['kind'],selected_step=v['selected_step'],checkpoint=v['checkpoint'],config=v['config'],parameters=v['parameters'],
             normal_test={k:x for k,x in v['test']['normal'].items() if k!='per_class' and k!='per_digit'},
             train_and_validation_seconds=v['train_and_validation_seconds']) for v in data['runs']],
  original_baselines=data.get('baselines',data.get('training_mean_image_baseline')))
run=root/'execution/four_modal_ndu_tail_calls4_actual_rog_v1/public_review/RUN_RECEIPT.json'
run_data=json.loads(run.read_bytes())
report=dict(schema='hepta.content-ndu-source-and-train-metadata-audit.v1.1',status='SOURCE_AND_METADATA_ONLY',
 sources=source_records,datasets=datasets,existing_quality=quality,qualified_forward_input_identities=run_data['input_before'],
 qualified_forward_receipt_identity=identity(run),model_invocations=0,native_invocations=0,training_updates=0,
 torch_imported=False,checkpoint_deserialized=False,raw_pixels_or_pcm_decoded=False,
 validation_or_test_content_decoded=False,full_archive_bytes_read_only_for_sha256=True)
destination.mkdir(parents=True,exist_ok=True)
target=destination/'DATA_AND_SOURCE_METADATA_V1_1.json'
payload=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
with target.open('xb') as stream:stream.write(payload)
print(json.dumps(dict(report_identity=identity(target),datasets=datasets,quality=quality,forward_input_keys=list(run_data['input_before']) if isinstance(run_data['input_before'],dict) else run_data['input_before']),sort_keys=True,allow_nan=False))
