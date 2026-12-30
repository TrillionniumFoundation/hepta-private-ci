import hashlib,json,pathlib,subprocess,sys,zipfile
payload=json.load(sys.stdin)
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
P=C/'four_modal_ndu_tail_calls4_publication_preparation_v1';SNAP=C/'four_modal_ndu_tail_calls4_publication_v1'
CAN='research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_tail_calls4_v1'
A=C/'execution/four_modal_ndu_tail_calls4_actual_rog_v1';R=A/'public_review';B=C/'execution/four_modal_ndu_tail_calls4_bundle_v1'
S=C/'four_modal_ndu_tail_calls4_qualification_source_v1';T=C/'four_modal_ndu_tail_calls4_transport_v1_source';N=C/'natural_inputs/four_modal_ndu_tail_calls4_actual_review_v1'
PUB=C.parent/'publication-main-20261229-v4'
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def fid(p):return dict(path=str(p),**ident(pathlib.Path(p).read_bytes()))
def save(p,b):
 p=pathlib.Path(p)
 if p.exists():assert p.read_bytes()==b,str(p)
 else:
  p.parent.mkdir(parents=True,exist_ok=True)
  with p.open('xb') as f:f.write(b)
def js(p,x):save(p,(json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode())
assert not SNAP.exists()
assert fid(P/'INVENTORY_V1.json')['sha256']=='d4c166a6490db2a38746407611bd3e460760be256ccf13a4b6e7f143ba7a4cd8'
inv=json.loads((P/'INVENTORY_V1.json').read_text());assert inv['public_file_count']==121 and inv['public_zip_members']==119
science=json.loads((R/'sources'/CAN/'SOURCE_FREEZE_V1.json').read_text())
parent_path=B/'private_inputs/prereq_functional_source_freeze';parent=json.loads(parent_path.read_text())
assert len(science['files'])==57 and len(parent['files'])==40 and all(science['files'].get(k)==v for k,v in parent['files'].items())
assert fid(N/'READOUT_ZH.md')['sha256']=='c516d5b2ca3c3d184c223e0472ecc063f5caa882b68f115b1a1ef59877bf609b'
assert fid(N/'INDEPENDENT_REVIEW_V1.json')['sha256']=='6c89ad854687a73ed447c00c81e3105db99f7d78c57442bf97ea8b6b722759ff'
SNAP.mkdir();rows=[];seen=set();members=[]
def add(src,relative,group,manual=None,note=None):
 src=pathlib.Path(src);dest=CAN+'/'+str(relative);assert src.is_file() and not src.is_symlink() and dest not in seen and '..' not in pathlib.Path(relative).parts
 assert pathlib.Path(relative).suffix in {'.py','.md','.json','.jsonl','.tsv','.log','.txt','.patch','.diff'}
 raw=src.read_bytes();target=SNAP/dest;save(target,raw);seen.add(dest);lines=len(raw.splitlines())
 count=lines if pathlib.Path(relative).suffix in {'.py','.md','.patch','.diff'} else 0
 if manual is not None:count=manual
 row=dict(relative_path=dest,source_path=str(src),original_path=str(src),snapshot_path=str(target),group=group,lines=lines,nonmechanical_lines=count,publication_precondition='absent',**ident(raw))
 if note:row['line_count_note']=note
 rows.append(row);return row
codegroups={'__init__.py':'02_controller','controller.py':'02_controller','controller_state.py':'02_controller','limited_contract.py':'02_controller','limited_graph.py':'02_controller',
'native.py':'03_native_portfolio','portfolio.py':'03_native_portfolio','qualified_tail_codec.py':'03_native_portfolio',
'qualification_common.py':'04_qualification_observation','qualification_inputs.py':'04_qualification_observation',
'qualification_child.py':'05_qualification_children','qualification_fault.py':'05_qualification_children',
'qualification_full.py':'06_qualification_entry','qualify_ndu_joint.py':'06_qualification_entry',
'qualification_mutants.py':'07_rejections_theory'}
transportgroups={'TRANSPORT_DRIVER.py':'08_transport_execution','PUBLIC_ENTRY_TEMPLATE.py':'08_transport_execution','TRANSPORT_PROTOCOL_V1_ZH.md':'08_transport_execution','BUILD_BUNDLE.py':'09_transport_builder','completion_control_supervisor_v1.py':'09_transport_builder'}
for item in inv['public_files']:
 src=pathlib.Path(item['path']);assert ident(src.read_bytes())=={k:item[k] for k in ['bytes','sha256','git_blob_sha1']};rel=item['relative']
 if rel.startswith('sources/'):
  name=rel[8:];base=pathlib.Path(name).name
  if name in parent['files']:row=add(src,'frozen_repo/'+name,'01_inherited_sources',0,'Exact mechanical snapshot of one of the 40 qualified functional dependencies, checked against parent freeze 1f5b0bc7.')
  elif name in science['files']:
   assert name.startswith(CAN+'/');row=add(src,'frozen_repo/'+name,codegroups.get(base,'07_rejections_theory' if src.suffix=='.md' else '16_source_metadata'))
  else:
   assert name.startswith(CAN+'/');row=add(src,'frozen_repo/'+name,transportgroups.get(base,'16_source_metadata'))
 else:row=add(src,'actual_rog_v1/'+rel,'10_actual_originals')
 members.append(dict(original_public_member=rel,repository_path=row['relative_path'],bytes=row['bytes'],sha256=row['sha256']))
for name in ['CORE_INDEPENDENT_REVIEW_V1.json','EXACT_ADDITIONAL_DEPENDENCIES_V1.json','QUALIFICATION_CANDIDATE_V1.json','SOURCE_LOCATIONS_V1.json']:
 add(S/name,'source_review/'+name,'16_source_metadata')
add(S/'QUALIFICATION_REVISION_V1.patch','source_review/QUALIFICATION_REVISION_V1.patch','16_source_metadata',0,'Mechanical historical diff generated from the separately preserved parent and current qualification sources; current handwritten sources are fully counted.')
corecandidate=C/'four_modal_ndu_tail_calls4_core_source_v1/CORE_CANDIDATE_V1.json'
add(corecandidate,'source_review/CORE_CANDIDATE_V1.json','16_source_metadata')
add(parent_path,'source_review/INHERITED_FUNCTIONAL_SOURCE_FREEZE.json','16_source_metadata')
for src,name in [(C/'root_calls4_source_review_v1/REVIEW.json','ROOT_SOURCE_REVIEW_V1.json'),(C/'root_calls4_transport_review_v1/REVIEW.json','ROOT_TRANSPORT_REVIEW_V1.json'),(C/'general_solver_reviews_v1/calls4_qualification_v1/INDEPENDENT_REVIEW_V1.json','QUALIFICATION_INDEPENDENT_REVIEW_V1.json')]:
 add(src,'source_review/'+name,'16_source_metadata')
add(T/'TRANSPORT_SOURCE_CANDIDATE_V1.json','transport_preparation/TRANSPORT_SOURCE_CANDIDATE_V1.json','16_source_metadata')
add(T/'TRANSPORT_DERIVATION_V1.patch','transport_preparation/TRANSPORT_DERIVATION_V1.patch','16_source_metadata',0,'Exact machine-generated derivation diff; final driver, builder, entry and supervisor each retained and counted separately.')
for name in ['BUILD_EXECUTION_RECEIPT.json','build.stdout.log','build.stderr.log']:
 add(T/name,'transport_preparation/'+name,'16_source_metadata')
for name in ['CANDIDATE.json','EXECUTION_PREFLIGHT_V1.json','ISOLATED_INPUT_INDEX.json','ROG_INVOCATION_V1.json','SOURCE_FREEZE.json','UNSUBMITTED_PRIVATE_INPUT_MANIFEST.json']:
 add(B/name,'transport_preparation/'+name,'16_source_metadata')
rg={'audit_actual_v1_1.py':'11_independent_audit','audit_fees_v1.py':'11_independent_audit','audit_actual_v1.py':'12_reader_history','AUDIT_SCHEMA_REVISION_V1_1.patch':'12_reader_history','audit_preflight_source_v1.txt':'13_preflight_history'}
rm=json.loads((N/'REVIEW_MANIFEST_V1.json').read_text())
for item in rm['files']:
 src=pathlib.Path(item['path']);assert src.parent==N and fid(src)['sha256']==item['sha256'] and fid(src)['bytes']==item['bytes']
 if src.name=='READOUT_ZH.md':add(src,'README_ZH.md','07_rejections_theory')
 elif src.name=='audit_preflight_source_v1.txt':add(src,'independent_review/'+src.name,rg[src.name],len(src.read_bytes().splitlines()),'Original Python audit source saved as text after an AST preflight failure; all lines counted as handwritten history.')
 else:add(src,'independent_review/'+src.name,rg.get(src.name,'16_source_metadata'))
add(N/'REVIEW_MANIFEST_V1.json','independent_review/REVIEW_MANIFEST_V1.json','16_source_metadata')
add(A/'REVIEW_ARTIFACTS_V1.py','operator_review/REVIEW_ARTIFACTS_V1.py','14_operator_review')
add(A/'ACTUAL_SUMMARY_V1.json','history/operator/ACTUAL_SUMMARY_V1.json','16_source_metadata')
add(P/'INVENTORY_V1.json','history/INITIAL_PUBLICATION_INVENTORY_V1.json','16_source_metadata')
layout='''# Calls4 公开证据布局

本目录只整理已封存的一次真实资格及独立只读核验，没有重新求解、模型执行、训练或修改阈值。

- README_ZH.md 是已审核的原说明稿，明确本次只完成图片和语音，真实 first-WAIT commit 后 exit 75 和 31 WAIT 恢复，不回写旧 H36 的未覆盖 TAIL。
- frozen_repo/ 保留 57 科学源和 15 运输来源的原 repository 层级，72 项各一份；40 旧依赖逐字核对功能阶段 freeze。
- actual_rog_v1/ 保存全部非源码公开成员和两个安全回执。原 119 个 ZIP 成员和 sidecar 的逐项位置见 PUBLIC_ARTIFACT_MAP_V1.json。
- 原 normal/crash/resume、20 拒绝、3 次 native 输入输出、已收费故障与 W/U=null、partial JSONL、全部真实资源和整树静止记录均保留。
- independent_review/ 同时保存 2,688 项原始检查、费用审计、正式报告和先前 AST/schema 失败及其更正，不把这些读者错误改称科学失败。
- source_review/ 与 transport_preparation/ 保留最初 source-only、pending 标签和生成差异；实际执行结论以独立实际回执为准。
- 原 ZIP、Tensor、SQLite、权重、raw 与 native ELF 留 ROG，仅在 RETAINED_ARTIFACT_IDENTITIES_V1.json 登记身份。本包没有私有载荷，原大 source.py/packet 不与已展开源码重复发布。

此结果覆盖新 Calls4 profile 的功能恢复。它不证明全模态生成、自然内容质量、共同语义、完整 setup value 或提交前未知执行的崩溃恢复。
'''
save(P/'PUBLICATION_LAYOUT_ZH.md',layout.encode());add(P/'PUBLICATION_LAYOUT_ZH.md','PUBLICATION_LAYOUT_ZH.md','07_rejections_theory')
retained=[]
for p in sorted((A/'four_modal_ndu_tail_calls4_work/private_archives').glob('*.zip')):
 with zipfile.ZipFile(p) as z:count=len(z.namelist())
 retained.append(dict(**fid(p),member_count=count,published=False,content_extracted_by_publication=False))
assert len(retained)==3
for p in [B/'source.py',B/'PACKET.json',B/'private_inputs/prereq_native_binary',T/'PREPARE_TRANSPORT_V1.py']:
 retained.append(dict(**fid(p),published=False,content_extracted_by_publication=False))
js(P/'RETAINED_ARTIFACT_IDENTITIES_V1.json',dict(schema='hepta.calls4-retained-artifacts.v1',artifacts=retained,private_payload_published=False,scientific_reexecution=False))
add(P/'RETAINED_ARTIFACT_IDENTITIES_V1.json','RETAINED_ARTIFACT_IDENTITIES_V1.json','16_source_metadata')
js(P/'PUBLIC_ARTIFACT_MAP_V1.json',dict(schema='hepta.calls4-public-member-map.v1',original_public_zip_member_count=119,safe_sidecar_count=2,packet_source_count=72,files=members))
add(P/'PUBLIC_ARTIFACT_MAP_V1.json','PUBLIC_ARTIFACT_MAP_V1.json','16_source_metadata')
save(P/'BUILD_PUBLICATION_SNAPSHOT_V1.py',payload['builder'].encode());save(P/'INVENTORY_SOURCE_V1.py',payload['inventory_source'].encode())
add(P/'BUILD_PUBLICATION_SNAPSHOT_V1.py','publication_tools/BUILD_PUBLICATION_SNAPSHOT_V1.py','15_publication_tools')
add(P/'INVENTORY_SOURCE_V1.py','publication_tools/INVENTORY_SOURCE_V1.py','15_publication_tools')
defs=[('01_inherited_sources','chore(research): retain exact Calls4 functional dependencies'),('02_controller','feat(research): preserve Calls4 bounded controller and tail state'),('03_native_portfolio','feat(research): bind Calls4 to qualified native tail plans'),('04_qualification_observation','test(research): freeze Calls4 observations and prerequisites'),('05_qualification_children','test(research): preserve real Calls4 crash and charged failure paths'),('06_qualification_entry','test(research): qualify Calls4 full execution and resume'),('07_rejections_theory','docs(research): report actual Calls4 tail recovery and limits'),('08_transport_execution','chore(research): retain Calls4 bounded execution transport'),('09_transport_builder','chore(research): retain Calls4 exact bundle builder'),('10_actual_originals','test(research): retain all original Calls4 evidence'),('11_independent_audit','test(research): preserve independent Calls4 accounting audit'),('12_reader_history','test(research): preserve Calls4 audit schema failure history'),('13_preflight_history','test(research): retain Calls4 audit preflight failure source'),('14_operator_review','chore(research): retain Calls4 artifact collector'),('15_publication_tools','chore(research): retain Calls4 publication assembler'),('16_source_metadata','chore(research): seal Calls4 publication identities')]
assert set(r['group'] for r in rows)==set(n for n,m in defs);groups=[]
for name,message in defs:
 rr=[r for r in rows if r['group']==name];count=sum(r['nonmechanical_lines'] for r in rr);assert count<=500,(name,count)
 groups.append(dict(name=name,message=message,file_count=len(rr),nonmechanical_lines=count))
head=subprocess.check_output(['git','-C',str(PUB),'rev-parse','HEAD'],text=True).strip()
assert not subprocess.check_output(['git','-C',str(PUB),'ls-tree','-r','--name-only',head,'--',CAN],text=True).strip()
manifest=dict(schema='hepta.publication-manifest.v1',source_directory=str(SNAP),destination_directory='',canonical_research_directory=CAN,required_base_main=head,files=rows,file_count=len(rows),total_bytes=sum(r['bytes'] for r in rows),groups=groups,manifest_self_group='16_source_metadata',expected_existing_git_blobs={},publication_preconditions={'all_paths':'absent'},public_member_map=CAN+'/PUBLIC_ARTIFACT_MAP_V1.json',original_public_member_count=119,safe_sidecar_count=2,original_public_all_preserved=True,packet_source_count=72,science_source_count=57,mechanical_inherited_source_count=40,private_payload_files=[],scientific_reexecution=False,readme=fid(N/'READOUT_ZH.md'),qualification=fid(R/'results/QUALIFICATION.json'),independent_review=fid(N/'INDEPENDENT_REVIEW_V1.json'))
mp=SNAP/CAN/'PUBLICATION_MANIFEST_V1.json';js(mp,manifest)
assert {r['relative_path'] for r in rows}|{str(mp.relative_to(SNAP))}=={str(p.relative_to(SNAP)) for p in SNAP.rglob('*') if p.is_file()}
for r in rows:
 b=(SNAP/r['relative_path']).read_bytes();assert b==pathlib.Path(r['source_path']).read_bytes() and ident(b)=={k:r[k] for k in ['bytes','sha256','git_blob_sha1']}
result=dict(all_passed=True,manifest=fid(mp),readme=fid(SNAP/CAN/'README_ZH.md'),files_excluding_manifest=len(rows),bytes_excluding_manifest=manifest['total_bytes'],groups=groups,original_public_members_preserved=119,scientific_reexecutions=0,git_mutations=0,awaiting_root_final_review=True)
js(P/'PREPARE_RECEIPT_V1.json',result);print(json.dumps(result,ensure_ascii=False))
