"""Saved-evidence reader; never imports or executes the candidate."""
import difflib, hashlib, io, json, re, resource, signal, time, zipfile
from pathlib import Path, PurePosixPath
import xml.etree.ElementTree as ET
ROOT=Path('/tmp/hepta-a77714-r34')
CONTROL=Path('/tmp/hepta-a77714-artifact-selection17-control-r1/final')
PRE='artifact-selection17-53310246382-1/evidence/'
COMMIT='d1a7deae5b5f58eca774312c1516089a1336ea5e'
FIXED='dcf5832b31b24b0d8463a5d5b29901f5515d0f44'
START=time.monotonic(); CHECKS=0
resource.setrlimit(resource.RLIMIT_CPU,(60,65))
resource.setrlimit(resource.RLIMIT_AS,(1536*1024**2,1536*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(512*1024**2,512*1024**2))
signal.alarm(90)
def need(v,m):
 global CHECKS
 CHECKS+=1
 if not v: raise RuntimeError(m)
def sha(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def pairs(a):
 d={}
 for k,v in a: need(k not in d,'unique JSON key');d[k]=v
 return d
def parse(b): return json.loads(b,object_pairs_hook=pairs)
def rows(a):
 d={r['path']:r for r in a};need(len(d)==len(a),'unique source paths');return d
def body(r):
 b=r['content'].encode();need(len(b)==r['bytes'] and sha(b)==r['sha256'] and blob(b)==r['git_blob'],'full source body identity');return b
def ident(r): return {k:v for k,v in r.items() if k!='content'}
raw=(ROOT/'Hepta_Artifact_Selection20_R1_Original.zip').read_bytes()
need(len(raw)==24515597 and sha(raw)=='e3193b8efb1622d0b4302f201a069285164b251cf84031a1bd204e4d2cb53343','original artifact bytes')
api=parse(Path('/tmp/hepta-a77714-r33/SELECTION20_ORIGINAL_API.private.json').read_bytes())
arts=api['artifacts']['structuredContent']['artifacts']
need(len(arts)==1 and arts[0]['id']==18470843179 and arts[0]['digest']=='sha256:'+sha(raw) and arts[0]['size_in_bytes']==len(raw),'original GitHub artifact identity')
need(arts[0]['workflow_run']['head_sha']==COMMIT and arts[0]['workflow_run']['id']==53310246382,'artifact original run')
jobs=api['jobs']['value']['structuredContent']['jobs']
need(len(jobs)==1 and jobs[0]['id']==165095553010 and jobs[0]['run_id']==53310246382 and jobs[0]['status']=='completed' and jobs[0]['conclusion']=='success','original successful job')
need(all(r['status']=='completed' and r['conclusion']=='success' for r in jobs[0]['steps']) and any('upload' in r['name'].lower() for r in jobs[0]['steps']),'all original job/upload steps successful')
z=zipfile.ZipFile(io.BytesIO(raw));names=z.namelist()
need(len(names)==len(set(names))==131 and sum(i.file_size for i in z.infolist())==101614371,'complete unique original archive namespace')
member_index=[]
for info in z.infolist():
 p=PurePosixPath(info.filename)
 need(not p.is_absolute() and '..' not in p.parts and not info.is_dir() and info.file_size<=64*1024**2,'bounded relative archive member')
 h=hashlib.sha256();size=0
 with z.open(info) as f:
  while b:=f.read(1024**2): h.update(b);size+=len(b)
 need(size==info.file_size,'full archive member and CRC');member_index.append({'path':info.filename,'bytes':size,'sha256':h.hexdigest()})
need(not any(PurePosixPath(n).name in {'FAILURE.json','CUSTODY_FAILURE.json'} for n in names),'no original qualification/custody failure')
def read(n): return z.read(PRE+n)
def data(n): return parse(read(n))
for evidence,local in [('PROTOCOL.json','PROTOCOL.json'),('INPUT_SOURCE_CAPSULE.json','SOURCE_CAPSULE.json'),('EXECUTED_WORKFLOW.yml','artifact-selection17-gate-r1.yml'),('DELIVERY_MANIFEST.json','DELIVERY_MANIFEST.json')]: need(read(evidence)==(CONTROL/local).read_bytes(),'exact original frozen '+local)
plan=data('PROTOCOL.json');delivery=data('DELIVERY_MANIFEST.json')
for r in delivery['files']:
 b=(CONTROL/r['name']).read_bytes();need(len(b)==r['bytes'] and sha(b)==r['sha256'] and blob(b)==r['git_blob'],'full frozen control identity')
intent=data('gate/INTENT.json')
need(intent['attempt']=='1' and intent['commit']==COMMIT and intent['run_id']=='53310246382' and intent['source']==FIXED,'first original run intent')
need(intent['protocol_sha256']==sha(read('PROTOCOL.json')) and intent['runner_sha256']==sha((CONTROL/'qualify_ci.py').read_bytes()),'original runner and protocol')
need(plan['fixed_source_commit']==FIXED and plan['qualification_key']==intent['qualification_key'],'fixed source/task')
bootstrap=parse(z.read('artifact-selection17-bootstrap-53310246382-1/JOB_STATUS.json'))
need(bootstrap['status_before_upload']=='success' and bootstrap['workflow_commit']==COMMIT and bootstrap['attempt']=='1','original pre-upload success')
env=data('QUALIFICATION_ENVIRONMENT.json')
need(env['CARGO_NET_OFFLINE']=='true' and env['CARGO_NET_RETRY']=='0' and env['CARGO_BUILD_JOBS']=='2','original offline resource policy')
need(env['EXPECTED_CONTROL_SHA']==env['GITHUB_SHA']==COMMIT and env['GITHUB_RUN_ID']=='53310246382','original execution binding')
outer=data('OUTER_RESULT.json')
need(outer['accepted'] and outer['returncode']==0 and outer['failure'] is None and outer['cgroup_closed'] and outer['cgroup_observed_empty'] and outer['unit_query_returncode']==0,'original outer successful closed terminal')
need(outer['unit_properties']['ActiveState']=='inactive' and outer['unit_properties']['SubState']=='dead','original inactive dead unit')
capsule=data('INPUT_SOURCE_CAPSULE.json');allowed=set(plan['allowed_overlay_paths'])
need(capsule['base_revision']==FIXED and len(capsule['files'])==5 and len(capsule['before_files'])==3,'five full inputs and three parents')
bodies={r['path']:body(r) for r in capsule['files']};need(set(bodies)==allowed and len(allowed)==5,'exact five paths')
baseline=rows(data('SOURCE_BASELINE.json'));expected_list=data('SOURCE_EXPECTED.json');expected=rows(expected_list)
need(len(baseline)==58632 and len(expected)==58634 and set(expected)==set(baseline)|allowed and len(allowed-set(baseline))==2,'complete inventory and exact two additions')
for r in capsule['before_files']:
 body(r);need(baseline[r['path']]==dict(ident(r),mode=r.get('mode','100644')),'original baseline parent including exact file mode')
for p,r in baseline.items():
 if p not in allowed: need(expected[p]==r,'unlisted original baseline unchanged')
for r in capsule['files']: need(expected[r['path']]==ident(r),'full input overlay matches complete inventory')
binding=data('SOURCE_BINDING.json')
need(binding['source_file_count']==len(expected) and binding['source_bytes']==sum(r['bytes'] for r in expected.values()),'complete original source binding')
initial_digest=sha(json.dumps(expected_list,sort_keys=True).encode());phases=[]
for phase in ('fmt_initial','scoped_fix','fmt_final'):
 observed_list=data('gate/'+phase+'.complete-source.json');observed=rows(observed_list)
 need(set(observed)==set(expected),'complete source namespace preserved')
 capraw=read('gate/'+phase+'.source-capsule.json');state=parse(capraw);report=data('gate/'+phase+'.mutation.json')
 need(state['scope_accepted'] and report['scope_accepted'] and not state['out_of_scope_paths'] and not state['mode_changed_paths'],'original accepted exact scope')
 need(state['original_three_before_files']==capsule['before_files'],'original parents preserved')
 after={r['path']:body(r) for r in state['files']};need(set(after)==allowed,'five full phase bodies')
 for p in expected:
  need(observed[p]['mode']==expected[p]['mode'],'original source mode')
  if p not in allowed: need(observed[p]==expected[p],'every unlisted source identity preserved')
 for r in state['files']: need(observed[r['path']]==ident(r),'full phase body equals complete inventory')
 changed=[p for p in sorted(expected) if observed[p]!=expected[p]]
 patch=''.join(''.join(difflib.unified_diff(bodies[p].decode().splitlines(True),after[p].decode().splitlines(True),fromfile='a/'+p,tofile='b/'+p)) for p in sorted(allowed) if bodies[p]!=after[p]).encode()
 need(patch==read('gate/'+phase+'.source.patch'),'full original phase diff from retained bodies')
 need(report['capsule_bytes']==len(capraw) and report['capsule_sha256']==sha(capraw) and report['patch_bytes']==len(patch) and report['patch_sha256']==sha(patch),'original capsule/patch pins')
 need([r['path'] for r in report['changed_paths']]==changed,'all changed original paths')
 unexpected=data('gate/'+phase+'.unexpected-source-capture.json')
 need(unexpected['files']==[] and unexpected['complete'] and unexpected['raw_payload_bytes']==0,'no unlisted capture or mutation')
 phases.append({'phase':phase,'changed_paths':changed,'capsule_bytes':len(capraw),'capsule_sha256':sha(capraw),'capsule_git_blob':blob(capraw),'patch_bytes':len(patch),'patch_sha256':sha(patch)})
 expected,expected_list,bodies=observed,observed_list,after
final_digest=sha(json.dumps(expected_list,sort_keys=True).encode())
for label in ('PRE','METADATA','FORMATTED','CLIPPY','LIBRARY_BUILD','LISTING','BEFORE_TEST_CUSTODY','FINAL','CUSTODY'):
 r=data('gate/'+label+'.source.json');need(r['files']==58634 and r['all_source_bytes_checked'] and r['sha256']==(initial_digest if label in {'PRE','METADATA'} else final_digest),'original source checkpoint')
need(phases[0]['changed_paths']==phases[2]['changed_paths']==[] and phases[1]['changed_paths']==['codex-rs/hepta-intelligence-eval/src/structural_comparison_tests.rs'],'only original test clone removal')
calls=data('gate/CALLS.json')
order=['rustc_version','cargo_version','just_version','nextest_version','fmt_initial','metadata','scoped_fix','fmt_final','fmt_check','scoped_clippy','build_library','list_selected','selected_tests']
need([r['label'] for r in calls]==order and set(order)==set(plan['commands']),'thirteen exact original commands in order')
for r in calls:
 label=r['label'];need(r==data('gate/'+label+'.receipt.private.json'),'exact command receipt');command=plan['commands'][label]
 need(r['argv']==[s.replace('@EVIDENCE@',env['ARTIFACT_SELECTION_EVIDENCE']+'/gate') for s in command['argv']] and r['timeout_seconds']==command['timeout_seconds'],'exact frozen argv/deadline')
 need(r['returncode']==0 and r['failure'] is None and r['cleanup'] is None and r['reaped'] and r['complete_original_group_closed'],'original command successful terminal/closure')
 need(r['automatic_retries']==0 and r['held_original_leader'] and r['start_new_session'] and not r['descendant_escape_isolation_qualified'],'original finite supervision scope')
 child=r['child'];need(child==data('gate/'+label+'.child.private.json') and child['pid']==child['pgid']==child['sid'],'original direct child identity')
 terminal=r['group_observations'][-1]['members']
 need(len(terminal)==1 and terminal[0]['pid']==child['pid'] and terminal[0]['start_ticks']==child['start_ticks'] and terminal[0]['state']=='Z','original held zombie without live descendants before reap')
 for suffix in ('stdout','stderr'):
  stream=read('gate/'+label+'.'+suffix);need(r[suffix]=={'bytes':len(stream),'sha256':sha(stream)},'complete original stream identity')
listing_raw=read('gate/list_selected.stdout');listing=parse(listing_raw)
need(set(listing['rust-suites'])=={'codex-hepta-intelligence-eval'},'single original Eval suite')
suite=listing['rust-suites']['codex-hepta-intelligence-eval'];cases=suite['testcases']
selected=sorted(('codex-hepta-intelligence-eval',n) for n,r in cases.items() if not r['ignored'] and r['filter-match']['status']=='matches')
required=sorted((r['binary_id'],r['name']) for r in plan['required_tests'])
need(selected==required and len(set(selected))==20 and listing['test-count']==len(cases)==185,'twenty exact selected identities in full 185 test inventory')
need(sum(r['ignored'] for r in cases.values())==0,'no ignored tests')
inventory=data('gate/list_selected.inventory.private.json')
need(inventory['listing_sha256']==sha(listing_raw) and inventory['listing_bytes']==len(listing_raw) and len(inventory['excluded_by_expression'])==165 and inventory['ignored_by_nextest']==[],'all 165 unselected tests accounted')
junit_raw=read('gate/selected_tests.junit.xml');junit=ET.fromstring(junit_raw)
need(junit.attrib['tests']=='20' and all(junit.attrib[k]=='0' for k in ('skipped','failures','errors')),'original JUnit successful twenty')
xmlcases=list(junit.iter('testcase'))
need(sorted((r.attrib['classname'],r.attrib['name']) for r in xmlcases)==selected and len(xmlcases)==20 and not any(list(r) for r in xmlcases),'original JUnit identities and no failures/skips')
logs=(read('gate/selected_tests.stdout')+read('gate/selected_tests.stderr')).decode()
passes=re.findall(r'^\s*PASS\s+\[[^\]]+\]\s+\(\s*\d+/20\)\s+(\S+)\s+(\S+)\s*$',logs,re.M)
need(sorted(passes)==selected and len(passes)==20,'twenty exact original PASS lines')
need(re.search(r'^\s*Summary\s+\[[^\]]+\]\s+20 tests run: 20 passed, 165 skipped\s*$',logs,re.M),'original summary accounts filtered tests')
verification=data('gate/selected_tests.verification.private.json')
need(verification['accepted'] and verification['command_exit']==0 and verification['passed_case_count']==20 and verification['junit_case_count']==20 and verification['failures']==[],'retained verifier agrees')
need(verification['junit']['sha256']==sha(junit_raw) and verification['junit']['bytes']==len(junit_raw),'original JUnit bytes')
closed_raw=read('gate/CLOSED_TEST_PRODUCT.zip');closed=data('gate/CLOSED_TEST_PRODUCT.json')
need(len(closed_raw)==closed['archive']['bytes']==2176566 and sha(closed_raw)==closed['archive']['sha256'],'original pre-use test archive')
with zipfile.ZipFile(io.BytesIO(closed_raw)) as inner:
 need(set(inner.namelist())=={'MANIFEST.json','test/eval-lib'} and len(inner.namelist())==2,'complete original test archive namespace')
 manifest=parse(inner.read('MANIFEST.json'));executable=inner.read('test/eval-lib');product=manifest['members']['test/eval-lib']
 need(executable.startswith(b'\x7fELF') and len(executable)==product['bytes'] and sha(executable)==product['sha256'],'complete original test ELF/CRC')
 need(inventory['products']==data('gate/PRODUCTS_BEFORE_TESTS.json')==[product] and product['path']==suite['binary-path'],'same original listed/custodied/consumed test ELF')
 need(manifest['new_HIA_native_calls']==0,'ELF custody is not HIA qualification')
build=[parse(line) for line in read('gate/build_library.stdout').splitlines() if line]
need(build[-1]['reason']=='build-finished' and build[-1]['success'],'ordinary library Cargo terminal')
library=data('gate/LIBRARY_ARTIFACT_BINDING.json')
need(library['record'] in build and library['record']['features']==[] and not library['record']['profile']['test'],'original featureless ordinary library stage')
need(not any(r.get('reason')=='compiler-artifact' and r.get('target',{}).get('name')=='codex_utils_hia_native' for r in build),'no HIA native library build')
result=data('gate/RESULT.json')
need(result['status']=='passed' and result['actual_selected_passes']==20 and result['actual_complete_library_inventory']==185,'original final result')
need(all(result[k]==0 for k in ('new_HIA_compile_calls','new_HIA_VM_calls','new_HIA_native_calls','worker_dispatches','gaussian_migration_installs')),'original finite structural scope')
need(result['test_product_archive']==closed['archive'] and result['final_source_and_products_unchanged'],'original test archive unchanged')
finalcap=read('gate/fmt_final.source-capsule.json')
(ROOT/'SELECTION20_ACTUAL_FINAL_SOURCE_CAPSULE.json').write_bytes(finalcap)
production=[]
for p in sorted(bodies):
 target=ROOT/'qualified_sources'/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(bodies[p]);production.append({**expected[p],'local_file':str(target)})
(ROOT/'SELECTION20_ACTUAL_FIX.patch').write_bytes(read('gate/scoped_fix.source.patch'))
(ROOT/'SELECTION20_FULL_MEMBER_IDENTITIES.private.json').write_text(json.dumps(member_index,indent=2)+'\n')
(ROOT/'SELECTION20_PRODUCTION_SOURCE_INDEX.private.json').write_text(json.dumps(production,indent=2)+'\n')
summary={'schema':'hepta.selection20.original-reader.r1','status':'original-success-independently-verified','workflow_commit':COMMIT,'fixed_source_commit':FIXED,'run_id':53310246382,'job_id':165095553010,'artifact_id':18470843179,'original_archive_bytes':len(raw),'original_archive_sha256':sha(raw),'original_members':131,'full_original_member_readback_and_crc':True,'original_source_inventory_files':58634,'full_overlay_bodies':5,'full_original_parent_bodies':3,'unlisted_original_sources_unchanged':True,'phases':phases,'exact_original_commands':13,'selected_tests_passed':20,'selected_tests_failed':0,'selected_tests_ignored':0,'complete_library_tests':185,'tests_not_selected_by_this_profile':165,'full_original_test_elf_bytes':len(executable),'full_original_test_elf_sha256':sha(executable),'test_archive_bytes':len(closed_raw),'test_archive_sha256':sha(closed_raw),'actual_final_source_capsule_bytes':len(finalcap),'actual_final_source_capsule_sha256':sha(finalcap),'actual_final_source_capsule_git_blob':blob(finalcap),'outer_elapsed_seconds':outer['elapsed_before_publication_seconds'],'stage_elapsed_seconds':result['elapsed_before_publication_seconds'],'test_summary_seconds':float(junit.attrib['time']),'original_outer_cgroup_closed_empty':True,'original_artifact_upload_success':True,'new_candidate_imports_compiles_tests_native_worker_calls':0,'does_not_establish_longitudinal_model_gain_or_RSI':True,'checks_including_json_keys_and_file_identities_not_new_tests':CHECKS,'reader_elapsed_seconds':time.monotonic()-START}
(ROOT/'SELECTION20_ORIGINAL_SUCCESS_REVIEW_R1.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,ensure_ascii=False))
