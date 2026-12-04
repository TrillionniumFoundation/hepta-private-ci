# 可见 agent 轨迹接入：实际源码、因果边界与 Hepta 的最短闭环

## 结论与本轮范围

用户继续使用现有 AI agent，同时让 Hepta 学习实际可见行为，在工程上可行。当前最接近的可靠路径是：保持原调用行为的可选捕获 → 有当前使用权限的重放 → 明确类型的学生训练目标 → 独立任务验收。这里至少有三种不同训练模式，不能把它们统一叫作“在线训练”后共享所有证明：被动教师行为模仿、固定历史上的新学生输出蒸馏、执行学生动作后获得新状态的交互学习。

本轮固定读取 [microsoft/agent-lightning@6d7f272806d0f210f6c98b32081adeccdeb343f7](https://github.com/microsoft/agent-lightning/tree/6d7f272806d0f210f6c98b32081adeccdeb343f7) 的 20 个文件，248,730 字节。逐文件长度、SHA-256 与 Git blob 均校验，实际全文范围见 `READ_SCOPE.json`。这包括捕获、网关、事件视图、训练行转换、rollout 管理、优势与损失、训练调用、相关测试定义及说明；不宣称审完该仓库的 315 个树条目、其 verl 依赖、模型服务器或论文实验。未安装、导入或执行这些第三方代码，没有模型、GPU、外部教师调用或环境执行。

自写的 `check_causal_units.py` 只使用标准库，校验源码身份、AST 中的模型版本传参和几个精确有理数反例。实际结果在 `EXACT_CHECKS.json`。这是推导检查，不是训练速度、模型能力或生产端到端实验。

## 1. Agent Lightning 实际提供了什么

### 1.1 它展示了可接入真实 agent 的训练结构，但默认路径会主动改变调用

其 [网关请求准备](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/proxy.py) 在 train 与 val 两种模式均覆盖 model、temperature 及配置中的采样字段，并请求实际 token IDs；训练模式还可请求 chosen-token log probabilities、专家路由和 score-centering 数据。实际 [proxy route](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/routes/proxy.py) 保存的是准备后的请求。schema 对请求字段的描述不能替代这条实际调用行为。

因此，“不改变 agent 工具与控制循环”并不意味着“保持用户正在使用的外部教师、采样策略和响应协议不变”。Hepta 的旁路观察模式必须额外保证原始 provider/model/参数/输出流不被训练设置覆盖；需要更换成自有学生时，应由一个明确的训练模式选择进入，不能借透明代理悄悄完成。

当前代理拒绝 streaming 请求，支持的路由也有明确范围。它不能直接证明所有 Responses API、流式工具调用、多模态分支和任意现有 agent 已经兼容。Hepta 应对实际接入的协议逐种声明完整性，而不是把一个兼容 URL 当成全 agent 轨迹捕获证明。

### 1.2 模型名与模型版本字段，不等于实际权重身份

实际 [Model schema](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/schemas.py) 把版本默认设为 0；[rollout manager](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/verl/agl_rollout_manager.py) 的默认注册调用只传 model 与 endpoint。[注册 route](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/routes/models.py) 原样 upsert，没有替它填入训练 step 或实际权重哈希。这一小段已用 AST 精确核验。

这不说明框架无法训练，也不排除外部部署补足版本登记；它说明所审默认路径的 version 字段本身不足以证明每一次异步响应来自哪个权重状态。Hepta 的可验证贡献需要把“用户可观察的 provider/model 声明”与“自有模型实际 artifact/epoch 身份”分开。闭源教师没有提供不可变权重身份时，应保留 unknown；不能用一个 model 字符串代替 attestation。

### 1.3 它是受控服务下的训练框架，不是现成的无信任证明网络

[app](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/app.py) 支持共享 API key；设置 key 后，存储、代理及管理路由都检查它，空 key 则关闭这一认证。不能将它概括为“没有认证”。但是共享 key 也不等同于 Hepta 的逐来源当前授权、用途绑定、模型更新许可或去中心化验证委员会。

所审 [server/store.py](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/store.py) 将 rollouts、events、models 保存在进程内字典/列表。这个实际存储模块没有提供 Hepta 已有的 durable admission/completion、崩溃后 UNKNOWN 查询或当前 lease 语义。模型 checkpoint 和网关事件耐久性也是两件事。可复用的是训练数据构造经验；信任、耐久和权限合同仍须接入 Hepta 的真实 owner。

## 2. 一条训练行必须保留的事实

### 2.1 token 连续性需要实际 IDs，文本看起来相同不够

[RolloutAdapter](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/verl/rollout_adapter.py) 只在下一次实际 prompt token 序列完整包含此前 prompt 与 response 前缀时合并；中间工具观察保留为条件，loss mask 为 0，模型生成的响应 mask 为 1。前缀不符就切成新的训练行。诊断性解码不会放宽此条件；相关 [测试定义](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/tests/verl/test_rollout_adapter.py) 也明确检查这一点。本次读取了测试定义，没有执行它们。

一个非单射解码器就足以构造反例：IDs `[1,2]` 和 `[3]` 都可解码为相同文本。下一次请求从 `[3]` 开始，文本前缀匹配并不意味着它用了 `[1,2]`。跨教师 tokenizer 更不能直接把相同整数 ID 当成同一 token。模仿已返回文本可以在学生 tokenizer 下重新编码，但应称为学生自己的 SFT 条件；它不能继承教师采样 log probability、原 teacher token mask 或原模型内状态。

### 2.2 截断、丢行和多模态取数都是训练目标的一部分

所审 adapter 对过长初始 prompt 标记 drop，trainer 在更新前真正过滤这些行；response 超限则截断。固定提交专门把 outcome reward 放在保留的最后一个生成 token 上，避免截断发生在工具观察中时奖励被 mask 掉。这是有实际训练意义的修正，但不表示保留的前缀已经完成了原任务，也不表示截断片段可获得完整任务的“有用工作”收益。

多模态当前要求 transition 模式，不能按文本轨迹合并。它会在训练准备阶段解析 data/file/http(s) image URLs。URL 在采集时与重放时可能指向不同字节，后来的图片读取成功并不能证明它就是教师当时看到的图。Hepta 若支持这类数据，应冻结实际媒体字节或可核对的不可变内容身份，并绑定处理器/缩放规则；访问路径本身不能替代内容身份。这里没有执行任何外部 URL 或图片载入。

### 2.3 prompt 去重不能作为物理工作去重

[events.py](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/routes/events.py) 的 triplet 视图按非空整数 prompt-token 数组保留最后一次 model request。也提供 raw 事件视图，但它不是完整不可变的审计日志：`_drop_superseded_routed_experts` 在可合并条件满足时会移除前一模型事件的路由张量；公开查询默认选择 last_attempt，实际 manager 在读取完成 rollout 后请求删除它。共享服务内的事件写入也不提供独立来源认证。这个训练视图的选择策略不能用于证明“只发生过一次调用”：完全相同的 prompt 可以是不同种子、模型状态、采样参数下的合法独立采样，也可以是一次物理请求的重传。

Hepta 当前有限动作样本已经用真实观测身份、请求摘要、terminal correlation、item 和教师动作 profile 构造稳定 row identity；后续 policy revision 或重读不应变成新物理工作。继续保留这个方向。另设训练去重与采样权重，不要用内容去重覆写原始执行事件。

### 2.4 超时与断开连接不能变成“没有发生”

实际代理对若干 HTTP、超时和传输错误进行重试。上游可能已经消耗算力甚至完成推理，但下游没有收到响应。一个最终成功的事件和 retry count 不能自动还原每次上游的实际执行与费用。取消本地等待也不能证明上游已取消。最后一次超时、传输异常或客户端断开，还可能在 `_capture_event` 前终止控制流；最终没有可查询事件不能证明没有发生上游尝试。

对于只观察模型输出的训练源，可以丢弃不完整目标，但仍保留实际尝试状态和成本未知项。对于会执行外部工具的学生 rollout，更必须沿用 stable operation identity 与 UNKNOWN 读回；不能为取得一个干净 PASS 而换 key 重做外部动作。Hepta 已有的一次 attempt、查询、取消等待与执行结果分离，应成为这条接入路径的基础。

## 3. 三种训练模式的可证内容

| 模式 | 真实获得的数据 | 可训练内容 | 不能直接声称的结论 |
|---|---|---|---|
| 被动观察现有外部 agent | 实际发送的可见输入、返回文本/有限动作、可观察工具调用和反馈 | 有限动作 readout、学生 tokenizer 下的监督模仿、明确的排序或偏好目标 | 教师隐藏推理、完整 logits、教师内部状态、学生 on-policy RL 或任务增益 |
| 固定历史上的学生新响应蒸馏 | 冻结历史前缀、学生新生成响应、可获得时教师对这些响应的评分 | 该历史分布上的新响应蒸馏 | 新动作造成的新观察、完整 on-policy 环境分布、零教师成本 |
| 实际学生交互学习 | 学生真实动作、环境新状态、实际反馈、逐调用行为策略信息 | 闭环 SFT/RL/蒸馏，具体取决于算法可用信息 | 无条件泛化、任意教师优势全继承、无需独立验收的 PoUW |

没有教师 log probabilities 不妨碍对已观察答案进行 SFT，也不排除其他适当的离策略算法；它只意味着不能伪造某个要求行为概率的 importance ratio。概率是否必要取决于明确算法。对 closed API 返回的文本填零概率，会改变统计问题，不能解释为“已完成 off-policy correction”。

所审 trainer 会实际建立 rollout、转换样本、计算优势和调用 actor update，优化工作仍由 verl 的学习后端承担。此结构没有把 BP 变成权重编辑。它可以帮助训练生成模型，但不能直接成为当前 Hepta 64 维、至多 15 个动作输出的仿射 head 的等价实现。

## 4. 轨迹切分不应凭空增加统计权重或奖励

设同一个实际 rollout 被上下文压缩、重分词或长度上限切成 \(m_r\) 行。若把这些行当成独立样本平均，易切分的任务会被额外加权。任务级统计应先说明目标单位，例如在每个 rollout 内按其真实生成 token 归一化，再在 rollout 之间平均：

\[
L(\theta)=\frac1R\sum_{r=1}^{R}\frac1{T_r}
\sum_{j=1}^{m_r}\sum_{t\in G_{r,j}}\ell_{rjt}(\theta),
\qquad T_r=\sum_j |G_{r,j}|.
\]

此式只是一个明确可审的目标选择，不是所有任务都必须使用的唯一损失。episode、用户、任务家族、时间窗口的重采样也会决定实际分布。大量同一用户的相关事件不能自动按独立用户数扩展有效样本量。

精确检查用了两个 rollout、各三个生成 token：A 被分为两行，B 一行。按行平均会分配 A=2/3、B=1/3；上述 rollout 目标是各 1/2。[实际 per-rollout helper](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/verl/per_rollout_loss.py) 使用同 rollout 总 token 分母，并额外除以训练行数，因此该三行例的 token mass 各为 1/3；它保持两个 rollout 的相对权重，但不能忽略其整体比例。是否在完整 optimizer/梯度累积下具有更强不变性，需读实际 verl reduction；本次没有把未读的依赖当成已经验证。

[rollout-level advantage](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/verl/rollout_level_advantage.py) 将同 rollout 的结果合并后再广播，按原 `torch.allclose` 容差检查同组标量奖励，不满足该一致性检查才拒绝；这不是逐 bit 相等要求。它解决的是结果型优势的统计单位，不是对任意多 Cell DAG 的因果信用分配。若一个工具失败由上游 planner 的错误输入引起，不能仅按事件行数把同一失败复制给所有下游 Cell，也不能将共享教师成本对每个 Cell 重复奖励。

## 5. 为什么模仿轨迹仍需独立交互验证

### 5.1 单步吻合率不能替代完整任务成功率

有限链反例：教师每步走安全状态；学生在安全状态以 \(\epsilon\) 的概率进入不可恢复的错误状态。即使日志状态上的逐步正确率是 \(1-\epsilon\)，长度 \(H\) 的完整成功率也可只有

\[
P(\text{success})=(1-\epsilon)^H.
\]

对 \(H=20,\epsilon=1/20\)，精确计算给出约 35.85% 的整段成功率和 7.81 个期望错误状态步。这个 20 步是有限数学构造，不是持续 20 小时实验。它只证明“teacher-state 单步表现好”没有逻辑上封闭分布偏移问题；不是对任何已训练 Hepta 模型的实测评价。

因此新的用户轨迹能改善覆盖，但真正自主使用 Cell/Circuit 后产生的状态，还需要受控闭环数据、回退机制和分离的验收任务。可逐步扩大被允许替代教师的决策范围；不能从一次 readout fit 直接跳到自主全 agent。

### 5.2 只有观察数据时，未执行动作的收益可能不可识别

两个环境可以在所有已记录教师动作上完全相同，却在未被执行的另一动作上分别给出 +1 与 −1。相同历史日志不能分辨这两个世界。这说明，无论采用 BP、矩阵直接求解还是精巧的权重编辑，仅凭该日志都不能证明那个新动作是未来有用的。

训练 certificate 可以证明实际候选接近声明的有限数据目标最优值；Merkle 根可以绑定数据；签名可以证明某个实体作出了声明。它们都不自动证明独立任务收益。PoUW 若针对质量增益结算，需要额外任务分布、验收权限、挑战/验证者和成本协议。若只对已约定的服务交付付款，应明确它是服务履约，不把它混作模型已进化的证据。

## 6. 与当前 Hepta A/B/C1/C2/D 源码的具体对应

### 6.1 已经存在的正确基础

本轮还读取当前冻结组合中的 `native_cell_sample.rs` 全文及 `native_turn_capture.rs` 的数据结构与捕获边界。`NativeObservedTurnV1` 明确只保存这条 worker 真实连接产生的可见 TurnStart、terminal 与 settled output，不假定完整 token/tool 历史、教师正确性或不可变 provider 权重。`NativePreTargetCellInputV1::read_action_sample` 会重新经过当前 Memory Replay 检查，关联同一个输入、教师 profile、请求与终结观察，随后构造 ordered one-hot 标签。这个对象仍是 DENY_ALL 的来源材料，不是更新授权。

已有 A 把数值 recipe 与旧 sparse recipe 分域；B 要求真实外部 ModelUpdate lease、绑定完整 use digest，并由有界 worker slot 驱动实际 journal attempt。C1 增加顺序敏感的 UTF-8 表示及独立 profile；C2 修复 candidate retention 仍误用旧投影的问题。这些都是有限任务训练的真实组件。当前 C2 同标签 AB/BA 用例证明输入、训练和 retention 的组合连通；它没有证明学到了 AB/BA 分类，更不是生成模型能力实验。

新 D1 使用明确的 \(L/Q\)、小 K 提案和原整数证书；D2/D3 正在补 learner、持久化版本与实际调用。这个 Q24 CellHeadV1 仿射头应与 HMCELL3 的 Q12 两层网络分别标识。没有完整编译/执行的阶段仍保留 SOURCE_ONLY。

### 6.2 下一代 trajectory schema 应绑定的内容

这些是待实现合同，不是当前已有的全部字段：

| 内容 | 作用 | 缺失时应怎样处理 |
|---|---|---|
| 物理调用、attempt、parent/branch、tool-call/return 关联 | 重放顺序、分支与工作去重 | 保留不完整事件，不补造成功轨迹 |
| 原始可见请求与实际响应字节、流序列/终止状态 | 证明被观察的内容与截断边界 | 只能用于已完整可证的投影 |
| 捕获模式、教师声明、学生 artifact、tokenizer/模板/处理器身份 | 防止跨策略、跨表示混用 | unknown 不得提升为权重身份或概率证明 |
| 用户/工具/模型 token 或事件 masks | 区分条件与监督目标 | 不把工具输出当成模型自行生成 |
| task/rollout/prompt-group/训练行关系 | 统计单位和共享成本 | 切分不能创造新任务或新工作 |
| 实际行为概率及其温度/采样规则（仅算法需要时） | 明确离策略修正适用范围 | 选择有依据的监督/离策略目标，不填造概率 |
| 当前来源使用权限、用途、模型更新权限与消耗 cut | 保持 read 与 update 权限区别 | 未获得权限的材料不能入训练执行 |
| 独立任务验证、实际工具结果、失败/拒绝/UNKNOWN | 模型增益和履约证据 | 无结果就保留未知，不以训练 loss 代替 |

同一逻辑任务可以有树或 DAG 的可见结构。因果边只在观察到的关联上建立，不能用墙钟先后推断“后发生就依赖前者”。后台分支没有汇入最终结果时，也不应仅因消耗 token 就被定义为有用贡献。

### 6.3 低资源而有判别力的下一项实验

先在现有真实 mock transport、Memory owner、ModelUpdate fixture 与原 journal 之间建立两个不同动作标签，用有解析预期的有限任务检验 ordered profile 的学习结果；加入不参与拟合的保留输入，并与旧 ByteClass 的已知碰撞作对照。只检查真实候选数值与 cold artifact 的推理结果，不依赖 mocked fitter 或伪造 feature batch。随后才增加新的任务家族、教师或表示。

该实验能关闭“数据已接通但没有证据表明训练会区分动作”的具体缺口。它不能关闭“foundation model 能力已出现”。真正的下一层目标还需要可训练共享表示/生成器、可扩展路由和新任务评估，而不是把更多有限 readout 的数量当成能力证明。

## 7. 最新少轨迹蒸馏结果应怎样用于本项目

[Distilling Visual Agents from Limited Interaction Experience, 2611.28618v1](https://arxiv.org/html/2611.28618v1) 提供了值得研究的方向：少量有覆盖性的历史可以用于改进学生。但该文的“四条历史”不是四次训练计算。所述 OPD 配置是 100 次更新、每次 64 个学生响应；fixed-history OPD 仍生成新学生响应并进行教师评分，使用 Adam。同文 SFT 分支使用教师响应，不能把这 6400 次学生响应的计数跨用到 SFT 分支。新响应不执行到环境，因此优化阶段没有新环境交互，不等于没有新推理或教师成本。

该文附录还明确响应 token 表排除了前缀处理、教师评分、候选采集、标注和评估，未报告完整 GPU 小时或 API 成本；原面板部分用于开发观察，独立面板及重复训练的证据范围需要分别看。这些限定使它适合作为“先选高信息量轨迹，先做低成本可判别实验”的参考，不能被用来宣布 Hepta 用几条日志即可无 BP 获得通用模型。本次只读了明确的正文和成本/信息边界段落，没有复现作者实验或审计其配套代码。

## 8. 完整成本与验收标准

每个改动都应同时报告所解决的质量问题与其完整代价：

\[
C_{\mathrm{total}}=C_{\mathrm{capture}}+C_{\mathrm{source\ checks}}+
C_{\mathrm{representation}}+C_{\mathrm{teacher}}+C_{\mathrm{student\ generation}}+
C_{\mathrm{update}}+C_{\mathrm{retention}}+C_{\mathrm{verification}}+
C_{\mathrm{network}}+C_{\mathrm{durable\ storage}}.
\]

这里的加法是会计分类；CPU 秒、GPU 秒、网络字节与货币不能不经明确换算就混成一个物理标量。并发 wall time 也不等于各项时长的简单相加。重用用户本来就需要的教师调用，可以减少额外采集量，但读取、授权、训练、验收和新的 teacher scoring 仍有真实代价。

“训练时间优势”应在相同父模型、相同目标、相同有效训练样本、相同验收集合与容差下比较整个闭环。小矩阵 solve 更快，不代表整个采集到采用周期同比加速；更便宜的生成器若显著增加工具调用和失败，也可能提高总成本。

本轮关闭的是固定源码行为、统计单位和若干不成立推断的辨析，并形成可落实的接入合同与下一项有限实验。仍开放的是：完整可见 token/tool trajectory 的生产接入、真正的学生环境闭环、独立多任务收益、公开部署的权限签发入口、跨 Cell 信用与合并、实际 Chain 模型家族桥接、HIA 原运行未知项，以及 foundation 级能力与扩展规律。后续用实际源码和可判别结果逐项推进，不把这些开放项改写为 PASS。

## 证据索引

- 固定源码身份：`SOURCE_IDENTITIES.json`（原 17 文件取回记录，保留不改）。
- 实际全文范围与新增三文件：`READ_SCOPE.json`（20 文件，248,730 B）。
- 自写精确检查：`check_causal_units.py`、`EXACT_CHECKS.json`；未执行第三方测试。
- [Agent Lightning v1.0 技术报告](https://arxiv.org/html/2608.17528v1)：token 前缀、rollout 统计与控制面所需条件；报告不能替代所审实现。
- [少轨迹视觉 agent 蒸馏论文](https://arxiv.org/html/2611.28618v1)：特别关注方法、附录 H/I 和评价信息边界；作者数据不作为 Hepta 实测。
- Hepta 冻结阶段索引：`ordered-utf8-training-c2-source-v1/COMBINED_SOURCE_IDENTITIES.json`、`neuron-dual-action-source-v1/stage-d1-prefmt-v1/SOURCE_IDENTITIES.json`；各自代码资格单独保留。
