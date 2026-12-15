# Hepta 多模态动态输出组合：仓库审计

审计日期：2026-12-14（America/New_York）。

基线：`TrillionniumFoundation/hepta-private-ci`，提交
`7f467abbd6d64bf4c939010d2f0863499f3fd09c`，树
`c1a92fcea5de36ea6e9cfb6a424f285c4981d42f`。

本文记录该基线的结构、科学证据和重点实现审阅；本目录后续增加的实验和实现应以各自的实测结果说明进展，不倒写基线结论。

## 1. 判断

项目现有架构适合承载“输入编码—有状态生成—预算约束控制—联合结果评估—下一版本训练”的研究原型。它已经有固定目标、共享 Encoder 接口、Cell 状态与小型 head、NDU 数值部件、执行握手和独立学习账本等可复用边界。当前主分支的多模态 portfolio 实现尚未构成训练与推理贯通的全模态大模型：实际生成模型、动态价值学习、完整联合状态、可证实的外部任务收益和真实成本对照仍需接合。[S1] [S2] [S3] [S4]

最直接的推进点是补上**联合生成状态上的有限预算动态规划及其学习近似**，保留真实生成反馈，再把完成轨迹接到已有 `evaluate_generation_rollout_v1`。直接把四种模态的分数送入现有贪心 portfolio 接口，不能得到一般意义的动态最优生成策略。[S3] [S4] [S5]

## 2. 覆盖范围与可重复性

本轮完成整棵提交树的元数据遍历、40 个模块注册表及能力/交付注册表核对，并深读与本问题直接有关的 NDU、Neuron、portfolio、共享编码、head 学习、研究证据和 CI 定义。**未将 12,578 个文件逐行审计、全仓测试通过、全部分支整合或生产部署验证计作已完成。** 大量 CLI、UI、供应商代码与其他产品域仅在结构盘点范围内。

盘点使用 `git ls-tree -r -l -z <基线>`；所有计数均属于该提交树，未把工作区未跟踪文件、其他会话材料或 Git 历史对象计入。

| 基线对象 | 数量或大小 | 含义 |
|---|---:|---|
| 跟踪 blob | 12,578 | 提交树中的文件条目 |
| blob 字节之和 | 175,995,912 bytes | 文件逻辑大小；不是整个 Git 仓库磁盘占用 |
| `codex-rs` 文件 | 10,359 | 包括第一方、第三方及测试材料 |
| `.rs` 文件 | 6,864 | 文件数量不能代表功能完成度 |
| `.py` 文件 | 532 | 同上 |
| `.md` 文件 | 621 | 同上 |
| `experiments` 文件 | 37 | 基线保留的研究文件 |
| `hepta-ndu` 文件 | 60，其中 56 个 `.rs` | 有真实源码及测试，不能读成只有规格 |
| `hepta-neuron` 文件 | 129，其中 100 个 `.rs` | 存在 Cell、共享编码、head、恢复等实现 |
| `.hia` / `.hepta` 文件 | 0 / 0 | 仅说明此主分支提交树；不判定其他仓库或分支能力 |
| `.safetensors` / `.gguf` / `.pt` / `.onnx` 文件 | 均为 0 | 权重可以外置；缺少内嵌权重本身不是实现缺陷 |

### 注册表状态

`MODULES.json` 注册 40 个模块，全部 `source_root_present=true`；`production_implementation=true` 仅见于 `objective.compiler` 与 `cognitive.store`。这些字段是其定义下的登记状态，不是“2/40=5%”的研发进度估计，也不能替代对较新源码和真实调用的审阅。[S6]

交付表包含 91 个工作包：43 个 `planned`，25 个 `source_implemented`，20 个 `source_implemented_execution_pending`，2 个 `source_implemented_semantic_review_pending`，1 个 `blocked_external`。合同表有 205 条，关键协议 58 条，持久数据域 67 个。计数交叉核对了实际 JSON，而非只复述生成的状态页。[S7] [S8]

