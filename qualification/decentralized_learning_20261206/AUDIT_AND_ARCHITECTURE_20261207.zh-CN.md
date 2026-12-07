# Hepta 去中心化持续训练：固定提交审计、推导与实跑记录

报告时点：2026-12-06 美东时间23:48（UTC 2026-12-07 04:48）。持续推进中的原始结果、失败尝试和候选代码均按提交保存；本文件不把尚未执行的步骤计为已完成。

本轮后续进展已集中更新至第11节；第2节保留早期切片的范围和来源，不能把其中的历史“仍待接线”当成最新状态。当前机器可读状态见 CURRENT_BLOCKERS_20261207.json。

## 核心判断

可以继续建设“授权轨迹进入本地 Cell、生成候选更新、通过独立任务检验、形成可复用 Circuit、为有用增量结算”的系统。现有代码已经有若干真实的原生部件，本次也补出了可运行的数值更新、同父本第二批正式授权训练、第三代发布及跨仓库原始产物回放。

用户数量、Cell 数量、回路数量增加，并不自动保证模型能力增加。最终的 foundation model 验收应是：用自己的参数与表示，在外部 teacher 不参与推理时完成广泛未见任务，并在固定训练/通信/验证成本口径下显示规模收益。当前两仓和现有实验尚未提供这一证据。

固定表示上的线性 head 已能使用闭式或递推更新。本次给出了验证相同条件数/残差阈值的独立数值实现，15/65 维 QR 测试中观察到约 1.72/3.98 倍数值流程加速。进一步覆盖原生一般 f64 ridge 参数的另一条 Cholesky 证书路径，在 1296 个固定算例中保持成功/拒绝及系数 bits 一致，65 维完整数值调用约快 1.98 倍。真实 Cell 的连续训练记录同时表明，来源、当前性、授权及持久化调用耗时远大于数值 attempt。因此“局部不做 BP”与“系统训练整体更快”需要分别测量。

## 1. 审计版本与覆盖方式

审计同时检查了 main、近期原生集成分支、研究分支和 Chain 配套分支；所有结论固定到明确版本。

