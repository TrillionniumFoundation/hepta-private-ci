# Hepta 的 HCSN 研究进度与基座选择

2026-12-28（纽约时间） • [hepta-private-ci 主线快照 6f9c1d5a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6f9c1d5adba582098378573a56cee66a112c15ec)

**建议以输入条件化的双状态 renewal HCSN 作为共享事件编码器，精确事实交给可撤销记忆，已知代价与预算规则交给小型信念控制器。** 选择依据是这条路线已经具备 CPU 解析赋值、三档实际张量、逐事件状态、共享隐向量、读出编辑和原生消费者。当前没有同条件证据支持默认启用 1B 路径。需要把模型是否依赖历史、是否需要稠密主体、是否值得扩大规模分成三次检验。

## 仓库覆盖

此次用 GitHub API 对 23 个顶层子树逐一递归，全部成功且无截断。主线共 22,563 条文件路径、21,330 个不同 blob，路径含 HCSN 的有 2,177 条。其中 1,277 条在工具目录，444 条在 12 月 28 日续研目录，183 条在 12 月 27 日基座目录。计数包括测试、收据和归档。

分页返回 6,056 个分支名，对应 6,052 个提交。名称含 HCSN 的 252 个分支头各不相同，另一次按名检索的集合与分页结果完全相同。与仓内 `a09f6a41` 清点相比，新增 22 个分支名、11 个旧分支头有变化。另行读取 300 个分支头的提交、根树、时间和标题，覆盖这 252 个分支及全部新增和变化分支。分支列表为分页观测，持续更新的远程引用没有全局原子快照。

将主线的 Rust、Python、Markdown、TOML 和 HIA 五类扩展名与历史清单按路径、blob、大小逐条比对。11,958 条未变，新增 79 条全部重新读取。大小写无关地匹配 HCSN、continuous spiking 或 rollover risk，12,037 条中 524 条命中，30 条路径本身不带 HCSN。文本命中和路径命中有交集，不能相加。随后将 524 份命中的 513 个不同 blob 全部重新取回，逐个核对 Git 标识和命中内容，按路径合计 5,694,211 字节。其余旧文件沿用同一 blob 的原筛查结果。 清单见 [覆盖统计](coverage.json)、[候选源文件](matching_sources.tsv)和[分支头](audited_heads.tsv)。

本报告的比较来自固定源码、结果 JSON 及仓内实验记录。按架构和负面结果做重点审读，未逐行审阅所有分支历史。下列 GPU、CPU 和移动端数据均指对应提交保留的实验。本次清点没有重跑历史大文件或远端设备。

## 架构演进与取舍

