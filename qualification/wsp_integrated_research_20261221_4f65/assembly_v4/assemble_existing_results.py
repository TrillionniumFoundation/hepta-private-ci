"""Assemble completed receipts, without scientific execution."""
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import hashlib, json, re
R=Path('/workspace/scratch/4f65de059a71')
O=R/'owner_inputs/integration_summary_publication_v4'
P=R/'deliverables/Hepta_WSP_Integrated_Research_20261221_4f65_ZH.md'
L=R/'deliverables/Hepta_WSP_Execution_Ledger_20261221_4f65.json'
def read(s):return json.loads((R/s).read_bytes())
def pin(s):
 b=(R/s).read_bytes();return dict(path=s,bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
for p,expected in [(P,'435ef2a004f22e3a2a0c2b4b466072172c19979591ffdf3098f0cbde673f06bd'),(L,'d545e41475a472ad184c6e956b16b63d6a8d5c6792fcfdac6a1639d42d6c9195')]:
 assert hashlib.sha256(p.read_bytes()).hexdigest()==expected
assert not (O/'ASSEMBLY_RECEIPT.json').exists()
now=datetime.now(timezone.utc);local=now.astimezone(ZoneInfo('America/New_York'))
t=P.read_text()
def paragraph(prefix,new):
 global t
 t,n=re.subn(r'^'+re.escape(prefix)+r'[^\n]*$',lambda _:new,t,flags=re.M)
 assert n==1,(prefix,n)
paragraph('本版汇总时点：','本版汇总时点：'+local.strftime('%Y-%m-%d %H:%M:%S EST')+'（'+now.strftime('%H:%M:%S UTC')+'）。新增阶段优先说明本版变化，历史步骤保留各自时点与成本。六文件Rust最终矩阵和真实artifact控制器未完成。')
paragraph('当前接续状态：','当前接续状态：同目标B49两臂均被原保护门拒绝。Laya同条件外域排除任意≤4位置的23/31个原错误行，全部768位置仍排除12/31。Q147原保护线段的RN32存储像已排除；126单安全动作组的旧固定乘子未判定。完整196维HIA R4的76例功能资格及两份真实历史参数互操作均通过独审。旧七文件Rust两nextest与release通过、两Clippy失败；六文件两Clippy和跨度审计通过，最终八门运行中。pocket4 05:28受限盘点仍无所选候选完成后的可用未来窗口。')
t=t.replace('\n## 1. 主要判断','\n'+(O/'NEW_COMPLETED_STAGES_ZH.md').read_text()+'\n## 1. 主要判断',1)
paragraph('- PRICE 两层编辑受真实位置和预算限制；','- PRICE原前四位置条件排除31/31；任意≤4位置条件排除23/31，全部768位置外域条件排除12/31，均保留原误差和预算条件。')
paragraph('下一步仅使用这份已保存对偶，','随后仅使用这份保存对偶，在原精确行、原盒和R4上完成了支持函数界检验，见下一节；没有重新求解、生成候选或调用模型。')
paragraph('这排除了原精确实数`q_R3→q_e6`线段','这首先排除了原精确实数线段。随后另立合同完成了RN32存储像排除，见本版新增结果；均不排除整个Q147域、NumPy/native浮点argmax域或所有能改善根值的策略。')
paragraph('v2闭合了原F64/dyadic128盒到F32格点的规划步骤。','v2闭合了原F64/dyadic128盒到F32格点的规划步骤。随后完整196维原参考R4已实现并完成76例功能资格和真实两点互操作，见本版新增结果；不能以几何通过代替行为质量。')
t=t.replace('e2203956854009a1332940b4cbfb60ae6a3ce76f049f274a87a6b92a5532bc91','e2203956854009a132940b4cbfb60ae6a3ce76f049f274a87a6b92aa5532bc91')
t=t.replace('最后release步骤已启动、尚未取得终态，不能称完整矩阵通过。','最后release已自然通过，CPU1289.533191秒、wall823.077345秒。两Clippy失败仍使完整矩阵不通过。')
paragraph('四文件准备阶段只运行format，','四文件准备阶段仅format，CPU5.258189秒、wall5.328402547秒；后续实际执行、取消、第五/第六文件修订和最终矩阵均见本版新增结果。不能继续将准备状态当作当前进度。其他Python及平台发行检查单列。')
t=t.replace('当前集成分支为[e0712bc5](https://github.com/TrillionniumFoundation/hepta-runtime/commit/e0712bc5ac74761b9d85becd4e2ce6adc5ac36aa)。最新v2提交只增加实验/证据文件，不改变旧完整Rust矩阵的1,078文件输入；四文件lint overlay尚未并入该已发布身份。','当前集成分支为[28549306](https://github.com/TrillionniumFoundation/hepta-runtime/commit/285493065a23ac6dd5e54193cc827e3f08872f4b)，加入full196 R4实现、76例资格和真实两点证据；六文件lint修订仍在独立快照资格化，未并入此发布身份。')
paragraph('| PRICE 表示与编辑域 |','| PRICE表示与编辑域 | 原前四行排除31；任意≤4位置排除23；全768外域排除12，均有误差条件 | 研究新表示/编辑域合同，保留公平对照 |')
paragraph('| Q147 共享参数可实现性 |','| Q147共享参数可实现性 | 原固定227表和原线段RN32像已排除；126必要组固定乘子未证 | 一次必要SOCP及精确后验，再处理38个多安全动作组 |')
paragraph('| 原生完整预算 |','| 原生完整预算与事务 | dyadic128盒44调用、full196 R4功能76调用与真实两点均独审通过 | 新host资格及真实gzip/F64控制器的编辑、拒绝与恢复 |')
paragraph('| 当前接续工程 |','| 当前接续工程 | 旧两nextest与release通过，两Clippy失败；六文件两Clippy和跨度审计通过 | 完成最终八门，发布完整源码与账本，补发行资格 |')
t=t.replace('`50c110da240ea904d1694ab5a00b96d1115b8c99` |','`627cc4d077fe1d90a06672feaabc5c08cb3058ee` |').replace('`c89680138cb0cca4c643d706245666bb87e3e922` |','`fc7cf5bc3bd24454f112dde9c02299bcf9f9e5a0` |')
t=t.replace('| 完整subject、两版planner、合成桥接与七文件修复 | `hepta-runtime/research/wsp-integration-20261221-4f65` — `e0712bc5ac74761b9d85becd4e2ce6adc5ac36aa` |','| subject、planner、full196 R4、真实两点与七文件修复 | `hepta-runtime/research/wsp-integration-20261221-4f65` — `285493065a23ac6dd5e54193cc827e3f08872f4b` |')
t=t.replace('后续矩阵、full196原生实现与新安全集合可实现性研究继续按独立阶段记账。','后续六文件矩阵、真实owner控制器和新安全集合研究继续按独立阶段记账。')
d=json.loads(L.read_bytes());stages=d['stages'];by={s['id']:s for s in stages}
def add(x):
 assert x['id'] not in by;stages.append(x);by[x['id']]=x
scope=dict(globals())
exec(compile((O/'ledger_new_stages.py').read_bytes(),str(O/'ledger_new_stages.py'),'exec'),scope)
d['assembled_at_user_timezone']=local.isoformat();d['assembled_at_utc']=now.isoformat()
d['assembly']=dict(schema='hepta.wsp.existing-results-only-assembly.v4',new_model_solver_training_native_calls=0,stage_count=len(stages),corrected_manual_log_sha=True)
d['integration'].update(current_runtime_integration_commit='285493065a23ac6dd5e54193cc827e3f08872f4b',current_runtime_integration_tree='5f8ba53f39f769dc8efd164ffd3f41a99d71032a',current_laya_branch_commit='627cc4d077fe1d90a06672feaabc5c08cb3058ee',current_neuron_branch_commit='fc7cf5bc3bd24454f112dde9c02299bcf9f9e5a0',six_file_lint_overlay_already_published=False,native_full196_functional_and_actual_interop_complete=True)
d['pending']=['N1 necessary Q147 SOCP and exact posterior; N0 NOT_PROVEN','Full six-action shared realization including 38 multi-safe groups with original protection/budget','Actual gzip/F64 controller and desktop qualification; cached rejection explicit','Final six-file eight-gate Rust matrix and platform/release qualification','B49 full-model provenance and matched-endpoint fixed177 value comparison; endpoints rejected','Laya representation/edit-domain contract and numeric-error scope','Pocket4 trustworthy order terminal evidence and original recovery gates','Independent future evaluation; current supports exposed']
P.write_text(t);L.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
receipt=dict(snapshot_utc=now.isoformat(),snapshot_user_timezone=local.isoformat(),stage_count=len(stages),output_report=pin(str(P.relative_to(R))),output_ledger=pin(str(L.relative_to(R))),new_scientific_execution=0)
(O/'ASSEMBLY_RECEIPT.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n');print(json.dumps(receipt,ensure_ascii=False))
