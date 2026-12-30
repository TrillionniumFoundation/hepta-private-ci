# Hepta 去中心化持续学习、Cell Circuit 与 useful work 审计

日期：2026-12-29，America/New_York。本文区分当前源码、历史实验、本轮新增验证和待完成研究。研究分支、main 和生产部署是不同状态；最终发布身份另存回执。

本报告保留第一阶段源码核查，并已补充截至当日 20:58:25 读取到的 main `62a9787` 增量；完整记录见 [最新主线增量附录](MAIN_DELTA_62a978_ZH.md)，实际交付见 [索引](README.md)。

## 1. 结论与研究目标

用户设想的系统可以构造成一个有意义的研究与工程方向：在用户授权的 agent／MCP 交互边界收集可观察轨迹，训练有明确输入、动作和资源契约的 Hepta Cell，以独立任务收益筛选权重和连接，再逐步组合成参数化、可迁移的稀疏模型。仓库已经有许多实质组件，尤其是共享编码、精确统计合并、直接 readout 求解、候选隔离、来源撤回和接纳 owner。下一步应把这些组件接成真实产品闭环。

目前的证据支持“固定表示上的局部编辑可以免除该子问题的迭代 BP”，尚不支持“编辑全面替代表示学习，并在质量、成本、泛化和长期稳定性上全面优于 BP”。现有自然文本实验提供了明确的反面观察：固定随机 HCSN 特征的闭式头训练较快，但预测质量落后于 BP 和简单 bigram。本轮对四份原始统计量的独立分析进一步表明，该头已经几乎求到自身平方目标的最优点；继续精化同一个线性求解器不是主要改进空间。

用户数量、轨迹数量和 cell 数量不能单独保证有用能力增长。重复数据、相同错误、相关任务、教师冲突、表示不兼容、选择过拟合和通信成本都可能抵消增长。系统需要主动优化“在独立任务上的净收益”，保留无增益、负迁移和撤回后的表现。

长期目标应明确为：**知识和技能真正进入可独立运行的 Hepta 参数化模型，新增模块在新任务上产生可组合的迁移收益。** 只保留外部大模型 API 路由，或只提高已见轨迹拟合率，都不足以完成这个目标。

## 2. 审计范围与冻结版本

本轮获取了两个仓库的完整远端分支名称／提交清单及选定版本的源码树清单；对原生学习、轨迹、Cell、Circuit、发布 owner 和 useful-learning 评估路径作重点语义审查。**没有把数千个分支逐行全审计完成，也不据此给出虚假的全仓完成百分比。** 分支清单和范围记录见 [audit/SCOPE.json](audit/SCOPE.json)。

| 仓库或主线 | 本轮固定身份 | 实际含义 |
| --- | --- | --- |
| Hepta 第一阶段 main | `036e737ce7c5ba3c811ff5eaef6444c1569acd3a` | 第一阶段复查快照；28,269 个跟踪条目 |
| Hepta 最终复核 main | `62a978739b5d64685309c4c3f2dfed6d117d64a9` | 20:58:25 EST 冻结；29,073 个条目；增量另见附录 |
| Hepta ce99 研究基线 | `dd0d046de9ec30a6dbf89d0e2887c33fd618ef69` | 本轮 native window 和诊断的父版本；23,922 个条目 |
| Hepta native learning | `5bea41b8d28afd51d25f4b23acca6108fb9d12d5` | 对照分支；22,371 个条目 |
| Hepta circuit utility | `fbf3d23e3d16394ffd75e7f087d4aaff8a7daeab` | 对照分支；23,770 个条目 |
| Chain main | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 本轮评估验证修复的父版本 |
| Chain PR #1120 head | `b5a8c4b0008c5edbda7e9388089b24716eccae2d` | 独立整合候选；不能视为已经进入 main |

2026-12-29 20:37 EST 的完整清单记录 Hepta 6,317 个远端分支，Chain 544 个。审计开始时 Hepta 为 6,316 个，期间有其他并发工作；这些是具体快照，不是固定值。本轮没有清理或合并他人的分支。

Hepta main 从初次看到的 `8e9bfd6` 到 `036e737` 增加了 12 个研究文档，没有 Rust 源码变化。新增 portfolio/NDU 文档处理有条件的有限期误差传播、envelope／KKT 梯度，不等于 encoder、HCSN 和 decoder 的内容学习梯度已经消失。

