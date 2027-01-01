# 固定 7600：27 个 Rust 增量的独立生产入口审阅

## 审阅结论

固定 `325d08350a779e25d7b0089fd6dd7ace603ce958` → `7600a0becdf68f7afebb9ccc8baf6b96f397ffc5`。根代理完整树比较列出的 27 个 Rust 变化，恰好由两组构成：21 个 authored stopping 发布相关文件，6 个评估时钟衔接文件。本审阅逐字取得全部 27 份新文件、17 份被修改文件的旧版，核对 Git blob；另读取 8 份既有生产上下文和 6 份该阶段的说明/资格/源码清单。没有执行 Rust、重新跑实验、修改 main 或重新解释既有运行身份。

**新增的是两个具体工程能力：**

1. 有一个真实的普通 worker 入口，能在既有 Agentd 双持久 owner 中，把外部已授权的固定停止模型候选写入 artifact registry，再由另一进程加载实际持久字节作只读数值查询。
2. 有一个保持原签名/数据字节不变的双时间单位选择准备入口，分别用毫秒验证原生 ledger 数据，用微秒验证 longitudinal evaluation。

**它们没有合成一个自动训练、评估、选择、Cell 安装及下一任务采用的闭环。** authored 路径明确是 `DatasetIndependent`；既有 Memory Replay 训练路线仍有自己的来源、权限、账本和预测时重验要求。新的 Python 任意先验/精确重基产物也没有因此自动获得这个 Rust 固定九状态解析器的兼容资格。

本次发现两个容易被总体报告漏写的范围限制：发布基线硬编码为 `PublishedHcsnThreeStepModelV1`，所以现入口不是任意 generation 连续自更新接口；新双时钟函数在这 27 个增量中只有库出口和测试调用，没有原生 shared-owner 的生产调用者。

## 1. 源码与资格身份核对

两份提交内的 `SOURCE_MANIFEST.json` 已独立逐项核对实际源码 SHA256/字节数，**21/21、6/6 均一致**。这能确认当前 7600 的这些字节与该清单一致，不能替代对私人原始作业日志的重新读取。

| 组别 | 提交内资格记录 | 本次实际核验 | 应保留的限制 |
|---|---|---|---|
| authored publication | Rust 1.96，87 passed、0 failed、820 skipped，4 binaries；scoped fix/fmt 成功 | 21 源清单逐字一致；读完生产入口、5 个 runtime 方法、1 个实际三进程 CLI 方法、1 个 CLI 参数方法 | 是既有完整 190-member workspace 内的限定选择，不是全 workspace 通过；本审阅未重跑，也未取得私人完整 stderr，仅核对提交中的运行摘要与源码 |
| dual-time selection | intelligence-eval lib 162 passed、0 failed、0 skipped；其中新增 4 方法 | 6 源清单逐字一致；读完新实现、旧函数差异及 4 方法 | 无原生 shared-owner 新调用；fixture 使用合成密钥和 typed ledger facts，不是新真实用户结果 |

authored 资格没有抹掉原失败：第一次 selected candidate 集遗漏 abstain 导致 82/4；一次任务取消；一次 PATH 错误使 nextest 未运行；之后 86/1 的失败是冷进程错误复用 Fleet spawn generation。最终夹具按原 Fleet CAS 的 Running → Draining → Stopped → Starting 迁移并重写绑定的新进程描述符。源码没有放宽生产 fence。时间桥接资格也明确 scope，而未把 scoped 测试写成全仓通过。

证据：[authored 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/research/hcsn_authored_stopping_publication_20261231/QUALIFICATION.json)、[authored 源清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/research/hcsn_authored_stopping_publication_20261231/SOURCE_MANIFEST.json)、[时间桥接资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/research/hcsn_selection_time_bridge_20261231/QUALIFICATION.json)。

## 2. authored 停止参数实际进入了哪个 owner

调用链是已有 `hepta-infer-worker` 的显式 profile：

`native_cli.rs` 解析 publication/history → `native_cli_authored.rs` 打开固定描述符与文件 → 原 `run_until_shutdown` / `SharedTerminalProcessActivationV1` → `authored_stopping.rs` typed handle → 原 `SharedTerminalRuntimeOwnerV1` 的同一队列与 actor → 新 `hcsn_authored_stopping.rs`。

没有在旁边建立另一个存储 owner 或绕过原 Agentd bootstrap。输入中的 process agent ID/spawn generation 必须与原环境身份相符；publish 与 history 是不同的显式操作，混用 model/query 参数、相对配置路径、零摘要、重复选项均被拒绝。CLI 自身不签发 Generator 或 CURRENT。

发布前核心检查实际在源码中存在：

