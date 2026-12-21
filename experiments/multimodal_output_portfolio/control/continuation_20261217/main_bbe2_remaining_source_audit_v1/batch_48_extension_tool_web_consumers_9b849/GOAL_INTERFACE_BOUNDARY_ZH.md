# B48 主目标接口边界：把研究模型与实际产品消费者逐项连接

## 1. 保留已经存在的研究能力

ROOT 已按 B43 原 neural_media_tree/codec 源核实：研究小模型每个物理叶已有完整文字、声音、图片、视频四输出，joint quality 是 mean/min 组合，决策允许最多两次 refine。当前研究输入 bank 含预编码 embedding+mask；adapter 或 fullθ 的训练不能自动证明基础原始 encoder 已联合训练。这个历史语义边界保持原样；本批没有重新运行这些科学计算，也不以 UI 的文本界面否定研究四输出。

研究模型原始数值源身份包括 neural_media_model.py `281650ab9c84f747bf87d44b771c5837e12ae51b` 与 neural_media_tree.py `ae8ae423f7811f6b896e9da2039fe07a426b9b0f`；这里只沿用 ROOT/N 已读已固定的研究上下文，并非把它们新增到本批 50 条固定生产源码信用。

## 2. 本批实际找到的链与缺失连接

| 要回答的问题 | 本批真实 producer/consumer | 已有行为 | 仍需同身份实现/验收的连接 |
|---|---|---|---|
| 原始输入在哪里进入？ | web shell.rs 198–272 -> chat.rs 277–354 -> transport/browser.rs 77–83 | 用户文本草稿转 ChatRequest，保留 Unicode/换行并同源发送 | 音频/图像/视频的真实采样和预处理、encoder 调用、模态 mask、初值张量 dtype/shape/version；不能用 canonical JSON encoder 代替 |
| agent 调度是否是 output portfolio？ | multi_agents/spawn/send/resume/wait/close -> AgentControl | 管理会话、排队、既有环境和状态 | agent 选择与四输出资源/修订动作的语义映射、总预算与质量/风险定义；多个 agent 不自动等于联合模态配置 |
| context 是否足以构成 Markov 状态？ | extension-api TurnContextContributionInput、ConversationHistorySnapshot、WorldStateSection | 提供当前 turn/history 和提示文本观察 | 对未来转移/奖励的充分性前提；不足时扩充 history/belief，不能因接口名为 world state 就宣称 HJB 前提成立 |
| 权重/训练结果在哪里实际冷加载？ | resume_agent 从 rollout 恢复，browser recovery 从 localStorage 恢复 operation | 会话/操作身份的恢复 | 研究 θ 的完整字节/version、参数布局、相同 forward/readout、更新/optimizer 与冷加载验收；这两类 recovery 都不是数值 checkpoint loader |
| NDU 何处被实际调用？ | 当前 tool policy、metrics、prompt、event registry | 权限、状态、counter、文本上下文和用户消息事件 | 同一 utility profile、law、机会核、成本、STOP/refine 语义的 evaluator/adjoint；没有找到这些消费者调用研究 NDU |
| 真正联合输出在哪里呈现？ | web ChatResponse timeline -> shell 文本 sender/body | 后端消息正文与会话 UI | 四种输出的生成/解码工件和联合 law/quality 同版本合同；不能把 HTTP success、Persisted 或 submission id 当作联合生成验收 |
| HIA 后端能承担什么？ | 本批无 HIA 数值执行入口 | 可用现有 typed interface 承载后继合同 | 逐算子证明实际支持的张量/精度/梯度/跳跃/停止/预算，之后正常有限执行；语言或 readiness 名称不证明全模型可运行 |

表中“缺失连接”限定为本批已完整审阅的消费者与已知研究模型之间尚未证明的接口，没有据此断言全仓不存在任何其他实现。后继范围继续阅读实际 Hepta memory 扩展与 app-server 输出消费者。

## 3. 一个可以审阅而不改变既有权限的接线合同

后继最小接口应显式携带输入模态与来源、encoder/adapter 版本、初值张量形状和精度、参数/checkpoint 身份、utility profile、实际 action/refine/STOP 和预算账目、四输出工件身份，以及评估/梯度/执行状态。这些字段服务于复现与数值同义性，不能增加执行权限或绕过当前 owner、lease、confirmation、generation。

研究评估路径与生产控制路径需共同遵守原操作身份：受理、持久、执行进入、输出完成、评估通过分别是独立事实；未知结果只沿原身份查账。tool terminal material 与 terminal observation 元数据不能未经独立数据资格就升级为训练样本。

功能验证宜先做一个正常固定输入的端到端合同：原始输入被实际 encoder 消费；加载指定数值 θ；四输出工件确实产生；原 NDU evaluator 读到同一 law 和质量；正常保存/冷开保字节与 forward；失败/取消保原未决身份。此处仅列验收需求，不声明样本、训练菜单、阈值或实验已经批准/执行，也不改变原资源/测试门。

## 4. 理论词汇和工程词汇避免混淆

- Forward 在本批多为请求/消息转发。数值 forward 的存在须由真正 tensor/head/cell producer 证实。
- Encoder 在 canonical.rs/transport.rs 中是 JSON 规范序列化。它不学习语义初值。
- Recovery 与 resume 在本批恢复操作或会话。数值 checkpoint 需要参数与 optimizer 的另一个明确合同。
- Approval、Noop capability、test closure、readiness 和 environment ready 都不是 NDU feasibility、质量提升或 GPU 可用性证明。
- 动态偏好的一致性不保证共享参数类可逐节点独立选择；现有 agent/registry 接口没有消除该研究约束。
- 已知原研究四输出不等于当前 UI/运行时已具有跨模态语义一致性、显式协方差控制或完整资源最优解。旧 fixed-class upper 不能覆盖未经证明的 fullθ 类。

以上是源码消费边界和接口实现需求；无新理论全局最优宣称、无新科学运行。
