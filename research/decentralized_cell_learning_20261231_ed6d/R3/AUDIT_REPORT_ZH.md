# Hepta 去中心化在线学习与 Neural Circuit：双仓审计

日期：2026-12-31。对象：`TrillionniumFoundation/hepta-private-ci` 与 `TrillionniumFoundation/Trillionnium-Chain`。本报告区分固定源码、上游保存的执行记录、本轮实际运行以及尚未闭合的系统能力。

## 1. 研究判断

这个方向具备可实现的技术路线：在用户使用原 Agent/MCP 时接入获准可见轨迹，把具有明确特征、状态和目标语义的经验转为 Cell 的局部更新，通过受预算约束的图组合，再以独立任务净收益和实际消费决定采用与结算。Hepta 已有真实读出、约束编辑、路由、状态及参数 owner，适合向这条路线推进。

现有证据尚不能支持“用户越多，系统必然自动长成综合所有模型长处的 foundation model”。用户数只增加潜在经验和计算，能否成为能力还取决于信息覆盖、来源质量、独立有效样本、表示一致性、编辑容量、路由、信用分配和成本。某个 Cell 的回归误差下降，也不等于完整任务收益上升。

权重编辑能够在若干结构上取代 BP：固定特征的二次读出、已知约束的最小范数写入、已知程序的权重编译，以及解析模型中可识别参数的局部逆解。全面取代表示学习、长期控制和开放任务训练，目前缺少理论和实证支持。系统应容纳这些局部优势，并用统一的实际任务指标检验它们。

## 2. 审计截面与证据范围

| 对象 | 固定身份 | 本报告的用法 |
| --- | --- | --- |
| Hepta 初始 main | `a38fbc612f75d3eee608ac9e146e5cc0f2682879` | 初始代码读取与关键模块基线 |
| Hepta 后续 main | `99f098c1dc661a91fa2d2233437c6b522b60d833` | 完整目录清单及 authored stopping 发布/冷进程审查 |
| Hepta 集成固定 main | `7600a0becdf68f7afebb9ccc8baf6b96f397ffc5` | 此后经 9d590dfb、dce46adb 定点刷新，最终用于两成果集合的精确合并 |
| Hepta 研究续接 | `3ccee476b520bb2d46d597c9cbf4f33cf48881e5` | 继承真实 codec、ordinary MCP、算子与 CI 的最新保存证据 |
| ordinary MCP 分支 | `b3b23882307b27cf3c343dc3ac80190b40ab0c89` | 本轮 callback-history 补丁的明确基线 |
| Chain main | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 公共基础主线，不能混入候选分支进度 |
| Chain 集成旧截面 | `f47dd87a23cb8ab9793c5afcb94f21e2d468a70f` | CI 回归、V3 usefulness 和旧符号门对照 |
| Chain 并发新截面 | `720d318ed183b0fd8cc5da7d19731a9f8021a954` | 已发布 V30；本轮修改保持其全部成果并接续 V31 |

源码路径、blob 和运行时 profile 见 `SOURCE_AUDIT_INDEX.json` 与 `INSTALLED_HIA_PROFILE.json`。本轮从隔离的 Git 对象库完整递归读取 main=99f098c1，共 41,396 个 blob，其中 codex-rs 10,572、research 24,319、tools 4,123；完整清单 gzip 1,389,144 字节，摘要见 `HEPTA_INVENTORY_RECEIPT.json`。这是全树结构覆盖，不能表述为每个文件都经过逐行语义复核。GitHub compare 返回文件列表有 300 条上限，本轮未将这个截断列表当作全量差异。

主要语义复核覆盖：真实 Cell 推理和编辑、路由与分化接线、MCP observer 与输入历史、持久 owner 与参数发布、学习效果评估、独立消费、链上确认、源码连续性以及相关实验原始声明。上游记录的 pass 数只记为上游结果，本轮新执行另列，不重复相加。

Chain 两个完整 Git 树也已递归读取：main=660e56dd 有 41,872 个 blob，冻结 V30=720d318e 有 42,728 个。两份原始 NUL 分隔 listing 的 SHA256 分别为 `1c471c6c6eb41885d38dade45860b50eda53f449466e89d0cf3b8762cbd88640` 与 `39bb994864473b11d13d32151f4ec773e82809e53ab901da02bc3b82f7b79a20`。它们包括大量保存证据，文件数量不等于独立能力或测试数量。