能力表仍保留 `systemLearning=L0_STATIC`、`ndu=D0_SPECIFIED_ONLY`、`neuron=N0_METAPHORICAL`、`globalOptimization=G0_STATIC_HEURISTIC` 等保守级别。这表明正式升级证据尚未在该表成立；它不否认下面已存在的具体实现。规格的 `closed` 与实现/外部证据的 `open` 必须分别解释。[S2] [S9] [S23]

## 3. 原目标与现有架构的关系

### 3.1 已有且应保留的结构

`docs/DEVELOPMENT.md` 的统一目标是局部可训练 DecisionCell、共享基础模型、器官级联合效用、分层 NDU、因果学习账本和下一快照参数版本。它已经明确：

- NDU 的登记主体是 system/domain/agent/episode；Cell 是主体内部的优化单元。
- System 1 承担局部状态和快速策略，System 2 承担递归估值、信用分配及控制优化。
- 反向效用递推、参数反向传播和随机过程的 `Z` 敏感度是不同对象。
- 当前生成运行的参数快照固定；训练产生候选，后续运行通过兼容版本加载。
- 全局最优性必须限定状态、候选集合、目标版本、时域、求解器和预算。[S1]

因此，用户提出的训练与推理方式可以成为这套架构的一个具体算法实现：复用现有执行链，在 episode/agent 主体下组织 Cell 和多模态联合生成过程。

### 3.2 目前缺少的科学连接

输入编码状态应至少与当前部分输出、模态时间位置、共享语义状态、Cell 记忆、剩余资源、偏好状态及已知不确定性共同形成控制状态。仅有一个 encoder 向量和几个分数，尚不能保证马尔可夫充分性。现有 FBSDE 规格已经要求对压缩状态做闭合性/可辨识性审查，并明确固定外部结果不能由被优化的 critic 自行重定义。[S10]

训练闭环需要得到生成模型参数或策略参数对固定联合目标的梯度/信用，而 `Z Sigma = B` 仅给出效用对噪声增量的回归敏感度。将它直接作为模型权重更新方向在数学上缺失一步。这个缺口必须通过明确的可微展开、伴随法、似然比梯度或其他有适用条件的估计器解决。[S10] [S11]

## 4. 重点源码审阅

| 部件 | 基线中实际实现 | 对原目标的作用 | 当前边界 |
|---|---|---|---|
| `multimodal_stem.rs` | 每模态有界 Q24 仿射投影，拼接缺失掩码，绑定内容摘要 | 规范化既有特征，保证输入/输出身份一致 | 输入已经是数值特征；该文件不从原始文字、波形、图片、视频训练 encoder |
| `shared_encoder.rs` | `SharedEncoderDriver` 与 `SharedEncoderOwnerV1`，一次编码向多个 Cell 共享不可变结果 | 避免每个 Cell 重复编码 | 抽象驱动及绑定检查不等于已经具备统一大模型 |
| `cell_head.rs` | 私有的 Q24 仿射 action/value/uncertainty head | 可作为轻量策略/critic 或蒸馏目标 | 有界前向算子，没有自动构成神经生成训练器 |
| `head_learning_contract.rs` | 带语义契约、样本去重、精确 Gram/RHS 的分布式统计合并 | 可支持固定特征下的线性 head 学习 | 不解决非线性 trunk/decoder 训练，也不提供一般 NDU 梯度 |
| `recursive.rs` | 最多 512 步的标量零噪声递归效用 | 确定性基线 | 自身明确不是 learned FBSDE |
| `covariance.rs` | 中心化条件矩的 `Z Sigma=B`，尺度化 Cholesky、条件数与残差诊断 | 可复用的随机数值部件 | 通过线性回归不等于整体 FBSDE 存在唯一性或策略收益 |
| `shadow_system2.rs` | 阈值触发、固定投影增益/风险衰减的有界深度建议 | deterministic baseline | 实现明确没有 learned critic |
| `feedback_generation.rs` | 两动作 Emit/Refine，预算扣除、真实反馈前阻止下一决策 | 有状态执行握手 | Q 值由外部有限 Bellman solver 提供；自身不求解或训练 |
| `modality_portfolio.rs` | 四种 refinement + Emit 的五动作选择 | 四模态实验预算握手 | 固定实验参数、外部提供 Q 值、没有一般动态模型 |
| `generation_rollout.rs` | 已完成 joint rollout 的严格 TSV → 真实 NDU evaluator 适配 | 接合真实实验结果与现有 NDU 评估 | 离线评估；不运行模型、不学习控制、不证明观测真实性 |

