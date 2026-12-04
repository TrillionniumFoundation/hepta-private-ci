# 从被动轨迹到自主 agent：可识别性、学生访问分布与最小在线闭环

## 结论与本次范围

**现有被动捕获可以成为有来源约束的行为学习材料，但不能单靠增加同类日志，证明学生在自己新到达的状态上会采取正确行动。** 最窄的推进方向是一个显式启用、动作有限、环境可核对的在线循环：冻结当前学生与动作语义，让学生在既有权限边界内提出行动；保留真实执行与不确定结果；在实际访问的新状态上取得另外获准的教师标签；再用现有来源、模型更新和独立评价入口接受或拒绝候选。下面给出这个方向成立的条件，以及当前具体缺少的 caller。

这不是“被动学习没有用”，也不是“自主 agent 一般不可能”。本文的不可识别例子都明确限制了已有信息和允许的环境；新的覆盖、可信结构假设、环境反馈或教师查询能改变这些前提。反例使用彼此可区分的状态，不重复此前固定 encoder 的输入碰撞命题。本文不把工具日志解释成隐藏思维链。

工作范围是 24 个已保全源码实体的身份核对，合计 962,065 字节，其中 12 个较小实体全文阅读，其余按 SOURCE_READ_SCOPE.json 和 ACTUAL_CALLER_ADDENDUM.json 的明确范围阅读。这里组合引用了三种不同状态：

- 已完成 worker 原门后保全的最终选定源码。其 FINAL_SOURCE_FREEZE 明确记录测试后两处 clippy/格式变化、没有再跑测试，也不声称 Core 全包或整个 workspace 获得资格。
- Q3A 和 Q3B V5 的独立冻结候选，仅 SOURCE_ONLY；不能借 worker 的结果给它们资格。
- 原 Chain 私有候选 7f582fad85d708526a0eb406c35de3378f39e8be 的已核源码引用，tree 为 c8efb89d81be2ddd04ad6d6f586ebc33e5b00d9f；本轮没有再扫全仓或执行原门。

唯一新执行是 PLAN 事先声明的七个标准库 Fraction 有限检查，实际 0.0004862 秒；没有模型、第三方代码、Rust、Cargo、HIA、项目测试或工具行动。它核算有限实例，不是训练性能测量，也不代替下面的一般证明。

## 1. 当前真实材料包含什么

下表的 S 编号指向本目录的源码读回索引及保留的实际正文/范围。它们是实际接口事实，不是新设计已经实现的声明。

| 已有入口 | 本轮核对到的实际材料 | 仍不能由该材料推出 |
|---|---|---|
| native_passive_output.rs，S01；native_run_control.rs，S04 | 原 live stream 中一个有明确 final_answer phase 的有限文本投影；请求、终态和 item 绑定；原 durable settle 成功后才 publish | 完整工具轨迹、教师正确性、隐藏推理、当前 Replay/训练许可 |
| Q3A native_turn_capture.rs，S17 | 私有 NativeObservedTurnV1；实际 TurnStartParams、typed terminal、settled output；默认 DENY_ALL；plain/no-Cognitive 只限定本客户端分支 | 完整 provider 上下文、固定 provider 权重、真人作者、所有历史或所有失败尝试 |
| Core visible_provider_input/capture，S06–S08、S15–S16 | 实际 UserInput record/emit caller 创建的私有来源；与 HTTP Allow 请求的 item id、内容、位置唯一对应；完整 encoded body 只留 SHA；明确 final text | 输入在人类 UI 真正显示、完整 prompt 被保存、观察记录本身 durable、日志能还原被哈希但未保存的上下文 |
| provider_tool_capture/slot，S09–S10 | 同一私有 channel ticket 关联真实 provider 输出与实际 tool attempt；两个独立终态观察；结构化 ToolName；原 owner 容量、stop/generation 门 | provider 完成就等于工具成功，或工具结果已被下一次模型消费；没有 ACK 就等于未执行 |
| tool_attempt_capture 与原 Runtime/registry，S11–S14 | 实际参数、hook 后有效参数、handler 阶段、构造出的 model input、取消和原 policy terminal phase | 任意外部副作用已回滚；success_for_logging 就是任务效用；构造 model input 就是后续模型已读到 |
| native_teacher_capture、native_cell_sample，S02–S03 | 明确启用有限动作 schema；实际观察到 action_id；当前 Replay 后才与原 pre-target batch 结合为有序 one-hot Q24 行；物理 row_id 不因续期变成新工作 | action_id 是工具调用权限；该标签是独立任务奖励；一行材料就是 TrainBound 或模型采用许可 |
| Q3A training/material/executor，S18–S19 | 原模型、profile、来源切面和两类授权绑定；训练与 retention 均非空，总行数至多 32；原 journal 与两个 current cuts；有限 slot | 无限数据聚合、所有历史使用始终合法、全局原子多策略 snapshot、超时即未拟合 |
| Chain selected Q24 与 paired evaluator，S20–S22 | 实际 selected owner/cache 下的数值输出；原 paired 父/候选输入和行一致性、去重、部分 verifier 重算 | 自动 argmax/工具执行、当前 FinalUse、真实线上采用、普遍泛化或学习奖励 |

