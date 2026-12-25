# Hepta 多模态输出组合的仓库审计

2026-12-24 至 25 日。审计单位为 Git 提交，研究实现和生产能力分开判定。

## 覆盖范围

| 主干版本 | 追踪条目 | 不同 blob | 文本 | 不透明条目 | 总字节 |
|---|---:|---:|---:|---:|---:|
| [实验冻结时](inventory.json) fd736034 | 18,340 | 17,656 | 17,862 | 478 | 313,551,852 |
| [复核时](current-inventory.json) c85ff8b8 | 18,326 | 17,640 | 17,861 | 465 | 311,899,662 |

[audit.py](audit.py) 读取完整树，对每条路径读取对象内容、核验对象标识、计算内容摘要和整树次序摘要，并核对文本、行数、扩展名、软链接与指定源码符号。后一次共有 4,446,618 行文本，含 6,970 个 Rust 文件、1,748 个 Python 文件。目录计数包括 codex-rs 10,423、research 4,943、tools 1,193、qualification 683、docs 244、experiments 89。主干两版差异为 66 件修改、14 件删除，涉及隐私清理。本研究分支已纳入后一次主干，相关 Rust 文件和调用点计数不变。本目录尚未合并回主干。

初查有 5,896 个实际分支头，507 个名称含 ndu 或 portfolio。逐对象统计覆盖以上两份主干快照。按调用关系、模型来源和训练记录深入读了与本目标有关的实现及十个研究分支快照。未对每个远端分支、历史提交或全部压缩包内部内容做语义审计。代码字面命中能定位调用和缺口，无法排除所有动态注册路径。未全量执行产品 CI。

## 从输入到交付的真实路径

| 部位 | 代码证据与当前边界 | 对本项目的影响 |
|---|---|---|
| 编码与融合 | [multimodal_stem.rs](../../../codex-rs/hepta-neuron/src/multimodal_stem.rs) 提供 Q24 投影、模态身份、世代、缺失位、输入宽度上限 4096、单投影输出上限 1024。相关命中集中在定义、测试和导出 | 适合做受约束的融合层。原始多媒体编码、跨模态记忆和重建还需要独立实现 |
| 动作头 | [cell_head.rs](../../../codex-rs/hepta-neuron/src/cell_head.rs) 允许 4096 输入和 16 动作。[head_learning_contract.rs](../../../codex-rs/hepta-neuron/src/head_learning_contract.rs) 的受限更新宽度为 64 | 五动作头可放入现有尺度。不能据此推定每个大张量都能用同一学习接口更新 |
| 偏好与效用 | [preference.rs](../../../codex-rs/hepta-ndu/src/preference.rs)、[recursive.rs](../../../codex-rs/hepta-ndu/src/recursive.rs) 与 [NDU_FBSDE_SPEC](../../../docs/learning/NDU_FBSDE_SPEC.md) | 原递归入口处理有限期、标量、零噪声。主干另有条件矩和协方差回归。[显式 Z](DOWNSIDE_ZH.md) 已复用这些原生模块，带跳跃与用户相关的闭环尚无验证 |
| 预测与估值 | [joint_world_model.rs](../../../codex-rs/hepta-bellman-operator/src/joint_world_model.rs)、[joint_entropic.rs](../../../codex-rs/hepta-bellman-operator/src/joint_entropic.rs)、[joint_action_table.rs](../../../codex-rs/hepta-bellman-operator/src/joint_action_table.rs) | 保留 outcome 与 successor 的联合原子，能做固定正风险递推和完整动作表工作量检查。主干指定符号只命中实现、测试和导出。本次通过独立实验入口调用 |
| 状态与预算 | [modality_portfolio.rs](../../../codex-rs/hepta-ndu/src/modality_portfolio.rs)、[generation_rollout.rs](../../../codex-rs/hepta-ndu/src/generation_rollout.rs) | MP1 有真实版本、动作确认、预算和交付约束。其自身配置的 MAC 数与本次小型 HCSN 运行的真实硬件成本不等价 |
| 产品入口 | [配置](../../../codex-rs/hepta-agentd/src/config.rs)、[产品执行器](../../../codex-rs/hepta-agentd/src/intelligence_product_runner.rs)、[普通入口](../../../codex-rs/hepta-agentd/src/main.rs) | 可安装执行器。默认调用提供方为空，扫描中显式调用注入只见定义，评价信任配置仅见定义及测试。在主干未找到普通请求经四种真实生成头完成独立评估、采用与冷恢复的证据 |

## 应计入的既有研究

[自然数据与编码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bfffb444e74313430427877dc5c433e64942b266/research/ndu_natural_p16_20261223/e64_verification) 已用 744,371,488 参数的固定编码器对 16 组受损输入执行 64 次四模态编码。第 2–12 节实验直接使用既有 4×768 特征。后续[编码器重载](ENCODER_ZH.md)重新执行全部输入，联合训练末端五个张量，冻结剩余主干。训练与评估参与者各八人，数据为 EPIC 的小型修复实验。

[自然三臂](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_natural_phase_20261223/FORMAL_THREE_ARM_RESULTS_ZH.md) 中可训练相位相对固定相位仅改善约 9.48×10⁻⁸，两者均低于 plain，且三组文本全空。既有 [head8 评价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_heldout_eval_audit_20261223/RESULTS_ZH.md) 已解决其固定全输入任务的空文本问题，输入配对收益微弱。

[实际回溯更新](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bfffb444e74313430427877dc5c433e64942b266/research/ndu_actual_backtracking_20261223) 选择步长 1/128。此前训练分区的合并 CE 从 0.28314194 升至 0.29054098。新四臂比较保持这一选择，不把它归为本次训练。[另一条递归训练线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/86eb78a3f915f9f0b400f862d83d2657f458640b/experiments/multimodal_output_portfolio/recursive_training_20261224) 研究连续递归风险导数。本次直接优化实际整数分配，再做完整字节和控制检验。

