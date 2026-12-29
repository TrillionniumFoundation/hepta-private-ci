from pathlib import Path
from hashlib import sha256
import json,os,zipfile
r=Path(__file__).parent
checks=[]
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha256(b).hexdigest()}
def save(n,o):
 b=(json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 with (r/n).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(r/n)
def unwrap(o):return o.get('structuredContent') or json.loads(next(x['text'] for x in o['content'] if x['type']=='text'))
def ck(n,v):
 checks.append({'name':n,'passed':bool(v)})
 if not v:raise ValueError(n)
req=json.loads((r/'OPERATOR_REQUEST.json').read_text());start=unwrap(json.loads((r/'OPERATOR_START.tool.json').read_text()));status=unwrap(json.loads((r/'OPERATOR_STATUS.tool.json').read_text()));logs=unwrap(json.loads((r/'logs.tool.json').read_text()));rc=json.loads((r/'RECEIPT.original.json').read_text());res=json.loads((r/'readback/RESULT.json').read_text())
ck('unique_actual_job',start['job']['id']==status['job_id']==logs['job_id']=='1a2b710db54-d253-3ce78' and not start['reused'])
ck('request_exact',all(start['job'][k]==req[k] for k in ['args','executable','host','cwd','idempotency_key']))
ck('actual_exit0',status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'] and not status['timed_out'] and not status['cancelled'] and not status['automatic_retry'])
streams={}
for k in ['stdout','stderr']:
 a=logs[k];b=bytes.fromhex(a['bytes_hex']);ck('actual_complete_'+k,a['offset']==0 and a['eof'] and a['next_offset']==a['size']==len(b)==status['log_bytes'][k]['stored']==status['log_bytes'][k]['seen'] and not status['log_truncated'][k] and status['log_synced'][k] and status['log_errors'][k] is None and a['text'].encode()==b)
 ck('saved_stream_'+k,(r/('audit_'+k+'.original')).read_bytes()==b);streams[k]=pin(r/('audit_'+k+'.original'))
ck('receipt_pass',rc['passed'] and rc['error'] is None and rc['original_B_status']=='FAILED' and rc['new_scientific_calls']==rc['new_target_payload_reads']==0)
zp=pin(r/'READONLY.original.zip');ck('whole_audit_zip',all(zp[k]==rc['archive'][k] for k in ['bytes','sha256']))
with zipfile.ZipFile(r/'READONLY.original.zip') as z:
 m=json.loads(z.read('FILE_MANIFEST.json'));ck('all_audit_members',set(z.namelist())==set(m['files'])|{'FILE_MANIFEST.json'} and len(z.namelist())==8)
 for n in z.namelist():
  b=z.read(n);ck('complete_EOF_CRC_local/'+n,(r/'readback'/n).read_bytes()==b and (n=='FILE_MANIFEST.json' or {'bytes':len(b),'sha256':sha256(b).hexdigest()}==m['files'][n]))
ck('exact_result',all(pin(r/'readback/RESULT.json')[k]==rc['result'][k] for k in ['bytes','sha256']) and res['passed'] and res['checks']==604)
native=json.loads((r/'readback/NATIVE_PROTOCOL_CALLBACKS.json').read_text());ck('five_native_callbacks',len(native)==5)
q,a=native[2],native[3];qb=bytes.fromhex(q['raw_hex']);ab=bytes.fromhex(a['raw_hex']);parts=ab[:-1].decode().split('\t')
ck('HELLO_request_body_contract',q['command']=='HELLO' and q['sequence']==1 and qb==b'HELLO\t1\tndu.native-c0.numeric.v1\n' and sha256(qb[:-1]).hexdigest()==q['request_sha256'])
ck('HELLO_return',a['command']=='HELLO' and a['sequence']==1 and sha256(ab).hexdigest()==a['return_sha256'] and parts[:4]==['OK','1','HELLO',q['request_sha256']] and parts[4]=='ndu.native-c0.numeric.v1' and len(parts)==10 and parts[-1]=='DENY_ALL')
ck('actual_start_abort',native[0]['operation']==native[1]['operation']=='native_worker_start' and native[0]['phase']=='request' and native[1]['phase']=='returned' and native[1]['pid']==2531909 and native[4]['operation']=='native_worker_terminal' and native[4]['commands']==1 and native[4]['contexts']==0 and native[4]['exit_code']==-9 and native[4]['terminated_on_failure'] and native[4]['failed'])
life=save('NATIVE_LIFECYCLE_REVIEW.json',{'schema':'repo-audit.modal4-B-native-lifecycle.v1','source':pin(r/'readback/NATIVE_PROTOCOL_CALLBACKS.json'),'original_job':'1a2b70297f3-d253-3ccb1','worker_pid':2531909,'worker_start_returns':1,'HELLO_requests':1,'HELLO_returns':1,'HELLO_request_wire_bytes':len(qb),'HELLO_return_wire_bytes':len(ab),'request_whole_wire_SHA':sha256(qb).hexdigest(),'protocol_request_body_excluding_LF_SHA':sha256(qb[:-1]).hexdigest(),'return_wire_SHA':sha256(ab).hexdigest(),'native_contexts':0,'LINEARIZE':0,'VJP':0,'QUIT':0,'terminal_exit_code':-9,'terminated_on_failure':True,'retained_callbacks':5,'zero_scientific_work_is_not_zero_protocol_activity':True,'no_native_execution_by_this_review':True,'first_local_assumption_error_preserved':pin(r/'LOCAL_WIRE_CHECK_FIRST_FAILURE.json')})
local=save('LOCAL_READBACK_CHECKS.json',{'schema':'repo-audit.modal4-B-local-readback.v1','passed':True,'checks':checks,'count':len(checks),'new_scientific_calls':0,'new_original_target_reads':0})
md='''# 原 B 首次失败的完整独立只读验收

**只读审计 PASS；原科学 B 保持 FAILED，未补跑任何模型、native、codec、评分或目标载荷。** 唯一审计 job `1a2b710db54-d253-3ce78` 正常 exit0、完整持久日志320/0，604项检查通过。审计约0.159秒、峰值RSS42820KiB。

原科学 job `1a2b70297f3-d253-3ccb1` 是 failed1，正常两流174/311；科学子进程两流176/4994完整，无超时或自动重试。46个science归档成员及101个control成员对展开原件完整SHA、CRC、EOF核验；76源与6执行器、source-after相符。原档留在ROG，没有将可能含监督的descriptor正文复制到公开报告或Git。

## 第一错误与保存前沿

ordinal2、3的两份descriptor都完整返回、解析并准入，共6个成功named调用。随后ordinal2 mode0载荷首次访问 `private_after_A_R/02/private/targets/0.raw` 时FileNotFoundError。因此不是第一份descriptor失败。载荷返回0、decode0、retry0。外层baseline_score的target_release也失败，两个phase合计8次调用尝试、6返回、2失败。targets有18logical/36capture-frame，baseline_score有10logical/20capture-frame，全部56物理帧与两个GROUP_CLOSE的typed/ACK均核验。保全成功不把失败phase改为成功。

## Native与科学调用分账

worker在目标callback之前已启动。原件保存start请求/返回、HELLO请求/返回和失败终态共5项callback，PID2531909。HELLO是1条真实协议命令、context0，之后abort，exit−9/terminated_on_failure=true；无QUIT、LINEARIZE或VJP。不能从modal reserved/returned_work全0推出native进程未启动。新模型forward、硬输出、训练更新均0；training/shared/Direct/summary均未进入。A已完整恢复和校验，没有重做A生成。

附加本地wire检查第一次误将request_sha256当作含LF整wire的哈希，保留该只读核验失败。原native_c0_client明确request body不含LF取hash、response含LF取hash；按原规则已分别核对，不改任何科学原字。

## 预算

原A work110.95357892313041秒；失败B work79.78874542890117秒，共190.74232435203157秒，原1200秒合同按保存值尚余1009.2576756479684秒。B用户CPU73.509759秒、system1.097935秒、峰值RSS472820KiB；outer wall82.4531178700272秒。阶段协调器elapsed0.42695572902448475秒。较长时间含A准入/恢复等，不全部归因于模型或I/O。失败目录没有ACTUAL_WORK_TIME.json；使用实际PROCESS.work_wall_seconds，不伪造成功路径文件。

未来修复须新来源/授权与独立normal；本报告未启动或授权恢复，不覆盖已发表失败。公开紧凑包为源码、完整normal控制、全成员身份、56帧typed元数据和native协议原词；descriptor正文及原科学ZIP仍为私有原件。
'''
with (r/'REVIEW_ZH.md').open('xb') as f:f.write(md.encode());f.flush();os.fsync(f.fileno())
h={'schema':'repo-audit.modal4-B-failure-readonly.handoff.v1','root':str(r),'status':'READONLY_PASS_ORIGINAL_B_FAILED','original_B_job':'1a2b70297f3-d253-3ccb1','audit_job':'1a2b710db54-d253-3ce78','remote_root':'/home/qian-qi/work/ndu-modal4-b-failure-readonly-29c21622-20261226-v1','audit_normal':{'request':pin(r/'OPERATOR_REQUEST.json'),'start':pin(r/'OPERATOR_START.tool.json'),'status':pin(r/'OPERATOR_STATUS.tool.json'),'logs':pin(r/'logs.tool.json'),'streams':streams},'source_packet':pin(r/'SOURCE_PACKET.json'),'source_freeze':pin(r/'SOURCE_FREEZE.json'),'result':pin(r/'readback/RESULT.json'),'receipt':pin(r/'RECEIPT.original.json'),'compact_archive':zp,'compact_archive_members':8,'full_failed_phase_readback':pin(r/'readback/COMPLETE_FAILED_PHASE_TYPED_READBACK.json'),'native_lifecycle':life,'native_original_callbacks':pin(r/'readback/NATIVE_PROTOCOL_CALLBACKS.json'),'local_readback':local,'chinese_review':pin(r/'REVIEW_ZH.md'),'original_large_archives_remain_private_remote':res['findings']['complete_archives'],'science_604_checks':True,'new_science_or_original_target_payload_reads':0,'source_and_originals_unchanged':True,'does_not_authorize_recovery':True}
hp=save('HANDOFF.json',h)
allowed=['PLAN.json','source/audit_saved_failure.py','SOURCE_FREEZE.json','SOURCE_PACKET.json','OPERATOR_REQUEST.json','OPERATOR_START.tool.json','OPERATOR_STATUS.tool.json','logs.tool.json','receipt.tool.json','archive.tool.json','RECEIPT.original.json','READONLY.original.zip','audit_stdout.original','audit_stderr.original','NATIVE_LIFECYCLE_REVIEW.json','LOCAL_WIRE_CHECK_FIRST_FAILURE.json','LOCAL_READBACK_CHECKS.json','REVIEW_ZH.md','HANDOFF.json','finalize_readback.py']+[str(p.relative_to(r)) for p in sorted((r/'readback').iterdir())]
idx=save('PUBLICATION_INDEX.json',{'schema':'repo-audit.modal4-B-failed-readonly-public-index.v1','files':{n:pin(r/n) for n in allowed},'excluded_private_raw_science_archives_and_descriptor_bodies':True,'old_failure_unmodified':True})
ready=save('READY.json',{'schema':'repo-audit.modal4-B-failure-readonly.ready.v1','handoff':hp,'publication_index':idx,'passed':True,'original_B_failed':True})
print(json.dumps({'handoff':hp,'ready':ready,'public_index':idx,'local_checks':len(checks)},sort_keys=True))
