# 全仓静态语义审计 Batch 11：默认请求边界、训练与评估的真实生产者

## 本批结论与覆盖

本批在固定提交 `9b849ab60cb26677831b3fcac409317093e9585e` 上完整阅读 50 个此前未覆盖的源码文件，共 18,015 行、653,560 字节。既有 494 路径逐一按固定树里的相同 Git blob 继承，本批增加 50，累计覆盖为 **544 路径**。新增实现类 41、测试及测试支持类 9；其中 Hepta 前缀目录分别为 22 与 8。分类口径继承此前冻结的全树清单，不声称本批重新完成了分类调查。原 49 件选择之外补读 `hepta-kg/src/lib_tests.rs`，用于检查真实测试模块连接；原选择文件保持不变，新增项单列在 SELECTION_ADDENDUM。

结论有三层。第一，产品默认 turn 确实向 ModelClientSession 发起带 policy context 的模型流式请求，但此次完整 turn/startup/API 阅读没有看到把 SharedEncoderOwner、Cell/NDU 或训练权重更新接进该入口的调用。第二，仓库确有真实的可计算训练与写回代码：固定动作的 tabular 训练可以经过 ledger、绑定来源、artifact 持久化、重新加载和当前使用检查；一个 Python 研究训练器执行 Torch 反向传播并导出 state_dict。第三，两者都尚不能被当作“原始文字、声音、图片、视频 → 统一训练编码器 → 动态多输出组合 → 全局 NDU 最优”的完成证据；需要由它们真实处理的数据、调用入口与输出合同分别判断。

本批仅做完整源码语义阅读、静态窄修复提案、文件字节身份核对与不可变 Git 对象保存。没有导入项目、AST/编译、运行 Rust 测试、执行 Torch/其他科学程序、调用 H/云、改变分支引用或修改已冻结的 observable-v2 执行包。测试源码出现的断言均是“已有测试打算检查的合同”，不写成已经通过。ROOT 报告的 stage launch_unknown 也不作为本批科学结果。

## 1. 默认请求入口实际做到哪里

### 1.1 Turn 的生产调用链

完整 3,354 行的 turn 实现从 services 建立或复用 ModelClientSession，读取输入、上下文、技能与工具状态，按模型输入模态从历史构建 Prompt。采样时创建 ModelProviderPolicyContext，把 extension registry、session/thread/turn store 与 Turn request kind 传入 `stream_with_policy_future(Some(...))`。这是真实生产入口中的 policy/context 连接，并非只定义一个 trait。input contributor 仅在 registry 实际有对应扩展时迭代；output contributor 可以使流式正文延后到最终化阶段。这表明可以把后续输出组合管理置于明确调用边界，但“有 policy 插槽”本身不会产生学习、特征或 NDU。[证据：session/turn.rs 全文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/turn.rs)

同一完整文件没有调用 `set_encoded_request_body_observer`、SharedEncoderOwner 或 Cell/NDU 求解、梯度与参数更新。上一批已读的 core client 将 encoded-body observer 作为可选字段，默认 None；本批沿 turn 与 prewarm 继续追到 API 边界，仍未找到此处安装 Hepta 实际观察者的动作。这是一条**限定在已审实际默认链上的缺口**，不是对所有尚未阅读调用点的不存在证明。后续应继续检查默认 session 构造与 realtime/输入适配入口。[turn 默认调用链](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/turn.rs)；[session_startup_prewarm.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session_startup_prewarm.rs)

启动 prewarm 构造空 Prompt 并走 Prewarm kind 的 policy 流程，主要做连接预热；既不安装 shared encoder，也不训练或重新加载神经参数。turn 的重试、上下文超限恢复、WebSocket 到 HTTP 回退、工具回合与停止逻辑是会话可靠性机制。连接失败的特定 feature 可以允许持续重试，退避仍有上界；它没有转化为一个 NDU 控制回路。[prewarm](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session_startup_prewarm.rs)；[responses_retry.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/responses_retry.rs)；[完整 turn 控制流](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/turn.rs)