| 研究路线 | 已有证据 | 对干细胞设计的意义 |
|---|---|---|
| [PEN 与 reflected][early]、[QVI][qvi] | PEN 有 HCSNPD01 消费路径。独立 QVI 实现含 166 参数、8 单元，每单元 40 个活动槽和 8 个不应期槽 | 可用作首达、重置与概率律的数值参考。PEN 的产品路径不自动接收 QVI |
| [HX 双通道][hx]、[HIA 计数][hxHia] | 旧 HAR 三种子 HX 82.43%，宽 Transformer 84.81%。追加时间统计后变为 87.94% 和 86.46%，按人差的区间跨零，且已看过测试集 | 读出设计和输入时钟足以改变排名，不能将收益全部归因于金融通道 |
| [Erlang][erlang] 与 [paired renewal][paired] | 25,050 参数 MNIST 同构 CPU 比较，写入与 BP 分别为 97.83% 和 97.60%，拟合加验证中位数 25.75 与 82.07 秒。另一组 HAR 报价模型直接求解 89.65%，同形 BP 89.64%，内部反馈求解降至 87.00% | 有标签的直接求解有时能省时间，效果受可达目标、读出和任务限制。这类求解使用数据 |
| [固定上壁振荡][oscillation] 与 [QVI 初态消融][factor] | 21 项周期与相位数值检查通过。输入斜率在 GRID 和 Lombard 两面板上的收益方向相反 | 保留为时序技能和反例。周期可微不保证多层任务可用 |
| [历史 RSI stem][rsi]、[模型与成本][comparison] | 1,261 个测试窗上，三档标准化预测 MSE 为 0.8130、0.6681、0.7215，保持当前观测仅 0.1341。终值标签只有 9 个 | 三档主体架构可复用。历史局部导数和岭回归拟合不能记入零样本赋权 |
| [三状态数值场][compact] | 1,438 参数紧凑程序的最大场误差 5.36×10⁻⁸、单步中位 241 μs。998,191,653 参数网格为 1.89×10⁻⁴ 和 913 μs | 已知规则优先精确计算，扩大插值表没有带来可迁移知识 |
| [动作预算控制][budget] | 新读出平均成本 0.16809，零动作 0.16898。配对中位差 +0.03061，16 个场景仅 4 胜，全部为常量目标 | 要求按场景报告失败，均值不足以决定上线 |
| [直接赋权事件主体][direct]、[权重程序][program] | 四个稠密矩阵分别承担每层的驱动、时间、门控、残差投影。DCT 基、固定排列及尺度生成参数，输入 32 维，七族各有四维坐标探针 | 最适合继续做三档共享隐向量实验。探针尚未学到任务含义 |
| [R2 信念与控制][r2] | 1,888 个事件中，重置信念导致 127 次动作改变，Brier 平均增加 0.04782。三档各 1,120 次决策与紧凑路径全同，64 事件组 1B 用时中位 4.946 秒，紧凑路径 0.00663 秒 | 条件信念对已知规律有作用，稠密扩展尚无对应动作收益。这里的父模型与主线不同 |
| [端侧控制器][mobile] | 4,092 个 FP32 系数，32 个观察特征、64 个状态值和 28 个输出头。中文入口有有限意图解析 | 可用于端侧状态及受限编辑基线，不能由意图模板推断开放语言能力 |

## 三档权重的真实含义

以下为三个不同系列的存储标量数。各列具有各自的模型身份和实验，不能交叉移用指标。

| 名义规模 | [数据拟合 RSI][comparison] | [主线 CPU 直接赋权][direct] | [另一组 R2 稠密父模型][r2] | [主线加入 11 条角色记忆及读出][facts] |
|---|---:|---:|---:|---:|
| 0.1B | 100,780,041 | 100,824,092 | 100,807,692 | 100,857,564 |
| 0.5B | 503,599,113 | 503,687,196 | 503,654,412 | 503,753,436 |
| 1B | 996,582,409 | 996,692,508 | 996,651,532 | 996,775,132 |

主线的结构计数为 \(33D+4L(D^2+D)+28(D+1)\)，三组 \((L,D)\) 分别是 (24,1024)、(30,2048)、(38,2560)。主线历史 GPU 数值资格为每档 18 项，使用的是 4×6×32 有界事件。参数由低维程序展开，实际存储量、可独立改变的系数和已经表达的知识量需要分开计量。

[记忆分支 1452730c][roles] 在三档上分别改写 4,096、8,192、10,240 个 MEM 父系数，增加 32 维读出与按作用域隔离的键值权重。每档 11 条角色事实均可读回，原生 HIA 分别调用 132 次。独立的 64 对测试库显示，完整稠密模型的记忆 MSE 依次为 3.31×10⁻⁹、3.56×10⁻⁹、3.71×10⁻⁹。去除主体后为 1.06×10⁻¹³、2.12×10⁻¹³、2.98×10⁻¹³，紧凑查询为零。三档精确回忆都应保留紧凑路径。

## 最有区分力的任务对照

[主线协议][har]定义九通道 UCI HAR 活动识别，训练 5,646 窗，验证 1,706 窗，独立测试 9 人共 2,947 窗。结果来自一个名称未含 HCSN 的[独立分支 4e252a55，报告第 5 节][harResult]，采用 CPU 的 21 次拟合，模型约 3.5 万参数。这个实验与三档模型、主线另行启动的 GPU 套件分别计量。

| 方法 | 测试窗平均准确率 | 按人等权 | 拟合平均秒数 | 测试前向平均秒数 |
|---|---:|---:|---:|---:|
| 全量 HCSN，反向传播 | 87.65% | 86.90% | 347.62 | 5.691 |
| GRU | 87.18% | 86.52% | 108.53 | 1.099 |
| Transformer | 86.30% | 85.57% | 97.59 | 1.306 |
| 固定 HCSN 加岭回归 | 84.39% | 83.18% | 18.98 | 5.633 |
| LIF | 83.67% | 83.05% | 141.57 | 1.640 |
| 原始特征加岭回归 | 75.36% | 74.52% | 1.78 | 0.026 |
| 固定 HCSN 加梯度头 | 73.51% | 72.69% | 28.54 | 5.614 |

