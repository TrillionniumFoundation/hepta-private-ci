import hashlib,json,pathlib,sys
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
S=C/'hcsn_run_cpu_failure_evidence_source_v1';E=C/'execution/hcsn_run_cpu_failure_fixture_v1';I=C/'hcsn_run_cpu_failure_integration_v1';PRE=C/'hcsn_run_cpu_failure_publication_preparation_v1'
OUT=C/'hcsn_run_cpu_failure_publication_v1';CAN='research/ndu_portfolio_continuation_20261229/hcsn_run_cpu_failure_evidence_v1';TARGET='tools/hcsn/qualification_20261229/run_cpu.py'
req=json.load(sys.stdin);assert not OUT.exists();OUT.mkdir()
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),lines=len(b.splitlines()))
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def js(p,v):put(p,(json.dumps(v,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode())
def file_id(p):return dict(path=str(p),**ident(p.read_bytes()))
assert file_id(S/'SOURCE_CANDIDATE_V1.json')['sha256']=='009e269b418978e58074ffffa2e58075e030db2a31befe6666316de5705ac53b'
candidate=json.loads((S/'SOURCE_CANDIDATE_V1.json').read_bytes())
for row in candidate['files']:
 a=file_id(pathlib.Path(row['path']));assert all(a[k]==row[k] for k in ('bytes','sha256'))
actual=json.loads((E/'RESULT.json').read_bytes());assert actual['passed'] and actual['fixture_count']==17 and actual['exit_code']==0
assert file_id(E/'RESULT.json')['sha256']=='82da05b5ecb55226377382a9673983251dc3c33f74e6ee9865917e0182323057'
integration=json.loads((I/'INTEGRATION_RECEIPT.json').read_bytes());assert integration['passed'] and integration['changed_tracked_files']==[TARGET]
assert file_id(I/'INTEGRATION_RECEIPT.json')['sha256']=='17a814649bbf046b0a1e9c1bdcff312e13084603d495fb6a69d87b7d0fca0349'
assert (I/'repo'/TARGET).read_bytes()==(S/'candidate/run_cpu.py').read_bytes()
put(OUT/'GENERATED_README_ZH.md',req['readme'].encode());put(OUT/'ASSEMBLY_WRAPPER.py',req['builder'].encode())
rows=[]
groups=[
dict(name='01_production_and_fixtures',message='fix(hcsn): retain partial CPU qualification evidence on failure'),
dict(name='02_protocol_and_readout',message='docs(hcsn): document CPU failure evidence fixtures and limits'),
dict(name='03_execution_and_assembly',message='chore(research): retain bounded run_cpu fixture and integration wrappers'),
dict(name='04_source_history',message='chore(research): preserve pinned CPU qualification source history'),
dict(name='05_actual_evidence',message='test(research): preserve all 17 CPU failure fixture results'),
dict(name='06_identity_metadata',message='chore(research): seal CPU failure fix source and publication identities')]
def add(src,rel,group,mechanical=False,changed_lines=None):
 src=pathlib.Path(src);assert src.is_file() and not src.is_symlink();data=src.read_bytes();dst=OUT/rel;put(dst,data)
 row=dict(relative_path=rel,source_path=str(src),original_path=str(src),snapshot_path=str(dst),**ident(data),group=group,publication_precondition='absent',nonmechanical_lines=0 if mechanical else (changed_lines if changed_lines is not None else len(data.splitlines())))
 if rel==TARGET:row['publication_precondition']=dict(kind='matches_exact_prior_blob',retained_prior_source=str(S/'original/run_cpu.py'),bytes=7641,sha256='166b2feebc6f53c9d1f50c02b245d372bfb594ba1a33d7ac8d0a521ca8ca6ffc')
 rows.append(row)
def radd(src,rel,group,**kw):add(src,CAN+'/'+rel,group,**kw)
add(I/'repo'/TARGET,TARGET,'01_production_and_fixtures',changed_lines=183)
radd(S/'test_run_cpu_failures.py','fixture_run_cpu_failures.py','01_production_and_fixtures')
radd(S/'PROTOCOL_V1_ZH.md','PROTOCOL_V1_ZH.md','02_protocol_and_readout')
radd(OUT/'GENERATED_README_ZH.md','README_ZH.md','02_protocol_and_readout')
radd(E/'EXECUTION_WRAPPER.py','actual/EXECUTION_WRAPPER.py','03_execution_and_assembly')
radd(I/'INTEGRATION_WRAPPER.py','integration/INTEGRATION_WRAPPER.py','03_execution_and_assembly')
radd(OUT/'ASSEMBLY_WRAPPER.py','assembly/ASSEMBLY_WRAPPER.py','03_execution_and_assembly')
for src,dst in [('original/run_cpu.py','original_run_cpu.py'),('original/renewal_inputs.py','original_renewal_inputs.py'),('original/AGENTS.md','BASE_AGENTS.md'),('REVISION_V1.patch','REVISION_V1.patch')]:
 radd(S/src,'source_history/'+dst,'04_source_history',mechanical=True)
for name in ('RESULT.json','INVOCATION.json','RESOURCES.json','stdout.log','stderr.log'):
 radd(E/name,'actual/'+name,'05_actual_evidence',mechanical=True)
radd(PRE/'FIXTURE_STATUS.json','actual/AUTHORITATIVE_STATUS.json','05_actual_evidence',mechanical=True)
radd(I/'INTEGRATION_RECEIPT.json','integration/INTEGRATION_RECEIPT.json','05_actual_evidence',mechanical=True)
radd(I/'INTEGRATION.diff','integration/INTEGRATION.diff','05_actual_evidence',mechanical=True)
for name in ('just-fmt.stdout.log','just-fmt.stderr.log'):
 radd(I/'command_logs'/name,'integration/'+name,'05_actual_evidence',mechanical=True)
for name in ('SOURCE_CANDIDATE_V1.json','STATIC_IDENTITY_CHECKS_V1.json'):
 radd(S/name,'metadata/'+name,'06_identity_metadata',mechanical=True)
radd(PRE/'PREFLIGHT.json','metadata/INITIAL_PUBLICATION_PREFLIGHT.json','06_identity_metadata',mechanical=True)
identity_map=dict(schema='hepta.run-cpu-failure.source-map.v1',original_source_candidate=file_id(S/'SOURCE_CANDIDATE_V1.json'),eight_reviewed_source_files=candidate['files'],production_target=TARGET,fixture_renamed_without_byte_changes=dict(original='test_run_cpu_failures.py',published=CAN+'/fixture_run_cpu_failures.py',reason='Explicit CLI fixture; not automatic test discovery.'),all_frozen_source_bytes_unchanged=True,actual_test_count=17,scientific_entrypoints_executed=0,integration_receipt=file_id(I/'INTEGRATION_RECEIPT.json'),source_history_is_exact_prior_repository_material=True,original_h_start_receipt_retained=file_id(PRE/'FIXTURE_START.json'))
js(OUT/'SOURCE_IDENTITY_MAP.json',identity_map)
radd(OUT/'SOURCE_IDENTITY_MAP.json','metadata/SOURCE_IDENTITY_MAP.json','06_identity_metadata',mechanical=True)
assert len({r['relative_path'] for r in rows})==len(rows)
for g in groups:
 files=[r for r in rows if r['group']==g['name']];g.update(file_count=len(files),nonmechanical_lines=sum(r['nonmechanical_lines'] for r in files),paths=[r['relative_path'] for r in files]);assert g['nonmechanical_lines']<=500,g
manifest=dict(schema='hepta.publication-manifest.v1',source_directory=str(OUT),canonical_research_directory=CAN,destination_directory='',file_count=len(rows),files=rows,groups=groups,manifest_self_group='06_identity_metadata',expected_existing_git_blobs={TARGET:'3059b6d04504cf6063a60d76027182a98408ce32'},actual_fixture_result=file_id(E/'RESULT.json'),integration_receipt=file_id(I/'INTEGRATION_RECEIPT.json'),private_payloads=[],repeated_scientific_execution=False)
mp=OUT/CAN/'PUBLICATION_MANIFEST_V1.json';js(mp,manifest)
for row in rows:
 a=file_id(pathlib.Path(row['source_path']));b=file_id(pathlib.Path(row['snapshot_path']));assert all(a[k]==b[k]==row[k] for k in ('bytes','sha256','git_blob_sha1'))
canonical={p.relative_to(OUT).as_posix() for p in (OUT/CAN).rglob('*') if p.is_file()};expected={r['relative_path'] for r in rows if r['relative_path'].startswith(CAN+'/')}|{mp.relative_to(OUT).as_posix()};assert canonical==expected
receipt=dict(passed=True,manifest=file_id(mp),source_directory=str(OUT),files=len(rows),total_bytes=sum(r['bytes'] for r in rows),groups=[{k:v for k,v in g.items() if k!='paths'} for g in groups],fixture_result=file_id(E/'RESULT.json'),readme=file_id(OUT/CAN/'README_ZH.md'),science_rerun=False)
js(OUT/'PREPARE_RECEIPT.json',receipt);print(json.dumps(receipt,sort_keys=True))
