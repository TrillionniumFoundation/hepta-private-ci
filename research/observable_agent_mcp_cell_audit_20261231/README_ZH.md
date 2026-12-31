# 可见 Agent／MCP 轨迹到 Cell：已有入口与最小接线审计

固定提交：8f002e40209b849d55f56a33a35f3e006a63bf70。根 tree：ae046234e2d10aff4a9f1a4c23c769aff8696939。

## 结论

仓库已有真正的执行、观测、Replay 权限、学习账本、有限目标生产器、Cell 数值更新和候选准入接口，可以复用。当前固定源码仍不能证明“用户正常调用任意外部 Agent/MCP，即自动产生可信训练目标、修改权重并被下一真实请求使用”的闭环已经接通。

最小缺口不是另造 scheduler 或账本，而是一个**绑定普通可见事件、明确监督语义、当前 Replay 许可和冻结特征的目标生产器**。先完成一个显式开启、有限动作集、单一 encoder 的切片；不要把一个委托 façade 或合成 fixture 当作真实用户学习闭合。

本审计只读源代码和公开类型定义；没有读取任何实际隐藏推理、用户对话日志或模型内部轨迹，没有运行模型、测试、训练或部署。默认分支搜索仅用于发现路径；下述结论均回到固定提交读取的文件。旧仓已有 ordinary-learning readiness 与 Phase 4 来源审计，本轮是当前入口复核及监督目标缺口细化，不声称首次发现这些组件。[旧入口审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/cell_system_review_20261227/validation/ordinary_learning_readiness/research/AUDIT.md)、[既有 Phase 4 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/cell_system_review_20261231/PHASE4_AGENTD_OWNER_BINDING_ZH.md)

## 1. 已有可复用入口

| 层 | 当前路径／符号 | 已有行为 | 不能直接推出 |
|---|---|---|---|
| MCP 传输 | codex-mcp/src/connection_manager.rs::McpConnectionSet::call_tool | 核对 server/environment/tool filter、复用连接、限制 timeout、取得 CallToolResult | 不是训练许可或任务正确性判断 |
| 普通 MCP 完成 | core/src/mcp_tool_call.rs::notify_mcp_tool_call_completed | 发布带 call ID、server/tool、参数、metadata、duration、result/error 的 TurnItem::McpToolCall | Completed 仅表示未报告工具错误；不是有用性标签 |
| 协议事件 | protocol/src/protocol.rs::McpInvocation／McpToolCallEndEvent | 可关联 Begin/End；is_success 只检查 result.is_error／传输错误 | 无老师权重、选择 propensity 或候选完整性证明 |
| 受绑定 App Server 观测 | hepta-codex-adapter/src/lib.rs::adapt_observed_event | 用 opaque RemoteAppServerObservedEvent 核对连接／版本／home／turn；当前只适配 TurnCompleted | 没有逐 MCP action 的训练 row adapter |
| 真实 turn 本地采集 | hepta-infer-worker-host/src/native_turn_capture.rs | 原 live run 成功后发布私有构造的 request/terminal/output，逐记录／总量有界，容量满只拒采集 | process-local、默认未开、只收成功结果；不是完整 token/tool trace、Replay 许可或老师正确性 |
| 目标输入采集 | hepta-agentd/src/objective_input.rs | 从真实持久 RunStart 派生有界观察；authority=DENY_ALL | 明确不是 token/tool trace、embedding 或训练同意 |
| 源权限 | hepta-memory/src/shared_experience.rs | Replay 绑定确切 Memory revision、consumer/workspace、parameter scope、artifact consumer、到期与撤回 | Recall 和当前读取本身不能升级成训练或部署授权 |
| 真实终态学习 wrapper | hepta-infer-worker-host/src/native_terminal_learning.rs、native_terminal_durable_learning.rs | 原 durable driver 后做可选 capture；Observer 和原签名 Decision 来自已有 owner；丢 ACK 走历史 reconciliation | 不从物理 completion 造 reward；不能凭配置构造进程内 runtime handle |
| 学习 owner | hepta-agentd/src/native_terminal_capture.rs、intuition_policy.rs | prepare/commit 重验原 Decision、source、run、predecessor；借唯一 LedgerWriter | 不应重新 open 第二个 writer，也不能拿历史 clone 当当前许可 |
| 有限目标生产器 | hepta-bellman-operator/src/owner_terminal.rs | 从真实 DatasetSnapshot 内的 Decision/terminal Outcome 生成 action_id + target | 仅同 state/objective/action-set 的 terminal-value tabular profile，不是任意文本 SFT |
| 共享特征／读出统计 | hepta-neuron/src/shared_encoder.rs、head_learning_contract.rs | 一次真实 encoder forward 形成不可变共享 batch；Q24 row 累加 Q48 Gram/RHS、拒重复、核对语义合同 | 不认证 teacher/source；不是自动 decoder 或数值拟合采用闭环 |
| 候选与塑性门 | hepta-neuron/src/cell_update.rs、hepta-agentd/src/plasticity_learning_producer.rs | 有界 immutable proposal，记录工作量；转交已有 runtime owner | proposal 不是 live weight adoption；独立评价门不能事后补签 |

