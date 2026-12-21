from pathlib import Path
from contextlib import closing
from collections import Counter
import hashlib,json,shutil,sqlite3,sys,tarfile
context=json.load(sys.stdin)
source=Path('/home/qian-qi/hepta-cell-8250-ring-owner-source-v1')
run=Path('/tmp/hepta-ring-owner-8250-qualification-v1')
work=Path('/tmp/hepta-ring-owner-8250-archive-v1');work.mkdir(exist_ok=False)
bundle=work/'bundle';bundle.mkdir()
exports=work/'publication';exports.mkdir()
sha=lambda b:hashlib.sha256(b).hexdigest()
read=lambda p:json.loads(p.read_bytes())
def write(p,v):
 with p.open('x',encoding='utf8') as f:json.dump(v,f,sort_keys=True,indent=2,ensure_ascii=False);f.write('\n')
def copy(a,b,expected=None):
 assert a.is_file() and not a.is_symlink(),str(a)
 raw=a.read_bytes()
 if expected is not None:assert {'bytes':len(raw),'sha256':sha(raw)}==expected,str(a)
 b.parent.mkdir(parents=True,exist_ok=True)
 with b.open('xb') as f:f.write(raw)
 shutil.copystat(a,b)
 assert b.read_bytes()==raw and a.read_bytes()==raw
 return {'bytes':len(raw),'sha256':sha(raw)}
