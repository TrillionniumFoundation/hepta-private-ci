# 当前 CI 主线的 Hepta Neuron 数学组件与实际模型接入边界

## 观察范围与身份

本记录在 2026-12-17 通过 GitHub 连接器只读核对 `TrillionniumFoundation/hepta-private-ci`。仓库 API 的 default branch 是 `main`，读取时 HEAD 为 **215ae819345d0211b512edcbfbe59a03176ee4b8**（commit 时间 2026-12-17 06:03:03 UTC，tree **b275a3e64af024d5e6b04fad5ef1da8962175aee**）。该提交合入“Bind policy evaluation to the exact artifact payload”；不能仅凭提交标题将它当成新的神经建模结果。

本轮还按名称检索 Neuron 分支并读取五个相关分支 head 的元数据；不是全部分支的时间排序，也不声称排除了尚未检索的研究分支。12 月 15 日的 source-next/source-reviewed head 分别为 **c410ad9dc7c7b0bff307c035de229e295751a2e0**、**9339822382441b852ab92537765edd19cc762195**，其最新消息属于 Stem V1 兼容整合。12 月 11 日 q48-and-joint-barriers 分支 head 为 **3063aaf5154f696756f138aeea8fb41fa7bf17cf**，消息实际写 ordinary Neuron Q24 shards 与 joint edit-barrier histories。旧 analytic-event/adaptive-closure 两个研究 head 为 **d6a828eac92cc8df03f3ccce0a6d2fc04c7ce9f6**、**e298cf4cc19e53ee9cfcd484d3d28b85acb83444**；后者消息明确保留 scientific efficacy inconclusive。

因此 R21 是本任务自己的证据分支，不能称作整个仓库最新 Neuron 研究。Root 另行核对的 Runtime c6 / 9a41fit53 研究也应保留各自来源，不能与 CI main 或 pocket4 source94a8 合并成一个模型身份。API 此次报告仓库 visibility 为 public；此目录只交付来源 hash、数学边界和非敏感摘要，不包含私有权重、配置全文或远端执行请求。

## 当前主线中实际读取的数学实现

以下七份文件已完整取回；本地 bytes、SHA-256 和 Git blob SHA1 全部与 GitHub 来源逐一校验，详见 CI_SOURCE_MANIFEST.json。此轮没有编译、执行其 tests 或重复旧模型实验。

| 实现 | 直接提供的能力 | 仍需外部证明的部分 |
|---|---|---|
| [weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/215ae819345d0211b512edcbfbe59a03176ee4b8/codex-rs/hepta-neuron/src/weight_edit.rs) | 冻结特征的仿射读出编译：对增广行 A 与目标差 R，以两次重正交 row-QR 求 AΔᵀ=R；真实算术可行时求解位于 row space，给最小 Frobenius 增量。数值版做秩、剩余误差和 L2 检查。 | 输入的 checkpoint/encoder/state/decoder/objective digest 由 caller 提供，非认证；保护只及所给行。F64 L2 不替代 actual F32 parent/global gate，更不替代实际 decoder、风险与质量验证。 |
| [analytic_event_neuron/native.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/215ae819345d0211b512edcbfbe59a03176ee4b8/experiments/analytic_event_neuron/native.rs) 与 [native_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/215ae819345d0211b512edcbfbe59a03176ee4b8/experiments/analytic_event_neuron/native_head.rs) | Gaussian 物理条件下的终点分布，按 lower/upper 计算 put/neutral/call；零方差按确定性阈值处理，Q24 simplex 输出接 typed owner。 | 终点事件不等同于无条件 first-hit side、survival 或 ever-hit 联合事件。native_head 的资格明确 abstain、拒绝权限，并未声称经验校准成功或实盘收益。 |
| [reset_delta.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/215ae819345d0211b512edcbfbe59a03176ee4b8/qualification/wsp_reset_resolvent_20261201/reset_delta.rs) | discounted reset component 的离线 M-matrix 证书：正对角、非正非对角、正 potential w 及严格正的区间 Mw；数值解后用向外区间 residual 给值包围。 | 它证明声明系统的方程和系数，不自动识别 live 模型的 reset state、费用、时间边界、物理坐标或 NDU 契约。 |
| [native_belief.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/215ae819345d0211b512edcbfbe59a03176ee4b8/qualification/wsp_analytic_belief_program_20261201/native_belief.rs) | 对 supplied law 的 6 tick transition/emission 进行区间过滤；只用已完成观测；终点正类质量区间严格落在 1/2 一侧且与原 terminal 排序相反时，交换 score[4]/score[5]，逐位保留 0..3。 | 区间来自固定输入 F64 数值的算术包围，不是 learned/independent 两个 law 或未知 true law 的联合不确定性集。该文件不执行 occupancy、根 primary、CVaR 或负收益概率门，详见 NATIVE_BELIEF_SCOPE.md。 |
| [homogeneous_belief_circuit/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/215ae819345d0211b512edcbfbe59a03176ee4b8/qualification/wsp_homogeneous_belief_circuit_20261201/src/lib.rs) | 两质量、短时域的精确有理 affine/ReLU prototype；显式 pending observation、broken、budget、elapsed、费用/历史状态，编译 continuation 分支及 Q 的 ReLU max。 | 有界原型，无 checkpoint reader、optimizer 或权限。STOP/WAIT/READ/REPAIR/SUBMIT0/1 不是 pocket4 的 ACT/ESCALATE 语义；精确局部结构不能自行推出端到端价值或未知 law 收益。 |
| [hepta-ndu/RECURSIVE_UTILITY.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/215ae819345d0211b512edcbfbe59a03176ee4b8/codex-rs/hepta-ndu/RECURSIVE_UTILITY.md) | 长度 1..512 的 immutable finite-path scalar recursion：U[k]=clip(instant[k]+discount[k]U[k+1])，Q32 nearest/ties-even 乘法、i128 加法；缺失回报不填零，receipt 绑定输入输出。 | 文档明确不是完整 NDU、无限期 contraction、stochastic FBSDE、条件期望回归、偏好可识别性或 policy efficacy；DENY_ALL，尚无生产 caller/persistence/outcome 认证闭环。 |