有两个对学习结论直接重要的选择条件。

第一，native final-only 来源只在实际成功 settle、终态满足投影规则且容量允许时出现。空答案、未知 phase、重复/晚到事件、超限或未成功终态可能没有可用目标。因而“读到的目标集合”是条件于捕获成功的集合。若把它直接当所有请求的随机样本，就可能把失败、困难状态或超限状态排除出分母。本文不假定这种缺失与任务难度独立。S01、S04、S17 的拒绝是来源边界的正确收紧，不应为增加样本放宽。

第二，Core 的普通 final-only 捕获与 provider-tool 关系不是同一个东西。后者可以保留 unknown、handler_started、terminal_unconfirmed 等有意义的实际状态；不能为了训练一个“干净成功集”把这些记录改写成成功、未执行，或者悄悄丢掉。S09 的 completion_confirmed 只确认 provider 侧观察规则；S11 的 handler 与 model input 仍分别陈述事实。

## 2. 可识别性的严格问题：数据能否排除另一种世界

设真实环境为 \(M\)，可见历史为 \(h_t\)，日志行为策略为 \(\mu(a\mid h_t)\)，待采用学生为 \(\pi\)。观测器还可能只保留某个投影，并以事件 \(C=1\) 表示记录最终可用。已保留数据的分布是 \(P_M(D_\mu\mid C=1)\)，不能无条件写成学生的 \(P_M(D_\pi)\)。

给定目标量 \(V_M(\pi)\)，如果有两个合法环境 \(M_0,M_1\) 在全部现有可观测日志上分布相同，但目标量不同，那么仅靠这些日志，该目标量没有被识别。这里没有主张环境一定属于某个参数化族；一旦额外给出可信结构约束，兼容环境集合可以缩小。

### 2.1 缺失动作支持：再多完全同类日志也无法估值

只有一个可见状态 \(s\)，行为策略总选 \(a\)，其奖励为 \(1/2\)。两个世界仅在从未采取的 \(b\) 上不同：

\[
r_0(s,b)=0,\qquad r_1(s,b)=1.
\]

所有长度为 \(n\) 的已执行行为日志完全相同，任何 \(n\) 都如此；但永远选 \(b\) 的目标策略价值分别为 0 与 1。对任何只依赖日志和独立随机数的估计器 \(Z\)，两个世界的 \(Z\) 分布相同，而逐点有

\[
|Z-0|+|Z-1|\ge 1.
\]

所以两个世界均衡先验下的平均绝对估计误差至少 \(1/2\)，进而至少一个世界的期望误差不小于 \(1/2\)。C1 只核了这组表和有限代表值；对任意随机估计器的结论来自上述不等式。

