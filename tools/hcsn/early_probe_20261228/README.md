# 第一层 77 对连续读出

给定第一层仿射运算后实际的 drive 与 time，独立计算无历史状态时的一步 renewal、每类两条通道的差值和前两名。这里验证的是从这两个数组到分类结果的 HIA v9 原生 CPU 运算。未运行输入投影、归一化和仿射矩阵乘法，也没有执行其余层。自测只使用生成的数值数组，未接触任务语料或标签。

## 调用

在包含本目录及仓库模块的 Python 环境中运行，需要可导入 hepta.hia_agent_assembly 与 hepta.hia_core_api 的 Linux x86-64 HIA v9 编译器。每个 Probe 实例只编译一次。

```python
from tools.hcsn.early_probe_20261228.probe import Probe, gather_pairs

probe = Probe()
drive = gather_pairs(drive_matrix)
time = gather_pairs(time_matrix)
result = probe.run(drive, time)

scores = result["scores"]
winner = result["winner"]
runner = result["runner"]
margin = result["margin"]
inspect = result["critical"].nonzero()[0]
```

矩阵形状 N×width，至少 306 列。第 i 类取 r=16(i//4)+2(i%4) 和 r+1，0≤i<77。两条驱动和两个时间输入分别取实际值，不假设互为相反数或共用时钟。如果已经截取为 N×77×2，直接调用 probe.run。两项都必须是非空 float32 数组，drive∈[−2,2]，time∈[−6,6]，拒绝越界和非有限值。

`values` 是两条通道的一步响应。`scores` 为前者减后者，`score_words` 是对应的 Q29 整数。前两名优先选择较小下标，`top` 为最高分，`margin` 为其与次高分的差。所有分类结果保留原生输出。另有 f32 和 f64 前缀的 scores、winner、runner、margin、max_error。`summary` 含 HIA 编译摘要、输入输出摘要和误差计数。

## 计算边界

[early.hepta](early.hepta) 复用了仓库 q29_fields.hepta 的 mul29、phi29、expneg29、sigmoid29 和物理系数表达式。来源 SHA256 为 `546b62c7f92e289eb54d979a7a883e644270d1f166beecf63849f3f1b8b14dca`。主机把 F32 原始位零扩展到 u64。每类按 drive+、time+、drive−、time− 排列。HIA 检查长度和范围，自己完成最近偶数舍入至 Q29。驱动、时钟、更新与排名均在一个原生入口中处理。每条样本输入 2,464 字节，输出 1,872 字节，单批上限 425 条。

通道初值 b=ready=1/2。更新后输出 6(b′−3/8)，精确整理为 3(db+cross)+6rb−9/4。直接使用 Q29 系数，保留带符号值，不经过 q24_renewal 的系数右移与状态舍入。时间步长仍是 0.05+0.95·sigmoid(time)。phi 采用原有定点多项式，指数先缩小 16 倍再经四次平方。Q29、F32 和 F64 的运算与舍入规则不同，无法据此保证所有可达输入的排序一致。

独立校验按以下层次进行。

1. 用整数向量公式与稳定排序核对全部原生响应、差值和前两名，每条样本共 234 个字。任一字不符直接报错。
2. 调用仓库 renewal_evidence_20261228.runtime.scan 计算原始 F32 一步结果，另以 F64 直接计算指数和接近零的比值。测试还用 65 位 Decimal 检查一部分边界点。
3. 对每个样本，令 e 为原生与两套浮点对照在 77 个分数上的最大绝对差。若原生差距大于 2e，两套对照的第一名都必须相同，否则标记 `critical`。该条件利用本次实际观测到的全部误差，不是对新输入的统一先验误差界。`winner_disagreement` 标记实际第一名不一致。两个标志只用于复核，不替换原生结果。

## 数值压力测试

[stress.json](stress.json) 记录本机三组固定输入。最大误差均针对成对差值。

|输入|样本|整数逐字不一致|最大 F32 差|最大 F64 差|临界样本|与 F32 第一名不同|与 F64 第一名不同|
|---|---:|---:|---:|---:|---:|---:|---:|
|均匀随机|2048|0|1.107×10⁻⁶|2.327×10⁻⁷|0|0|0|
|端点、分支和微小值|196|0|5.644×10⁻⁷|4.837×10⁻⁸|34|7|19|
|前两类仅相差一档 F32|512|0|7.041×10⁻⁷|1.400×10⁻⁷|512|247|243|

最后一组有 199 次原生并列。首个示例两类的原生定点差值都为 245632476，按下标选 0，F32 也选 0，F64 选 1。这说明极小的数值误差仍可改变分类。三组只验证数值路径，不能估计任务准确率。

```bash
M=tools.hcsn.early_probe_20261228
python -B -m unittest "$M.test_probe"
python -B -m "$M.stress"
python -B -m "$M.probe" input.npz output.npz
```

命令行输入使用 drive 和 time 两个 N×77×2 数组。输出路径必须尚未存在，摘要单独打印为 JSON。