[既有 HIA 基准](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_continuation_20261223/inference_benchmark/RESULTS_ZH.md) 在 172,035 条路径上报告预备 NumPy 每条 0.266878 ms，替换选择器后为 0.289448 ms，增加约 8.46%。本次能证明新的小内核在给定模型里的机器实现，尚无端到端提速证据。

## 原验收项复核

沿用 [主干阻塞清单](../native_joint_20261223/BLOCKERS_ZH.md)。同一结果在不同层次的作用如下。

| 项 | 本次实际推进 | 还需满足的条件 |
|---|---|---|
| J1–J4、M1–M3 | 复用联合原子、正风险递推、工作量、三类控制定义。加入[中断交付](INTERRUPT_ZH.md)、[软策略校准](PROPER_ZH.md)和[反馈分解](INFORMATION_ZH.md)。在全部 73 种终止路径上保留终值和费用 | 学习的稀有转移与选择后的校准需新来源数据 |
| E1、E2 | 已核验封存特征、物理状态、非空输入组合和掩码。224 个缺失特征干预加 16 个全输入原件。四个小编码器均有联合更新。[原 E64 和实际动力学](JOIN_ZH.md)同次更新，已逐条冷重放并验证末端五个张量的反向传播和重载。后续[完整 E64](TOWER_ZH.md)从原始输入重建全部梯度 | 真正采集缺失、异步到达、未见设备和大规模持续训练 |
| G1 | 真实 UTF-8、32×32 PNG、16 kHz 单声道 PCM、四帧 32×32 AVI。原样保留和合法性筛选覆盖本次有限树 | 自由生成、语义、配音同步、长视频、用户指定时长和质量评价 |
| C1 | [bridge.rs](bridge.rs) 实际调用主干 Bellman 及 MP1，回填记录中的缓存。另以 [owner.rs](owner.rs) 在同一实验请求中完成 160 次自适应决策与 1,168 次预定路径确认 | 尚需在普通产品入口装配，执行实际资源限制和授权。实验直接拟合数据，不继承 verified dataset 的生产资格 |
| C2 | [两阶段四头强度](RESOURCE_ZH.md)给出全局上界和分期控制对照。[显式下行驱动](DOWNSIDE_ZH.md)另做 2,016 次原生条件回归 | 独立样本上的概率校准、尾部覆盖和长时域预测误差 |
| T1 | 22 块模型重建、115 个策略参数直接更新，18 个活跃块完成三组联合训练，已核对 1,728 次条件矩求解。[小编码器](RAW_ZH.md)和 [E64 后缀](ENCODER_ZH.md)已在有界目标上联合训练。[原始入口重放](JOIN_ZH.md)覆盖 1,743,756 个联合参数，[双机核验](REPLAY_ZH.md)复查六步参数。[四塔和 Hepta](TOWER_RISK_ZH.md)在 745,196,716 个活动参数上重建两种风险梯度并更新，复评整数净值降低 | 大规模多步训练、真实交付持续改善与一般递归 NDU |
| T2 | 显式模拟计费、固定方案、强单专家、风险中性、观测缓存及直接动作对照。[新参与者序列](SEMANTIC_ZH.md)上的直接效用组全部退化为常量，[校准](PROPER_ZH.md)后的优势随人群变号。[同权重对照](TRANSFER_RISK_ZH.md)三组均值为正，两组删一会变号 | 新参与者上相对最强同信息策略的质量与全成本净优势 |
| H1 | HIA 小型整数分配器、[五选一和预算后继](NATIVE_ZH.md)通过直接后端、最终 ELF 与限定调用模型检查。[Q24 原生扣费](GRID_ZH.md)已覆盖 1,998 条表内路径，另有[条件观测](SENSE_ZH.md)及[已付费的掩码分配](DISPATCH_ZH.md) | 大张量、训练、实时设备和全路径成本 |
| P1–P3 | 保持研究权限及产品默认状态，未开启自动采用 | 正常 agentd 请求、可信独立评价、发布、回滚和跨进程冷恢复 |

**工程取舍。** 保留现有 cell 与 owner 的边界。把系统目标、内容生成、观测条件价值、预算准入和实际结果分别记录。在下一阶段，首先把单路径执行器与原生预算 owner 接入同一条正常请求，做最强固定方案和零风险对照，再让独立评价决定是否更新。对无法覆盖的状态返回保留策略或明确拒绝。当前数据支持研究分支，不支持修改产品默认路由。

## 12 月 24 日追加核对

再次列举远端 5,905 个分支头，主干仍为 c85ff8b8。分支头清点与内容逐项检查的范围不同，完整路径和对象扫描指上列两个主干版本。对本次研究直接依赖的分支另外锁定源码和结果，并逐项核对。以下为指定提交时点的结论。

