from pathlib import Path
import hashlib,json,zipfile
R=Path('/home/agent/wsp601614-q147-multirow-ipm-farkas-execution-20261221-v1')
S=R/'work/scientific';C=Path('/home/agent/wsp601614-q147-multirow-ipm-closeout-20261221-v1')
def pin(d):return {'bytes':len(d),'sha256':hashlib.sha256(d).hexdigest()}
process=json.loads((R/'PROCESS_RECEIPT.json').read_bytes())
assert pin((R/'OUTPUTS.zip').read_bytes())==process['output_archive']
with zipfile.ZipFile(R/'OUTPUTS.zip') as z:
 assert z.read('OUTPUT_MANIFEST.json')==(R/'OUTPUT_MANIFEST.json').read_bytes()
 items=json.loads(z.read('OUTPUT_MANIFEST.json'))['files']
 assert len(z.namelist())==len(set(z.namelist()))==len(items)+1
 assert set(z.namelist())=={x['name'] for x in items}|{'OUTPUT_MANIFEST.json'}
 for x in items:
  d=z.read(x['name'])
  assert pin(d)=={k:x[k] for k in ('bytes','sha256')} and d==(R/x['name']).read_bytes()
assert {str(p.relative_to(R/'work')) for p in (R/'work').rglob('*') if p.is_file()}=={x['relative_path'] for x in process['retained_outputs']}
for x in process['retained_outputs']:
 assert pin((R/'work'/x['relative_path']).read_bytes())=={k:x[k] for k in ('bytes','sha256')}
res=json.loads((S/'RESULT.json').read_bytes());entry=json.loads((S/'ENTRY_RESULT.json').read_bytes())
index=json.loads((S/'OUTPUT_INDEX.json').read_bytes())
assert pin((S/'RESULT.json').read_bytes())=={k:entry['result'][k] for k in ('bytes','sha256')}
assert pin((S/'OUTPUT_INDEX.json').read_bytes())=={k:res['output_index'][k] for k in ('bytes','sha256')}
for x in index['files']:
 assert x['complete'] and x['fsync_completed']
 assert pin((S/x['name']).read_bytes())=={k:x[k] for k in ('bytes','sha256')}
actual={x['relative_path'][11:] for x in process['retained_outputs'] if x['relative_path'].startswith('scientific/')}
assert actual=={x['name'] for x in index['files']}|{'RESULT.json','ENTRY_RESULT.json','OUTPUT_INDEX.json'}
r={'archive':pin((R/'OUTPUTS.zip').read_bytes()),'process':pin((R/'PROCESS_RECEIPT.json').read_bytes()),
 'archive_members':len(items)+1,'original_work_files':len(process['retained_outputs']),
 'scientific_files':len(index['files'])+3,'all_actual_members_and_bytes_verified':True,
 'collection_complete':process['collection_complete'],'scientific_completed':res['scientific_completed'],
 'ending_errors':res['errors'],'ending_denied_events':res['denied_events'],
 'body_stage_flags_preserved':True,'target_import_or_numerical_reexecution':0}
p=C/'COMPLETE_BYTE_REVIEW.json'
with p.open('x') as f:f.write(json.dumps(r,sort_keys=True,indent=2)+'\n')
print(json.dumps({'path':str(p),**pin(p.read_bytes()),'members':len(items)+1,'workfiles':len(process['retained_outputs'])}))

