from pathlib import Path
from contextlib import closing
from collections import Counter
import csv,hashlib,io,json,os,shutil,sqlite3,stat,sys,tarfile,time
context=json.load(sys.stdin)
root=Path('/home/qian-qi/hepta-cell-8250-pair-source-v1')
run=Path('/tmp/hepta-pair-8250-owner-v1')
work=Path('/tmp/hepta-pair-8250-archive-v1')
work.mkdir(exist_ok=False)
bundle=work/'bundle';bundle.mkdir()
exports=work/'publication';exports.mkdir()
sha=lambda b:hashlib.sha256(b).hexdigest()
read=lambda p:json.loads(p.read_bytes())
def write(p,v):
 with p.open('x',encoding='utf8') as f:json.dump(v,f,sort_keys=True,indent=2,ensure_ascii=False);f.write('\n')
def copy(source,destination,expected=None):
 assert source.is_file() and not source.is_symlink(),str(source)
 raw=source.read_bytes()
 if expected is not None:assert {'bytes':len(raw),'sha256':sha(raw)}==expected,str(source)
 destination.parent.mkdir(parents=True,exist_ok=True)
 with destination.open('xb') as f:f.write(raw)
 shutil.copystat(source,destination)
 assert destination.read_bytes()==raw and source.read_bytes()==raw
 return {'bytes':len(raw),'sha256':sha(raw)}