随后 `036e737`→`62a9787` 增加 36 个提交，完整树差异 806 个路径，其中包含新的原生 NDU 冷表实现、HCSN 联合状态稳定性和 WSP 研究。没有 hepta-neuron／hepta-agentd 源码变化。附录逐项区分了上游记录与本轮实际重放的原 95 项控制。

Chain 的相关研究另包括 `feature/chain-cell-independent-utility-20261226-e175`、`feature/chain-cell-qualification-20261227-528c`、`feature/chain-cell-history-cbdf5b0-20261228` 和 `feature/chain-hia-native`。现有整合候选有冻结源码边界。本次修复基于当前 main 中字节相同的评估器，作为独立维护组件发布；没有改变冻结边界、激活配置或自动合并候选。

## 3. Hepta 已实现与尚未接通的部分

### 3.1 已有实质实现

以下是 ce99 基线及相关 native 分支中可核对的实现，不是本轮新发明：

| 组件 | 已有能力 | 适用范围 |
| --- | --- | --- |
| 七类 Cell | PERC、MEM、PRED、CTRL、ACT、VERIFY、LEARN；11 个角色、17 个合法绑定 | 角色与契约基础存在，不等于自主组织已经形成 |
| SharedEncoderOwner | 一次编码与共享 feature artifact，多个头复用 | 同一编码身份、快照和语义，不是任意教师隐藏空间自动对齐 |
| `head_learning_contract.rs` | Q24 行累积成 Q48 i128 Gram／RHS；精确合并、排列合并、样本查重 | 最多 64 个特征、16 个动作、65,536 行；固定 encoder／目标／prior／generation |
| `anchored_head_ridge.rs` | 带 prior 的闭式候选、Q24 回写、精确残差与编辑预算检查 | 求解正确性不授予接纳或奖励权 |
| `cell_head_ridge.rs` | 从真实源 head 取 prior，构造下一代候选；保留 value／uncertainty 行 | g→g+1 受约束候选，不是无限跨代闭环 |
| 轨迹／MCP importer | 成功 NativeRunRecord／MCP 请求响应转有限动作标签，绑定事件身份 | 处理提供且授权的可观察轨迹，不自动获得教师 logits 或隐藏状态 |
| CellHead publication | 检查来源 manifest、合并统计摘要；owner 冷加载、撤回和选择 | 仍需实际调用方及最终使用 owner 接入 |
| Cell circuit route | 固定路由器／子 cell 与共享 encoder 的执行契约 | 不等于任意拓扑自动生长和长期稳定 |
| Cached cell growth | Schur 扩张、真实交叉统计、重复 cell 改变正则的分析 | 不能只拼各自边际矩，缺少交叉矩时不成立 |
| Linear encoder transport | 有条件的线性坐标运输 | 不适用于任意非线性 encoder 改写 |

源码：[学习契约](../../codex-rs/hepta-neuron/src/head_learning_contract.rs)、[ridge 求解](../../codex-rs/hepta-neuron/src/anchored_head_ridge.rs)、[CellHead 桥接](../../codex-rs/hepta-neuron/src/cell_head_ridge.rs)、[已有 Schur 理论](../decentralized_cell_20261229/cached_cell_growth/THEORY_ZH.md)。

### 3.2 产品闭环缺口

`AgentdIntelligenceInvocationProviderV1` 已有 trait、配置和状态接口，尚未找到普通产品入口中的具体 provider 实现；`CellUpdatePortV1` 的实现目前仍主要由测试 Learner 提供。“普通用户使用其他 agent，同时 Hepta 自动采集、训练、评估、冷加载并实际使用”还没有被这些原生组件整体证明。接口存在不能代替一次真实调用闭环。

版本差异需要明确：本轮窗口所在 ce99 父版本 `dd0d046`，以及 native 对照 `5bea41b`，`propose_cell_update` 仍使用默认 Sparse 类型；最终复核 main `62a9787` 已是 `propose_cell_update<K: CellKernelV1>`，并要求 `owner.require_writable`。因此把默认 Sparse 专用写成最新 main 的 blocker 已过时，跨分支整合则必须保留最新类型与写入权限约束。相关路径和最小接通条件见 [provider 接入复核](PROVIDER_INTEGRATION_GAP_ZH.md)。

