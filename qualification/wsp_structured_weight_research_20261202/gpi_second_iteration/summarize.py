"""Read-only descriptive aggregation of the already sealed single GPI2 run.

No selection, model evaluation, optimization, graph loading, or policy DP.
"""
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import shutil
import time
import zipfile

ROOT = Path(__file__).resolve().parent
START = (time.process_time(), time.monotonic())

def read(path):
    return json.loads(Path(path).read_text())

def pin(path):
    b = Path(path).read_bytes()
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def unpack(x):
    return F(int(x['numerator_hex'], 16), int(x['denominator_hex'], 16))

def pack(x):
    return {'numerator_hex': format(x.numerator, 'x'), 'denominator_hex': format(x.denominator, 'x')}

def save(path, value):
    with Path(path).open('x') as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        f.write('\n')

plan = read(ROOT / 'PROTOCOL_FROZEN.json')
result = read(ROOT / 'actual_v1/RESULT.json')
assert pin(ROOT / 'actual_v1/RESULT.json')['sha256'] == '0b2d3fa28f05cade0c561b87523a7ea559d33bb19b8251ecbc6549122efacdfa'
assert result['status'] == 'PASS'
parent_spec = plan['inputs']['values']
assert pin(parent_spec['path']) == {k: parent_spec[k] for k in ('bytes', 'sha256')}
parents = read(parent_spec['path'])['worlds']
world_pins = {x['world']: {k:x[k] for k in ('bytes','sha256')} for x in result['values_files']}
changes, intersections, transitions = [], [], Counter()
for parent in parents:
    path = ROOT / 'actual_v1' / (parent['id'] + '.VALUES.private.json')
    assert pin(path) == world_pins[parent['id']]
    child = read(path)
    for state, (keep, current, new) in enumerate(zip(parent['keep_actions'], parent['candidate_actions'], child['candidate_actions'])):
        if current != new:
            item = {'world':parent['id'], 'state':state, 'parent_action':current, 'new_action':new}
            changes.append(item)
            transitions[(current,new)] += 1
            if keep != current:
                intersections.append({**item, 'KEEP_action':keep})
assert len(changes) == 20
assert intersections == [{'world':'OOD_007','state':532,'parent_action':1,'new_action':2,'KEEP_action':2}]
target = next(w for w in result['worlds'] if w['world'] == 'OOD_007')
assert unpack(target['relative_to_current']['root_gain']['exact']) == unpack(plan['target']['exact_advantage'])
rows = []
for w in result['worlds']:
    new = unpack(w['candidate_root_value']['exact'])
    delta_current = unpack(w['relative_to_current']['root_gain']['exact'])
    delta_keep = unpack(w['relative_to_KEEP']['root_gain']['exact'])
    for key in ('relative_to_current','relative_to_KEEP'):
        assert unpack(w[key]['root_gain']['exact']) == unpack(w[key]['root_gross_gain']['exact']) - unpack(w[key]['root_fee_gain']['exact'])
    rows.append({'world':w['world'], 'root':w['root'], 'states':w['states'],
                 'KEEP_root':{'exact':pack(new-delta_keep),'display':float(new-delta_keep)},
                 'parent_root':{'exact':pack(new-delta_current),'display':float(new-delta_current)},
                 'new_root':w['candidate_root_value'], 'relative_to_current':w['relative_to_current'],
                 'relative_to_KEEP':w['relative_to_KEEP']})
solver = read(ROOT / 'actual_v1/SOLVER_PROPOSAL.private.json')
summary = {'schema':'hepta.gpi2.safe_aggregate.v1','classification':'Post-run descriptive aggregation of the fixed single attempt; no new candidate or model execution.',
           'source':plan['source'],'result':pin(ROOT/'actual_v1/RESULT.json'),
           'frozen_protocol':pin(ROOT/'PROTOCOL_FROZEN.json'),'candidate':result['candidate'],
           'parent_sha256':result['parent_sha256'],'anchor_sha256':result['anchor_sha256'],
           'constraints':result['constraints'],'A':result['A'],'b_solver':result['b_solver'],
           'work':result['work'],'gates':result['stored_exact_gates'],
           'weak_duality':result['diagnostics']['step_inner_weak_duality'],
           'solver':{k:solver[k] for k in ('success','status','message','iterations','finite','cost')},
           'target':plan['target'],'target_actual_root_gain_equals_predeclared_advantage_exactly':True,
           'relative_to_parent':{'negative_states':sum(w['relative_to_current']['negative_states'] for w in rows),
                                 'positive_states':sum(w['relative_to_current']['positive_states'] for w in rows),
                                 'positive_roots':sum(unpack(w['relative_to_current']['root_gain']['exact'])>0 for w in rows),
                                 'action_changes':len(changes)},
           'relative_to_KEEP':{'negative_states':sum(w['relative_to_KEEP']['negative_states'] for w in rows),
                               'positive_states':sum(w['relative_to_KEEP']['positive_states'] for w in rows),
                               'positive_roots':sum(unpack(w['relative_to_KEEP']['root_gain']['exact'])>0 for w in rows),
                               'action_changes':sum(w['relative_to_KEEP']['action_changes'] for w in rows),
                               'root_gain_sum':pack(sum((unpack(w['relative_to_KEEP']['root_gain']['exact']) for w in rows),F()))},
           'original_42_repairs_changed_only_at_target':intersections,
           'transition_counts':[{'from':a,'to':b,'count':n} for (a,b),n in sorted(transitions.items())],
           'scope':result['scope']}
