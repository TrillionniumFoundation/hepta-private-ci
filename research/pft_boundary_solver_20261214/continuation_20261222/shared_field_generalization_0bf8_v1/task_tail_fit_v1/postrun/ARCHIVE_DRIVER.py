import gzip,hashlib,json,os,pathlib,sys,tarfile,time
payload=json.load(sys.stdin)
root=pathlib.Path(payload['root']); post=root/'postrun'; post.mkdir(exist_ok=True)
started=time.monotonic(); cpu_started=time.process_time()
def identity(path):
 h=hashlib.sha256(); size=0
 with path.open('rb') as stream:
  for block in iter(lambda:stream.read(1048576),b''): h.update(block); size+=len(block)
 return {'bytes':size,'sha256':h.hexdigest()}
def put_exact(path,data):
 if path.exists():
  if path.read_bytes()!=data: raise ValueError('existing file differs: '+str(path))
 else:
  with path.open('xb') as stream: stream.write(data)
for name,text in payload['documents'].items():
 data=text.encode('utf-8')
 obj=hashlib.sha1(('blob '+str(len(data))+'\0').encode()+data).hexdigest()
 if obj!=payload['document_blobs'][name]: raise ValueError('document git identity mismatch: '+name)
 put_exact(post/name,data)
put_exact(post/'ARCHIVE_DRIVER.py',payload['driver_source'].encode('utf-8'))
for name,spec in payload['source_files'].items():
 actual=identity(root/'source'/name)
 if actual['bytes']!=spec['bytes'] or actual['sha256']!=spec['sha256']: raise ValueError('source changed: '+name)
manifest=root/'run_v1'/'FINAL_MANIFEST.json'
if identity(manifest)['sha256']!=payload['original_manifest_sha256']: raise ValueError('original manifest changed')
mf=json.loads(manifest.read_text())
for name,spec in mf['files'].items():
 if identity(root/'run_v1'/name)!=spec: raise ValueError('original run artifact changed: '+name)
inventory={}
for folder in ['source','run_v1','postrun']:
 for path in sorted((root/folder).rglob('*')):
  if path.is_symlink(): raise ValueError('symlink in archive inputs')
  if path.is_file():
   rel=path.relative_to(root).as_posix()
   if rel in ['postrun/ARCHIVE_INVENTORY.json','postrun/ARCHIVE_RECEIPT.json']: continue
   inventory[rel]=identity(path)
put_exact(post/'ARCHIVE_INVENTORY.json',(json.dumps({'schema':'tail-stage-a-archive-inventory-v1','files':inventory},sort_keys=True,indent=2)+'\n').encode())
inventory['postrun/ARCHIVE_INVENTORY.json']=identity(post/'ARCHIVE_INVENTORY.json')
archive=root/'task_tail_fit_stage_a_v1.tar.gz'
with archive.open('xb') as raw:
 with gzip.GzipFile(filename='',mode='wb',compresslevel=1,fileobj=raw,mtime=0) as compressed:
  with tarfile.open(mode='w|',fileobj=compressed,format=tarfile.PAX_FORMAT) as tf:
   for rel in sorted(inventory):
    path=root/rel
    info=tf.gettarinfo(str(path),arcname=rel)
    info.uid=info.gid=0; info.uname=info.gname=''; info.mtime=0; info.pax_headers={}
    with path.open('rb') as source: tf.addfile(info,source)
seen={}
with tarfile.open(archive,'r:gz') as tf:
 for member in tf:
  if not member.isfile() or member.name in seen or member.name not in inventory: raise ValueError('unexpected archive member')
  stream=tf.extractfile(member); h=hashlib.sha256(); size=0
  for block in iter(lambda:stream.read(1048576),b''): h.update(block);size+=len(block)
  seen[member.name]={'bytes':size,'sha256':h.hexdigest()}
if seen!=inventory: raise ValueError('archive verification mismatch')
receipt={'schema':'tail-stage-a-complete-archive-v1','path':str(archive),**identity(archive),
 'members':len(inventory),'uncompressed_member_bytes':sum(x['bytes'] for x in inventory.values()),
 'all_archive_members_sha256_verified':True,'original_run_artifacts_verified':len(mf['files']),
 'frozen_source_commit':payload['source_commit'],'stage_a_result_commit':payload['result_commit'],
 'source_files_verified':len(payload['source_files']),'scientific_evaluations':0,
 'wall_seconds':time.monotonic()-started,'cpu_seconds':time.process_time()-cpu_started,
 'clock':'CLOCK_MONOTONIC and process_time on this ROG bookkeeping process',
 'archive_receipt_is_external_to_avoid_self_reference':True,
 'resource_request':{'cpu_quota_percent':100,'memory_max_bytes':134217728,'nice':19},
 'postrun_documents':{name:identity(post/name) for name in payload['documents']}}
put_exact(post/'ARCHIVE_RECEIPT.json',(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(receipt,sort_keys=True),flush=True)