原生 action-head 当前 16 类的容量与自然文本 Python 研究中的 256-byte 预测是不同执行路径；Python 文本结果不能直接登记为原生生成模型完成度。

## 4. Chain useful-work 进度与实际修复

相关研究已有严格边界：候选先冻结再抽取挑战；绑定训练、校准和暴露历史；规范化去重同一更新；按来源组作配对损失；使用跨轮次／分层的显著性预算；失败或中止依然消耗评估暴露；模型接纳和最终支付由不同 owner 管理。已有 checkpoint/CAS、冷恢复、generation 桥接和真实模型字节绑定。应沿用这些实现，不另建更弱的奖励脚本。

服务费用与模型贡献奖励必须区分。节点完成有效服务，可以按服务契约结算；候选若没有独立模型收益，则不因此获得模型改进奖励。已有有限来源精确子集归因不能外推为百万 cell 的精确 Shapley 方案。

### 4.1 评估分区遗漏及修复

`freeze_bundle` 会拒绝 calibration 与 evaluation 间重复的 task ID／source-content identity，但原 `evaluate_bundle` 只核各自 manifest 和已有 source-group 约束，没有直接比较两组实际行的 ID／内容集合。

直接构造内部一致、外部提供匹配摘要的 bundle，可以出现“生产器拒绝，验证器接受”。本轮复现 ID 和 source-content 两种字段、各 1/24 与 24/24 行重复的四个案例；原 evaluator 都返回 `cluster_gate=true`。这不是在固定摘要下替换数据，也没有证明支付绕过：四个案例的 `public_reward_eligible` 均为 false。

修复增加 6 行逻辑：先核 calibration manifest，再检查两实际分区的 task ID／source-content 交集，在模型推理前拒绝重复。增加 3 项回归，覆盖四种重复、推理前拒绝，以及“标签和特征相同但来源不同”仍合法的正控制。六个相关 formal suite 的 **152 项测试通过，30.254 秒**。原始失败、修复后结果和完整测试日志保留在 Chain 的 `qualification/trajectory-useful-learning/evaluation-partition-isolation-20261229/`。

修复只比较 API 实际收到的 calibration／evaluation 行。训练行不在该 API 输入内，不能仅靠本补丁证明其与 evaluation 无重复；不同身份下的语义重复仍需真实来源和保管链判断。不同 manifest 根也不能单独证明集合不相交。

### 4.2 已有电路实验的解释

历史公开多语言模拟中，2,320 个样本的 local、固定 ring、固定 8-edge、学习 8-edge、全 12-edge 成功数依次为 905、993、1,020、1,028、1,043。学习 8-edge 对 local 净增 123，分解为 263 个救回、140 个新错误；不能只报告救回数。稀疏 serving 的字节开销降低约 33.08%，但选择过程已收集全部候选，不能把未来 serving 节省算成整个搜索过程同等节省。更新的 first-action 八折检查也没有全部通过。

这些结果支持“连接有收益且有负迁移”，尚未建立真实独立用户、自组织结构或 foundation model 的证据。CPU、延迟、传输字节和驻留成本已有部分记录，GPU/NPU 能耗和完整机会成本仍未闭合。

## 5. 推荐闭环：真实轨迹进入可独立运行的参数

入口应位于用户控制的 agent harness、LLM endpoint 或 MCP 客户端边界。记录观测、可用动作、实际工具调用、结果、错误、延迟、来源和授权范围；教师只能提供实际暴露的字段。MCP 工具输出是环境观测，不必然是“最佳动作”标签；失败轨迹也有诊断价值。

每条轨迹保留 tenant、episode、事件次序、来源、用途与撤回关系，并在 episode 层面控制权重。一次长 rollout 切成更多事件，不应自动获得更多独立样本信用。代理生成的反事实轨迹与真实用户轨迹应明确区分。

以下是目标架构，当前未接通部分见第 11 节：

```mermaid
flowchart TD
    A["授权 agent / MCP 轨迹"] --> B["来源与事件规范化"]
    B --> C["固定契约的特征和统计窗口"]
    C --> D["局部编辑或新 Cell 候选"]
    D --> E["冻结候选与独立评估"]
    E --> F["接纳 owner 与冷加载"]
    F --> G["真实任务执行与反馈"]
    G --> B
    E --> H["拒绝、保留结果与回滚"]
    B --> I["来源撤回与暴露账本"]
    I --> C
    I --> E
```