| 对象 | 固定版本 |
|---|---|
| Hepta main 初始审计头 | `494689d10dde0883f9140b9ed6c42f1c97833fac` |
| Hepta 本轮原生 operator 审计基线 | `19abea1ce8eada2716361c87f8113f1af3b7c227` |
| 既有连续训练研究与实验基线 | `2f5f76f7d1acc38b8ebd408b25da8241c8e51673` |
| Chain main 初始审计头 | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` |
| Chain 本轮 composed guards 基线 | `4023a05c180a9913d6fe99de18db20a387019e39` |
| 本次 Chain 冻结输入修复 | `70cc862b073defb1e3e252f0c3420abe3ca11b81` |
| 本次已验证的 published-parent 读取 | `087a70aac5b91e2ccd0b03f44f90a06ce812be06` |
| 双 purpose 原生 Memory/Current join | `9f0c651e628106dd3a1f527be67e55f43d6c5335` |
| 新 ModelUpdate 与正式 gen3 发布回归 | `0eeb9b34e476bca592b528e55aec21c9d3ce96e7` |
| Chain 原生同模型族读取及 Linux 实跑证据 | `3db98d56c31e74bdd893ec78cf84ef8da7c1233b` |
| 一般 f64 ridge 证书实际执行记录 | `9b7ecfb65c7faf4789d31e8b32e072154579b6e3` |
| Neuron 原生 opt-in API、441 回归及独立审查 | `70dd9c6a6bf1fd273287b8fa1faa810a3449a7e0` |
| 原 operator owners 与独立进程 source 冷恢复 | `b2359334eb7dfb2334bba8aec417875c81247b5a` |
| Chain 标签分离评分与真实训练输入泄漏拒绝 | `e3dced9803e91d8a3f98c0f573fe3d276d3a864d` |

完整路径/分支盘点与源码审查是不同层次。Chain 初始 main 有 41,834 个文件，其中 36,222 个属于 evidence；本次保留了 152 个分支头的清单。枚举这些路径不意味着每一份历史证据都重新执行，也不意味着全部第三方代码已经获得逐行安全证明。深审集中在用户目标实际经过的数值 Cell、训练身份、Memory Replay、CURRENT、publication、代际继承、Circuit 评估、贡献归属和结算路径；新的验证均标明具体目标与来源。

当前可审查提交：

- [Chain 冻结输入修复 PR #1071](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1071)
- [数值更新、严格证书和 HCSN 误差合同 PR #8069](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8069)
- [受检 published-parent 读取 PR #8070](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8070)
- [双 purpose 的真实 Memory/Current 组合 PR #8071](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8071)
- [正式第二批授权与 gen3 发布 PR #8072](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8072)
- [Chain 同模型族原生读取 PR #1072](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1072)
- [Neuron 原生区间证书 API PR #8073](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8073)
- [原 operator owners 重开 PR #8074](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8074)
- [独立进程 source 冷恢复 CLI PR #8075](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8075)
- [Chain 原生标签分离评分 PR #1073](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1073)

这些是候选分支的工作，未据此修改 main 的生产资格或共识标志。

## 2. 当前部件实际上能做什么

### 2.1 Hepta 原生训练链路

近期分支已有真实的合成 Memory capture、数值 ModelUpdate、严格 journal 冷恢复、Artifact publication 及受检 shadow 读取。不能再笼统说“没有原生路径”。

但当前 operator 使用的是小型结构化 head：14 个输入特征、2 个动作，以及另行保留/处理的 value 和 uncertainty 通道；常用 capture 数据集为有限的 2–16 行。其下层 ridge/统计量 API 另有最多 256 行、64 个非 bias 特征的边界。这些不同容量不能混为“已有通用文本模型”。

初始审计版本的 `operator_runtime_owners.rs::new_operator_parent` 为每批创建 generation 1、零权重和固定 bias 的父本。该默认路径不会自动累积；第11节新增了显式选择原父本的真实CLI续训路径。

本次补出的 `with_current_parent` 确实能在当前来源和 Artifact 仍有效时，读取同一份已发布 generation 2 参数，在原始 journal/独立 witness/Artifact owner 文件重开后做出 generation 3 数值产物。这里仍保留进程内的 published 对象，不等于 published capability 在进程完全消失后的独立恢复。回归 1/1 通过，实际祖先撤回和 postcheck 时钟失败均按原合同拒绝继续使用。

随后已完成双 purpose join，并实际打通第二批新 ModelUpdate、原 strict journal 完成和正式 gen3 发布。旧、新 Replay purpose 保持不同，没有重标原 grant；两层锁按原 owner/path 排序，保留 Memory 和两边 Current 后置检查。Memory 层 5/5 针对回归通过，正式 gen3 集成回归 1/1 通过。

正式 gen3 原产物 SHA256 为 `0ad7061e67085f0ae212ecd01f6bd832c1be08a3a5132fe39f733efadbdfdf63`，691 bytes。重新打开原 journal、独立 witness 和 Artifact owner 后读回相同产物；祖先撤回实际返回 `Manifest(WithdrawnDataset)`。真实第二 registry revoke 后，已进入的 outcome 与 `[Ok, Err(SourceUseDenied)]` 后置结果同时保留。

这个 HostCurrentCut 组合仍限于同一 authenticated agent/workspace 的两个数据库和不同 purpose，不能称为两个独立用户的联邦学习。第二批是 2 个 authored 训练行、1 个旧 retention input，0 provider 调用，未采用策略、未结算。随后已新增真实 `--verify-current-source` CLI：由原 owner 按旧 policy IDs 重读 grants，经严格 journal、独立 witness、原 Memory CurrentCut 和 Replay callback 比较。SharedExperienceUse 没有从 JSON 重建。一个实际原 operator 退出后，三个独立 CLI 进程恢复成功；错误 pin、原 cut/registry 文件缺失和实际原 policy 撤销全部拒绝，未重建 owner 或续期。受验 1/1 通过；两次显式 fixture 总计 12 个本地 synthetic-provider AppServer 调用与 2 次授权 fit，首轮只是错误诊断字符串断言失败，其实际撤销拒绝记录保留。

这个早期 source-only CLI 明确报告 `current_parent_artifact_verified=false`。source 当前性验证仅对那个 callback 边界成立；完整 Artifact 冷恢复与 gen3 CLI 的后续实测见第11节。原源 grant 的 300 秒和 Memory owner 的一小时期限没有放宽。另须区分 Artifact registry 的当前 frontier 与选定模型：新增 registry entry 不自动撤销旧 eligible candidate，也不是全局模型选主。恢复必须同时核对选择的 artifact digest 和实际所需 registry head。

[真实 source 冷恢复证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b2359334eb7dfb2334bba8aec417875c81247b5a/qualification/operator_cold_source_cli_20261207_5ff3)。

[双 purpose 证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9f0c651e628106dd3a1f527be67e55f43d6c5335/qualification/cell_dual_replay_join_20261207_5ff3)；[正式 gen3 证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0eeb9b34e476bca592b528e55aec21c9d3ce96e7/qualification/cell_authorized_continuation_20261207_5ff3)。

[完整原生回归及失败记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/087a70aac5b91e2ccd0b03f44f90a06ce812be06/qualification/cell_parent_continuity_20261207_5ff3)

### 2.2 两仓的 Cell 不是同一种对象

Chain 的 `VerifiedCell` 对应 `pon-cell-stateful-native-int257-v1`：257 维、3 类、整数状态及相应 step/momentum 规则。其 `model_source_composition_v6` 又消费另一整数模型族。

Hepta 的 `cell-head-affine-q24-v1` 发布物有自己的 encoder digest、动作顺序、head digest、Q24 参数和代际关系。不能把它直接改名成前两者，也不能凭“同样叫 Cell”取得 Chain 验证或奖励资格。

独立 data-only Rust reader 已实际通过 Linux 8/8 原生测试。CLI 另行读取从 Hepta 已发布提交取回的原 659-byte candidate，六个 Q24 输出全部一致；同源 strict scoped Clippy 也通过。精确代码为 `662f1fc5fa1b28ed14007e3ea9eacbb4766282e6`，完整证据保存在 `3db98d56c31e74bdd893ec78cf84ef8da7c1233b`。先前 Mac 构建失败及 cloud SIGKILL 原日志保留，没有放松既有平台、锁文件或资格标志。

这补上同模型族的字节和算术消费者；它仍不进入 Node intake、VerifiedCell、ModelUpdate 或结算。实际源许可在测试末尾已过期或撤回，保存 bytes 只支持历史数值回放。现有 prospective Python evaluator 固定接收另一 experimental-model/frozen-circuit-bundle，Rust public_evaluation 是签名意见 commit/reveal，并不提供这个 native head 的客观效用入口；本次随后补上 typed 标签分离接缝：worker 输入没有标签，返回只可由真实 replay 构造的 opaque prediction；grader 对独立保留的 bytes/pins 验证 pair、代际、动作顺序、panel/row/input 和已知 exposure。18/18 Linux 原生测试、strict scoped Clippy 与 5 项外部文件 CLI 均通过。对真实 gen2/gen3 工件，把已训练行声称为未来输入，实际返回 `DENSE_EVAL_KNOWN_FUTURE_INPUT`。

这仍是声明数据关系的验证。typed 分离不等于独立管理的秘密标签库或进程隔离；已知输入集合不证明祖先暴露完整。正、零、负收益均只输出计数，未产生 useful/adopted/reward 权限。actual evaluation-purpose owner、独立未来面板仍须接入；target durable once fence 及实际进程约束的后续实测见第11节。

[评分接口、真实泄漏拒绝与完整执行证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/e3dced9803e91d8a3f98c0f573fe3d276d3a864d/evidence/native-hepta-panel-grading-20261207-5ff3)。

[完整 Linux 记录与边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/3db98d56c31e74bdd893ec78cf84ef8da7c1233b/evidence/native-hepta-head-replay-20261207-5ff3)。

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

原有 native plan 接受任意有限正 f64 ridge≤10^6；上表 QR qualification 仍是受控 Q24 prior/参数子域，不能直接覆盖其它原生合法输入。

第三轮针对这个缺口另做数学适配：保持原 Cholesky/三角回代次序，以实际浮点 scale 定义正定参考 B，逐项包络实际归一化点矩阵 A 与 B 的误差 E。若 `K >= ||B^-1||inf` 且 `alpha >= K||E||inf < 1`，则 `||A^-1||inf <= K/(1-alpha)`；范数与 residual 都分别用保守上下包络。此为显式新 certificate profile，不执行旧完整 inverse-residual 诊断；不能认证时调用未经修改的原 solver。

1296 个固定数值组合中 756 个证书通过、540 个回退，其中 240 个新旧均拒绝；成功结果的系数 bits 零差异。七份实际 trace 的原行、精确 Gram 和 488 个残差分量通过 Fraction 核验，并另有独立源码/数学审查。该证书对象是实际舍入后的 A/h，未声称求得原始未舍入 ridge 目标的精确解。相同轮次每 64 次调用的中位耗时，p65 从 13.247084 ms 降到 6.701584 ms，约 1.98 倍；p4/p15 仅约 1.08/1.06 倍，接近微基准噪声。它与 QR 轮次计量对象不同。

一般 f64 证书随后已接入实际 `CellHeadRidgeStatisticsV1::fit_interval` opt-in API，保留私有单位权重统计量的来源。新结果类型显式区分 IntervalCertified 和 OriginalSolverFallback，plan digest 增加独立 profile 域；原 API、action-only/source-set learner、ModelUpdate 与 adoption 路径仍使用原 profile。

实际 `just test -p codex-hepta-neuron --locked --offline` 运行 4 个二进制，441/441 通过、0 skipped。五个新回归覆盖接受、成功回退、原拒绝、预算、原父本/参数/holdout gates，以及最大 65×17、256 行的真实 owner batch。新预算在求解分配前容纳最坏 attempted+fallback：最大 175936 字节浮点 payload、2695062 个声明数值工作单位；不是总 FLOPs、RSS 或全流程成本。独立数学/代码审查另行确认上界与 private Gram 前提。fix/fmt 完成后按 AGENTS 不重跑测试，原受验树与格式后树分别记录。

[原生 API、完整 441-test 日志及独立审查](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/70dd9c6a6bf1fd273287b8fa1faa810a3449a7e0/qualification/neuron_interval_statistics_20261207_5ff3)。这完成的是实际 crate 的显式新数值入口，没有据此宣称现行在线 learner 已启用或整条训练流水线加速。上面的增量 QR 实现依然是独立 qualification；不能把其 3.98x 计时移给这个 Cholesky API。

[第一轮完整结果](incremental_ridge_20261207/README.zh-CN.md)；
[第二轮证明、原始 trace、独立 Fraction 核验和计时](certified_ridge_20261207/README.zh-CN.md)；
[第三轮一般 f64 原生数值适配](native_ridge_certificate_20261207/README.zh-CN.md)

### 7.3 时间优势要算完整成本

程序化编辑的总成本包括编辑器/teacher 推理、全部候选 forward、失败尝试、数据生成、验证、holdout、保留能力检查、通信和发布。一次权重写入快，不能抹掉前面的搜索成本。

首轮小型 Cell 的单次 parent wrapper 为 133.914250 ms，内含 fit 0.186041 ms，其中 solver 0.108500 ms。该例即使删除整个 fit，该 wrapper 时间最多只减少约 0.139%。

正式第二批训练又记录了不同的完整边界：双 Current/SQLite/binding admission 74.097250 ms；parent wrapper 347.923125 ms，内含 admission fsync 4.139084 ms 与 fresh journal.admit.run 184.070666 ms；训练 pair 总计 469.247250 ms。其 learner attempt 0.998875 ms，包含 fit 和两次 retention evaluation。发布调用 165.627334 ms、发布 pair 总计 548.064458 ms。

真实 source 冷恢复的三个独立 CLI 内部观测约为 557.5、673.7、674.7 ms，包含原文件、owner、journal、权限和边界回执，排除最终 result 写入。这三个观测来自同一个小型 fixture，不是吞吐 benchmark。

这些区间互相嵌套，不能相加，也不能将两轮不同边界当成性能回退或改进。它们支持“非数值阶段占比大”的判断，尚不足以把开销归因于某种签名、磁盘或具体检查。优化必须保留当前授权和撤回语义，并继续按真实阶段测量。

## 8. HIA 的有效角色和当前边界

本次读取了实际发布的 HIA Core 合同，固定 catalog digest 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`，Core artifact SHA256 为 `3f273509a0c488fd98889cb446a795f03cd30a9b05b7832f5eb45151429fea65`。