safe = ROOT / 'safe_publication'
safe.mkdir(exist_ok=False)
for name in ('program.py','run_once.py','summarize.py','PROTOCOL_DRAFT.json','PROTOCOL_FROZEN.json','MATHEMATICAL_SPEC.md','EXTERNAL_COST.json','stdout.txt','stderr.txt'):
    shutil.copyfile(ROOT/name, safe/name)
shutil.copyfile(ROOT/'actual_v1/COMPLETE_COST.json',safe/'PROGRAM_COMPLETE_COST.json')
shutil.copyfile(ROOT/'actual_v1/STORED_EXACT_GATES.json',safe/'STORED_EXACT_GATES.json')
save(safe/'RESULT_SUMMARY.json',summary)
save(safe/'ROOT_COMPARISON.json',rows)
save(safe/'ALL_20_ACTION_CHANGES.json',changes)
table='\n'.join('| {world} | {parent:.10f} | {new:.10f} | {gain:.10f} | {keep:.10f} | {pos} | {flips} |'.format(
    world=w['world'],parent=w['parent_root']['display'],new=w['new_root']['display'],gain=w['relative_to_current']['root_gain']['display'],
    keep=w['relative_to_KEEP']['root_gain']['display'],pos=w['relative_to_current']['positive_states'],flips=w['relative_to_current']['action_changes']) for w in rows)
