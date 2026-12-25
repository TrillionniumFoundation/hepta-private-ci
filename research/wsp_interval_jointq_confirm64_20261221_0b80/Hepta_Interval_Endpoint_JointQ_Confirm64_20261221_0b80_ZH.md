# Hepta Neuron 区间终点修复与联合 Q：新 64 世界确认

日期：2026-12-21。机械执行已完成；综合质量门未通过；生产 NDU 尚未验证。

一次性新 64 世界（32 IID + 32 OOD）已按冻结六臂完整执行，没有重新取熵、替换 seed、缩小子集或重调候选。所有机械身份与数值检查通过，但四个新候选仍全部被综合验收门拒绝。

robust_A 在两律所有状态均不低于 E6，只有 3 个 OOD 正收益根；32 个 IID 根全部零收益，且两律各有 10 个根低于 R3、11 个根 CVaR95 比 R3 更坏，不能宣称问题闭合。C 的均值提升较大，但 independent 有 2 个负收益 OOD 根、300 个负状态；两律各有 21 个根 CVaR95 比 E6 更坏、23 个比 R3 更坏。这是该冻结方法在未曝光世界上的实际拒绝结果。

生成前排除完整 4304 条历史签名。只调用一次 os.urandom，先 fsync 保存 131072 字节 tape，再执行原 PCG64 六次 choice 的 proposal 规则。64 个 public 和全部 128 个 law 图先落盘，之后才允许第一次 Actor。实际 64 proposals、384 choices、0 历史冲突、0 批内重复；历史并集更新为 4368。tape SHA256=e179087792bd9d1a4ecb080f418e0fe2ecda1e895d5c92cbae91cbdd2c52ad99。运行前后 OS、Python 3.14.4、NumPy 2.3.5 与加载的数值库身份一致。

## 候选与信息边界

本事件针对已归档的 J196 / Hepta Neuron 小型解析决策模型，E6 与 R3 两个冻结检查点的完整推理输出；不是 Pocket4 正在训练的 321M Laya 模型的质量试验，也不代表这些研究算子已集成到当前主线生产链。E6 检查点压缩字节 SHA256 为 e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4；R3 为 90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff。

| 臂 | 冻结规则 | 容量与信息 |
|---|---|---|
| E6、R3 | 原完整 Actor 的 first-legal argmax | 两个检查点基线 |
| point_A | E6 已选择提交 4/5 时，bank[7] > 1/2 选 5，否则选 4 | 只重接终点标签，不改 stopping/continuation |
| robust_A | 同样只允许原已提交状态切换；4→5 要求后验下界 > 1/2，5→4 要求上界 < 1/2 | 使用冻结校准置信集合与区间传播 |
| terminal_B | p=bank[7]；逐步计算 twice=2p、Q4=1−twice、Q5=twice−1，其余 Q 原字保留 | 检查 Belief 与 Continuation Q 的尺度一致性 |
| joint_C | 从 checkpoint 自有转移表、公开世界与完整合法状态构图，在 legacy 奖励字语义下做 exact maxDP | 增加程序、构图、DP 与策略表容量；不是同容量参数编辑 |

bank[7] 对应保存的 50-word forward 中 word48（X85[83]），语义是根据截至当前 tick 的已完成观测预测 deadline6 的正号概率；未读取未来观测。候选构造只装载 AST 白名单定义、模型参数、public/state/mask 及已保存 Actor 数据。完整状态集合用公开 successor 的 failure/0/1 全形式支持枚举，包含零概率分支，不能由 truth 支持筛选。

独立评价 law 的 transition 来自冻结 truth 参数/NPZ，仅评价进程可见。learned 与 independent 两律都用 checkpoint decoder confusion 和 public reliability；两律比较不是对所有发射误差或真实市场漂移的覆盖。候选进程的 Python open 审计在冻结 bootstrap imports 与输入 manifest 初次读取后生效，随后读权限限于 manifest 与明确 stdlib/NumPy 目录；它是记录并检查文件访问的实验合同，不宣称操作系统沙箱隔离。

源码与原校准来源见 [允许信息域与校准审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/74c41eaa8fbbaba847cf1dbfe46e898e1be8feb4/research/wsp_allowed_information_robust_endpoint_20261221_0b80)。本次冻结规则、依赖身份和预算见本目录 protocol、NUMERICAL_BOUNDS 与程序源文件。

## 后验区间的数学与数值范围

冻结 decoder 校准数据每类 32 次零错误。考虑 5 个拟合结果中选择模型的覆盖问题，主候选采用两类 × 5 fits 的 Bonferroni 单侧 δ=0.005，得到误差率上界 u≈0.1525915064。δ=0.025 的 fixed-fit 界只作为理论对照，不参与选择本次阈值。覆盖条件是校准 packet 与运行 packet 同分布，且动力学条件固定为 stored dynamics；不能把此发射界解释为真实转移不确定性的置信集合。