当前 standalone v1–v8 是带类型、控制流与资源规则的 IR；每个 consumer 重新检查实际程序 bytes。其 scalar 是 8/16/32/64 位整数、bool 和 unit；call 为模块内静态调用，未提供通用 foreign call、FP tensor、GPU 或自动训练操作。实际 u128、f64、foreign.call 请求分别得到 E_HIA_TYPE、E_HIA_TYPE、E_HIA_OPCODE。

它能用于明确消息/资源生命周期、固定点推理与验证算术、预算执行和可复查程序化修改。它不自行发现表征、设计奖励或产生 Circuit 学习压力。当前数值证书的条件比较中间量可达 75 bits，不能写成不存在的 i128 HIA 指令。本轮已给出 47-op 双字整数实现的全域算术推导，并以独立 Python bigint/子集解释器核对 v1/v8 各443个实例及2730个扩展边界；这未升级为通用版本的机器码证明。

另行冻结的 23-op 程序仅接受 p∈{4,15,65}、lambda=1/8，以三个精确 u64 阈值实现条件门。该固定程序的实际 MCP Core admission/behavior equivalence 与 encoding check 已通过；同一最终 ELF 的 baseline/candidate 各执行90个冻结输入，总180个观测与 Python bigint 一致。因为是同一 artifact 自比较，结果为 unchanged，未采用候选，没有速度优势结论。