- candidate 必须与 baseline 同 kind，generation 恰好加一，唯一 predecessor 与 rollback predecessor 都是 baseline；artifact ID 和 payload digest 不得相同。
- candidate 与 baseline objective、原 Decision objective 一致。Decision 候选恰好三项，包含 baseline、candidate、abstain，选择的是待发布 candidate。这是 **Generator 的发布意图**，不是独立 Selector 的采用结论。
- 完整 intent 绑定原 ledger、原 Decision 前驱与字段、baseline manifest、candidate admission、registry 前驱、外部 signed CURRENT；支持字段以固定域标记置换来避免自引用。
- 必须找到同 ledger 的原 Decision 历史 ACK；current publication 额外验证 active episode、当下 Generator 信任及原生毫秒时间。
- 学习账本的 witness sequence/head 必须对应完整当前 snapshot。已有早期 ACK 不能掩盖后续未获 ACK 的尾部。
- 同一个学习 writer mutex 内再次重验 admission、原 ACK、baseline 当前可读性，然后调用原 artifact owner 的 `publish`。**不追加新的 learning record**。
- actor 在返回时再次检查 admission/cancellation；若 durable 写入已成功而之后 admission 失效，保留 PublicationAcknowledged 恢复事实，不把它升级为当前可用权限。
- history 只按保留的完整原 intent 读取原 publication ACK；Generator 过期不等于历史事实消失，但不能凭此续授权或重新写入。

这些检查说明该新增并非只有一个 JSON 文件格式。实际三进程测试源码明确：第一进程 publication；第二进程从 artifact owner 的持久 payload 路径查询；第三进程 history。后两次通过正常 Fleet 迁移建立新身份，核三个 PID 不同；history 前后 artifact 与 learning 文件集合不变，原 provider mock 收到请求为空。它是实文件/实进程/原 owner 的有限集成；其中 authority 仍是明确合成测试凭据，不是已部署真实用户系统。

证据：[owner 核心](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-agentd/src/hcsn_authored_stopping.rs)、[CLI 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-infer-worker-host/src/native_cli_authored.rs)、[三进程控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-agentd/src/hcsn_authored_stopping_cli_tests.rs)。

## 3. 原生可执行模型范围，比“任意先验重基”窄

这里真实加载的 candidate 是 1,226 B 的固定 long-run stopping head，SHA256 `e6c90bf0dae86c27b17aefe2d5bfec81a4a6d157d261094a68582b9ee3aa9fd6`；baseline 是 1,230 B three-observation head，SHA256 `15cd567711ca98e3df27c62dcfa4fb99bf26213e83263f4bdadab235ddcf3728`。这对发布 fixture 的 objective 是固定 supplied binary law、完整 episode 效用、观测成本 1/64。

现有 `HcsnLatticeStoppingHeadV1::load` 检查：

- schema 是 `hepta.hcsn-lattice-stopping-head.v1`，canonical JSON 必须逐字重编码相等。
- belief domain 是固定九项：1/28、1/10、1/4、1/2、3/4、9/10、27/28、1、0。
- p=3/4，隐藏状态固定、条件 IID，action 表、转移、成功概率和期望观测次数是固定精确表。
- candidate 的 observation cost 可在证明过的一个有理区间内改变，但相应 value 必须是固定表的规范仿射函数；当前 authored baseline 路径又要求原 three-step objective 与之相同。
-查询接受调用方给出的显式 state index。纯 `advance` 接受 ±1 观测符号，它不证明现实中真的发生了观测。

这与 Python arbitrary-prior/rebase 的可变轨道、可变表和新 schema 不是同一个 loader。没有源码把 Python rebase bundle 送入这组 native publish/load/advance 形成端到端资格。需要显式兼容契约、当前状态/轨迹来源、累计成本与 deadline 的 owner 绑定，不能仅凭“都叫 HCSN”继承已有资格。

另外，`publish_authored_stopping` 总是用 `PublishedHcsnThreeStepModelV1::load` 读取 baseline。第一次已发布的 candidate 是 lattice head，不满足该 baseline family。**所以这里实现的是给定 three-step → lattice 的 successor 发布切片，不是 lattice generation 2 → 3 → 4 的通用连续编辑器。** 这是声明范围内的边界，不应当作已测出的故障；它仍是原“持续在线编辑”目标的未闭合接口需求。

证据：[原生固定模型完整验证器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-neuron/src/hcsn_lattice_stopping.rs)、[加载 profile 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-agentd/src/hcsn_lattice_model.rs)。

## 4. 与既有 Cell / Memory / adoption 的真实关系

| 路线 | 实际输入与检查 | 本阶段增加了什么 | 仍不能推出什么 |
|---|---|---|---|
| DatasetIndependent authored head | 现成 canonical payload、外部 Generator ACK、外部 CURRENT、完整 manifest/profile | 同一 durable owner 的实际发布、冷进程只读查询、历史 ACK | 从用户轨迹训练、观察者效用、独立选择、Cell 安装 |
| 既有 Shared Replay terminal Cell | CognitiveStore 的 FederationConsumerAccess 与 Replay purpose；原 Memory owner/identity/revision/content；原 ledger-derived dataset；每次训练/加载/预测重验 | 本次没有修改该实现 | authored candidate 不自动获得 Memory 来源或 Replay 权限 |
| 既有 shared parameter plasticity | 当前完整 ACK frontier、原 resolver/policy、AnchoredPlasticityWriter 与独立 anchor | 本次没有把 authored publication 接入它 | artifact generation 不等于 Cell parameter generation；proposal ACK 不等于安装 |
| artifact independent selection | 独立 Selector 的当前 registry/manifest 绑定 | 本次没有调用选择入口 | publication receipt 或 Generator 的 selected_candidate_id 不等于独立采用 |
| operational final use | 各原 consumer 的最终使用权限和 task binding | 本次没有新增最终使用 token | 只读数值建议不等于真实 agent/tool 行为或收益 |