| 相关工作 | 与本研究的接口 | 目前的证据边界 |
|---|---|---|
| [HCSN 解析路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd2be7215941bdac16fb1941888adc202de74aec/tools/hcsn/hx_strip_20261224/ROLL_ERROR.md)、[延长 BP 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd2be7215941bdac16fb1941888adc202de74aec/tools/hcsn/hx_strip_20261224/ROLL_EXTEND.md) | cd2be721 的三状态重发给出有界驱动下整条边界路径的双向稳定性。另有 1,125 参数分类图及直接写入、校准、微调组合 | 解析路径的可逆性不保证主轴切分保留决策信息。这里直接复用 1775ba7c 的八帧双通道 BoundaryFlow，核对两份原特征清单。三状态重发和本实验用的动力学须分开验证 |
| [NDU 输出完成控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03da0ca306bf608a7c362be26d7fbe104faef8be/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_ZH.md) | 03da0ca3 报告固定目标和约束下参考方向、三次真实模型更新、条件线段修正核 20 个案例 | 固定扰动下像素和 MAC 仍未通过。参考余项到实际模型、环境重建、原生等价复核各有未完成项。本目录的上界不覆盖那条分支的网络权重更新 |
| [七类 Cell 迭代持久化](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/af406e7d8c3dbb814a1d3beab9a4d4b15213707d/research/seven_cell_20261224/ITERATION_PLAN_ZH.md) | af406e7d 规定先记录意图，再由原所有者核对并持久化回执，采用与保留都须完成交接和读回 | 该提交给出计划。不能把本目录的数值控制重放、局部核准入或独立评分当作普通任务接入证据 |

[行动依赖控制](ENDOGENOUS_ZH.md)解决了草稿是否能影响后继读出的问题。[条件结算](FILL_ZH.md)对部分完成、到期和非法回执做了原生执行检查。[新数据](AV_RESULTS_ZH.md)与[后续压力试验](NOVEL_ZH.md)显示直接距离规则在跨脚本场景比当前 HCSN 分区可靠，且一个预先固定的陌生前缀分支具有净收益。四头同时改善、真实验收与普通服务闭环仍然独立。

## 第二次增量核对

仍为 5,905 个远端分支，主干 c85ff8b8，相关研究头有三处更新。以下核对针对版本间的增量，原有结论按提交保留。与本次实验关联最直接的变化如下。

- [七类 Cell 的跨进程迭代](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e619d0b6e0a731ecacb4cb3abea92560e3980e82/research/seven_cell_20261224/ITERATION_ZH.md)已有运行记录。该分支新增可选的 [AgentdLearningOwnerV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e619d0b6e0a731ecacb4cb3abea92560e3980e82/codex-rs/hepta-agentd/src/learning_owner.rs)。核对 [汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e619d0b6e0a731ecacb4cb3abea92560e3980e82/research/seven_cell_20261224/iteration_review.json)和逐代日志，首代采用 7 笔、次代保留 6 笔，换进程后确认，下一任务样本合计 7,104。测试中真正未见的科研任务为零。主机负责阶段来源和发布，默认 daemon 未接入。该分支改变了之前“只有计划”的状态，主干和本实验分支并未自动获得这条路径。若接入本模型，需要将生成器、统计量、候选表、费用和共同输入绑定在同一更新范围，并保持独立评价数据与训练隔离。
- [连续边界记忆](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a91afbe305821231e6d6733a0f595845a07d772/tools/hcsn/hx_strip_20261224/ROLL_MEMORY.md)说明给定初始状态、全程未饱和的消息和驱动范围时，三状态单元可以从整条轨迹恢复驱动。它不保证从最终读出恢复输入，也不直接覆盖这里的八帧 BoundaryFlow。两者都需要注意读出压缩后的信息损失。本次 [读出尺度试验](CONDITION_ZH.md)改变可训练头的输入，未据此声称反演成立。
- [输出完成分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e0ae50bd75ac3637f3b53b1ab102743432dda01/research/ndu_completion_20261219/affine_buffer_words_20261222/v1/review/ROOT_SOURCE_REVIEW_ZH.md)的 f1/f3 字缓冲源码审阅允许继续进行限定请求，尚有物理存储分离、执行器与留存产物等条件。不能把这项局部工作当作整个张量后端的实机证明。这里的 HIA 结果只依赖已固定、单独验证的扣账核。

上述其他分支数据取自其已提交的报告和记录。本次独立执行的是本目录里的训练、交付和原生扣款。

## 第三次增量核对

远端清单仍为 5,905 个头。按实际取回的对象标识核对新版本，分支在列举和抓取期间仍有写入。研究目录 db707d36 对复核主干的差异只有该目录 621 个新增文件。经远端重新抓取并解包该目录，编译 Python 源码并运行 64 个公开和指定依赖的检查入口。后续提交需要重新验证。

- [HCSN 视听边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec7aeb0f5828d1f13267108820e821900b8cf3a2/tools/hcsn/hx_strip_20261224/AV_BOUNDARY.md)使用 1,152 个可学习配对系数和每地址八个重发单元。[历史消融设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec7aeb0f5828d1f13267108820e821900b8cf3a2/tools/hcsn/hx_strip_20261224/ROLL_RESIDUAL_PLAN.md)也区分静态响应和跨时的再发行贡献。三个核心文件 roll_cell、killed、strip 与本次锁定的 5a91afbe 逐对象相同。该研究目标为配对和改写，本目录[条件增量](ROLL_BANK_ZH.md)直接比较联合输出效用。
- [七类 Cell 的迁移比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/DISCOVERY_ZH.md)在三个开发源接受更新后，固定父规则更换搜索程序，四个外层来源、两种底座只得到一胜五平两负。执行迭代与递归收益仍须分别判断。其 2,400 个外层输入预先冻结动作，评分程序与训练步骤隔离，尚无另一个独立受托评分人。
- [输出完成控制的 r11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8577a655c42ce24de69f249e185f0300093877b0/research/ndu_completion_20261219/physical_runtime_recovery_20261222/segmented_acquisition_v2/r11/actual_v1/README_ZH.md)实际复核了一个分段的完整读回和元数据。该段零安装、零模型运行。不能据此把原有执行器和整机接入缺口标记完成。

## 第四次增量核对

远端仍有 5,905 个分支头，主干仍为 c85ff8b8。本目录重新取回 35c87e06，目标目录 688 个新增文件，主干差异仅限该目录。解包后执行 Python 编译、65 个公开检查入口和 8 个额外测试入口，全部返回零。这里复核的是研究目录，未运行整仓集成检查。