最强的本轮证据来自独立隔离进程：未经修改的原 validator 对同一 Core/object/final ELF 返回 smt_validated/complete。五份原始 SMT 查询中，caller 前提非空为 SAT，内存边界、SysV 保存、终止以及全输入 Core→最终 ELF 的 return/abort/caller-bytes 对应反例均为 UNSAT。root 另行核对三个精确阈值、固定源码、原始 refinement 查询、执行 runner 和完整结果。该结论依赖明确列出的 Python Core/x86/ELF 模型、Z3、caller/loader/栈假设；不是硬件 ISA 或整个 HIA 语言的内核证明。

原 combined MCP 作业因 z3-solver Python 包实际加载不匹配旧系统库而保持 unknown/HIA_WORKER_TERMINATED。修复采用独立环境与匹配的同版 Z3 库，没有修改服务、生产 validator 或旧作业结果；独立证明明确 tool_receipt=false。先前预算耗尽、探针错误及 launch_unknown 全部保留。独立证明调用269025639 ns、环境创建/安装和其他编排分别记录，完整搜索/外部成本仍未闭合，不能据此声称端到端优化。

条件门本身不验证 Gram 来源。给它奇异的伪造 Gram 仍可满足标量不等式；必须由私有受控 builder 建立 SPD、lambda、表示和来源绑定，再组合条件/残差证书。这个固定门不涵盖一般 f64 区间证书、任意 lambda、47-op 通用机器码，也没有证明训练有用、授权或奖励。

[固定门协议、原始证明、失败记录及完整304成员归档](hia_condition_gate_20261207/README.zh-CN.md)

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

已完成的数值证书、冻结字段修复、双 purpose 组合、正式 gen3 发布和同模型族回放是具体进展。以下是目标仍然要求的证据，不因已有回归通过而消失：

- 原 Artifact 冷恢复、显式父本和正式 gen3 CLI 已有完整有限切片；继续完成长期 ParentUse、独立新 ModelUpdate、当前撤回与各 owner 有效期的组合。一般 f64 证书原生 opt-in profile/预算已完成，现行 online learner 尚未启用。
- 真正授权的多 teacher 轨迹与学生 on-policy 纠正，含跨任务保留和冷启动。
- 统一表示/消息 ABI 与可训练的生成机制，证明脱离 teacher 的广泛任务能力。
- 低通信、丢包/迟到、节点掉线条件下的 Circuit 学习和任务净收益。
- 长期来源撤回、祖先/数据集容量限制与合法 consolidation；不能简单删除旧 lineage。
- 原生 HCSN trace、真实非线性闭环有限轨迹包络已完成；继续量化/过期消息扰动、任务 margin、可训练更新和更广输入范围。
- 完整费用口径、独立 prospective 评价和开放参与对手测试。
- 同模型族 producer→consumer→实际采用→一次结算链路与既有共识证明义务。

