import difflib,hashlib,json,pathlib,re,subprocess,sys,zipfile
p=json.load(sys.stdin)
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
P=C/'implicit_autograd_publication_preparation_v3_r2';D=C/'implicit_autograd_publication_v3_r2'
P.mkdir(exist_ok=False)
CAN='research/ndu_portfolio_continuation_20261229/implicit_ndu_autograd_v3'
PUB=C.parent/'publication-main-20261229-v4'
def ident(b):
 return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def fid(q):return dict(path=str(q),**ident(q.read_bytes()))
def save(q,b):
 q.parent.mkdir(parents=True,exist_ok=True)
 with q.open('xb') as f:f.write(b)
def js(q,v):save(q,(json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode())
OLD=C/'implicit_autograd_publication_preparation_v3'
invp=OLD/'INVENTORY_V3.json'
assert fid(invp)['sha256']=='b3035e4da481a16f0a7c1c7c8cdee6b4d8bd571df939f0873e2cdbecfa3893dc'
inv=json.loads(invp.read_text())
assert not D.exists();D.mkdir()
roots={k:pathlib.Path(v['root']) for k,v in inv.items() if isinstance(v,dict) and 'root' in v}
indexes={k:{r['relative_path']:r for r in inv[k]['files']} for k in roots}
rows=[];destinations=set();source_dest={};history=[];aliases=[]
def add_path(q,rel,group,expected=None):
 assert q.is_file() and not q.is_symlink()
 raw=q.read_bytes();info=ident(raw)
 if expected:assert all(info[k]==expected[k] for k in ('bytes','sha256','git_blob_sha1')),(q,'source identity changed')
 dest=CAN+'/'+rel
 assert dest not in destinations,dest
 save(D/dest,raw);destinations.add(dest)
 n=len(raw.splitlines());manual=n if q.suffix in {'.py','.md','.patch','.diff'} else 0
 rows.append(dict(relative_path=dest,source_path=str(q),original_path=str(q),snapshot_path=str(D/dest),group=group,publication_precondition='absent',lines=n,nonmechanical_lines=manual,**info))
 source_dest[str(q)]=dest
 return dest
def add(label,rel,dest,group):
 r=indexes[label][rel];return add_path(roots[label]/rel,dest,group,r)
A=roots['actual'];R=A/'public_review'
members=inv['public_archive']['members'];assert len(members)==36
with zipfile.ZipFile(A/'implicit_ndu_public_results.zip') as z:
 assert z.testzip() is None and set(z.namelist())=={r['member'] for r in members}
 assert fid(A/'implicit_ndu_public_results.zip')['sha256']=='5c1972d607bb77c8467d9c309036d51d7ce8fbd9451d31f0902e809b15f2c3df'
 artifact_map=[]
 for row in members:
  name=row['member'];q=R/name
  assert z.read(name)==q.read_bytes()
  if name.startswith('sources/'):
   filename=name.split('/',1)[1]
   if filename in {'implicit_ndu.py','decimal_reference.py','qualification_cases.py','QUALIFICATION_PROTOCOL_V3_ZH.md'}:g='01_operator_and_reference'
   elif filename in {'qualification_checks.py','qualify.py'}:g='02_qualification'
   elif filename=='completion_control_supervisor_v1.py':g='08_bounded_transport'
   else:g='13_source_metadata'
   dest='frozen_source/'+filename
  else:dest='actual_rog_v3/'+name;g='10_actual_originals'
  target=add_path(q,dest,g,row)
  artifact_map.append(dict(member=name,source_path=str(q),repository_path=target,**ident(q.read_bytes())))
 for name in ['ARTIFACT_REVIEW.json','ROG_RUN_RECEIPT.json']:
  target=add('actual','public_review/'+name,'actual_rog_v3/'+name,'10_actual_originals')
  artifact_map.append(dict(sidecar=name,source_path=str(R/name),repository_path=target,**ident((R/name).read_bytes())))
assert {f.relative_to(R).as_posix() for f in R.rglob('*') if f.is_file()}=={r['member'] for r in members}|{'ARTIFACT_REVIEW.json','ROG_RUN_RECEIPT.json'}
current_by_name={name:(R/'sources'/name) for name in [r['member'].split('/',1)[1] for r in members if r['member'].startswith('sources/')]}
for label in ['core_v1','core_v2','science_v1','science_v2','science_v3']:
 for rel,row in indexes[label].items():
  original=roots[label]/rel
  raw=original.read_bytes();assert ident(raw)=={k:row[k] for k in ['bytes','sha256','git_blob_sha1']}
  equal=current_by_name.get(rel)
  if equal and raw==equal.read_bytes():dest=source_dest[str(equal)];method='same exact bytes as current frozen source'
  else:
   if original.suffix in {'.patch','.diff'}:g='06_revision_diffs'
   elif label.startswith('core_'):g='03_core_source_history'
   elif label=='science_v1':g='04_qualification_history_v1'
   elif label=='science_v2':g='05_qualification_history_v2'
   else:g='13_source_metadata'
   dest=add(label,rel,'source_history/'+label+'/'+rel,g);method='complete original historical file'
  status='source_review_stage_without_standalone_execution' if label.startswith('core_') else 'unexecuted_qualification_revision' if label in {'science_v1','science_v2'} else 'one_actual_v3_run'
  history.append(dict(stage=label,original_path=str(original),repository_path=dest,method=method,execution_status=status,**ident(raw)))
for label in ['proof','proof_review']:
 for rel in indexes[label]:add(label,rel,'gradient_error_proof/'+rel,'07_gradient_error_theory')
for label in ['source_reviews','actual_review','root_transport']:
 for rel in indexes[label]:
  add(label,rel,'independent_review/'+{'source_reviews':'source','actual_review':'actual_v3','root_transport':'root_transport_v3'}[label]+'/'+rel,'11_independent_reviews')
for rel in indexes['transport']:add('transport',rel,'transport/'+rel,'08_bounded_transport' if pathlib.Path(rel).suffix in {'.py','.md'} else '13_source_metadata')
for rel in ['EXECUTION_START_PRECHECK_V3.json','ROG_INVOCATION_V3.json','SOURCE_FREEZE.json']:
 add('bundle',rel,'transport/'+('BUNDLE_SOURCE_FREEZE_V3.json' if rel=='SOURCE_FREEZE.json' else rel),'13_source_metadata')
for label in ['env_cloud_v1','env_cloud_v2','env_prepare_v1','env_prepare_v2']:
 for rel in indexes[label]:
  original=roots[label]/rel
  existing=current_by_name.get('KAGGLE_OBSERVATION.json' if rel=='KAGGLE_OBSERVATION_V2.json' else rel)
  if existing and original.read_bytes()==existing.read_bytes():
   aliases.append(dict(original_path=str(original),repository_path=source_dest[str(existing)],**ident(original.read_bytes())))
   continue
  dest='routing/'+label+'/'+rel+('.log' if original.suffix in {'.stdout','.stderr'} else '')
  add(label,rel,dest,'09_environment_history')
for rel in ['IMPLICIT_ENVIRONMENT_PROBE_RECEIPT.json','implicit_autograd_environment_probe_v1/OBSERVE_ENVIRONMENT.py','implicit_autograd_environment_probe_v1/SUPERVISOR_COMMAND.json','implicit_autograd_environment_probe_v1/SUPERVISOR_RECEIPT.json','implicit_autograd_environment_probe_v1/environment.stderr.log','implicit_autograd_environment_probe_v1/environment.stdout.log','implicit_autograd_environment_probe_v1/supervisor.stderr.log','implicit_autograd_environment_probe_v1/supervisor.stdout.log','operator_records_v1/process.stdout.log','operator_records_v1/process.stderr.log']:
 add('env_actual',rel,'environment_observation/'+rel,'09_environment_history')
for rel in ['ACTUAL_SUMMARY_V3.json','bundle_receipt.json','operator_records_v1/stdout.log','operator_records_v1/stderr.log']:
 add('actual',rel,'actual_rog_v3/'+rel,'10_actual_originals')
add('actual','REVIEW_ARTIFACTS_V3.py','independent_review/operator/REVIEW_ARTIFACTS_V3.py','11_independent_reviews')
js(P/'PUBLIC_ARTIFACT_MAP_V3.json',dict(schema='hepta.implicit-autograd-publication-artifact-map.v3',original_archive=fid(A/'implicit_ndu_public_results.zip'),archive_members=36,sidecars=2,all_crc_and_extracted_bytes_exact=True,files=artifact_map))
js(P/'SOURCE_HISTORY_IDENTITY_MAP_V3.json',dict(schema='hepta.implicit-autograd-source-history-map.v3',files=history,identical_history_dependencies_share_exact_bytes=True,scientific_executions=dict(core_v1=0,core_v2_source_review=0,qualification_v1=0,qualification_v2=0,qualification_v3=1)))
retained=[]
for label,names in [('bundle',['source.py','PACKET.json']),('actual',['implicit_ndu_public_results.zip','operator_records_v1/H_START.json','operator_records_v1/H_STATUS.json','operator_records_v1/H_READ.json'])]:
 for name in names:retained.append(dict(scope=label,relative_name=name,**fid(roots[label]/name),payload_published=False))
retained.append(dict(scope='preparation',**fid(invp),payload_published=False))
js(P/'RETAINED_ORIGINALS_V3.json',dict(schema='hepta.implicit-autograd-retained-originals.v3',files=retained,private_payloads=[],note='Raw archive and compressed source retained on ROG; every public member is mapped to exact expanded bytes.'))
js(P/'SOURCE_INVENTORY_V3.json',dict(schema='hepta.implicit-autograd-publication-source-inventory.v3',original_inventory=fid(invp),published_source_origins=[dict(path=r['source_path'],bytes=r['bytes'],sha256=r['sha256']) for r in rows],deduplicated_aliases=aliases,new_scientific_executions=0))
for name in ['PUBLIC_ARTIFACT_MAP_V3.json','SOURCE_HISTORY_IDENTITY_MAP_V3.json','RETAINED_ORIGINALS_V3.json','SOURCE_INVENTORY_V3.json']:
 add_path(P/name,name,'13_source_metadata')
save(P/'README_ZH.md',p['readme'].encode());add_path(P/'README_ZH.md','README_ZH.md','07_gradient_error_theory')
save(P/'BUILD_PUBLICATION_V3.py',p['builder'].encode());add_path(P/'BUILD_PUBLICATION_V3.py','publication_tools/BUILD_PUBLICATION_V3.py','12_publication_tools')
save(P/'INVENTORY_SOURCE_V3.py',p['inventory_source'].encode());add_path(P/'INVENTORY_SOURCE_V3.py','publication_tools/INVENTORY_SOURCE_V3.py','12_publication_tools')
add_path(OLD/'BUILD_PUBLICATION_V3.py','publication_history/prepare_v1/BUILD_PUBLICATION_V3.py','12_publication_tools')
js(P/'PUBLICATION_PREPARE_REVISION_V2.json',dict(schema='hepta.publication-preparation-revision.v2',reason='The V1 raw byte pattern scanner matched its own credential-key test literals in the assembler, not provider payload. V2 recursively validates actual JSON field values and structured credential headers in non-JSON logs; frozen scientific sources and all actual evidence remain unchanged.',prior_attempt=p['prior_attempt'],old_builder=fid(OLD/'BUILD_PUBLICATION_V3.py'),new_builder=fid(P/'BUILD_PUBLICATION_V3.py'),science_rerun=False,prior_partial_snapshot_retained=True))
add_path(P/'PUBLICATION_PREPARE_REVISION_V2.json','publication_history/PUBLICATION_PREPARE_REVISION_V2.json','13_source_metadata')
diff=''.join(difflib.unified_diff((OLD/'BUILD_PUBLICATION_V3.py').read_text().splitlines(True),p['builder'].splitlines(True),fromfile='prepare_v1/BUILD_PUBLICATION_V3.py',tofile='prepare_v2/BUILD_PUBLICATION_V3.py'))
save(P/'PUBLICATION_PREPARE_REVISION_V2.diff',diff.encode())
add_path(P/'PUBLICATION_PREPARE_REVISION_V2.diff','publication_history/PUBLICATION_PREPARE_REVISION_V2.diff','12_publication_tools')
messages=[
('01_operator_and_reference','feat(research): preserve qualified first-order implicit NDU operator'),
('02_qualification','test(research): retain frozen scalar and shared-parameter qualification'),
('03_core_source_history','chore(research): preserve unexecuted implicit operator revisions'),
('04_qualification_history_v1','test(research): preserve initial qualification source history'),
('05_qualification_history_v2','test(research): preserve intermediate qualification source history'),
('06_revision_diffs','chore(research): retain exact source-review correction diffs'),
('07_gradient_error_theory','docs(research): bound finite NDU gradient error under explicit conditions'),
('08_bounded_transport','chore(research): retain owned-process implicit qualification transport'),
('09_environment_history','chore(research): retain original cloud routing and environment observations'),
('10_actual_originals','test(research): preserve all original implicit NDU qualification results'),
('11_independent_reviews','test(research): retain independent source and actual numerical audits'),
('12_publication_tools','chore(research): retain implicit NDU evidence assembly tools'),
('13_source_metadata','chore(research): seal implicit qualification source and artifact identities')]
groups=[]
for name,message in messages:
 rr=[r for r in rows if r['group']==name];manual=sum(r['nonmechanical_lines'] for r in rr);assert rr and manual<=500,(name,manual)
 groups.append(dict(name=name,message=message,file_count=len(rr),nonmechanical_lines=manual))
for r in rows:
 raw=(D/r['relative_path']).read_bytes();assert raw==pathlib.Path(r['source_path']).read_bytes() and ident(raw)=={k:r[k] for k in ['bytes','sha256','git_blob_sha1']}
 if r['relative_path'].endswith(('.pt','.npz','.sqlite','.db','.zip')):raise AssertionError('payload outside text publication scope')
 def check_json_fields(value):
  if isinstance(value,dict):
   for key,v in value.items():
    if key.lower() in {'lease_key','kernel_id','session_key','api_key','access_token','refresh_token','authorization'}:
     assert v in (None,'',False,[],{}),(r['relative_path'],'nonempty private provider field',key)
    check_json_fields(v)
  elif isinstance(value,list):
   for v in value:check_json_fields(v)
 try:obj=json.loads(raw)
 except (ValueError,UnicodeError):obj=None
 if obj is not None:check_json_fields(obj)
 elif r['relative_path'].endswith('.log'):
  assert not re.search(rb'(?im)^\s*(?:authorization|api[_-]key|session[_-]key|lease[_-]key)\s*[:=]\s*(?!null)[^\s]+',raw),(r['relative_path'],'private provider log field')
head=subprocess.check_output(['git','-C',str(PUB),'rev-parse','refs/remotes/origin/main'],text=True).strip()
assert not subprocess.check_output(['git','-C',str(PUB),'ls-tree','-r','--name-only',head,'--',CAN],text=True).strip()
manifest=dict(schema='hepta.publication-manifest.v1',source_directory=str(D),destination_directory='',canonical_research_directory=CAN,required_base_main=head,files=rows,file_count=len(rows),total_bytes=sum(r['bytes'] for r in rows),groups=groups,manifest_self_group='13_source_metadata',expected_existing_git_blobs={},publication_preconditions={'all_paths':'absent'},private_payload_files=[],scientific_executions_added_by_publication=0,actual_source_count=6,transport_packet_count=13,public_archive_member_count=36,public_sidecar_count=2,artifact_map=CAN+'/PUBLIC_ARTIFACT_MAP_V3.json',history_map=CAN+'/SOURCE_HISTORY_IDENTITY_MAP_V3.json',readme=fid(P/'README_ZH.md'))
mp=D/CAN/'PUBLICATION_MANIFEST_V3.json';js(mp,manifest)
assert {q.relative_to(D).as_posix() for q in D.rglob('*') if q.is_file()}==destinations|{mp.relative_to(D).as_posix()}
result=dict(all_passed=True,manifest=fid(mp),readme=fid(D/CAN/'README_ZH.md'),file_count=len(rows),total_bytes=manifest['total_bytes'],groups=groups,original_members_exact=36,sidecars_exact=2,source_history_originals_exact=len(history),scientific_runs=0,git_mutations=0)
js(P/'PREPARE_RECEIPT_V3.json',result);print(json.dumps(result,ensure_ascii=False))
