"""Package existing successful readonly evidence, without scientific execution."""
import gzip, hashlib, io, json, struct, tarfile
from fractions import Fraction
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
def ident(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():assert path.read_bytes()==raw,str(path)
 else:
  with path.open('xb') as f:f.write(raw)
 assert path.read_bytes()==raw
def js(name,obj):save(ROOT/name,(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
def pin(path):return {'path':str(path),**ident(path.read_bytes())}
def load(name):return json.loads((ROOT/'v2/originals'/name).read_bytes())
def rat(r):return Fraction(int(r['numerator']),int(r['denominator']))
def rr(f):return {'numerator':str(f.numerator),'denominator':str(f.denominator)}
for version in ('v1','v2'):
 src=BASE/('repo_audit_runtime_v3_typed_'+version)
 for p in sorted(src.rglob('*')):
  if not p.is_file() or 'transport_chunks' in p.parts:continue
  save(ROOT/'frozen_evidence'/version/p.relative_to(src),p.read_bytes())
a=load('NATIVE_WIRE_AND_LOCAL_ARITHMETIC.json');b=load('TYPED_CHAIN_AND_NUMERIC_ARRAYS.json');g=load('COMPLETE_TYPED_READBACK.json');result=load('READBACK_RESULT.json');process=load('PROCESS.json')
def summary(rows):
 assert all(r['passed'] and rat(r['absolute_error'])<=rat(r['tolerance']) for r in rows)
 e=max(rows,key=lambda r:rat(r['absolute_error']));q=max(rows,key=lambda r:rat(r['absolute_error'])/rat(r['tolerance']))
 return {'comparisons':len(rows),'exact_zero_errors':sum(rat(r['absolute_error'])==0 for r in rows),'maximum_absolute_error':{'label':e['label'],'exact':e['absolute_error'],'display_float':float(rat(e['absolute_error']))},'maximum_fraction_of_declared_tolerance':{'label':q['label'],'exact':rr(rat(q['absolute_error'])/rat(q['tolerance'])),'display_float':float(rat(q['absolute_error'])/rat(q['tolerance']))},'declared_gate':'abs(actual-word - exact-reference) <= 2^-42 * (1 + abs(exact-reference))','gate_changed_after_observation':False}
native_summary=summary(a['exact_saved_word_comparisons']);chain_summary=summary(b['local_actor_and_C0_bookkeeping'])
ndu=struct.unpack('<d',bytes.fromhex(result['array_native_result']['recursive_ndu_f64_le']))[0]
ce=struct.unpack('<d',bytes.fromhex(result['array_native_result']['external_ce_f64_le']))[0]
gradients=[r for r in b['array_rows'] if r['name'].startswith('gradient/')]
assert len(gradients)==22 and sum(r['bytes']//8 for r in gradients)==829263
findings={'schema':'ndu.runtime-v3.saved-readonly-findings.v1','passed':True,'result_source':pin(ROOT/'v2/originals/READBACK_RESULT.json'),'native_exact_local':native_summary,'chain_local':chain_summary,'original_callback_counts':a['original_callback_counts'],'original_primitive_scope':b['actual_primitive_scope'],'all_graphs':{'count':1111,'maximum_actual_descriptor_visits':max(r['descriptor_visits'] for r in g['captures']),'maximum_actual_depth':max(r['max_depth'] for r in g['captures']),'unique_immutable_NPY_buffers':g['unique_NPY_buffers'],'unique_immutable_NPY_bytes':g['unique_NPY_bytes'],'complete_result_capture':g['complete_result_capture']},'original_values':{'recursive_NDU':{'display':ndu,'f64_le':result['array_native_result']['recursive_ndu_f64_le']},'external_CE':{'display':ce,'f64_le':result['array_native_result']['external_ce_f64_le']}},'gradient_blocks':gradients,'comparison_count_semantics':'960 native local and 614 bookkeeping comparisons are included within the 9167 total checks; they are not extra scientific calls.','not_claimed':b['not_claimed']+['Complete IEEE numerical error bound','Derivative of external CE or hard codec','Four-modality continuous resource allocation','Successful START tool response when the real response timed out']}
js('NUMERICAL_FINDINGS.json',findings)
handoff={'schema':'ndu.runtime-v3.typed-native-complete-handoff.v2','status':'PASSED_INDEPENDENT_READONLY','delivery_root':str(ROOT),'original_runtime':{'job':'1a2b626d667-d253-3ac35','status':'SUCCEEDED_UNCHANGED','source_manifest':result['original_source_manifest'],'journal':result['original_journal'],'remote_output':'/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v3/first_numeric_dispatch_v3','large_archives_and_numerical_array_pack':'Retained on ROG; not retransferred. Exact prior root full archive/array audit is inherited and independently pinned.'},'inherited_root_review':pin(ROOT/'frozen_evidence/v2/inputs/ROOT_SUCCESS_V3_ARCHIVE_AND_ARRAY_READBACK.json'),'actual_readonly':{'job':'1a2b64c2132-d253-3b20e','normal_exit':0,'normal_stdout_bytes':268,'normal_stderr_bytes':0,'complete_durable':True,'no_retry_timeout_cancel':True,'checks':9167,'source_manifest':pin(ROOT/'frozen_evidence/v2/source/SOURCE_MANIFEST.json'),'source_packet':pin(ROOT/'frozen_evidence/v2/SOURCE_PACKET.json'),'request':pin(ROOT/'frozen_evidence/v2/OPERATOR_REQUEST.original.json'),'input':pin(ROOT/'frozen_evidence/v2/INPUT_BINDING.json'),'start_response':pin(ROOT/'frozen_evidence/v2/OPERATOR_START.tool.json'),'status':pin(ROOT/'frozen_evidence/v2/OPERATOR_STATUS.tool.json'),'logs':pin(ROOT/'frozen_evidence/v2/OPERATOR_LOGS.tool.json'),'process':pin(ROOT/'v2/originals/PROCESS.json'),'result':pin(ROOT/'v2/originals/READBACK_RESULT.json'),'receipt':pin(ROOT/'v2/RECEIPT.original.json'),'archive':pin(ROOT/'v2/first_readback_v2.original.zip'),'archive_remote':'/home/qian-qi/work/ndu-runtime-v3-typed-readonly-29c21622-20261227-v2/first_readback_v2.original.zip','archive_members':30,'source_members':13,'AST_compile_only':10,'resources':json.loads((ROOT/'frozen_evidence/v2/source/PLAN.json').read_bytes())['resources'],'usage':process},'evidence':{'complete_1111_graphs':pin(ROOT/'v2/originals/COMPLETE_TYPED_READBACK.json'),'native_wire_and_960_local_comparisons':pin(ROOT/'v2/originals/NATIVE_WIRE_AND_LOCAL_ARITHMETIC.json'),'numeric_arrays_and_614_chain_comparisons':pin(ROOT/'v2/originals/TYPED_CHAIN_AND_NUMERIC_ARRAYS.json'),'all9167_checks':pin(ROOT/'v2/originals/ALL_CHECKS.json'),'complete_manifest':pin(ROOT/'v2/originals/FILE_MANIFEST.json'),'local_transport':pin(ROOT/'LOCAL_TRANSPORT_REVIEW_V2.json'),'findings':pin(ROOT/'NUMERICAL_FINDINGS.json')},'prior_readonly_failure':{'job':'1a2b645b8d7-d253-3b195','normal_exit':1,'normal_stdout_bytes':269,'normal_stderr_bytes':0,'checks_before_failure':7448,'exact_error':'Readonly check: scalar coefficient/increment originals 2','cause':'Audit incorrectly compared scalar public_binding to the five-field BUILD_BINDING; the real public_binding also contains HELLO-derived covariance_profile_digest. V2 binds this exact sixth field. Original scientific values and frozen tolerance are unchanged.','failure':pin(ROOT/'v1/originals/FAILURE.json'),'process':pin(ROOT/'v1/originals/PROCESS.json'),'archive':pin(ROOT/'v1/first_readback_v1.original.zip'),'archive_remote':'/home/qian-qi/work/ndu-runtime-v3-typed-readonly-29c21622-20261227-v1/first_readback_v1.original.zip','archive_members':25,'source_and_normal_evidence':str(ROOT/'frozen_evidence/v1'),'delta':pin(ROOT/'frozen_evidence/v2/V1_TO_V2.patch')},'start_timeout_and_observation':{'start_MCP_timeout_retained':True,'start_reissued':False,'new_key_after_timeout':False,'full_inventory_repeated':False,'first_inventory_pending':pin(ROOT/'frozen_evidence/v2/LOOKUP_PAGE_00.tool.json'),'second_inventory_timeout':pin(ROOT/'frozen_evidence/v2/LOOKUP_PAGE_01.tool.json'),'recovery':'Fixed owned first_readback_v2/PROCESS.json supplied actual audit_normal_job_id; the normal status/logs were read for only that job. No successful START payload is claimed.','direct_process_original':pin(ROOT/'frozen_evidence/v2/PROCESS_READ.tool.json')},'new_scientific_calls':0,'scientific_source_or_original_data_modified':False,'scope':result['scope'],'not_claimed':findings['not_claimed']}
js('FINAL_HANDOFF.json',handoff)
review=f'''# Runtime V3 完整 typed / native 只读核验

## 结果

独立只读 V2 作业 `1a2b64c2132-d253-3b20e` 正常退出 0，完整、持久的 stdout / stderr 为 268 / 0 B；9,167 项检查全部通过。原 Runtime 科学作业 `1a2b626d667-d253-3ac35` 的成功状态及全部原件保持不变。本次没有模型、编码器、native、LP、codec、目标读取、评分或有限差分调用。

V2 完整只读归档为 650,246 B、30 成员，SHA-256 `6a3459982ac2f89ca556042758aba640d2cef1b9eb0097b3d77aa17e91f15796`。本地重新核了整档 SHA、全部成员 SHA、CRC、EOF、清单和两路正常日志。约 358 MB / 286 MB 的原科学归档及 229,215,660 B journal 留在 ROG；完整科学归档、682 数组和 22 梯度块的先前 root 独立审阅通过固定原文 SHA 继承，未重复转运。

## 完整原链

本次独立遍历全部 1,111 个保存图、322 个事件、1,433 帧及 64 个 ACK；610 次调用的实际返回、记录、持久化一致。290 请求图、610 返回图、211 快照逐一对应；320 tick 请求事件与 20 个原 rollout 的 16 步保存状态及参数绑定。最大实际图访问 109,420，深度 10，均在事前 4M / 256 限额内；4,135 个不可变 NPY 缓冲共 213,025,936 B，未实例化原科学类。

完整结果定位为 `snapshot_000821_worker_complete_result`，frame 1431，frame SHA `ab5147b09d7aca0b9ae84265e804d8015687a4d2c1e7485ac866df81ae20082a`。对应完整 manifest、graph、字段和原值保存在 COMPLETE_TYPED_READBACK.json，不凭名称推测序号。

保存的 native 线协议共有 HELLO + 20 LINEARIZE + 20 VJP + QUIT，即 42 个请求/返回事务。20 个新原始句柄分别与对应 VJP 配对；167 回调逐个保留，包括 20 份 scalar 请求/返回及 20 份 reverse 请求/返回。原 owner、完整状态、路径、条件概率、费用、输出与 source pin 全链相连。全部 682 数组匹配原数值 pack 描述符；22 梯度块共 829,263 F64 词，原 actor 48 词的聚合另作保存词核对。

## 数值结论及边界

960 个 native 局部比较按保存 F64 词解释为精确有理数，对二原子 raw-weight law 的均值、协方差、cross moment、Z 及固定原 mean / Z seed 的局部 VJP 逐项比较。所有比较均通过事前冻结的 `2^-42 * (1 + abs(reference))` 门；最大绝对误差约 {native_summary['maximum_absolute_error']['display_float']:.17g}，最大误差 / 门限比约 {native_summary['maximum_fraction_of_declared_tolerance']['display_float']:.17g}。另 614 个 C0 与 actor 伴随记账比较通过，最大绝对误差约 {chain_summary['maximum_absolute_error']['display_float']:.17g}。逐项精确分子、分母、实际 F64 字和门限完整保存。

原递归 NDU 字为 `cbf11ea57ed8e43f`，即 {ndu:.17g}；外部 CE 字为 `06129a334e95e73f`，即 {ce:.17g}。这是原值的读回，不是新科学运行。本审未重做完整物理伴随，未重算 exp / log / tanh / sqrt，不证明整个 IEEE 图误差，不提供硬 codec 导数、外部 CE 梯度、成本校准、泛化或性能提升结论。Increment ABI 的 duration bar 为 0 仅指该局部 ABI 显式字段，不能删除调用方通过 increment / utility / weight 的时间链。

## 保留的失败与工具不确定性

V1 只读作业 `1a2b645b8d7-d253-3b195` 保留 FAILED，7,448 项记录和完整 25 成员归档均保留。其首错是审计把含 `covariance_profile_digest` 的 scalar `public_binding()` 与五字段 BUILD_BINDING 强比。原 client 源及 HELLO 返回支持该额外字段；V2 仅按实际 ABI 绑定它，并显式准入原 V1 失败。数学式、误差阈值和资源上限未变。

V2 首次 START 工具响应为 MCP timeout，实际作业只启动一次。随后共享 inventory 一次返回 pending、一次返回 time-budget error，两个原响应均保留。未把空观察解释为无作业，未重发 START 或换 key；从固定 owned 输出 PROCESS 恢复唯一实际 job，再读该 job 的正常终态和完整两流。交接不会补造成功 START 返回。

只读 PROCESS 实测 wall {process['wall_seconds']:.9f} s，user {process['user_seconds']:.6f} s，system {process['system_seconds']:.6f} s，最大 RSS {process['max_rss_KiB']} KiB。该时间仅为本次审计，不能作为原模型计算性能。

## 复核入口

FINAL_HANDOFF.json 给出源、输入、请求、正常流、完整结果、两个归档和失败的绝对路径及 bytes / SHA；PUBLICATION_INDEX.json 枚举交付文件。verify_local_transport.py 仅验证已保存传输响应与紧凑归档；build_delivery.py 仅整理保存报告和有理数误差摘要，均不接触科学执行器。源文件和大科学原件保持原样。
'''
save(ROOT/'REVIEW_ZH.md',review.encode())
exclusions={'transport_chunks':'Exact tool response identities/cursors are retained in LOCAL_TRANSPORT_REVIEW; original raw responses stay in the immutable source evidence directories.','METADATA_BACKUP.tar.gz':'Separate redundant remote durability copy, not scientific authority.','PUBLICATION_INDEX.json':'Index cannot include its own hash.','READY.json':'Final companion entry lists index and handoff identities.','backup_controls':'Separate create/readback responses for the redundant metadata copy.'}
files=[]
for p in sorted(ROOT.rglob('*')):
 if not p.is_file() or p.name in ('PUBLICATION_INDEX.json','READY.json','METADATA_BACKUP.tar.gz') or 'backup_controls' in p.parts:continue
 files.append({'name':p.relative_to(ROOT).as_posix(),**pin(p)})
js('PUBLICATION_INDEX.json',{'schema':'ndu.runtime-typed-delivery-publication.v2','root':str(ROOT),'files':files,'exclusions':exclusions,'original_scientific_source_unchanged':True,'large_originals_remote_only':True})
# Only new metadata and the frozen sources / normal controls need an additional
# remote mirror. Detailed originals already exist in the two authoritative ZIPs.
chosen=[p for p in sorted(ROOT.rglob('*')) if p.is_file() and (p.parent==ROOT or 'frozen_evidence' in p.parts) and p.name not in ('METADATA_BACKUP.tar.gz','READY.json') and 'backup_controls' not in p.parts]
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w',format=tarfile.PAX_FORMAT) as t:
 for p in chosen:
  raw=p.read_bytes();info=tarfile.TarInfo(p.relative_to(ROOT).as_posix());info.size=len(raw);info.mode=0o600;info.mtime=0;info.uid=info.gid=0;info.uname=info.gname='';t.addfile(info,io.BytesIO(raw))
archive=gzip.compress(buf.getvalue(),compresslevel=9,mtime=0);assert len(archive)<=1<<20
save(ROOT/'METADATA_BACKUP.tar.gz',archive)
print(json.dumps({'handoff':pin(ROOT/'FINAL_HANDOFF.json'),'index':pin(ROOT/'PUBLICATION_INDEX.json'),'publication_files':len(files),'metadata_backup':pin(ROOT/'METADATA_BACKUP.tar.gz'),'metadata_members':len(chosen)},sort_keys=True))