## 3. Hepta 已有的实际能力

### 3.1 参数编辑和执行并非同一个数值对象

`codex-rs/hepta-neuron/src/weight_edit.rs` 已实现冻结仿射头的行约束求解，使用两遍正交化、秩和残差检查、信任半径以及绑定验证。它的上限是 256 维输入、16 维输出、512 行约束。这里已有实质编辑算法，不能写成“尚无权重编辑器”。

`cell_head.rs` 的实际推理参数是 Q24，使用 i128 累加、向零截断，输入上限 4096，动作上限 16，另有 value 和 uncertainty 输出。它与 binary64 候选编辑器存在独立的数值及 schema 边界。浮点约束通过，不能自动推断最终参数字、decoder margin、弃权和任务收益也通过。

上述两个文件在后续 main=99f098c1 的 blob 与初始读取相同。[编辑器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/codex-rs/hepta-neuron/src/weight_edit.rs)；[实际头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/codex-rs/hepta-neuron/src/cell_head.rs)。

### 3.2 Circuit 已有原生路由，但分化入口仍需接通

`hepta-intelligence/src/cell_circuit_route.rs` 已有共享 Encoder 下的 Q24 router→child 执行，检查 feature、generation 和 encoder 兼容性、最小 margin、弃权以及不可变决策绑定。它是有运行语义的局部组合。[固定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)。

`hepta-agentd/src/cell_split_owner.rs` 在同一新截面仍明确没有在 Agentd startup 安装 port。局部 owner 和测试存在，不能据此宣布普通 Agent 进程已经自动分化并采用新 Cell。[固定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/codex-rs/hepta-agentd/src/cell_split_owner.rs)。

### 3.3 最新参数发布与冷进程消费已有重要进展

main 新增 authored stopping publication：外部原始 Generator Decision、同一学习 owner 的已见证 ACK、实际 baseline/candidate payload 和原 artifact owner 组合，支持普通 CLI 发布、独立进程查询持久候选、历史 ACK 查询和正常 Fleet 代际转换。冻结候选为 1,226 字节，baseline 为 1,230 字节，两者针对同一固定观察 law 和完整 episode 目标。

上游 `QUALIFICATION.json` 记录 87 passed、820 skipped，使用真实 Rust CPU 解码和进程，但测试 authority 明确为 synthetic；21 个候选源文件在 tests/fix/fmt 后未改变。此前缺 abstain、Fleet generation 等失败一并保留。该记录支持实际持久发布与只读消费；独立生产评估、Selector、最终使用许可和真实任务成功仍未建立。[实现说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/research/hcsn_authored_stopping_publication_20261231/README.md)；[资格记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/research/hcsn_authored_stopping_publication_20261231/QUALIFICATION.json)。

### 3.4 真实 codec 的新结果需要准确继承

研究分支的最新记录已经使用 166 个冻结参数、每臂 5,249 个已暴露样本，进行三档 feature-message codec 比较。完整流原为 579,083 字节，三档分别为 348,494、309,144、307,283 字节，已计 header、context、padding 与 fallback；记录中决策变化为 0。它包含 47,241 次头部求值，但 body forward、训练、参数写入、native/HIA 和真实网络调用均为 0。

因此可认可“这些保存输入下减少完整消息字节且保持动作”的结果；不能写成实际网络已加速、独立新样本泛化已提高或 foundation model 已获得新能力。此前通信预算控制的 network_messages=0 仍为真，但“完全没有 actual checkpoint codec”已经过时。[最新状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ccee476b520bb2d46d597c9cbf4f33cf48881e5/research/decentralized_cell_learning_20261231_ed6d/R2/CURRENT_STATUS.json)。

### 3.5 本轮 ordinary MCP callback-history 修复

在原 b3 ordinary MCP owner 上新增可选包装器，继续使用同一个 request future、receiver 和 dispatch，保持原 V1 payload 与 digest。新 sidecar 冻结每个 call 的首次 start、首次 completion，以及 start 前观察到的完成集合；重放不会重写前缀，64-call 和共同字节预算受检查。