report='''# 从精确收益归因到第二次 Q147 权重程序：一次求解的完整结果

## 结果与范围

冻结的一次 GPI2 提案通过全部门。新 checkpoint SHA 为 0a0224071fca6c2f22387d0b559c00062d4578c2627012e36d53b8e038ad1d43；完整实际 RESULT 的 SHA 为 0b2d3fa28f05cade0c561b87523a7ea559d33bb19b8251ecbc6549122efacdfa。目标 OOD007 根相对父模型 0cc 精确增加 0.12854955242999863，与求解前唯一指定的 READ 抽象策略机会完全相等。其余 15 根不变，8,688 个状态中 0 下降、33 提高。

这是在原 16 个已经消费的开发图上的第二次自适应 GPI 迭代。没有读取 fresh128，没有新增训练数据或世界，没有神经网络反向传播，没有部署或修改运行中的模型。验证严格指向这些固定图和固定执行语义，不据此宣称市场收益或未见环境泛化。

## 从机会到约束

前一阶段精确归因发现：0cc 在 OOD007/532 选择 WAIT，但按其全部下游修复后的价值，READ 的优势为 +0.12854955242999863。此次取每个状态的完整 V_0cc 为下界；普通状态保留 0cc 动作作为安全 witness，仅要求它压过不安全动作。唯一目标额外要求 READ 压过全部合法竞争动作，包括本来同样安全的 WAIT。

这项目标强化在求解前已获审查并记入 history。若只要求 READ 压过不安全动作，原 WAIT 仍可能获胜，零修改可能成为最小范数解，根本没有落实计划中的动作变化。没有在观察求解结果后更换目标或门槛。

所有约束共 3,216 个精确唯一行、3,694 个成员比较，目标涉及 4 个竞争动作。只解一次 SLSQP，2 迭代；目标是相对 0cc 的最小平方步长，使用解析目标梯度与约束 Jacobian。它避免的是神经网络 backprop 和全模型训练，不是禁止任何数学导数。

## 权重与浮点验收

147 个 Q 参数字改变，所有其它模型字段及 B49 逐字语义保持。存储后参数重新解析核验。步长平方为 0.01604662858413414；相对原 cce6 anchor 的距离平方为 0.021986523023427566，占原 R0 平方预算的 0.0572850599827495。所有精确 INNER 行满足，最小 slack 为 1.4549644431095421e-11，没有容差放行。

步长目标中心是 0cc，但范数硬门和舍入上包仍以原 cce6 为中心；没有把允许半径重置到新父模型周围。该固定分支的精确 primal 为 0.00802331429206707，合法非负乘子给出的 dual 为 0.0080233141404528，差为 1.516142708450997e-10。它只证明这一 witness 分支的最小步长接近最优，不能表示全局 NDU 最优或最少改动参数。

随后实际执行全部 26,064 个 Q49 source49 RN 行，得到 8,688 个真实 argmax，再做全 16 图的精确 Fraction 策略值、gross 与 fees。每个实际动作都落入安全集合，目标实际为 READ。这里的收益不是以精确实数线性打分代替浮点执行而得到的。

## 逐图端到端结果

所有行相对 0cc 的负状态数均为 0。

| 图 | 0cc 根值 | 新根值 | 相对 0cc 根增益 | 相对 KEEP 根增益 | 相对 0cc 正状态数 | 动作变化数 |
|---|---:|---:|---:|---:|---:|---:|
TABLE_PLACEHOLDER

相对原 KEEP，全状态 0 下降、132 提高；6 个根提高、10 个保持原值，16 根增益和为 0.9911774677555977，平均为 0.061948591734724855。新策略相对 KEEP 的动作变化为 60 个。

OOD007 相对 0cc 的 gross 增加 0.07653144825428902，fees 减少 0.05201810417570962，两者精确组合成根净增益。该图只有目标 532 一个动作改变；原来 42 个修复动作中也只有这个目标变回 READ，另外 41 个保持，因此原 36 个根不可达修复没有被删除。共享权重同时在其它图改变了 19 个动作，它们及全部状态价值均保留在证据中，没有只挑目标根报告。

这支持“根据完整下游价值规划，再把动作要求编译成共享参数修改”的具体过程。它不是单个权重的干预因果证明，也不能把 147 词编辑称作最小权重支持。

## 实际成本

外部 wait4 计入整个 Python 子进程：12.133981 CPU 秒、12.151398462 秒 wall，最大 RSS 402,840 KiB。第一阶段（读取绑定输入、构造并序列化全部约束、求解）约 5.990960 CPU 秒；第二阶段（存储精确门、dual、全部 RN、完整值与费用输出）约 5.977126 CPU 秒。求解器本体仅 0.048449 CPU 秒。完整 PROGRAM_COMPLETE_COST 与外部收据包含最终写出，而 phase_costs 在最终 RESULT 写出前截取，两者范围明确区分。

目标/约束函数调用为 2/3 次，目标/约束 Jacobian 为 2/2 次。实际 RN 包含各 1,277,136 次精确乘与加。基线 RN、基线策略 DP、backbone forward、神经 backprop、新世界与 live mutation 均为 0。

12.13 CPU 秒不包含此前原图/隐藏表示捕获、0cc 提案与历史筛选、LLM 推理、源码审查、独立同行核验、文件持久化和报告整理。其成本没有伪装成零；此前阶段由各自原收据记录。本次也不能直接与旧 3,099 行、原中心的 FISTA/Hildreth 时间作受控效率比较，因为此次问题已有新的 floor、3,216 行和不同步长中心。

## 可追溯证据

完整科学运行已封存为 WSP_GPI_SECOND_ITERATION_COMPLETE_20261202_v1.zip，86 个文件，14,642,423 bytes，SHA 05c9efbb895d79acc3a10ed7645be86e3f163a2434a3514e3d4ad75873f94a65。其中含原 16 图及所有绑定输入、完整候选、全部约束/乘子、原始 RN 词、逐状态动作与 V/G/C。安全子集保留源码、冻结协议、全部根表、20 动作变化清单、聚合证书和完整计算成本；不含私有模型、隐藏表示、图或系数矩阵。
'''.replace('TABLE_PLACEHOLDER',table)
(safe/'REPORT_ZH.md').write_text(report)
save(safe/'REPORT_AGGREGATION_COST.json',{'cpu_seconds':time.process_time()-START[0], 'wall_seconds':time.monotonic()-START[1],
     'source':pin(Path(__file__)),'model_evaluations':0,'graph_reads':0,'optimizer_calls':0,'scope':'Post-run aggregation and safe report assembly only; excludes ZIP creation.'})
files={f.name:pin(f) for f in sorted(safe.iterdir()) if f.is_file()}
save(safe/'SAFE_MANIFEST.json',{'files':files,'original_complete_result':pin(ROOT/'actual_v1/RESULT.json'),
     'excluded':['full models','graphs','H','private per-state value vectors','constraint coefficient matrices','solver parameters/multipliers']})
archive=ROOT/'WSP_GPI_SECOND_ITERATION_SAFE_PUBLICATION_20261202_v1.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for f in sorted(safe.iterdir()):
        z.write(f,f.name)
print(json.dumps({'safe_directory':str(safe),'archive':str(archive),**pin(archive),'files':len(list(safe.iterdir()))},sort_keys=True))