既有 `AgentdSharedReplayHostV1::fit_from_source` 会核每个训练 Decision 的 support 与授予的 Memory source 精确一致；`SharedTerminalCandidateV1` 保留 dataset/source/source relation；load/predict 在 Memory 重验前后串入同步 ledger 当前检查。authored 路径明确要求 source_dataset_digests 为空并保留 DatasetIndependent，因而没有把该路线假扮成从 Memory 训练出的候选。这个隔离是正确的来源表达；要实现用户目标，下一步仍须接真实公开轨迹、可观察 outcome、合法训练目的和实际 consumer，而不是取消这些字段。

现有 artifact `selection.rs` 也明确独立选择最多授予精确 immutable load，不自动授予 activation、provider/tool 或 external effect。单个常量 `DENY_ALL` 不是权限安全的全部证明，但这里源码中具体 owner 检查、typed 私有状态、publication-only 返回值和未调用 adoption 路径与这个限定一致。

证据：[Memory/Cell 实际路线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-agentd/src/shared_terminal_cell.rs)、[shared parameter proposal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-agentd/src/shared_terminal_parameter_plasticity.rs)、[独立选择合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-learning-artifacts/src/selection.rs)。

## 5. 时间桥接修正了什么，尚未接到哪里

原 native shared terminal 使用 Unix milliseconds；longitudinal evidence 的冻结时刻、未来窗口、相关 principal/signature 有效期及撤销时间使用 Unix microseconds。旧 `prepare_self_evolution_selection_v1` 把单个 `now` 同时传给二者；调用者不能安全地对已经签名的 producer/watermark 乘 1000 后继续用原 digest。

新 `SelfEvolutionUnixTimeV1` 从一个 host 提供的 SystemTime 生成 private micros，millis 由整除得到；不读两次钟，不改 receipt 或 signature。新 wrapper 把 dataset_now 与 evaluation_now 分开传入原准备逻辑；旧同单位 API 保留。Selector admission、revalidate 与 rollback 继续使用评估的微秒域。Memory grant 秒、task tick、模型观测次数未被混入。

4 个新测试覆盖 phase/boundary、完整混合单位准备、旧单钟拒绝、dataset expiry、改签名内容后的 digest 拒绝及错误窗口/observer 单位；源码与提交内清单吻合。

**未见该新函数的 native shared-owner 调用。** 新名字在 27 个变化中的使用仅是库 re-export、wrapper 和测试。真实调用方仍须从同 writer 的 Evaluator-authorized freeze 得到 dataset，并提供独立配置的微秒评估信任与真实 future-window evidence。这是可用库桥接，不是已完成发布→评估→选择接线。SystemTime 同源单位一致也不证明主机时钟可信或单调。

证据：[双时间入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-intelligence-eval/src/self_evolution_time.rs)、[原选择逻辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-intelligence-eval/src/self_evolution_selection.rs)、[具体四项控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-intelligence-eval/src/self_evolution_time_tests.rs)。

## 6. 对整体研究结论的修正

可以把“解析停止 head 没有任何 native durable publication”这一笼统 blocker 标为已在固定两模型范围内关闭。可以把“native ledger 毫秒与 longitudinal 微秒缺少合法 API”标为库级已修正。但以下事项仍分别未闭合：

1. 任意先验/rebase Python head 与原生 loader、当前 episode 状态、累计成本和真实观测来源的兼容接线。
2. 已发布 lattice 作为下一代基线的连续编辑及 generation/rollback 合同。
3. 普通 Agent/MCP 公开 cohort/消费前缀 → 合法训练目标；不能以最终 trace 或隐藏状态填空。
4. 原 owner 数据冻结 → 双钟评估入口的实际 caller、独立真实 outcome、冻结未来窗和 Selector。
5. 真实 Cell/Memory/最终任务消费者采用，并计入验证、通信、重验、存储及失败成本的净任务收益。

这些增量能支持“明确解析模型可经既有 owner 持久化、恢复和只读数值使用”，不能支持“整个 foundation model 已无 BP 学习”，也不能把之前 121/121 纯数值不变的条件重基变成新的学习收益。发布、参数计算、状态重表达、独立评估和用户任务改善仍是不同证据。

本轮新执行计数：Rust 构建 0；Rust 测试 0；模型 forward 0；训练/拟合 0；远端 ref 变更 0。所做计算仅为源码字节/SHA核对、静态差异整理与文本审阅。
