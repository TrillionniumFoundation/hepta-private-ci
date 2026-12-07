# Hepta 去中心化持续训练：固定提交审计、推导与实跑记录

报告时点：2026-12-06 美东时间夜间。持续推进中的原始结果、失败尝试和候选代码均按提交保存；本文件不把尚未执行的步骤计为已完成。

## 核心判断

可以继续建设“授权轨迹进入本地 Cell、生成候选更新、通过独立任务检验、形成可复用 Circuit、为有用增量结算”的系统。现有代码已经有若干真实的原生部件，本次也补出了可运行的数值更新和父本读取。

用户数量、Cell 数量、回路数量增加，并不自动保证模型能力增加。最终的 foundation model 验收应是：用自己的参数与表示，在外部 teacher 不参与推理时完成广泛未见任务，并在固定训练/通信/验证成本口径下显示规模收益。当前两仓和现有实验尚未提供这一证据。

固定表示上的线性 head 已能使用闭式或递推更新。本次给出了保持条件数/残差门槛的独立数值实现，15/65 维测试中观察到约 1.72/3.98 倍数值流程加速。真实 Cell 的一条小样本记录同时表明，父本权限/当前性/持久化围栏耗时远大于求解器。因此“局部不做 BP”与“系统训练整体更快”需要分别测量。

## 1. 审计版本与覆盖方式

审计同时检查了 main、近期原生集成分支、研究分支和 Chain 配套分支；所有结论固定到明确版本。