- [输出组合方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/32e2ae5e27f389ec9d1d569f3cc8bd6e648e5d07/research/ndu_completion_20261219/entropic_physical_budget_theory_20261222/NDU_ENTROPIC_PORTFOLIO_METHOD_ZH.md)以给定联合物理核、有限信息史、指数效用与期望物理预算求策略的初始混合。[有限参考](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/32e2ae5e27f389ec9d1d569f3cc8bd6e648e5d07/research/ndu_completion_20261219/entropic_physical_budget_reference_20261222/v1/actual_v1/RESULT.json)实际记录 14 例，passed 为真，未运行数值指数或对数，general_NDU_proved 为假。本次停止问题继续允许根部混合，并让三元观众关联未知，求相对矩比值，逐条路径仍须满足实际支出上限。
- 同分支的[仿射字缓冲](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/32e2ae5e27f389ec9d1d569f3cc8bd6e648e5d07/research/ndu_completion_20261219/affine_buffer_words_20261222/v1/revision_03/actual_v1/README_ZH.md)在 f1 七项达到预期，f3 地址范围验证超时。新一版源码审阅不能替代整套实机验证。
- [双极性边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd9ae25e10d6f1117fd59c0b8391e7aa36ef83e8/tools/hcsn/hx_strip_20261224/ROLL_CHANNEL.md)把相反驱动送入两套队列再差分。4,096 帧保持后直接写入的 64 次幂路由为 1,064/1,812 字节，原始输入 1,038/1,812。直接写入与局部迭代的演员等权差异区间分别为 [0.353,2.976] 和 [−1.020,2.359] 个百分点，两者都未穿过前端做反向传播。固定的三个重发核心源保持相同。此结果值得在端到端组合生成中独立检验。七类 Cell 对照的 68d5180b 未变。

## 第五次增量核对

主干仍为 c85ff8b8，分支数 5,905。检查 613c01df 的独立解包时发现旧时钟模块的摘要失配。三个新的评价或训练脚本使用了旧名。提交 41b8f920 恢复原件并为新研究单独命名，重新生成八份记录。与修复前比较，除耗时和程序摘要外，数值和控制决定全部相同。再取回 3fc0e90e，主干差异为该研究目录的 755 个新增文件，空白和格式差异检查通过。从该提交解包并编译全部 Python 源，75 个公开入口和 9 个另需依赖的检查全部通过。

- [输出完成控制的 Brownian 变换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a5321bd1ba5990401d3c47d8d63735fd385a084a/research/ndu_completion_20261219/entropic_physical_budget_theory_20261222/general_BSDE/v2/GENERAL_BSDE_LINEARIZATION_ZH.md)明确要求共同固定的单调函数。其线性化的策略聚合还需匹配根随机选择的信息流。本目录随时间改变系数的风险使用不同的条件变换，已单独推导幂递推，不能直接套用这个线性结论。
- [RAVDESS 计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/13faf9c0360f6dc06e2909e49e65c27ab9ee7705/tools/hcsn/hx_strip_20261224/ROLL_RAV_PLAN.md)用 24 名外部演员的语音视听配对检索，限 6 种表演。这里的[外测](RAV_TRANSFER.md)采用全部 8 种语音表演，独立从原始发布核对分包，做有序字符及连续物理预测。二者不能合并计为同一指标。

## 第六次增量核对

主干仍是 c85ff8b8，远端 5,905 个分支头。取回本分支 25c096f0，相对复核主干只有本目录 788 个新增文件。解包、编译并运行 80 个公开入口和 9 个附加依赖测试。两个整数区间推导程序还各自从存档份额重算。第一次汇总命令将前一条输出与摘要命令接在同一行，未生成有效校验清单。修正命令后用 git show 逐个对照复算文件与远端内容，两份均逐字节相同。

- [HCSN 六选配对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6843003de31bca82072fddbbb89cb61fb9b6983c/tools/hcsn/hx_strip_20261224/ROLL_RAV.md)已完成 1,152 个视听片段的跨语料对应实验。之后的[置信度校准](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd888072d528eddc1f7e3c648f94639c0c4e8509/tools/hcsn/hx_strip_20261224/ROLL_CALIBRATE.md)用兼容八步模型改变评分尺度，已经看过外测结果，固定半径 2 的源留出 NLL 增加 .122，外测却减少 .411。相关[债券面额模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd888072d528eddc1f7e3c648f94639c0c4e8509/tools/hcsn/hx_strip_20261224/NOMINAL.md)处理按发行面额的移动边界。此处并未把它计为端到端生成收益。
- [完成控制 V28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c636c7770793e74de2189505f09f233064d17b9c/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_ZH.md)记录 CRRA 参考 16 个案例、14 个精确线性规划，HIA 字缓冲 R4 的 10 个案例及 18 个有限求解结果。新的纯内点物理试验在该提交时未收齐，完整行动列还须保证同一可见历史上的动作一致及目录绑定。[增广控制推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c636c7770793e74de2189505f09f233064d17b9c/research/ndu_completion_20261219/entropic_physical_budget_theory_20261222/control_oracle/v2/CONTROL_ORACLE_ZH.md)对固定单调变换补充了短时一致性条件。本文[信号构造](SIGNAL_ZH.md)用直接的两期积分和整数区间证明，未假设任意状态依赖变换都自动满足那些条件。
- 七类 Cell 研究头仍为 68d5180b。后续本目录的[跨语料检验](RAV_ZH.md)、[策略联合求解](REBALANCE_ZH.md)和[偏好限幅](BOUNDED_ZH.md)均观察到训练内外的差异。它们不能推导为默认 Agentd 的生成、采用和跨进程复用已通过。

## 第七次增量核对

