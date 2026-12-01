# Hepta / Trillionnium：持续审计、实际修复与训练系统可行性

记录时间：2026-12-01 05:33:09 UTC。后续执行结果以同目录追加的 checkpoint 为准。

后续汇总：[当前完整研究与实现结论](CURRENT_FINDINGS.zh-CN.md)、[当前检查点](CHECKPOINT_CURRENT.json)。本页原时间点与失败记录保留。

## 1. 结论与当前状态

**可以构建一个通过获准的 Agent 交互训练本地 Cell、跨节点共享经过验证的能力、逐步学习路由与模块组织的系统。但两个仓库目前没有证明：用户越多，系统必然越强；已有权重编辑能普遍替代 BP；或一个独立的新 foundation model 已经形成。** 这些是不同层级的目标，需要分别验收。

本轮不仅检查文档，还保留原始失败、修改实际源码、提交独立 PR，并执行了一个事前发布身份的独立终测。最关键的新模型结果是**负结果**：固定校准路由器答对 1,564/1,902 个新任务样本，却让 61 个原本正确的旧任务变错，违反预先冻结的零回退门。完整预测、输入、成本和控制已发布；该池已消耗，不能调参后再次作为未见终测。[终测结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/918f45490bfa6cf87964d187f7e5481fa70c19f0/qualification/dense-calibrated-router-results-20261201/FINAL_RESULT.zh-CN.md)