| 对象 | 固定版本 |
|---|---|
| Hepta main 初始审计头 | `494689d10dde0883f9140b9ed6c42f1c97833fac` |
| Hepta 最新原生 operator 审计基线 | `19abea1ce8eada2716361c87f8113f1af3b7c227` |
| 既有连续训练研究与实验基线 | `2f5f76f7d1acc38b8ebd408b25da8241c8e51673` |
| Chain main 初始审计头 | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` |
| Chain 最新 composed guards 基线 | `4023a05c180a9913d6fe99de18db20a387019e39` |
| 本次 Chain 冻结输入修复 | `70cc862b073defb1e3e252f0c3420abe3ca11b81` |
| 本次已验证的 published-parent 读取 | `087a70aac5b91e2ccd0b03f44f90a06ce812be06` |

完整路径/分支盘点与源码审查是不同层次。Chain 初始 main 有 41,834 个文件，其中 36,222 个属于 evidence；本次保留了 152 个分支头的清单。枚举这些路径不意味着每一份历史证据都重新执行，也不意味着全部第三方代码已经获得逐行安全证明。深审集中在用户目标实际经过的数值 Cell、训练身份、Memory Replay、CURRENT、publication、代际继承、Circuit 评估、贡献归属和结算路径；新的验证均标明具体目标与来源。

当前可审查提交：

- [Chain 冻结输入修复 PR #1071](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1071)
- [数值更新、严格证书和 HCSN 误差合同 PR #8069](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8069)
- [受检 published-parent 读取 PR #8070](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8070)

这些是候选分支的工作，未据此修改 main 的生产资格或共识标志。

## 2. 当前部件实际上能做什么

### 2.1 Hepta 原生训练链路

近期分支已有真实的合成 Memory capture、数值 ModelUpdate、严格 journal 冷恢复、Artifact publication 及受检 shadow 读取。不能再笼统说“没有原生路径”。

但当前 operator 使用的是小型结构化 head：14 个输入特征、2 个动作，以及另行保留/处理的 value 和 uncertainty 通道；常用 capture 数据集为有限的 2–16 行。其下层 ridge/统计量 API 另有最多 256 行、64 个非 bias 特征的边界。这些不同容量不能混为“已有通用文本模型”。

`operator_runtime_owners.rs::new_operator_parent` 仍为每批创建 generation 1、零权重和固定 bias 的父本。重复运行多个批次不会自动累积为同一个持续学习模型。

本次补出的 `with_current_parent` 确实能在当前来源和 Artifact 仍有效时，读取同一份已发布 generation 2 参数，在原始 journal/独立 witness/Artifact owner 冷恢复后做出 generation 3 数值产物。回归 1/1 通过，实际祖先撤回和 postcheck 时钟失败均按原合同拒绝继续使用。

第二批纯数值结果仍没有自己的 ModelUpdate/journal/publication 权限。本次进一步定位到其确切原因：旧数据与新数据绑定不同的 Replay purpose 和 [from,to] 代次；旧 Memory callback 持有 Current mutex 与 SQLite writer，不能直接在其中异步重入新 owner。正在单独实现有限双 purpose join，再接新批次正式训练。CLI 的完整恢复/发布入口仍需后续接线。

[完整原生回归及失败记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/087a70aac5b91e2ccd0b03f44f90a06ce812be06/qualification/cell_parent_continuity_20261207_5ff3)

### 2.2 两仓的 Cell 不是同一种对象

Chain 的 `VerifiedCell` 对应 `pon-cell-stateful-native-int257-v1`：257 维、3 类、整数状态及相应 step/momentum 规则。其 `model_source_composition_v6` 又消费另一整数模型族。

Hepta 的 `cell-head-affine-q24-v1` 发布物有自己的 encoder digest、动作顺序、head digest、Q24 参数和代际关系。不能把它直接改名成前两者，也不能凭“同样叫 Cell”取得 Chain 验证或奖励资格。

本次正在补独立 data-only Rust reader，用真实 Hepta 原始发布 bytes 重算 head/encoder/action binding 及整数输出。其候选 `662f1fc5fa1b28ed14007e3ea9eacbb4766282e6` 仍须以最终 Linux 原生执行记录判断；初始保存时明确标为未执行。它不进入 Node intake、VerifiedCell、ModelUpdate 或结算。

### 2.3 PoUW 边界

Chain 的 operation/budget/reconcile 与重复结算防护已有实现。实际任务质量、当前来源许可、模型采用和共识资格仍是独立义务。

当前配置保留 `active_consensus_implementation=null`、`work_profile_qualified=false`、`production_candidate=false`。joint-consensus qualification 仍列出 13 项开放义务，包括对手信用尾界、完整资源成本、动态参与、共同初态、chain growth/quality/common prefix、lifetime composition 和 native-to-model 对应；lifetime failure bound 仍为空。小型模型读取或数值回归不能填补这些证明。

## 3. 已修复的真实冻结输入缺陷

Chain 原来使用 Python `==` 比较已冻结的 parent、candidate、retention 和 timeout。Python 会把 true/1、1/1.0 等判为相等，而既有 canonical JSON 身份和评分会区分它们。

两个生产校验入口现在统一比较已有 canonical 表示，同时保留 JSON 对象键顺序无关性。新增六个测试方法在原父实现产生 19 个预期断言失败；修复后相关 suite 117/117 通过、无跳过。preflight、diff check 通过，14 个发布文件与实测字节逐一回读一致。

这闭合的是冻结评估字段身份的一致性缺陷。它不是一次已成功执行的生产支付攻击证明，也没有新增任何奖励权限。

[修复、原始红绿日志和来源身份](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/70cc862b073defb1e3e252f0c3420abe3ca11b81/evidence/pouw-frozen-json-20261207-5ff3)

## 4. 用户轨迹如何变成持续学习

### 4.1 训练对象应是可观察、可验证的决策

训练事件至少应绑定：用户可授权的 observation/context、可见动作或工具调用、工具结果、最终验收、策略/模型版本、任务边界、来源与使用范围。不能假设能取得其他产品不可见的内部推理轨迹。

Teacher 轨迹先用于起步；学生随后必须在自己的状态分布上运行，收集失败和纠正。仅模仿 teacher 成功路径会漏掉学生自己进入的错误状态。DAgger 的工作明确研究这种分布偏移；近期 on-policy distillation 也继续处理教师/学生分布及熵差异。

[DAgger 原论文](https://proceedings.mlr.press/v15/ross11a.html)；[Entropy-Aware On-Policy Distillation，ICML 2026](https://proceedings.mlr.press/v306/jin26e.html)

Agent Lightning v1.0 的近期工作把执行 harness 与训练后台分开，并使用实际执行期间的请求/响应和训练接口对接。它提供可借鉴的工程分层，不证明 Hepta 的本地 Cell 已经继承任意商业 agent 的能力。

[Microsoft 作者页面](https://www.microsoft.com/en-us/research/publication/agent-lightning-v1-0-towards-harnessed-agentic-rl/)

### 4.2 建议的最小闭环

1. 本地收集带 scope/版本的可见事件；完成去重、字段规范化和可用性检查。
2. 使用当前 published parent 和新批次单独授权，产生候选更新；记录被拒绝、失败或未采用的成本。
3. 在学生自己的 rollout 上收集纠正；development 数据用于选择，冻结后再运行新任务。
4. 以实际收益和 retention 判定采用；发布统一版本、表示 ABI 和来源依赖。
5. 在下一批真正使用该已发布版本；冷恢复、撤回、超时及崩溃都不能偷偷重置父本。
6. 独立消费有用工作收据；模型 bytes、使用权限、效用与结算不可由同一个任意布尔字段互相代替。

这些步骤的输出应能从前一层真实输入追溯得到。结构完整的 JSON 或 hash 只是身份信息，不自动证明训练确实发生或有效。

## 5. Neural Circuit 如何形成并保持高效

### 5.1 先解决接收端是否保留任务所需信息

已有研究提供了比“更多连接会更好”更具体的反例。8 Cell、40 步、两条跨 Cell 边的固定算子实验中，周期为 8 的发送在最后一次 t=32 之后无法把新出现的 A 信息送到 sink；12/12 情形的 sink 状态对 A 逐比特不变。对对应连续均匀目标，这给出明确的信息缺失误差下界。加入触发发送恢复了路径，但恢复路径本身不是任务成功。

随后冻结模型的 fresh receiver 实验已实际完成：96 个质量组仅 12 组通过，84 组失败；所有 48 个 wide 组、所有 32 个 periodic8 组、所有 48 个 Z/H 读出组均失败。部分完整消息历史 T 读出通过，说明已经到达的信息能被特定接收器利用；H 的失败仍不能证明所有可能的非线性 H 解码器都失败。

原有 `ACTIVE_BLOCKERS.zh-CN.md` 是较早 checkpoint。流式读出后来已执行：144 个 head 中 140 个通过原容差，4 个失败；Python 版本 batch 约慢 3.5–25 倍，single 约慢 20–51 倍。不能继续把它写成“未执行”，也不能把它写成已取得加速。

[冻结研究与完整结果目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2f5f76f7d1acc38b8ebd408b25da8241c8e51673/qualification/decentralized_learning_20261206)

### 5.2 用明确的选择压力学习结构

Circuit 应有统一的 message ABI：内容/表示版本、发送逻辑时间、episode、有效期、序号、目标槽、维度、量化和来源绑定。异构模型的任意向量不能凭维度相同互换语义。

每个 Cell 保持有界 fan-in/fan-out；候选边通过冻结后的因果消融和新增任务评价其净收益。评分应计入延迟、线缆上的真实 bytes、解析、排队、失败重试、验证与缓存成本，不能只数 logical payload。

组织结构的形成需要这些机制：有价值的子回路复用；无效边删除；计算预算和容量有限；模块有不同时间尺度；路由和读出能够训练；竞争与保留指标阻止只追随当前最容易的任务。用户越多只有在带来有效的新数据、算力或结构探索时才可能提高净收益。重复轨迹、相互矛盾的标签和拥塞都可以构成反例。

Factorized Gossip/DiLoCo 类工作展示了低带宽、多节点优化的可行方向，但与开放参与、恶意贡献、Cell 自生长和 PoUW 共识不是同一个已证明问题。

[Factored GossipDiLoCo，ICML 2026](https://proceedings.mlr.press/v306/hewa-koneputugodage26a.html)

### 5.3 可组合不等于已有 foundation model

若表示 \(\phi(x)\) 把两个需要不同答案的观察映射成同一个状态，任何只读该状态的确定性 head 都无法区分它们。对平方损失，固定表示的最优可达误差为

\[
\inf_f\mathbb E[(Y-f(\phi(X)))^2]
=\mathbb E[\operatorname{Var}(Y\mid\phi(X))].
\]

这说明闭式 head 优化不能凭空补回已经丢失的信息。必须继续学习或改变表示、消息、读出记忆和路由；目前 14 维结构化动作 head 也没有提供通用 token 生成器。

真正融合多 teacher，至少需要跨任务共享的可训练表示和输出机制，以及外部 teacher 不参与推理的独立评估。能力相冲突时需要任务条件化和容量分配；参数平均或简单相加没有统一的正确性保证。

## 6. HCSN 的数值与异步条件

本次独立复核没有把已有文档明确声明的限制伪装成已发现的证明错误。实数参考的 mixing、共同零质量范数、有界延迟/公平更新条件和 finite-horizon 推导在其声明前提内成立。

新的补项是让实际浮点质量漂移和完整一步算术进入误差收据。设 \(e=\tfrac12\|x-y\|_1\)，\(m=\mathbf1^\top x-1\)。对消息系数 c：

\[
|c^\top(x-y)|\le\operatorname{osc}(c)e+
\left|\frac{\max c+\min c}{2}\right||m|.
\]

不能将实际 FP32 状态当成严格归一化概率向量。对 Thomas 解残差 \(\rho\) 和 reset、age shift、escape 的实际舍入缺陷：

\[
\eta=\tfrac12(\|\rho\|_1+\|q_p\|_1+|q_0|+|q_1|)
\]

给出完整一步误差的后验上界。精确 checker 的 1,848 个有限算术 fixture 全部通过；其中 492 个击穿只计 active-solve residual 的不完整界，1,375 个出现非零质量漂移。

固定表还给出 full-simplex 的精确 age0→reset 反例：一个消息坐标一拍变化约 10。D=1 本身不保证小误差；需要实际变化量预算

\[
|c^\top(y(\tau)-y(t))|
\le\operatorname{osc}(c)
\sum_{k=\tau}^{t-1}\operatorname{TV}(y(k+1)-y(k)).
\]

这不是声称该极端顶点已经从默认初始化可达。小 drive 导数控制同一状态对输入的敏感度，不能替代离散 reset 的时间变化界。

目前 checker 证明声明的精确 rate 系数对应的算子。原始 nonlinear rates、raw/tanh 路径的严格包络、native 中间字节捕获和身份绑定还需接入；这些保留为开放集成义务。

[新增数学合同、反例与原始运行记录](numerical_error_contract_20261207/README.zh-CN.md)

## 7. 权重编辑能否替代 BP

### 7.1 已有一手证据支持积极尝试，但必须区分范围

| 路线 | 适用范围与对 Hepta 的意义 |
|---|---|
| 精确/递推 ridge | 固定表示与平方损失的 head 可以无需 BP；本次已做真实 native 数值比较。 |
| AlphaEdit 等编辑 | 可做受约束知识更新；官方 compute_z 实际仍含 Adam 和 loss.backward，最终写入闭式不等于全流程没有 BP。 |
| Weight-space programming / WeightCode | 最近研究展示程序化改权重可修复结构问题，并在有限任务安装新能力；适合 Hepta 算子、表示和路由的结构探索。 |
| TF-OPD | 同基座 specialist 可用自生成轨迹的激活二阶矩做逐层闭式融合；不直接覆盖任意架构、任意参数排列的模型。 |
| 新表示/新生成能力 | 仍需有效学习机制，可以研究 BP、局部信用分配、程序搜索或混合方法；目前没有保证全部替换且更快的证据。 |

[AlphaEdit 官方 compute_z](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)；
[Weight-space programming 作者研究博客，2026-11](https://rikiyat.github.io/blog/weight-space-programming/)；
[WeightCode 官方代码](https://github.com/Gen-Verse/WeightCode)；
[TF-OPD 作者页面](https://www.jiajunfan.com/projects/tf-opd/)

WeightCode、TF-OPD 及相关 2026 年末结果应按研究/预印本状态使用，不应升级成通用训练定理。针对 weight-space programming 的近期预注册复核还显示，解码设置和 token 成本会解释很大部分表面增益。因此必须加 decoding-only、同 token 预算和固定选择/最终评估分离的对照。

[2026-12-03 预注册复核](https://arxiv.org/abs/2612.05890)

### 7.2 本次从推导推进到的代码

固定 prior 目标：

\[
\min_W\|XW-Y\|_F^2+\lambda\|W-W_0\|_F^2.
\]

平方根 QR 维护 \(R^\top R=\lambda I+X^\top X\)、\(R^\top Z=\lambda W_0+X^\top Y\)，逐行更新后解 \(RW=Z\)。撤回来源采用保留行重建，不采用脆弱的 inverse downdate。

第一轮把完整旧诊断也算进去：15/65 维只快约 1.08/1.03 倍。第二轮用受控精确 Gram 的 \(p\|G\|_\infty/\lambda\) 上界证明条件数，并用向外舍入验证候选残差，才得到 1.72/3.98 倍的同轮数值流程收益。

| p / 行数 | 未改原生求解器 + 增量统计 | QR + 严格条件/残差证书 | 同轮比值 |
|---|---:|---:|---:|
| 4 / 16 | 0.010708 ms | 0.010542 ms | 1.016 |
| 15 / 256 | 1.679125 ms | 0.975916 ms | 1.721 |
| 65 / 256 | 72.404750 ms | 18.180209 ms | 3.983 |

原有 native plan 接受任意有限正 f64 ridge≤10^6，本次增量 qualification 固定为受控 Q24 prior/参数子域。因此产品接入还需相应目标/类型/预算合同，不能直接删除原 solver 对其他合法输入的检查。

[第一轮完整结果](incremental_ridge_20261207/README.zh-CN.md)；
[第二轮证明、原始 trace、独立 Fraction 核验和计时](certified_ridge_20261207/README.zh-CN.md)

### 7.3 时间优势要算完整成本

程序化编辑的总成本包括编辑器/teacher 推理、全部候选 forward、失败尝试、数据生成、验证、holdout、保留能力检查、通信和发布。一次权重写入快，不能抹掉前面的搜索成本。

当前小型原生 Cell 的单次观察：parent wrapper 133.914250 ms，内含 fit 0.186041 ms，其中 solver 0.108500 ms。该例即使删除整个 fit，围栏时间最多只减少约 0.139%。单次记录不能定位究竟是 fsync、签名还是来源读取占主导；现在只确认调用结构，后续应先实际分段测量再优化。

## 8. HIA 的有效角色和当前边界

本次读取了实际发布的 HIA Core 合同，固定 catalog digest 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`，Core artifact SHA256 为 `3f273509a0c488fd98889cb446a795f03cd30a9b05b7832f5eb45151429fea65`。

