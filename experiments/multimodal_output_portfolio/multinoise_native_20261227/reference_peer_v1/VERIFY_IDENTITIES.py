from pathlib import Path
import json, hashlib, re, zipfile, io
P=Path('/workspace/scratch/29c21622cfa1/runtime_hia_multinoise_native_reference_v1')
checks=[]; files=[]
def ck(label,ok,**info):
 checks.append(dict(check=label,passed=bool(ok),**info))
 if not ok: raise ValueError(label)
def ident(p):
 b=p.read_bytes()
 return b,dict(name=str(p.relative_to(P)),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
b,pi=ident(P/'SOURCE_PACKET.json')
ck('packet_exact_identity',len(b)==108945 and pi['sha256']=='34759eba7b50550632e9430ce4f636263fb8a0fc0e92a46a713b0174dd3923b2',**pi)
packet=json.loads(b)
ck('packet_source_only_counts',all(packet[k]==0 for k in ['Rust_compiler_calls','candidate_numeric_executions','test_executions']))
rows=packet['files']
ck('packet_15_unique_paths',len(rows)==15 and len({r['name'] for r in rows})==15)
for r in rows:
 b,x=ident(P/r['name'])
 ck('packet_member_identity:'+r['name'],x['bytes']==r['bytes'] and x['sha256']==r['sha256'],**x)
 ck('packet_member_raw_text:'+r['name'],b==r['text'].encode('utf-8'))
 files.append(x)
source=json.loads((P/'source/SOURCE_MANIFEST.json').read_bytes())
executor=json.loads((P/'execution/EXECUTOR_MANIFEST.json').read_bytes())
byname={r['name']:r for r in files}
for prefix,mf,count in [('source',source,11),('execution',executor,2)]:
 ck(prefix+'_manifest_count',len(mf['files'])==count)
 ck(prefix+'_manifest_unique',len({r['name'] for r in mf['files']})==count)
 for r in mf['files']:
  n=prefix+'/'+r['name'];v=byname[n]
  ck('manifest_member:'+n,r['bytes']==v['bytes'] and r['sha256']==v['sha256'])
 ck(prefix+'_all_direct_files_listed',set(x['name'] for x in files if x['name'].startswith(prefix+'/'))=={prefix+'/'+r['name'] for r in mf['files']}|{prefix+('/SOURCE_MANIFEST.json' if prefix=='source' else '/EXECUTOR_MANIFEST.json')})
ck('profile_manifest_pin',source['profile_sha256']==byname['source/PROFILE.json']['sha256'])
for key in ['source_manifest','executor_manifest']:
 r=packet[key];v=byname[r['name']]
 ck('packet_'+key,r==v)
meta={}
for n in ['metadata/NORMAL_COMPILE.template.json','metadata/PUBLICATION.template.json','metadata/COMPILE_AUTHORIZATION.template.json','execution/COMPILE_PLAN.json','source/TEST_MATRIX.json','HANDOFF.json','API_MAP.json','SOURCE_PARENT_PINS.json']:
 b,x=ident(P/n);meta[n]=json.loads(b);files.append(x)
request=meta['metadata/NORMAL_COMPILE.template.json'];plan=meta['execution/COMPILE_PLAN.json'];pub=meta['metadata/PUBLICATION.template.json'];auth=meta['metadata/COMPILE_AUTHORIZATION.template.json'];tm=meta['source/TEST_MATRIX.json']
expectedargs=['-I','-B',plan['fixed_root']+'/execution/COMPILE_ONLY.py','--source-sha',byname['source/SOURCE_MANIFEST.json']['sha256'],'--executor-sha',byname['execution/EXECUTOR_MANIFEST.json']['sha256'],'--publication-sha','ROOT_ACTUAL_PUBLICATION_SHA256','--authorization-sha','ROOT_ACTUAL_AUTHORIZATION_SHA256','--commit','ROOT_ACTUAL_40HEX_COMMIT']
ck('request_exact_args',request['args']==expectedargs)
ck('request_fixed_root',request['cwd']==plan['fixed_root'])
ck('request_interpreter',request['executable']==plan['runtime_dependencies']['python']['path'])
ck('request_normal_resources',request['host']==plan['normal']['host']=='rog' and request['timeout_seconds']==plan['normal']['wall_seconds']==240 and request['cpu_quota_percent']==plan['normal']['cpu_quota_percent']==100 and request['memory_max_bytes']==plan['normal']['memory_max_bytes']==1073741824 and request['nice']==plan['normal']['nice']==15)
ck('request_fixed_key',request['idempotency_key']=='ndu-multinoise-native-compile-only-29c21622-20261226-v1')
ck('publication_all_15_exact',pub['files']==rows if False else pub['files']==[{k:r[k] for k in ['bytes','name','sha256']} for r in rows])
ck('publication_not_yet_actual',pub['publication_verified'] is False and pub['commit']=='ROOT_ACTUAL_40HEX_COMMIT' and pub['tree']=='ROOT_ACTUAL_40HEX_TREE')
ck('publication_fixed_once',pub['authorize_once']==plan['output']=='first_compile_v1')
ck('authorization_exact_no_science',auth=={'automatic_retry':False,'candidate_execution_authorized':False,'compile_only_authorized':False,'executor_manifest_sha256':byname['execution/EXECUTOR_MANIFEST.json']['sha256'],'model_native_test_calls':0,'schema':'ndu.multinoise.native-compile-authorization.v1','source_manifest_sha256':byname['source/SOURCE_MANIFEST.json']['sha256']})
ck('plan_cpu_inheritance',plan['outer']['CPU_soft_hard']==[30,200] and [c['CPU_soft_hard'] for c in plan['sequential_children']]==[[5,10],[75,90],[75,90]] and max(c['CPU_soft_hard'][1] for c in plan['sequential_children'])<=plan['outer']['CPU_soft_hard'][1])
ck('plan_zero_science',plan['scientific_or_test_calls']==0 and plan['normal']['automatic_retry'] is False)
testsrc=(P/'source/rust/tests.rs').read_text()
declared_tests=re.findall(r'#\[test\]\s*fn\s+(q\d\d_[a-zA-Z0-9_]+)\s*\(',testsrc)
ck('sixteen_test_functions_match_matrix',len(declared_tests)==16 and set(declared_tests)=={g['rust_test'] for g in tm['groups']} and tm['group_count']==16,tests=declared_tests)
ck('planned_successful_forward_count',sum(g['successful_forward_calls_if_all_pass'] for g in tm['groups'])==tm['successful_forward_calls_if_all_pass']==88)
ck('planned_successful_vjp_count',sum(g['successful_vjp_calls_if_all_pass'] for g in tm['groups'])==tm['successful_vjp_calls_if_all_pass']==17)
ck('planned_FD_count',tm['coordinate_FD']['risk_kinds']*tm['coordinate_FD']['slots_each']*tm['coordinate_FD']['steps_each']==tm['coordinate_FD']['comparisons']==32 and tm['coordinate_FD']['fresh_perturbed_forwards']==64 and tm['coordinate_FD']['h_varied'] is False)
ck('planned_three_rejected_seed_attempts',tm['additional_seed_rejected_vjp_attempts']==3)
for n in ['metadata/OPERATOR_INSTRUCTIONS.json','source/README_ZH.md','source/PROFILE.json','source/PROTOCOL_ADDENDUM.json','SOURCE_REVIEW.json','STATIC_SOURCE_CHECKS.json']:
 b,x=ident(P/n)
 if not any(r['name']==x['name'] for r in files):files.append(x)
zb,zident=ident(P/'NATIVE_REFERENCE_SOURCE_V1.zip')
ck('source_archive_identity',len(zb)==101376 and zident['sha256']=='c1fbb1a26c3ce8d3e6b0ae0eef7fee835e9af65066ea53d3bfc1c6c842090f69',**zident)
zf=zipfile.ZipFile(io.BytesIO(zb))
ck('source_archive_29_members',len(zf.infolist())==29 and len({r.filename for r in zf.infolist()})==29)
archive_rows=[]
for zi in zf.infolist():
 data=zf.read(zi)
 x=dict(name=zi.filename,bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
 archive_rows.append(x)
 ck('source_archive_exact_local:'+zi.filename,zi.file_size==len(data) and (P/zi.filename).read_bytes()==data)
ck('source_archive_contains_all_15',set(byname).issubset({r['name'] for r in archive_rows}))
print(json.dumps({'schema':'repo-audit.multinoise-native-reference.static-identities.v1','passed':True,'check_count':len(checks),'checks':checks,'reviewed_file_identities':files,'source_archive_members':archive_rows,'candidate_imports':0,'rust_compiler_invocations':0,'candidate_numerical_invocations':0,'test_invocations':0,'remote_tool_calls':0,'scope':'Read original metadata, text bytes and small source archive only. Planned numerical counts are not executed results.'},ensure_ascii=False,indent=2))
