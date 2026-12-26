# 截至 2026-12-26 16:06 UTC 的两仓增量复核

相对[前一轮](UPDATE38.md)，Hepta 主线新增八次提交，全部在 research，增加 92 条文件路径。原工作区与独立 x86-64 设备分别从历史快照和已核实的第 38 次快照重建到相同目录根，当前 20,586 条文件路径。逐次清单为 [39](main39.json)、[40](main40.json)、[41](main41.json)、[42](main42.json)、[43](main43.json)、[44](main44.json)、[45](main45.json)、[46](main46.json)。路径和对象核对不能代替逐一理解程序。

## 哪些推论有了实际支撑

- [55a5ac90](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/55a5ac90006959b4e75610a5cd8814305b2b4076) 的独立 PFG 资格与这里早前的 14 项结果去除 CPU、墙钟、RSS 后相同。算术成功，仍无新拟合质量证据。
- [4e41d77b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4e41d77bc19439ee1cee5f881855b27bdb3325f6) 至 [dd29a372](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dd29a372feda808ee91105c8a2985bfc907b833c) 从固定文件转向登记同布局的不同版本。对照主线和[本分支重定位复验](REGISTERED.md)，32 项、27 项预期拒绝及两个 profile 对应。进一步在两份实际输入上[执行 HIA](PATCH.md)，两个隔离候选的完整字节身份都与主线主机结果吻合。
- [26eb2d63](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805) 固定了 P641 主机事务的假服务试验，另外核对了保存的物理状态。这里直接执行原生值变换，不提供运行库服务的授权与部署证据。
- [f15a94dd](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f15a94dd057af45635070d3aa7cbe44a83924b0e) 报告旧 48 世界中 24,760 个物理状态的结果，原始 STOP 和两侧提交都合法，全部概率均偏离一半，原 decoder 排除了 STOP。若变化半径按概率取 1/64，至少 23,077 个状态仍触不到一半。主线用单次舍入的归一化共同偏移与继续分数比较。这里的 [HIA 试验](TERMINAL.md)只检验两个提交与停止之间的条件效用。两者的数值语义和动作集合不同。[整数复核](TERMINAL_EXACT.md)消除了数值试验中的动作差异。

## 改善原模型还不足以获得正效用

[独立计算](terminal_region.py)读取已公布的完整分数摘要和独立尾部质量复核，检查八条分布的 32 个指标以及 24 个支持函数恒等式。没有重新生成原始 PMF。[结果](terminal_region.json)给出固定分布重新计价的严格可行域。输入为上述 f15a94dd 的 result/RESULT.json、result/independent_pmf/terminal48_pmf_audit_q1.json 和 dd29a372 的 qualification_q1/RESULT.json，最后一份在复算目录命名为 codec_main.json。三个 SHA256 均固定。

设固定候选平均回报、95% 尾部平均损失和期望调用为 m、v、n，原策略为下标 0。即时 STOP 的回报为零，成本为一次调用 k。所有实际改变的分布满足 v₀>v>0，n>n₀≥1，m<m₀。要在同一风险系数 λ 和非负价格 k 同时严格胜过原模型和立即停止，需要且只需要

$$ \frac{m_0-m+(n-n_0)k}{v_0-v}<\lambda<\frac{m-(n-1)k}{v}. $$

左端递增，右端递减，故零价格即为空的区间在所有非负价格下均为空。相同分布永远无法严格胜过原模型。

| 固定解码程序 | 训练组 ΔJ | 选择组 ΔJ | 存在同时严格胜过两基线的非负价格和风险系数 |
|---|---:|---:|---|
| η=0 | −0.033929 | −0.106800 | 两组均无 |
| η=1 | −0.002293 | 0 | 两组均无 |
| η=原训练阈值 | +0.003760 | 0 | 仅训练组 |

最后一行训练组可行的 k 严格小于 0.0166283。在原价格 0.01 下，λ 需严格介于约 0.051632 和 0.077563。原权重 0.25 下，该方案仍低于停止 0.211812，而且主线给出的同阈值局部检查有 7 个候选可达状态未通过。选择组的原模型也低于停止 0.054163。改动计价是敏感性分析，不能事后承担模型选择或激励支付的职责。若任务要求实际服务，应另外固定覆盖率、处理质量和拒答成本。

## 并行分支和 Chain

[Hepta e814](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/69c601feb1a6f473db068f6dec4c9a72440fbab1) 中单航段转发使原组订单数由 11 升到 20，却多用超过 280 万字节。限制每次一条仍远超盈亏平衡余量。闭式历史均值和归一化反传逐笔相同，预测误差降低没有提高交易净值。[并行序贯门槛](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/09e495cd29323ab0d70af71efcb43ef6a8e64fc6) 在既有数据上给出纯乘积族最早 1,612 期和加入递推后 1,590 期的可行解，不能用于替换已固定的新样本门槛。

Chain 主线仍为 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。[e814 的 434 分支轮次](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/805eeec6ba2901d4440ae139eb96337c5fc721a8) 在新增 199 个路径对象对之后，原 60 项面板的独立资格前上界仍为 31。这个结论只对原面板有效。新增主机资格、原生修补和临界动作试验没有增加独立拥有者或真实消费证明。
