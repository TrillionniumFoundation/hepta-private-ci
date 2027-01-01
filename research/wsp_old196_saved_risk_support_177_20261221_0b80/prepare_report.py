"""Format only the completed saved aggregate; no target module or raw case read."""
from pathlib import Path
import csv
import hashlib
import io
import json

ROOT = Path(__file__).resolve().parent
raw=(ROOT/'downloaded_output/RESULT.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='dfcdbf21027dc51019505b4399b7147978b2ff61e19a9d767de7a109352d2d55'
result=json.loads(raw)
arms=result['arms']
columns=['arm','changed_actions','all_state_unsafe','parent_reachable_unsafe',
         'candidate_reachable_unsafe','candidate_reachable_negative_A','candidate_reachable_positive_B',
         'candidate_reachable_both','first_bad_support','root_bad','candidate_support_gate_worlds']
buffer=io.StringIO(newline='');writer=csv.DictWriter(buffer,fieldnames=columns);writer.writeheader()
for arm in arms:
    writer.writerow(dict(arm=arm,**{k:result['arm_statistics'][arm][k] for k in columns[1:]}))
with (ROOT/'ARM_COMPARISON.csv').open('x') as handle:handle.write(buffer.getvalue())
table=['| 旧臂 | 动作改变 | 全状态拒绝 | 父支撑拒绝 | 候选支撑拒绝 | first-bad 节点 | 根状态拒绝 | 支撑门合格世界 |',
       '|---|---:|---:|---:|---:|---:|---:|---:|']
for arm in arms:
    row=result['arm_statistics'][arm]
    fields=['changed_actions','all_state_unsafe','parent_reachable_unsafe','candidate_reachable_unsafe',
            'first_bad_support','root_bad','candidate_support_gate_worlds']
    table.append('| '+arm+' | '+' | '.join(f'{row[k]:,}' for k in fields)+' / 177 |')
parts=['| 旧臂 | A<0 | B>0 | 两者同时 | 拒绝并集 |','|---|---:|---:|---:|---:|']
for arm in arms:
    row=result['arm_statistics'][arm]
    fields=['candidate_reachable_negative_A','candidate_reachable_positive_B','candidate_reachable_both','candidate_reachable_unsafe']
    assert row[fields[0]]+row[fields[1]]-row[fields[2]]==row[fields[3]]
    parts.append('| '+arm+' | '+' | '.join(str(row[k]) for k in fields)+' |')
report='''# 旧七臂真实保存动作：共同阈值风险门与正支撑审计

## 结论与边界

固定 177 个已曝光开发世界、76,984 个状态的一次审计已经完成。七个旧权重方案均未通过覆盖全部177世界的“候选自身可达支撑联合充分门”。这是一项可定位的接纳障碍：它不等于重新测得七臂的收益下降或 CVaR 上升，本次没有重算这些策略的收益或支付分布。

此次核对的是已经执行过的真实旧动作字节与已经保存的精确风险门，不是新训练或新权重。所有参数身份、父动作、世界轴、原评价图和门的共同阈值均逐SHA绑定。实际作业 `1a29d12c076-d253-92e6` 原身份 durable succeeded、exit0，完整 stdout187字节、stderr0，未重试。

## 可达性改变了诊断

TABLE

每个“状态”计数都按(world,state)轴相加，不是概率或访问频次。各臂的父支撑计数和候选支撑计数不是包含关系，也不能用二者的差来推断新增状态的精确数量；这需要显式集合交集。本表分别保存这两个集合，防止用父策略的访问路径替代候选路径。

Belief49在154个世界中通过候选支撑门，另外23个世界有拒绝；其候选可达拒绝41个、first-bad节点23个。相比全状态2,377个拒绝，可达性明显缩小了必须关注的范围。但把它缩小到父支撑25个拒绝仍不充分，因为候选可以改变后续访问路径。

Q147在48个世界通过，另外129个世界存在可达拒绝。其147个first-bad节点多于失败世界数，反映一世界的不同正支撑分支可能各有第一个拒绝。joint196、PGD500和PGD2000的本次汇总计数相同；这张表本身不另证三个策略逐字相同。

## 拒绝来自哪里

PARTS

A是保存的父策略期望支付优势；B是保存的共同eta、全部允许前缀费用区间上的最大hinge优势。A<0阻断均值非降的逐状态充分条件；B>0阻断固定eta的风险非升充分条件。两者可以同时出现，因此表中用精确并集计数，不相加重复计算。

first-bad表示存在一条此前全部通过联合门的正支撑前缀，在该状态首次被门拒绝。它不是所有路径共有的首次状态，也不是有多大概率发生。B的最大化费用点未必等于展示的某条支撑路径的实际费用；本次不传播费用或概率，也不把B>0展示成该路径真实发生的尾损失。

预设kappa=(0,1/4,1,4)的四类标量充分门也没有任何一臂在全部177世界的候选支撑上通过。所有门均为充分而非必要条件，失败不排除候选在聚合意义上仍有收益。

## 数学保证的正确范围

若某个确定候选在自身所有正概率可达状态都满足A>=0、B<=0，固定父continuation的望远镜等式给出同一own law的期望支付非降，以及共同eta的hinge非升。eta固定为84307385024375687/72057594037927936，是原177世界均匀父混合分布的最优阈值，尾质量1/20。因此全候选支撑门通过足以推出该均匀混合分布CVaR95非升。

此定理不保证逐世界CVaR95非升，也不保证严格增益；未覆盖independent law、动态模型误差、真实市场价格或新增控制器执行成本。研究标量化不等于已注册的生产NDU。本次的完整177门没有通过，故不从局部合格世界数推导全局准入。

## 实际工作与成本

先在实际输入白名单为空时完成8个小DAG的独立完整路径参照：32次合成BFS、17条首拒绝路径witness、25个直接Fraction标量对照、2个概率支撑行夹具和8个非法输入拒绝均通过。之后一次读取15个metadata与1,770个固定载荷，共16,522,703字节；own/risk总展开133,351,147字节。

真实审计逐一核58,214条continuation行、83,478条原边、289,166个合法动作和76,984个父零优势锚。实际执行2,832次布尔BFS，99,825次节点访问和103,664次支撑边访问。没有新增模型/头前向、argmax、价值或分布DP、LP、梯度、世界、概率占用传播或权重选择。

该作业fsync后CPU快照4.634561468秒，wall快照5.345245177857578秒；max RSS33,224KiB。全部540个输出文件及原锁共4,615,042字节，低于原32MiB帽；原H外层完整终态另有回执。时间快照不冒充解释器teardown后的整个进程CPU。已有40.4秒共同风险门构造、原神经前向/训练和动作导出成本没有因复用而消失，不把本次4.63秒写成全部研究成本。

## 证据与后续

完整结果为[RESULT.json](downloaded_output/RESULT.json)，比较表为[ARM_COMPARISON.csv](ARM_COMPARISON.csv)，数学与边界见[METHOD_AND_SCOPE_ZH.md](METHOD_AND_SCOPE_ZH.md)。冻结protocol SHA为5f9d8f07b8b786fe834b815fae4226a79e5f4acabdb99659db39943f8fc25bf6；RESULT SHA为dfcdbf21027dc51019505b4399b7147978b2ff61e19a9d767de7a109352d2d55。v1/v2未执行草稿及预Fraction词法修订、同行审阅、原H请求和全日志均保留。

逐状态FLAGS、候选/父/first-bad支撑及首拒绝路径保留于私有ROG完整归档；公开仅源码、合同、汇总和调度证据。Library配额已满，未重新发起上传，也不声称Library保存成功。

这些结果支持下一项独立研究问题：在旧候选已选择的动作中，保留门允许的动作，对拒绝动作回退父策略，能否保留有用收益？这个过滤器会增加显式控制容量，不等于现有神经权重已经修复。它尚未在本次事件中构造或求值；需要新的冻结合同与真实策略支付分布评价。
'''.replace('TABLE','\n'.join(table)).replace('PARTS','\n'.join(parts))
with (ROOT/'REPORT_ZH.md').open('x') as handle:handle.write(report)
print(json.dumps({'saved_aggregate_sha256':hashlib.sha256(raw).hexdigest(),'report_bytes':len(report.encode()),
    'csv_rows':7,'target_imports':0,'new_graph_or_model_computations':0}))
