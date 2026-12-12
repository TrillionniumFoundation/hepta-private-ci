# Hepta 分布式在线学习：本轮实修、可组合条件与真实剩余距离

核查日期：2026-12-04。本文区分已发布 main、未合并候选、实际执行结果和研究推导。
没有将小时任务、长时间占机或旧实验计为本轮成果。新实验都对应具体可证伪的问题。

## 1. 结论与审查范围

在用户使用现有 AI agent 的同时，以明确授权的可见轨迹训练小型 Cell，再通过可验证接口、独立评估和当前版本采用共享能力，是可以实施的方向。Hepta 的固定表示、小型动作读出、来源统计、冷 artifact 和权限组件提供了有价值的基础。当前实现还没有把同一个多来源 Q24 候选贯穿真实采集、训练授权、持久化、冷评估、运行时采用、独立用户的最终使用与净收益结算。

“用户和 Cell 越多，必然自发形成新 foundation model”不是现有代码或论文支持的结论。新增独立信息、正确监督、兼容表示、可学习路由和成本约束是可能产生增长的机制；重复轨迹、教师冲突、坐标不兼容和错误激励都能使增加节点产生负收益。

审查覆盖完整 tracked 路径盘点、关键符号的固定源检索、训练/授权/评估/采纳/结算调用链，以及原始回归和 CI。Chain 基线有 42,643 个路径、1,853 个 Rust 路径、1,905 个 Python 路径、41 个 workflow 和 26 个当前 workspace package；Hepta 第一阶段原生资格对 11,708 个输入条目、第二阶段对 11,721 个输入条目做了完整前后清单比较。**这些是覆盖盘点，不是逐行审完全部源代码的宣称。** 未执行全 Rust workspace 或全部平台测试。