源码依据：[S3] [S4] [S11] [S12] [S13] [S14] [S15] [S16] [S17] [S22]。

### 4.1 MP1 不是通用 portfolio solver

`SessionV1::new` 写死的实验 profile 是：总预算 351,232 MAC；初始化 3,584 MAC；最多 2 次 refinement；四个 decoder 的 MAC 分别为 6,656、69,632、53,248、200,704；每次 refinement 为 8,704 MAC；`q_index<8`。[S3]

总 decoder 成本确为 330,240，两个 refinement 加初始化恰好用尽预算。`choose` 验证五项完整动作表，按提供的 `value` 做 argmax，同时为最终四模态输出预留 decoder 成本。它没有估计转移概率、求解 Bellman 递推、训练 continuation head 或更新偏好状态。

这是有价值的预算与顺序机制，但“选择了最大 supplied Q”只有在这些 Q 是目标问题的正确 continuation value 时才对应最优策略。两次有限 refinement 的结果也不能外推到长语音、长视频或任意 token 长度。

**保留的求解源码缺口：** `feedback_generation.rs` 声明 Q 值来自 external finite Bellman solver，但基线中对该 session、MP1 协议与实验 profile 的全树调用检索只找到握手、协议和测试；`experiments`/`research`/`qa` 及 NDU 目录中的 Bellman 词项也未给出与该四模态 profile 对应的完整求解/训练 collector。现有 v6 保留线性 continuation 推理，无法单独重建这些 supplied Q 的训练来源。要关闭可复现性缺口，应把明确模型、Bellman 求解、采样/训练、输出采集和运行命令保存在可定位的版本中。该判断限于此提交的跟踪内容，仓外历史材料仍须单独查验。

`confirm_refinement` 和 `confirm_emission` 绑定外部提供的 latent/output 摘要。摘要可以证明同一组声明未被换掉；它不能单独证明有一台真实模型执行了生成，或输出满足质量目标。源码已经正确注明这个边界。

### 4.2 新 rollout 适配器值得复用

`evaluate_generation_rollout_v1` 已经做到：

- 固定 objective/source/model 身份，按 episode 与 generation 绑定轨迹。
- 请求至少两种模态，活跃候选必须提供恰好请求的模态集合。
- 把整条联合轨迹当成一个 contribution，避免四模态重复计入同一段 wall time。
- 分开 modeled units 与实测 wall time，分别施加上限。
- 明确保留零效应 abstain，并调用现有 `evaluate_candidates_with_policy`。[S4]

不应另造一套同义的离线结果 schema。下一步应让真实 rollout collector 产生这个输入，并把训练/验证划分、统计误差、单位、失败和所有控制开销纳入相应来源。现行适配器对单条观测填入零 uncertainty，是确定观察值的适配；如果以后把学得的期望 Q 或统计均值传入，应使用明确的估计不确定性协议，不能将点估计默认为零误差。

还有一个集成时必须显式转换的细节：MP1 的 digest tuple 顺序为 `text/audio/image/video`，新 rollout mask 定义为 `text/image/audio/video = 1/2/4/8`。Collector 应按模态名称映射，不能直接把 tuple 下标当作 bit 下标。离线总 wall time 的上限检查也应与运行时的逐步预算/截止时间检查配合；事后拒绝超额轨迹无法回收已经花掉的资源。