模型完成事件被用来保存 response id、usage/token 统计与对话结果；这些量没有在本模块被变换成独立生成质量奖励或写回策略权重。这里的 AgentMessageContent 与 realtime 文本转发只承担文本事件和动作通知，不是多模态 latent tensor 的载体。模型专用 Hepta worker 还在构造工具 router 之前设了明确的隔离分支，应保留其语义，不能把服务入口已经存在等同于用户主会话已安装它。[turn 数据与工具边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/turn.rs)

### 1.2 Exact encoded-body 边界与请求副作用

typed Responses 请求先做一次 canonical JSON 编码，再调用可选 EncodedRequestBodyObserver。该 hook 可以观察确切将被传输的字节并影响放行；重试复用该 encoded body。接口导出及 endpoint 上保留该 hook，是后续将预算、特征或输出决策记录与真实请求连接的合适位置。当前 raw JSON `stream(Value)` 路径和 typed 路径必须分别审查，不能把 typed hook 的存在推广成所有 API 调用都经过它。[endpoint/responses.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/responses.rs)；[encoded_body_observer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/encoded_body_observer.rs)；[codex-api exports](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/lib.rs)

Session 边界先取得认证并检查 header，再标记 transport invocation。单次尝试接口的 retry index 被固定在 0；多次尝试与重试由上层定义。dispatch marker 表示已进入 transport 调用，不是服务端确认收到、执行或 exactly-once 的证明。现有 client tests检查 observer、相同字节的重试行为和认证/传输边界；这些源代码为测试设计提供依据，本批未执行它们。[endpoint/session.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/session.rs)；[dispatch_metadata.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/dispatch_metadata.rs)；[codex-api/tests/clients.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/tests/clients.rs)

provider/API bridge/client retry/telemetry 完整文件主要处理 endpoint 配置、请求转换、错误与尝试统计。attempt/status/error/duration 并不自动构成跨模态质量、风险或效用的标注。要纳入 NDU，仍需有版本化单位合同、显式成本和真实结果生产者。[api_bridge.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/api_bridge.rs)；[provider.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/provider.rs)；[retry.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-client/src/retry.rs)；[telemetry.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-client/src/telemetry.rs)

### 1.3 图片接口能传输，但不是统一 encoder

ImagesClient 的 generation/edit 路径发送 typed prompt 与 image URL 等输入，并解析返回的 base64 图像结果。它是实际图片服务调用；本模块没有把像素解码为统一特征序列、调用 shared encoder、计算跨模态组合状态或训练 decoder。response schema 没有把所有 provider 返回的使用量与扩展字段纳入一个独立质量账本，因此接口成功也不能直接作为“该组合的净 NDU 已验证”的证据。[endpoint/images.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/images.rs)；[images.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/images.rs)

## 2. 两种确实存在的训练与写回能力

| 路径 | 源码中真实存在的动作 | 可支持的结论 | 仍不能直接推出 |
|---|---|---|---|
| Terminal runtime / Replay host | 原始 decision 与 outcome → dataset freeze → 完整来源绑定 → tabular TrainBound → durable Publish → 文件 Load → Predict | 固定动作训练产物有身份、持久化与当前使用合同 | 全模态 encoder/decoder 梯度训练、全局动态最优 |
| Evaluation temporal fold | 早期训练行 → 每个 action 的经验均值 → heldout 目标预测 → OPE | 有一个可审计的 tabular nuisance predictor 拟合原语 | 生成网络、shared encoder 或策略 artifact 已写回 |
| HCSN r12 Python | 合成序列 → seeded Adam/backward/clip → 按 validation CE 选择 → 导出 state_dict | 有真实神经参数更新与序列化代码 | 原始媒体输入、产品主入口连接、真实生成质量改进 |
| SharedEncoderOwner tests | FakeDriver 一次 forward → 多 Cell 共享 feature allocation | owner、共享序列与批量限制的合同被测试表达 | 实际四模态模型前向质量或端到端反传 |

