# B49 对 encoder—forward—NDU—portfolio—cell 主目标的实际边界

本附录只从固定 `9b849ab60cb26677831b3fcac409317093e9585e` 的本批真实消费者推出结论，不把名称、协议类型或日志字段当模型能力。研究 Python 树的四输出、joint mean/min、max2 refinement 已经存在；本批没有否定这些事实，也没有把旧固定 class 的 upper 用于 full θ。

## 逐接口映射

| 目标接口 | 本批确实消费什么 | 尚未得到的连接证据 |
|---|---|---|
| 原始文字、声音、图片、视频 → encoder | thread_queue_processor 消费 typed media user input；dynamic_tools 消费 text/image/audio tool results；bespoke 实时音频/transcript/SDP 事件有真实处理 | 这些路径未绑定本研究 bank 编码器、共同 latent 初值合同或基础 encoder 联合训练 |
| encoder 状态 → forward 初值 | goal steering、turn metadata、history notes 作为文本/typed context；会话初始化和 runtime owner 已实现 | 未见数值 embedding+mask 到 Hepta neuron/cell 初值的实际 adapter 调用；会话 context 不等于张量初值 |
| forward → 联合多输出评分 | 生产事件层可传递多媒体；既有 Python 研究树已每叶四输出并用 joint mean/min | 本批生产事件并未调用该 joint 评分/codec/checkpoint；没有新增跨模态一致性或资源协方差验收 |
| 递归 NDU 与动态 portfolio | goal 的 token/time budget 与 idle continuation 真正被调度 | 它们不实现递归 utility 反解、条件 law、全局 adjoint 或可行 portfolio 优化；预算记账不是该优化器 |
| 数值更新 → checkpoint → 冷加载 | resume 还原历史、settings、goal 与 usage；Hepta witness/replay 读取受限本地记录 | 未见当前数值 θ/优化器状态/encoder schema 的模型加载器与逐字加载确认；历史恢复不能替代权重恢复 |
| H7 observation → 训练数据 | local_turn_writer 有真实 SQLite/H7 观测链，并保留当前 owner/fence/历史/UNKNOWN | record 明示 observation_only、reward=0、model receipt/propensity/support not_applicable；不能据此给 NDU 训练样本计功 |
| HIA 执行 | code_mode_host 选择 Local 或显式远端执行器路线 | 路由类型不能推出 HIA 已支持完整 tensor/gradient/utility/jump-cost 运算；本批没有 HIA 调用或能力测试 |

精确源码：[queue](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/thread_queue_processor.rs) `3e573d2ebb7949383fb086ead4d7a7c5a0ea0d95`；[dynamic_tools](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/dynamic_tools.rs) `0069b6d3e4d3830fa7e4925f5a6cea9fef6155c2`；[bespoke](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/bespoke_event_handling.rs) `e15d859cce6288c5c27986d65e37bf20364b299c`；[writer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-memory/src/local_turn_writer.rs) `ee0fe1ce0eac5f48cf14c23e5358a7672ac0b3b6`；[goal tool](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/goal/src/tool.rs) `f15a5e90fbb4c870a30a5087f0cf354436aa58f3`；[resume](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/persisted_resume_settings.rs) `e8f55bee6fa06c12f041d91bb70aff2364b311be`；[host route](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/code_mode_host.rs) `6a0ceae5e91e4af2ee83510e550d91da81353a3c`。完整行范围与语义限制在 SOURCE_READ_NOTES，不增加跨批覆盖。

## 与既有研究的兼容表述

已有研究 model `281650ab9c84f747bf87d44b771c5837e12ae51b` 与 tree `ae8ae423f7811f6b896e9da2039fe07a426b9b0f` 是先前已经审查的独立研究对象，本批没有重新运行。initial 消费 bank 的预编码 embedding+mask，adapter/fullθ 训练不能说成基础模态 encoder 已端到端训练。每叶完整四输出和两次内的 refinement 则是实际已存在模型结构，不能因产品层暂未绑定而改口为“只有一个分类动作输出”。

合理后继集成需同时固定：编码器版本与充分状态/历史定义、四输出 codec/schema、资源成本与实际预算、递归 utility 参数和概率 law、可微代理与真实 hard codec 的差异、checkpoint 数值/shape/加载身份，以及运行时 owner/fence/结果终态。这里列的是尚需形成实际消费者和验收证据的接口，不是本批新科学证明或已实现路线。

## 功能修复与研究能力分开

F49-01 有助于 detached review 的初始化责任完整；F49-02 有助于 goal accounting/终态对象一致。它们不直接提高 NDU，不替代 encoder 或模型 loader。现有 Hepta 的 observation-only 字段应保持真实含义；后继数值样本应新增明确合同及真实来源，不能把 not_applicable 观测改名为 reward/propensity 后当训练数据。

本批 source50 全文完毕，formal 仍1793/1795，候选2443/2443，项目/H/科学/测试执行均0，全部交付为 Git-only immutable evidence。没有当前 main 自动迁移，没有新的全局最优性或模型效果结论。