这个命题不禁止继续采用已知的 \(a\)，也不禁止利用可信环境模型推断 \(b\)。它说明：缺失区域的值不是日志自身提供的事实。把同一 checkpoint、同一响应或同一任务复制给更多用户，不会产生 \(b\) 的新观测。

若行为以 \(\varepsilon=1/100\) 选择 \(b\)，100 条**独立**日志仍以

\[
(1-\varepsilon)^{100}=(99/100)^{100}\approx0.366032
\]

完全看不到它。C2 的数值是解析概率，不是 Hepta 的实测失败率。真实多用户轨迹可能有关联；不同 request id 或 digest 不能证明独立性，去重也不能替代独立性。

### 2.2 识别条件需要作用在实际条件历史上

一种标准、充分但较强的修复条件是：目标可能访问的每个历史—动作对都有日志支持，并且能获得实际条件行为概率。形式上需要关注

\[
d_\pi(h)\pi(a\mid h)>0 \Longrightarrow d_\mu(h)\mu(a\mid h)>0.
\]

对可能改变因果结果的隐藏环境状态，还需要随机化设计、足够的观测历史或其他可信的可识别假设。单纯的边际动作频次不等于 \(\mu(a\mid h)\)，更不等于按该动作干预后的结果分布。第 5 节给出两种动作都出现、仍不能识别干预值的具体例子。

这里的历史应是所声明任务真正需要的决策信息；不能用一个 request hash 代替没有保留的状态正文，也不能把观察到的 final answer 当作完整历史。

## 3. 学生访问分布：教师一直成功，也可能没有恢复样本

### 3.1 一个不依赖 encoder 碰撞的两步构造

教师在起点总走 safe，所以其原始轨迹从不进入可见、独立的恢复状态 \(u\)。假定当前部署学生仍会因错误或所声明的扰动，以 \(\eta\) 到达 \(u\)。两个兼容世界在 safe 路径上完全相同；在 \(u\) 中，世界 0 要选 recovery-0，世界 1 要选 recovery-1，正确则完成任务，错误则失败。

令任何从相同日志学出的恢复策略以概率 \(q\) 选 recovery-0。相对于能够在 \(u\) 正确恢复的策略，两世界的损失分别为

\[
R_0=\eta(1-q),\qquad R_1=\eta q.
\]

均衡先验平均为 \(\eta/2\)，与 \(q\) 无关；随机训练或相同 seed 耦合也无法区分两个世界。C3 取 \(\eta=1/10\)，得到 \(1/20\)。

**这条下界条件于学生仍以 \(\eta\) 访问 \(u\)。** 若一个改进消除了起点偏差，使 \(\eta=0\)，下界随之消失；本文不把它说成任何模仿器都永远有 5% 错误。若在实际 \(u\) 取得可信的对应恢复标签，这个有限歧义也能消失。它指出的是已有轨迹没有回答“偏离之后怎么办”。

### 3.2 教师混合与教师查询不是一件事

在上面的特定两步例子，只在第一步以概率 \(\beta\) 执行教师、否则执行学生，得到

\[
P(u)=(1-\beta)\eta.
\]

因此始终由教师执行，即 \(\beta=1\)，不会产生恢复状态的标签机会。C4 核了 \(\beta=0,1/2,1\)。这个线性式只属于该第一步混合构造；一般多步状态分布并非两个 occupancy 的简单线性混合。

“查询教师在当前状态建议什么”不要求执行教师建议，更不意味着可以跳过当前行动权限。相反，若选择了教师行动来干预环境，访问分布也改变了；两件事的成本、权限和因果解释必须分记。教师标签必须对应当时真实可见的状态和所声明任务；标签请求后的环境变化不能靠旧快照 hash 消除。

### 3.3 长程偏差为何可能累积

再取一个明确构造：每个仍正常的步骤独立以 \(\varepsilon\) 进入吸收失败态，失败步骤及之后每步损失为 1。总 \(T\) 步的期望损失是

\[
L_T=\sum_{t=1}^{T}\left[1-(1-\varepsilon)^t\right].
\]

