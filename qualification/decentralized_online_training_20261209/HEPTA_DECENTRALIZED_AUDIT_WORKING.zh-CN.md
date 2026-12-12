# Hepta 去中心化在线学习、Neural Circuit 与有用工作证明审计

日期：2026-12-09。工作版本；执行状态见末尾逐项闭合表。本文不会把提交回执、软件测试、固定数值拟合和真实新任务收益混算。

## 一、核心判断

这种系统在限定目标下可以建设：把用户获准记录的外部 agent 可观察轨迹，转成有版本、有任务语义、有结果反馈的训练数据；训练可热更新的局部 Cell；用有代价的路由和组合机制形成稀疏电路；以独立任务上的保守净收益决定采用与奖励。

现有代码已经提供了不少真实基础：原生神经算子与模型读出、Cell 生命周期与 owner、持久化 Circuit、授权和撤销路径、分布式数值训练、学习与保留研究、链端证据账本。最新分支还有三台真实主机上的软件任务与完整回执实验。将项目描述为只有概念或只有 mock 不符合证据。

但是，下面四个更强说法尚不成立：

1. 增加用户或复制 Cell，本身就必然增加能力。
2. 任意教师的被动轨迹足以恢复其全部策略、未观察动作价值或隐藏推理。
3. 能连接算子、完成一次拟合或通过编译检查，就等于已经形成新的 foundation model。
4. 权重编辑能够一般性地代替所有 BP，并保证更低的端到端训练时间。

应将长期目标写成可证伪的条件命题：在指定任务分布、成本口径、权限与数值合同下，增加独立有效经验及可组合的功能方向，能否使已经脱离原教师调用的系统持续提高净效用、保留旧能力，并优于同信息同资源的强普通模型。

## 二、审计范围与基线

本轮完成了仓库分支与关键树的完整索引，并深入检查训练、表示、路由、owner、HIA、评价、风险分配和结算前置条件。分支枚举、树枚举、差异审计和逐行语义审阅是不同工作；不将完整索引冒充已经逐行审阅数千个分支的全部历史。

| 对象 | 固定基线或本轮起始快照 | 已核范围 |
|---|---|---|
| hepta-private-ci main | 494689d10dde0883f9140b9ed6c42f1c97833fac | 完整树 13,096 项、11,575 blobs；关键学习与运行路径 |
| Hepta 分支快照 | 7,576 个，其中名字含 hia 的 300 个 | 相比 12 月 7 日快照增加 219，移动 2；main 未移动 |
| Trillionnium-Chain main | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 | 174 分支快照；main 下 trillionnium 1,700 blobs、1,621 Rust 文件 |
| Chain 相关候选 | 2ef39f13e29ebd34967d27861b581bacf5ae9293 | trillionnium 1,786 blobs、1,682 Rust 文件；与 main 的关键增量 |
| Semantic Circuit 研究 | 50ce475aaa7ad687ad14091238a254eb1ac5ae8c | 对 main 的完整 31 路径差异及生成器、加载器、consumer 链 |
| 最新 Cell 检查点 | 3b62c49a46dde34834254c88ebb31b20a4383f83 | 三 owner 原件、七角色共同语义与成本结论 |
| 六视图共享研究 | 500d6a8ed5a1901e4e4d64a653db7312a12597fc | 冻结协议、拟合源代码、原始结果及重复敏感性 |
| Self-editor | 621d21a24e48fb808c2a559bc6aa01c4d301bd7e | 三代有限编辑、冻结确认结果与强普通对照 |

快照数不包括本轮随后创建的交付分支。所有结论绑定固定提交；主线与未合并研究分支分开评价。HIA 分支保持原状。

后续增量检查还覆盖 Cell v9 新 head 4b5c1821b56c4a9aa7bcde3adf92623149e88559、WAL/selector 分支 e5df1cfdcce3f353cc8b62b14552865c1d1f9855，以及 Chain HIA 新 head 8bb9f3813ec985a4bbc64e5498fc5065e63115a9。中途分支快照为 Hepta 7,578、Chain 175；之后本轮又发布 Circuit 修复分支，故不把中途计数称为永远最新。完整增量说明保存在 FOLLOWUP_AUDIT.zh-CN.md。

[Hepta 基线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac)；[Chain 基线](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88)；[Chain 当前相关依赖](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/2ef39f13e29ebd34967d27861b581bacf5ae9293)。

### 当前实现的几个重要边界

Hepta 主线 h7_trajectory_store 的相关入口拒绝 Feedback、非零 reward、propensity/support 等内容。这个入口目前是生命周期证据存储，不能直接当成完整 RL 训练轨迹管道。其他研究分支确实有学习实现，不能据此泛化成全项目没有训练。

CircuitV2 已有类型化端口、DAG 与延迟反馈，但所审执行路径一次 activation 选择并推进一条 next edge。持久任务图与跨主机、并行张量神经网络不是同一个实现。端口 schema hash 相同只证明双方声明一致，不证明两个教师的隐空间已经对齐。

Chain 当前 main 与相关候选仍保留 runtime_implemented、work_profile_qualified、public_testnet_ready、release_ready 为 false，active_consensus_implementation 为 null。Python 统计账本成功不能替代这些共识与生产资格。

[Trajectory 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-memory/src/h7_trajectory_store.rs)；[CircuitV2 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-automation/src/circuit_v2.rs)；[Chain readiness](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/RELEASE_READINESS.md)。

## 三、怎样把其他 agent 的使用过程变成真正的学习

### 1. 先明确记录的是什么

可用记录包括用户实际提供的上下文、外部 agent 的可见回答、工具名和参数、工具返回值、可重放的环境状态、用户最终采纳或纠正、任务成败及资源用量。不能把未提供的教师隐藏状态、隐藏推理、动作概率或反事实奖励补成存在。

一个有效的学习 episode 至少应绑定：

- 任务、用户或组织作用域与原始数据 owner。
- 教师、模型版本、工具版本、环境快照与时间。
- 有序状态—动作—结果关系；每项 action 的语义与实际 payload。
- Tokenizer/encoder、特征坐标、数值格式、输出动作顺序和规则。
- 允许的用途、授权有效期、撤销与删除传播。
- 成功判定、结果观察的缺失情况和成本范围。
- 从父模型到候选模型的完整 lineage。

教师被调用时，只做 shadow 学习不会改变用户正在执行的动作。学生开始独立行动后会访问新状态，训练数据也必须覆盖这些状态：在允许时请求教师标注、进行受控探索，或者使用具有充分动作覆盖的离线数据。不能把“教师从来不选某动作”当作该动作价值已知。