对应状态以本目录的新 ledger 为准；每个完成结论都应附代码版本、真实命令、原始输出与适用范围。当前没有“所有目标级 blocker 已闭合”的证据，也没有以安排续研任务或等待固定时长来替代这些证据。


## 11. 持续推进后的真实闭合与剩余边界

### 11.1 原 Artifact 冷恢复与完整原生 gen3 CLI

[ACK恢复 PR8076](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8076) 在原严格完成journal、实际Artifact ACK和显式CURRENT pin下重建published capability。root审查补入第二次实际CURRENT读取的pin核对；真实WriterFenceBusy负控制和两项回归通过。注册新entry不自动选主，恢复也不重签历史publication。

随后完整 Artifact 冷CLI受验1/1通过（Nextest08dd824c-0c8e-432a-95bc-ddf4a3ac5020），实际三次独立进程冷读、签名篡改、错误pin、缺floor/writer lock/Memory cut/ACK、祖先撤回等控制保留。它不续期旧Replay或writer，不重建缺失owner。该阶段受验源码与格式化源码分别记录，root完整阅读了生产代码、原测试与日志。

完整gen3 CLI进一步通过一次原生回归（Nextestbbb7b4c3-7a3b-45f9-bc72-212dffc087ef，54.658秒）：实际第二批本地合成轨迹、新Replay与ModelUpdate、双live Memory join、原Artifact owner发布、warm检查、四个独立冷进程。其中一次暂时移走signing key，冷读取仍成功。原producer身份从实际原authority及严格journal恢复，不能由新请求任意改写。

正式gen3 payload SHA256为8b4ae8987b2a417f069656cb53db11c92d6e3c9715931bbebc4a9abd8c39fd34。三个尝试共36个synthetic native observations、6次授权fit、8次实际publication；首轮8MiB预算与原4MiB不符被正确拒绝，第二轮是missing-ACK预期诊断层级写错，均保留，不能只报最后成功一次。旧/新source revoke实验排在ancestor withdrawal之后，因此不称为各自clean-lineage隔离实验。

实际gen3 fit为544333ns，包含fit的parent wrapper为532067666ns，publication pair为1544036583ns，四个冷边界约3.332/3.462/3.999/4.236秒。它们相互嵌套、不能相加，也不是多用户吞吐测试。Bazel lock gate尚pending；未合main、未采用候选、未证明独立效用。

[完整gen3候选与全部155成员证据归档](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/90bde3c1b1813cdca4a3c552e38f3822fc8cd68d/qualification/operator_native_continuation_20261207_5ff3)。该远端codex-rs为格式化树c4045304fa2a176625226f296f7a2b0e88e32334，受验树05fb8d01646855b4a751bedff890356fbac1ddc3单独保留。

尚未完成的是长期权利组合。历史合法训练事实、当前派生模型ParentUse、新数据ModelUpdate、Evaluation是四件事。当前正在原source owner下建立明确新operation/新grant，不能删除expires_at、借旧Replay scope或把历史JSON重建成当前权限。先跨旧Replay期限的有限切片也不自动解决Artifact/issuer/Memory恢复owner各自期限。

### 11.2 Chain target-once、内核CPU约束与真实worker

[Chain PR1074](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1074) 保留六个实际源码/证据tree的API映射，并修正57个被gitignore漏入平铺tree的原日志；实际原文件及其SHA未改，不重跑来覆盖失败。原始Git bundle和修正收据保留。

target-once新增独立SQLite journal，先持久Intent，再原Node/M12 New，再Running，最后Complete后才返回内部新鲜prediction。五个真实独立进程在intent、node_begin、running、computed、complete位置退出；前三个0次worker，后两个1次，重开不重派。仅回滚Node/M12而保留target journal也不再执行；原Node.begin会New的负控制证明这个新栅栏有实际作用。30项测试通过。其身份是本地精确operation/task/claim/worker bytes，不是语义贡献去重、Sybil或全主机回滚证明。

共享process CPU primitive保留原packet supervisor，新的2项继承/参数回归及4项原多线程packet测试通过。随后真实owned worker安装absolute RLIMIT_CPU soft/hard，no_new_privs，sealed memfd后在同PID exec真实native dense reader；入参无labels，caller supplied command/authority不进入路径。正常观察CPU74,929,000ns；两个不合作ELF在1/2秒请求下实际-9，观察CPU1,053,212,000/2,078,247,000ns。继承hard2、请求30仍是2。7项Python、20项原生测试与strict Clippy通过。

这里的CPU约束是单进程累计秒；owner wait4范围是collector及实际回收后代，二者不相等，也不是纳秒合同、任意后代树、全部重试或准备成本。KERNEL_PREEXEC.json同UID可写，不能视为独立于工作负载的不可伪造内核证明。root已完整核对源码和实际日志并记录此限制。