独立复核发现原事件对象没有不可变 transport ordinal，因此最终协议明确使用 observer invocation order，并将 transportDeliveryOrder、modelInput 和 decisionCohort 三项 binding 标为 unknown。新 typed accessor 的 InspectCallbacks 可以读取诊断前缀，TrainCausalPolicy 在缺少真实模型输入绑定时返回拒绝。原始 trace 和旧 API 仍存在，因此不能把这个局部入口称为全系统训练防火墙。

另修复 byte-equivalence 回归中的测试构造：两个样本必须使用同一个已冻结 intent，不能在 freeze 后仅替换 intent 而留下另一毫秒 deadline 对应的 pairing digest。最终修订在 ROG 的原 adapter lib 中实际通过 64/64、0 skipped，包含原 WebSocket peer 的单 dispatch 与重排/重放/边界控制；测试期间六个源文件 hash 未改变。不是对真实外部教师、真实用户任务或在线参数采用的资格。最终 fix/fmt 身份与发布见末节。

### 3.6 共享统计、CLI 入口及最新合入条件

研究 PR 已修复 head_learning_contract.rs 的 per-action target_energy_q48 保存与合并，使二次目标常数项随充分统计保留。本轮重算两个源文件的身份，均与其保存的 current-base 资格 before/after 相同；该记录为 neuron 400/400、0 skipped，适用于当时基线及 overlay，不能自动用于当前 main 的组合树。

在后续直接源码复查中，native_cli_shared_learning.rs 已构造 durable learning owner 并调用 run_intelligence_with_durable_learning；native_cli_stopping.rs 已绑定 baseline/candidate 并调用 compare_registered_stopping_v1。已有真实入口需要准确继承。尚未闭合的是 ordinary model-input/cohort、生产分化 port、目标主机 activation/release 和最终训练采用闭环。

9d590dfb 到 dce46adb 的定点检查仍见 split owner 未安装、encoded-request observer 默认 None。最终集成冻结 main=7600a0b；没有把 PR 的旧 base.sha 当作实时主线。完整目录计数仍对应上表 99f098c1 的完整清单，后续刷新不冒称第二次全树逐行语义审阅。

## 4. Chain 的实际进展与本轮发现

### 4.1 main、候选分支和业务环节