C6 的 \(T=10,\varepsilon=1/10\) 给出精确值
\(41381059609/10^{10}=4.1381059609\)，小于逐步 union bound \(5.5\)。
这不是所有 agent 的损失公式；它说明相同的一步错误率可以经环境动态转成不同的长程代价。能否恢复、错误是否吸收、行动是否可重放，都是任务本身的性质，不能由 final-only 日志数量决定。

## 4. DAgger 真正提供的连接，以及这里不能继承的定理

原始 DAgger 的核心是：执行当前混合策略，在它**实际访问**的状态上请求专家标签，聚合数据后更新，再选择验证合适的策略。其无悔保证需要所声明的在线学习、损失、采样与混合条件；不是“最后一个 checkpoint 必然更好”。原论文也实际列出 ridge 基学习器，因此算法框架不要求 BP。[P1]

对本项目最可复用的是“访问—标签—更新”的次序，而不是套一个 DAgger 名字。已有 ActionOnly ridge/dual solver 可以担当受限的监督学习子程序，但当前 S18 的接受域是训练、retention 均非空且合计至多 32；每次选定来源和 parent 都受当前授权约束。它没有实现原 DAgger 的任意增长聚合数据集，也没有给出在线 regret 证书。

因此最初可以认真验收**一次有界数据获取与候选改进**，不能直接声称原论文的渐近保证已经落到当前代码。将来若采用淘汰窗口、优先经验、撤回后删除样本或持续改变特征，必须重新说明在线目标与比较类；不能在实现只保留 31 个训练行时，理论仍默认为所有迭代数据都参加拟合。

这里还有教师语义的限制：

- final answer 的文字可以作行为监督，但不自动标注此前每个工具决策。
- 同一个有限 action_id 必须有固定语义。把不同教师或不同工具版本的同名标签混合，可能得到一个没有固定任务解释的目标。
- 教师也可能错误，或以不同效用偏好行动。模仿损失下降与真实任务效用上升应分开评价。
- 普通标签监督不要求教师 logprob。若另外声称 off-policy 无偏估值，就要满足那一估计器的行为概率与环境假设；这是另一项要求。

## 5. 工具状态与反事实：真实执行日志仍不等于干预证据

### 5.1 边际覆盖充足但存在隐藏选择的例子

令隐藏环境位 \(H\) 公平取 0/1，行为总选 \(A=H\)。日志只保存动作 \(A\) 与返回奖励 \(R\)，不保存 \(H\)。定义两个世界：

\[
M_0:\ R=\mathbf 1[A=H],\qquad
M_1:\ R=1.
\]

两世界中观察到的 \((A,R)\) 分布完全相同：动作 0/1 各半，奖励总为 1。但强制动作 0 的真实价值分别是

\[
E_{M_0}[R\mid do(A=0)]=1/2,\qquad
E_{M_1}[R\mid do(A=0)]=1.
\]

若误把边际 \(P(A=0)=1/2\) 当作有效行为倾向，用 \(2\mathbf 1[A=0]R\) 加权，两个世界都会估成 1；在 \(M_0\) 中错误。C5 精确枚举了这一点。

这并不反驳正确的 importance sampling：若把 \(H\) 纳入条件历史，行为在每个 \(H\) 下仍只执行一个动作，目标在另一动作上缺少条件支持。要恢复识别，可以获得获准的随机化行动覆盖，或引入另有证据支持的结构模型。仅补一个名字叫 state_digest 的字段，不满足任何一种修复。

本项目里的隐藏状态可能是工具可见文件版本、服务 revision、权限、外部进程状态或未保留的上下文；本报告没有把它等同于模型的隐藏思维链。S06 完整 request 的 hash 可以证明两份已知 bytes 是否一致，不能从 hash 恢复未知内容。S11 的实际参数和返回文本也不自动构成可重置的世界快照。

### 5.2 哪种 off-policy 路径是有条件成立的