远端仍为 5,905 个分支头。主干 c85ff8b8 未变。取回 054931ee 后，在独立解包中复跑公开检查、依赖检查和两份两期积分的整数区间复算，全部通过。再取回 6897506c，相对主干仍只新增本目录的文件，当前为 853 个。全仓主干清点、远端分支指针清点和本实验的实际运行是不同层次的证据。

- [完整策略列第三版](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f94ca3fb0e81fc90150bffeaebd488188c9bfcc/research/ndu_completion_20261219/complete_policy_column_20261222/actual_v3/README_ZH.md)40 项按预期完成，5 项返回、35 项按各自条件拒绝。[纯内点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f94ca3fb0e81fc90150bffeaebd488188c9bfcc/research/ndu_completion_20261219/e96_reference_projection_20261222/pure_interior_endpoint_20261222/science_actual_v1/README_ZH.md)新任务已经收齐。10 次试验中 3 个候选通过原均值五门，7 次在低成本阶段拒绝。后继[固定比例扰动](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f94ca3fb0e81fc90150bffeaebd488188c9bfcc/research/ndu_completion_20261219/e96_pure_interior_saved_error_20261222/v1/actual_v1/README_ZH.md)在 512 个训练上下文上以 $1/512$ 混入任意概率律，3 个均值通过的点都通过鲁棒根效用、质量、MAC 检查，全部未通过鲁棒像素差检查。最坏像素差分别为正的 $1.3684\times10^{-8},3.2988\times10^{-9},1.1775\times10^{-8}$。这一结果表明组合效用提高与分头退化仍须同时检验。
- [重置首达第三版的独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f94ca3fb0e81fc90150bffeaebd488188c9bfcc/research/ndu_completion_20261219/entropic_physical_budget_theory_20261222/reset_first_passage/v3_independent/REVIEW_ZH.md)修复有限菜单可测选择与增长界，要求完整联合首达核。它不提供实际解码或无限干预的误差控制。
- [HCSN 无标签偏置编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1890971b0eccbc31079101454075a22b8adb5b9d/tools/hcsn/hx_strip_20261224/NOMINAL_PILOT.md)在同一人的校准上有效，[类别构成压力测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1890971b0eccbc31079101454075a22b8adb5b9d/tools/hcsn/hx_strip_20261224/NOMINAL_SHIFT.md)中未见两人的前四类优先条件下，首层编辑由 82.78% 降至 80.60%。当前七种提案实验仅在原训练集上固定检测阈值，不使用外部测试者其他录制校准。

## 第八次增量核对

重新列出 5,905 个远端头。主干 c85ff8b8 和七类 Cell 头 68d5180b 均未变。本研究分支从远端取回 f8f98769，相对主干变更 935 个文件，空白检查通过。与上轮相比，HCSN 头变化 83 件，完成控制头变化 256 件。下述进展为各分支文件中的结果。

- [HCSN 重启边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11b49aabaa83779224511b6913b6d95f76c47fe8/tools/hcsn/hx_strip_20261224/RESTART_WIRE.md)把最优停止边界作为每帧唯一输出，给出有界驱动下不依赖序列长度的稳定性界。权重重建例要求已知每层目标边界轨迹，目标有扰动时共享方程可能拒绝。它为前向输出过程提供了一种可反解的内部状态，不能直接解决仅有最终输出时中间轨迹的可识别性。这里只读了该分支的报告，本目录的双侧模型继续用原来绑定的再发行表。
- [完成控制的 Rust 物化](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/818497e5ae5f5ee9d5f3ad11ecafb18d330bdeaf/research/ndu_completion_20261219/generation_owner_real_rust_20261222/materialization_v2/README.md)已生成 10,453 件候选树，尚未执行 Rust 八例及解码器测试。[133 件装配映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/818497e5ae5f5ee9d5f3ad11ecafb18d330bdeaf/research/ndu_completion_20261219/e96_robust_first_feasible_20261222/assembly_review_v1/PROTOCOL_ZH.md)要求实际新装配、32 例资格和后续模型调用，不能以既有资格代替。本目录对真实 GRID 信号的约束优化和实际扣费也没有完成该分支的这些门槛。

## 第九次增量核对

本次仍有 5,905 个远端分支头，主干 c85ff8b8、七类 Cell 68d5180b。研究分支 429bd4f6 相对主干仅新增本实验的 956 件文件，空白检查通过。独立解包重跑公开汇总、含依赖的合成对照与两种整数区间计算，两份区间文件字节匹配。后续提交另行核对。以下是读取并行分支报告的结论，没有将其计作本实验的运行。

- [HCSN 的听觉编码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8a3083e094e259708655f904976b17ca18d6b80/tools/hcsn/hx_strip_20261224/RESTART_SPEECH.md)中，完整对数 BP 和静息切线的官方正确率为 84.78% 与 84.75%，按人等权为 66.76% 与 66.73%。对数直接写入官方 84.16%，相同种子的训练时间比中位数 9.53。效果未匹配，不能据此宣称达到同一精度时直接写入有该加速。[整句投影](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8a3083e094e259708655f904976b17ca18d6b80/tools/hcsn/hx_strip_20261224/RESTART_POOL.md)给出消除逐帧监督后的秩和收缩条件。输出组合中可观测的是到期交付，故评估不同持仓需要保留提案批次和到期时间。仅有终值时不能无条件恢复内部驱动。
- [完成控制的新版装配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d31285c47e6ebc0e79f0e28b1421083e25a28fba/research/ndu_completion_20261219/e96_robust_first_feasible_20261222/setup_actual_v2/README.md)已完成 133 个源文件和元数据，形成 135 件规范文件。报告明确没有调用模型。[真实 Cargo 构建记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d31285c47e6ebc0e79f0e28b1421083e25a28fba/research/ndu_completion_20261219/generation_owner_real_rust_20261222/build_failure_v2/README.md)表明运行方识别内部链接后终止了编译，后置检查也拒绝，八项测试未执行。该记录不能说明算法本身能否通过验证。