发射不是单独 C(e0,e1)，而是 public reliability 混淆矩阵 N(r) 与 C 的乘积。非负、未归一化质量按区间前向传播；终点正类/负类质量为 [Lpos,Upos] 与 [Lneg,Uneg] 时，用 Lpos/(Lpos+Uneg)、Upos/(Upos+Lneg) 包住规范后验。最多六步转移、三次已完成观测，REPAIR 不补充预算。

正数 dot 的 66 次舍入界按反推方向实现：若保存 fl 值满足 [(1−ε)^66,(1+ε)^66]·exact，则 exact 下界用 fl/(1+ε)^66，上界用 fl/(1−ε)^66，再向外舍入。仅对正数组元素执行 nextafter；结构零保持零。保存实际最小正转移/发射、行界与运算次数，核查 normal-or-zero 前提。另保存 legacy raw-table 后验字的误差包络并与物理规范区间取 hull；评价逐条核对 learned posterior 被该包络覆盖。详见 [NUMERICAL_BOUNDS.zh.md](NUMERICAL_BOUNDS.zh.md) 与 [robust_interval.py](robust_interval.py)。

A 两臂保持原 stopping/continuation、访问占用量和任务费用，因此零额外价格下的收益差等于终点动作优势乘父策略终点占用量之和。本事件逐世界逐 law 实核该恒等式。真实解码器是否在置信集合内、真实转移是否等于 stored law，仍是外部前提。

## 完整支付风险与验收含义

完整 PMF 累积 (state, cumulative_fee) 质量：STOP 的实际支付为 −fee；提交按保存 posterior 拆成 +1−fee / −1−fee 两个兑现结果。它没有用终点条件期望代替随机支付。CVaR95 对损失 −R 的最差 5% 质量计算，边界概率原子允许按需要分割。

PMF 的 exact mean 对照以 2·Fraction(p)−1 定义的 posterior-canonical 奖励 DP；旧 legacy DP 保留原浮点 terminal reward 字。这两个算术规范可能在最后几位不同，所以保存两套全状态价值和差值，不声称逐字相等。C 的最优性属于已验证身份一致的 learned legacy 图；没有另对 canonical 图求 maxDP，不能把结论扩展到 canonical 语义的严格最优。

C 除了核所选策略，还独立用保存 V 代入每个合法动作的 Bellman RHS，核全部 Q、gap、完整最优动作 bitset 与 first-legal 选择。这是保存最优值的完整见证检查，不额外求解第二次规划。完整图身份、归一化方式和所有见证均在原始包中。

本轮自行冻结的严格研究门（不是用户原始 NDU 定义）同时要求：两律、两种奖励语义、全状态均不低于 E6 和 R3；IID 和 OOD 根均值都严格提高；每个根的 CVaR95 都不劣于两基线。四个候选均未通过。即使该有限图零额外价格门通过，也不等于生产 NDU：构图、证书、表容量、运行时调用价格和真实分布仍需另验。

## 如何阅读费用和命中统计

下表“调用”是包括最终决策在内的期望策略调用次数；continuation 是继续次数，不是秒。first-hit 是沿该候选轨迹首次遇到相对 E6 改变动作的概率，不等于计算证书的频率。A 的任务费用/调用与 E6 恒等，但候选判断本身仍有额外工程成本。

每调用盈亏平衡价按 ΔV / E[calls] 给出；混合均值按所有根的收益总和除调用总和，逐根共同上限取各根比值最小值。它们是假设额外每次决策统一加价的阈值，不是硬件报价，也不抵扣一次性图/DP/编译成本。零收益根使正的统一加价无法通过逐根非退化门；负上限表示零额外价格已经失败。全部逐根 exact 数值保留于 PER_ROOT_COST_RISK.csv 和原 SUMMARY.json。

## 全体世界的根收益与全状态结果

下表均为 legacy 奖励字口径相对 E6；“正/负/零”是根的数量，不是状态计数。

| 臂 | law | 对 E6 根正/负/零 | 对 E6 负状态 | 对 R3 负根 | 对 R3 负状态 | 平均根增益 |
| --- | --- | --- | --- | --- | --- | --- |
| point_A | learned | 7/0/57 | 0 | 10 | 215 | 0.010715532 |
| point_A | independent | 6/1/57 | 265 | 11 | 468 | 0.0115380946 |
| robust_A | learned | 3/0/61 | 0 | 10 | 239 | 0.00911163317 |
| robust_A | independent | 3/0/61 | 0 | 10 | 238 | 0.0105823615 |
| terminal_B | learned | 14/8/42 | 1371 | 13 | 1314 | 0.0135170604 |
| terminal_B | independent | 12/10/42 | 1640 | 14 | 1573 | 0.0131862596 |
| joint_C | learned | 48/0/16 | 0 | 0 | 0 | 0.126905403 |
| joint_C | independent | 46/2/16 | 300 | 2 | 302 | 0.126523148 |