### 2.1 Tabular 训练、持久化发布与撤销

`shared_terminal_runtime_training_tests.rs` 使用真实 typed runtime owner API，测试路径从原始 production decision sink 与 Outcome 开始，形成 frozen dataset，再为每个 decision 绑定精确来源关系。没有这种关系的普通 Train 被拒绝；TrainBound 才得到候选，随后经过 durable Publish，按发布 registry head 找到文件，打开 payload，再通过 owner-pinned Load 与 Predict 得到固定动作的 Q32 值。该测试不只是构造一个内存假 artifact；它明确覆盖实际持久化及重新加载的连接。[shared_terminal_runtime_training_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/shared_terminal_runtime_training_tests.rs)

同一测试还检查跨 runtime owner 的句柄不可混用、source 撤销后当前预测失败并驱逐常驻模型、再次使用同一 opaque handle 不能复活失效缓存、已确认的历史 publication receipt 在撤销后的丢回复重试中仍保留。这里的训练对象是 `TerminalCellProfileV1` 的固定 action 集合和 tabular payload，而非四模态神经网络。输入记录、身份与数值是测试 fixture；本批对其事实断言只限于控制流与数据合同。[完整训练/发布/加载/撤销测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/shared_terminal_runtime_training_tests.rs)

Replay host 的另一份测试刻意令两组绑定只在签名关系期限等来源信息上变化：tabular bytes 相同，source_use_digest 不同，发布时必须保留精确关系集合。关系到期后，当前预测和晚加载被拒绝，旧时钟值也不能让关闭句柄复活；已确认 operation 的历史 receipt 仍可返回。这是来源与使用资格的正确性合同，不构成模型性能实测。[decision_replay_training.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/tests/support/decision_replay_training.rs)

### 2.2 Python 研究训练器确实更新并导出权重

`training.py` 把 true_model 生成的合成训练/验证序列转换为张量，设置单线程与固定种子，建立模型和 Adam optimizer。循环执行 forward、finite loss 检查、backward、梯度裁剪与 step；每 20 次更新比较 validation posterior CE，保留最佳 state_dict，最后还比较最终候选并恢复所选状态。写出的 JSON 包含全部权重、训练/验证数据摘要、选择步数、参数量和可选 HX shared-model export；load_fit 可按状态张量 dtype 重建模型。应当把这认定为真实的研究模型训练代码，不能因为它尚未连到产品而说仓库没有训练。[training.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/training.py)

同时，该文件的输入是生成的合成时序数据，并不读取真实文字、音频 waveform、图片像素或视频帧。训练目标由别的 models/objective 模块定义，本批没有冒充已重读那些依赖；下一批应继续完整阅读它们，明确 learned state 与 Cell objective 的具体对应。此脚本没有调用产品请求链，也没有发布到上述 Rust registry 的步骤。CPU while 条件只能在更新间判断，代码报告 overshoot；它不是替代外层硬预算的终止机制。该观察不改变 ROOT 已冻结科学包的任何预算或算法。[训练入口、写回与计时](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/training.py)

## 3. 评估实现已经相当具体，但它评估的是输入给它的证据

### 3.1 Temporal fold 是 tabular 拟合，不是泛称“已有训练系统”

`fit_temporal_fold` 对严格位于评估前面的训练样本按 action 累计 [0,1] Q32 outcome，使用固定舍入与最小支持条件得到 action 均值。训练与目标在 decision、principal、episode、window 上被分隔；target 不携带 outcome label。它有实际计算语义，可作为 OPE 中的 outcome predictor，却没有 shared encoder 参数、梯度、checkpoint 发布或高维生成策略更新。[temporal_fold.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/temporal_fold.rs)

temporal evaluation 对 frozen decision、观测 outcome 和训练目标做精确连接，要求 outcome 在 decision 之后；依赖 lineage 合并为 cluster，以 fitted means 覆盖调用方预测，再进入 cluster OPE。由此给出的 receipt 保持 DENY_ALL，不会自行获得部署或工具执行权限。科学上仍必须真实提供行为概率、候选概率、结果和依赖簇，不能只靠 receipt 类型证明样本独立或估计无偏。[temporal_evaluation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/temporal_evaluation.rs)；[temporal_evaluation_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/temporal_evaluation_tests.rs)