表中全部路径均在 codex-rs 下；精确 Git blob 和链接见 SOURCE_INDEX.json。

### 普通 worker 的实际连接状态

固定 worker 二进制仍只在有 intelligence binding 时调用 run_intelligence，否则调用 run；没有调用 run_intelligence_with_learning 或 run_intelligence_with_durable_learning，也没有安装 with_observation_owner。不能把存在 optional wrapper 写成 ordinary CLI 已自动学习。[worker 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs)

已有 UnixNativeTerminalObserverV1 是真实的受保护 Observer 传输，不能说整个跨进程观测能力完全不存在；但 durable learning 仍需要 SharedTerminalRuntimeHandleV1、当前 source policy、原签名 Decision。这个 handle 是进程内对象，不能把路径字符串填进 CLI 就当作完成宿主组合。[durable wrapper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs)、[Observer transport](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-infer-worker-host/src/native_terminal_observer_transport.rs)

HMI 当前只投影 user-turn、AgentMessage 文本和 terminal，不暴露 MCP action；应复用同一已验证事件流，在现有 adapter/driver 增加窄的可见工具事件投影，而不是另起模型请求或抢读第二条事件流。[HMI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-codex-adapter/src/hmi_events.rs)

## 2. 可见事件不能直接充当完整训练记录

普通 MCP 通路在工具执行前可能改写文件参数；完成事件携带的 invocation.arguments 是原请求参数，McpToolOutput 的 tool_input 才可能含执行时改写值。选择公开事件作为数据源时，须明确这是“用户可见请求投影”，不能把它的摘要宣称为完整实际执行参数的摘要。

完成事件结果经过模态过滤及字节预算截断。超限时 content/structuredContent/_meta 会折成整体 JSON 的文本预览，structuredContent 和 meta 被移除；预算约束预览文本，最终 JSON 转义后的总长可能更大。因此 adapter 自己还需要总字节上限，并显式记录投影／截断 profile；依赖完整结果的标签应在资料不全时 NoUpdate。[实际执行与事件生成](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/core/src/mcp_tool_call.rs)

仅允许消费明确列出的可见事件种类，例如带身份的 McpToolCall 完成和用户确认；排除 AgentReasoning、raw/encrypted reasoning 内容与其他不在可见授权范围的项目。不要直接把整个 EventMsg、TurnCompleted DTO、request.additional_context 或工具 _meta 原封不动当训练文档。当前 NativeObservedTurnV1 本身的说明也明确不承诺完整轨迹和训练许可。[本地 capture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs)

还必须冻结**动作发生前**的可观察输入。用已经包含所选 tool 名、结果或后续纠正的上下文去预测同一次动作，会发生标签泄漏。任务若定义为“下一个 tool 的类别预测”，输入应是选择前的允许字段，target 才是所选 tool ID；参数生成、结果验证和最终任务质量是其他任务，不能混成一个目标。

## 3. 必须分清的两种监督语义

### A. 模仿可见动作

对于事先固定的有限 tool/action 类别集，观察老师实际选中的 a_i，可以定义分类标签 y_i=e_{a_i}。这只是“老师选择了哪个动作”，并不证明该动作正确、最优或带来净收益。不需要知道老师隐藏推理，也不应伪造其 soft label、logprob、候选完整性或 propensity。

这一目标可以产生完整 one-hot target 向量，满足 HeadTrainingRowV1 的数值形状。但普通平方读出损失并不自动改善 argmax 准确率；本轮九臂实验已给出反例。目标／decoder／校准／有限保留条件需要预先固定，不能在接入后把 SSE 下降计作 useful work。

### B. 从实际 outcome 学每个动作的价值

如果只观察到所选动作的 scalar reward r_i，那么未选动作的值**缺失**，不能把它们写成零。现有 HeadStatisticsV1 对所有输出使用同一个 Gram，并要求每行提供全长 target vector。将所选 action 填 reward、其他 action 填零，会偷偷把目标改成“所有未选动作也应接近零”，并不是按实际反馈拟合动作价值。

对选择性观测的线性价值读出，正确的基本统计应分别为：

G_a = Σ_{i:a_i=a} h_i h_iᵀ，b_a = Σ_{i:a_i=a} h_i r_i；

各动作仅在自身已观测样本上拟合，并按明确合同加入 prior／正则。这里 h 可包含 bias。这个数学区别与优化器是否 BP 无关；统计可加，也不等于跨策略的因果无偏估计。

最小的现成路线是保留 owner_terminal 的 action_id + target 样本语义：它要求实际 terminal Outcome、同单位、非未来时点、唯一当前 outcome head，以及同 run_snapshot/objective/action-set；pending/censored 不会被变成零。若以后要做一般上下文价值 head，应另定显式 masked-target／per-action Gram 合同，不能悄悄改变 dense V1 的含义。[target 生产器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-bellman-operator/src/owner_terminal.rs)、[dense V1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-neuron/src/head_learning_contract.rs)、[Outcome 类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-learning-ledger/src/model.rs)