## 第十次增量核对

远端 5,907 个分支头，主干仍为 c85ff8b8。重新取回研究分支 69e6eb5d，相对该主干新增 997 件，空白检查通过。新出现的清理分支和七类 Cell 稳健归因分支均保留。以下为相应分支材料中的记录。

- [七类 Cell 稳健归因](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/723ac3bd862c44331bd1241c1fe9a2265ecdb3ea/research/seven_cell_robust_credit/FOLLOWUP.md)第一轮允许一次反馈变化时，256 个单元中有 11 个提出不同策略，4 个获 B 采用，改变 73 次 C 读取，主终点 1/8。下一轮只改变标签，在两路预测不同的 $d$ 行内，若正、负反馈计数是 $p,q$，最多改 $k$ 行的最坏扣分为 $16[\min(k,p)+\min(k,d-q)]$。这要求固定两条预测。输出组合的连续净效用有另一套量纲，要按同一条真实记录计算两路损失差，不能直接用这个扣分。[按选择读取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/723ac3bd862c44331bd1241c1fe9a2265ecdb3ea/research/seven_cell_robust_credit/ON_DEMAND.md)给出的进程分工，可用于区分减少调用、减少系统调用返回字节和减少端到端时延。
- [重启边界四视图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c96cca966d089f0c33a666af5af9049af6d82f8e/tools/hcsn/hx_strip_20261224/RESTART_MODAL.md)报告 90 次拟合。在新脚本上的误差改善，有界边界 5.936%、对数边界 4.994%、tanh 6.019%、Transformer 5.778%。跨语料时有界边界 5.032%、Transformer 5.505%。本目录的[边界实验](BOUNDARY.md)固定新价格层外的训练条件和真实交易机制，专门测量对组合目标的影响。
- [完成控制新装配资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3165b8e5d173c04200a27d4ebe59343323f0d14f/research/ndu_completion_20261219/e96_robust_first_feasible_20261222/qualification_actual_v2/README.md)32 项合成资格通过，物理试验 0 项。[原生构建第三次记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3165b8e5d173c04200a27d4ebe59343323f0d14f/research/ndu_completion_20261219/generation_owner_real_rust_20261222/build_only_v3/actual_failure/README.md)中两次均在原缓存不变性检查时停止，五个命令阶段未执行。10,453 件源材料未变。该分支的编译和八项测试仍需另证。

## 第十一次增量核对

远端 5,909 个分支头，新增两个 cursor 分支，主干仍为 c85ff8b8。逐对象取回本研究的九人锁定提交 68fbe0c0。相对主干新增 1,036 件，只在本目录，空白检查通过。另从远端独立解包 69e6eb5d 后的公开检查、依赖检查和两套整数区间复算均通过，后两份文件与档案逐字节一致。下列结论来自各分支保存的文档，没有把并行分支的试验计入本目录的训练次数。

- [完成控制的第一次可行点复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fb3fac11d788573a81a4dc669ab58d8f65df659c/research/ndu_completion_20261219/e96_robust_first_feasible_20261222/science_actual_v2/independent_review/REVIEW_ZH.md)保存了真实候选的结果。7103/k4、8207/k6、9301/k4 通过五项原条件与四项固定扰动条件，复核范围为 37 件、7,517,224 字节。审阅人对已有证据重新核算，没有发起新的模型调用。这更新了上次只有合成资格的状态。[Rust 构建 v4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fb3fac11d788573a81a4dc669ab58d8f65df659c/research/ndu_completion_20261219/generation_owner_real_rust_20261222/build_only_v4/actual_failure/README_ZH.md)在原归档缺失时终止，五个构建阶段和八项测试仍没有完成。
- [因果字符比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f5a705f177cb0280ede73a11d03720afb58830c6/tools/hcsn/hx_strip_20261224/RESTART_TEXT.md)给出的连续边界时移模型每字符 2.894 位，GRU 为 2.794 位且较快。[两路投影](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f5a705f177cb0280ede73a11d03720afb58830c6/tools/hcsn/hx_strip_20261224/RESTART_PAIR.md)在新种子上仍由验证集选择 GRU。完整价格反馈的贡献需要相同历史窗口、相同目标和相同参数起点的干预，不能把历史访问本身的效果归给价格。
- [七类 Cell 时间核计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ffbe0237d2654fcf6c385380c2630744acbe59c/research/seven_cell_robust_credit/TIME_PLAN.md)明确两次读取试验未通过初定确认条件。新一轮拟比较多个新来源的更新规则。与本文直接相关的是把获取信息的代价、执行时钟和延后的收益分开。不能将标签公开后才计算的事后读取价值当作可部署策略。


## 第十二次和第十三次增量核对

本轮盘点先为 5,910 个远端分支头，随后为 5,911 个，主干仍是 c85ff8b89a7111f5deb37e0c42434ab78dac2026。相对该主干，
本目录从 4c12fd08 的 1,086 项增加至 f3299bdd 的 1,115 项，再到
9dee56fb 的 1,123 项，三次差异空白检查均通过。分支头清点和两份主干快照的逐文件清点不等于逐行证明每个历史分支正确。

在 f3299bdd 的独立解包中发现，整数账本验证依赖由 hia_source.py 写出的两个文件。
早先的本地工作目录有它们，远端清单忽略了它们。用隔离目录重新生成并逐字节核对，
补入 [cost.json](cost.json) 和 [objective.json](objective.json)。重新取回
[9dee56fb](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9dee56fbbd8e306f885b9957e56069037ae7c6b5) 后，
在新的解包目录中从头检查公开计算、原生记录、全模型、主动退出和按需读取。
用固定版本的外部依赖重跑用例。两个整数区间复算文件均与存档逐字节相同。
此复算范围不包括重新取得带许可的原始录制，也没有重新编译每一个 HIA 构建物。