公共 main 仍为基础主线；活跃集成在 [PR #1120](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120) 的候选分支。M00–M17 的导航声明具备 native component，但 native product integration 与 independent acceptance 尚未成立。

审计时该 PR 有 28 个运行观察：16 success、11 failure、1 queued。多个 Cell 业务读回和结构组合门通过，但部分门失败或被取消。被取消且没有步骤的 mac job 不能归因为具体源码回归；成功完成编译也不能替代业务确认。

### 4.2 实际压力下确认目标失败

原 16 workers、4 秒 deadline 的保存诊断中，baseline 取得一个独立确认，约为 1.890440 / 2.702425 秒；两条压力 lane 均没有在原窗口内确认。新独立读回已定位到客户端 History 页的本地重放：两边各有 7 次及时 ACK，已记录的 History RPC 也均返回；enabled 成功重放 2 页，第 3 页在 traffic epoch 后 4.086690690 秒返回 deadline；disabled 成功重放 4 页，第 5 页在 4.000590106 秒返回 deadline。最后的 verifier.confirmation(...) 均没有执行。

旧派生诊断误读 independent_page_replay 得到空对象；原 ZIP 的真实字段 independent_history_page_replay 已有完整页、成本和 checkpoint 观察。新增严格只读提取器在两份原 ZIP 上实际运行；缺少必填字段直接拒绝。冻结 V31 的旧派生文件保留原身份，新诊断明确更正漏读。

原 parent 实读 CPUQuotaPerSecUSec=250ms，即平均 0.25 个 CPU。第一压力页 reserve 记录 112 / 156 次预算拒绝和约 398.8 / 399.4 ms 的区间；同一 parent 的 work 观察记录 4/4、5/5 个周期发生 throttling。这些是具体等待与限流证据，不是逐请求或线程的完整成本，也不能把嵌套 wall/CPU 区间相加。

enabled 第三页在 packet commit 后跨过 page cleanup 的 deadline，向外仍应拒绝；部分持久化不等于独立确认。现有 process 采样未精确覆盖 traffic epoch 到 4 秒终点。逐 TID/请求归因、完整成本以及原条件下真实按时确认仍待实测。本轮没有修改 deadline、资源 owner 或 verifier，也没有新的压力运行。完整来源、时间线和读取验证见 confirmation/CONFIRMATION_DIAGNOSIS_ZH.md。

进一步的只读分析在离线前实际完成 22 页、87 个选择性 phase interval 和 11 项控制测试；其中一段 kernel after-sample 结束到 native phase 结束的尾部为 95.098574 ms。它仅为尚未归因的尾部时间。执行环境恢复后，原 TID 包和 VALIDATION.json 已取回；原记录保留 11 项测试、0 skipped、源码 before/after 一致及两份原 ZIP 的读取范围。该工作仍只是只读统计增强，Rust TID probe 和新的压力确认资格尚未建立。
### 4.3 来源连续性 reader 的机械回归

旧 CI reader 从 v2 直接进入“最新” continuation，但该 verifier 仍按前一层定义解释来源；最新源码实际要求 v2→12 月 26 日→12 月 31 日的连续读取。基线 proof-profile 42 项出现 3 failure、26 error。

候选修复保留原 pins 与拒绝条件，增加准确的 prior continuation 读取和前后验证；补缺失与篡改 prior 的负控，并将 workflow 的 current descriptor pin 改为实际 derivation。修正后本轮局部 44 项通过，上游 withdrawal 16 项通过，descriptor CLI exit 0。修复只处理来源身份与 reader 行为；原 HOLD 和各项资格 false 保持。

审计期间并发 V30 已发布，本轮据此准备严格 V31 后继候选。Mac 已观察到 14 项均值、44 项绑定、16 项撤销及 44 项 V31 测试通过；全套历史边界检查终态未知。随后 H 隧道断连，尚未创建 source/metadata commit，也没有向 Chain 推送。最终 32 文件及恢复材料已在离线前冻结，准备完成不能计作发布通过。

### 4.4 useful-work 均值评估已有 V3

当前 V3 使用可预测投注的条件均值 e-process、SQLite 状态和候选错误预算 α/[j(j+1)]，来源/类别通过交集规则处理。不能把旧 exact-sign 探索门的不足描述成整个最新系统没有有效均值门。

本轮精确对照构造 D=0.001（概率 0.9）、D=−1（概率 0.1），真实均值为 −0.0991。20 次全部小赢的概率是 0.9²⁰≈12.1577%；旧符号门可以通过这些小赢，但不能证明总体均值为正。实际 V3 在对应序列上没有通过。本轮另加固定窗口均值下界计算器及 14 项测试，用于显式观察计划和成本审计；它没有独立账本、奖励或结算权限。

## 5. 本轮数学与实验推进

### 5.1 固定共同特征上的无 BP 分布式学习

固定特征 φ、共同初始 W₀、正定先验 Λ 和非负权重的去重样本，令 Sᵤ=Σωφφᵀ、Tᵤ=Σωyφᵀ。二次目标的唯一解为

\[
W^\star=(W_0\Lambda+\sum_uT_u)(\Lambda+\sum_uS_u)^{-1}.
\]

正定法方程给出唯一全局最优解；节点统计相加与集中数据再求解在实数算术下相同。实现解线性系统，不显式求逆。共同坐标、先验只加一次、sample-weight convention、去重增量和 feature/Clock/Reset 版本是结论的组成部分。若要重算目标值并比较候选，除了 S 和 T，还必须保留并合并 U=Σω‖y‖²；它不改变固定问题的最优 W，却影响真实损失值，这与本轮继承的 target_energy_q48 修复直接对应。

本轮在 10 个固定 seed 上运行合成检查：8 维特征、3 输出、4 节点、每节点 48 条样本。它用于代数与反例验证，未使用生产 Hepta Checkpoint。

| 实际检查 | 结果 |
| --- | ---: |
| 统计合并相对集中 ridge 的最大 Frobenius 误差 | 4.5908×10⁻¹⁵ |
| 不同正交坐标对齐后合并的最大误差 | 7.7338×10⁻¹⁵ |
| 逐样本 RLS 相对集中 ridge 的最大误差 | 5.7541×10⁻¹⁵ |
| 集中 ridge 测试 MSE 均值 | 0.0032849 |
| 直接平均各节点权重的测试 MSE 均值 | 2.8146214 |
| 未对齐就合并统计的测试 MSE 均值 | 28.2497698 |

这是特定非 IID 实例中平均权重和未对齐合并失败的反例，不代表所有联邦算法的排名或实际硬件速度优势。

### 5.2 表示缺失与编辑容量

本实验对同一 x 的两个相反目标 y=wx 与 y=−wx 等权配对，并使用零中心 ridge 先验；模型看不到来源时，实数算术下共同线性最优读出为零。实验中 pooled MSE 为 6.28508；额外提供来源符号并分路后为 0.00086756。两臂信息不同，这说明补足上下文的必要性，不能作为优化器的公平胜负比较。

保护键 A、编辑键 K、残差 R 下，令 Q 为 ker(Aᵀ) 的正交基、X=QᵀK。精确保留旧输出又完成新编辑，存在解当且仅当 R=RX†X；最小范数解为 Δ=RX†Qᵀ。12 维输入、6 个随机编辑方向的实验在保护秩 0/3/6 时成功，9/12 时不可行。后者需要分化、重新表示或软折中。

### 5.3 有效样本不能按记录条数计

精确枚举 20 个独立、零均值 ±1 episode，每条复制 100 次。使用真正 n=20 的 Hoeffding 门，虚假通过概率约 0.5909%；把 2,000 条拷贝错当独立样本，则变为 41.1901%，名义水平同为 5%。增加唯一 ID 不增加信息，跨用户重复、同源改写和任务内部步骤需要共同谱系。

逐 seed 结果、断言和复现脚本见 `wsp_federated_stat_experiment.py/json`；推导见 `wsp_research_notes.md`。

## 6. 最新文献对取代 BP 的实际支持

2026 年 12 月 30 日的预印本 [A Systematic Study into Weight-Space Programming](https://arxiv.org/html/2612.48142v1) 在 CIFAR-10 分类、WikiText-103 主指标上仍以 BP 为优；但两个写入模型在五项 passage 检索任务上优于匹配验证困惑度的 BP checkpoint。这支持能力结构可能互补，既不能概括为全面优势，也不能概括为所有任务都落后。

12 月 29 日 [MapWSP](https://arxiv.org/abs/2612.45923) 报告困惑度改善未转化为广泛推理收益；同日 [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094) 支持已知程序到权重的确定性编译，也研究了通过固定 planner 反传训练视觉模块的混合方法。

ROME 官方目标向量求解代码含 Adam 和 `loss.backward()`；CrispEdit 使用梯度与曲率；RLSEdit 的递推闭式写入也不证明目标生成全过程无梯度。比较应分别计量数据、前向、反向、编辑器 token/调用、构建先验、验证、通信、任务收益及保留能力。完整一手来源与出版状态见研究说明。

### 6.1 对 Hepta 的具体训练分工

| 对象 | 可采用的直接方法及成立条件 | 仍需取得的证据 |
| --- | --- | --- |
| 固定 Encoder 的动作、价值或不确定性读出 | 共同坐标下的 ridge、RLS、约束最小范数编辑 | 实际 Q24 参数、decoder margin、弃权和独立任务效果 |
| 已知 HCSN/First-Passage/Reset 结构 | 在参数可识别、观测充分时估计参数或编译解析算子 | 原观测下的可识别性、估计误差和切换后的稳定性 |
| Belief 和状态表示 | 已知状态空间模型可解析滤波；固定特征可递推估计 | 隐藏上下文、表示缺失与模型失配需要新增信息或表示学习 |
| Continuation Q | 冻结目标与特征时求解局部回归 | 策略变化、目标漂移和离策略误差不能由一次局部最优解决 |
| NDU 与 Circuit 结构 | 按完整任务净效用选择候选编辑、路由和分化 | 独立整段 episode、长程信用分配以及通信、恢复、编辑成本 |

这些是选型条件，不是新的生产能力声明。稠密统计矩阵随特征维数平方增长，通用直接求解的成本随维数立方增长；需要以实际维度、秩、批量复用和端到端预算选择分块或低秩方法。只有在相同输入信息、数据、预算和验证条件下，才可把观测差异归到训练方法本身。

## 7. Circuit 与 HIA 的实施对象

采用共享 Cell 合同：输入表示、状态、Clock/Reset、输出、参数代、作用范围和资源预算一起绑定。推理传稀疏阶段结果，学习传带谱系的统计增量或候选，独立验证决定采用，链负责唯一工作和实际消费的结算。高频数值环放同机或近邻，跨运营商边界控制载荷和调用次数。

单任务最多激活 k 个 Cell，每 Cell 最多 r 条外发边，每边最多 c 次调用时，逻辑有向调用次数上界为 krc；物理请求/响应、重试、控制帧、分片和字节分别计量，不能将该式当成物理消息或字节上界。d=4096 的完整 binary64 Gram 矩阵为 128 MiB，而 18×4096 权重仅约 0.5625 MiB，统计交换应结合秩、批量和复用率选择，不能默认比发送权重便宜。

精确仿射 Cell、固定路由和有限无环连接，在离散 decoder 之前仍只构成仿射函数。输入相关 gating、非线性 HCSN 状态/First-Passage/Reset、可学习表示和结构变化才会扩大函数类。这一命题不把已有非线性 HCSN 算子当作仿射对象。新增边和组织必须做同预算删边、替换、固定图与集中模型对照，共激活只能提供候选。

HIA 可负责 ABI、状态和参数布局、确定数值内核、codec、预算与 patch/verify/rollback。当前安装 profile 实读为 Linux x86_64/SysV，直接对象代码后端，整数/布尔/buffer/call 操作；声明 self_hosted=false、universal_backend_refinement_proved=false，并使用部分 libc 导入和 GNU ld。这个范围只描述本次安装，不推断其他 HIA 分支不存在更广功能。完整 profile 见 `INSTALLED_HIA_PROFILE.json`，系统设计见 `CIRCUIT_SYSTEM_DESIGN_ZH.md`。

仓库的数值研究范围更广：固定 99f098c1 的 tools/hcsn/leased_stem_20261230/hia_kernel.py 已有 hepta.hcsn.triangular-affine-software-binary64.v1，通过 u64 IEEE 位模式实现 nearest-ties-even、包括 subnormal 的原生软件加乘，不依赖 FMA/Q24。数组组织、系数构造、encoder、投影和 readout 仍在该 kernel 外；whole_model_hia_native 与 backend_refinement_proved 均为 false。另有有界 Q24 与 renewal-belief 解析参数构造路径。它们支持继续做数值内核与执行工程，尚不构成整模型原生化或 GPU/NPU 优势的实证。

## 8. 仍需闭合的系统级条件

| 优先级 | 对象 | 明确验收条件 |
| --- | --- | --- |
| P0 | 实际模型输入与 decision cohort | 真实 owner 绑定消费前缀；并发工具、乱序、重放与缺失负控 |
| P0 | 从轨迹到编辑再到采用 | 原目标、实际参数代、原 owner publication/adoption 与后续任务消费走通 |
| P0 | 全成本独立收益 | 固定候选、独立 cluster/来源、完整成本、持久风险预算和未泄漏任务 |
| P0 | Chain 压力确认 | 原 16-worker/4 秒目标下取得独立业务终态，不以 submission ACK 替代 |
| P1 | 分化及表示版本 | 实际 split owner 安装；新 Cell、新路由和统计谱系共同更新 |
| P1 | Circuit 同预算收益 | 无连接、固定图、学习图、集中模型对照，计入通信与恢复 |
| P1 | 多运营商消费 | 保管、发现、加载、授权、撤销、执行与唯一工作结算 |
| P1 | 脱离教师后的泛化 | 教师关闭，时间外与组合新任务，分别测知识、推理、感知和控制 |

这些对象不能由测试数量、Cell 数量、提交数量或观察轨迹条数代替。获准轨迹上的模仿训练可积累能力，但未出现的任务条件可能仍不可识别；需要主动取得新状态反馈，而非无限重放同一轨迹。

## 9. 本轮发布、验证与待接续点

### 9.1 已发布的研究与源码

| 提交 | 成果 | 核验范围 |
| --- | --- | --- |
| 8492e6f → 8e11b24 | 架构、推导、一手文献、合成实验、安装 profile 与完整目录摘要 | 10 个文件 blob 读回一致 |
| e572fee → e939fd2 | callback-history 实现与真实 socket 回归 | 六个最终文件内容及 Git blob 逐项相等 |
| 9a1ed56 → 4270d34 | 原生测试证据、源身份及完整旧 CI 确认诊断 | 14 份文本逐字读回，2 个二进制 blob 核对 |
| 1c78495 | 原请求/TID 阶段归因设计、分析器、11项既有测试日志和原 gzip | 10 个原件远端读回完全一致，738 行新增，0 删除 |
| 9675bad | 精确组合、CI局部执行摘要、最终状态与Chain交接索引 | 只保存已观察证据，完整系统和生产资格未提升 |

研究在 [PR #8911](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8911)，ordinary 代码在 [PR #8913](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8913)。ordinary 栈为 8909 → 8912 → 8913；子 PR 的 mergeable 只针对其 owner 分支。主线整合采用下一节的独立组合候选。

### 9.2 原生验证

最后行为源码使用 Rust 1.96.0，执行 just test -p codex-hepta-codex-adapter --lib --locked --offline --test-threads 1 --retries 0，64 passed、0 skipped；命令 20.178 秒，测试 6.872 秒。复用本会话第一次冷编译缓存，六文件测试前后完全相同。

之后 scoped just fix、just fmt、git diff --check 均 exit 0。按 AGENTS 不在 fix/fmt 后重复测试。另一代理完整审阅 tested/final 身份及 TOOLING_ONLY.patch，仅见格式、import/export 排列和等价语法。最终两提交组成同一实现后才更新分支，中间提交不单独取得行为资格。

合成实验实际 exit 0，源码、环境与结果身份见 WSP_EXECUTION.json。真实 Checkpoint 的端到端收益与公平 BP 基线仍待补齐。原确认提取器只读旧 ZIP，没有新的压力实验。远端 CI 在最后检查时仍 queued，未记为通过。

### 9.3 精确组合候选与独立 CI 修改

完整合并输入为 main=7600a0becdf68f7afebb9ccc8baf6b96f397ffc5、ordinary=e939fd249d8ecef67492aa97ed8513358523fc69、research=4270d34c9bfbd78cea392f57a575738c4dd715a5。研究 901 路径与 ordinary 29 路径合计 930；922 新增、8 修改，没有删除、改名或 mode 变化。

另一代理从完整 Git tree 重算差异，核对 273 个输入对象、250 个重建目录与 git mktree，并检查七个错误控制。唯一共同修改的 worker-host BUILD 三方合并无冲突，保留两侧 fixture。main 的其余 54 个顶层项和原 workflow 保持；两组共享的新研究目录按叶路径合并，ordinary 的 12 份证据没有被覆盖。

纯组合 tree 已在 GitHub 实际创建并由根端读回，精确为 1cbf52840641183b97859c302e5bad87dae20917；三父 commit 为 b26f517c5ebaf60815b837842cc93bf2157151d2，第一父是冻结 main。该结果支持普通候选分支与 draft PR，尚不是组合运行、main 合入、生产训练或部署资格。

独立 CI 修改为四文件 +37/-1：仅在 .codespellrc 追加 *.pdf 扩展名 glob，并在六个 Windows job 的 checkout 前配置 core.longpaths=true。不是按内容检测二进制，也没有新增一般 Python/Markdown/JSON 的排除。六处删除新增 step 后 YAML 与原件相同；fixture 的 Codespell 2.4.3 返回码为原配置65、候选0，文本错误负例仍65。Windows 原生 checkout 和完整仓库 Codespell 未重新运行。

四个原件与候选已通过独立完整 diff 审查，gate、permissions、timeout、矩阵、sandbox、assertions、测试命令和 action pin 保持。现有历史 Codespell 共425条诊断中，PDF类别只占五条，不能将此补丁称为全仓拼写检查已通过。精确源身份和执行摘要见 integration/CI_LOCAL_EXECUTION_SUMMARY.json，静态复核见 integration/CI_INDEPENDENT_REVIEW.json。

V8 另有已定位的配置冲突：实际 linked_v8_has_sandbox()==true，而 crate 的 cfg!(feature="sandbox")==false；当前 CI 选择 ptrcomp_sandbox_release，但 package command builder 未传对应 feature。没有关闭 sandbox 或削弱原断言。artifact profile 与各命令/canary 的显式对应及其原生验证仍待完成。cargo-deny 失败日志未成功读取，原因保留未知。

### 9.4 Chain 与执行环境的真实阻塞

Chain 的最后读回远端仍为 720d318ed183b0fd8cc5da7d19731a9f8021a954。原边界套件作业 mac / 1a2ce18f20a-13a23-5e95 已读 stdout 到2148，终态未知。只读观察请求也存在未返回 job ID 的状态；不以新 key 重放，不把语义重述当相同序列化请求。

最终32文件源包 SHA256 为 5a5932db0e9d2aaab1584e9cb08aec4ad6ea8b6675b1f050e16973a58b42ed5a，172112字节；完整49文件交接包为 d001250919d48e86569ba69b8473d3dc7aec0660921917892b44d094d445d345，244815字节。它们在本地执行器离线前生成并逐文件核验；旧源ZIP的一个V31测试早于两处模板修复，应使用新包。

H 明确返回 tunnel_client_not_connected；随后执行环境由 reconnecting 转 offline，exec-server 握手失败。Chain AGENTS 要求本地 preflight 与 ProfHepta 的本地 GitHub 发布通道，故没有绕过它向 Chain 推送。首次向已保存文件上传交接包的尝试因执行器502失败。随后本地执行环境恢复，原244815字节包重新核验一致，已成功保存为 chain_v31_unpublished_handoff.zip，Library身份与版本扩展属性也已写入并读回；HeptaRuntime H仍返回客户端超过300秒未出现。

需要恢复原 HeptaRuntime 隧道和执行环境后，先取原 job 终态/日志及当前远端身份，再完成 source checkpoint C、C上的真实执行、metadata child M、完整适用门及正常非强制push。此时尚未做这些提交，也未宣称所有系统 blocker 或20小时持续运行目标已经完成。GitHub在线通道已经完成本轮Hepta候选及报告的发布。本地执行器曾恢复并完成原件读取与Chain交接包的Library保存，但在最后交付阶段再次出现exec-server 502；最终文件打包还取决于该通道恢复。HeptaRuntime H隧道仍未恢复，原Chain作业终态未知。
### 9.5 组合候选的实际发布读回

新 [PR #8917](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8917) 已创建为 draft，分支 integration/hepta-decentral-cells-20261231-a705，head=c92ddbb5e453d40f106c5c849eaf0cbaf9318a95。纯组合 b26f517 之后的独立 CI/审计提交为 c92ddbb，共9文件、502新增/2删除，其中四个CI配置本身为37新增/1删除。

17:45 EST 原始API读回 mergeable=true、rebaseable=true、mergeable_state=behind，base=8774b736d7b4a78eee98dd594f6e3f24c14e17d9。GitHub测试合并对象6749c5fa0130e391915de52d55ab070d9b03525a的两父精确为该base与c92 head。main从7600前进24提交、86路径；与候选完整938路径的精确交集和前缀冲突均为0。这里的behind不等于内容冲突。

新blocking-ci运行53050429241以pull_request事件、c92 head正常创建；architecture与v8-canary也已触发。17:55:30–17:56:01 EST 的后续只读核验中，11项checks和4个workflow runs全部queued，0项成功；原始PR API在这次返回mergeable=null、mergeable_state=unknown，head/base均未变化。上一轮true/behind只保留为其时刻的历史观察，不能覆盖最新unknown，也不把unknown解释成内容冲突。它们既不是通过，也不是实际main合并。不会把创建PR时尚未计算完成的normalized mergeable=false继续当作冲突证据。