当前 standalone v1–v8 是带类型、控制流与资源规则的 IR；每个 consumer 重新检查实际程序 bytes。其 scalar 是 8/16/32/64 位整数、bool 和 unit；call 为模块内静态调用，未提供通用 foreign call、FP tensor、GPU 或自动训练操作。

它能用于明确消息/资源生命周期、固定点推理与验证算术、预算执行和可复查程序化修改。它不自行发现表征、设计奖励或产生 Circuit 学习压力。当前数值证书的条件比较中间量可达 75 bits，直接写成不存在的 i128 HIA 指令不成立；本次正在构造显式双字整数版本，以及能进入独立 native-refinement profile 的更小固定参数版本。

必须分别记录 Core 验证、普通 native 执行、独立 supplied-ELF refinement 和真实任务收益。后端能生成某指令，不等于独立机器码证明 profile 已覆盖它。HIA 结果将在独立的冻结协议与原始回执中补充。

## 9. 有用工作与奖励应验证什么

至少区分以下几项：

1. **计算忠实性：** 这个候选由声明的输入、父本、更新规则和预算产生。
2. **当前可用性：** 来源、purpose、祖先和使用权限在实际消费边界仍有效。
3. **任务效用：** 固定候选在独立新任务上优于父本，同时 retention 没有超过预算。
4. **资源成本：** teacher、搜索、训练、失败、验证与通信等成本完整归属。
5. **重复与贡献：** 同一事件/候选/贡献不能通过换 ID、拆账户或重复提交多次获奖。
6. **结算与共识：** 收据绑定真实 admission/operation/checkpoint，至多结算一次，且符合独立的共识资格。