以下变化来自并行研究分支留下的记录。新结果只更新有对应证据的部分。

- [完成控制的 V34 状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/859c3c9b4a901b44839d93d26aa4b801f0ac7e6e/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_ZH.md)已将早先的真实构建失败推进至 v5 通过，选中的 Rust owner 测试 8 项通过，179 项未选。这里更正前次核对时的状态。该分支还取得 USPS 原始文件，未将下载本身视作验证。当前输出组合的解码与实际服务集成需要另行通过。
- [重启时窗的观测设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bb9c50f00e42f9c2a7a1bef8592a2f89c2048d23/tools/hcsn/hx_strip_20261224/RESTART_ROTATION.md)给出的最小奇异值均值约 .24398、.23540 和 .24091，说明同一条序列的可恢复性会随读法变化。[连续边界读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec367b3966485a2a7722616cbb62895f6dcf16b4/tools/hcsn/hx_strip_20261224/RESTART_COMPILE_PLAN.md)要求完整离散分布复现和连续输入检验。适合借鉴到组合表与连续控制的等价性检查。
- [Erlang 双阶段通道](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d364cdd1865b2e1f7c4804a4f1f73b102606193/tools/hcsn/erlang_flow_20261224/THEORY.md)给出了冻结系数下连续步的闭式解、收缩条件及反馈变化时的中点近似。连续物理时长的导数验证与分类所用离散递推是两项工作。将它接入输出组合时需要以实际付费时钟检验记忆与资源价格。
- [七类细胞因子比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d08ef29fad95c586fc9ab02669833d43759e0140/research/seven_cell_robust_credit/FACTORIAL.md)给出 17,088 项任务，净分 237,986 对按需父代 238,455。少读 443 次，少成功 57 次，读价需达到 912/443 才抵消该项差额。[后续证据量核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/28c701f5f9b6faf34d1f589ba30e3ee530263a7d/research/seven_cell_robust_credit/EVIDENCE.md)关注有限可改变观测是否足够改变实际采用。对输出组合，仍应以相同用户和记录上的净效用、独立评价和实际费用为准。


## 第十四次增量核对

12 月 25 日凌晨重新列出 5,912 个远端分支头，主干仍是 c85ff8b8。研究分支回读到 [82c148ec](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/82c148ec7868c0f997f972a9db37ce18ea0a156a)，相对该主干增加 1,255 项，差异空白检查通过。前一轮从 [8867fb3e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8867fb3e00c7500197f61cf3e9455fb21178f8d7) 独立解包的 1,198 项中，补齐 offer_data.py 与 offer_words.py 后的公开复算通过。研究进度采用以下各自固定位置，分支头变化不自动并入实验。

- [完成控制 V38](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5ec5fc007fe4c3b937460b7f5c50bb1c95bd9792/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_ZH.md) 记录两组 24 槽、每组 2,304 个实际字的曲率比较。三条射线的新步长上限在精确算术下至多四倍，向下落到网格后的比值可略大于四。上限放宽不等于实际交付改善。[配对误差桥准备](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5ec5fc007fe4c3b937460b7f5c50bb1c95bd9792/research/ndu_completion_20261219/e96_pixel_psd_majorizer_20261222/bridge_qualification_v1/materialization/ROOT_REVIEW.json) 已核对 157,720 字节源码，实际数值资格仍标为 false。我们的 [E64 全参数更新](TOWER_ZH.md) 另有真实交付复评，两处未使用同一门槛。
- [七类角色联测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/492551b206b1f20f4773c6ac447239be6a4c6988/research/seven_cell_robust_credit/SEVEN_LIVE.md) 在两个公开数值任务取得 84 项 Agentd 确认，购买 36 份输入，净分与父策略相同，低于全不读 4 分。固定动作下需要读价低于 8/9 才能超过全不读。[较早的两项 HIA 调用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed9af50c8ce1f00451b94f526974efa8565dcbe9/research/seven_cell_robust_credit/AGENTD_HIA.md) 执行选择与验证，授权仍由测试宿主持有。它们为本研究提供了现成宿主参考，未展示本分支四头训练在普通入口的自动采用。
- [Erlang 通道基准](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12ef25af15e40b53b44b277e61d799f670127b4a/tools/hcsn/erlang_flow_20261224/BENCHMARKS.md) 的跨说话人语音，写两层和读出 74.17%，追加反传 74.33%，Transformer 对照同为 74.33%。达到 75% 验证目标的成对时间比较只有 3/6 折。[有限发放群体](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31af5c359c3c2da46adbcfde94f5f2619c4abb1e/tools/hcsn/hx_strip_20261224/RENEWAL_AUDIO.md)在特定小群体下，逐特征方差校正后 71.78%，完整校正 71.82%，另一套反传模型 84.68%。读出校正和更大的表示能力必须分开比较。
- [定点 HIA 前向](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/112f915f670bee4b1bb50156531bdcd006b264ee/tools/hcsn/hx_strip_20261224/RENEWAL_HIA.md) 的 623,232 个配对决定有一次首选不同，当前标量版较慢。说明账本精确与内容预测精确应分别验收。[双边界编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/61837f87f577788bd51a484b7362584fe28174d8/tools/hcsn/paired_renewal_20261225/EDIT_RESULTS_ZH.md) 需要可见的完整轨迹和剩余列空间。[其跨演员对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/61837f87f577788bd51a484b7362584fe28174d8/tools/hcsn/paired_renewal_20261225/TRAJECTORY.md) 保留了直接按类别写入落后于原始时序核岭回归的结果。不能从可逆读出推得全部编码器和策略可由终值直接确定。
- [另一路 HIA 改写](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6a68f63c46134c40559648ef1bef86c5bb3c4c68) 更新 CI 对实际合并对象的绑定。本文只在独立分支验证构建、回执和价格，未修改该分支、主干默认路由或产品发布权限。

