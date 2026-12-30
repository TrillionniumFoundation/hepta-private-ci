import gzip,hashlib,io,json,tarfile
from pathlib import Path,PurePosixPath
r=Path('/tmp/ndu_r349_corner_actual_282018_v1')
data=b''.join((r/'chunks'/(str(i).zfill(2)+'.part')).read_bytes() for i in range(25))
def pin(d): return {'bytes':len(d),'sha256':hashlib.sha256(d).hexdigest()}
assert pin(data)=={'bytes':1620539,'sha256':'c311f60a39892a54200b77b58801b170ba369fe3755347d2689fa81da6007263'}
with (r/'R349_CORNERS_EVIDENCE.original.tar.gz').open('xb') as f:f.write(data)
with gzip.GzipFile(fileobj=io.BytesIO(data)) as z: raw=z.read(32*1024*1024+1)
assert len(raw)<=32*1024*1024
members={};end=0
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as t:
 for e in t:
  n=e.name;p=PurePosixPath(n)
  assert e.isfile() and not e.issparse() and not e.pax_headers and not p.is_absolute() and all(x not in ('','.','..') for x in n.split('/')) and n not in members
  assert e.size<=4*1024*1024
  with t.extractfile(e) as f:d=f.read(e.size+1)
  assert len(d)==e.size
  members[n]=d;end=max(end,e.offset_data+((e.size+511)//512)*512)
assert len(members)==70 and not any(raw[end:])
index=json.loads(members['ARCHIVE_INDEX.json']);assert index['excludes_itself']
assert {x['name'] for x in index['files']}==set(members)-{'ARCHIVE_INDEX.json'}
for row in index['files']: assert pin(members[row['name']])=={k:row[k] for k in ('bytes','sha256')}
assert pin(members['CAPSULE.original.tar.gz'])=={'bytes':521878,'sha256':'4a0c109ab2debdb4da80e4213c965bd372886d60f43154b90327ff3688a3dbc5'}
for n,d in members.items():
 p=r/'members'/n;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(d)
a=json.loads(members['ADAPTER_STATUS.json']);summary=json.loads(members['child.stdout.original.txt']);result=json.loads(members['output/RESULT.json'])
assert a['complete'] and a['science_complete'] and not a['errors'] and a['scientific_entries']==1 and a['science_child_returncode']==0
assert summary['complete'] and summary['science_complete'] and result['complete'] and result['science_complete']
assert not members['child.stderr.original.txt'] and len(a['source_before'])==25 and len(a['source_after'])==26
before=a['source_before']+[a['private_input_before']];after={x['path']:x for x in a['source_after']}
assert all(after[x['path']]==x for x in before)
assert pin(members['output/RESULT.json'])=={k:summary['RESULT'][k] for k in ('bytes','sha256')}
assert len(summary['output_after_RESULT']['files'])==65
for row in summary['output_after_RESULT']['files']:
 assert row['complete'] and pin(members['output/'+row['name']])=={k:row[k] for k in ('bytes','sha256')}
for row in result['kernel']['attempts']: assert row['core_entered'] and row['core_returned']
assert len(result['kernel']['attempts'])==88 and summary['kernel_initialization_attempts']==summary['kernel_initialization_returns']==1
started=json.loads(members['output/RUN_STARTED.json']);assert started['runtime']['isolated'] and started['runtime']['dont_write_bytecode']
rows=[json.loads(members['output/ROOT_'+str(seed)+'_'+str(n)+'_0.json']) for seed in (39001,39002) for n in (64,4096)]
report={'schema':'hepta.r349.corner.root-archive-admission.v1','complete':True,'archive':pin(data),'members':len(members),'member_bytes':sum(map(len,members.values())),'expanded_bytes':len(raw),'runtime':started['runtime'],'calls':summary['kernel_calls'],'work':summary['work'],'science_elapsed_seconds':summary['elapsed_seconds'],'adapter_elapsed_seconds':a['elapsed_seconds_before_archive'],'all_25_source_input_after':True,'root0':[{'seed':x['seed'],'n':x['n'],'status':x['status'],'robust_infimum_interval':x['robust_infimum_interval'],'full_support_negative_corners':sum(y['strict_positive_probability_extension'] for y in x['corners'])} for x in rows],'new_scientific_entries':0,'saved_integer_law_peer_pending':True}
with (r/'ROOT_ARCHIVE_ADMISSION.json').open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(report,sort_keys=True))
