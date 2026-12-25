# Hepta Neuron 区间终点修复与联合 Q：固定 241 世界开发实验

日期：2026-12-21。机械执行已完成；综合质量门未通过；生产 NDU 尚未验证。

固定的 177 个开发世界加上已经曝光的旧 64 个世界，共 241 个，全部按预先冻结规则完成。本阶段没有新增世界、熵或 Actor 调用；复用已经由独立同 epoch 重放逐字核过的完整 E6/R3 输出。六臂机械验收通过，四个新候选的综合质量门全部失败。

联合 C 在两律都得到 183 个正收益根、0 个负收益根；learned 全状态不退化，但 independent 仍有 859 个状态低于 E6、846 个低于 R3。两律各有 70 个根 CVaR95 比 E6 更坏、83 个比 R3 更坏。它明确展示了均值规划与风险目标的分离。robust_A 将 independent 的负根从 point_A 的 5 个降至 3 个，负状态从 947 降至 144，仍未消除 stored dynamics 与独立动力学间的缺口。

旧 64 世界此前已经用于公开检验，因此此处是开发机制检查，绝不再次称作独立确认。所有候选及新 64 确认规则均在本阶段结果前冻结，之后没有根据本阶段表现改阈值。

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
| point_A | learned | 43/0/198 | 0 | 9 | 680 | 0.0161157079 |
| point_A | independent | 38/5/198 | 947 | 14 | 1604 | 0.0202180193 |
| robust_A | learned | 36/0/205 | 0 | 10 | 709 | 0.0155184276 |
| robust_A | independent | 33/3/205 | 144 | 14 | 860 | 0.0198249429 |
| terminal_B | learned | 52/19/170 | 4039 | 23 | 3966 | 0.0178201842 |
| terminal_B | independent | 50/21/170 | 4938 | 26 | 4881 | 0.0229009285 |
| joint_C | learned | 183/0/58 | 0 | 0 | 0 | 0.123504579 |
| joint_C | independent | 183/0/58 | 859 | 0 | 846 | 0.128018165 |

## 完整风险与 canonical 交叉核验

| 臂 | law | CVaR 比 E6 差的根 | 比 R3 差的根 | canonical 负状态/E6 | canonical 负状态/R3 | 全状态两口径最大绝对差 |
| --- | --- | --- | --- | --- | --- | --- |
| point_A | learned | 0 | 24 | 0 | 680 | 5.55111512e-17 |
| point_A | independent | 2 | 24 | 947 | 1604 | 5.55111512e-17 |
| robust_A | learned | 0 | 24 | 0 | 709 | 5.55111512e-17 |
| robust_A | independent | 2 | 24 | 144 | 860 | 5.55111512e-17 |
| terminal_B | learned | 21 | 41 | 4039 | 3966 | 5.55111512e-17 |
| terminal_B | independent | 23 | 41 | 4938 | 4881 | 5.55111512e-17 |
| joint_C | learned | 70 | 83 | 0 | 0 | 5.55111512e-17 |
| joint_C | independent | 70 | 83 | 859 | 846 | 5.55111512e-17 |

## 同一 law 的绝对根价值、调用与费用

| 臂 | law | 根均值 | 期望调用 | continuation | 任务费用 | first-hit |
| --- | --- | --- | --- | --- | --- | --- |
| e6 | learned | 0.198842686 | 4.39543858 | 3.39543858 | 0.0891613456 | 0 |
| e6 | independent | 0.207648223 | 4.39550311 | 3.39550311 | 0.0891646374 | 0 |
| r3 | learned | 0.175965805 | 4.4279992 | 3.4279992 | 0.0853387442 | 0.202832851 |
| r3 | independent | 0.184847002 | 4.42826025 | 3.42826025 | 0.0853490552 | 0.202829271 |
| point_A | learned | 0.214958394 | 4.39543858 | 3.39543858 | 0.0891613456 | 0.09991159 |
| point_A | independent | 0.227866242 | 4.39550311 | 3.39550311 | 0.0891646374 | 0.0999201776 |
| robust_A | learned | 0.214361114 | 4.39543858 | 3.39543858 | 0.0891613456 | 0.0929033029 |
| robust_A | independent | 0.227473166 | 4.39550311 | 3.39550311 | 0.0891646374 | 0.0929033029 |
| terminal_B | learned | 0.21666287 | 4.511301 | 3.511301 | 0.0956576945 | 0.199641449 |
| terminal_B | independent | 0.230549152 | 4.51154457 | 3.51154457 | 0.0956762096 | 0.199651868 |
| joint_C | learned | 0.322347265 | 4.94467197 | 3.94467197 | 0.117212143 | 0.692642984 |
| joint_C | independent | 0.335666389 | 4.94442522 | 3.94442522 | 0.117212748 | 0.692666648 |