有效去中心化意味着不同参与者可贡献数据、特征计算、候选和独立评估，局部失败不破坏已接纳模型。它不要求每个参与者复制整个模型、训练全参数或下载所有私人轨迹。任务、权限和特征语义兼容的工作才允许合并；不兼容贡献可保留为独立 cell，通过受约束接口组合。

## 6. 直接编辑何时能替代 BP

### 6.1 可以严格回答的子问题

同一固定特征空间中，z_i∈R^D，y_i∈R^K，a_i≥0，W∈R^(D×K)，λ>0。考虑

\[
J(W)=\sum_i a_i\|W^Tz_i-y_i\|_2^2+\lambda\|W-W_0\|_F^2.
\]

令 G=Σ a_i z_i z_i^T、B=Σ a_i z_i y_i^T，唯一最优解为

\[
W_*=(G+\lambda I)^{-1}(B+\lambda W_0).
\]

相同 encoder、归一化、标签和权重下，各用户合并未正则化的 G、B，再加一次全局 prior。不能简单平均独立拟合的 W，也不能重复累加每客户端的 λ 而仍宣称同一个目标。当前 native 行合同采用单位权重；任意非负权重是上式的数学推广，不冒充已有 API 支持。

该子问题确实不需要 BP。Cholesky、RLS 和 Woodbury 是不同实现方式，仍有特征前向、条件数、存储、来源追踪和验证成本。矩维度随 D²+DK 增长，来源／去重记录仍随样本数增长，完整系统不是常量内存。

### 6.2 神经算子结构不自动给出全模型逆解

已知 HCSN 状态方程或局部算子的解析前向解，不意味着从有限输入输出可唯一恢复全部参数。encoder、记忆、路由和非线性 decoder 共同决定目标。固定 readout 无法恢复 encoder 已丢弃的信息；改变 encoder 后，旧特征统计通常失效。

线性变换 z′=Az 在条件满足时可运输 G、B 为 AGA^T、AB；未知非线性改写通常需重新编码原数据或许可回放。删除 generation／prior pin 只会混合不兼容统计。

硬保留旧行为也有容量条件。令 Δ∈R^(K×D) 为输出映射 Wᵀ 的编辑，旧键 K0∈R^(D×n0)、新键 Ke∈R^(D×ne)、目标残差 R∈R^(K×ne)，要求 ΔK0=0、ΔKe=R。设 N∈R^(D×r) 是 ker(K0^T) 的标准正交基，Z=N^TKe∈R^(r×ne)，则可解当且仅当 R=RZ†Z。旧键占满输入空间时，不存在非零完全保留编辑。此时新增 cell、增加特征或有预算地允许旧行为变化是明确选择。完整维度、预算和移动 prior 重复数据反例见 [持续目标与电路理论](CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md)。

### 6.3 最新方法的核查

| 一手来源 | 对 Hepta 的启发 | 不应推出的结论 |
| --- | --- | --- |
| RLSEdit，IJCAI 2026 | 递归二次目标、顺序写入和历史约束 | 官方 `compute_z.py` 仍以 Adam／`loss.backward()` 生成目标隐向量；闭式写入不等于全流程零 BP |
| M-ORE，ICML 2026 | 模态特定统计、正交低秩更新和在线矩维护 | 任意异构模型权重可直接相加 |
| LocFT-BF，ICLR 2026 | 编辑应与设计良好的局部微调公平比较 | 击败弱 BP 配置就是全面优势 |
| MoEEdit，ICLR 2026 | 专家编辑必须考虑路由漂移 | 子专家误差小就保证系统行为稳定 |
| GraftLLM／SkillPacks，ICLR 2026 | 能力保存为可组合模块，降低参数冲突 | 所测模型结果直接证明 Hepta 自组织 |
| Factored Gossip DiLoCo，ICML 2026 | 低带宽、延迟与故障下的通信设计 | 去中心化必须完全排斥 BP |

合理路线是：已证明的凸 readout 子问题优先直接求解；表示、路由和复杂组合则公平比较局部梯度、直接编辑、结构增长等方法。若要求全训练零 BP，目标隐向量构造、encoder 学习、超参数搜索和教师成本都要入账，不能只检查最后写矩阵的函数。

## 7. 本轮原生实现：来源统计窗口