当前正在把target-once与固定实现的concrete process owner组合，使用只能由本次真实launch/wait产生的一次性内部handle；不把任意ELF或历史JSON提升为FreshPrediction。独立Evaluation/panel/labels owner、当前Hepta权限、完整成本、FinalUse、实际采用与结算仍为false。

### 11.3 原生PDE全步与真实非线性反馈证书

[原生全步 PR8077](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8077) 明确新增26 active +2 age的FP32人口核，与既有其他模型族不同。439项原生测试通过；3840个实际Python/native全步的before、solved、after逐bit一致。独立Fraction复核1,470,720次RN32操作及898,560个值；原solve-only界在1098个自然记录中低估，完整更新缺陷将这些部分补齐，不掩盖反例。

[闭环证书 PR8078](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8078) 进一步使用原存储FP32参数/输入、实数tanh与Bernoulli、参考状态自身反馈。它覆盖3父本×4既有train序列×40步×8cell，共12条闭环轨迹，而非只把录下来的rate tape当参考。

单步固定控制下半L1非扩张；feedback另加oscillation×状态误差及midpoint×实际mass drift。whole eta包括solve、population更新、age shift与escape更新；global与tanh端点区间同时传播，并另计最终readout算术误差。Q256向外舍入给出最大state半径1.1283273844258312e-5，最大最终readout上界0.0012584308122987225。它们是上界，不是实际误差。

独立实现不导入主checker，以Fraction和120位Decimal exp复核211008个超越函数包络、3840个局部缺陷、7680个状态递推和12个readout，全过。额外标准库NPY检验从原NPZ字节精确RN32，匹配795参数、2400输入及2688最终state bits；0forward/0fit，未解码target members。capture输出hash是生成后的身份，不倒称预先承诺。

这关闭了指定实际轨迹的来源绑定和非线性反馈数值界。无限时稳定、连续PDE离散误差、任意权重编辑、任务margin与通信过期/量化误差仍须另证。下一步实际将消息量化与age预算放入同一递推，保留过宽/不合格的界。

### 11.4 稀疏Circuit：先保住信息，再让训练选连接

[完整Python研究](sparse_memory_circuit_20261207/README.zh-CN.md) 在七源中隐藏两条相关流，有限候选库学习连接、局部记忆和发送策略。六个冻结模板均选择gated_hold+一次重试，12,288独立fresh episode的normal/drop24主组全过，最差MSE8.000578400504156e-13。平均1598.6061应用字节比dense9280少82.7736%。

三步延迟压力12组只通过6组，late六组全败，MSE0.16567至0.20630；dense同样失败。晚到信息step37最早发送、step40才到，超过0..39截止点。信息论结论严格限制到实际payload+query视图；旧scope含全source hash，不能假装任意header-aware decoder也受同一下界。原生follow-on已将episode scope改成不依赖未来值的身份。

Python预测曾出现NumPy/Accelerate matmul warning；完整stderr保留，147456个输出独立标量复算最大差2.22e-16。官方已知现象只能支持一致性判断，不证明本机ISA根因。完整476成员manifest及归档保留全部参数、数据、候选、预测、包、失败边界与成本；见 [PUBLICATION.md](sparse_memory_circuit_20261207/PUBLICATION.md)。

之后原生profile已实现流式hold、116-byte实际HMAC消息、严格源/目的/序号/时刻/domain/replay验证、现有CellHead SUM-ridge与Q24读出。442项crate测试及2项example测试通过。六个新模板、3072训练/1536验证样本，1008次主fit，六个候选先commit封存，再生成6144独立fresh episode。12个独立native进程处在OS禁止private标签目录读取的边界下；12个真实探针24次private open被拒绝。预测先commit封存，再用另一整数实现核对73728个重用episode的视图行、全部receiver/head整数、计数与首episode消息字节，最后才评分。

新原生实验24/24主组通过，最差MSE4.466175100101276e-9、连接24/24正确；delay3仍6/12通过。训练closure fe555c30…、预测closure8524d8a7…、评分closure1e6a8265…均保留。本轮完整native搜索318.390秒、OS隔离预测48.619秒。每一个训练/验证候选都实际pack/auth/decode；这与旧NumPy离线搜索、目标函数、样本量和debug构建不同，不能直接称为加速或退化比较。原生证据仍在单独候选封存/发布流程中。

两个实验共同支持一个有限结论：在明确的结构任务上，局部记忆、deadline相容的事件消息和训练期选边可以组合出低通信且保留任务信息的Circuit。它们不证明真实多用户自组织、任意组织结构、通用语言能力或自动融合所有teacher优势。

## 12. 后续实际闭合与仍开放的全局义务（2026-12-07 01:21，美东）

本节更新前面各历史时间点，不改写原始失败、原受验源码、许可窗口或样本数量。总目标尚未全闭合；没有创建小时续研任务，也没有把机器等待、下载时间或一次长实验冒充二十小时持续研究。

### 12.1 原生 Circuit 完整封存与完整成本