## 额外每调用价格的可承受范围

| 臂 | law | 混合平均 break-even | 逐根共同上限 | 正上限根 | 零上限根 | 负上限根 |
| --- | --- | --- | --- | --- | --- | --- |
| point_A | learned | 0.00366646185 | 0 | 43 | 198 | 0 |
| point_A | independent | 0.00459970538 | -0.00332376251 | 38 | 198 | 5 |
| robust_A | learned | 0.00353057547 | 0 | 36 | 205 | 0 |
| robust_A | independent | 0.00451027844 | -0.000358891907 | 33 | 205 | 3 |
| terminal_B | learned | 0.00395012087 | -0.402220837 | 52 | 170 | 19 |
| terminal_B | independent | 0.00507607277 | -0.357737777 | 50 | 170 | 21 |
| joint_C | learned | 0.0249773049 | 0 | 183 | 58 | 0 |
| joint_C | independent | 0.025891415 | 0 | 183 | 58 | 0 |

## IID/OOD 与曝光分组

完整六臂分组数值在 DISPLAY_SUMMARY.json；此处保留核心 robust_A 与 C 的机制对照。

| 组 | 臂 | law | 世界 | 正/负根 | 负状态/E6 | 平均增益/E6 | CVaR 差根 E6/R3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| development177 | robust_A | learned | 177 | 24/0 | 0 | 0.0141518223 | 0/16 |
| development177 | robust_A | independent | 177 | 21/3 | 144 | 0.0182585137 | 2/16 |
| development177 | joint_C | learned | 177 | 134/0 | 0 | 0.116499362 | 52/62 |
| development177 | joint_C | independent | 177 | 134/0 | 561 | 0.121398607 | 52/62 |
| previous_validation64 | robust_A | learned | 64 | 12/0 | 0 | 0.0192979454 | 0/8 |
| previous_validation64 | robust_A | independent | 64 | 12/0 | 0 | 0.0241570988 | 0/8 |
| previous_validation64 | joint_C | learned | 64 | 49/0 | 0 | 0.142878382 | 18/21 |
| previous_validation64 | joint_C | independent | 64 | 49/0 | 298 | 0.146325383 | 18/21 |
| iid | robust_A | learned | 104 | 8/0 | 0 | 0.000166700983 | 0/19 |
| iid | robust_A | independent | 104 | 7/1 | 36 | 0.000148720873 | 1/18 |
| iid | joint_C | learned | 104 | 90/0 | 0 | 0.101820716 | 22/32 |
| iid | joint_C | independent | 104 | 90/0 | 451 | 0.104029468 | 22/32 |
| ood | robust_A | learned | 104 | 23/0 | 0 | 0.0321379691 | 0/4 |
| ood | robust_A | independent | 104 | 23/0 | 0 | 0.0417540624 | 0/4 |
| ood | joint_C | learned | 104 | 69/0 | 0 | 0.150999665 | 40/42 |
| ood | joint_C | independent | 104 | 69/0 | 243 | 0.159217329 | 40/42 |
| old | robust_A | learned | 1 | 0/0 | 0 | 0 | 0/0 |
| old | robust_A | independent | 1 | 0/0 | 0 | 0 | 0/0 |
| old | joint_C | learned | 1 | 1/0 | 0 | 0.261961964 | 1/1 |
| old | joint_C | independent | 1 | 1/0 | 12 | 0.241302451 | 1/1 |

## 冻结门与实际计算成本

| 臂 | 全状态价值门 | IID/OOD 严格均值门 | 逐根风险门 | 综合零额外价格门 |
| --- | --- | --- | --- | --- |
| point_A | False | True | False | False |
| robust_A | False | True | False | False |
| terminal_B | False | True | False | False |
| joint_C | False | True | False | False |

