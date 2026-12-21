# Neural Circuit：数值路由、持久执行和分布式编排的源码边界

日期：2026-12-21。固定研究基线：`69be5a4083944f4bed5c1cc6077933b006afd23b`。

本核查补充仓库现有训练和来源审计，回答“Cell 之间是否已经形成可运行的 Neural Circuit”。结论是：**已有实际数值路由器、持久控制图和领取结果不确定时的恢复入口；把这些模块与当前可用的训练产物接成宿主执行链，仍是明确的集成工作。** 它们提供了可实现的基础，不能仅凭同名概念推断已有自动组织生长或 foundation model。

这是源码与调用位置核查，不是新性能实验，也不把已有测试的源码当成本次执行结果。文件身份和完整符号检索结果分别保存在 [source-index.json](circuit_runtime_audit/source-index.json) 与 [symbol-callers.txt](circuit_runtime_audit/symbol-callers.txt)。

## 1. 三种 Circuit 必须各自成立

| 层 | 实际问题 | 69be 中的具体实现 | 本次核查结论 |
|---|---|---|---|
| 数值组合 | 输入特征如何经过 router，选择并计算一个 Cell | `hepta-intelligence/src/cell_circuit_route.rs` | 使用真实 `CellHeadV1::evaluate`；已有请求、特征、候选集合和策略绑定 |
| 持久执行 | 哪个节点已领取、哪个分支已提交、断线如何核对 | `hepta-automation/src/neural_circuit.rs`、`circuit_v2.rs`、`circuit_v2_recovery.rs` | 有有界图、持久 activation、租约/fence、完成记录及专用 reconciliation |
| 物理分布与学习 | Cell 放在哪台机器、如何训练、如何评价联合变更、何时扩大结构 | 需要现有训练、artifact、Automation、Fleet 等宿主联接 | 上述模块本身不实现自动 placement、在线结构学习或可用性奖励 |

V1 控制图把节点角色编译到已有 TaskFlow，保留既有执行 owner；它不是另一个数值神经网络。V2 使用端口 schema、同轮 DAG 和显式正的 feedback delay 描述带轮次的有界运行。数值 router 是另一层，不能把“有 Decide 节点”直接等同于“该节点运行了学到的模型”。

## 2. 数值 router 已具备什么

`CellCircuitRoutePolicyV1` 把一个实际 router head 和有序子 head 列表冻结进策略。router 的 action width 必须等于分支数；edge 与 Cell 身份不得重复；子 head 共享输入宽度、encoder 身份和 generation，输出 action width 相同。输入/输出 schema digest 必须有效。

`evaluate_route` 用真实 head 得到 logits，然后按策略的 margin/uncertainty 规则选 edge 或 abstain。`greedy` 版本对相同效用采用被冻结的首个分支顺序，仍保留 native uncertainty 的弃权规则。策略 digest 和候选集合 digest 绑定分支次序，因此调换分支不是同一策略。

生成的 `CellCircuitRouteDecisionV1` 私有字段绑定策略、request、input、feature、Cell roster 和 router output。`evaluate_selected` 重查同一绑定后才计算所选子 head；未选子 head 不被计算。现有测试源码覆盖 request/feature/roster 改变、同分与 uncertainty、未选分支不执行、所选分支数值错误原样返回、重复身份及不相容 encoder 拒绝。

这是一段真实的选择性数值计算，但它的 API 是纯数值接口。它不检查某个训练源现在是否仍获准，不替调用者写持久决策，也不授予外部 effect 权限。宿主必须在真正调用子任务或外部 action 前，把相应决策写入正确的 durable owner。

### 共享输入语义与独立输出语义

router 的输出可能是 `route:a / route:b`，子 Cell 的输出可能是 `read / abstain`。两者可以共享完全相同的输入特征计算。不能把 action schema 塞进 identity encoder 的语义身份，否则同一输入变换会因输出用途不同而被错误地判定为不同 encoder。

本轮来源 ridge 接线的 v4 候选据此把 encoder 身份限定为有序 features 与 identity Q24 normalization；有序 actions 仍进入学习 contract 和 canonical Replay parameter scope。相关实际 Agentd 测试核对相同 features、不同 actions 及 action 反序对应同一 encoder，却具有不同 contract/scope；改变 feature 顺序改变 encoder。该修复解决输入复用与输出权限耦合的问题，尚不等于完整 Circuit 宿主已联通。