Jiang–Li 原文的 IS/DR 估值建立在具体的有限时域数据与行为策略设定上；目标策略和拟合的值函数需要与评价样本隔离。顺序 DR 使用逐步行为比率，置信区间的范围要计入权重，而非只看原奖励。本文不复用其实验分数，也不把 DR 当作缺失支持或隐藏选择的自动修补器。[P2]

在完全支持、条件概率已知、环境分布合适且固定目标不依赖评价样本的有限情形，可以直接验证：

\[
E_{\mu}\!\left[\frac{\pi(a)}{\mu(a)}r(a)\right]
=\sum_a\pi(a)r(a),
\]

\[
E_{\mu}\!\left[
\widehat V+\frac{\pi(a)}{\mu(a)}(r(a)-\widehat Q(a))
\right]
=\sum_a\pi(a)r(a),\qquad
\widehat V=\sum_a\pi(a)\widehat Q(a).
\]

C7 取 \(\mu=(3/4,1/4),\pi=(1/4,3/4),r=(0,1)\)，即使固定预测
\(\widehat Q=(1/2,1/4)\) 不正确，两个期望均为 \(3/4\)；单独模型预测为 \(5/16\)。DR 的单样本值为 \(7/48\) 与 \(41/16\)，范围宽度 \(29/12\)，已经不能套用原 paired 原始收益差的 \([-1,1]\) 界。长程权重连乘还可能进一步扩大验证成本。

对本项目，下面三种证据须分开：

1. **行为监督**：真实输入与可用标签，能拟合某一行为映射；不要求知道所有动作概率。
2. **off-policy 价值估计**：必须额外有实际条件 logging policy、支持和环境识别条件；估计的文本概率或日志频率不能无声明地替代它。
3. **在线 paired 评价**：直接在冻结候选后取得新任务与实际结果，可以避免依靠历史行为概率；但要确保父/候选面对可比较环境，保留失败/Unknown，并防止训练方挑选结果。

## 6. 接回实际 caller：最窄闭环的实现边界

### 6.1 已有的真实执行接点

本轮额外核了两个实际调用点：

- S24：Core session/turn.rs 的 run_sampling_request 构造带原 Session、StepContext 与 tracker 的 ToolCallRuntime。
- S23：stream_events_utils.rs 的 handle_observed_output_item_done / handle_output_item_done_inner，从实际 provider item 构造 ToolCall，并把原私有 provider ticket 沿同一 channel 交给 ToolCallRuntime。
- S13 → S12 → S14：真实 Runtime 经并发执行门、router 和 registry，原 enforce_tool_admission、PreToolUse hooks、enforce_tool_authorization 在 handler 之前运行。
- S20–S21：Chain observe_selected_q24_utf8_v1 读取 actual selected manifest/cache，输出 action logits、value、uncertainty 和 abstain 标志；没有选择工具、自动 argmax 或执行行动。

因此缺口不只是一个“保存更多轨迹”的 API。当前已读 caller 中没有把本地 Cell logits 作为下一步动作来源、同时保持原 ToolCallRuntime 权限与状态关系的 local-policy 分支。这个新分支需要实际调用者；单独加一个公开预测 facade 不会闭合它。

尤其不能把本地 Cell 决策伪装成 provider 的 ResponseItem，然后附上 provider ticket。那会混淆行为来源。正确的新分支必须标记 local-policy 决策来源；若走既有无 provider-origin 的 Runtime 路径，原 Tool V2 仍可记录真实 dispatch，但不会自动产生 ProviderBoundToolRecord。是否允许把这种新来源纳入训练，是另一个明确的来源 profile 和许可检查。

### 6.2 建议的首个可审实现切片

建议把第一版限制为**显式启用的一种两步有限任务**，只用已存在、非任意命令的结构化工具；环境有真实可核 revision/可恢复语义。这里提出的是接线设计，未修改源码、未安装默认策略。