正式 protocol SHA256：c479f00a91ba0ed3a9ffc0c2abea75904145c354b5f725d5e6a7c307ca465fbb。正式运行 child CPU 38.934075 秒，wall 39.038883 秒。总预算 CPU 900 秒、wall 1200 秒、内存 2 GiB；候选与评价输出共用 512 MiB 上限，PMF bucket 上限 10000、Fraction 位数上限 16384；没有因预算截断任何样本。

本阶段新增 Actor=0，复用 105,400 个状态的冻结 E6/R3 数据；新增 C maxDP=241。其余实际工作计数：


| 工作 | 次数 |
| --- | --- |
| A_identities | 964 |
| C_Bellman_witness_legal_Q | 395534 |
| C_Bellman_witness_states | 105400 |
| C_graph_identities | 241 |
| complete_pmf | 2892 |
| legacy_new_dp | 1220 |
| legacy_reused | 1672 |
| posterior_canonical_dp | 2892 |

冷构造与容量：

| 项目 | 保存值 |
| --- | --- |
| C_OPTIMAL.json.gz_bytes | 4292555 |
| C_RAW_OWN_GRAPH.json.gz_bytes | 1210982 |
| candidate_readout_cpu_seconds | 2.86779675 |
| case_cpu_seconds | 16.5986276 |
| joint_C_ACTIONS.u8_bytes | 105400 |
| max_dp_cpu_seconds | 0.933093744 |
| own_graph_cpu_seconds | 8.40320617 |

readout CPU 是 point_A、robust_A、terminal_B 的合计，不能拆作三臂各自耗时。C 的 graph/maxDP 分开计时；ACTION u8 是最终策略容量，raw graph 与完整 V/Q/gap/bitset 是构造和证明工件，不是免费的隐含模型容量。没有在此新事件重复训练 BP，也不能据这些耗时声称同容量、同目标、同预算下优于训练。先前 LP/BP 比较见已发布独立报告。

## 原始证据、失败记录与复现

完整包：Hepta_Interval_Endpoint_JointQ_241_20261221_0b80.private.zip，60317117 字节，SHA256 6187668bfe2542863ececf386aaa4d7326e8300d863e0a71af0cabb593335466。包含 15808 个逻辑文件、9906 个按 SHA 去重对象，全部成员已解压读回核 hash。其 Library 身份由随仓库发布的 LIBRARY_RECEIPT.json 固定。

归档包含冻结参数/源码/输入 manifest、allowed world、原始 world 与两律、所有保存 forward/动作、C 全 Bellman 见证、完整终点 PMF、两口径全状态值、逐根 SUMMARY、原始 stdout/stderr、预算和运行回执。开发事件保留从未执行过科学步骤的 v1 与执行前 v2 修订记录；没有根据 v1 科学结果择优。

读取 archive 的 BUNDLE_MANIFEST.json，按其 path 从 objects/<sha256> 恢复文件，逐项验证 size/hash；unpack_bundle.py 提供只读验包与独占目标目录恢复，不运行模型。原正式目录含已完成输出，不能直接再次执行覆盖。独立复现应把输入与冻结源恢复到新的空运行目录，保持依赖版本/明确记录新数值 epoch，并使用相同已保存数据；新 64 的确认 tape 不应再次取熵。需要迁移依赖目录时另立迁移记录，不能悄悄修改旧 protocol。

本报告的补充统计只读取保存值、做 exact Fraction 聚合，没有新 Actor、DP 或随机抽样。聚合 v1 曾触发 Python 默认 4300 位整数字符串限制，保存失败记录后 v2 仅把格式化上限调至原评价使用的 50000；正式科学结果未修改。执行器重启清空 /tmp 导致原包本地传输中已校验的 5,767,168 字节丢失；远端原包未变，重新按固定版本回收，未重跑科学工作。

当前证据关闭了来源隔离、选择后发射区间、完整兑现风险以及 learned 全 Q 见证这些具体方法问题。尚未闭合的是同一候选同时满足真实转移扰动、两基线全状态底线、逐根尾风险、正额外成本与跨世界增益。下一事件必须预先冻结风险目标与转移不确定性边界，不能用本次失败样本事后改阈值后仍称独立确认。