外部 Agent 的一个可见动作通常不提供生产 causal Decision 所要求的真实 Generator、完整候选及 propensity。不要为复用 LedgerWriter 而编造这些字段；纯模仿数据应以明确监督语义绑定授权 Memory 来源，保持与因果评价记录的区别。对于已经由现有 Generator/Observer 产生完整证据的本地动作，才直接复用生产 Decision/Outcome 路径。

## 4. 最小可实施改动

以下模块名是建议，均未在本次写入生产树。

1. **窄事件投影。** 在 hepta-codex-adapter 增加 observable_tool_event 的纯投影，接收当前真实 RemoteAppServerObservedEvent 与既有 operation/thread/turn binding，只准入明确的 McpToolCall 完成种类。保留 call ID、server/tool、可见参数／结果投影摘要、状态、duration、来源、序号、pre-action input 摘要和 truncation profile。相同事件 ID 重复可辨认，内容改变则拒绝。失联／Lagged 不伪装为完整轨迹。
2. **原宿主内显式启用。** 在 native_app_server 当前事件分发位置调用该投影及有界 owner；复用已有观测 owner 的容量拒绝和 generation 校验。只接一个授权宿主／一个有限动作集，不声称已接通所有外部 Agent。当前 native worker 的 CLI 默认行为保持明确，启用需要真实宿主组合，不创造新的签名者或权限来源。
3. **复用 Memory Replay。** 源 owner 明确保存允许字段并授予原 SharedExperiencePurposeV1::Replay；绑定 revision、consumer、workspace、parameter scope、artifact consumer。准备、拟合及候选使用前都重验；不能用一次历史 get 或 clone 代替当前许可。无需另建经验数据库。
4. **一个有语义的 target producer。** 建议在现有 Agentd 学习组合中增加小的 observed_head_training adapter，消费当前源 use、冻结的 pre-action FeatureBatch、显式 imitation 或 value target profile、baseline/prior 与真实 generation。先验证来源／时序／profile，再构造 numerical row；不开放“任意 Vec 加几个非零 digest”的产品入口。重复样本 ID 应来自源 revision + 原 call identity + target profile，不能每个重试／worker 换一个随机 ID。
5. **先到候选，不越过采用门。** 复用 CellUpdatePortV1 的 budget／NoUpdate／generation／source-frontier 检查和现有 evaluator/plasticity owner。已有 weight_edit.rs 是冻结特征下的有限 affine 约束 QR 编译器，但其 target/decoder family 及 bindings 有明确限制，不能直接把任意多类 softmax 任务改名为 NDU。已有 task_head_native 和 hcsn_shadow_readout 是载入／推理接口，不能当作未读到的通用在线 fitter。若复用研究 QR/ridge 求解器，还需真实 learner adapter、参数格式和数值验收，不能靠一个 trait 假装已完成。[Cell update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-neuron/src/cell_update.rs)、[affine 编译器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-neuron/src/weight_edit.rs)

第一项到第四项可形成“授权可见观察 → 确定监督任务 → 有来源的统计”的最小补丁。它仍不等于完整在线模型采用。若选择 terminal-value 窄任务，可直接复用现有 fitter；若选择多类 imitation head，应保留独立候选验证及显式 decoder 目标，不能复用不兼容的输出语义。

现有 dense head 合同限 feature width≤64、actions≤16、rows≤65536，Q24 feature/target 幅值≤8，自动添加常数 bias。共享 encoder 容许更宽的特征，不意味着 head 也接受；MCP catalog 可能超出 16 个动作时必须显式选择子任务／拒绝未知动作，不能偷偷哈希碰撞或裁掉标签。[head 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-neuron/src/head_learning_contract.rs)、[共享 encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-neuron/src/shared_encoder.rs)

## 5. 有效验收与仍开放的证明

最小补丁应验收：未授权／Recall-only／撤回／到期拒绝；错 thread/turn/generation 拒绝；失败／截断／未知状态不生造质量标签；重复事件不重复训练；相同数值但 encoder/profile 不同拒绝；只有已选动作 reward 时不补未选零值；准备后 source 或 ledger correction 改变则候选失效。真实许可与独立 Observer/Evaluator 必须来自现有 owner，不能在测试夹具中造好这些数据就称为真实用户闭合。

现有塑性 product request 在写 proposal 之前要求每个 update 的独立签名 evaluation。新增 trigger 不能先提交 proposal，再把评价补到后面。proposal／publish／load／adoption／下一 ordinary use 仍是不同边界。[塑性 product](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-intelligence/src/plasticity_product.rs)

PoUW 的有用性还需要独立任务结果、保持／回退、真实后续使用与总成本；tool success、captured bytes、非零 delta 或本地训练 loss 下降均不够。至少应分别记录 provider 原调用成本、可见轨迹投影与持久化、encoder forward、统计／求解、权限／来源重验、独立评价和部署后使用。CellUpdateCandidate 的 elapsed/working-bytes 仅覆盖其定义的更新预算，不能自动代表全链路净收益。

本次没有创建新 scheduler、新 ledger、生产 owner、自动授权、训练候选或采用记录；也没有运行 provider 或读取隐藏推理。所有建议仍是待实现／验收的最小接线方案，不能计作 blocker 已闭合。