| 阶段 | 要实际调用/保留的 owner | 新增的最小事实或门 |
|---|---|---|
| 配置与候选冻结 | 当前选择/parent owner；原 StepContext 工具表 | 精确 CellHead/encoder/action 顺序、selector/tie/abstain 规则、任务与环境 schema、动作到 ToolName(name, namespace) 和参数模板的固定映射 |
| 观察当前状态 | 实际环境/工具 owner；原 Session | 有限任务所需状态正文与版本，当前权限；缺少相关状态就拒绝或缩小声明，不用 hash 冒充正文 |
| 选择行为来源 | 原 sampling/turn caller 新的显式 opt-in 分支 | 在行动前记录 teacher/student/mixed 来源；若随机混合则记录真实概率与版本。教师标签请求与教师执行分别计数 |
| 真实工具调用 | S13 Runtime → S12 router → S14 registry | 新分支返回受限 ToolCall，仍过全部原 admission、hooks、authorization；本地 logits、Replay 或训练 lease 均不授工具权限 |
| 结果与下一状态 | 原工具 owner/终态记录和实际状态读回 | 区分拒绝、handler_started、已提交、unconfirmed、取消；不得从 timeout 推出未执行；不得盲目重新调用副作用工具 |
| 新访问状态标签 | 原 native 请求/捕获与明确允许的教师请求 | 先冻结真实状态输入，再从实际回复取得标签；保留 teacher/model/config 与任务/action 语义。不把离线作者填写的 action 当观察到的教师 |
| 有界更新 | S03、S18–S19 的当前 Replay、model use、原 journal/witness | 原始私有来源生成样本；训练+retention≤32，两个集合非空；两次当前检查和单次 attempt 不变 |
| 独立接受 | 既有 paired 框架与先前统计接受设计 | 候选先冻结，之后独立任务；父/候选同环境条件与原输入语义；任务 outcome 由实际 verifier 检查；Unknown 不接受、不静默补样 |

动作映射不能仅是两个字符串 read/abstain。ToolName 的 namespace 必须保留；输入 schema、参数来源、权限和副作用类别也必须绑定。S11 已经说明 flattened tool name 不是唯一身份。若 hook 改写参数，应同时保留原建议与实际执行参数，并明确效用评价对象是“带这些 hooks 的完整策略”。

代码实施前仍有一个必须补的依赖与生命周期设计：ToolCallRuntime 是 Core 的 crate 内接口，而已有数值训练 owner 在 worker/Neuron 家族；不能直接假定跨 crate 可调用，也不能为接入而造循环依赖。下一个自然 source slice 应同时包含：现有 turn caller 的显式分支、实际只读模型 owner 到有限决策的适配、原 Runtime 的调用和两步真实集成对照。只有 trait/JSON 类型而无 caller，不算交付。本文没有宣称这个新分支现已编译可用。

### 6.3 教师查询与环境变更之间的时序

新的标签若针对状态版本 \(v\)，行动前环境已变成 \(v'\)，就不能继续当作对 \(v'\) 的真标签。对于需要这一保证的有限任务，应由实际环境 owner 提供版本比较/排他或允许的重新观察；仅在 prompt 写入 \(v\) 不是原子检查。

同样，当前来源撤回后，历史日志仍可作为过去发生过什么的材料，但不能冷恢复出新使用权。S18 的 current policy 读是有序各自切面，不是全局同时 snapshot；S19 的取消等待也不会撤销已 admitted 的同步 worker。在线循环应使用相同 request 查询真实历史，不能以重启或新 attempt id 重新拟合来规避不确定状态。

## 7. 验证协议：先验证闭环，再验证收益

对于第一版有限任务，建议先满足下面可执行验收条件；这些是未来测试/原门的计划，本轮没有执行它们。