可研究的奖励目标是“独立净效用改进的保守下界”，而不是 FLOPs 数量、训练轮数或签名数量。候选选择使用过的任务不能再次伪装成 fresh；持续反复提交还需要序贯检验或显式错误预算。

留一来源消融能提供局部边际信息，但不等于已经证明 Shapley 公平性或 Sybil 抗性。互补 Cell 会使贡献不可简单相加；奖励总额需要受整体净收益与预算约束。

## 10. 仍需关闭的目标级义务

已完成的数值证书、冻结字段修复和受检父本读取是具体进展。以下是目标仍然要求的证据，不因已有回归通过而消失：

- 新批次的 fresh Replay/ModelUpdate、同父本续训、正式 gen3 发布及 CLI 恢复/实际使用。
- 真正授权的多 teacher 轨迹与学生 on-policy 纠正，含跨任务保留和冷启动。
- 统一表示/消息 ABI 与可训练的生成机制，证明脱离 teacher 的广泛任务能力。
- 低通信、丢包/迟到、节点掉线条件下的 Circuit 学习和任务净收益。
- 长期来源撤回、祖先/数据集容量限制与合法 consolidation；不能简单删除旧 lineage。
- 原生 HCSN 误差 trace、nonlinear rate 包络及接收端 margin 对照。
- 完整费用口径、独立 prospective 评价和开放参与对手测试。
- 同模型族 producer→consumer→实际采用→一次结算链路与既有共识证明义务。

对应状态以本目录的新 ledger 为准；每个完成结论都应附代码版本、真实命令、原始输出与适用范围。当前没有“所有目标级 blocker 已闭合”的证据，也没有以安排续研任务或等待固定时长来替代这些证据。