新增 [head_statistics_window.rs](../../codex-rs/hepta-neuron/src/head_statistics_window.rs)、独立测试文件与 crate 导出。窗口保存不可变分块，每块绑定来源声明、HeadStatistics 和摘要。一次 revision 核验预期父摘要及撤出块精确版本，组合最终集合，再调用已有精确合并；失败不改旧状态。

可在满容量下同次撤旧加新；跨块重复 sample 拒绝；清空后不提供 solver 输入；重新加入相同数据不会恢复旧历史身份；删除全部旧块也不能改变 encoder、目标、prior 和 generation 绑定。窗口仍允许外层授权后重新加入数据；永久来源禁用和历史奖励去重由 owner／ledger 处理。

六项新检查覆盖独立 pooled 行、rational normal-equation oracle、真实 CellHead g7→g8 候选、失败原子性、所有语义 pin 及真实 65,536 行容量边界。ROG 执行 `just test -p codex-hepta-neuron`：**396 tests across 7 binaries，396 passed，0 skipped**；编译 10.40 秒，nextest 执行 7.221 秒。之后 scoped `just fix` 与 `just fmt` 均 exit 0。测试与整理后的文件身份分别保留，未宣称整理后又重跑测试。

该实现是有界精确重建。P≤256、N≤65,536、D≤65（含 bias）、K≤16，保守时间 O(P(D²+DK)+PN log N)，结果常驻空间 O((P+1)(D²+DK)+N)。它没有提供常量时间删除、跨 generation 复用或完整模型遗忘；若 encoder／prior 已含退出来源影响，删除 readout 分块仍不能移除该历史影响。

调用者必须将预期父摘要检查与持久 CURRENT 更新放入 owner 原子提交。纯值对象的 `revise` 本身不是进程间持久 CAS。

## 8. 实验：保留负结果，继续定位原因

### 8.1 原有自然文本比较

下表是 ce99 已保留实验，不是本轮重新训练。四种子、32 维两层 HCSN、256-byte 预测；各 neural arm 51,200 次训练暴露；测试目标 23,638。任务、函数类和历史选择过程限制其外推范围。

| 方法 | 测试 Brier ↓ | 测试 NLL ↓ | 准确率 ↑ | 训练＋验证秒数 ↓ |
| --- | ---: | ---: | ---: | ---: |
| 冻结随机特征＋零 BP ridge | 0.815745 | 2.874576 | 32.314% | 3.615314 |
| BP Brier | 0.782557 | 2.625358 | 36.296% | 7.667174 |
| BP CE | 0.795207 | 2.432912 | 34.354% | 7.131104 |
| 曝光匹配 bigram | 0.791632 | 2.318031 | 34.102% | 0.075633 |
| 全训练数据 bigram | 0.789364 | 2.289403 | 34.161% | 0.080405 |

前四行是四种子均值；全训练数据 bigram 是一份共用拟合结果。ridge 的速度优势未转成质量优势，时间也不是全系统能耗／通信成本。冻结与可训练表示、投影概率与 softmax 都不同，因此也不是纯优化器优劣实验。原书已参与研究，不再冒充新盲测。

### 8.2 本轮原始统计诊断

从原采集包按 SHA 恢复四个 NPZ，保留在 [retained statistics manifest](diagnostics/retained_statistics/MANIFEST.json)。没有重新生成 hidden。新代码用中心化／标准化特征分解求无正则仿射平方残差，再用未标准化稠密求解交叉核查。

| 种子 | 无正则仿射数值最小残差 | 原 ridge 训练 surrogate | 两者差 |
| ---: | ---: | ---: | ---: |
| 2941 | 0.826999615282529 | 0.826999615286720 | 4.1914e−12 |
| 2942 | 0.831617672321546 | 0.831617672326645 | 5.0983e−12 |
| 2943 | 0.831819614721230 | 0.831819614727983 | 6.7538e−12 |
| 2944 | 0.824027941553596 | 0.824027941559819 | 6.2232e−12 |

32 个中心化方向均远离截断阈值而被保留，两算法残差只差约 1.11e−16。同一固定表示和平方目标几乎没有剩余线性优化收益。只有二阶矩，尚不能分辨“信息已丢失”还是“信息存在但当前仿射头不可读出，可能需要非线性读出”。

这些数值不是概率 Brier、softmax、测试风险或总体 Bayes 风险下界。新检查保留严格反例：某数据的 raw affine 最小残差 1/9，另一 affine 分数经过单纯形投影后 Brier 为 0。线性原始分数界不能直接跨过非线性概率映射。