固定主体加岭回归的测试准确率比原始特征岭回归高 9.03 个百分点，能支持该任务上的表示价值。两个岭回归臂都用过训练标签，三次运行的输出完全重复。全量 HCSN 对 GRU 的按人优势只有 0.38 个百分点，逐种子净命中分别为 +13、−81、+109，九人中四人为正，原报告 Holm 调整后 p=0.796875，拟合均时约为 GRU 的 3.20 倍。

[独立特征编辑][old]的汇总也给出反例。查询命中从 2,032/3,276 上升到 3,126/3,276 时，旧任务命中从 4,382/7,672 降到 3,788/7,672。两种实现各只有 2/6 拟合达到收敛门。[Cell 的多语工具实验][cell]在 6 种新语言的 1,194 次评价中，仅用动作名命中 554 次，保护式直接解命中 568 次，同保护 BP 命中 595 次。后者是相邻的 Cell 证据，未检验本次三档 HCSN。

## 哪些机制值得保留

1. **事件关联扫描。** [模型代码][stem]让当前输入决定瞬时速率，持有区间内保持不变。每通道更新为 \(b'=d_b b+ga+r_b,\ a'=d_a a+r_a\)。添加常量坐标后是上三角矩阵乘法，结合律允许分块、并行前缀和冷续算。若让同层旧状态改变当前速率，必须重推这一性质。[扫描实测][scan]在长度 8,192 时，旧并行与新树扫描加伴随分别为 136.837 和 30.581 毫秒，长度 128 时为 5.471 和 5.894 毫秒。该比较不含稠密投影、损失与优化器，手写伴随仍属反向传播。
2. **状态与可撤销知识分离。** 当两个初态经历相同驱动时，就绪差按 \(\exp[-\sum_t (0.5+f_t)\Delta t_t]\) 衰减。双状态递推适合短程证据累积，长期事实应另有带来源和撤销记录的存储。[类型化知识][knowledge]已经用 260 个 FP64 标量表示 46 个单位或校准项与 19 个算法，做过 128 次顺序编辑。它能组合已声明公式，未展示任意自然语言到公式的映射。
3. **受保护的参数场编辑。** [R2 参数场][pft]通过共享残差协调多个 Cell。在同一单位及坐标约定下，以正定度量 \(M\) 最小化改变量，在线性约束 \(A\delta=r\) 可达时有 \(\delta=M^{-1}A^\top(AM^{-1}A^\top)^\dagger r\)。把保护目标写成增量为零的额外行，先检验相容性，再检验序列化后的残差、真实旧任务与跨角色影响。已有成本例子的端点误差为 2.78×10⁻¹⁷，另 64 条保持。[非线性与分片研究][pft2]未给出从输入输出唯一还原深层模型的依据。
4. **编辑与执行分权。** [0.1B 会话记录][edit]显示 ACT 目标坐标改变 0.03124998，两个保护点最大误差 2.98×10⁻⁸。七事件、同一后缀输入下可冷恢复。这个结论依赖头不反馈至主体及未来输入不变。在真实行动影响环境后，要重新比较整段轨迹。主线 [Rust bridge][rust] 通过 45/45，使用新 tiny 运行和已保存 0.1B 输出回放，两个头是数值回显与取反。[宽读出][wide]有分段实验，[0.1B 容器][split]有本地重开检查，[材料载入][current]和 [Agentd 提案][agentd]有独立接口资格，仍缺普通请求持续采用三档模型的证据。
5. **HIA 执行边界。** [Q24 运行记录][runtime]覆盖 6,426 个状态对，另有选行、计数和信念控制核。该固定版本的[独立语义检查][hia]未覆盖 Bayes 程序两类带检查的乘除操作。需分别验证整数核、整网数值、生产调用及部署后任务效果。

## 对下一轮验收的约束