## 完整风险与 canonical 交叉核验

| 臂 | law | CVaR 比 E6 差的根 | 比 R3 差的根 | canonical 负状态/E6 | canonical 负状态/R3 | 全状态两口径最大绝对差 |
| --- | --- | --- | --- | --- | --- | --- |
| point_A | learned | 0 | 11 | 0 | 215 | 5.55111512e-17 |
| point_A | independent | 0 | 11 | 265 | 468 | 5.55111512e-17 |
| robust_A | learned | 0 | 11 | 0 | 239 | 5.55111512e-17 |
| robust_A | independent | 0 | 11 | 0 | 238 | 5.55111512e-17 |
| terminal_B | learned | 6 | 15 | 1371 | 1314 | 5.55111512e-17 |
| terminal_B | independent | 6 | 15 | 1640 | 1573 | 5.55111512e-17 |
| joint_C | learned | 21 | 23 | 0 | 0 | 5.55111512e-17 |
| joint_C | independent | 21 | 23 | 300 | 302 | 5.55111512e-17 |

## 同一 law 的绝对根价值、调用与费用

| 臂 | law | 根均值 | 期望调用 | continuation | 任务费用 | first-hit |
| --- | --- | --- | --- | --- | --- | --- |
| e6 | learned | 0.193129062 | 4.34278244 | 3.34278244 | 0.0946305824 | 0 |
| e6 | independent | 0.207216343 | 4.34284848 | 3.34284848 | 0.0946348419 | 0 |
| r3 | learned | 0.193834773 | 4.35462915 | 3.35462915 | 0.091985414 | 0.229667306 |
| r3 | independent | 0.206847835 | 4.35452329 | 3.35452329 | 0.0919832855 | 0.229659216 |
| point_A | learned | 0.203844594 | 4.34278244 | 3.34278244 | 0.0946305824 | 0.0669628972 |
| point_A | independent | 0.218754437 | 4.34284848 | 3.34284848 | 0.0946348419 | 0.0668294908 |
| robust_A | learned | 0.202240695 | 4.34278244 | 3.34278244 | 0.0946305824 | 0.046875 |
| robust_A | independent | 0.217798704 | 4.34284848 | 3.34284848 | 0.0946348419 | 0.046875 |
| terminal_B | learned | 0.206646122 | 4.34968688 | 3.34968688 | 0.0911478774 | 0.219203886 |
| terminal_B | independent | 0.220402602 | 4.35024268 | 3.35024268 | 0.0911549132 | 0.219065749 |
| joint_C | learned | 0.320034465 | 4.94092607 | 3.94092607 | 0.129601459 | 0.7225 |
| joint_C | independent | 0.333739491 | 4.94037871 | 3.94037871 | 0.129562971 | 0.7225 |

## 额外每调用价格的可承受范围

| 臂 | law | 混合平均 break-even | 逐根共同上限 | 正上限根 | 零上限根 | 负上限根 |
| --- | --- | --- | --- | --- | --- | --- |
| point_A | learned | 0.00246743467 | 0 | 7 | 57 | 0 |
| point_A | independent | 0.00265680339 | -6.82279826e-05 | 6 | 57 | 1 |
| robust_A | learned | 0.00209810952 | 0 | 3 | 61 | 0 |
| robust_A | independent | 0.00243673283 | 0 | 3 | 61 | 0 |
| terminal_B | learned | 0.00310759389 | -0.0843716079 | 14 | 42 | 8 |
| terminal_B | independent | 0.00303115493 | -0.0985296137 | 12 | 42 | 10 |
| joint_C | learned | 0.0256845378 | 0 | 48 | 16 | 0 |
| joint_C | independent | 0.02561001 | -0.0056044565 | 46 | 16 | 2 |

## IID/OOD 与曝光分组

完整六臂分组数值在 DISPLAY_SUMMARY.json；此处保留核心 robust_A 与 C 的机制对照。

| 组 | 臂 | law | 世界 | 正/负根 | 负状态/E6 | 平均增益/E6 | CVaR 差根 E6/R3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| iid | robust_A | learned | 32 | 0/0 | 0 | 0 | 0/8 |
| iid | robust_A | independent | 32 | 0/0 | 0 | 0 | 0/8 |
| iid | joint_C | learned | 32 | 27/0 | 0 | 0.116556696 | 8/9 |
| iid | joint_C | independent | 32 | 27/0 | 201 | 0.117459334 | 8/9 |
| ood | robust_A | learned | 32 | 3/0 | 0 | 0.0182232663 | 0/3 |
| ood | robust_A | independent | 32 | 3/0 | 0 | 0.021164723 | 0/3 |
| ood | joint_C | learned | 32 | 21/0 | 0 | 0.137254109 | 13/14 |
| ood | joint_C | independent | 32 | 19/2 | 99 | 0.135586963 | 13/14 |