在基线全树 `git grep` 中，此新适配器的调用仅见于其测试与导出；没有检索到另外的产品生成调用。这个检索结果支持“尚需接入”的结论，不能扩大成对所有动态加载或仓外调用的否定。

### 4.3 名为 Merton 的资源组合模块有数值语义缺口

`hepta-prompt-optimizer/src/resource_portfolio.rs` 是已定价 prompt 候选的确定性 shadow 选择器，使用方差及成对 covariance 罚项。其 `validate_action_risk_profile_v1` 检查非负 variance、非零摘要、排序、过期时间和 covariance 绝对值上界，**没有验证整体协方差矩阵半正定，也没有检查成对 Cauchy–Schwarz 约束**。[S5]

现存测试 `positive_covariance_prevents_second_action_when_budget_allows_only_one` 使用两个方差 0.25 与 covariance 8；这对应矩阵的特征值为 8.25、-7.75，不能是任何随机变量的真实协方差矩阵。该发现来自源码与代数检查。

需要做一个明确选择：若它表达统计 covariance，增加有界 PSD admission、单位/条件分布及估计误差约束，修正不可能的测试；若它只是任意成对相互作用罚项，重命名和版本化语义，不能据此使用方差分散风险的数学解释。

此外，`select_resource_portfolio_shadow_v1` 先按单项净值排序，再依次接受可行且增量为正的动作。它既没有求解一般二次组合优化，也没有提供近似比；`base_net<=0` 的提前跳过还可能漏掉负相关互补组合。更一般地，即使 covariance 全为零，容量 10 下价值/成本为 `(10,10)`、`(6,5)`、`(6,5)` 的三候选，按价值贪心只取 10，而可行组合可得 12。这是算法类别的反例，不是关于现有某次实际实验的收益断言。

因此，这个模块适合作为被比较的启发式基线，不宜用“已实现 Merton 动态最优输出组合”概括。

## 5. 历史实验必须保留的结论

`qa/ndu-v2-readiness/2026-10-22/v1-retrospective-gates.json` 是对固定 v1 实验的事后资格审计。本文直接读了该文件，没有重新运行或重新认证其原始数据。文件中工程检查通过，而科学实验未通过，只有历史账本一致性一项 gate 通过。[S18]

| 记录字段 | 文件中的历史结果 | 对下一实验的要求 |
|---|---|---|
| 完成情况 | 64 attempted，62 completed | 同时报质量、覆盖和失败，不只保留成功项 |
| 实际控制长度 | 47 项为 2 次决策，15 项为 3 次 | 长时域主张需要实际执行对应时域 |
| covariance 消融 | risk weight=0；62 个共同完成组中 joint output 改变为 0 | 非零参数、真正影响行为的独立干预 |
| 成本匹配 | 18/64=28.125% 配对在匹配范围 | 同 wall cap 不等于同实际成本 |
| 对比 best-of-N | 平均 wall ratio−1=0.239472；coverage delta=-0.03125 | 控制器和搜索成本计入，保持交付覆盖 |
| 独立生成 | `free_text=false`，`pixels=false` | 原始文本/像素输出分别训练和评估 |
| 统计重复 | 64 个 source、decoder seed 仅 23 | 多 seed、全新 source、预先功效设计 |
| 连续过程 | `continuous_solved=false`，`state_complete=false` | 不将离散动作实验表述成连续 FBSDE 已解决 |
| 总结字段 | `v1_engineering_pass=true`，`v1_experiment_pass=false` | 工程正确性与方法收益分开报告 |

这些结果不能证明后续方案一定失败，但给出了下一轮设计必须修正的具体问题。尤其要避免使用同一历史测试集再次调参后称为 confirmatory holdout。