### 3.2 Product runner 是组合评估链

ProductEvaluationRunnerV1 串联候选与基线身份冻结、fenced holdout consume、provider 放出结果、两个 temporal fit/OPE、按预注册 metric role 派生区间、签名 qualification 和 sink 持久化。它是可复用的实际评估编排。candidate 与 baseline 共享观测行为/outcome 数据，但可以用不同 evaluation action probabilities；因此它评估的是策略在该日志和概率合同下的估计，不自动制造新的生成结果。[product_runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/product_runner.rs)；[product_runner_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/product_runner_tests.rs)

当前 metric source 是同一个 scalar outcome 的 IPS、SNIPS 或 DR 等选择；不同 estimator 名称不是独立的文本质量、音频自然度、图像一致性、视频时间连续性、延迟和成本六套生产者。将来要比较多输出组合，必须先规定这些结果如何被观察、统一单位或保留多维约束，再进入现有 interval/role 机制。Frozen final cohort 的 digest 来自六组边际 membership；它绑定这些集合，但不证明联合 row lineage 或统计独立。[runner 的 metric source 与 cohort 组装](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/product_runner.rs)；[product_cohort.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/product_cohort.rs)

closure 实现有严格 superiority、非劣/绝对界、margin 与 role 的交集，以及 fold/候选/holdout 身份约束；签名 v2 是默认公开入口，trusted in-process 路径必须显式 feature。签名确认谁声明了什么，无法替结果观察者完成质量测量。判定 eligible 也不是直接切换生产策略，部署仍是其他 owner 的职责。[closure.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/closure.rs)；[signed_evaluation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/signed_evaluation.rs)；[eval lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/lib.rs)；[closure_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/closure_tests.rs)

### 3.3 保留集与时间证据有明确外部前提

内存 holdout journal 在变更前检查 expected head 与容量，并支持明确幂等 replay。durable adapter 使用有界帧、fsync、恢复与独立 minimum anchor；fenced host 提供 compare-and-swap 语义，文件后端加锁。它们提供可审计的持久化和并发合同，真实文件系统、锁协议与恢复锚仍要由运行 owner 满足。本批只读源码，不能写成已经做过 crash/recovery 实验。[holdout_journal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/holdout_journal.rs)；[durable_holdout.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/durable_holdout.rs)；[fenced_holdout.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/fenced_holdout.rs)；[fenced_holdout_file.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/fenced_holdout_file.rs)；[codec](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/holdout_codec.rs)；[file_lock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/holdout_file_lock.rs)；[Unix lock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/holdout_file_lock_unix.rs)

longitudinal 时间验证要求真实观察到的多个未来窗口，并绑定冻结签名时刻、当前时钟、独立观察者、最短持续时间与窗口次序。用户要求持续推进 20 小时的工作不能用一组人为拼出的未来时间戳替代；同理，一个短实验正常退出，也不能声称长期稳定性已经闭合。这里需要真实时间展开和对应记录，不能通过改 metadata 解决。[longitudinal_time.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/longitudinal_time.rs)

### 3.4 引用与记忆质量并非自动语义裁判

citation audit 接收外部给定的 judge label，检查完整 UTF-8 claim、标记、呈现 excerpt、当前 trust/撤销状态等绑定。它没有自行证明引用支持 claim 的语义。confidence 计算与 memory gate 要求非空、多 snapshot、完整尝试 inventory、足量 source groups，以及明确的 precision 与单侧 family confidence 条件。按 family/root 合并防止把同一来源的重复引用当成大量独立证据；独立性、固定评估时点和真实 judge 仍是证据生产者前提。[citation_audit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/citation_audit.rs)；[citation_confidence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/citation_confidence.rs)；[memory_citation_gate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence-eval/src/memory_citation_gate.rs)

