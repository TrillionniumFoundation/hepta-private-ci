from pathlib import Path
import json,hashlib,zipfile
W=Path('/workspace/scratch/29c21622cfa1');R=W/'ndu_quotient_fraction_qualification_20261226_v1';P=R/'preparation';O=W/'root_quotient_pure16'
def obj(p):return json.loads(Path(p).read_bytes())
def u(x):return x.get('structuredContent') or json.loads('\n'.join(b['text'] for b in x['content'] if b['type']=='text')) if 'content' in x and isinstance(x['content'],list) else x
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
packet_raw=(R/'SOURCE_PACKET.json').read_bytes();packet=json.loads(packet_raw);assert pin(packet_raw)=={'bytes':72373,'sha256':'4497ec969f8720002d8e2e2a419ee8b89e38bdf8ba1172a87a45f2d1e9483049'}
index={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in packet['file_index']['files']};assert len(index)==len(packet['files'])==14
for name,text in packet['files'].items():assert (R/name).read_bytes()==text.encode() and pin(text.encode())==index[name]
assert (R/'source/quotient_error_bounds.py').read_bytes()==(W/'ndu_ndu_sufficient_quotient_20261226_v1/quotient_error_bounds.py').read_bytes()
st=u(obj(P/'ROG_STATIC_STATUS.original.json'));logs=u(obj(P/'ROG_STATIC_LOGS.original.json'));assert st['job_id']==logs['job_id']=='1a2b4f765e3-d253-370ca'
for k,v in {'state':'succeeded','exit_code':0,'output_complete':True,'output_durable':True,'terminal_publication_confirmed':True,'timed_out':False,'cancelled':False,'automatic_retry':False}.items():assert st[k]==v,k
for name,n in [('stdout',376),('stderr',0)]:
 s=logs[name];b=bytes.fromhex(s['bytes_hex']);assert b==s['text'].encode() and len(b)==n==s['size']==s['next_offset'] and s['offset']==0 and s['eof'] is True
 assert st['log_bytes'][name]=={'seen':n,'stored':n} and st['log_synced'][name] is True and st['log_truncated'][name] is False and st['log_errors'][name] is None
 assert (P/('normal.'+name+'.original.txt')).read_bytes()==b
remote=u(obj(O/'REMOTE_0.tool-result.json'));root='/home/qian-qi/work/ndu-control-quotient-fraction-29c21622-20261226-v1/'
for f in remote['files']:
 name=f['path'][len(root):];local=R/name if name.startswith('source/') else P/'rog_readback'/name
 assert f['text'].encode()==local.read_bytes() and pin(local.read_bytes())=={'bytes':f['size'],'sha256':f['sha256']} and f['eof'] is True
report=obj(P/'rog_readback/preparation/STATIC_REPORT.json');assert report['status']=='PASSED' and report['materialized_original_members']==14 and report['AST_compile_count']==6 and report['candidate_imports']==report['case_evaluations']==report['scientific_runs']==0
for row in report['AST_compile_only']:assert index[row['path']]=={k:row[k] for k in ('bytes','sha256')}
archive=(P/'preparation.original.zip').read_bytes();ai=u(obj(O/'REMOTE_1.tool-result.json'));assert pin(archive)=={'bytes':59593,'sha256':'c1fcdb50b4976349e02b0f0462d4f4e75ee8b6e845ae808e5e2a4a53367f40a1'}=={'bytes':ai['size'],'sha256':ai['sha256']}
with zipfile.ZipFile(P/'preparation.original.zip') as z:
 assert len(z.namelist())==len(set(z.namelist()))==21 and z.testzip() is None
 mf=json.loads(z.read('preparation/FILE_MANIFEST.json'));assert set(z.namelist())=={x['path'] for x in mf['files']}|{'preparation/FILE_MANIFEST.json'}
 for row in mf['files']:assert pin(z.read(row['path']))=={k:row[k] for k in ('bytes','sha256')}
 assert z.read('SOURCE_PACKET.original.json')==packet_raw
 for n,t in packet['files'].items():assert z.read(n)==t.encode()
 before=json.loads(z.read('preparation/SOURCE_EXPECTED.json'));after=json.loads(z.read('preparation/SOURCE_AFTER.json'));assert [{k:x[k] for k in ('path','bytes','sha256')} for x in before['files']]==after['files']
 assert z.read('preparation/PREPARE_SOURCE.original.py')==(P/'prepare_rog_source_only.py').read_bytes()
result={'schema':'ndu.quotient-pure16.root-source-static-review.v1','status':'SOURCE_AND_ACTUAL_STATIC_ACCEPTED_NUMERIC_PENDING','full_five_new_python_sources_read':True,'unchanged_8225B_helper_exact':True,'full_protocol_dense_patch_map_read':True,'all14_source_members_identity_checked':True,'source_closure':8,'source_manifest_sha256':packet['source_manifest_sha256'],'actual_static_normal':st['job_id'],'normal_complete_durable':True,'stdout_bytes':376,'stderr_bytes':0,'AST_compile_only':6,'candidate_imports':0,'qualification_runs':0,'root_remote_original_controls':3,'root_independent_archive_full_SHA_and_all21_CRC_SHA_EOF':True,'archive':pin(archive),'fixed_matrix':packet['expected'],'math_review':['P_same_not_Z_same; class covariance retained','H01 exact10139/14000','H02 gate equality refused with alternative7/160positive derivative numerator','early Emit undiscounted; two constant-child roots40/441','CE moment and E/2E margins','pathwise resource E/2E margins','floor moment vertices and span bound; no numerical exp/log added'],'fixed_resources':{'work_seconds':15,'CPU_soft_hard':[10,12],'AS_bytes':268435456,'normal_seconds':60,'normal_memory_bytes':536870912,'raw_bytes':4194304,'ZIP_bytes':8388608},'Dense_patch_implemented':False,'foundation_or_hard_quality_claimed':False}
(O/'ROOT_REVIEW.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False))