原生源、runner、资格依次发布为 [#8085](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8085)、[#8086](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8086)、[#8087](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8087)。最终远端 7877566a6a013fde8a34f8086aa2eabd2a042e64；受验 codex-rs 956c9144e989c8390a138671abc36100fbdd9fd3，格式化后 a86b58bd67e41ae60a1c85f4011ff42752915a44。349成员的完整归档为4884932字节、SHA256 b7c11f162350297ca9b0a27d5e46463a9bbb8fc43037fddb9ce125dc72a1778a，每项成员已读回核对。

§11.4中的318.390秒是内部fit区间；完整六模型搜索外层为318.504725875秒，六个互不重叠实验phase外层合计378.232680124秒。不能把内外嵌套计时相加。真实搜索编码14923632包、1731141312应用字节，codec耗时298.512998697秒；1008次fit收据共2.195643812秒，其中求解器仅0.011112530秒。对这一实际工作负载，反复构建和认证消息明显比线性求解贵，只有求解器计时无法代表训练系统效率。

原生6144个独立fresh episode支持24/24 normal/drop主组，delay3仍只6/12通过；平均1597.24674479应用字节，相对9280少82.7882893880%。73728行是重复使用这些episode的不同视图，不能当成73728个独立样本。所有packet都在本机内存路径实际编码/认证，尚非网卡流量或跨主机实验。

### 12.2 在真实瓶颈上做等价优化

[#8092](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8092)实现私有的认证 observation 缓存，[#8093](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8093)保留完整协议、证明、原版release控制及8次同一release binary的ABBA/BAAB对照。最终提交 d15fcc8df8e74ce363ef34378a3eef0b84d0b3c5；受验、实测与最终 codex-rs 同为 adefc1f9d82b446e4b77fa27bfa2916069b471d6，fix/fmt没有改变源码。

该优化成立于本profile：各源信号、丢包/延迟和接收序号独立。每个episode/policy/fault仍实际执行四组canonical pair的pack/HMAC/accept，重复源跨不同profile域的值和计数另行核对；缓存只保存私有数值观察，不把旧packet重标为另一权限域。候选的模型字节、训练/计划摘要、误差、逻辑部署成本和最终选择逐字段完全相同。真实搜索的物理计数与候选部署目标的逻辑计数分开记录。

| 固定旧任务 | 原版/缓存完整child CPU比 | 完整wall比 | 实际搜索应用字节下降 |
| --- | ---: | ---: | ---: |
| 66231 | 4.1022908177 | 4.841892631 | 80.9512439443% |
| 66323 | 4.0500188634 | 4.005769256 | 80.9523005406% |

每种模式每任务仅两次，所有首次启动均保留；首个原版有额外wall延迟，不能删成“预热”。缓存峰值内存约增加300万个macOS ru_maxrss单位。4/4 scoped tests包括756个原始transport对照与完整候选模型对照。该研究合计2017次fit：336原版release控制、337测试、1344正式对照；记录的互不重叠子进程phase共60.371991749秒，79.971905 child CPU秒。归档104成员、1126704字节、SHA256 bede7141c532bad388e45d9c4e9c39847974dc76e678345d74316f784e52a3d6。

这是完整搜索的实测优化，不是BP比较，不改变推理transport，没有新增fresh样本或外部teacher调用。共享拥塞、共享replay预算或一般attention系统不满足这里的直接分解假设，不能自动复用此证明。

### 12.3 原轨迹到期后的父模型权利已独立，长期来源继承仍有缺口

Stage6 [#8082–#8084](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8084)把独立ParentUse绑定到实际原publication/source origin、successor work与CURRENT；在保留对象切片中观察原Replay/Memory实际到期后发行新用途，并分别验证干净谱系上的source policy撤销与Artifact祖先撤回。根审追加提交4f315eb303fc069c6994d2cafc98595509468498保留原受验身份。

Stage7 [#8089–#8091](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8091)进一步完成全进程冷恢复。远端最新根审提交200d8bae3eb19bdf0b2eb85fa1ba2c10d9e47cc1；受验codex-rs 2c6d68ebe0a4077d235b46bacbb1c9595fd45dac。Nextest b417be5a-603f-4dca-bc66-9f7cfd8459b9，1/1通过、53.582秒；整个just命令72.418532417秒。6个合成native observation、1次fit、2次publication，不是真实用户数据。

原30秒Memory/Replay自然到期，训练和发行进程均退出，4个新CLI只依赖原strict journal、真实ACK、原owner/floor和当前单独ParentUse恢复gen2；一次移走writer私钥仍成功。错误work/CURRENT、伪origin重算hash、缺lease、缺ACK/floor/origin均拒绝且不自动补建。最终真正祖先撤回独立阻断此前可用谱系。原journal/witness与发行后的source registry在冷读期间逐字节不变。Stage7的新ParentUse在旧许可到期前发行，不能把Stage6的另一发行时序混进来；Stage7有0次到期后新fit。

继承的原just bazel-lock-update已实际exit0，128928837541 ns，Invocation52e39398-25df-4af6-965c-61768693dd71；原MODULE、lock和Cargo输入不变，依赖版本警告保留。171128113-byte原LLVM包经标准Range补全、原hash校验、普通Bazel cache fetch后执行原recipe。此项只关闭lock-update门禁，不是Bazel全构建/全测试。

Stage8另有真实新进展：执行代理报告原Replay到期后Prepare→实际preview.digest→新ModelUpdate→gen3的1/1集成及7项Memory回归已通过，受验code766fe23d4fe9ffb45f03ce34f2df231cc5bf8e29。它在独立封存/根审中，不能提前混成Stage7资格。实际新fit/发布期间共同检查A的ParentUse与B的新Replay。

更深的缺口已经定位：现有origin如果只从本轮B Replay生成，会遗漏继承的A source-policy义务。Artifact祖先不是A当前权限的替代物。下一层必须把完整多来源provenance绑定到真实strict completion/publication，后代每次使用重新进入各原owner/domain的当前用途。新的120秒用途不延长原Artifact祖先manifest、writer、Memory恢复owner或host clock的有效期；小时级长期owner生命周期、遗忘/合并、来源集合增长仍开放。

### 12.4 消息位数已有有限证明，原生新闭环须重新算误差

[#8088](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8088)最新acea280fe62b516c4f0a97c7c498d1fbf2bab174，加入根审而不改原22件blob。对原三parent、十二条四十步序列，63个消息配置的独立验证通过241920状态界、756 readout界、7680零扰动恢复。解析推导先证明线性上解，再由精确有理递推和独立增广矩阵幂得到N≥252873，因此所有整数b≥18均满足当前有限目标。18bit的最大state界9.8132312454e-5、readout界0.00970853669744。17bit充分条件有四条不通过，不能推出实际必然失败。

三特征18bit的语义载荷54bit、至少7B，相比12B FP32语义少41.67%；这份证书没有实际packet header/MAC/padding/网络成本。陈旧消息用历史时刻误差与信号变化逐边约束，不能用平均age替代。多种period/age配置的界不通过，这些失败仍保留。

旧eta只认证旧实际FP32路径到其精确映射的缺陷；比较的量化轨迹是精确实数反事实。新的真实原生codec需要显式有限值投影、非有限拒绝和RN32解码误差，沿新Thomas/escape/reset整步重新算eta。18bit旧界接近目标，不能因旧解析式通过便宣称新舍入闭环通过。当前新codec实现及446项回归/全解码验证属于另一个正在进行的阶段，尚不在此完整闭环资格中。无限时稳定、任意编辑后的稳定性、任务quality margin以及真实跨owner通信仍须证明。

### 12.5 Chain实际执行已接上，评估与收益不能由输出字节产生

[Chain #1075](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1075)把固定本机原生过程接到原target/Node/M12。实际受验1a51f678f476e42da9dfd2628f9bb45bef0d79a5与远端bb7bb98ee78b32122a15c9a4fcaa6906786041c0完整树相等；最新根审追加b1b0bf48c0b37cd2c115c8c8fadb3a444013794d。三个example 40/28/40通过且共享测试，不能求和成108个独立测试；strict Clippy实际通过。

24条实际CLI、5次固定native调用，实际normal wait4 CPU85840000 ns、wall134659677 ns。Running/Computed/Complete三个真实exit77留下0/1/1次worker；cold只返历史不重派。单独回滚Node/M12后原begin控制确为New，保留target仍阻止重派。更换并重哈希ELF被拒；metadata合格但数值越界的一例执行一次后保留拒绝和成本。原Cargo硬链接部署拒绝、两轮源修正失败、SQLite只读创建sidecar导致的harness断言失败和git bundle错误全部保留。

READY/nonce只有与真实未回收child的/proc镜像、固定embedded bridge、原sealed-FD执行/collector与终态一起才构成本机连接；同UID、管理员、kernel、动态库仍可信假设。公开Fresh枚举与JSON不能当后续评分能力，下一接口须接实际私有Persisted/live阶段。秒级进程CPU上限也不能冒充纳秒合同、整个后代树/重试/准备/GPU完整成本。

现有签名意见、funded metadata和限定IntegerModelV2的composition都不能替代dense模型的Evaluation源owner。下一片已冻结独立Evaluation/label-owner合同，开始做原owner随机隐藏标签承诺与一次评分记录；低熵标签的裸SHA可被枚举，不能称为秘密保管。该片尚不能发独立usefulness、adoption、FinalUse或结算资格。

### 12.6 权重编辑对BP的真实模型比较正在准备，尚无结果

已经冻结公开Qwen/Qwen3-0.6B的精确revision c1899de289a04d12100db370d81485cdf75e47ca以及原Git/LFS身份，隔离下载safetensors/tokenizer。第一轮PyPI连接超时和原wheel超时完整保留；官方PyTorch同版本不同build的替代artifact在任何模型执行前另行冻结，不能冒称与PyPI wheel字节相同。准备成本独立记账，不当训练加速。

实际config明确tie_word_embeddings=true。直接编辑共享输出tensor会改变输入表示，违反固定特征闭式更新的前提；固定头残差、内部权重编辑、BP必须分别定义并验证零编辑一致性。尚未执行语言模型fit或得出BP优势。后续必须包括teacher/学生前向、on-policy状态、目标构造、编辑求解、候选验证、推理与保留任务全成本，且先冻结训练/验证/fresh划分和接受规则。

当前系统仍缺真实授权异构teacher轨迹、可扩展共享生成表示、teacher-free未见任务泛化、自适应真实网络组织、全来源长期权利、独立效用与Sybil/结算资格，以及原共识与生命周期义务。已关闭的有限数值或本机权限接口不能被累计成“所有大模型长处已经融合”或全部blocker关闭。