## 第十五次增量核对

纽约时间 12 月 25 日补核，主干仍为 c85ff8b89a7111f5deb37e0c42434ab78dac2026。远端列出 5,916 个分支头。到 [454b66b5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/454b66b56e49175f5f31bf2b27d765f80df1b316)，相对此主干的 1,349 个文件均限于本实验目录，git diff --check 通过。早一版 [f623547c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f623547c789e8a03455ad543f082a20bf1666126) 共 1,328 项，完整解包并离线核对了公开结果和小例，重新生成的 signal-exact.json 与 signal-quadratic.json 均与该提交逐字节一致。重新解包时曾发现水平偏好和后来的连续混合共用 level_eval.py 文件名，已按[原摘要恢复](historical_bilateral/level_eval.py)并分别校验。原结果文件没有更换。离线检查不包含上游私有权重、录制、云作业、完整二进制构建或真实产品部署。

- [完成控制 102](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/324caec50a72096d981f135f1a25ca94c9b3ed8b/research/ndu_completion_20261219/continuation_102/ROOT_RECOVERY_ACTIVE_102.json)列明 12 个实际射线接口和 5 个实际执行结束检查通过，worker V2 与训练模式仍是源码阶段。三个事后外部 CE 增量均为负。不能把接口有效推成收益已经得到确认。
- [配对首达的记忆分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/462148a7f86e82528c454a55c29c5e8b90ee5888/tools/hcsn/paired_renewal_20261225/MEMORY_ZH.md)在三个指定分支上比较了隐式导数和完整时间反传，最大差低于 2.10×10⁻¹²。第四组目标速率 .2 和 .8 在其共用驱动约束下不可达。强制端点拟合之前应验证动力学允许的可达集合。这个例子没有证明全模态语义目标可逆。
- [七类细胞的共享读取方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/DISTANCE_PLAN_ZH.md)在已知结果的 25 个任务上分开考察 L1、平方 L2 与联合读取。与本次的双预测执行类似，能重用哪部分计算要由真实物理读取和交付一致性决定。已见任务的成本比较不能替代未见人群的效用检验。
- 同次读取的 hx-encoder 仍在第十四次列出的 112f915f。其他分支的更新没有写入本实验的模型、评估人群或 HIA 版本。未在同一安装上验证从普通 agentd 入口接受真实四模态请求到更新、独立评价、发布和冷恢复的全程。

## 第十六次增量核对

12 月 25 日 08:48 UTC 再列出 5,917 个远端分支头。主干仍为 c85ff8b89a7111f5deb37e0c42434ab78dac2026。回读本研究的 [8ed1e6b4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8ed1e6b4d6320ca58f268e8a25a6bb293c2d20d9)，相对主干有 1,470 个变更文件，git diff --check 无报告。这个数目描述分支可达树的差异。列出所有分支头不表示已逐行审阅全部分支。公开重放已扩展到 [ORIGIN](ORIGIN_ZH.md)，在临时独立目录通过。首次复算临时目录太浅，历史检查器要求第四级父目录，入口改为重现仓库层级。没有删除历史检查。

- [完成控制 103](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbd409b17bd0ae4f924c9b0de57190b8da3f815f/research/ndu_completion_20261219/continuation_103/ROOT_RECOVERY_INDEX_103.json)报告同域 F64 的两个 600 步固定优化器结果。根值从 0.342642 到 0.388255 和 0.390154。该记录的适用范围有限，另记载了 worker V2 进入用例前的权限失败，后来的定向检查需单独核实。不能将其用于填补本分支的跨语料净效用或普通用户路径。
- [多次写入和终点监督](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8580cefb8acb152908b135e833549afb3eb91bc0/tools/hcsn/paired_renewal_20261225/active/LATENT_ZH.md)把事件条件均值、概率输入的真实神经元和已知隐变量时的神经元区分开。[稳健写入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8580cefb8acb152908b135e833549afb3eb91bc0/tools/hcsn/paired_renewal_20261225/active/ROBUST_ZH.md)在给定噪声和增益约束下得到 5 或 6 帧的最短保证时间。本分支的读出时点仍在不同的四期信息树，直接把后验均值输入非线性神经元无法沿用这些保证。
- [七类职责的实际宿主入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d60bd333cf990ed88b9ddbc49ddf8d1c2600d4/research/seven_cell_robust_credit/AGENTD.md)使用显式配置的所有者和证据适配器。[购买回执测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d60bd333cf990ed88b9ddbc49ddf8d1c2600d4/codex-rs/hepta-agentd/tests/support/learning_orders.rs)按四个子进程共处理 84 个二值购买动作。收到确认后才允许交出额外数值。测试使用本地模拟响应、受控证据和独立于线上服务的存储。
- 为准确复核，单独固定 67d60bd333cf990ed88b9ddbc49ddf8d1c2600d4 的 codex-rs 目录树 5d0eb61f2a37862444abac5d958e1bda7d95ca2b。相对主干，20 项在 hepta-agentd，91 项在 hepta-neuron。主干没有该版 learning_runtime.rs 或 learning_fit.rs。隔离副本按 Git 对象和模式验证了全部 10,511 项，首次缺失 14 项从同一提交补齐。Cargo.lock 相同这一项无法说明源码相同。没有替换主干、他人目录、安装版本或默认请求的路由。