工程进展也是真实的：回滚不变量有原实现失败与修复后原生通过；Chain 的重复任务/重复输入分母检查已加入实际评测器，新版本原生付费与拒绝路径、成对评测及成本检查已有通过记录。与此同时，主线整合、当前必需检查、真实外部用户数据、独立未来收益和组织学习仍有明确缺口。局部通过不能替换系统验收。[#7780](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7780)、[Chain #1053](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1053)、[Chain #1054](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1054)

### 审计对象及覆盖边界

| 对象 | 固定主线版本 | 实际覆盖 |
| --- | --- | --- |
| hepta-private-ci | `a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4` | 完整树清点 11,268 blobs、119,374,052 bytes；Hepta 路径下 1,161 个 Rust 文件。对输入、Cell、可塑性、候选、Circuit、进程与证据路径做源码审阅及定向运行 |
| Trillionnium-Chain | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 完整树清点 41,834 blobs，其中 36,222 个证据文件；审阅实际计量、评测、付款/拒绝路径及主线成熟度，分别跟踪新候选 |
| 开放研究与修复分支 | 每项分别记录精确 SHA | 不将开放 PR、资格 fixture、Python 实验或 source-only 协议当作已部署 main 能力 |

全量树清点不意味着每一条源码路径、每个异步交错或全部 53,102 个 blobs 都已经获得人工语义证明。实际深审及运行证据按 blocker 保存；未覆盖项保持开放。主线清单的每个文件可由上述不可变提交重建。[Hepta inventory](HEPTA_MAIN_INVENTORY.json)、[Chain ownership inventory](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/portability-inventory-v1.json)

## 2. 仓库中的“神经”结构究竟做了什么

### 2.1 Neuron 状态更新、可塑性建议和训练权重必须分清

主线 `hepta-neuron::step` 的状态更新是定点指数平滑，形式为

\[
s_t=\rho s_{t-1}+(1-\rho)x_t.
\]

状态随输入变化，不等于权重已经从任务损失学会新能力。`sparse_tick` 增加稀疏激活、抑制、活动率/阈值适应和资格迹；`accumulate_plasticity` 对资格迹及调制信号做分组投影、乘积、裁剪，形成有界更新建议。后者没有求 Gram/RHS，也没有在该函数中安装模型权重。[step](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-neuron/src/lib.rs)、[sparse](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-neuron/src/sparse.rs)、[plasticity](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-neuron/src/plasticity.rs)

`generator_v3` 将信号映射成有界候选更新，限制相对范数；这保护数值和更新范围，但“小更新”并不逻辑蕴含“不遗忘”。资格迹乘奖励也不自动等于跨多个 Cell 的正确梯度或反事实信用分配。当前 HCSN 候选发布接口明确要求 `TaskLossBackpropagation`，不能把另一种更新规则的收据改名后通过同一语义门。[generator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-plasticity/src/generator_v3.rs)、[HCSN handoff](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs)

这并不削弱现有实现的价值：确定的状态转移、显式限额、固定点舍入、谱系和候选发布，都是可复验训练系统的基础。但“结构类似神经算子”仍不足以推出它已具备通用的算子学习能力。这里必须进一步指出哪些参数真正被数据改变、任务误差如何影响它们、模型能表示什么函数、以及新能力如何在未见任务上体现。

### 2.2 Cell 的固定特征读出适合无 BP 更新

如果 Cell 的编码器固定为 \(\phi(x)\)，其读出为 \(W\phi(x)\)，带正则的平方损失可以通过

\[
G=\sum_i\phi_i\phi_i^T,\qquad B=\sum_i y_i\phi_i^T,
\qquad W=B(G+\lambda I)^{-1}
\]

求解；实际实现应采用稳定求解器，通常不显式求逆。增量更新可以维护充分统计量，或采用 RLS 的秩一更新。这是**真实的无 BP 训练**，不是用命名伪装训练。原生 dense Cell 的 ridge、solver、artifact、owner 与冷加载候选正在走完整整合资格。[#7751](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7751)

它的边界也很清楚。如果现有特征无法区分新的概念，最优线性读出仍不能创造缺失的信息；若每个节点使用不同编码器、归一化、量化尺度或特征坐标，其 Gram/RHS 不能直接相加。改变共享编码器会使原统计量和下游 Cell 的含义失效，必须迁移或重新计算。

| 方法 | 一次样本更新的大致算术/状态规模 | 适合的问题 | 不能直接推出的结论 |
| --- | --- | --- | --- |
| 线性 SGD | 算术约 \(O(od)\)，参数 \(O(od)\) | 固定特征的低成本持续读出更新 | 需要多步收敛；不是所有方法都比它快 |
| RLS | 算术/统计状态约 \(O(d^2+od)\) | 维度可控、固定表示、流式平方损失 | 无反传不等于更小计算量 |
| 批量 ridge / Krylov | 取决于样本量、维数、条件数与求解容差 | 可聚合统计量、明确凸目标 | 小读出结果不能外推至全模型训练 |
| 局部权重编辑 | 取决于编辑子空间、约束及搜索过程 | 明确局部目标、已有表示 | 有限修改不能保证任意新任务或分布上的保持 |
| 编码器/全模型 BP | 取决于可训练层与序列/激活规模 | 需要学习新的表示和跨层信用 | 不能仅用一次迭代耗时评价达到同质量的总成本 |

这里 \(d\) 是特征维数，\(o\) 是输出维数；复杂度是数学分析，不是仓库实测时间。

### 2.3 Cell Split 的状态机已有价值，但真实组织执行还未接齐

主线存在有序、持久化的 Cell Split owner，要求 artifact、迁移、shadow child、独立选择、FinalUse、Supervisor fence、CNS 切换等真实适配器。其文档明确说明尚未安装到 canonical Agentd startup；当前实现 trait 的实例来自 `MockOwners` 测试。把这些 fixtures 当成线上组织形成会夸大成熟度。[Cell Split boundary](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md)

所以后续需要同时完成两件事：接通真实产品执行路径；学会何时分裂、合并、连接、迁移。只完成第一件事，会得到可控的模块管理系统；只有第二件事在独立任务上改善质量和成本，才能称为学习到的组织。

## 3. 一边使用其他 Agent，一边训练 Hepta：可以怎样实现

合适的最小目标是：在用户明确授权的范围内，记录外部 Agent 对用户可见的输入、动作、工具参数与返回、可观察结果；把这些转为稳定的训练事件；本地 Cell 产生影子预测和候选；独立未来任务比较真实效果；通过后才由产品 owner 接受。

这条路径不依赖获取其他模型隐藏的思维链或未提供的内部权重。对于闭源教师，主要可用信号是获准的输出、动作、工具交互和任务结果。轨迹中“教师采取了这个动作”只给出模仿目标，不自动证明该动作正确；没有结果验证的错误、幻觉和低效工具调用也会被模仿。

| 环节 | 必须保留的事实 | 当前证据与缺口 |
| --- | --- | --- |
| 采集 | owner、会话、来源、精确输入/输出、顺序、转换、授权范围和撤回 | native turn capture 有真实 Agentd + CLI + SSE fixture 通过；仍不是任意第三方 Agent 被动采集证明 |
| 表示 | tokenizer/encoder/归一化/量化/特征 schema 的版本及摘要 | 有共享 encoder/Cell 框架；未证明实际多教师语言轨迹经真实文本表示接入在线训练 |
| 更新 | 固定输入集合、预算、完整候选谱系和所有失败 | 有原生读出与候选边界；不能只保留最佳一次 |
| 评测 | 事前固定的未来窗口、同父模型、旧任务保持、效益与成本 | 当前独立 digits final 已失败；真实用户未来数据和广泛语言指标仍缺 |
| 采纳 | 活跃 owner、当前权限、代际 CAS、冷加载、回滚、实际调用 | 多项组件具备 fixture；主线完整组合与独立 FinalUse 尚未完成 |

native turn capture 的独立候选 #7763/#7775 给出了 104 个测试通过及真实 HTTP-SSE fixture 记录；它不在 #7751 的固定整合 source `343cbf...` 中，不能把两条分支的通过次数相加作为某一个统一版本的验收。[#7763](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7763)、[#7775](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7775)

用户数量增加，增加的是潜在数据、算力和任务多样性，也会增加重复数据、非独立反馈、分布偏移、网络开销和模型冲突。必须实际测量有效新信息、能力覆盖、迁移和保持，才能建立增长曲线。在线训练还需要把服务与候选更新隔离，使失败候选不直接降低正在使用的 Agent 的可靠性。

## 4. 高效 Neural Circuit 与自组织需要什么

### 4.1 先建立共同的计算接口

Cell 之间应交换具有类型与版本的紧凑特征/状态，并明确输入输出含义、量化尺度、batch layout、所有权、租约/代际和背压。仅让两个输出宽度相同的 Cell 相连，不能证明它们表示同一概念。模型参数、编码器与端口 schema 的身份必须共同参与兼容性判断。

网络费用也必须进入目标。若一条边每秒发送 \(f\) 次、每次 \(b\) 个样本、每个样本 \(d\) 个数、每个数 \(q\) bytes，其载荷下界约为 \(fbdq\) bytes/s，尚未包含协议、证明和重传。跨公网逐 token 串联许多小 Cell，容易让通信往返主导总延迟。频繁交互的子图应优先放在同一设备或低延迟域内，远程交互以可合并批次和较稀疏的边进行。

可行工程选择包括有界 top-k 路由、相同 operator 的 batching、相邻 Cell 融合、特征缓存、只传增量、明确 deadline 和背压。稀疏拓扑如果实际仍执行所有分支，只能支持功能分析，不能声称节约执行成本；此次 digits 原生诊断正是全部 head/encoder 均执行的情况。[终测原生 execution scope](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/918f45490bfa6cf87964d187f7e5481fa70c19f0/qualification/dense-calibrated-router-results-20261201/FINAL_RESULT.zh-CN.md)

### 4.2 让组织结构成为可检验的学习结果

路由/组织的目标可以同时包含任务损失、旧任务回退、激活算力、通信量、延迟和状态复杂度。例如

\[
J= L_{\rm new}+\alpha L_{\rm retention}
  +\beta C_{\rm compute}+\gamma C_{\rm network}
  +\delta C_{\rm latency}+\eta C_{\rm organization}.
\]

这只是设计目标，系数需要由实际产品约束事前确定。不能先手工指定最优图，再把图中数值更新称为结构自组织。应允许受限的新增/删除边、Cell 专门化、合并和迁移，并以任务分离、用户分离的后续任务判断是否值得保留。

最少要比较同信息、同预算的单模型、平面多专家、手工路由、学习路由和学习拓扑；进行切边、打乱输入、失活 Cell、替换特征等干预，并计入路由器自身成本。当前原生 A→Sparse→B 的因果连接已有受限证据，但同特征 flat baseline 更好；它支持“连接参与计算”，不支持“组织优于平面模型”。[既有审计证据索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae8814b46f82b05afd27493aaaa34d064083a26a/qualification/decentralized-training-audit-20261130/REPORT.zh-CN.md)

### 4.3 HIA 有明确用途，但不是学习定律

HIA 适合把已知 Cell/operator 的语义、数值域、buffer ABI 和执行边界固定下来，并为融合、批量执行、跨后端一致性与受限复验提供工具。它不能替代目标函数、信用分配、数据质量或表示学习。相同数学运算经另一种语言表达，不必然更快。

既有 64-feature HIA/Rust 组件已在两个实际环境完成受限数值/ABI 资格，观察到的结果没有建立相对 Rust 的训练时间优势。新的 #7777 Cauchy encoder freeze 利用像素格点与公共因子消除，把特定 i128 除法改写成 checked i64；这是一条具体的算术优化路径，而不是对所有输入的任意降精度。[#7736](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7736)、[#7777](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7777)

独立 draft [#7786](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7786) 已在 `a5e971e1...` 发布实际 Rust/HIA 数值与成本执行器，首轮资格 run `46583514258` 在数值执行前因格式门失败，原 artifact 已保留，实际 Rust/HIA 数值计算尚未开始；正在修正源码注入前后 edition 的 import 排序差异，原冻结 source 和数据范围没有改变。冻结的 763 forwards/implementation、48,832 feature words 和原拒绝控制是计划工作量，尚不可写成通过结果。#7772/#7783 的 backend/ELF custody 实际 CI 是另一层证据，不能替代该实验。[#7772](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7772)、[#7783](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7783)

## 5. 最新权重编辑能否取代 BP，获得时间优势

### 5.1 可以取代部分更新，不等于取代全部能力学习

局部编辑对已知输入键 \(k\) 和目标输出 \(v\)，可以构造使 \(Wk\) 接近 \(v\) 的低秩更新。若还要求对旧键矩阵 \(K\) 完全保持，需要满足 \(\Delta W K=0\)。当新键落在旧键已约束的子空间里，任意指定新输出可能与保持约束矛盾。这是表示与约束问题，不是换优化算法就能消失。

增加新 Cell、扩展表示、改变路由或接受明确的误差/保持折中，都可能提供新自由度，但它们分别需要成本和泛化验收。有限锚点上的保持也不等价于整个旧任务分布上的保持；本轮终测正给出了具体反例。

因此更现实的系统是：局部固定特征任务使用 ridge/RLS/低秩编辑；跨模型可兼容部分采用合并；新表示和长期跨层能力仍保留蒸馏或 BP 路径。算法选择由同质量、同保持、同信息条件下的总成本决定。

### 5.2 最近原始研究支持的范围

| 研究 | 对本项目有用的结论 | 不能外推的部分 |
| --- | --- | --- |
| [FWSP v2，2026-11-27](https://arxiv.org/pdf/2611.34612v2) | 展示前向统计与权重空间求解的多域合并；约 11 分钟的报告流程具有参考价值 | 同源、同架构教师及其预训练已提供；不是任意闭源教师轨迹产生新通用模型的总成本 |
| [WeightCode v2，2026-11-26](https://arxiv.org/html/2611.25476v2) | 可复用编辑程序可能摊薄后续适配成本 | 程序发现/安装要计价；已发布程序复播不等于独立发现，也不保证新组合任务 |
| [AgentArk v4，2026-11-19](https://arxiv.org/html/2602.03955v4) | 多教师轨迹可用于单模型蒸馏和能力学习 | 容量、教师数量和训练方式影响收益；更多教师没有单调提升保证，训练仍有实质成本 |
| [P²-MOPD v2，2026-11-05](https://arxiv.org/html/2611.03953v2) | 同时学习合并系数和学生参数，可超出固定合并方向限制 | 达到目标质量的总时间与每步耗时不同；不能只挑更快的一步比较 |
| [AgentConductor，ICML 2026](https://proceedings.mlr.press/v306/wang26fk.html) | 学习 DAG 编排可以改善受测任务的表现与通信开销 | 多 Agent 编排不自动等于一个独立基础模型，也不证明 Hepta 已自组织 |

这些文献是作者结果，本轮没有把它们记为本仓库复现。FWSP 所列公开代码地址的本轮访问未获得可复现代码；这只说明此次未取得代码，不能推断其在所有访问路径永久不存在。

### 5.3 本仓库已有速度数字应怎样解释

旧的固定小特征 digits 求解实验中，ridge 对 4,096 步 GD 的约 24.4× 数字不是对强 BP/迭代解法的一般优势。换用 CG/PCG，记录的 CPU 比例约为 1.287× / 1.260×，而且相同任务结果有旧任务保持损失。该实验只有 64 个固定特征、715 个参数，不能外推为 foundation-model 训练加速。[原始 Krylov 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa836fb4cc80df9f251db92d95a991a4744e91e4/qualification/public-digits-krylov-supplement-20261130/RESULTS.json)

如果发现编辑程序的成本为 \(C_d\)，一次应用成本为 \(C_a\)，相同质量的替代训练成本为 \(C_b\)，复用 \(N\) 次后比较的是

\[
C_d+N C_a \quad\hbox{与}\quad N C_b,
\]

并且双方都应包含教师获取、特征计算、失败搜索、冷启动、评测、通信和验证。不能在一侧省略预训练教师、已知最优程序或失败尝试，又把另一侧全部训练成本计入。没有这些对齐，所谓时间优势无法指导系统设计。

## 6. Proof-of-useful-work 必须证明三件不同的事

**确实执行了计算、这个计算产生了独立增益、该增益被真实消费者采用**，三者之间没有自动蕴含关系。

| 层级 | 合理的证明/证据 | 本轮状态 |
| --- | --- | --- |
| 执行关系 | 固定源码/模型/输入、确定算术关系、执行或争议复算、成本收据 | 原始 X/Y→Gram/RHS/yTy 的受限关系、owned-process 及 native 拒绝路径有证据 |
| 学习增益 | 未见未来任务、同父比较、旧任务保持、所有候选和成本、独立结果 | 当前主终测失败；真实未来任务增益仍未建立 |
| 实际使用价值 | 活跃且独立的消费者、真实部署/调用、FinalUse、付费与撤回 | 没有由本次通过记录建立；发展付款不能替代 |

Chain #1053 修复了评测器允许重复任务 ID 或重复有效输入扩大分母的问题。原档案中同一预测被重复记入即可使 delta 增加；本轮四个回归在旧实现全部失败、修复后通过。这个反例证明的是评测计数缺口，并不声称伪造了链交易或直接领取了奖励。[#1053](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1053)

owned-process/CPU 收据说明特定受控执行环境中的计量链路，不等同于开放网络中不信任主机的物理 CPU 证明。确定性重放、冗余、可信执行或争议协议都有各自信任假设与成本；例如 [Verde](https://arxiv.org/html/2502.19405v1) 的结果依赖至少一个诚实委托执行者，其执行正确性机制也不证明任务对消费者有用。

奖励应绑定独立增量价值和真实使用，显式扣除教师、训练、验证、服务及通信成本，并防止重复任务、同一控制方互相制造使用、评测集泄漏和失败选择性隐藏。对于无法客观判分的开放文本任务，系统还需要承认独立评估的不确定性，不能把哈希或签名本身解释为正确性。

主线移植清单仍为 `runtime_implemented=false`；M00–M17 的真实产品整合与独立验收不能由本轮几个候选的通过推断完成。现有开发路线记录 `NoGain`、消费者使用 false、学习 bonus false、chain work 0；这些字段应继续反映实际意义。[主线 inventory](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/portability-inventory-v1.json)

## 7. 本轮实际推进的修复与执行

### 7.1 回滚不变量与 Windows gate

[#7780](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7780) 对候选转换先验证 successor，再提交状态；ledger 在私有副本上调用同一 API，使拒绝不消耗证据、恢复历史不接受缺少回滚依据的状态。相同五个新回归在原实现 1 通过/4 失败；修复后原 crate 131 通过/1 个已有 crash-child skip，随后完成 fix/fmt。

原完整 CI 又发现一个原有 Windows exec-server 测试失败：251/252 通过，失败是固定睡眠后立即复用仍在保留期清理任务中的进程 ID。本轮追加 `f52ae8d...`，保留原 100ms 上限，用真实 read 接口观察 eviction，再执行原真实 ID 复用断言，未修改生产清理行为。新 epoch 的完整 Windows shard 3 已成功，原 exec-server unit target 实际 `PASSED in 21.6s`；成功日志没有逐项列出通过的方法，本文不据此虚构一个新的逐方法计数。macOS ARM gate 已通过，剩余 macOS Intel Bazel gate 尚在运行。[原失败与修复解释](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f52ae8d0cb18f6323453da8dba517f33a65427c2/qualification/exec-server-retention-wait-20261201-fadf/AUDIT_RESULT.md)、[新实际 job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46578663825/job/142407778092)

### 7.2 Circuit 完成重放

[#7784](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7784) 让相同已持久化完成记录在终态/租约到期后仍可只读重放，先保留当前完整 fence 检查，新写入继续走原授权门，冲突完成仍拒绝。

第一次原 CI 已真实得到 baseline 三项中 1 通过/2 个预期 `StaleFence` 失败，但资格脚本没有取得要求的 fresh JUnit。实际原因是 local profile 未显式开启报告，以及 reader 错把 Cargo 目录当成 Nextest workspace store。`ef3b0b23...` 已修正报告配置/路径、helper 的 Clippy `expect_used` 和真实 rustfmt 差异，保留原 fresh XML、测试数量及失败内容门；新完整资格 run `46580796128` 已通过：baseline 1 pass/2 个预期失败、candidate 全 crate 122 pass/0 skip；原 fresh JUnit、九项来源摘要、四轮源码快照和完整 artifact 已独立读回，fix/fmt 退出 0 且源码无变化。[完整原始结果](circuit-replay/ORIGINAL_RESULTS.json)、[独立读回](circuit-replay/READBACK.json)。原本地 build 因 executor 更换失联，结果仍为 UNKNOWN，不计通过。过期 Claimed 节点的恢复和真实 effect 绑定仍是不同缺口，不能靠完成重放修复一并宣称关闭。

### 7.3 Native Cell 的两平台清理

原 #7776 run `46568550714` 对同一 `343cbf...` Rust subject 实际得到 Ubuntu 814、macOS 815 项通过，均 6 skip；fix/fmt 无源码变动，但两个整个 job 都因最后删除只读 release 目录而失败。Python controls 的旧 `tee` pipeline 还掩盖了错误。

[#7785](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7785) 只在 owned temporary root 内修复目录 owner write/search 权限，不 chmod 普通文件，不修改原 Rust 产品或执行范围；8 个同样的真实文件系统控制由旧实现 7 pass/1 error 变为修复后 8 pass/0 skip，pipeline 保留真实退出码。第一个新 wrapper run `46579175622` 已在 Ubuntu、macOS 整体成功：分别 814/815 native pass、各 6 个原有 skip，两边 8 cleanup controls 全过且 root 实际已删除；每边 360 个来源摘要与原提交逐一相符，fix/fmt 后源码不变。[两平台完整读回](../native-cell-canonical-tmp-cleanup-20261201-fadf/results-46579175622/READBACK.json)。随后 `cf0ea0e8...` 用锁定 Prettier 仅修复六个继承工作流的 23 处引号，全文 YAML 语义一致，新 epoch 已在原不取消的并发组中启动，两平台仍在运行。原 job 保持 failed，当前 Python 控制通过不替代完整 native 运行。

### 7.4 Chain 的两个独立修复

[#1053](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1053) head `48ead95f...` 加入重复 task/input 拒绝；[#1054](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1054) head `ad2732aa...` 补齐实际所需原 archive 的 sparse checkout/触发路径，并把 owned controls 的预期数量纠正为已存在的 27 项。

新原生 run `46576378227` 的实际付费/原始计量/拒绝路径通过；成对评测 run `46576584035` 的 135 engineering + 67 PFT 方法通过；owned-process run `46576583996` 八项工作通过。广域检查仍有七项失败快照，包括历史 pressure artifact 缺失、from-zero 业务确认目标和 CodeQL 导出期限；不能用另一份实验替换原始 artifact 或把后来方法测试通过当成整个 lane 成功。完整原 ZIP、15 份原始日志与主线 false 状态已固定到 [5e46d72 的完整读回](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5e46d72b33532aada6623ab522f4d270c3c5082e/evidence/paired-qualification-20261201-fadf/README.md)。当前仍是候选整合，不是主线/生产激活。

### 7.5 原压力下确认目标真实失败

对原 cross-arch x64 archive 的读回表明，五个原命名 Rust tests 全通过、host errors 为空，随后原验收器拒绝 `CONFIRMATION_TARGET`。固定 4 秒窗口内，无压力阶段 1 笔交易获得六次 depth/work 确认，延迟 2,860,813,096ns；16-worker 压力阶段完成 482 次无效调用，却没有一笔完成确认。`invariant_target_met=true`、无攻击被接受、receiver 为有效诚实前缀，与 `finite_target_met=false` 同时成立。

这是实际业务目标没有达到，不是缺少 systemd 或 namespace 的设施推断。它还是同主机、同 operator 的受控实验，不是独立开放网络验收。当前正定位 history importer 和排队瓶颈，没有增加原 4 秒期限或降低确认要求。[原 archive 的绑定读回](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5e46d72b33532aada6623ab522f4d270c3c5082e/evidence/paired-qualification-20261201-fadf/FROM_ZERO_X64_READBACK.json)

### 7.6 格式触发的旧研究运行不增加独立科学证据

六个工作流的机械格式变化按原规则自动触发了旧 retention run `46581951925`。它已完成，两个原开发选择均为 `no_eligible_candidate`，没有 native final 评分；原脚本仍下载并读取了同一个 UCI raw 文件以检查摘要。这是重复的旧开发流程，不是新的独立终测或新候选成功。池仍保持已消耗状态。本次没有从该重复运行选择任何新参数。[实际运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46581951925)

## 8. 剩余 blocker 与验收方式

机器可读状态见 [BLOCKERS.json](BLOCKERS.json)。`closed-component` 只表示边界明确的小组件证据完整，不表示整个 topic 或原目标已完成。

| ID | 当前判断 | 尚缺的具体验收 |
| --- | --- | --- |
| B01 输入授权与真实轨迹 | open | 真正外部 Agent 可见轨迹、完整转换/撤回链、真实文本表示和训练同意；fixture 不能代替 |
| B02 原生 Cell 闭环 | in-progress | 原 wrapper 已两平台通过；当前格式 epoch、required gates、统一 source 与主线整合、真实 owner 端到端调用 |
| B03 持续质量 | open，最新 final 失败 | 新研究 epoch 的独立数据、预定保持与新任务门同时通过；本池不可再当未见数据 |
| B04 学习组织 | open | 在独立任务上学出结构；干预及同质量/算力/延迟的 flat、router、ensemble 对照 |
| B05 HIA 计算边界 | closed-component / 延伸进行中 | 已有受限 ABI 组件；新 Cauchy 首轮在数值前格式门失败，修复准备中；尚无数值与完整成本结果，训练优势未建立 |
| B06 BP 替代及时间 | open | 强基线、同信息/容量/保持/质量、完整发现与复用成本、独立复现 |
| B07 原始充分统计量 | closed-component | 数学关系已过；仍缺真实输入来源、标签正确性与价值证明 |
| B08 owned-process 开发成本 | closed-component | 已过受控成本路径；不是开放网络物理工作或收益证明 |
| B09 native 付费验证 | in-progress | 新候选路径已过；剩余整合门、同候选/消费者/使用/付款绑定及完整主线验收 |
| B10 独立未来使用 | open | 未见未来任务、独立消费者、Adopt/FinalUse、实际收益减完整成本 |
| B11 开放网络与恢复 | open | 原发布计划的独立部署、对手/恢复/共识验收；不能由单机控制推断 |
| B12 新 foundation model | open | 不在线依赖外部教师的广泛泛化、真实规模曲线与单教师/公平集成基线 |
| B13 仓库与整合 gates | in-progress | 当前 Windows/Circuit/TMP 原门、历史缺失 artifact 的诚实处理、exact-source 整合 |

## 9. 下一段工作的顺序

当前继续并发完成已识别代码问题和原资格运行：Circuit 报告路径/配置与 lint、Windows 等待条件、TMP 清理、Chain 原始结果持久化和剩余整合检查。HIA 数值实验使用原冻结训练前缀与合成输入推进，不接触已消耗终测做优化。

之后应把真实 authorized trajectory → text encoder → native Cell update → 冷加载/影子预测 → 独立未来比较接在同一精确源码上，再评估多用户/多教师。每一步保存全部候选、失败与完整成本。组织学习与独立模型能力需要新的任务数据和实测，不能仅靠继续增加收据字段获得。

本文保留当前未闭合状态，不创建或依赖每小时续研任务，也不把未来承诺记成已完成执行。主线、部署、采纳、奖励和共识权限状态应由真实证据驱动。
