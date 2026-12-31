import hashlib,json,pathlib,subprocess,sys,zipfile
payload=json.load(sys.stdin)
CONT=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
PUB=CONT.parent/'publication-main-20261229-v4'
PREP=CONT/'four_ndu_publication_preparation_v1'
SNAP=CONT/'four_ndu_publication_snapshot_v2'
CAN='research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1'
A=CONT/'execution/four_modal_ndu_joint_actual_rog_v1'
R=A/'public_review'
B=CONT/'execution/four_modal_ndu_joint_bundle_v1'
T=CONT/'four_modal_ndu_joint_transport_v1_source'
N=CONT/'natural_inputs/four_modal_ndu_joint_actual_review_v1'
def ident(data):
 return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'git_blob_sha1':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()}
def fid(path):return dict(path=str(path),**ident(pathlib.Path(path).read_bytes()))
def save(path,data):
 path=pathlib.Path(path)
 if path.exists():assert path.read_bytes()==data,str(path)
 else:
  path.parent.mkdir(parents=True,exist_ok=True)
  with path.open('xb') as f:f.write(data)
def jsave(path,data):save(path,(json.dumps(data,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode())
assert not SNAP.exists()
assert fid(PREP/'INVENTORY_V1.json')['sha256']=='e6a91f2be960aa6473a41bf767695c75eee4b2f279bd15428534e2f684788690'
inventory=json.loads((PREP/'INVENTORY_V1.json').read_text())
assert len(inventory['public_files'])==121 and inventory['raw_public_zip_members']==119
science_freeze_path=CONT/'four_modal_ndu_joint_v1_qualification_source/SOURCE_FREEZE_V1.json'
assert fid(science_freeze_path)['sha256']=='bd237009b1c0d552080c0d95e118901d81063a76a41a9c0e1b876017c9e1bada'
science=json.loads(science_freeze_path.read_text())
parent_path=B/'private_inputs/prereq_functional_source_freeze'
parent=json.loads(parent_path.read_text())
assert fid(parent_path)['sha256']=='1f5b0bc7635cbaa351f1bd936c489d1938aebf114d2917446dfeb2a68c6fb8c5'
assert len(science['files'])==57 and len(parent['files'])==40
assert all(science['files'].get(k)==v for k,v in parent['files'].items())
for row in inventory['public_files']:
 source=pathlib.Path(row['path']);got=fid(source)
 assert got['bytes']==row['bytes'] and got['sha256']==row['sha256'] and got['git_blob_sha1']==row['git_blob_sha1'],str(source)
assert fid(N/'READOUT_ZH.md')['sha256']=='09a7100fc58a73a5a4346732b77663f0e3a58a05e2363c77e212189d325f8983'
assert fid(N/'INDEPENDENT_REVIEW_V1.json')['sha256']=='702887c8c246e8df7e89a7b9f9cc04cc1051eda66b6479fe100f993494b5bb19'
assert fid(N/'ACTUAL_PUBLIC_AUDIT_V1.json')['sha256']=='de42a385ee668dc0fac05f9a9eaa0e1d1b88a16e0dabf5c7336c3b05048f8e05'
assert fid(N/'audit_actual.py')['sha256']=='0b852636af6db458da844be29f9e4520a8cb18499b9688c92372eb36dfe9f724'
SNAP.mkdir();rows=[];seen=set();member_map=[]
def add(source,relative,group,nonmechanical=None,note=None):
 source=pathlib.Path(source);rel=CAN+'/'+str(relative)
 assert source.is_file() and not source.is_symlink(),str(source)
 assert rel not in seen and '..' not in pathlib.Path(rel).parts,rel
 assert pathlib.Path(relative).suffix in {'.py','.md','.json','.jsonl','.log','.txt','.tsv','.patch','.diff'},str(relative)
 if not source.suffix:assert source==parent_path and relative=='source_review/INHERITED_FUNCTIONAL_SOURCE_FREEZE.json'
 data=source.read_bytes();seen.add(rel)
 target=SNAP/rel;save(target,data)
 lines=len(data.splitlines())
 count=lines if source.suffix in {'.py','.md','.patch','.diff'} else 0
 if nonmechanical is not None:count=nonmechanical
 row=dict(relative_path=rel,source_path=str(source),original_path=str(source),snapshot_path=str(target),group=group,lines=lines,nonmechanical_lines=count,publication_precondition='absent',**ident(data))
 if note:row['line_count_note']=note
 rows.append(row);return row
stage_prefix=CAN+'/'
py_groups={
 '__init__.py':'controller','controller.py':'controller','controller_state.py':'controller',
 'native.py':'native_and_portfolio','portfolio.py':'native_and_portfolio','qualified_tail_codec.py':'native_and_portfolio',
 'qualification_child.py':'qualification_children','qualification_common.py':'qualification_children',
 'qualification_fault.py':'qualification_full','qualification_full.py':'qualification_full','qualification_inputs.py':'qualification_full',
 'qualification_mutants.py':'qualification_rejections','qualify_ndu_joint.py':'qualification_rejections'}
packet_count=0
for old in inventory['public_files']:
 rel=old['public_review_relative_path'];source=pathlib.Path(old['path'])
 if rel.startswith('sources/'):
  name=rel[len('sources/'):];packet_count+=1;destination='frozen_repo/'+name
  if name in parent['files']:
   row=add(source,destination,'inherited_sources',0,'Exact mechanical snapshot of one of the 40 previously qualified functional-source dependencies; identity verified against retained parent freeze.')
  elif name in science['files']:
   assert name.startswith(stage_prefix),name
   base=pathlib.Path(name).name
   group=py_groups[base] if base.endswith('.py') else ('theory' if base.endswith('.md') else 'source_metadata')
   row=add(source,destination,group)
  else:
   assert name.startswith(stage_prefix),name
   base=pathlib.Path(name).name
   group=({'TRANSPORT_DRIVER.py':'transport_execution','PUBLIC_ENTRY_TEMPLATE.py':'transport_execution','TRANSPORT_PROTOCOL_V1_ZH.md':'transport_execution','BUILD_BUNDLE.py':'transport_builder','completion_control_supervisor_v1.py':'transport_builder'}.get(base,'source_metadata'))
   row=add(source,destination,group)
 else:
  row=add(source,'actual_rog_v1/'+rel,'actual_originals')
 member_map.append(dict(original_public_member=rel,repository_path=row['relative_path'],bytes=row['bytes'],sha256=row['sha256']))
assert packet_count==72
for name in ['QUALIFICATION_CANDIDATE_V1.json','SOURCE_LOCATIONS_V1.json']:
 add(CONT/'four_modal_ndu_joint_v1_qualification_source'/name,'source_review/'+name,'source_metadata')
add(CONT/'root_ndu_qualification_review_v1/REVIEW.json','source_review/ROOT_QUALIFICATION_SOURCE_REVIEW_V1.json','source_metadata')
add(parent_path,'source_review/INHERITED_FUNCTIONAL_SOURCE_FREEZE.json','source_metadata')
add(T/'TRANSPORT_SOURCE_CANDIDATE_V1.json','transport_preparation/TRANSPORT_SOURCE_CANDIDATE_V1.json','source_metadata')
add(T/'TRANSPORT_DERIVATION_V1.patch','transport_preparation/TRANSPORT_DERIVATION_V1.patch','source_metadata',0,'Exact historical transport derivation diff; current driver, builder, entry and supervisor are separately counted as source.')
for name in ['CANDIDATE.json','EXECUTION_PREFLIGHT_V1.json','ROG_INVOCATION_V1.json','SOURCE_FREEZE.json','ISOLATED_INPUT_INDEX.json','UNSUBMITTED_PRIVATE_INPUT_MANIFEST.json']:
 add(B/name,'transport_preparation/'+name,'source_metadata')
add(CONT/'execution/four_ndu_joint_environment_v1/TORCH_BUILD_OBSERVATION.json','environment/TORCH_BUILD_OBSERVATION.json','source_metadata')
add(CONT/'execution/four_ndu_joint_route_v1/SAFE_PROVIDER_OBSERVATIONS.json','routing/SAFE_PROVIDER_OBSERVATIONS.json','source_metadata')
for name in ['ACTUAL_PUBLIC_AUDIT_V1.json','INDEPENDENT_REVIEW_V1.json','audit_actual.py']:
 add(N/name,'independent_review/'+name,'independent_review')
for name in ['INVENTORY_QUERY_FAILURE_V1.json','query_details_v1.py','query_inventory_v1.py','query_inventory_v2.py']:
 add(N/name,'history/independent_reader/'+name,'reader_history')
add(A/'REVIEW_ARTIFACTS_V1.py','operator_review/REVIEW_ARTIFACTS_V1.py','operator_review')
add(A/'ACTUAL_SUMMARY_V1.json','history/operator/ACTUAL_SUMMARY_V1.json','source_metadata')
add(PREP/'INVENTORY_V1.json','history/INITIAL_PUBLICATION_INVENTORY_V1.json','source_metadata')
add(N/'READOUT_ZH.md','README_ZH.md','theory')
layout='''# 公开归档布局与保留范围

本目录只整理已经完成的一次科学执行及只读复核，没有新增模型、原生求解或训练。

- README_ZH.md 是独立审阅后的结果说明，保留 TAIL=false、coverage=false、video=0。
- frozen_repo/ 保持 57 科学源的原 repository 相对层级；其 40 项历史依赖逐字对照父 freeze。科学与运输共 72 包内成员只复制一次。
- actual_rog_v1/ 保留全部非源码公开原件和两个安全 operator sidecar；原公共 ZIP 的 119 成员映射逐项列在 PUBLIC_ARTIFACT_MAP_V1.json。
- independent_review/ 保留原始只读核验源码、727 项一致性审阅和原数值审计结果。
- history/ 保留最初 inventory reader 错误和更正、发布清单尚未审阅时的原 inventory，以及早期 operator 摘要。
- 早期 ACTUAL_SUMMARY_V1.json 中若干 null 来自读取不存在的顶层字段。它不替代完整 QUALIFICATION.json 的 failed_setup 记录；未知失败工作 W/U 的 null 与实际零模型调用是不同字段。此历史摘要未被改写。
- transport_preparation/ 中原 source-only 标记、未提交的私有 manifest 和源位置保持原字节，不能被当作另一次云准入或实际执行。
- 原三份 ZIP、私有输入、权重、SQLite、Tensor 和原生 ELF 留在 ROG。RETAINED_ARTIFACT_IDENTITIES_V1.json 仅记录身份，不含这些载荷。

冻结原完整资格、原错误和不利结果均保留。此包不是四份输出或实际 TAIL 恢复的证明；完整 setup 对照属于独立后续阶段。
'''
save(PREP/'PUBLICATION_LAYOUT_ZH.md',layout.encode())
add(PREP/'PUBLICATION_LAYOUT_ZH.md','PUBLICATION_LAYOUT_ZH.md','theory')
retained=[]
for p in sorted((A/'four_modal_ndu_joint_work/private_archives').glob('*.zip')):
 with zipfile.ZipFile(p) as z:
  names=z.namelist();assert len(names)==len(set(names))
 retained.append(dict(**fid(p),member_count=len(names),published=False,retention='Exact original retained on authorized ROG; private archive contents not extracted by this publication builder.'))
assert len(retained)==3
for p in [B/'source.py',B/'PACKET.json',B/'private_inputs/prereq_native_binary']:
 retained.append(dict(**fid(p),published=False,retention='Exact retained input/transport original; no payload duplicated in Git.'))
jsave(PREP/'RETAINED_ARTIFACT_IDENTITIES_V1.json',{'schema':'hepta.four-ndu-retained-artifacts.v1','artifacts':retained,'private_archive_content_read':False,'scientific_reexecution':False})
add(PREP/'RETAINED_ARTIFACT_IDENTITIES_V1.json','RETAINED_ARTIFACT_IDENTITIES_V1.json','source_metadata')
jsave(PREP/'PUBLIC_ARTIFACT_MAP_V1.json',{'schema':'hepta.four-ndu-public-member-map.v1','original_public_zip_member_count':119,'safe_sidecar_count':2,'packet_source_count':72,'files':member_map})
add(PREP/'PUBLIC_ARTIFACT_MAP_V1.json','PUBLIC_ARTIFACT_MAP_V1.json','source_metadata')
history=PREP/'history/publication_builder_v1';history.mkdir(parents=True,exist_ok=True)
save(history/'BUILD_PUBLICATION_SNAPSHOT_V1.py',payload['old_builder_source'].encode())
save(history/'stderr.log',payload['old_stderr'].encode())
jsave(history/'AUTHORITATIVE_STATUS_PRIVATE.json',payload['old_status'])
safe_failure={'schema':'hepta.four-ndu-publication-builder-failure.v1','job_id':payload['old_status']['job_id'],'state':payload['old_status']['state'],'exit_code':payload['old_status']['exit_code'],'failed_check':'source filename extension whitelist rejected already JSON-parsed and identity-frozen public parent source manifest stored with no suffix','science_runs':0,'git_commits':0,'partial_snapshot_preserved':str(CONT/'four_ndu_publication_snapshot_v1'),'stderr':fid(history/'stderr.log'),'revision':'Require approved target suffix; exactly one suffixless source is accepted only at the pinned parent source-freeze path with SHA 1f5b0bc7 and destination INHERITED_FUNCTIONAL_SOURCE_FREEZE.json.'}
jsave(history/'FAILURE_RECEIPT_V1.json',safe_failure)
for name in ['BUILD_PUBLICATION_SNAPSHOT_V1.py','stderr.log','FAILURE_RECEIPT_V1.json']:
 add(history/name,'history/publication_builder_v1/'+name,'publication_tools')
save(PREP/'BUILD_PUBLICATION_SNAPSHOT_V2.py',payload['builder_source'].encode())
add(PREP/'BUILD_PUBLICATION_SNAPSHOT_V2.py','publication_tools/BUILD_PUBLICATION_SNAPSHOT_V2.py','publication_tools')
definitions=[
 ('inherited_sources','chore(research): retain exact qualified four-process dependencies'),
 ('controller','feat(research): join NDU plans to durable controller state'),
 ('native_and_portfolio','feat(research): bind native NDU and portfolio admission'),
 ('qualification_children','test(research): freeze NDU model path qualification'),
 ('qualification_full','test(research): retain crash and paid failure qualification'),
 ('qualification_rejections','test(research): freeze NDU rejection and entry checks'),
 ('theory','docs(research): explain actual NDU service and uncovered tail branch'),
 ('transport_execution','chore(research): preserve bounded actual NDU transport'),
 ('transport_builder','chore(research): retain NDU bundle and subreaper sources'),
 ('actual_originals','test(research): retain full original three-launch NDU evidence'),
 ('independent_review','test(research): retain independent NDU artifact audit'),
 ('reader_history','test(research): preserve readonly inventory failure and correction'),
 ('operator_review','chore(research): retain NDU collection checks'),
 ('publication_tools','chore(research): retain exact NDU publication assembler'),
 ('source_metadata','chore(research): seal NDU source and artifact identities')]
assert set(r['group'] for r in rows)==set(k for k,_ in definitions)
groups=[]
for name,message in definitions:
 rr=[r for r in rows if r['group']==name];count=sum(r['nonmechanical_lines'] for r in rr)
 assert count<=500,(name,count)
 groups.append(dict(name=name,message=message,file_count=len(rr),nonmechanical_lines=count))
head=subprocess.check_output(['git','-C',str(PUB),'rev-parse','HEAD'],text=True).strip()
existing=subprocess.check_output(['git','-C',str(PUB),'ls-tree','-r','--name-only',head,'--',CAN],text=True).splitlines()
assert not existing
manifest={'schema':'hepta.publication-manifest.v1','source_directory':str(SNAP),'destination_directory':'','canonical_research_directory':CAN,'required_base_main':head,'file_count':len(rows),'total_bytes':sum(r['bytes'] for r in rows),'files':rows,'groups':groups,'manifest_self_group':'source_metadata','expected_existing_git_blobs':{},'publication_preconditions':{'all_paths':'absent'},'original_public_member_count':119,'original_public_all_preserved':True,'public_member_map':CAN+'/PUBLIC_ARTIFACT_MAP_V1.json','packet_source_count':72,'science_source_count':57,'mechanical_inherited_source_count':40,'boundary_flags':inventory['boundary_flags'],'qualification':fid(R/'results/QUALIFICATION.json'),'independent_review':fid(N/'INDEPENDENT_REVIEW_V1.json'),'private_payload_files':[],'scientific_reexecution':False}
mp=SNAP/CAN/'PUBLICATION_MANIFEST_V2.json';jsave(mp,manifest)
expected={r['relative_path'] for r in rows}|{str(mp.relative_to(SNAP))}
assert expected=={str(p.relative_to(SNAP)) for p in SNAP.rglob('*') if p.is_file()}
for r in rows:
 b=(SNAP/r['relative_path']).read_bytes();assert b==pathlib.Path(r['source_path']).read_bytes()
 assert ident(b)=={k:r[k] for k in ('bytes','sha256','git_blob_sha1')}
receipt={'schema':'hepta.four-ndu-publication-prepare.v1','all_passed':True,'snapshot':str(SNAP),'manifest':fid(mp),'readme':fid(SNAP/CAN/'README_ZH.md'),'files_excluding_manifest':len(rows),'files_including_manifest':len(rows)+1,'bytes_excluding_manifest':manifest['total_bytes'],'groups':groups,'public_source_snapshot_count':72,'all_original_119_public_members_preserved':True,'scientific_reexecutions':0,'git_mutations':0,'base_main_observed':head,'awaiting_final_root_publication_review':True}
jsave(PREP/'PREPARE_RECEIPT_V2.json',receipt)
print(json.dumps(receipt,ensure_ascii=False,sort_keys=True))