### 8.3 表示更细不自动泛化更好

同 SHA 文本、冻结 parser、相同训练／验证目标，固定因果历史长度 1、2、4、8，全部报告：

| 历史字节 | 训练经验 oracle Brier | 训练拟合后验证 Brier | 验证 NLL | 验证历史覆盖 |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0.798177 | 0.794129 | 2.328929 | 99.977% |
| 2 | 0.671322 | 0.703634 | 2.055159 | 99.484% |
| 4 | 0.404299 | 0.694094 | 2.383758 | 88.302% |
| 8 | 0.134221 | 0.809677 | 2.675523 | 40.789% |

长度 8 的训练单例占比 53.201%，oracle 降最多，实际验证 Brier 反而更差。经验 oracle 使用所在 split 标签，不是训练后预测成绩。实际预测频次和回退只拟合训练数据，XI–XII 未在新诊断评分。104,061 个训练目标、最高 68,609 个历史项，与原 HCSN 暴露和参数预算不同，不能宣称同预算击败 BP。

新诊断的 8 项独立代数／数据契约检查通过。另一审阅代理核对了原矩方向、来源 SHA、目标因果性、阈值和结论边界，未发现实质缺陷。[理论](diagnostics/THEORY_ZH.md)、[结果](diagnostics/RESULTS_ZH.md)、[检查回执](diagnostics/VERIFICATION.json)完整保留。

## 9. Neural Circuit、七类细胞与组织形成

Cell 首先通过明确的消息／张量契约连接：类型、坐标、精度、尺度、时间／事件身份、generation、状态所有权和预算。同 encoder 域可共享 artifact、合并统计；异域需要显式 adapter 或接口级组合。相同维度不等于相同语义。

保留现有七类分工即可启动：PERC 表示，MEM 受限状态／回放，PRED 预测／反事实，CTRL 策略／路由／预算，ACT 动作契约，VERIFY 结果检查／独立评价，LEARN 统计／候选／更新。干细胞应是可参数化并分化的最小运行契约与可塑性内核。真实分化至少要有不同状态、权限、训练目标和可观察功能，不能只是同一模型换七个名称。

连接先采用局部候选、top-k 稀疏路由、批处理、共享编码和 co-location。新增边需在冻结后的独立评价中，计入质量、延迟、通信和记忆成本后仍有净收益。新增成功与新增失败同时统计，检查任务群体和撤回后的负迁移。

若第 k 与 k+1 个路由 logit 间隔 γ，各 logit 扰动至多 η，γ>2η 足以保持该输入的 top-k 集合。这不是所有未来输入的全局保证。带环电路还需共同收缩包络或其他已证明结构，单个 cell 稳定不直接推出整个异步网络稳定。

“组织形成”宜用持续功能分工、稀疏连接社区、跨任务组合收益、故障／撤回后恢复、以及原教师离线后的表现定义。图上出现社区、cell 数增长、局部 loss 下降是中间现象。foundation model 还需证明新任务迁移、多模态语义、长期学习和组合泛化。

仅凭有限教师轨迹，也无法保证恢复教师所有能力：两个教师可以在已观察轨迹上完全相同，在未观察状态上行为不同；观察数据无法区分二者。因此需要覆盖设计、学生实际 rollout 和独立新任务，而不是把“综合所有大模型长处”写成已有定理。

## 10. HIA 的具体作用

HIA 有用的部分是低开销、可约束的执行层：固定点统计累积、小矩阵更新、事件驱动 HCSN 前向、路由和状态搬运、候选／当前代际隔离及设备机器计划。语义基线、输入范围、溢出策略、ABI 与资源边界要一起验证，并记录真实延迟、能耗和传输成本。

已有 checked-shift／u128 研究属于明确有界 profile，不能自动扩展为所有生产 profile 已接入。本轮测试通过的是 Rust native Cell 实现，没有宣称完成整个 HIA 重写或异构 NPU 部署。

HIA 不改变统计独立性、信息不足、非线性逆问题或全局归因难度。它可以改善已明确算法的执行，成为安全组合和机器计划优化载体；语言本身不能证明泛化或 training advantage。通信量仍主要由算法和拓扑决定。

## 11. 剩余 blocker 与闭合条件