### 独立训练时钟尚不能直接组合

当前 V1 router 要求全部 head 的 generation 相同。一个 Cell 更新到 generation 3、另一个仍处于 generation 2 时，即使输入 encoder 完全相同，也不能直接放进同一个 V1 策略。这是现有接口的真实约束，不应简单删除检查或改写 generation 数字来让它通过。

后续可以选择整组发布新的 Circuit bundle，或新增明确的 per-Cell version vector，并把 encoder generation 与 head parameter generation 分开。无论采用哪条路，都要冻结真实 head digests、schema、source 依赖和运行状态转换方式，再对完整候选 Circuit 做评价。已有 [编辑可行性分析](CIRCUIT_EDITABILITY.md) 给出了两个各自改进的 stale 子更新合并后变差的反例；局部通过并不传递为联合通过。

## 3. 持久控制图已有恢复入口，不能误判为永久卡死

普通 `claim_next_circuit_activation_v2` 只领取 `ready` activation。在进程领取后结果尚未落盘就退出的情况下，原 activation 保持 `claimed`。仅看该函数，会以为过期租约后的新调用永远取不到任务；本次进一步核查找到了已有的专用 `claim_circuit_reconciliation_v2`，因此**不把这一现象报告为新缺陷，也没有为了它改动原实现**。

该专用路径的语义是：

1. 核对原 run、activation 和原 input digest；只接管真实 `claimed` 项，不把它重置为 `ready`。
2. 活着的相同 fence 只回读，不续租。接管已过期租约需要严格更高的 generation，owner epoch 不下降，且新租约止于 Fleet lease。
3. 使用原执行方保留的结果完成 activation；函数本身不再次调用模型或执行 effect。结果缺失或不确定时继续 pending，不能猜成失败并重发。
4. durable completion 的相同回读与新的写入分开：已有相同 completion 可以作为历史事实重读，新完成仍须当前 fence 与租约有效。

已完整阅读的专用测试源码包含冷重开、错误 input/activation、旧 fence、时间回退、Fleet 到期、竞争连接只产生一个接管者、terminal completion 在租约过期后回读以及冲突完成拒绝。这些文件在固定基线中已存在；本次这一步没有重新执行它们，也没有把它们计入新增通过数量。

## 4. 实际调用位置显示剩余联接边界

在精确 69be 完整源码的 `codex-rs` 下，以 `*.rs` 为范围进行 gitignore-aware `rg` 检索：

- `CellCircuitRoutePolicyV1`
- `claim_circuit_reconciliation_v2`
- `CircuitDecisionReceiptV2`
- `evaluate_selected(`

检索成功，得到 38 行、4,256 bytes，SHA256 为 `6c91684bf15c98edce5dcb21ef2fc181d5b43524d472fda013c41ded446511d2`。命中为定义、导出与测试，没有观察到生产宿主调用。这个结论严格限定在上述基线、Rust 范围和符号集合，不扩展成“所有语言、所有分支、所有部署都不存在调用”。

因此，最直接的工程增量应补一条真实宿主路径，把原有模块连接起来，而不是再增加一个同名 Circuit 抽象。所需闭环是：

| 顺序 | 具体连接 | 验收所需的实际证据 |
|---|---|---|
| 1 | 从现有 artifact owner 载入一个冻结的 router/children bundle，重查各自 source 当前性 | 冷重开后同一 bytes/版本/来源，任一撤销阻止新使用 |
| 2 | 由共享 encoder 产生一个请求绑定的 batch，执行实际 router | 原始输入、feature、roster 和 route decision 对应；不是调用方给定 logits |
| 3 | 转换成绑定同一 Circuit definition 的 `CircuitDecisionReceiptV2`，先完成 durable Decide | 提交失败时不调子任务；成功回读仍指向同一 edge 和模型 |
| 4 | 只执行已选子任务；结果不明走 reconciliation | 断线后查询原请求结果，不额外生成一次 effect |
| 5 | 在原有 FinalUse/效果 owner 处完成当前权限校验 | durable route 本身不充当执行授权 |
| 6 | 从真实结果归因并生成候选更新，冻结整个新 bundle 评价 | 联合更新相对实际已安装 parent 通过；拒绝时原 bundle 不变 |