| 仓库 | 本轮实现基线 | 核查时 main | 本轮交付 |
|---|---|---|---|
| hepta-private-ci | `7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4`，[#8014](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8014) | `494689d10dde0883f9140b9ed6c42f1c97833fac` | 多来源 proposal、独立保留路径及本目录证据；未把候选当 main |
| Trillionnium-Chain | `c57031678aee09fb04493fda049d67258f8588cf`，[#1067](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1067) | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | [`d078e4effd39192d3193688c43840a9d37f4509d`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/d078e4effd39192d3193688c43840a9d37f4509d) |

## 2. 本轮已经修复并验证的代码缺口

### 2.1 多来源统计进入真正的 proposal、retention 和 replay

此前 `CellHeadActionOnlySourceSetV1` 能合并多个来源并拟合，但 proposal adapter 只接受单一来源。新增 `new_for_action_only_source_set` 保留全部原始 source context 和 row assignment，验证完整原始训练行的 union，再进入既有冷解码、paired retention、参数 mask、单次尝试与精确重放路径。

新的 source-set domain 绑定父 artifact、共同消费者、head binding、来源集合和统计身份。撤除部分行后，旧 raw dataset 会拒绝；剩余仍有多个来源时可以提案。没有用伪监督把来源集合包装成一个来源，候选仍是 `DENY_ALL`。本轮同时逐字节组合 #8013 原有 failed-attempt replay 修复，不将它记为新发现。

原生原包入口 `just test -p codex-hepta-neuron --locked --offline --test-threads 2` 实际通过 **388 项，零失败、零跳过**：380 项基线、1 项已有 replay 修复、7 项新增 source-set 测试。包含真实冷 action-head 调用、原始来源归属改变、部分撤除、非首来源训练污染、失败重放和精确预算边界。含编译的 wall time 为 51.949 秒，测试自身 17.945 秒；1 CPU quota、4 GiB，没有 GPU 或教师调用。scoped fix 与最后格式化均成功且源码未改变。

完整结果、三个 11,708 条源清单、原始日志和资源说明见[第一阶段原生资格](../cell_source_set_proposal_20261204_5362/README.md)。证据压缩包拆片以满足原有 500×1024-byte blob 限额；重建后与原完整包 SHA256 一致，没有放宽门禁或重跑旧测试。

### 2.2 Chain 普通预测证据的发布前检查

此前 Circuit 节点有更严格的 token/runtime 验证，普通 paired prediction 中一些相互矛盾的运行声明却能通过：伪造 external-effect 标志、不同 generation cap/protocol、布尔或负 token 数、矛盾终止标志，以及非法 elapsed time。对行与 END 重新计算哈希并不能修复语义矛盾。

修复将普通预测与其原 frozen model 的配置逐行比较，拒绝这些矛盾，并在 COST、DELIVERY 生成前执行。后续独立审查又修复 EOS=true 但输出数为零，以及模型与输出都填写同一个不支持 protocol 的情况。legacy 原件没有保存 token 数组及完整 EOS 身份，因此该修复证明的是声明与配置一致，不是独立重放 tokenization 或证明物理计算。

原代码上 7 个回归方法出现 28 个失败子例；首次修复后相关 73 项通过，随后当时完整 181 个 development 方法通过。最终两个边界修复由 23 项 plain/publication 回归及 18 项原 current-source controls 覆盖；最终方法清单为 184，不能说先前 181 项运行覆盖了后来所有字节。

修复已发布到独立分支，精确 tree 为 `7314e8294266d6b66196bcfd0dd610d45515d606`。自动触发的 [Archived consumer and ledger readback](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47434286217) 成功，真实日志包含 7 项和 84 项通过。没有运行新的原生支付或 GPU 训练。详见 [Chain 修复和原始证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d078e4effd39192d3193688c43840a9d37f4509d/evidence/plain-prediction-contract-20261204-5362/README.md)及本目录 `CHAIN_PUBLICATION.json`。

## 3. 从总保留到逐来源保留：本轮找到的可达反例

总损失下降不保证每个来源保留。这不是抽象担忧：一维、两个动作、当前 ridge 和 Q24 语义即可精确构造。

父动作输出为 `a0(x)=(-3/4)x+3/4`、`a1(x)=1-a0(x)`。取 lambda=2，三个不同 row ID 的 x=-1/2、标签 action1，三个 x=+1/2、标签 action0。带父 prior 的精确最优候选恒为 `(9/16,7/16)`，所有数都能由 Q24 表示。

| 保留来源 | 输入/标签 | 父平方误差 | 候选平方误差 | 结果 |
|---|---|---:|---:|---|
| A | x=0，action0 | 1/8 | 49/128 | 增加 33/128，原正确 argmax 仍正确 |
| B | x=1，action0 | 2 | 49/128 | 下降 207/128 |
| 合计 | 两条独立保留输入 | 17/8 | 49/64 | 即使最大总误差增量为零，仍通过 |

这证明 aggregate 门不能提供逐来源的数值保证。独立复核记录在 `SOURCE_SET_INDEPENDENT_REVIEW.md`。

据此新增独立严格 profile 与 `new_for_action_only_source_retention`。私有 group 从真实构造的 normalized contribution 和完整 paired rows 派生，绑定该 contribution 的 context、统计 digest 和行内容；全部来源必须恰好覆盖、每组非空，所有声明的 retention 行必须一一归组。未知来源、重复组/行、缺失/改写行、旧 shard、撤回后的旧统计和训练输入污染均拒绝。分组顺序和等价来源分片保持身份，改变行归属改变身份。旧 aggregate API 保留原语义。

新路径对每组要求 `loss_after <= loss_before`，同时保留原 aggregate、原正确 argmax、输出幅度、冻结通道和精确请求 replay。每行仍只执行一次 parent 和 candidate，新增组累加/比较纳入声明的 `2r+s` step bound，额外 owned payload 上界为 768 bytes；这仍不是全流程物理 CPU 指令计量。

独立原生原包运行已通过 **395 项、零失败、零跳过**，含七项新回归，实际用原 fitter 复现“旧 aggregate 接受、新严格 profile 拒绝”的上述反例。原运行含编译 wall time 58.545 秒，测试自身 18.210 秒、child CPU 42.468 秒，1 CPU quota、4 GiB、无 GPU。11,721 项源输入在测试前后逐项相同。该结果由第二阶段独立原件支持，不继承第一阶段 388 项资格；详见[严格保留资格](../cell_source_retention_20261204_5362/README.zh-CN.md)与 `STRICT_SOURCE_RETENTION_REVIEW.md`。

scoped fix 通过且完整源清单不变；其后的全树扫描使外层 finish 作业超时。确认原作业已终止后，只补做最后格式化与六个变更文件身份/Git 差异范围检查，均通过且最终源与被测源一致。没有重跑 test 或 fix，也没有把原超时作业改记为成功。

这里的平方误差不是任务成功率或真实用户效用。逐组零增长是明确选择的保守策略：可能不存在有参数变化且满足所有组门槛的候选，正确结果可以是拒绝/不更新。源分组的内容承诺也不自动认证其成员关系为真。

还必须区分 **source context、真实用户、真实 grant**：一个 context 可含多个 source_digest，同一 Memory grant 也可能被多个 context/run 引用。即便逐 context 检查全通过，也不能未经真实 owner 映射就称为“每个用户绝不退化”，更不能推出未见任务泛化保证。

## 4. 为什么旧持久化 owner 和跨用户组件不能直接拼接

独立审查定位到的不是缺几个状态字段，而是输入/授权/模型族不一致：

1. 旧 durable owner 只接受单来源 raw action-only，明确拒绝 statistics-backed learner。其 wire 只有一个 supervision 和一对 source owner/authorization ID，预算重算包含逐行 moments 累积。SourceSet 的 domain、base、来源集合、数据身份和 moments 预算均不同，解除 guard 会破坏原约定。
2. 较新的 `with_model_update` 将实际 propose 与 persist 放在真实 `AuthorityLeaseVerifier.with_verified_use` 的消费闭包中。另一个未测试恢复 checkpoint 退回成两次 read 后直接 propose，且 preview accessor 不兼容；不能把它作为已验证集成版本移植。
3. Memory 的真实读取/重验证是 async，绑定 consumer agent、workspace、purpose、policy revision。缓存 digest 或 `SharedExperienceUse` 不是新的训练许可。Replay、ModelUpdate、Export、Adopt、FinalUse 的许可各有用途。
4. moments 在 learner 构造前已处理来源数据。如果政策要求训练数值工作在 ModelUpdate lease 内，就应先形成 raw intent，消费许可后在闭包内生成 moments 和候选；仅给最后 solve 加 lease 不覆盖前面的处理。
5. 已有跨消费者复用组件带真实签名、独立 Replay grant、current registry、撤回和 ACK，但对象是 tabular terminal family。其 OPE 正例使用手工构造行，runner 没有执行 Q24 父/候选模型。它不能替代真实 B 的 paired cold-run。
6. `FrozenCellActionHead::from_bytes` 是数值冷解码；真实 runtime 的 selection、route CAS 和 FinalUse 消费还需要该模型族的 adapter。具有相同 artifact digest 不会自动把不同 family 接通。

最小接线方案、精确源码身份及未测试 checkpoint 的限定见 [owner 接入分析](OWNER_SOURCESET_INTEGRATION.zh-CN.md)与[跨用户评估分析](CROSS_USER_EVALUATION_GAP.zh-CN.md)。实际应复用已有 crypto、Memory 和 owner 机制，补独立 SourceSet profile、来源依赖及 row 关系、真实消费闭包、持久化和 Q24 runtime adapter；不另造一组自证成功的布尔值。

## 5. 在线模仿如何产生可用监督

旁路可以采集获准观察的 prompt、公开响应、工具调用、工具结果、时间/因果顺序和任务 outcome。不能假定获得第三方 agent 的隐藏思维链、logits、内部状态或可自由传播的训练权。单条记录应绑定真实来源与当前 policy revision、behavior model/version、动作前观测、target recipe、encoder/feature ABI、原件承诺和撤回依赖。

输入必须限制在动作前实际已知的信息。最终答案、之后的工具结果或成功标志可以作监督，不能倒灌到本轮决策特征中。只有教师演示时，学生犯错后的状态不在训练分布内；需要有界学生 rollout，再得到可验证结果或获准教师反馈。

[DAgger](https://proceedings.mlr.press/v15/ross11a.html)和 [GKD](https://arxiv.org/abs/2306.13649)提供了这类分布差异的理论/训练基础。12 月 1 日的 [CP-MOPD](https://arxiv.org/html/2612.01698v1)在学生轨迹上动态选教师、过滤冲突监督，约 60% token 监督被 mask 时仍获得改善。它支持重视监督质量，不证明任意闭源 agent 轨迹都能直接拼接，也不是去中心化免 BP 系统。

对 A→B 的真实验收，应先冻结候选/parent、B 的独立任务与评分、split/exposure 和成本规则，再让同一原生 family 冷执行 parent/candidate，记录真实 outcome。B 不能参与该候选的编辑选择，测试输入不能与训练输入、派生副本或未来泄漏重叠。重新命名 row ID 不产生新样本。

有限保留门只保护声明的样本。若要作总体受益结论，需要按独立用户/任务簇而非重复 token 计统计单位，报告差值区间和成本，控制多候选/多来源选择。反复用同一 holdout 选编辑会把它变为开发集，增加运行小时数不能恢复其独立性。

## 6. 高效 Neural Circuit 需要学习什么

学习通信图和推理功能图必须分别设计。前者交换数据矩、梯度或编辑程序；后者决定一个请求激活哪些 Cell、传什么消息、在何处作最终动作。网络连通与 gossip 收敛不证明形成了认知分工。

合理的初始目标是稀疏路由、稳定接口、有限跳数和局部专长：

\[
\min_{\theta,g}\;\mathbb E[L(y,\widehat y_{\theta,g})]
+\alpha\mathbb E[\mathrm{compute}]
+\beta\mathbb E[\mathrm{bytes}]
+\gamma\mathbb E[\mathrm{latency}],
\]

并将 retention、权限和资源上限作为接受约束。权重由实际任务合同设定，不把不同成本单位直接相加。请求内固定 graph/model generation；只激活少量专家；对消息显式声明语义、encoder、shape、量化、来源、有效期和版本。异构大模型的相同维度 latent vector 不具有自动兼容性。

**一个有用的结构边界：**若图固定、每个节点仅对共同输入及上游消息作 affine 变换，且没有输入相关路由或非线性，那么任意有限 DAG 仍等价于一个 affine 映射。证明可按拓扑序代入：affine 的组合和求和仍 affine。固定可逆线性反馈的解也如此。因此单纯增加线性读出节点不会凭空创造新非线性表示。Hepta 可以利用已有非线性编码、状态、条件路由和可解释算子扩展能力，但必须测清收益来自哪一处；这不是断言 Hepta 的全部组件均为线性。

Circuit 学习的必要对照是相同数据/预算下的单模型、同专家固定路由、学习路由，再加删边、消息置换和冷版本扰动。只有边干预改变真实结果，且增益不能由额外参数、实时教师代答或更多工具调用解释，才支持电路有功能贡献。组织结构还需跨任务持续的专长和分工，而非一张不断增大的连接图。

[DiLoCoMoE](https://arxiv.org/html/2612.01273v1)在约 78M 参数、单 GPU 模拟 2/4 worker 的受控设置中显示低频同步可行，同时发现专家层比共享层更滞后会显著退化，单独改 router 同步没有解决。它不是实际广域网络测速；该结果支持协调版本和实测字节，不能推出任意异构节点自发形成基础模型。

## 7. 哪些更新可以真正免 BP

固定增广特征 `z=(phi(x),1)`、共同 parent `W0`、lambda>0 时：

\[
\min_W\sum_t\|Wz_t-y_t\|^2+\lambda\|W-W_0\|_F^2,
\qquad
W_*=(\sum_ty_tz_t^T+\lambda W_0)(\sum_tz_tz_t^T+\lambda I)^{-1}.
\]

实际实现用线性求解而非显式求逆。在线 RLS 的单样本更新可到 O(d²+md)；当前小维度 action-head 可使用这类有界无 BP 学习。它不解决 encoder 丢失信息、长程 credit assignment 或任意新表示的学习。改变 encoder 或父坐标后，旧统计量必须重新获得合法解释，不能只改一个 digest。

本轮进一步推导了保护投影 `P=P^T=P²`、`PK0=0` 下的正确并行编辑。定义 `Gi=PKiKi^TP`、`Bi=RiKi^TP`、`Ni=Gi+lambda I`，局部 `Di=BiNi^-1`。在共同父模型、坐标、投影和目标下：

\[
D_*=[\sum_iD_iN_i](\sum_iG_i+\lambda I)^{-1}.
\]

共同 prior 只加一次。用未投影协方差作归一化可以把更新带出保护子空间；简单标量平均在共同 P 下仍保留子空间，但通常不等于中央最优解。两个标准库 Fraction 精确例子区分了这两个命题，耗时约 0.001 秒，没有模型/GPU。完整推导及原结果见 [PROJECTED_MERGE.zh-CN.md](PROJECTED_MERGE.zh-CN.md)。这是简化目标的证明，不是复现 [FedAlphaEdit](https://arxiv.org/html/2610.11033v1) 的大模型分数；该论文还暴露多层漂移、稠密通信和隐私假设边界。

### 最新直接权重编程证据

| 一手资料 | 证据支持什么 | 不能从中推出什么 |
|---|---|---|
| [WSP 作者报告，11 月 2 日](https://rikiyat.github.io/blog/weight-space-programming/) | 定位并修改特定模型的循环行为，少量权重可改变表现 | 任意模型或全部能力均可相同方式修复；WSP 概念本身不排斥梯度 |
| [Exploring WSP，11 月 6 日](https://arxiv.org/html/2611.09382v1) | 局部编辑搜索与失败案例；开发集提升可能不迁移到留出集 | 用少量前向请求数当全流程 FLOPs；只报告赢家而省略失败搜索成本 |
| [WeightCode，11 月 26 日 v2](https://arxiv.org/html/2611.25476v2) | 结构化任务中直接安装新能力；复用程序重新定位坐标优于盲贴权重 delta | 从零训练通用基础模型已经被替代，或任何新算子都能与旧能力组合 |
| [ROME](https://github.com/kmeng01/rome/blob/main/rome/compute_v.py)、[MEMIT](https://github.com/kmeng01/memit/blob/main/memit/compute_z.py)、[AlphaEdit](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) 官方代码 | 最终矩阵更新可解析，但目标隐向量仍使用 Adam/反向传播 | 将“最后一步闭式”称为“全流水线免 BP” |

WeightCode 的正面结果需要认真对待：不能继续笼统说直接编辑只能修 bug、不能增加能力。它在预先声明的结构和任务知识下提供了新能力安装与后继编辑实例。对 Hepta 最有价值的方向是**可重放、会检查当前模型坐标的编辑程序**，附可执行前提、保留门和失败结果，而非在不兼容模型之间分发固定数值差分。论文的有限任务结果仍不提供“综合所有模型长处”的通用保证。

训练时间优势必须比较达到相同质量与 retention 门槛的完整成本：采集、编码、编辑发现、solve、所有候选评估、通信、验证、冷加载/采用和后续推理。一次 matrix solve 快，并不能抵消高成本搜索、教师 API 和多轮验证。BP/LoRA 基线要获得相同数据、任务和选择预算。可以摊销编辑程序发现成本，但必须说明复用次数和表示变更导致的失效条件。

## 8. HIA 的实际价值与本轮不可冒称的结果

HIA 适合表达有界确定算子、整数/量化语义、类型化消息、可审计权重变更和低层执行约束。对 Q24 head，乘法宽度、溢出、除法舍入和版本一致性直接关系到跨节点重放；具有明确语义的 native kernel 可减少歧义。

现存 direct backend profile 的外部 ABI 是整数/bool scalar 输入和最多一个 scalar/unit 输出，面向 x86_64 Linux，声明 universal backend refinement 尚未证明。它不是已经具备所有大模型 GPU 张量训练算子的证据。编译、冷加载、数据转换、验证与缓存失效都须计入与 Rust/普通原生实现的比较。

本轮用原完整参数、原 request key 重观测 Q24 bridge emit：仍是 `HIA_OPERATION_UNKNOWN`，host=x230，job=`1a23fc0978a-e37d-81db`，request SHA256=`82d1ec106e883de6cfddd509bcf14a8993bfe4a9ef6f8881857135a5a11899ac`。原 job 目录读取失败，不能把目录缺失当执行成功或已证明从未执行。backend/language discovery 也返回终态输出无法认证；manifest discovery 成功不代表 native emit/evaluate 成功。原始观察在 `HIA_OBSERVATION.json`，没有换请求键重复启动。

因此本轮没有测得完整 Cell 的 HIA 原生加速，也没有用另一个小 kernel 的成功替代这个未确认操作。HIA 的作用是明确执行与验证边界；监督质量、跨用户泛化、路由组织和共识安全仍需要各自证据。

## 9. Proof-of-useful-work 应由什么事实支持

要区分完成工作、工作原创/未重复、对独立需求有净效用，以及该效用符合共识规则。哈希、签名、训练日志或评估回执主要提供身份和完整性，不自动证明计算不可伪造或产生了泛化收益。[Proof-of-Learning 的后续攻击研究](https://arxiv.org/abs/2208.03567)说明不能把训练记录本身当作廉价可验证的计算困难性证明。

先闭合应用层有用工作合同比较现实：锁定 task/parent/candidate、隐藏验收/retention、贡献去重、来源/current owner、全链路成本、独立评估者和实际采用。完成但无增益可按合同支付评估成本；学习增益奖励须另有证据。重复注册账号/Cell 不能创造独立信息或新贡献。

Chain 当前配置明写 `runtime_implemented=false`、`work_profile_qualified=false`、`active_consensus_implementation=null`、`public_testnet_ready=false`、`release_ready=false`。已有 development 路径的 NoGain、training_units=0、chainwork=0 没有被本次补丁更改。签名需求仍可能来自串谋或自造需求，链上承诺也不消除评估泄漏和 Sybil。

已知成本缺口仍包括验证、分发和部分初始化。若这些支出没有入账，就不能按 worker CPU counter 宣布整个系统比 BP 便宜或已产生经济净收益。

## 10. 严格关闭条件与本轮资源决策

| 尚未闭合的目标 | 当前可定位的边界 | 真正关闭所需证据 |
|---|---|---|
| 真实多来源训练授权 | context/row 内容绑定不是 Memory grant，旧 durable profile 是单源 | 当前真实来源依赖、Decision→row 投影、所有 source 重验证，ModelUpdate 消费闭包覆盖规定训练工作 |
| 多来源持久化/恢复 | 进程内 replay 已有；旧 journal/domain/预算不兼容 | 新 profile 冷 decode、完整 observations 与 source assignment，crash/重启/并发/过期/撤回负例 |
| 同一个 family 的采用与 FinalUse | 数值冷加载有，Q24 生产 route adapter 缺失 | exact artifact 经真实 selection/CAS/current owner 采用，受授权最终消费，重启和撤回后正确拒绝 |
| 独立 A→B 收益 | source_scope 可异于 consumer，但当前 OPE 正例是合成 | 真实 B 独立冻结任务、paired native 调用、无泄漏、retention 和净成本；不能由手写 OPE 行封口 |
| 历史遗忘 | 当前来源 subtraction 不去除父模型及派生版本影响 | 干净 anchor、完整 lineage、按实际逐轮舍入/接受算法重建与后继失效 |
| HIA 原生结果 | 原 emit UNKNOWN；原 operation 仍无可信终态 | 同一原操作的可信终态、精确源/机器码与同语义测量，不创建替代成功故事 |
| 完整候选 CI | 原生定向资格和 Chain 小 CI 通过；Hepta Bazel 固定 OCI image pull 401 | 镜像供应/凭据问题真实解决，再让精确候选原 gate 通过，不改检查含义 |
| PoUW 与公共共识 | 现为 development fee/NoGain；mainline 明示未实现 | 抗重复/串谋/Sybil、独立需求和效用、完整成本与共识安全约束 |
| 自发 Circuit / foundation model | 有可研究机制，无真实扩展实验证据 | 等预算基线、删边干预、跨域持续学习、独立推理、随独立用户扩展的可重复收益 |

本轮先发布独立精确源分支，没有打开新的大 CI PR：Hepta 现有 #8014 blocking run `47362042885` 的固定 OCI image 拉取为 401；按本次改动及已核查的 workflow/PR 范围，Chain 新 PR 预计触发 24 个 workflow，其中有 180/240 分钟上限。Chain 分支发布实际只触发相关的 5 分钟上限归档回读，并已成功。没有修改 workflow、绕过 required checks、强推 main、自批合并或把未运行 gate 标为通过。

当前这些剩余项包含实际缺失的生产 adapter、原始独立用户材料和无法认证的外部执行状态。保持这些状态准确是后续实现的必要条件；不能用新增一个成功标志、复制测试回执或固定二十小时运行时长代替它们。