| 优先级 | 未闭合内容 | 闭合所需证据 |
| --- | --- | --- |
| P0 | 普通入口到实际 Cell 使用 | 具体 provider／CellUpdatePort；授权轨迹→统计→冻结→独立评估→owner→冷加载→实际执行；失败和撤回可回放 |
| P0 | 跨 generation 持续学习 | 分离观测身份与优化目标；处理新 prior、encoder 变化和旧统计；g→g+1→g+2 后仍能撤回并拒绝重复奖励 |
| P0 | 独立 useful work | 未参与训练／选择的新来源组，候选冻结、暴露消耗和完整成本；NoGain 不冒充贡献 |
| P0 | 本次代码正式整合 | 组件发布后走现有 integration 源码审查及适用验证；推送不代替 main／生产接纳 |
| P1 | 表示学习替代方案 | 同特征同损失的直接解／梯度头先对齐，再分开比较 encoder、读出、校准；相同曝光与选择预算 |
| P1 | 多教师迁移 | 明确可观察接口、冲突策略和学生 rollout；评估新状态分布 |
| P1 | Circuit 生长 | 搜索成本入账、独立净收益、负迁移／路由稳定和循环终止界、规模扩张曲线 |
| P1 | 撤回长期影响 | 区分 readout 撤出、prior／encoder 影响与重建承诺；持续 lineage、owner 原子提交 |
| P1 | 硬件优势 | HIA 对照同语义 native／成熟矩阵实现；CPU/GPU/NPU、延迟、能耗、通信、驻留完整记录 |
| P2 | 新 foundation model | 新任务组合、多模态迁移、长期学习、教师离线能力，以及用户／资源增长曲线 |

下一项高信息量实验是成组消融：A 冻结特征＋直接头；B 同特征同损失的梯度头；C 明确增加因果输入／非线性读出的直接编辑；D 可训练 encoder＋同读出目标。统一数据可见性、候选选择和成本，事先固定新来源组和主指标。A/B 定位求解，A/C 定位表示／函数类，C/D 才回答更广的 BP 替代问题；所有失败都保留。

## 12. 交付与复现边界

本轮完成来源统计窗口、评估分区隔离修复、四份原始矩独立诊断、因果历史对照及持续目标／电路条件整理。 最新主线复核又补齐原 95 项离线校验控制的完整回归（95/95），并完成两个 HCSN 有理数边界检查；来源和结果在附录分别保留。没有启动定时续研任务，也没有用长后台训练代替推导。临时本地环境曾丢失；当前代码和诊断恢复后已实际重新运行，丢失的旧日志没有伪造补写。

测试和研究结果只证明各自明确的组件行为，不是全部长期 blocker 已闭合，也不是已完成 20 小时连续工作。GitHub 发布结果以最终远端回读身份为准。

## 一手文献与实现

1. [RLSEdit，IJCAI 2026](https://ijcai.org/proceedings/2026/265)；[官方目标代码](https://github.com/Euphoria040201/RLSEdit/blob/main/RLSEdit/compute_z.py)，读取 Git blob `23a80e5f7ca8d0f328ce324ed6f5b0141ff39275`。
2. [M-ORE，ICML 2026](https://proceedings.mlr.press/v306/li26ji.html)。
3. [LocFT-BF，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html)。
4. [MoEEdit，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/da8abfd153886b745278b40b5df0be93-Abstract-Conference.html)。
5. [Modular SkillPacks，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/32ebb6b560ee58abbdae834e5f37cb5d-Abstract-Conference.html)。
6. [Factored Gossip DiLoCo，ICML 2026](https://proceedings.mlr.press/v306/hewa-koneputugodage26a.html)。
7. [Agent Lightning v1.0 官方说明，2026-10-07](https://www.microsoft.com/en-us/research/blog/agent-lightning-v1-0-a-3500-line-lightweight-agentic-rl-framework-for-training-agents-with-real-harnesses/)。真实 harness 接入是有用对照；其后端仍是 RL 路线，不证明去中心化零 BP 已完成。
8. [DAgger，AISTATS 2011](https://proceedings.mlr.press/v15/ross11a.html)。模仿后的学生改变状态分布，需要实际 rollout 与分布偏移评估。

外部文献提供可核验比较对象。Hepta/Chain 实现状态、数值诊断和建议分别依据源码、保留数据和明确推导，没有把论文结论直接移植成项目完成度。
