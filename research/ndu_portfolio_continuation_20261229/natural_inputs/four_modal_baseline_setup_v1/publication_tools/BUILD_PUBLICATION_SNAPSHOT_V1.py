import hashlib,json,pathlib,subprocess,sys,zipfile
payload=json.load(sys.stdin)
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
PREP=C/'four_modal_baseline_publication_preparation_v1';SNAP=C/'four_modal_baseline_publication_v1'
CAN='research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1'
A=C/'execution/four_modal_baseline_setup_actual_rog_v1';R=A/'public_review';B=C/'execution/four_modal_baseline_setup_bundle_v1'
S=C/'four_modal_baseline_setup_source_v1';T=C/'four_modal_baseline_setup_transport_v1_source';N=C/'natural_inputs/four_modal_baseline_actual_review_v1'
PUB=C.parent/'publication-main-20261229-v4'
def identity(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def fid(p):return dict(path=str(p),**identity(pathlib.Path(p).read_bytes()))
def save(p,b):
 p=pathlib.Path(p)
 if p.exists():assert p.read_bytes()==b,str(p)
 else:
  p.parent.mkdir(parents=True,exist_ok=True)
  with p.open('xb') as f:f.write(b)
def js(p,x):save(p,(json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode())
assert not SNAP.exists()
assert fid(PREP/'INVENTORY_V1.json')['sha256']=='8868ede62a45ab79e4d3e67678de80fd50c41fd885ee0fcd7e3123e2ab3309ae'
inv=json.loads((PREP/'INVENTORY_V1.json').read_text())
assert inv['public_file_count']==480 and inv['public_zip_members']==478 and inv['packet_sources']==96
sf=R/'sources'/CAN/'SOURCE_FREEZE_V1.json';science=json.loads(sf.read_text());parent_path=B/'private_inputs/prereq_a_source_freeze'
parent=json.loads(parent_path.read_text());assert len(science['files'])==79 and len(parent['files'])==57
assert fid(sf)['sha256']=='045ac8cdb16feb58caf7208392c644cee7ac2ce6af089273b7f727ffb405e979'
assert fid(parent_path)['sha256']=='bd237009b1c0d552080c0d95e118901d81063a76a41a9c0e1b876017c9e1bada'
assert all(science['files'].get(k)==v for k,v in parent['files'].items())
assert fid(N/'READOUT_ZH.md')['sha256']=='b80341164448e4a2acec341e7f3fbf21e1401ce80b3f227851483451e67c2dae'
assert fid(N/'INDEPENDENT_REVIEW_V1.json')['sha256']=='0f6e856c9bfa07130567dc446ea749618102f8279615ef2c8aeb68b72c6dfdae'
SNAP.mkdir();rows=[];seen=set();member_map=[]
def add(src,rel,group,manual=None,note=None):
 src=pathlib.Path(src);dest=CAN+'/'+str(rel)
 assert src.is_file() and not src.is_symlink() and '..' not in pathlib.Path(rel).parts and dest not in seen
 assert pathlib.Path(rel).suffix in {'.py','.md','.json','.jsonl','.tsv','.csv','.log','.txt','.patch','.diff'}
 b=src.read_bytes();seen.add(dest);target=SNAP/dest;save(target,b);lines=len(b.splitlines())
 count=lines if pathlib.Path(rel).suffix in {'.py','.md','.patch','.diff'} else 0
 if manual is not None:count=manual
 row=dict(relative_path=dest,source_path=str(src),original_path=str(src),snapshot_path=str(target),group=group,lines=lines,nonmechanical_lines=count,publication_precondition='absent',**identity(b))
 if note:row['line_count_note']=note
 rows.append(row);return row
code_groups={
'__init__.py':'02_contract_inputs','problem_contract.py':'02_contract_inputs','inputs.py':'02_contract_inputs','original_a.py':'02_contract_inputs',
'baseline_controller.py':'03_controller','baseline_policy.py':'03_controller','baseline_state.py':'03_controller','baseline_worker.py':'03_controller',
'physical_checks.py':'04_trajectory_checks','prefix_checks.py':'04_trajectory_checks','trajectory.py':'04_trajectory_checks',
'audit_codec.py':'05_audit_graph_codec','audit_graph.py':'05_audit_graph_codec','audit_runner.py':'05_audit_graph_codec',
'decimal_reference.py':'06_audit_value','value_audit.py':'06_audit_value','evaluate_baselines.py':'06_audit_value',
'evaluation_full.py':'07_evaluation_reference','native_codec.py':'07_evaluation_reference','TSV_CONTRACT_V1.md':'07_evaluation_reference'}
transport_groups={'TRANSPORT_DRIVER.py':'09_transport_driver','PUBLIC_ENTRY_TEMPLATE.py':'09_transport_driver','TRANSPORT_PROTOCOL_V1_ZH.md':'09_transport_driver','BUILD_BUNDLE.py':'10_transport_builder','baseline_setup_supervisor_v1.py':'10_transport_builder','TRANSPORT_REVISION_V1.patch':'11_transport_history','completion_control_supervisor_ff8d.py':'11_transport_history'}
for item in inv['public_files']:
 p=pathlib.Path(item['path']);assert identity(p.read_bytes())=={k:item[k] for k in ['bytes','sha256','git_blob_sha1']}
 rel=item['relative']
 if rel.startswith('sources/'):
  name=rel[8:];base=pathlib.Path(name).name
  if name in parent['files']:
   row=add(p,'frozen_repo/'+name,'01_inherited_sources',0,'Exact mechanical snapshot, verified against the previously qualified 57-source parent freeze bd237009; no source modification.')
  elif name in science['files']:
   assert name.startswith(CAN+'/')
   group=code_groups.get(base,'08_theory' if p.suffix=='.md' else '20_source_metadata')
   row=add(p,'frozen_repo/'+name,group)
  else:
   assert name.startswith(CAN+'/')
   row=add(p,'frozen_repo/'+name,transport_groups.get(base,'20_source_metadata'))
 else:row=add(p,'actual_rog_v1/'+rel,'12_actual_originals')
 member_map.append(dict(original_public_member=rel,repository_path=row['relative_path'],bytes=row['bytes'],sha256=row['sha256']))
for name in ['AUDIT_SOURCE_CANDIDATE_V1.json','BASELINE_CORE_CANDIDATE_V1.json','COMPLETE_CANDIDATE_V1.json','SOURCE_LOCATIONS_V1.json']:
 add(S/name,'source_review/'+name,'20_source_metadata')
add(S/'AUDIT_CODEC_IMPORT_DIFF_V1.patch','source_review/AUDIT_CODEC_IMPORT_DIFF_V1.patch','07_evaluation_reference')
add(parent_path,'source_review/INHERITED_NDU_SOURCE_FREEZE.json','20_source_metadata')
for source,name in [(C/'root_four_baseline_complete_review_v1/REVIEW.json','ROOT_COMPLETE_SOURCE_REVIEW_V1.json'),(C/'root_four_baseline_transport_review_v1/REVIEW.json','ROOT_TRANSPORT_REVIEW_V1.json')]:
 add(source,'source_review/'+name,'20_source_metadata')
add(T/'SOURCE_CANDIDATE_V1.json','transport_preparation/SOURCE_CANDIDATE_V1.json','20_source_metadata')
for name in ['CANDIDATE.json','EXECUTION_PREFLIGHT_V1.json','EXECUTION_START_PRECHECK_V1.json','ISOLATED_INPUT_INDEX.json','ROG_INVOCATION_V1.json','SOURCE_FREEZE.json','UNSUBMITTED_PRIVATE_INPUT_MANIFEST.json']:
 add(B/name,'transport_preparation/'+name,'20_source_metadata')
add(B/'SUPERVISOR_REVISION_ONLY_V1.patch','transport_preparation/SUPERVISOR_REVISION_ONLY_V1.patch','11_transport_history')
review_groups={'audit_actual_v1_2.py':'13_independent_audit','audit_bookkeeping_v1_2.py':'14_independent_bookkeeping','audit_actual_v1.py':'15_reader_history_v1','audit_actual_v1_1.py':'16_reader_history_v1_1','audit_bookkeeping_v1.py':'17_reader_history_bookkeeping','AUDIT_IDENTITY_SCHEMA_REVISION_V1_1.patch':'15_reader_history_v1','AUDIT_TERMINAL_OUTCOME_REVISION_V1_2.patch':'16_reader_history_v1_1'}
review_manifest=json.loads((N/'REVIEW_MANIFEST_V1.json').read_text())
for r in review_manifest['files']:
 p=pathlib.Path(r['path']);assert p.parent==N and fid(p)['sha256']==r['sha256'] and fid(p)['bytes']==r['bytes']
 if p.name=='READOUT_ZH.md':add(p,'README_ZH.md','08_theory')
 else:add(p,'independent_review/'+p.name,review_groups.get(p.name,'20_source_metadata'))
add(N/'REVIEW_MANIFEST_V1.json','independent_review/REVIEW_MANIFEST_V1.json','20_source_metadata')
add(A/'REVIEW_ARTIFACTS_V1.py','operator_review/REVIEW_ARTIFACTS_V1.py','18_operator_review')
add(A/'ACTUAL_SUMMARY_V1.json','history/operator/ACTUAL_SUMMARY_V1.json','20_source_metadata')
add(PREP/'INVENTORY_V1.json','history/INITIAL_PUBLICATION_INVENTORY_V1.json','20_source_metadata')
layout='''# 公开证据布局

本目录整理已完成且只读复核的唯一 full-setup baseline 实验，不运行任何新的模型、求解器或 Decimal 根。

- README_ZH.md 是已经独立审核的原读出，保留 23 个正比较与 3 个负比较、原 A 的 TAIL=false、video=0，以及完整启动费边界。
- frozen_repo/ 按实际 repository 相对路径保存 79 科学源与 17 运输、路由和历史来源，96 件各一份。57 件父阶段依赖逐字核对 bd237009 冻结。
- actual_rog_v1/ 保存公共 ZIP 中全部非源码成员及两个安全 sidecar，完整 QUALIFICATION、27 条封存路径、三次离线 native 输入输出、999 次 Decimal 请求对应记录和日志均保留。
- PUBLIC_ARTIFACT_MAP_V1.json 逐项把原公共 ZIP 的 478 成员及两个 sidecar 映射到本目录；没有重复保存原 ZIP 或内嵌 source.py/packet。
- independent_review/ 保留 21,012 项原始检查、完整 27 行表、正式结论，以及两次审阅辅助 schema 失败、原源码与更正。早期失败不是科学失败。
- transport_preparation/ 和 source_review/ 保留原源审、输入路径变化、900 秒外层及 600 秒科学树合同、只有两处字面量变化的 supervisor 历史。
- RETAINED_ARTIFACT_IDENTITIES_V1.json 只登记私有归档、原模型输入、原生 ELF 及运输大包的身份。PT、SQLite、像素、原声音、原生 ELF 与私有 ZIP 均留授权 ROG。
- 费用分析使用预声明 ticks 和 completed work；基线的 native 启动工作为零不表示无计算。物理时长、离线审计费用与部署效用账分别保留。

来源中的 source-only 或 awaiting-review 状态是当时的原始准备记录，实际完成事实由独立实际回执提供。原 A 没有重跑，此实验不能关闭原 A 未覆盖的 TAIL 分支，也不构成新内容质量或共同语义上下文的实证。
'''
save(PREP/'PUBLICATION_LAYOUT_ZH.md',layout.encode());add(PREP/'PUBLICATION_LAYOUT_ZH.md','PUBLICATION_LAYOUT_ZH.md','08_theory')
retained=[]
for p in sorted((A/'four_modal_baseline_setup_work/private_archives').glob('*.zip')):
 with zipfile.ZipFile(p) as z:count=len(z.namelist())
 retained.append(dict(**fid(p),member_count=count,published=False,content_extracted_by_publication=False))
assert len(retained)==3
for p in [B/'source.py',B/'PACKET.json',B/'private_inputs/prereq_finite_binary',B/'private_inputs/prereq_a_states']:
 retained.append(dict(**fid(p),published=False,content_extracted_by_publication=False))
js(PREP/'RETAINED_ARTIFACT_IDENTITIES_V1.json',dict(schema='hepta.baseline-retained-artifacts.v1',artifacts=retained,scientific_reexecution=False,private_payload_published=False))
add(PREP/'RETAINED_ARTIFACT_IDENTITIES_V1.json','RETAINED_ARTIFACT_IDENTITIES_V1.json','20_source_metadata')
js(PREP/'PUBLIC_ARTIFACT_MAP_V1.json',dict(schema='hepta.baseline-public-member-map.v1',original_public_zip_member_count=478,safe_sidecar_count=2,packet_source_count=96,files=member_map))
add(PREP/'PUBLIC_ARTIFACT_MAP_V1.json','PUBLIC_ARTIFACT_MAP_V1.json','20_source_metadata')
save(PREP/'BUILD_PUBLICATION_SNAPSHOT_V1.py',payload['builder'].encode());save(PREP/'INVENTORY_SOURCE_V1.py',payload['inventory_source'].encode())
add(PREP/'BUILD_PUBLICATION_SNAPSHOT_V1.py','publication_tools/BUILD_PUBLICATION_SNAPSHOT_V1.py','19_publication_tools')
add(PREP/'INVENTORY_SOURCE_V1.py','publication_tools/INVENTORY_SOURCE_V1.py','19_publication_tools')
names=[('01_inherited_sources','chore(research): retain exact full-setup model dependencies'),('02_contract_inputs','feat(research): freeze full-setup input and objective contract'),('03_controller','feat(research): execute fixed baseline scheduling policies'),('04_trajectory_checks','test(research): verify baseline physical costs and prefixes'),('05_audit_graph_codec','test(research): encode independent full-setup audit graphs'),('06_audit_value','test(research): compare baseline values after sealing trajectories'),('07_evaluation_reference','test(research): retain full-setup evaluation and reference bindings'),('08_theory','docs(research): report three full-setup NDU losses'),('09_transport_driver','chore(research): retain bounded baseline transport'),('10_transport_builder','chore(research): freeze baseline bundle and supervisor'),('11_transport_history','chore(research): preserve baseline transport revision history'),('12_actual_originals','test(research): retain all original baseline results'),('13_independent_audit','test(research): retain independent full-setup audit'),('14_independent_bookkeeping','test(research): retain independent baseline accounting'),('15_reader_history_v1','test(research): preserve first baseline review failure'),('16_reader_history_v1_1','test(research): preserve terminal outcome review correction'),('17_reader_history_bookkeeping','test(research): preserve baseline bookkeeping audit history'),('18_operator_review','chore(research): retain baseline artifact collector'),('19_publication_tools','chore(research): retain baseline publication assembler'),('20_source_metadata','chore(research): seal baseline publication identities')]
assert set(r['group'] for r in rows)==set(n for n,m in names)
groups=[]
for name,message in names:
 rr=[r for r in rows if r['group']==name];count=sum(r['nonmechanical_lines'] for r in rr);assert count<=500,(name,count)
 groups.append(dict(name=name,message=message,file_count=len(rr),nonmechanical_lines=count))
head=subprocess.check_output(['git','-C',str(PUB),'rev-parse','HEAD'],text=True).strip()
assert not subprocess.check_output(['git','-C',str(PUB),'ls-tree','-r','--name-only',head,'--',CAN],text=True).strip()
manifest=dict(schema='hepta.publication-manifest.v1',source_directory=str(SNAP),destination_directory='',canonical_research_directory=CAN,required_base_main=head,files=rows,file_count=len(rows),total_bytes=sum(r['bytes'] for r in rows),groups=groups,manifest_self_group='20_source_metadata',expected_existing_git_blobs={},publication_preconditions={'all_paths':'absent'},public_member_map=CAN+'/PUBLIC_ARTIFACT_MAP_V1.json',original_public_member_count=478,safe_sidecar_count=2,original_public_all_preserved=True,packet_source_count=96,science_source_count=79,mechanical_inherited_source_count=57,private_payload_files=[],scientific_reexecution=False,readme=fid(N/'READOUT_ZH.md'),qualification=fid(R/'results/QUALIFICATION.json'),independent_review=fid(N/'INDEPENDENT_REVIEW_V1.json'))
mp=SNAP/CAN/'PUBLICATION_MANIFEST_V1.json';js(mp,manifest)
assert {r['relative_path'] for r in rows}|{str(mp.relative_to(SNAP))}=={str(p.relative_to(SNAP)) for p in SNAP.rglob('*') if p.is_file()}
for r in rows:
 b=(SNAP/r['relative_path']).read_bytes();assert b==pathlib.Path(r['source_path']).read_bytes() and identity(b)=={k:r[k] for k in ['bytes','sha256','git_blob_sha1']}
result=dict(all_passed=True,manifest=fid(mp),readme=fid(SNAP/CAN/'README_ZH.md'),files_excluding_manifest=len(rows),bytes_excluding_manifest=manifest['total_bytes'],groups=groups,original_public_members_preserved=478,scientific_reexecutions=0,git_mutations=0,awaiting_root_final_review=True)
js(PREP/'PREPARE_RECEIPT_V1.json',result);print(json.dumps(result,ensure_ascii=False))