assert context['terminal_status']['state']=='succeeded' and context['terminal_status']['exit_code']==0
results=read(run/'RUN_RESULT.json');check=read(run/'INDEPENDENT_CHECK.json')
assert results['status']=='PASS' and check['status']=='PASS_READ_ONLY'
assert [(v['phase'],v['exit_code']) for v in results['phases']]==[('live',0),('cold',0),('pending-kill',79),('pending-cold',0)]
assert check['scientific_macro_events']==4096 and check['scientific_native_calls']==2291
assert check['committed_macros']==4106 and check['committed_native_calls']==2313 and check['pending_native_calls']==4
live=read(run/'evidence/live.json');cold=read(run/'evidence/cold.json')
pending=read(run/'evidence/pending-cold.json');killed=read(run/'evidence/PENDING_NATIVE_RETURN.json')
assert len({live['pid'],cold['pid'],pending['pid'],killed['pid']})==4
assert [live['native_calls'],cold['native_calls'],killed['native_calls'],pending['native_calls']]==[2309,4,4,0]
database=run/'evidence/owner.sqlite'
saved=run/'evidence/owner.after_pending-cold.sqlite'
assert database.read_bytes()==saved.read_bytes() and sha(saved.read_bytes())==check['sqlite_sha256']
with closing(sqlite3.connect(database.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
 assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 receipts=[json.loads(r[0]) for r in db.execute("SELECT receipt FROM intents WHERE status='committed'")]
 committed_native=sum(r['output'].get('costs',{}).get('native_calls',r['output'].get('native_calls',0)) for r in receipts)
 work_units=sum(r['work_units'] for r in receipts)
 accepted=sum(r['output']['accepted'] for r in receipts)
 pending_rows=[{'partition':r[0],'request_id':r[1],'reserved':r[2],'receipt':r[3]} for r in db.execute("SELECT partition,request,reserved,receipt FROM intents WHERE status='pending'")]
 assert len(receipts)==4106 and accepted==4102 and committed_native==2313 and work_units==8732
 assert len(pending_rows)==1 and pending_rows[0]['reserved']==16 and pending_rows[0]['receipt'] is None
 row=db.execute('SELECT state,generation,sequence,remaining FROM cells WHERE partition=?',(pending_rows[0]['partition'],)).fetchone()
 retained=json.loads(row[0])
 assert retained==read(run/'evidence/PENDING_INPUT.json')['checkpoint']['state']
 statuses=dict(db.execute('SELECT status,count(*) FROM intents GROUP BY status'))
 summary={'status':'PASS_INDEPENDENT_READ_ONLY','sqlite_sha256':sha(database.read_bytes()),'primary_equals_closed_snapshot':True,'status_counts':statuses,
          'accepted_macros':accepted,'preflight_refusals':len(receipts)-accepted,'committed_native_calls':committed_native,'committed_work_units':work_units,
          'pending_rows':pending_rows,'pending_owner_epoch':row[1],'pending_owner_sequence':row[2],'pending_remaining_work_units':row[3],
          'pending_retained_pair_state':retained,'cells':db.execute('SELECT count(*) FROM cells').fetchone()[0],
          'epochs':db.execute('SELECT count(*) FROM history').fetchone()[0],'checkpoints':db.execute('SELECT count(*) FROM checkpoints').fetchone()[0],
          'remaining_work_units_sum':db.execute('SELECT sum(remaining) FROM cells').fetchone()[0],
          'non_mem_invocations':db.execute("SELECT count(*) FROM intents i JOIN population_partitions p ON p.partition=i.partition WHERE p.cell_id!='mem'").fetchone()[0],
          'scope':'raw SQL on closed immutable-mode original DB; no CellOwner construction, native call or state mutation'}
hist=Counter();metrics={};sums=Counter();rows=0
for path in sorted((run/'evidence/records').glob('*.jsonl')):
 for line in path.read_text().splitlines():
  item=json.loads(line);out=item['receipt']['output'];cost=out['costs'];calls=item['native_calls']
  assert calls==cost['native_calls'] and item['receipt']['status']=='committed' and out['accepted']
  rows+=1;hist[calls]+=1
  measured={'input_json_bytes':cost['input_json_bytes'],'state_json_bytes':cost['state_json_bytes'],
            'output_json_bytes':item['output_json_bytes'],'receipt_json_bytes':item['receipt_json_bytes'],
            'planned_command_bytes':cost['planned_command_bytes'],'max_active_native_abi_bytes':cost['max_active_native_abi_bytes'],
            'max_active_ctypes_buffer_bytes':cost['max_active_ctypes_buffer_bytes']}
  for key,value in measured.items():
   if key not in metrics:metrics[key]={'min':value,'max':value,'sum':0}
   metrics[key]['min']=min(metrics[key]['min'],value);metrics[key]['max']=max(metrics[key]['max'],value);metrics[key]['sum']+=value
  for key in ('owner_roundtrip_ns','owner_framework_ns','inspection_ns','output_json_bytes','receipt_json_bytes'):sums[key]+=item[key]
  sums['component_invocation_ns']+=item['receipt']['elapsed_ns'];sums['native_ns']+=cost['native_ns'];sums['work_units']+=item['receipt']['work_units']
assert rows==4096 and sum(k*v for k,v in hist.items())==2291 and dict(sums)==live['science_costs']
counts=Counter()
for trial in live['trials']:counts.update(trial['counts'])
cost={'status':'READ_ONLY_REDUCTION_OF_RETAINED_MEASUREMENTS','scientific_macro_events':rows,'scientific_native_calls':2291,
      'native_calls_per_macro_histogram':dict(sorted(hist.items())),'scientific_totals':dict(sums),'serialized_and_buffer_ranges':metrics,'scientific_operation_counts':dict(counts),
      'per_phase':[{'phase':v['phase'],'exit_code':v['exit_code'],'wall_ns':v['wall_ns']} for v in results['phases']],
      'outer_runner_wall_ns':results['wall_ns'],'phase_reports':[{'phase':v['phase'],'pid':v['pid'],'native_calls':v['native_calls'],'wall_ns':v['wall_ns'],'process_cpu_ns':v['process_cpu_ns'],'process_peak_rss_bytes':v['process_peak_rss_bytes']} for v in (live,cold,pending)],
      'pending_kill':{'pid':killed['pid'],'native_calls':4,'native_ns':'not recorded; not reconstructed'},
      'scope':'scientific instrumentation and owner overhead; not equal-compute comparison or component-only RSS; inspection/evidence work separate from native work'}
for p in sorted(run.rglob('*')):
 if p.is_symlink():raise AssertionError('symlink in original run')
 if p.is_file():copy(p,bundle/'run'/p.relative_to(run))
transport=read(root/'SOURCE_TRANSPORT_VALIDATION.json')
assert transport['status']=='PASS_ORIGINAL_SNAPSHOT' and len(transport['files'])==124
for name,record in transport['files'].items():copy(root/'workspace'/name,bundle/'source'/name,record)
pin=read(run/'evidence/FAIR_INPUT_PIN.json')
source=Path('/home/qian-qi/hepta-cell-8250-fair-budget-20261221-v2/run/evidence_v1')
for name,record in pin['files'].items():copy(source/name,bundle/'fair_inputs'/name,record)
library=Path('/home/qian-qi/hepta-cell-8250-mem-v2/build/libcell_persistent_register_q24.so')
assert sha(library.read_bytes())=='22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8'
copy(library,bundle/'native'/library.name)
provenance=bundle/'provenance';provenance.mkdir()
write(provenance/'OUTER_EXECUTION.json',context['outer_execution'])
write(provenance/'TERMINAL_STATUS.json',context['terminal_status'])
write(provenance/'SOURCE_PUBLICATION.json',{'root_reported_commit':'12d54f7920e56e69c49236015ca9cca09b806958','source_freeze_sha256':check['source_freeze_sha256'],'scope':'root publication instruction; source byte identity independently checked'})
write(provenance/'INDEPENDENT_SQLITE_SUMMARY.json',summary)
write(provenance/'COST_SUMMARY.json',cost)
(provenance/'ARCHIVE_BUILDER.py').write_text(context['builder_source'])
for name in ('FAIR_INPUT_PIN.json','DEPENDENCY_PREFLIGHT.json'):copy(root/'preflight'/name,provenance/name)
copy(root/'SOURCE_TRANSPORT_VALIDATION.json',provenance/'SOURCE_TRANSPORT_VALIDATION.json')
members={str(p.relative_to(bundle)):{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(bundle.rglob('*')) if p.is_file()}
manifest={'schema':'hepta.persistent-pair.evidence-members.v1','files':members,'payload_members':len(members),'total_payload_bytes':sum(v['bytes'] for v in members.values()),'excludes':['BUNDLE_MANIFEST.json'],'scope':'all original run files, 124 source/auxiliary members, 40 raw scientific input files, original HIA library and read-only provenance'}
write(bundle/'BUNDLE_MANIFEST.json',manifest)
archive=work/'PAIR_OWNER_EVIDENCE_V1.tar.xz'
with tarfile.open(archive,'x:xz',preset=6) as tf:
 for p in sorted(bundle.rglob('*')):
  if p.is_file():tf.add(p,arcname=str(p.relative_to(bundle)),recursive=False)
all_members=dict(members)
all_members['BUNDLE_MANIFEST.json']={'bytes':(bundle/'BUNDLE_MANIFEST.json').stat().st_size,'sha256':sha((bundle/'BUNDLE_MANIFEST.json').read_bytes())}
with tarfile.open(archive,'r:xz') as tf:
 items=tf.getmembers();assert len(items)==len(all_members) and len({m.name for m in items})==len(items)
 for m in items:
  assert m.isfile() and m.name in all_members
  raw=tf.extractfile(m).read();assert {'bytes':len(raw),'sha256':sha(raw)}==all_members[m.name],m.name
parts=[];part_bytes=480000
with archive.open('rb') as f:
 i=0
 while True:
  data=f.read(part_bytes)
  if not data:break
  name=f'PAIR_OWNER_EVIDENCE_V1.tar.xz.part{i:03d}'
  with (exports/name).open('xb') as output:output.write(data)
  parts.append({'file':name,'bytes':len(data),'sha256':sha(data)});i+=1
concat=hashlib.sha256()
for record in parts:
 data=(exports/record['file']).read_bytes();assert len(data)<=480000 and sha(data)==record['sha256'];concat.update(data)
assert concat.hexdigest()==sha(archive.read_bytes())
index={'schema':'hepta.persistent-pair.evidence-archive.v1','archive':'PAIR_OWNER_EVIDENCE_V1.tar.xz','archive_bytes':archive.stat().st_size,'archive_sha256':sha(archive.read_bytes()),'part_bytes':part_bytes,'parts':parts,'members_including_manifest':len(all_members),'member_manifest_sha256':sha((bundle/'BUNDLE_MANIFEST.json').read_bytes()),'source_freeze_sha256':check['source_freeze_sha256'],'fair_input_pin_sha256':check['fair_input_pin_sha256']}
write(exports/'ARCHIVE_INDEX.json',index)
originals={'RUN_RESULT.json':run/'RUN_RESULT.json','INDEPENDENT_CHECK.json':run/'INDEPENDENT_CHECK.json'}
for name in ('live.json','cold.json','pending-cold.json','PHASE_EXITS.json','PENDING_INPUT.json','PENDING_NATIVE_RETURN.json','SOURCE_MANIFEST.json','FAIR_INPUT_PIN.json','NUMERIC_BUILD_RESULT.json','NUMERIC_QUALIFICATION.json'):originals[name]=run/'evidence'/name
for name,p in originals.items():assert p.stat().st_size<512000;copy(p,exports/name)
for name in ('INDEPENDENT_SQLITE_SUMMARY.json','COST_SUMMARY.json','OUTER_EXECUTION.json','TERMINAL_STATUS.json','ARCHIVE_BUILDER.py','SOURCE_PUBLICATION.json'):copy(provenance/name,exports/name)
copy(bundle/'BUNDLE_MANIFEST.json',exports/'BUNDLE_MANIFEST.json')
validation={'status':'PASS_FULL_MEMBER_VERIFICATION','archive_sha256':index['archive_sha256'],'archive_bytes':index['archive_bytes'],'parts':len(parts),'members_checked':len(all_members),'qualification_sources_checked':112,'numeric_sources_checked':9,'scientific_input_files_checked':40,'native_calls_added':0,'owner_reexecution':False,'original_run_bytes_unchanged':True,'scope':'remote fresh archive byte verification and part reassembly; independent downloaded archive verification follows'}
for p in sorted(run.rglob('*')):
 if p.is_file():assert p.read_bytes()==(bundle/'run'/p.relative_to(run)).read_bytes()
write(exports/'ARCHIVE_VALIDATION_REMOTE.json',validation)
print(json.dumps({'status':'PASS','work':str(work),'publication':str(exports),'archive_bytes':index['archive_bytes'],'archive_sha256':index['archive_sha256'],'parts':len(parts),'members':len(all_members),'live_pid':live['pid'],'phase_native_calls':[live['native_calls'],cold['native_calls'],killed['native_calls'],pending['native_calls']],'summary':summary,'cost':cost},sort_keys=True))