另一个保留路径 `experiments/multimodal_output_portfolio/v6` 只含四个标准化线性 continuation head 的 Rust 数值适配及两行工程 fixture；其 README 明确不是新模型运行或新 efficacy 结果。仅有 fixture 的数值一致性，不构成四模态生成已完成。[S19]

## 6. 完成度应分成哪些层次

| 层次 | 基线证据 | 判断 |
|---|---|---|
| 目标与所有权 | 40 模块、固定目标、账本与模型版本边界 | 架构规格充分，可进入算法开发 |
| 数值与数据结构 | Q24/Q32、条件回归、递归效用、Cell state/head | 真实且可复用的源码候选 |
| 有限实验执行握手 | MP1、Emit/Refine、rollout adapter | 部分工程闭环，尚需实际模型/collector 接合 |
| 多模态联合动态控制 | 外部 supplied Q；有限短时域 | 一般训练与推理方法未在此链路闭合 |
| 独立任务收益 | 历史 v1 科学 gate 开放 | 方法优势尚需新实验支持 |
| 可部署全模态大模型 | 未见对应模型/数据/连续运行的完整证据链 | 不能声明 production complete |

`docs/readiness/GAPS.json` 的 54 条文档 gap 已关闭，但九类外部 gate 仍要求源码运行、独立语义评审、真实模型调用、未来时间窗、消融、目标硬件、外部系统条件、独立验收和生产发布证据。现有登记不会因为增加一个研究脚本而自动提升。[S9]

### CI 与状态文字的漂移

`docs/modules/utility.ndu/STATUS.md` 仍称专用 NDU workflow 覆盖 PR/main 自动触发；基线中的 `hepta-ndu-recursion.yml` 实际仅配置 `workflow_call` 与 `workflow_dispatch`，自动选择由聚合 CI 体系负责。`blocking-ci.yml` 确实对 PR/main 运行、按依赖选受影响 native package；不能把专用 workflow 文件存在当成它已经在该提交运行成功。[S2] [S20] [S25]

同样，旧 `qa/hepta-p0-p7-readiness/audit.py` 的 workflow 名称映射仍包含树中不存在的 `ndu-modality-portfolio-shadow.yml`。旧审计脚本要求与当前聚合 CI 的执行记录应该重做对应关系；应对接当前聚合 CI 的实际执行记录。[S24]

本报告没有取得该基线所有 required check 的实时成功收据，因而没有宣布全仓 CI 通过。后续提交应沿实际保护分支和聚合检查流程完成，不绕过既有检查。

## 7. 适合立即实现的最小闭环

第一阶段应是一个可穷举验证的有穷状态控制实验：

1. 明确联合状态、剩余预算、动作、随机转移、终端联合效用与停止条件。
2. 用精确 Bellman 动态规划建立 oracle，检查动态策略优于或等于在同一问题下可行的静态策略，而不是预设必须赢过每个强基线。
3. 用有限差分或精确枚举核对学习梯度，确认参数更新确实改变生成分布或动作概率。
4. 加入学习 critic/controller，使用独立样本估计 rollout 收益与预算违规。
5. 把完成的联合 rollout 输出接到现有 `evaluate_generation_rollout_v1`；真实运行 wall time 包括控制器、编码、decoder、等待和记录成本。

这能关闭“没有被严格定义的控制问题”“没有 oracle”“没有梯度验证”“没有原生 NDU 结果入口”等工程与理论缺口。它不能关闭真实大模型规模、全部模态、长期泛化或生产部署 gate。

第二阶段是在一个可复现实模态数据集上训练两种输出，再扩到语音和视频。分开比较固定分配、随机分配、单步贪心、匹配成本 best-of-N、学习 router、完整动态策略；同时设置无跨模态耦合、无偏好状态、无风险、无 uncertainty 四类消融。固定预算匹配、覆盖、评估器和数据拆分后，报告各项结果与不确定性。