本轮 `shared_ridge_*` 工作先补来源到数值头的真实 owner 路径；它只提供有界的 identity-feature/one-hot action 学习，不能被当作上表所有环节都已完成。

## 5. 如何提高 Cell 之间的效率

应分别优化训练交换与推理关键路径。

**训练交换。** 对相同 feature basis、目标定义、样本权重和 prior 的 ridge 问题，各节点可交换可合并的精确统计量。设增广特征维度为 `d`、动作输出数为 `k`，节点 `i` 的行矩阵为 `X_i`、标签为 `Y_i`：

$$
G=\sum_i X_i^\top X_i,\qquad H=\sum_i X_i^\top Y_i.
$$

所有底层行必须按实际成员去重、分片；正则化只能对合并后的问题施加一次。它不要求统计意义上的样本独立，却要求各分片代表的行没有被重复计数。训练样本相关性和资格评价中独立验证组是另一件事。

这只在固定 basis 下成立。encoder 任意改变后，旧 `G/H` 通常不足以构造新特征的统计量；已知线性变换的特例见现有理论说明。异构 Cell 也不能因为 tensor 形状相同就直接平均参数。

作为**拟议 packed wire layout 的字节预算**，若对称 `G` 只传一侧、每项统计量用 16-byte 整数，忽略 provenance/样本成员/版本开销，则：

$$
B_{stats}=16\left[\frac{d(d+1)}2+dk\right].
$$

对 64 个非 bias 特征，`d=65`，`k=16`，得到每个分片 **50,960 bytes**；这不是当前网络实测或现有 wire format 的声明。若原始行按 64 个特征加 16 个目标、每项 8 bytes 发送，则每行 640 bytes，平均每个分片至少 80 行时，这个仅计算数值部分的 packed 统计表示才更小。还必须另计成员证明/实际来源记录、重复检查、当前性和撤销处理。

若仍用 `k=16` 而把非 bias 特征扩大到 4,096，`d=4,097`，同一拟议布局的数值部分就达到 **135,364,880 bytes/分片**。因而“用户更多便交换更多宽矩阵”不自动得到可扩展系统。应先选择有任务语义的小读出、共享稳定 basis、较粗的分片汇总和足够的每片有效行数。压缩或 gossip 若改变统计量精度及权重，必须明确它已经是近似学习规则并重新评价。

**推理路径。** 延迟主要取决于被选择路径上的依赖，而不是注册了多少 Cell。频繁交互的 Cell 应在同一进程或同一机器完成共享 encoder 和局部路由；跨较慢网络的边应该以完整子任务为单位。逐 token、逐神经元跨设备往返会把 RTT、排队、序列化和冷载入放进关键路径。应实际报告所选路径的 compute、传输、排队、载入和恢复开销，不能把并发机器数直接当成加速倍数。

当前 numerical router 已经只计算所选 child，这提供了选择性执行的基础。共享 encoder 的批次还需要正确绑定 Cell roster 与请求。HIA 可以用来实现有明确范围的 feature/moment/readout 原生算子和输入/输出契约；本轮 Q48 宽累加与完整流测试给出了其中一个功能正确性的例子。它没有替代统计评价，也没有建立真实 WAN 下的训练时间优势。

## 6. 对自动形成组织与新基础模型的含义

已有模块允许把未来目标分解成可检验的研究假设：新 Cell 是否增加覆盖，router 是否以有限成本找到合适专家，组合是否保留旧任务，新增数据是否带来可复用能力，结构复杂度是否被实际收益支付。Cell 数量、轨迹数量和执行量都不是这些命题的替代量。

工程上可以让结构搜索提出新 Cell、拆分/合并或新的 edge，但候选必须连同共享 encoder、router、子模型、状态 reset/继承规则一起冻结评价。遇到相同可见 feature 对应互相冲突的教师动作，先判断是否缺少上下文或目标条件；强行把全部教师写到同一个确定性输出上，并不能“综合所有模型的长处”。

形成一个有用的模块化系统是合理的研发目标。形成可泛化的新 foundation model，还需要真实、多任务、有来源许可的数据与反馈，持续 representation 学习或可论证的特征扩张、质量匹配的强基线，以及真实多用户部署后的数据增益和成本曲线。本次源码核查把这些目标落实到具体接口和验收证据，仍保持它们与已完成的数值、权限和持久化工作分别可核验。