1. **真正的学生行动**：显示新的 local-policy 分支调用同一个 Runtime 和实际 handler，决策输入仅来自声明状态；不能以预写 response 或预写 rational weights 冒充学生运行。
2. **支持集对照**：teacher-only 控制不访问恢复状态；学生偏离后实际访问该状态，新增标签必须绑定其真实版本。没有新标签时，不宣称恢复动作已被识别。
3. **权限负例**：原工具授权撤回/拒绝时，新增分支不得调用 handler。来源 Replay 和模型更新授权分别失效时，原更新 owner 必须拒绝。
4. **终态负例**：在真实 handler 已启动、已提交及 ACK 未确认三个 cut 取消；保留原 Unknown/withheld 语义，不能自动重新执行。
5. **来源反例**：相同 provider call id、错误 namespace、跨 turn、旧 generation、冷 JSON、已换 parent 或旧状态版本不能创建新 live provenance。
6. **标签质量与效用分离**：教师 schema 有效但答案错误时，行为模仿可以发生；任务 verifier 必须独立判失败。标签可用不是收益证明。
7. **容量与选择偏差**：满 slot、final 缺失、超限、重复输入和未知终态全部有可审拒绝/未完成记录，不把它们从已登记评价预算里抹掉。
8. **冻结后独立 paired**：父与候选在可比较的真实环境起点运行；若无法重置真实状态，就必须另行随机化并限制估计对象，不能仅靠同 prompt 宣称反事实配对。
9. **旧门不松动**：现有 paired 跨 future/retention 的 task/token 去重保持；若新采样抽到被旧门拒绝的重复，按既有 addendum 记 abort、不接受，不偷偷重抽。
10. **完整成本**：登记教师、学生、工具、状态重读、拟合、retention、验证、日志和 reconciliation 成本；不得只报告矩阵求解耗时。

S22 的原 paired reader 可以复用父/候选冻结、相同有效输入、行和来源 hash、token 去重及 finite JSON verifier 重算；但它目前明确返回 actual_consumer_use_verified=False、production_adoption=False。其 score_receipt 对 json_artifact/1 才重新算结构相等，其他 verifier 仍有 declared-success 边界。对有工具副作用的任务，需要新增真实 outcome verifier/runner 材料，不能把一个正确 JSON 回答当作实际操作已完成的证明。

收益接受应沿先前统计协议：候选冻结后再取独立 challenge；控制适应性候选和多次查看；保留所有 abort 与预算。原 training retention 是拟合合同的一部分，不自动变成独立效用留出。本文没有新增 Chain issuer、奖励、共识规则或链事件。

## 8. 学习与验证的完整成本

一种明确记账方式是

\[
\begin{aligned}
C_{\mathrm{online}}
={}&C_{\mathrm{register}}
+\sum_i\left[
m_i C_{\mathrm{reset}}
+\sum_{e=1}^{m_i}\sum_{t=1}^{T_{ie}}
\left(
C_{\mathrm{student}}
+C_{\mathrm{authority}}
+C_{\mathrm{tool}}
+C_{\mathrm{state}}
+I_{iet} C_{\mathrm{teacher}}
+C_{\mathrm{log}}
\right)\right] \\
&+\sum_i\left(
C_{\mathrm{fit}}
+C_{\mathrm{source\ revalidate}}
+C_{\mathrm{retention}}
\right)
+C_{\mathrm{independent\ evaluation}}
+C_{\mathrm{reconciliation}} .
\end{aligned}
\]

这是阶段记账式，需在实际 profile 中消除共享工作重复计数；例如教师行动模式没有执行某次学生前向，就不能照式机械计入。并发减少墙钟也不等于减少总工作。若查询每个实际访问状态，教师标签数最多为所选查询点数之和；即使训练用 ridge 而不用 BP，教师推理和原工具执行仍是真实开销。

被动捕获可以不额外发第二次教师请求，但启用某些 Core 捕获会走 HTTP 并抑制 WebSocket prewarm，不能直接称零运行开销（S06）。在线主动查询新状态已经不同于“只读原用户轨迹”；必须另列显式开启、成本和允许范围。

当前每份训练 material 的 32 行上限不是整个系统无限累计数据的内存/计算界；caller 拿走 Arc 与多个 material 仍另计。若未来要把更多用户数据汇总，至少需要物理来源去重、许可有效期、任务与策略版本对齐，以及与统计单位一致的计数。大量重复相近轨迹可以提高某个常见区域的估计精度，却不能凭总数证明缺失支持区域已覆盖。