DAgger 正是处理学生诱导状态分布与教师轨迹分布不一致的经典方向；其保证依赖明确的学习与标注条件，不是任意被动日志的万能转化器。[AISTATS 2011 正式论文](https://proceedings.mlr.press/v15/ross11a.html)

### 2. 一个不可识别性的精确反例

设教师在所有记录里都只选择 a0，观察到的奖励为 0。有两个环境在全部历史日志上完全相同：

- 环境 A：未尝试动作 a1 的奖励为 +1。
- 环境 B：a1 的奖励为 −1。

若学生在新状态选择 a1 的概率为 p，则两个环境中的 regret 分别为 1−p 与 p；至少一个不小于 1/2。重复再多同类教师记录，也不能区分这两个环境。

这个反例只否定无条件的被动日志全能力恢复。它并不否定 imitation、蒸馏、偏好学习和带覆盖条件的 offline RL；它说明新增独立信息必须来自哪里。

### 3. 建议的学习分层

短周期优先训练便宜、可回滚的读出、路由、检索键、偏好与小型 adapter。中周期在同语义任务上进行多 Cell 组合、表示对齐和共享程度选择。长周期再以独立多任务证据决定是否更新共同 backbone 或将电路能力蒸馏到统一模型。

原始用户轨迹默认留在获授权的本地或组织域。共享的对象可以是经过许可的样本、统计量、模型更新或能力包；选哪一种取决于具体隐私与优化假设。只做列分片或对更新取哈希不构成隐私保证。

### 4. 接入其他 agent 的工程路线已有先例

Microsoft 的 Agent Lightning v1.0 已采用模型 API proxy 连接现有 agent harness 与训练端；其轨迹聚合器只在精确 token-prefix 连续时合并调用，工具返回的额外 token 保留为上下文但不计入策略损失。ART 也将多轮轨迹收集、外部结果评分和训练后端分开。这些是“接入既有 agent 并收集训练材料”可行的工程参照；它们不自动提供 Hepta 所需的去中心化贡献归因或通用多教师模型融合。[Agent Lightning 官方说明](https://www.microsoft.com/en-us/research/blog/agent-lightning-v1-0-a-3500-line-lightweight-agentic-rl-framework-for-training-agents-with-real-harnesses/)；[轨迹聚合配置](https://microsoft.github.io/agent-lightning/1.0.0/4-trainer-configuration/)；[ART 官方说明](https://art.openpipe.ai/getting-started/faq/)

Hepta 的第一阶段可以让模型/工具适配器只观察已经授权的真实交互，异步形成训练 episode。并发调用依赖 request、parent、tool-call 与 completion 的真实关联，不能单靠机器时钟排序。缺失的工具结果、截断流或未决请求必须保留 unknown 状态。

若要保持用户当前 agent 的行为，适配器还必须核验实际请求和响应是否被改变。训练代理的默认 model、temperature、流式行为不一定等同原服务；例如 Agent Lightning 配置允许训练代理覆盖 temperature。不能把“无需重写 harness”解释为“所有模型请求语义自动不变”。[官方 API Gateway 配置](https://microsoft.github.io/agent-lightning/latest/5-api-gateway-configuration/)

| 采到的信息 | 第一阶段可支持的学习 | 仍然缺少的条件 |
|---|---|---|
| 可见输入、教师输出、工具结果 | 行为克隆、输出蒸馏、读出与路由学习 | 未观察动作的结果、学生新状态上的覆盖 |
| 用户采纳、纠正或明确成败 | 偏好或结果学习，任务相关评分 | 稳定的评价目标、噪声及选择偏差处理 |
| 实际行为模型的 token 概率 | 在适当假设下进行离策略校正 | 支持集、权重方差、正确模型与 tokenizer 身份 |
| 自有学生的受控 rollout 与可验证奖励 | 在线 RL 或受约束策略优化 | 真实环境许可、成本和保留检验 |

没有实际行为概率时，不应把学生事后重算的概率填成教师 propensity。只看到教师回答也不授予教师的隐藏表示；跨教师信息可先经共同任务语义、结果标签与学生表示整合，再用跨教师、跨任务族的独立留出证明组合收益。

## 四、用户增多为什么可能有用，为什么不保证有用

### 1. 新 Cell 的严格增益条件

在线性平方风险近似中，设旧功能空间为 S，现有预测残差为 r=Y−P_SY。新 Cell 的输出 z 去掉旧空间可解释的部分后是 z⊥。允许为它选择最优系数时，理想风险下降为：

\[
\Delta R=
\frac{\left(\mathbb{E}[r z_\perp]\right)^2}
{\mathbb{E}[z_\perp^2]}.
\]

分母为零时没有新方向；分子为零时新方向不解释当前任务残差。用户增长真正有价值的条件，是带来有效独立覆盖、可组合的新方向或更可靠的统计估计，并且收益超过路由、编码、训练、通信、验证和维护费用。

这一式子是冻结表示下的局部分析；它不涵盖全部非线性学习。XOR 就说明，两项单独无边际线性收益的组件，可能在组合后产生有效功能。所以结构生长不能只用逐 Cell 的一步贪心门，也要允许有预算的组合模板提案与整体消融。

### 2. 本轮发现并实现的归因控制

普通参数 ridge 存在一个容易误判的效应。一个 Cell 输出 x，目标 y=x，E[x²]=1。复制 m 次后：

\[
\min_w \left(1-\sum_iw_i\right)^2+\lambda\sum_i w_i^2.
\]

给定总系数 a 时，最小惩罚变成 λa²/m。最优风险为：

\[
R_m=\frac{\lambda^2}{(m+\lambda)^2}.
\]

λ=1 时，把完全相同的 Cell 从一个复制为十个，MSE 可由 1/4 降为 1/121。没有增加独立信息，却可能得到漂亮的分数提升。

这并不意味着下降是假的，也不意味着当前链已经在为复制付钱。它意味着不能把由正则参数化带来的改进归因于新增神经功能。一个原 Cell 配上等效正则就能复现。

对于一般重表示 C=BT，T 满行秩时，候选的 λI 参数惩罚等价于旧独立功能基上的：

\[
\lambda\,\beta^\top(TT^\top)^{-1}\beta.
\]

因此只将 λ 除以 Cell 数量，对缩放和非等方混合仍不够。

本轮增加了精确 Fraction 商空间拟合、矩阵正则匹配的强基线、父/候选联合零空间检查和有限参考别名见证。13 个解析场景、16 项测试通过：

| 情形 | 原参数 ridge 的表面收益 | 对齐后的结论 |
|---|---:|---|
| 完全重复两次 | 5/36 | 匹配旧功能基线后为 0 |
| 非等方五坐标重表示，功能秩仍为 2 | 39/128 | 矩阵惩罚匹配后为 0 |
| 加独立噪声方向 | 0 | 增加秩不代表增加效用 |
| 训练伪相关、评估独立 | −11/36 | 训练误差改善不保证泛化 |
| 加 XOR 组合方向 | 3/4 | 保留声明面板上的真实组合收益 |
| 内部或跨父/候选参考别名 | 不给收益归因 | 返回明确零空间反例 |
| XOR 收益被成本 3/4 抵消 | 净收益 0 | 不报正净收益 |

这是研究资格原型，尚未接入生产采用或支付；有限面板不证明全输入空间等价，精确有理运算不证明实际浮点稳定。此处为隔离“表示新增”的原因，固定了相同训练目标；NO_FUNCTIONAL_EXTENSION 不否定同一表示上通过新数据、更好读出或更合适正则产生的实际价值。评估特征若被用于选择模型或基线，必须转入开发流程并另设留出集。

[原型、冻结协议、结果及推导](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/68a7200dadb2f6edc1b8101e1479a46a31a4e298/qualification/decentralized_online_training_20261209/function_space_attribution)

### 3. 什么才算形成新的 foundation model

系统需要逐步证明：能够共享可学习表示；在原教师不在线时独立完成任务；在跨用户、任务族和时间留出中组合已有能力；长期更新后保留旧能力；增益不是来自更多教师调用、泄漏、重复样本或弱基线。

把多个模型 API 放在路由器后面，可以是有用产品；把已经训练出的能力组合并压缩为可独立推理的共享参数或电路，才推进了这里讨论的新基础模型目标。组织结构应由能力互补、任务需求、成本和稳定性决定，不预设七种角色必须各占一个独立 owner 或机器。

## 五、Cell 之间怎样建立高效 Neural Circuit

建议把电路视为带版本和语义约束的稀疏可执行模型，训练对象包括节点参数、边上的变换、路由、状态与结构，而不是把进程数量直接等同神经元数量。

~~~mermaid
flowchart TD
    A["获准的用户轨迹与任务结果"] --> B["本地或组织内 Cell 学习"]
    B --> C["共享表示、路由与组合候选"]
    C --> D["冻结候选及完整数值与语义合同"]
    D --> E["独立任务上的成对净效用评价"]
    E --> F{"收益、保留与成本门"}
    F -->|通过| G["采用新电路并保留回滚点"]
    F -->|未通过| H["保留失败证据并修正提案"]
    G --> I["一次性贡献记录与结算前置证据"]
    G --> B
    H --> C
~~~

### 1. 端口需要绑定坐标与语义

一个向量的维数与 dtype 一样，不代表它在两个 Cell 中有相同含义。合同还应绑定 encoder/tokenizer 版本、归一化、位置规则、量化尺度、特征坐标、输出动作顺序、路由选择规则、最终动作选择规则、状态 epoch 与 lineage。

本轮原生语义端口确实存在漏洞：同一冻结 profile 可以配 ABCD 或 DCBA 两个 Python action 顺序；同一首坐标最大值会被解释成不同动作。旧实验实际使用 ABCD，不能倒推其历史结果全部失效。

修复把 ordered actions 和两层选择规则写进 native 已哈希的 output_schema，并要求 consumer 在派发前核对。生成器、greedy fixture 和 Rust loader 已统一检查规则。新的结构化合同拒绝自相矛盾的动作、路由和不确定性规则；新的 Python semantic port 拒绝旧模糊合同。

真实 Linux 构建及 qualify_native、qualify_identity、qualify_port 三组资格已通过；全原件 394 个成员已回收，393 个被索引成员的长度和 SHA256 全部匹配。修复交付为 [Draft PR #8286](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8286)，远端 commit 34b75b02f2846d37e6dc871722a379c20afd660a 的完整 tree 与实际资格源码 c45 相同：3abff7ecbbd9453bbfc47be003e214dbca869a7b。8 个变更文件均逐 blob 验证。

这关闭的是研究资格路径中的动作合同缺口：真实 AB→BA 变更在相同 head、输入和 logits 下改变 policy/decision digest 及语义动作；tie 和 uncertainty 按两层规则弃权。没有新训练、没有新增独立语义样本。direct native loader 为兼容仍接受任意非 JSON opaque schema 名字，不能认证其历史来源。第一次构建遗漏同 base 的编译期 MODULES.json 而失败，耗时约 1010 秒；补齐后利用既有编译缓存成功，失败成本和原日志均保留。

### 2. WAN 应传粗粒度更新与子图边界

每 token、每个微小 Cell 都跨 WAN 通信，会把延迟与流量放大。一个纯量级示例：4096 维 FP16 特征、每秒 20 token、每 token 4 条跨主机边，每用户仅激活数据就约 0.625 MiB/s；一万用户约 6.1 GiB/s，还没有计算协议和副本。若四次依赖调用每次 RTT 40 ms，仅串行往返就是 160 ms/token。

这不是本项目实测，是用于判断设计量级的计算。应将紧密相互作用的 Cell 放在同一主机、设备或低延迟子图内；跨域传能力包、低频统计量、压缩更新或阶段边界表示。执行层使用批处理、版本固定的缓存、背压、截止时间与明确的弃权路径。

Streaming DiLoCo 和后续 MaxText 工程是慢链路分层同步的参考，但仍进行本地梯度训练，不支持“去中心化就不需要 BP”的结论。[COLM 2025](https://proceedings.colm.cc/paper_files/paper/2025/hash/ee208bfc04b1bf6125a6a34baa1cae9dc4e-Abstract-Conference.html)；[NeurIPS 2025](https://proceedings.neurips.cc/paper_files/paper/2025/hash/99acb4c087266e80b547aed79247266b-Abstract-Conference.html)；[MaxText 官方工程说明，2026-11-19](https://developers.googleblog.com/en/distributed-llm-training-across-metros-streaming-diloco-in-maxtext/)。

### 3. 循环电路要有稳定性条件

若局部误差传播满足 δh≤LAδh+ε，一个充分的小增益条件是谱半径 ρ(LA)<1。此时扰动受 (I−LA)⁻¹ε 控制；接近临界点会放大很小的局部编辑误差。

实际系统还需要处理状态版本、递归深度、异步延迟和权限撤销。让每个 Cell 在自己的局部数据上改善，并不自动保证整个带反馈图稳定或净收益为正。采用应针对冻结的联合 successor，并在真实图上做成组消融；不能简单相加多个候选分别对旧 parent 的收益。

本轮进一步补出了切换、延迟和异步更新共同存在时的明确充分条件。对每一种允许模式 s，需要同一个正向量 v 和 q<1，使非负误差增益矩阵满足 G_s v≤qv；每个分量须在任意 B 步内至少更新一次，延迟至多 D。若逐分量误差输入不超过 εv，则每 B+D 步的窗口误差上界收缩一次，并趋向 E*=ε/(1−q)：M_k≤E*+q^k max(E_0−E*,0)。这要求对整个映射包括路由决策建立增益界。两个各自平方为零的矩阵切换后，乘积仍可有特征值4；常值专家各自零增益，也不能保证硬切换路由连续。

精确 Fraction 参考实现的8项控制和独立补审通过，包括修复整数范数误转浮点造成大整数丢位的实际边界。原版本与反例保留。当前主线同一 Circuit run 的执行仍为单后继顺序推进，本推导没有声称发现主线数值发散 bug，也没有证明实际 Cell 的全局增益或调度公平性。详见 circuit_stability/DERIVATION_AND_NATIVE_BOUNDARY.zh-CN.md 与 circuit_audit/circuit_stability_independent_review/REVIEW.zh-CN.md。[异步迭代的原始综述](https://web.mit.edu/people/jnt/Papers/J030-91-parallel-survey-automatica.pdf)

本轮还对跨 Cell 的线性坐标迁移给出了维度一致的公式与误差界：若行特征约定为 X_B≈X_A T_in、Y_B≈Y_A T_out，则 output×input 权重的迁移是 Δ_B=T_outᵀ Δ_A T_in。在适当正交行条件下可保留模块更新范数与校准签名；宽到窄则可能完整丢失某个任务方向。独立审查确认了六个精确 Fraction 见证，并补清了零空间反例依赖校准秩不足的条件。TFTV 在重复奇异值子空间上还可能因合法 SVD 基不同而得到不同 delta，说明部署合同需要绑定分解或最终权重字节。完整推导见 transport_contracts/TRANSPORT_CONTRACT.zh-CN.md；这些是算术边界证据，没有新增模型 benchmark。

## 六、HIA 是否有用

有用，主要价值在精确表达、验证和执行合同。

本轮新的只读 HIA 查询实际成功，不能将旧持久 job 在 11 月 30 日的 missing-python/exit127 当作今天全部工具不可用。当前读取的 direct-linux-x86_64 profile 支持语言 v1–v8；v8 是 parameter-bound returned loans。列出的 scalar 类型为整数、bool、unit，资源为 byte buffer/loan/chain；50 个 opcode 中没有已确认的原生 tensor、matmul、attention、autograd。整数程序可以实现浮点算法，因此也不能反过来说 HIA 在理论上无法做浮点。

工具报告的通用证明模式仍有明确范围：canonical Core-to-machine refinement 为 unsupported；所列独立 native refinement 模式覆盖单函数 unsigned scalar、acyclic 的有界 profile，并保留硬件与加载器假设。不能把该模式范围外推成所有 HIA 原生应用都只有标量演示，也不能由编译成功推出标签正确、训练有收益或算法更快。

本轮还把共同增益条件的一项固定整数检查写成了718字节 HIA 源程序：v=(2,1)、q=3/4、增益以1/8为单位，单行检查化为2a+b≤12或≤6。对全部u32输入，2a+b<2^34，u64加法不溢出。它已实际通过 Core 接纳，并由 HIA direct 后端生成13,712字节 Linux x86-64 ELF；完整 Core、object、ELF 已取回核哈希，未采用到运行槽。原生独立 refinement 的原任务实际失败于 Z3 Python 包与系统 libz3 的符号不匹配，尚未取得该证明或35条 native workload 的执行结果。失败进程、准确源码及配套求解器的隔离恢复记录均保留，不能把已生成 ELF 写成原生资格全部通过。

最新 Chain HIA 已有实际 buffer ownership、SHA-512、TUF presigning message 的 native owner；当前 registry 为 537 kernels、160 foundations、928 HIA 文件。model candidate stage 的 exact-commit 归档包含 280 histories、10,530 commands；本轮独立校验全部 3,823 个索引文件，长度与 SHA256 均一致。它到 model_evolution_v5::admit 的中间边界为止，最终 contribution record、empirical evidence admission、public freeze、evaluator pin、outer transaction 和 whole Node 仍开放。TUF message 构造也不等于签名验证 owner 或整个客户端完成。[固定 HIA 增量](https://github.com/TrillionniumFoundation/Trillionnium-Chain/compare/756a624131304e07d4b4e9aebe5ebf1d09762aa3...8bb9f3813ec985a4bbc64e5498fc5065e63115a9)

HIA 可以承载：

- 上述有序动作、坐标、数值、状态和版本合同。
- 数据 owner、资源所有权、effect 与预算。
- 可独立复核的局部算子、固定精度逻辑与代码优化。
- 电路重写时的结构条件、回滚与部署资格。

大规模矩阵算子可先由已验证的外部后端承载，HIA 绑定输入输出与效应；没有必要先把完整训练框架都重写为 HIA。若增加原生 tensor 类型和算子，则还需建立 shape、布局、误差、alias、内存与 kernel 对应的独立语义及证明，不能由现有标量证明自动继承。

## 七、权重编辑能否代替 BP

### 1. 类神经算子结构确实提供了局部机会

如果 Cell 可写成 f(x)=Wφθ(x)，冻结 φθ 后，对 W 的平方损失更新可以通过正规方程、递归最小二乘、QR 或受约束最小范数问题完成。跨 owner 可以聚合充分统计量，或在明确的分片条件下求共同坐标。

例如希望在新 keys K 上写入残差 R，同时保护旧 keys G，可求满足 ΔWK=R、ΔWG=0 的受约束更新；若新需求与保护空间冲突，问题就不可行。数值近似、病态矩阵和长期编辑后的容量消耗必须单独检查。

本轮进一步对现有 HCSN 的真实旧训练特征给出了精确秩证据：176×144 全矩阵秩为 144，48 个 guard 加 64 个 calibration 的 112×144 矩阵秩为 112。证据来自有限域非零子式，独立 reviewer 又用任意精度整数复算，避免将 SVD 阈值当精确秩。在冻结实数读出、要求这 112 行所有输出严格不变的更强条件下，每个输出剩 32 个方向。标准化后，目标在保护零空间上的奇异值约为 0.00470 至 0.0000346，提示需要实测参数和误差的敏感性。

这不是“只能再学 32 个样本”，也不替代实际的 KL 与 guard 容差门；FP32 原生运行和改变表示的模型还要另审。推导、完整子式证据与数值诊断见 PROTECTED_EDIT_GEOMETRY.zh-CN.md。

原 ROCm 的 176 条数值资格完成后，本轮实际执行了预先冻结的 80 条新案例：32 条改写、16 条近邻问题及 32 条中性文本，四种方法不变且没有新优化或导数调用。原唯一任务 `1a25aa35996-e37d-22b90` 正常结束，科学阶段 27.096383 秒，831 次 parent 前向、17,465 输入 tokens、75,720 次 native model 调用。执行和输入完整性通过，不能替代科学门。

原始报告显示：四臂在原8题及24条训练改写上均32/32，但32条新改写的完整答案加EOS依次仅1、2、2、0条（pure_KL、minnorm_numeric、95/5混合、margin_preservation），预定门槛是24条。中性文本mean KL分别14.25525、11.72829、11.12707、6.48650，远超0.001；32个近邻及续写位置上的新答案误侵入分别6、5、5、1次，门槛为0。四臂的新泛化与保留门均失败，minnorm原有校准失败也没有删除。

这把“冻结特征上的局部数值写入”和“对新自然语言表达泛化并保留”明确区分开。独立读者已复核480条QA记录和1,485个前缀追踪位置；新改写首token正确数也只有5、7、7、0，不能将失败全部解释为EOS问题。近邻的第二位置沿原parent续写固定，保留失败也不能全部归因于候选自回归偏移。完整原始报告的wholeSHA已核；24卷共124,762,450字节的科学归档仍在回收，完整新面板原logit数值复算另列开放。后续若用这些失败做开发，它们就是已观察的诊断数据，不得把同80条再次包装成新的确认收益。

已另取回96个原缓存上下文的hidden与四臂原native shifts，逐数组、逐行、上下文键和来源清单核验通过。它们对应32个新改写、32个近邻/续写位置与32个中性位置，并非新增96个独立样本。只读诊断没有重跑parent、native或优化：四臂在原48个guard上的shift跨度最大不超过7.46×10⁻¹⁴，而新中性位置的跨度中位数分别为53.17、43.26、41.81、23.48。有限保护点上的抵消没有延伸成新的上下文保留保证。

原编码还将投影后的hidden经sigmoid、缩放和取整写成48个uint8坐标；重算全部176个原坐标与原件逐字节相同。96个新位置均没有与原176位置发生完整编码碰撞。距离和系数范数只作为诊断，不能据此认定唯一失败原因、全局Lipschitz上界或真实任务分布。完整记录见 rocm_evaluation/OBSERVED_FRESH96_DIAGNOSTICS.json。

逐上下文无BP保留门已完成推导与12项精确Fraction控制，并由root独立重跑通过。对同一父分布p及完整logit差δ，KL(p∥qη)=log∑pᵢexp(ηδᵢ)−ηEₚδ≤η²range(δ)²/8；可用分布无关的安全缩放，或完整概率质量下的确定性区间二分。预算0.001的范围充分门将任意两token的相对logodds变化限制到约0.08944；这不是精确KL的必要条件，稀有token可在小KL下允许更大变化。另有严格tie规则下的argmax门；若原首token错误，强制保留它就不可能修正该首token。代码未产生或评价新候选，真实FP32误差、父logits可得性和保留后的任务净收益仍需验证。详见 research_theory/logit_trust_gate/DERIVATION_AND_SCOPE.zh-CN.md。

Fed3R 已正式展示冻结预训练特征上的闭式联邦读出。因此这个方向有可靠先例，但不能称为本项目新发明，也不能将只训练读出等同从零训练表征。[ICML 2024](https://proceedings.mlr.press/v235/fani-24a.html)

本轮进一步实现了精确有理数的多节点读出参考合同 v2，12 项控制通过。对按样本取均值的平方损失，节点合并 N、XᵀX、XᵀY、YᵀY，统一求解 W=(XᵀX+NλI)⁻¹XᵀY；重传不增加 N，声明样本重叠或编码器/坐标/目标版本变化则拒绝。全部分批及到达顺序得到与集中解相同的权重。两个反例也保留：按批次数重复加正则会使目标随分批改变，本地最优权重的平均通常不是全局最优权重。

独立审查发现，联合二阶矩阵半正定还不够，其秩不能大于声明的样本行数；另一个边界是合法输入求解后的权重分母可能超过原输入界。v2已补秩检查并区分输入与派生数值界，保留旧版反例；秩与半正定依然不证明有理数数据可实现性或数据真实性。

最终独立复核已实际重放两个原反例并重跑12项控制：秩大于声明行数的输入被拒绝；x=λ=10⁻¹⁸、y=1的合法最优权重10¹⁸/(10¹⁸+1)可得到精确零残差证书。此处参考代数与边界修复已通过，原生事务和真实数据认证仍是不同工作。

若 A=XᵀX/N+λI、B=XᵀY/N、R=AŴ−B，则经验目标差满足 J(Ŵ)−J(W*)=tr(RᵀA⁻¹R)≤‖R‖²_F/λ。参考证书以残差给保守上界，无需再次求最优解；独立控制用精确解核对恒等式。它还明确展示了改名复制不能由本地 sample id 去重发现、单样本统计量可能直接暴露特征。详见 sufficient_statistics/DERIVATION_AND_INTEGRATION.zh-CN.md。当前是 0 模型调用的代数与接口资格，不是 native 训练、真实数据认证或速度实验。

主线另有原生 Q24 temporal/real-time credit 比较器，已把 action、feedback、可用时间、模型和 owner 声明分开，并限制冻结前缀使用。这是局部时间信用计算的真实实现；源码也明确它不认证反馈 owner、不读取或更新权重、不采用模型。eligibility 的数值来源仍需定义：任意一个局部向量乘奖励，并不自动成为全网目标的梯度或一致的学习规则。外部教师不可见的动作概率或参数导数，不能由该算术接口补出来。[主线 real-time credit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs)；[temporal credit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/plasticity/temporal_credit.rs)。

### 2. 最新论文扩大了局部可替代范围

| 方法或证据 | 能支持的结论 | 不能推出的结论 |
|---|---|---|
| AlphaEdit，ICLR 2025 | 以保护空间约束局部参数写入 | 官方 compute_z.py 仍有 Adam 与 loss.backward，不能说整条编辑流程无 BP |
| MobiEdit，ICLR 2026 | 前向零阶估计适用于特定量化、设备与局部知识编辑 | 不能把手机 3B 编辑的时间比迁移到 Hepta 或全部预训练 |
| LocFT-BF，ICLR 2026 | 合理 epoch、minibatch 和局部层选择的 FT 是必要强对照 | 不能用刻意较弱的 BP 基线证明编辑普遍占优 |
| 参数编辑重审，ICML 2026 | 所测编辑方法需检查一般能力损害与 retrieval 对照 | 不能只报编辑目标成功率而忽略保留 |
| WeightCode，2026-11-26 v2 预印本 | LLM 生成可重用的参数更新程序，在原网络结构内安装特定新能力；主协议不允许 BP 或有限差分目标搜索 | 程序合成和选择本身有成本；不证明任意未知能力或完整预训练均可替代 |
| iWSP，2026-11 预印本 | 程序化特征与权重可用于特定神经科学预测，并保留一定可解释结构 | 使用固定 ridge 读出和程序搜索，不能称为没有学习器或没有搜索成本 |
| Program-as-Weights，2026-07 预印本 | 已训练的编译器可以快速输出任务 LoRA | 编译器和映射器的训练仍经冻结解释器反向传播，不能称整条技术路线无 BP |

MobiEdit 报告特定 3B 手机实验的编辑延迟改善；其全文也指出朴素零阶估计可能需要约 20 倍更多迭代，足以抵消优势。具体收益来自量化、NPU、缓存与提前停止等组合。因此这里必须测完整代价，而不能从“没有 backward”直接得出更快。

[AlphaEdit 官方代码](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)；[MobiEdit ICLR 2026 全文](https://proceedings.iclr.cc/paper_files/paper/2026/file/2b35d186908df6fa14a51ba1cae9dc4e-Paper-Conference.pdf)；[LocFT-BF ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html)；[ICML 2026 重审](https://proceedings.mlr.press/v306/ren26p.html)；[WeightCode 全文](https://arxiv.org/html/2611.25476v2)；[iWSP 全文](https://arxiv.org/html/2611.18114v1)；[Program-as-Weights](https://arxiv.org/abs/2607.02512)。

本轮已经在真实 Linux CPU 上完成 WeightCode 官方 SCAN 的单次原版复现：固定官方代码 297c24db4b63c09a78d3552ac5f90865eaf95c9a、HF 数据版本和全部 19 个输入资产，使用 NumPy 2.3.5、4 线程及原 sandbox。更新后的模型内容哈希为 6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0，与作者发布的 child 完全一致；803,975 个参数中实际改变 257 个。新组合命令由 0/2,568 变成 2,563/2,568，旧命令保持 996/1,000，没有新增损坏。这些现在是本轮执行结果，而不只是论文引述。

更新程序的真实 update_s 为 128.0504 秒，包含子进程启动的程序运行约 128.288 秒，完整 CLI 包括验证约 179.368 秒。整个 cgroup 的 CPU 增量为 489.443779 CPU 秒；child rusage 只读到 148.981902 秒，未覆盖本次全部执行组，因此两者分别保留，既不相加，也不将较小值称为完整 CPU 成本。原版的 record-only 包装器在异常保存路径有字段名错误，本次成功路径未触发；该限制随原件保留。完整记录见 circuit_audit/weightcode_preparation/official。

这是在原网络内安装新能力的具体正证据。任务本身提供了语法规则；论文也报告同信息的语法生成微调在此条件下达到 99.6% 新任务正确率。因此应分别回答“将规则写入原神经网络”和“用任意程序解决任务”两个问题，普通语法解释器属于后者的强对照。本轮没有把该结果称为从未知规则日志中恢复任意教师能力。

还须区分得到程序与重用程序：本轮重放没有再次调用 LLM，原程序合成却需要历史 LLM 搜索。原 session 配置的 7,200 秒与 150 个 Python cell 是预算，不是已测实际成本；此次获得的最小复现资产没有完整历史 token/美元用量。[官方复现代码](https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a)；[论文的同信息 SCAN 对照](https://arxiv.org/html/2611.25476v2#S3.T2)。

删去未进入最终更新的诊断前向计算后，候选已经实际产生同一个完整 child，257 项参数变更与原版完全一致。首次候选 update_s 为151.1566131秒，比原版128.0504143秒慢23.1062秒；这项反结果完整保留。后续事前固定的八次ABBAABBA交错计时已全部成功，四组固定配对独立以Decimal80重算的原版/候选几何比分别为：driver update 1.2168744431、同范围外部wall 1.2148951012、cgroup CPU 1.1865631675。候选在这四对中的几何update时间少17.8223%，同范围CPU少15.7230%。四对均同方向，但它们只是同一已知任务的重复计时，主机并非已证独占，不是四个独立任务或BP比较。

八份raw delta已全部回收并逐字节相同；独立审阅用原父模型和三项原add_dense运算重建同一个已知child一次，70张量C-order摘要与八轮记录全部相符。官方完整原版包也已核验646成员/645索引文件，558源文件逐Git blob与固定tree核合，12HF和7SCAN输入逐字节核合。原件与独立复核见 research_theory/weightcode_followup_review。

进一步完成了公开有限语法的全量枚举：20,910条命令，父模型正确13,194条，child正确20,889条。13,203条无jump旧域的633,744个输出位置全部不变；7,706条新jump组合修复7,695条，还剩11条错误，另保留原有10条旧错误。41个原预测块、全部48个OUT位置、独立重建的语法与原tasks.txt标签已复核，0新增forward。错误集中在primitive身份和顺序，不能全部解释为继承旧错误，更不能称为全语法完全正确。这个公开枚举没有增加独立盲测样本量。

同信息BP对照已完成v2源码审查和root独立23项零数值控制，三种固定recipe、八候选网格、数据和选择规则未变。完整成功的方法可在全部方法真实停止后评估；失败方法保留成本，不能用半组checkpoint选择，也不能算编辑获胜。实际BP仍未启动：原Torch准备1779.51秒因下载期限失败，首次恢复487.84秒遇HTTP提前EOF；原两个失败及两份固定partial均保存。第二次恢复已用独立新目录实际取完最后12,185,696字节，完整209,530,490字节及原SHA通过，11份依赖wheel也已逐SHA取得；但该恢复任务在825.994秒实际exit1。原因已定位为安装命令的实现缺陷：--find-links目录同时含索引HTML，pip沿HTML再次下载Torch并超时，原先“离线安装”声明因此不成立。该失败原日志保留，下一版只用固定本地file URI及hash、关闭依赖解析并隔离网络，准确导入资格通过后才执行meta。当前未开始BP数值训练，环境费用与科学训练费用分别保留。

### 3. 跨 Cell 的任务方向迁移已有可用候选

TFTV 使用对比激活的均值差、模块权重的 SVD 和输入均值构造 rank-one 编辑，确实不需要在该步骤反向传播。论文明确限定：只有使用相同输入均值时，任务方向到权重增量的映射才严格线性；不同 trait 各自估计均值时是近似组合。权重增量的线性也不证明非线性整网的任务收益线性，必须验证联合编辑与旧能力保留。[TFTV v3](https://arxiv.org/html/2609.09054v3)。

Theseus 用校准输入的层内激活对齐已有任务更新，可以跨不同宽度迁移，无需目标端重新做梯度训练。这意味着不能简单断言“不同架构的能力无法迁移”。但它需要可读取的源、目标模型及已有源任务更新；跨深度的层对应仍含启发式，宽到窄会舍弃未对齐方向。它没有解决仅有封闭 API 轨迹时如何取得内部更新，也不证明任意教师合并后保留全部优势。[ICML 2026 正式版本](https://proceedings.mlr.press/v306/rinaldi26a.html)；[方法与源码审查](https://github.com/apanariello4/merge-and-rebase/tree/1160d9f89edd58e19455f53bd621aa152d0486f7)。

BiCo 同时对齐输入激活和输出侧梯度，校准时仍需 forward–backward。它没有目标端优化器迭代，不能因此称为完全无 BP；论文也明确其证据主要限于相关 backbone，任意 tokenizer、模态和结构之间的传输尚待更一般机制。[BiCo 原文](https://arxiv.org/html/2605.28444v1)。

对 Hepta 的具体选择是：开放权重的兼容 Cell 可以提议有校准证据的低秩坐标变换或任务更新；只有可见轨迹的教师先经共同任务、输出和学生表示蒸馏。每个变换都绑定源/目标 encoder、层、坐标、校准范围和保留结果。一次 source 局部成功不能免除组合后联合 successor 的真实评价。

### 4. 应比较的时间与收益

完整更新成本至少包括：收集或生成目标、提取 features/keys、构造保留统计量、求解或迭代、数值部署、独立验证、失败搜索、通信与回滚。要在相同数据、任务信息、编辑成功率、保留条件和硬件上，比较合理 FT、局部 adapter、闭式读出、编辑、检索或直接不更新。

冻结线性读出优先使用直接或增量求解是合理工程选择。需要改变 φθ、学习跨教师共享表示、处理非线性长期信用时，仍应保留 BP 或其他明确优化方法。混合训练比预先宣称全面取消 BP 更符合现有证据。

本项目最新 F3D 十命令序列的原 wall 为 445.732 秒。两个不同计时字段所记录的数值区间合计 0.279 秒；即便仅将这两个区间降为零、其余保持相同，加速上界也只有 1.000627 倍。第一段还有另一 numerical_progress 计时字段，故不能把所选区间合计称为完整 BP 时间。该具体序列的 runtime preparation 很重，第二次训练的准备约 60.91 秒；首先优化常驻运行、复用已固定的模型和原生库，可能比换一个很快的读出更新更重要。该判断需要在同一工作量与完整成本下验证。

## 八、已有实验究竟证明了什么

### 1. 已有三主机 HCSN 数值训练

此前 v9 在 ai395、desktop、pocket4 三个真实 owner 上执行 82 轮、6 阶段固定问题，使用原生 HCSN，完整回收并核验 1,836 个文件。64 个已知目标的部署 log-odds 门 ≥2 通过；112 个预声明保留位置的实际累计变化约束通过。它还明确保留理想阈值 2.05 在三行上的失败，及 v7 校准 KL、v8 目标侵蚀的负结果。

这些是重要的实际分布式数值证据。它们没有新父模型 forward 或新语义 holdout，不能当成未见任务泛化、全模型反演或开放网络安全的证明。完整数据体通信、主机回执、原生库身份和严格概率界均保存在先前原件中，本轮没有冒充重新训练。

### 2. 最新研究的强普通对照

| 实验 | 主要观察 | 对方向的约束 |
|---|---|---|
| Semantic router | 训练选择 7/8；router_select 4/8，pooled 与 BP 同为 4/8 | 96 次 native 执行不是 96 个新语义任务；还无确认留出增益 |
| 三 owner 软件任务 | 可见 API 的 G2 18/36，ordinary 36/36；目标改变的 18 例 G2 为 0/18 | 递归更新不能只验证原目标 |
| 不透明 API 回执 | typed receipts 与同信息 ordinary 均 180/180；binary 63/180，evolved 36/180 | 完整语义与作用域有价值；未显示递归策略超过普通重建 |
| 六真实视图分组 | 203 个硬共享划分中确有拟合与选择；三个样本档普通部分共享更好 | 有共享学习，不等于所提组织形式优于强普通模型 |
| Self-editor G3 | 固定工作价下 J≈0.451917，祖先≈0.447291，直接求解≈0.404040 | 确有后代提出修改，净收益仍未成立 |
| Controlled dispatch | 同一发布源六项资格 6/6，science_n=0 | 证明六项执行控制行为，不证明学习收益 |

三 owner opaque 的统计单位是 world，不能把同一 world 的五个动作当成五个独立样本。Self-editor 的 4,608 条物理轨迹也不是 4,608 个独立任务分布样本。

最新总报告还明确指出 PERC/MEM 的源码分类、HCSN 的 Git 跨 crate 预测和 SQL 的数值/revision 任务之间缺少已验证的共同语义映射。因此“七角色都存在”与“七角色已在同一任务中组合产生净收益”仍是两种状态。

[三 owner 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3b62c49a46dde34834254c88ebb31b20a4383f83/qualification-results/continuation-20261209-v9/system/three-owner-replication)；[六视图原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/500d6a8ed5a1901e4e4d64a653db7312a12597fc/qualification/cell_real_multiview_groups_20261209)；[Self-editor 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/621d21a24e48fb808c2a559bc6aa01c4d301bd7e/qualification/cell_rsi_evidence_20261209/self_applying_editor)；[controlled dispatch](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3800b69c2a370761d305ebcacff9846ae24ef136/qualification/registered_controlled_neuron_20261209)。

## 九、Proof-of-Useful-Work 需要分开的四层

| 层次 | 必须证明的事实 | 当前常见混淆 |
|---|---|---|
| 执行 | 指定程序、输入和模型确实产生所给输出 | 签名或哈希相等被当成计算正确 |
| 有用 | 新系统在独立目标任务上改善保守净效用 | 训练拟合、参数量、操作次数被当成效用 |
| 贡献归因 | 增益属于本候选及其边际组合，完整成本已计入 | 对共同 parent 的多个收益直接相加、复制 Cell 改正则 |
| 唯一结算与共识 | 同一贡献、风险和挑战没有被重复花费，开放网络攻击模型成立 | 本地 SQLite once fence 被当成全局抗回滚和 Sybil 安全 |

评价可使用绑定 parent 与联合 successor 的成对 task cluster，得到保守损失差和成本区间。在任意停止统计前提满足时，链记录候选、面板与程序身份、统计资本、风险消耗及采用回执，而不把原始用户轨迹或每 token 激活放进共识热路径。

评价用途的授权应来自实际 source owner。ParentUse 或 action-fit ModelUpdate 不是自动的 Evaluation 授权。匿名 key、cluster ID 和 panel ID 的不同，也不证明独立用户或独立样本。

证明矩阵运算正确的证书或零知识证明不证明标签真实、任务价值真实或成本完整。若有用训练还要承担开放网络选链安全，就必须另外给出制造候选、抢跑、缓存、挑战选择、验证代价、重放和资源垄断的分析。可以先将训练收益分配与成熟的最终性机制分层；是否用训练直接决定选链权，是另外一道需要证据的系统设计题。

## 十、本轮已交付的 Chain 统计修复

原固定比例 λ=1/2 的检验保持误报保证，却不对所有小幅正均值一致。令 X∈{−1,+1}、P(X=1)=0.55，则 E[X]=0.1，但

\[
\mathbb E[\log(1+\tfrac12 X)]
=0.55\log(1.5)+0.45\log(0.5)<0.
\]

资本会趋向零。新实现使用七个固定 dyadic 比例和一个仅依赖过去完成 cluster 的可预测比例，八个账户固定等权相加，不取事后最大值、不重启资本、不额外复制 α。

在原条件零均值前提下仍是非负超鞅；在无行政截断、保守得分 i.i.d. 且均值 μ>0 时，自适应比例趋于 μ/2，平均 log 增长至少 μ²/4。4096 上限仍可能使小效应结论为 inconclusive。

### 精确功效与实际事务验证

候选 α=1/40，最少 20、最多 4096 个 cluster；以下是人工两点得分模型上的精确 first-passage DP，不是真实用户效用数据：

| 保守均值 | cluster 数 | 原版检出率 | 新版检出率下界 |
|---:|---:|---:|---:|
| 0.10 | 24 | 2.4931% | 0.1594% |
| 0.10 | 512 | 8.5662% | 24.3326% |
| 0.10 | 2048 | 8.5667% | 92.6346% |
| 0.10 | 4096 | 8.5667% | 99.9554% |
| 0.05 | 4096 | 3.9541% | 59.1524% |

新列仅用七个固定账户、按真实 1/8 权重计算，因此是完整混合的下界。短窗口存在资本分散代价，已明确保留。

SQLite 实现的 11 正/9 负控制周期中，旧版 4096 步 exhausted，新版第 811 步 crossed。故障注入核验了跨表原子回滚、真实进程中途退出、冷恢复只计一次，以及 WAL 并发读取的一致快照。27 项原有/新增测试与独立审查通过；移植到最新 FIFO 祖先后，另 4 项 retained-panel 输入回归通过。

已发布 [Draft PR #1089](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1089)，commit 9d2a030509ec243c296b3ce9154a008961eecf4a，唯一 parent 为 2ef39f13。只改 3 文件，+645/−17，远端逐 blob 与本地审查版本一致。旧 7631 分支与最新链分叉，但两项旧变更已完整重放，因此没有用旧基线覆盖 signed dual head、unique maximum 和 FIFO 修复。

V1/V2 仍不能各自再花一次完整全局 α；独立风险 owner、真实采样与全局抗回滚不是这个局部补丁已经解决的内容。变更 controller source hash 后，旧 source-pinned enrollment 不能自动继承资格。没有合并、生产启用或宣称完整 Rust/native 发布门通过。

[Betting 统计方法的正式来源](https://academic.oup.com/jrsssb/article/86/1/1/7043257)。本轮新增贡献是此处具体功效缺口、策略集成、事务修复与精确验证，不是宣称发明 betting mixtures。

## 十一、本轮执行记录与剩余门

以下表会在科学任务返回后更新。开放的研究门不会因为投入时间、产生更多文件或执行更多进程就被标记通过。

| 门 | 本轮状态 | 真正的通过条件 |
|---|---|---|
| 动作顺序与路由语义身份 | 已补修、真实 Linux 三组资格通过、Draft PR #8286 交付 | 所审研究路径缺口已关闭；不扩展为生产整套资格或学习收益 |
| 小幅正效应检验 | 局部修复、独立审查、当前安全基线与 draft PR 已交付 | 现有条件性统计组件的证明及故障恢复已满足；全局真实性另列 |
| 重复 Cell 的功能归因 | 13 场景、16 测试原型已通过 | 集成到实际比较流程后，仍须新鲜任务证据与成本 |
| 原四候选 CUDA 数值资格 | Colab 原 job 已核 succeeded/exit0，但只收回 bootstrap；科学报告和原件丢失可读性 | 完整收集、哈希验证，并实际通过所有预定数值门；不能从 exit0 推断未读到的门 |
| 独立 Kaggle 尝试 | 原提交身份未知；恢复读取 kernels.get 403 | 需要合法原身份读取权限与真实回执；没有换身份规避 |
| 原 ROCm 环境的单独资格 | 176/176 实际完成；独立复核 8,853,504 个原始 logit、hidden 精确字节及 100 位 Decimal KL；两个原始 ZIP 共28,330,557 bytes、288 成员全部核验完成 | 三候选通过；minnorm_numeric 的 KL 超限仍保留，完整原件已绑定新语义包 |
| 冻结 80 新语义任务 | 原唯一job succeeded/exit0；四臂训练复现通过、泛化与保留均失败；逐案例独立复核及96原缓存数组诊断完成，完整归档与新logit复算仍在进行 | 执行门已完成，科学收益门未通过；原80已经观察，不得换名重新称为新验证集 |
| 新 80 的启动不明与重复执行 | 固定数据身份、跨 attempt 的持久一次性标记已补；26 项零模型故障/并发检查及 root 复核通过 | marker 在模型/原生调用前 O_EXCL 创建并完成文件与父目录 fsync；unknown 保留，不换目录重跑 |
| 原版 WeightCode 的可重复编辑 | 真实 CPU 单次复现成功，child 哈希、257 个参数变更及新旧任务正确数均匹配 | 已关闭该公开 SCAN 复现门；优化版等权重及同信息 BP 成本对照另列 |
| WeightCode 诊断删除优化 | 八轮原delta及child身份独立核合；四组固定交错配对update几何时间少17.82%、CPU少15.72%；旧单次更慢的反结果保留 | 此固定工作负载的成本结果已得到；一般速度优势与公平BP对照仍开放 |
| WeightCode全公开语法保持 | 20,910命令全枚举及41预测块独立复核；全部旧输出不变，新组合7,695/7,706正确 | 固定有限域结果已闭合；仍有11新错与10旧错，不是未知规则或新分布泛化 |
| 固定表征的并发无BP读出 | v2参考实现12项精确控制及两个原反例的独立最终复核均通过 | 原生数值误差、持久事务、数据认证及真实净收益分别验证 |
| 每上下文无BP输出保留门 | 完整分组KL、range界、径向区间与argmax tie推导，12项精确控制及root独立重跑通过 | 真实浮点实现、可得父分布、实际任务效用；保留原错误输出不能算学会新任务 |
| 异步切换Circuit稳定性 | 共同加权范数、B+D延迟收缩及误差地板推导和8项精确控制独立通过 | 实际全映射增益、路由边界、调度公平性与状态版本需要绑定 |
| HIA共同增益检查器 | Core实际接纳、13,712字节ELF已生成并回收；原native refinement因Z3库不匹配失败 | 隔离恢复准确求解器后重建独立原字节证明，并实际完成冻结35-case执行；不采用或冒充全语言证明 |
| Chain V2 的真实 native-panel 调用者 | 已补显式V2命名空间与原评分链接线；root独立41项本地测试通过，9项native核心函数AST不变；真实14-case原生资格待执行 | 保留V1历史，绑定实际ELF/冻结候选/成本，验证本地风险预算且不冒充全局结算 |
| 最新 native 整套发布资格 | 50d 原件已完整核验；1,239 项实际执行中仍有 5 fail、31 timeout，另 39 skip | 保留失败原因并在实际代码和资源条件下关闭；不能用局部 Circuit 资格替代 |
| 七角色共同任务语义 | 最新证据仍未通过 | 同一真实任务、共同输入含义、完整执行与强普通对照 |
| 多用户长期净增长 | 仍为科学假设 | 用户/任务族/时间隔离，长期保留，完整成本下的确认收益 |
| 通用无 BP foundation 训练 | 无现有证明；无条件主张不成立 | 分模块比较可替代范围，不能由局部编辑扩大到整个预训练 |
| 开放网络 PoUW | 仍未具备整体资格 | 独立评价授权、全局风险与唯一结算、攻击模型及共识安全 |

持续推进应以这些可检查的结果为单位：发现失败原因，修正模型或实现，冻结下一次比较，再取得原始证据。小时级续研任务、预先设定长时间空跑、重复静态检查和没有独立任务的原生调用计数，都不能代替这条闭环。
