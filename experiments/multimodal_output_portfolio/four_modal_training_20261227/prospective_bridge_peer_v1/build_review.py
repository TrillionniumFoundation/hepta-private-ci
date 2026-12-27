"""Metadata-only receipt. No imports/calls of candidate modules or scientific inputs."""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction
import json,os
W=Path('/workspace/scratch/29c21622cfa1');S=W/'ndu_modal4_prospective_bridge_v1';O=W/'repo_audit_modal4_prospective_bridge_peer_v1'
checks=[]
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha256(b).hexdigest()}
def ck(label,ok,detail=None):
 checks.append({'name':label,'passed':bool(ok),'detail':detail})
 if not ok:raise ValueError(label)
def same(label,p):
 a=pin(Path(p['path']));ck(label,all(a[k]==p[k] for k in ('bytes','sha256')),a);return a
def save(name,o):
 b=(json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 with (O/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(O/name)
hp=same('handoff',{'path':str(S/'HANDOFF.json'),'bytes':4535,'sha256':'b6edb13b8181c94669e03c44070fd6cf3ac0909b246293dcab8497e0a92764cc'})
mp=same('manifest',{'path':str(S/'SOURCE_MANIFEST.json'),'bytes':2574,'sha256':'061bcb73971d2b07e86efe70c6157a0de73d76f7ed585127995ff348f3ca1307'})
m=json.loads((S/'SOURCE_MANIFEST.json').read_text());ck('sixteen_members',len(m['files'])==16)
reads=[]
for n,p in m['files'].items():reads.append(dict(same('candidate/'+n,dict(p,path=str(S/n))),relative_path=n,scope='Full text semantic reading; no import or execution'))
pins=json.loads((S/'SOURCE_PINS.json').read_text());old=[]
for scope,count in [('source',76),('execution',6)]:
 s=pins[scope];same(scope+'_manifest',s['manifest']);ck(scope+'_count',len(s['files'])==count)
 for n,p in s['files'].items():old.append(dict(same(scope+'/'+n,p),scope='Identity only unless dependency list states semantic coverage'))
for i,p in enumerate(pins['metadata']):same('metadata/'+str(i),p)
meta=json.loads((S/'metadata/SEVEN_VIDEO_METADATA.json').read_text())
ck('fixed_seven_order',[r['episode_id'] for r in meta['rows']]==['P17_01','P17_02','P17_03','P17_04','P37_101','P37_102','P37_103'])
ck('two_clusters',[r['participant_id'] for r in meta['rows']]==['P17']*4+['P37']*3)
ck('balanced_group_mass',4*Fraction(1,8)==3*Fraction(1,6)==Fraction(1,2))
ck('development_2_3',meta['new_development_ordinals']==[2,3] and meta['new_development_episodes']==['P18_08','P31_06'])
ck('exposure_not_unseen',meta['whole_annotation_CSV_previous_access'] is True and meta['never_labels_read_claim'] is False and meta['population_IID_claim'] is False and all(r['all_history_unexposed_proved'] is False for r in meta['rows']))
ck('producer_not_asserted',meta['actual_new_producer_or_encoder_success_asserted'] is False and all(r['new_window_or_observation_identity'] is None for r in meta['rows']))
pub=json.loads((S/'templates/ROOT_CHECKPOINT_PUBLICATION.template.json').read_text());ck('unfilled_publication',pub['commit'] is None and pub['source_full_readback_passed'] is False and pub['original_B_normal_and_archives_verified'] is False and pub['reserved_media_embedding_target_access_authorized'] is False)
req=json.loads((S/'templates/PENDING_CHECKPOINT_NORMAL_REQUEST.json').read_text());ck('pending_request',sum(v.startswith('PENDING_') for v in req['args'])==4 and req['timeout_seconds']==960 and req['memory_max_bytes']==2147483648 and req['cpu_quota_percent']==100 and req['nice']==15)
deps={
'runner/mm4_artifacts.py':'1-148: normal, phase and complete-stage admission',
'runner/mm4_readback.py':'1-80 and 142-260: Session, receipt and read_all',
'runner/mm4_resume.py':'20-137: A admission and live restore',
'runner/mm4_recording.py':'1-175: auxiliary phase binding, constructors and ACK',
'runner/mm4_typed.py':'382-467: projection and registered live restore',
'runner/mm4_environment.py':'full file','runner/mm4_archive.py':'full file',
'vendor/actor72_io.py':'full file','vendor/natural400_media.py':'full file',
'research/mm4_restore.py':'full file','research/mm4_fees.py':'full file',
'research/mm4_stage_b.py':'full file','research/mm4_result.py':'full file',
'core/modal_proposals.py':'full file','core/modal_path_budget.py':'full file',
'core/modal_execution.py':'operational sections including119-342; not a claim of complete import-section reading',
'core/modal_native_adapter.py':'1-170','core/modal_finite_objective.py':'1-148',
'core/visible_modal_critic.py':'120-175'}
dreads=[dict(pin(Path(pins['source']['directory'])/n),scope=s) for n,s in deps.items()]
anc=[pin(S/n) for n in ['HANDOFF.json','STATIC_REPORT.json','preparation/HISTORY.json','B_START_STATUS_ADDENDUM.json']]
rp=save('READ_LIST.json',{'candidate_full_read':reads,'ancillary_full_read':anc,'dependency_semantic_scope':dreads,'other_inherited_identity_only':old})
cp=save('IDENTITY_CHECKS.json',{'passed':True,'count':len(checks),'checks':checks,'candidate_import_or_execution':0})
blocker={'id':'PBR-01','severity':'definite success-contract blocker','candidate':'source/export_checkpoint_once.py:129-138','dependency':'runner/mm4_archive.py:105-149','finding':'preserve catches archive failures and returns preservation_passed=false/errors. Exporter checks only a raised exception; after successful checkpoint work this failed return can still produce passed=true,error=null and exit0.','source_only_witness':{'work_passed':True,'preserve_raises':False,'preserve_return':{'preservation_passed':False,'full_member_sha_and_eof_crc_checked':False,'errors':['archive_create_write_close']},'current_final_passed':True,'current_exit':0},'minimal_fix':'Keep V1. New revision retains full preserve return and explicitly requires preservation, full verification and no errors before successful receipt/exit. Do not change inherited archive helper.','executed_fault_test':False}
findings=[
{'area':'B admission/58 arrays','conclusion':'Exact original A and successful B normal, six complete typed phases, source-after and two whole archives required. Checkpoint23base+2kernel+3x11 generator/critic arrays; loading checks exact F64 words and seals, no owner initialization. No B actual results read in this source review.'},
{'area':'Frozen four arms','conclusion':'Original mask0, development-selected shared static, independently trained Direct static and development-selected mode are fixed before prospective data. No test reranking, repeated arms retained. Full50-menu recomputation is not claimed; selected rows are explicitly validated.'},
{'area':'Actual forward','conclusion':'Static runs selected blocks only. Policy common root output/critic followed by actual signed paid physical states feeding readout/head/selected repair; other modal output carry retained. Not a relabelled old21-node Tree.'},
{'area':'Costs/capacity','conclusion':'Common root modal/critic, continuation, dynamic entry and selected terminal charges match inherited fee positions. Actual all-branch work is separate from normative one-path fees. Direct has same visible information and generator/critic capacity; fees are not hardware-calibrated.'},
{'area':'Counts','conclusion':'119 input calls; conditional28/84 bundles and112/336 payloads; static/policy generation maxima700/2744;896 q steps;28 native LINEARIZE;161 planned native callbacks;24 aggregate CE calls. These are source plans, not actual calls.'},
{'area':'Typed/targets','conclusion':'All seven rows/four arms fully retained and byte/typed read back first. verify_all_predictions returns target_release_authorized=false. Future producer/encoder success, source/normal/two-archive independent admission and operator target-release/scoring gates remain missing; a supplied JSON success flag cannot replace them.'},
{'area':'Sampling/exposure','conclusion':'P17 four videos each1/8 and P37 three each1/6 give equal participant mass. Two participant clusters, not seven independent participants; no IID claim. Prior whole annotation access, unknown full exposure and pretraining overlap remain explicit.'}]
review={'schema':'repo-audit.prospective-bridge-source-peer.v1','outcome':'HOLD_ONE_DEFINITE_ARCHIVE_SUCCESS_BLOCKER','candidate_handoff':hp,'source_manifest':mp,'full_candidate_members':16,'runtime_modules':7,'blockers':[blocker],'scoped_findings':findings,'read_list':rp,'identity_checks':cp,'limitations':['Inherited82 files identity-only except explicitly read dependencies.','No candidate import, scientific or remoteSTART/Git operation, B new-result read, target/media/embedding/weight read.','Parent subsequently reports original B failed. No failed B is admitted as success; future recovered B needs explicit revised provenance.','N7 complete producer and scientific executor/target gate are not implemented by this bridge.'],'candidate_mutated':False}
vp=save('REVIEW.json',review)
md='''# 前瞻七视频桥 V1 独立源码审阅\n\n**HOLD：一个确定的成功状态传播阻断。** 七运行模块、准备脚本和其余全部16源成员已全文读取；旧依赖的实际语义范围逐项列在 READ_LIST。旧76源、6执行器及5份元数据身份独立核同。\n\n## 确定问题\n\nexport_checkpoint_once.py 第129–138行只捕获 preserve 抛异常。但继承 mm4_archive.py 第105–149行会捕获归档失败并返回 preservation_passed=false、非空errors。若此前checkpoint完成，导出器仍可保存passed=true/error=null并exit0。这与其注释和协议相反。应保留原V1，另版先完整保全返回，再明确核归档保全、完整成员核验和无错误；失败仍为失败。该反例来自源级控制流，未执行夹具。\n\n## 已审接线\n\nB六phase、原A、正常两流、source-after和两归档成功门是明确前提。58数组为23原owner、2kernel和三组11块generator/critic。原词恢复与seal核验不重新初始化。四臂按开发集结果固定，Direct同信息同容量，前瞻不重新选mask。策略臂真实paid state进入readout/head/修复，静态只执行选中块，其余模态输出carry保留。收费位置与继承实现一致，实际全分支计算与规范单路径费用独立报告。\n\n全部七行四臂typed图与硬字节读回先于未来目标释放；该接口明确返回target_release_authorized=false。完整N7 producer、encoder、外层normal/两档和目标释放/scoring gate仍缺，不能把接口源码当已完成实验。28/84 bundles、112/336 payloads等为条件计划计数。\n\nP17四视频各1/8，P37三视频各1/6，两个participant等权；不是七个独立participant，也不证明两组IID。旧全annotation读取和未知全历史暴露保留，开发数据P18_08/P31_06与旧P25/P30分开。\n\n此次没有读原B新结果。根随后报告原B实际失败，不能把它填成成功；恢复B需独立新来源合同。本审阅除上述确定问题外未见所审范围另一阻断，没有候选导入、数值、目标、模型、原生worker、codec、START或Git写入。\n'''
with (O/'REVIEW_ZH.md').open('xb') as f:f.write(md.encode());f.flush();os.fsync(f.fileno())
for r in reads:
 a=pin(Path(r['path']));assert (a['bytes'],a['sha256'])==(r['bytes'],r['sha256'])
h=save('HANDOFF.json',{'schema':'repo-audit.prospective-bridge-peer-handoff.v1','outcome':review['outcome'],'root':str(O),'review':vp,'read_list':rp,'identity_checks':cp,'chinese_review':pin(O/'REVIEW_ZH.md'),'metadata_checker':pin(Path(__file__)),'source_manifest':mp,'candidate_source_unchanged':True,'no_scientific_execution_or_new_targets':True})
print(json.dumps({'handoff':h,'identity_checks':len(checks),'outcome':review['outcome']},sort_keys=True))