- 同一输入历史、同一知识表和同一预算，同时比较完整模型、去掉稠密残差、状态每步清零、仅末事件和强紧凑解。只有去掉某条路径确实损害留出任务，才把收益归给该路径。
- 在写入前确定任务族、未见组合、错误输入和撤销测试。报告编辑正确率、保留集、无关旧任务、尾部成本、拒绝错误及确认后的真实外部效用。用全体测试结果选过参数的任务只能作为开发集。
- 实际 RSI 需要独立评价端判断改进、版本化采用、另一轮冷启动消费、跨任务复验和失败回滚。单次权重写入、固定问题的正确答案或代码合并均不足以证明这一闭环。

[qvi]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/codex-rs/hepta-neuron/src/hcsn_qvi.rs
[early]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_audit_20261222/REPOSITORY_REVIEW_ZH.md
[hx]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_audit_20261221/HCSN_HX_Prior_Comparisons_20261221_ZH.md
[erlang]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12ef25af15e40b53b44b277e61d799f670127b4a/tools/hcsn/erlang_flow_20261224/BENCHMARKS.md
[paired]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/active/README.md
[rsi]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/EVALUATION_RESULTS_v1.json
[old]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/strict_output_20261225/proper_logit_edit/matrix_free/batch_targets/SUMMARY.json
[stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/tools/hcsn/direct_stem_20261227/upstream/model.py
[program]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/tools/hcsn/direct_stem_20261227/program.py
[direct]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_foundation_20261227/FINAL_DELIVERY.json
[comparison]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_foundation_20261227/BRANCH_FOLLOWUP.md
[r2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/projective_stem/PROJECTIVE_STEM_REPORT_ZH.md
[budget]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_foundation_20261227/BUDGET_CONTROLLER_RESULTS.md
[compact]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_foundation_20261227/RESULTS.md
[edit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/editing/RESULT_ZH.md
[rust]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/editing/native_bridge/RESULT_ZH.md
[scan]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/scan/GPU_RESULT_ZH.md
[oscillation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/oscillation/RESULT_ZH.md
[runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/runtime/README_ZH.md
[har]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/encoder/README_ZH.md
[facts]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1452730c67aef257712ea090267a82aef66c8fe7/research/hcsn_stem_20261228/RESULTS_SUMMARY.json
[roles]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1452730c67aef257712ea090267a82aef66c8fe7/research/hcsn_stem_20261228/REPORT_ZH.md
[knowledge]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/knowledge/KNOWLEDGE_REPORT_ZH.md
[pft]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/parameter_field/PARAMETER_FIELD_DERIVATION_ZH.md
[hia]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/dynamics/hia_lowering_audit/AUDIT_REPORT_ZH.md
[current]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55cbc64fe18be113759c03a875c8c4f9d48c2348/codex-rs/hepta-agentd/HCSN_MATERIAL_PINS.md
[factor]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/213144e5208ebff808c12d051bd43e95979a80c1/experiments/multimodal_output_portfolio/joint_feedback_20261224/QVI_BIAS_ZH.md
[hxHia]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/112f915f670bee4b1bb50156531bdcd006b264ee/tools/hcsn/hx_strip_20261224/renewal_group.hepta
[harResult]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e252a55aa8fb6d59cd4de62e5feff466cd26e80/research/chain_hepta_adoption_20261228/Chain_Hepta_Adoption_20261228.md
[wide]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6477346f6b282d14ef85c66a98ed461da64c646/tools/hcsn/editing_continuation_20261228/native_bridge/rust/examples/segmented/README.md
[agentd]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03f687ac26be197d0bc299f3b9dc4000952fe5e7/research/agentd_integration_528c/QUALIFICATION.md
[cell]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e828ef331cb7d99a1d19146be0e1f9329294f345/research/cell_routing_20261226/README.md
[mobile]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c6601d5795cda3c6b44733ef306b397bd84b662/tools/hcsn/mobile_razr_20261227/README_ZH.md
[pft2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/35d3c729b985037bdf7ddd71f49537a34dac9758/research/pft_boundary_solver_20261214/continuation_20261227_c1ae/RESEARCH_REPORT_ZH.md
[split]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a45531ce56b313295d15110612bd20e52078bbdd/research/chain_joint_replay_20261228/phase_84_resident/counts84/README.md