## 冻结门与实际计算成本

| 臂 | 全状态价值门 | IID/OOD 严格均值门 | 逐根风险门 | 综合零额外价格门 |
| --- | --- | --- | --- | --- |
| point_A | False | True | False | False |
| robust_A | False | False | False | False |
| terminal_B | False | True | False | False |
| joint_C | False | True | False | False |

正式 protocol SHA256：a714c7bbd11135c36fcad90563dea62dd31924fabb58b5aac2b9ebd34a31b203。正式运行 child CPU 28.95074 秒，wall 29.1405942 秒。总预算 CPU 900 秒、wall 1200 秒、内存 2 GiB；候选与评价输出共用 512 MiB 上限，PMF bucket 上限 10000、Fraction 位数上限 16384；没有因预算截断任何样本。

本阶段新增 57,622 次完整 Actor（E6 与 R3 各 28,811 次），64 次 C maxDP；生成 128 个评价图。其余实际工作计数：


| 工作 | 次数 |
| --- | --- |
| A_identities | 256 |
| C_Bellman_witness_legal_Q | 108023 |
| C_Bellman_witness_states | 28811 |
| C_graph_identities | 64 |
| complete_pmf | 768 |
| legacy_new_dp | 768 |
| legacy_reused | 0 |
| posterior_canonical_dp | 768 |

冷构造与容量：

| 项目 | 保存值 |
| --- | --- |
| C_OPTIMAL.json.gz_bytes | 1257125 |
| C_RAW_OWN_GRAPH.json.gz_bytes | 344352 |
| candidate_readout_cpu_seconds | 0.839609781 |
| case_cpu_seconds | 4.6654929 |
| joint_C_ACTIONS.u8_bytes | 28811 |
| max_dp_cpu_seconds | 0.253875856 |
| own_graph_cpu_seconds | 2.36030605 |

readout CPU 是 point_A、robust_A、terminal_B 的合计，不能拆作三臂各自耗时。C 的 graph/maxDP 分开计时；ACTION u8 是最终策略容量，raw graph 与完整 V/Q/gap/bitset 是构造和证明工件，不是免费的隐含模型容量。没有在此新事件重复训练 BP，也不能据这些耗时声称同容量、同目标、同预算下优于训练。先前 LP/BP 比较见已发布独立报告。

## 原始证据、失败记录与复现

完整包：Hepta_Interval_Endpoint_JointQ_Confirm64_20261221_0b80.private.zip，21623124 字节，SHA256 360598408e5a1cdff01e97eb2cb732018da15f0035178656a32ed8c1a3a77382。包含 3797 个逻辑文件、2720 个按 SHA 去重对象，全部成员已解压读回核 hash。其 Library 身份由随仓库发布的 LIBRARY_RECEIPT.json 固定。

归档包含冻结参数/源码/输入 manifest、allowed world、原始 world 与两律、所有保存 forward/动作、C 全 Bellman 见证、完整终点 PMF、两口径全状态值、逐根 SUMMARY、原始 stdout/stderr、预算和运行回执。新 64 额外保留熵 tape、历史签名链、每个 proposal、全图早于 Actor 的边界、原 wrapper 与仅历史常量修改 diff、运行前后 profile。

读取 archive 的 BUNDLE_MANIFEST.json，按其 path 从 objects/<sha256> 恢复文件，逐项验证 size/hash；unpack_bundle.py 提供只读验包与独占目标目录恢复，不运行模型。原正式目录含已完成输出，不能直接再次执行覆盖。独立复现应把输入与冻结源恢复到新的空运行目录，保持依赖版本/明确记录新数值 epoch，并使用相同已保存数据；新 64 的确认 tape 不应再次取熵。需要迁移依赖目录时另立迁移记录，不能悄悄修改旧 protocol。

本报告的补充统计只读取保存值、做 exact Fraction 聚合，没有新 Actor、DP 或随机抽样。聚合 v1 曾触发 Python 默认 4300 位整数字符串限制，保存失败记录后 v2 仅把格式化上限调至原评价使用的 50000；正式科学结果未修改。执行器重启清空 /tmp 导致原包本地传输中已校验的 5,767,168 字节丢失；远端原包未变，重新按固定版本回收，未重跑科学工作。

当前证据关闭了来源隔离、选择后发射区间、完整兑现风险以及 learned 全 Q 见证这些具体方法问题。尚未闭合的是同一候选同时满足真实转移扰动、两基线全状态底线、逐根尾风险、正额外成本与跨世界增益。下一事件必须预先冻结风险目标与转移不确定性边界，不能用本次失败样本事后改阈值后仍称独立确认。