assert context['terminal_status']['state']=='succeeded' and context['terminal_status']['exit_code']==0
result=read(run/'RUN_RESULT.json');original_check=read(run/'INDEPENDENT_CHECK.json')
assert result['status']=='PASS' and original_check['status']=='PASS_READ_ONLY'
assert [(p['phase'],p['exit_code']) for p in result['phases']]==[('live',0),('cold',0),('pending-kill',79),('pending-cold',0)]
evidence=run/'evidence'
live=read(evidence/'live.json');cold=read(evidence/'cold.json')
pending=read(evidence/'pending-cold.json');interrupted=read(evidence/'PENDING_NATIVE_RETURN.json')
assert len({p['pid'] for p in (live,cold,interrupted,pending)})==4
assert [p['native_calls'] for p in (live,cold,interrupted,pending)]==[25,4,1,0]
records=[*live['main'],*live['refusals'],*live['pending_baseline'],cold['follow'],cold['stale'],cold['continued']]
assert len(records)==19 and len({(x['receipt']['partition_digest'],x['request_id']) for x in records})==19
database=evidence/'owner.sqlite'
assert database.read_bytes()==(evidence/'owner.after_pending-cold.sqlite').read_bytes()
assert sha(database.read_bytes())==original_check['sqlite_sha256']
with closing(sqlite3.connect(database.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
 assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 rows=list(db.execute("SELECT partition,request,receipt,payload FROM intents WHERE status='committed'"))
 assert len(rows)==19
 by_key={(r[0],r[1]):(json.loads(r[2]),json.loads(r[3])) for r in rows}
 for item in records:
  assert by_key[(item['receipt']['partition_digest'],item['request_id'])]==(item['receipt'],item['payload'])
 receipts=[v[0] for v in by_key.values()]
 calls=sum(v['output'].get('costs',{}).get('native_calls',v['output'].get('native_calls',0)) for v in receipts)
 units=sum(v['work_units'] for v in receipts)
 accepted=sum(v['output']['accepted'] for v in receipts)
 assert calls==29 and units==193 and accepted==15
 pending_rows=[{'partition':r[0],'request_id':r[1],'reserved':r[2],'receipt':r[3]} for r in db.execute("SELECT partition,request,reserved,receipt FROM intents WHERE status='pending'")]
 assert len(pending_rows)==1 and pending_rows[0]['reserved']==16 and pending_rows[0]['receipt'] is None
 row=db.execute('SELECT state,generation,sequence,remaining FROM cells WHERE partition=?',(pending_rows[0]['partition'],)).fetchone()
 state=json.loads(row[0]);before=read(evidence/'PENDING_INPUT.json')
 assert state==before['checkpoint']['state']==interrupted['retained']['state']
 assert row[2]==before['owner_status']['sequence']==5 and row[3]==before['owner_status']['remaining_work_units']-16==9919
 other=db.execute("SELECT count(*) FROM intents i JOIN population_partitions p ON p.partition=i.partition WHERE p.cell_id!='mem'").fetchone()[0]
 assert other==0
 sql={'status':'PASS_INDEPENDENT_RAW_SQL','sqlite_sha256':sha(database.read_bytes()),'sqlite_bytes':database.stat().st_size,
      'primary_equals_closed_snapshot':True,'committed_macros':19,'accepted_macros':accepted,'preflight_refusals':4,
      'committed_native_calls':calls,'committed_work_units':units,'pending_rows':pending_rows,
      'pending_owner_epoch':row[1],'pending_owner_sequence':row[2],'pending_remaining_work_units':row[3],
      'pending_retained_state':state,'cells':db.execute('SELECT count(*) FROM cells').fetchone()[0],
      'epochs':db.execute('SELECT count(*) FROM history').fetchone()[0],'checkpoints':db.execute('SELECT count(*) FROM checkpoints').fetchone()[0],
      'other_role_intents':other,'scope':'only original closed DB in SQLite read-only immutable mode; no CellOwner or native call'}
totals=Counter();hist=Counter();ranges={};valid_reads=Counter();ops=Counter()
for item in records:
 receipt=item['receipt'];output=receipt['output'];cost=output.get('costs',{})
 count=item['native_calls'];hist[count]+=1
 for key in ('owner_roundtrip_ns','owner_framework_ns','inspection_ns','input_json_bytes','state_json_bytes','output_json_bytes','receipt_json_bytes'):
  totals[key]+=item[key]
 totals['component_invocation_ns']+=receipt['elapsed_ns']
 totals['native_ns']+=cost.get('native_ns',0)
 totals['work_units']+=receipt['work_units']
 values={key:item[key] for key in ('input_json_bytes','state_json_bytes','output_json_bytes','receipt_json_bytes')}
 values.update({key:cost.get(key,0) for key in ('raw_checkpoint_bytes','planned_command_bytes','max_active_native_abi_bytes','max_active_ctypes_buffer_bytes')})
 for key,value in values.items():
  if key not in ranges:ranges[key]={'min':value,'max':value,'sum':0}
  ranges[key]['min']=min(ranges[key]['min'],value);ranges[key]['max']=max(ranges[key]['max'],value);ranges[key]['sum']+=value
 if output['accepted']:
  ops[item['payload']['operation']]+=1
  readout=output['readout']
  if readout is not None:valid_reads['valid' if readout['valid'] else 'insufficient']+=1
assert dict(hist)=={2:14,1:1,0:4} and ops=={'push_read':14,'reset':1}
assert totals['native_ns']==live['native_ns']+cold['native_ns']==134900
assert totals['work_units']==193 and sum(k*v for k,v in hist.items())==29
assert valid_reads=={'valid':4,'insufficient':10}
crash=read(evidence/'CRASH_STORAGE.json')
assert set(crash['files'])=={'owner.sqlite','owner.sqlite-wal','owner.sqlite-shm'}
for name,pin in crash['files'].items():
 p=evidence/'pending_crash_raw'/name
 assert {'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}==pin
cost={'status':'READ_ONLY_REDUCTION_OF_ORIGINAL_MEASUREMENTS','committed_macros':19,'accepted_macros':15,
      'native_calls_per_committed_macro':dict(sorted(hist.items())),'accepted_operation_counts':dict(ops),
      'actual_readouts':dict(valid_reads),'committed_totals':dict(totals),'serialized_and_buffer_ranges':ranges,
      'pending_native_calls':1,'pending_native_ns':interrupted['native_ns'],'all_actual_native_calls':30,
      'all_actual_native_ns':totals['native_ns']+interrupted['native_ns'],'pending_reserved_work_units':16,
      'outer_runner_wall_ns':result['wall_ns'],
      'per_phase':[{'phase':p['phase'],'exit_code':p['exit_code'],'wall_ns':p['wall_ns']} for p in result['phases']],
      'phase_reports':[{key:p[key] for key in ('phase','pid','native_calls','native_ns','wall_ns','process_cpu_ns','process_peak_rss_bytes')} for p in (live,cold,pending)],
      'pending_kill':{'pid':interrupted['pid'],'native_calls':1,'native_ns':interrupted['native_ns'],'process_cpu_ns':'not recorded','process_peak_rss_bytes':'not recorded'},
      'scope':'one bounded functional lifecycle qualification, all 19 committed macros including refusals; logical capacity-aware work is not hardware cycles; whole-process RSS is not component-only'}
for p in sorted(run.rglob('*')):
 if p.is_symlink():raise AssertionError('symlink in actual run')
 if p.is_file():copy(p,bundle/'run'/p.relative_to(run))
transport=read(source/'SOURCE_TRANSPORT_VALIDATION.json')
assert transport['status']=='SOURCE_ONLY_VERIFIED_NO_EXECUTION' and len(transport['files'])==135
for name,pin in transport['files'].items():copy(source/'workspace'/name,bundle/'source'/name,pin)
library=Path('/home/qian-qi/hepta-cell-8250-delay-v1/build/libcell_ring_delay_q24.so')
assert sha(library.read_bytes())=='aaaf045d53b30fdf1d6f47f9b18aa25899395b5f9c00d6f41d7997b8b57121d0'
copy(library,bundle/'native'/library.name)
provenance=bundle/'provenance';provenance.mkdir()
write(provenance/'OUTER_EXECUTION.json',context['outer_execution'])
write(provenance/'TERMINAL_STATUS.json',context['terminal_status'])
write(provenance/'SOURCE_PUBLICATION.json',{'root_reported_commit':'59fdc22f4e3e997afa3329ececce77b278203a87','source_freeze_sha256':original_check['source_freeze_sha256'],'scope':'root confirmed original source publication; exact source bytes independently verified'})
write(provenance/'INDEPENDENT_SQLITE_SUMMARY.json',sql)
write(provenance/'COST_SUMMARY.json',cost)
with (provenance/'ARCHIVE_BUILDER.py').open('x') as f:f.write(context['builder_source'])
copy(source/'SOURCE_TRANSPORT_VALIDATION.json',provenance/'SOURCE_TRANSPORT_VALIDATION.json')
copy(source/'PUBLICATION_MANIFEST.json',provenance/'SOURCE_PUBLICATION_MANIFEST.json')
members={str(p.relative_to(bundle)):{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(bundle.rglob('*')) if p.is_file()}
manifest={'schema':'hepta.ring-delay-owner.evidence-members.v1','files':members,'payload_members':len(members),'total_payload_bytes':sum(v['bytes'] for v in members.values()),'excludes':['BUNDLE_MANIFEST.json'],'scope':'all original run files, 135 original source/auxiliary members, original qualified library and read-only provenance'}
write(bundle/'BUNDLE_MANIFEST.json',manifest)
archive=work/'RING_OWNER_EVIDENCE_V1.tar.xz'
with tarfile.open(archive,'x:xz',preset=6) as tf:
 for p in sorted(bundle.rglob('*')):
  if p.is_file():tf.add(p,arcname=str(p.relative_to(bundle)),recursive=False)
all_members=dict(members)
all_members['BUNDLE_MANIFEST.json']={'bytes':(bundle/'BUNDLE_MANIFEST.json').stat().st_size,'sha256':sha((bundle/'BUNDLE_MANIFEST.json').read_bytes())}
with tarfile.open(archive,'r:xz') as tf:
 entries=tf.getmembers();assert len(entries)==len(all_members)==len({m.name for m in entries})
 for m in entries:
  assert m.isfile() and m.name in all_members
  raw=tf.extractfile(m).read();assert {'bytes':len(raw),'sha256':sha(raw)}==all_members[m.name]
parts=[];part_bytes=480000
with archive.open('rb') as f:
 index=0
 while True:
  data=f.read(part_bytes)
  if not data:break
  name=archive.name if archive.stat().st_size<=part_bytes else f'{archive.name}.part{index:03d}'
  with (exports/name).open('xb') as output:output.write(data)
  parts.append({'file':name,'bytes':len(data),'sha256':sha(data)});index+=1
assembled=hashlib.sha256()
for part in parts:
 raw=(exports/part['file']).read_bytes();assert len(raw)==part['bytes']<=480000 and sha(raw)==part['sha256'];assembled.update(raw)
assert assembled.hexdigest()==sha(archive.read_bytes())
index={'schema':'hepta.ring-delay-owner.evidence-archive.v1','archive':archive.name,'archive_bytes':archive.stat().st_size,
       'archive_sha256':sha(archive.read_bytes()),'part_bytes':part_bytes,'parts':parts,
       'members_including_manifest':len(all_members),'member_manifest_sha256':sha((bundle/'BUNDLE_MANIFEST.json').read_bytes()),
       'source_freeze_sha256':original_check['source_freeze_sha256']}
write(exports/'ARCHIVE_INDEX.json',index)
originals={'RUN_RESULT.json':run/'RUN_RESULT.json','INDEPENDENT_CHECK.json':run/'INDEPENDENT_CHECK.json'}
for name in ('live.json','cold.json','pending-cold.json','PHASE_EXITS.json','PENDING_INPUT.json','PENDING_NATIVE_RETURN.json',
             'CRASH_STORAGE.json','SOURCE_MANIFEST.json','SOURCE_FREEZE_USED.json','NUMERIC_BUILD_RESULT.json','NUMERIC_QUALIFICATION.json'):
 originals[name]=evidence/name
for name,p in originals.items():
 assert p.stat().st_size<512000;copy(p,exports/name)
for name in ('OUTER_EXECUTION.json','TERMINAL_STATUS.json','SOURCE_PUBLICATION.json','INDEPENDENT_SQLITE_SUMMARY.json','COST_SUMMARY.json','ARCHIVE_BUILDER.py'):
 copy(provenance/name,exports/name)
copy(bundle/'BUNDLE_MANIFEST.json',exports/'BUNDLE_MANIFEST.json')
for p in sorted(run.rglob('*')):
 if p.is_file():assert p.read_bytes()==(bundle/'run'/p.relative_to(run)).read_bytes()
validation={'status':'PASS_FULL_MEMBER_VERIFICATION','archive_sha256':index['archive_sha256'],'archive_bytes':index['archive_bytes'],
            'parts':len(parts),'members_checked':len(all_members),'qualification_sources_checked':112,'original_numeric_files_checked':12,
            'original_source_members_checked':135,'native_calls_added':0,'owner_reexecution':False,'original_run_bytes_unchanged':True,
            'scope':'remote full archive and member/part verification; independent downloaded byte/DB check follows'}
write(exports/'ARCHIVE_VALIDATION_REMOTE.json',validation)
print(json.dumps({'status':'PASS','work':str(work),'publication':str(exports),'archive_bytes':index['archive_bytes'],
 'archive_sha256':index['archive_sha256'],'parts':len(parts),'members':len(all_members),'source_freeze_sha256':index['source_freeze_sha256'],
 'cost':cost,'sql_summary':sql},sort_keys=True))