这对 NDU 的直接影响是：效用质量项需要一个真实结果观察者，不能把模型自己给出的置信度或 provenance digest 当作质量事实。上述模块可保存和审核这条证据链，其存在不会自动解决 reward 标定或跨模态效用可比性。

## 4. KG 关系与 SharedEncoder 的准确边界

V1 KG rebuild 规范化 live edge 并拒绝重复，V2 full/incremental generation 绑定 source cut、generation vector 与 profile，保留每条 live support，拒绝错误 predecessor publication。Published 对象是语义状态/receipt，本模块没有因为名字叫 Published 就隐含一个 durable write。query 在有限 support work 内工作，耗尽时不返回半个语义结论；工作计数是诊断量，不能被写成测得的延迟。[hepta-kg/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-kg/src/lib.rs)；[generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-kg/src/generation.rs)

Indexed generation 缓存 endpoint 位置并缩小候选集合，仍对真实 support 做 visibility/currentness 检查。owner 提供当前 generation 的职责没有因建索引而消失。PromptFactorSource 从已经由 registry owner 验证的 factor/relation 投影出 canonical KG 数据，关系类型是 complements、substitutes、conflicts。设成 ONE 的 confidence 表示该来源关系被纳入投影，不是学习到的相关系数、posterior 或跨模态互补收益。要用于动态组合优化，仍需能从实际结果估计相互作用，不能直接把这些枚举当成 Merton 问题里的协方差矩阵。[indexed_query.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-kg/src/indexed_query.rs)；[prompt_factor.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-kg/src/prompt_factor.rs)

SharedEncoderOwner 的本批测试使用 FakeDriver 返回固定 feature，检查单次 forward 让多个 Cell 共享同一 allocation、序列顺序、摘要、generation 与 batch 上限。它清楚表达了“一次编码、多消费者”工程合同；未提供实际四模态编码器、原始输入 decode、表征学习或反向传播的实证。应把这个 owner 接口作为可以复用的结构，把真正 decoder/feature driver 另行落实并校验。[shared_encoder_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/shared_encoder_tests.rs)

## 5. 一个窄而具体的测试连接修复提案

`hepta-kg/src/prompt_factor_tests.rs` 已有三项测试：registry 关系投影后可查询、撤销后的重建、revision lineage。它们使用 `super::*` 及 owning module 私有成员，适合作为 prompt_factor 子模块。完整 prompt_factor.rs 的末尾只有 Error impl；完整 lib.rs 声明了 generation、prompt_factor 和 lib_tests；另外补读的完整 lib_tests.rs 只有 V1 rebuild 三项测试。generation.rs 的子测试声明也不包含此文件。因此，已审 owning/root module 声明没有把这三项 prompt-factor tests 连接到其 owning test module；实际测试发现仍由 ROOT 编译时核实。[prompt_factor.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-kg/src/prompt_factor.rs)；[现有 prompt_factor_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-kg/src/prompt_factor_tests.rs)；[补读 lib_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-kg/src/lib_tests.rs)；[crate 模块树](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-kg/src/lib.rs)；[generation 模块树](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-kg/src/generation.rs)

提案仅在 prompt_factor.rs 末尾追加以下连接，保留生产代码和三项测试正文逐字不变：

```rust
#[cfg(test)]
#[path = "prompt_factor_tests.rs"]
mod tests;
```

完整候选源、逐字 diff、原件/候选身份和逆向还原检查均独立保存。**提案未应用到产品分支，未编译或运行。** ROOT 可以在其控制的 Rust 验证环境启用这三项既有测试，检查真实模块连接与公开依赖；通过后才发布实际修复。这个提案闭合的是“现有测试是否参与构建”，不改变科学算法或宣称新增覆盖已经运行。

## 6. 对原始 Encoder → 多输出组合 → 全局 NDU 目标的实质影响

本批把“是否可利用已有代码”拆成可证实的接点，而不把文件数量当作科学完成度。