## 9. 唯一有限检查的结果与限制

| 预声明检查 | 精确结论 | 不能据此声称 |
|---|---|---|
| C1 零动作支持 | 相同日志，目标值 0/1；均衡平均绝对误差下界 1/2 | 任何有结构先验的模型也不能推断 |
| C2 稀有覆盖 | \((99/100)^{100}\approx0.366032\) | 实际多用户样本独立或实测缺失率如此 |
| C3 未见恢复状态 | 条件于 \(\eta=1/10\)，均衡恢复损失 1/20 | 学生起点误差永远无法消除 |
| C4 教师/学生混合 | 特定第一步混合的访问概率 \((1-\beta)\eta\) | 一般多步 occupancy 线性混合 |
| C5 隐藏行动选择 | 相同 A/R 日志，do(A0) 价值 1/2 和 1 | 正确条件 propensity 的 IS 有错 |
| C6 吸收错误 | 10 步期望损失 4.1381059609 | 所有 agent 都有这个代价 |
| C7 完整支持 | 已知 propensity 的 IS/DR 期望均 3/4，坏模型单独为5/16 | 缺失支持能靠 DR 自动补出 |

PLAN：2f6a6e3c16f16669eef963db642b45a49040ef0b37aa8a50f7323a3883a064c4。脚本 7,879 字节，SHA256 为 dbd47bf1f98dc1525e35eb88a7b62b8fa3c2af6ebb61b6c220909c47c7e1d853。结果 SHA256 为 b566c46190164d4c3f5b49381b294698fdf1421aebc693785bd27130f91ad7ba。只有一次实际执行；计时包含该小脚本主体，绝不是模型训练或工具交互耗时。

另有一次**元数据摘录脚本**因先前 sed 允许的 EOF 之外行号而 IndexError，原失败记录和脚本保留。独立 v2 仅把实际阅读末行截到真实 EOF，并逐字检查已存在输出；24 个源身份没有因此变化。没有重跑上述七例，也没有把这个整理错误记成项目原生失败。

## 10. 可继续推进的具体开放项

最有价值的下一项不是再增加一个日志 digest，而是让一个受限学生动作真正从当前模型 owner 进入原执行 owner，并把它导致的下一状态重新送回有权限的标签/训练链。现有来源、Unknown、current-use、journal 和 paired 组成部分可以保留；新的 decision caller、环境状态契约、标签任务语义和独立 episode outcome 是需要补齐的东西。

先完成这个小闭环，可以支持有限声明：“在这个任务、这些环境版本与允许行动中，候选在自己诱导的访问状态上有新的覆盖，并通过冻结后的独立收益门。”它不能自动升级为全部工具、全部用户、跨模型全部行为的 foundation 能力。后者需要逐步扩大可观察状态、行动支持与任务族，同时记录新增的真实反馈和完整成本。

### 一手来源与阅读边界

- **P1**：[Ross、Gordon、Bagnell，AISTATS 2011 原始 DAgger 论文](https://proceedings.mlr.press/v15/ross11a/ross11a.pdf)。本轮阅读理论与算法部分及第一项 ridge 设置，未声称读完全部实验或复现。
- **P2**：[Jiang、Li，ICML 2016 原始 off-policy DR 论文](https://proceedings.mlr.press/v48/jiang16.pdf)。本轮阅读模型假设、IS/DR、独立评价数据与置信区间范围、hardness 开头，未复现实验。
- PRIMARY_READ_SCOPE.json 给出官方 URL、版本、页面/检索行范围和未读边界；全文不复制进本报告。
- SOURCE_READ_SCOPE.json 与 ACTUAL_CALLER_ADDENDUM.json 给出 24 个实际源的完整 SHA/Git blob、阅读范围、不同候选家族状态以及保全的对应正文。
- 先前 statistical-utility-admission-v1 的 V3 与 SAMPLING_AND_EXISTING_DEDUP_ADDENDUM 是接受设计的引用，不是本次已实现的新服务。