`native.rs` 本身还包装原始 `sparse_tick` 的 feature/pair 研究入口：Q24 稀疏驱动、时序状态、eligibility、threshold，以及显式 `reset_before_readout` 干预；其输入 digest 直接命名为 synthetic-delivery-scalar-not-full-NDU，输出声明 `native_owner_integration=false`、`DENY_ALL`。这是可核对的状态与 reset 实验接口，也不能被表述为 pocket4 的实际 first-passage 价值网络。

### 仿射权重编译器与真实 Laya 参数的差距

weight_edit 接口的 feature width 上限为 256、output 上限 16、constraint 上限 512；数值 dot 约定为分离 F64 product 后从左至右累加，不使用 mul_add。目标族显式区分 EndpointSign、FirstHitSide、EverHit、ContinuationQ、NduValue；decoder 又区分 complementary Bernoulli、带 survival 的 first-hit、independent Bernoulli pair、joint-ever-hit、affine。这是有价值的语义边界，能避免把“两个输出”误当成同一个事件族。

然而 pocket4 当前 scorer hidden 是 768 维，现有可训练 scorer.1 还经过 GELU、且 A/B 以 unmerged F32 图执行。直接把 768 维 head 或解析 first-hit 标签塞入现有 256 宽仿射接口是不成立的。扩展接口、选择有来源的投影或增加状态表示都需要新冻结的表示/数值契约；不能删列凑维度、把 BA 的实数最小增量当成 factor-profile 的生产预算，或拿 caller 的非零 digest 冒充真实 checkpoint 执行证明。

## 六组件定位结论

当前代码足以表明解析事件、Reset 证书、Belief 电路和 NDU 路径计算已存在为独立研究/库组件；它没有证明它们已接进 source94a8 的 resident training/inference。实际 pocket4 图及服务入口见 FROZEN_GRAPH_MAP.md、CURRENT_SERVICE_MAP.md、SOURCE_BINDINGS.json。

对 source94a8，可直接定位的只有通用状态表示中的 scorer 小切片、PRICE 仿射输出和 ACT 正确性头。没有此图内可被诚实命名为 First-Passage、Reset、解析 Belief、Continuation Q 或 NDU 的六张量权重组。该处首先是图/目标/数据语义的整合边界；不能因为解析数学正确便预设剩余差距必然是某一现有权重坏了。

研究路线应把当前已有部件串成显式链条：可观测信息状态 → 声明 law 的解析值/风险 → 共享特征上的可实现决策与预算 → actual serialized F32 参数 → 实际 decoder 和全局原风险门。Root 的 [terminal-control 推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f3cb16e4b266c5d3dc303e1fdbb871cd199a3df/qualification/wsp_r22_20261217/ndu_terminal_control/DERIVATION.md) 给出固定前缀终端替换的 occupancy 权重和 incumbent VaR 充分条件，正好补足 supplied-law terminal permutation 尚未提供的全局门。这仍不是完整求解器完成、未知 law 改善或实盘收益声明。