| 需要闭合的能力 | 本批发现的可用基础 | 还需要的直接证据 |
|---|---|---|
| 原始输入变成共享初值 | SharedEncoderOwner 共享 forward 合同；typed request 的 exact-body hook；实际图片传输 endpoint | 默认入口安装 owner；text/audio/image/video 的真实解码和 feature driver；同一 request/encoder generation 的绑定 |
| 输出动态状态与控制 | turn 的实际采样/事件生命周期；已有 policy 扩展边界 | 状态充分性、动作与停止语义、每次决定的可测成本、跨输出依赖和运行时回传 |
| 从经验训练 | tabular temporal fit；bound terminal artifact 训练/发布/重新加载；Torch 研究训练器 | shared latent/decoder 参数与真实观测结果的梯度或策略更新；写回后产品确实消费新 generation |
| 全局 NDU 与组合权重 | 结果和 lineage 的 ledger/evaluation 合同；KG 已知互补/冲突关系投影 | 明确目标单位、质量/风险/延迟观测、适用的控制方程及假设、对应解的可检验误差/最优性范围 |
| 科学验证与选择 | fenced holdout、cluster OPE、预注册 metric roles、longitudinal 时间门 | 独立真实数据、有效行为概率与支持、真实未来窗口、外部质量 judge；不能由签名/摘要替代 |
| HIA 的实现价值 | 本批默认调用与 artifact 边界为后续 DSL/IR 提供落点 | HIA lowering 到这些边界的实际消费者；类型/单位/预算和参数梯度语义；本批未重新审阅 HIA 编译链，不能据此宣布它必要或充分 |

工程上可以沿“明确入口 → 真实特征 → 实际控制动作 → 可观察结果 → 训练写回 → 再次消费”的闭环推进。现有 evaluation 与 artifact owner 值得复用，因为它们使实验选择和权重代际可追溯；现有接口并不会单独证明动态最优控制问题可解、得到全局最优或跨所有模态有效。这里维持原目标，不以 tabular fixture 替代大模型训练，也不以总账型基础设施替代生成质量。

## 7. 覆盖清单与未读范围

SOURCE_READ_NOTES 给出每一件完整源码的独立语义结论；SOURCE_IDENTITIES 给出 Git blob/SHA256/字节/行数；READ_SEGMENTS 保留每次完整或分段阅读，包括被撤销 credit 的截断响应。CURRENT_COVERAGE 继承同一固定树上的 494 条路径，再追加 50 条不重复路径，不把提案候选或相同 blob 重复计入。

| 新增范围 | 完整源码件数 | 主要作用 |
|---|---:|---|
| codex-api | 12 | typed request、observer、session dispatch、图片与 client tests |
| codex-client | 4 | transport 辅助类型、retry、SSE、telemetry |
| core | 3 | 真实 turn、prewarm 与 response retry |
| hepta-intelligence-eval | 21 | tabular fit、OPE 编排、持久化 holdout、closure 与质量/时间门 |
| hepta-kg | 6 | generation/query/registry relation 和既有 test linkage |
| hepta-neuron | 1 | shared encoder contract tests |
| hepta-agentd | 2 | 真实 tabular owner 训练、发布、加载与失效链 tests |
| tools/hcsn | 1 | 研究 Torch 梯度训练与权重序列化 |

固定树的未读实现类从 3,884 减至 3,843，测试/测试支持从 2,026 减至 2,017；Hepta 前缀实现从 511 减至 489，测试/支持从 579 减至 571。其它分类计数不因本批改变。这些是已冻结分类的增量账目；它们不含“全部行为已经验证”的意味，也不把本批 50 条等同于全仓审计完成。

下一批优先继续真实 raw audio/realtime 输入与 response 输出的默认连接、HCSN training.py 的 models/data/contract 依赖、相关实际 feature/训练 producer 和必要测试。待选择时按 CURRENT_COVERAGE 去重并锁定各自 immutable blob；新批与 ROOT 正在处理的科学执行包独立。