第三阶段才是把 collector、策略和模型快照接到现有 Cell/Inference owner，验证重启恢复、下一快照加载、回滚和长期保持。需要的是端到端可执行证据，不能继续靠增加规格篇幅代替该证据。

## 8. HIA 在本目标中的位置

此基线没有 `.hia` 或 `.hepta` 源文件；主要实现为 Rust，研究数值桥接含 Python。其他 HIA 仓库或外部 runtime 的能力须另行核实，不能从本树推定。[S21]

对本任务有用的候选切入点是确定性资源核算、轻量 Cell/head、固定形状运算、受控 dispatch 与可复现数值核心。HIA 能否替换具体部分应由同权重/同输入下数值等价、吞吐、尾延迟、内存和工具链能力决定。训练仍需要真实 tensor/自动微分/优化器/设备执行通道；语言本身不会提供缺失的任务效用、马尔可夫状态、正确梯度或全局最优性证明。

## 9. 仍开放的 blocker 与关闭条件

| ID | blocker | 可检验关闭条件 |
|---|---|---|
| B1 | 初值与控制状态定义不完整 | 定义 raw input 到 latent 的映射；补齐输出进度、模态时间、状态与预算；历史补充预测检验 |
| B2 | MP1 supplied Q 缺少求解来源 | 精确有穷模型的 Bellman oracle、学习近似及误差/策略差距 |
| B3 | NDU 与权重梯度之间缺口 | 推导估计器并对可枚举问题做梯度核对；实模态训练改变生成分布 |
| B4 | 联合效用与评估器独立性 | 冻结外部目标，分别评模态质量、跨模态一致性、覆盖、风险 |
| B5 | covariance 语义和组合求解 | 合法 PSD 及条件估计；或明确改成相互作用模型；保留可比较 oracle |
| B6 | 真实总成本未完整贯通 | 每轨迹实测全链 wall/device/memory，和 modeled MAC 分开，不重复计费 |
| B7 | 科学收益证据不足 | 新 source、多 seed、预先功效与等成本设计；保留负面结果 |
| B8 | runtime 接合及版本恢复 | 实际 encoder/decoder/collector 调用、下一版本加载、重启和回滚验证 |
| B9 | 全模态/长时域扩展 | 声音与视频的真实时序生成，跨尺度基准与资源测量 |
| B10 | 文档/CI 事实漂移 | 按当前调用与 workflow 体系更新状态解释；保留 exact-source 执行记录 |

本轮审计结论是：架构和若干数值/执行基础已具备，核心动态生成与学习闭环仍需实验性实现和实证。后续工作应逐项记录实际关闭了哪个 blocker；不将一次有穷状态实验、线性 head 对齐或工程握手成功改写成全目标完成。

## 来源

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/DEVELOPMENT.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/modules/utility.ndu/STATUS.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-ndu/src/modality_portfolio.rs
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-ndu/src/generation_rollout.rs
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-prompt-optimizer/src/resource_portfolio.rs
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/modules/MODULES.json
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/delivery/WORK_PACKAGES.json
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/STATUS.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/readiness/GAPS.json
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/learning/NDU_FBSDE_SPEC.md
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-ndu/src/covariance.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/multimodal_stem.rs
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/shared_encoder.rs
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_head.rs
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/head_learning_contract.rs
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-ndu/src/recursive.rs
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-ndu/src/feedback_generation.rs
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/qa/ndu-v2-readiness/2026-10-22/v1-retrospective-gates.json
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/experiments/multimodal_output_portfolio/v6/CONTINUATION_NATIVE.md
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/.github/workflows/hepta-ndu-recursion.yml
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7f467abbd6d64bf4c939010d2f0863499f3fd09c
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-ndu/src/shadow_system2.rs
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/evidence/CLAIMS.json
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/qa/hepta-p0-p7-readiness/audit.py
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/.github/workflows/blocking-ci.yml
