# 完整策略列 v3：冻结的信息结构与动作映射

本修订在原 v2 上关闭一个具体 blocker：路径各自合法，并不保证它们合起来是同一可实施策略。隐藏 atom 不同、可见历史相同的两个分支，不能选择不同动作。v2 原文件全部保留；没有运行 v2 用例，没有把其来源审阅写成实际通过。

## 固定源与最小变动

父根为 `candidate_v2`，清单 3900 B / `58e4941f8503aafc6a2bde07dea5fcf93d85d8b1169815ddf1a2b78b02d0e5fd`。
原 math、law、trace 三文件逐字复用。export 与 fixtures 两文件的 11 hunks 共 25 增 / 7 删，由纯文本应用后逐字核同。新增 information 核和八例 information fixtures；没有执行 import、AST、解释器、模型、Rust、LP 或 exp/log。
原两份 Rust capability patch、五个 materialized 文本和固定 main/research 基线均不改变。它们仍只给当前缺字段 owner 返回 Unsupported；本修订没有把文本物化升级为编译或真实 producer 证明。

## 独立冻结 law，而非每条 policy 自填事件

外层 law 升为 `hepta.policy-column.joint-counts.v2`，新增 `information_contract`；其完整原始字节由调用方单独给定 SHA。原 count、配对 reward/next_state、sample provenance 原样交给未改的 v1 law 验证器。policy 升为 `full-tree.v2`，Emit 显式携带 action_id。
information_contract 包括一个固定 observation profile、完整 initial_observations 表、所有 joint atom 的 revealed_events 投影，以及一个冻结 action catalog。缺合同、缺 action catalog、缺观察投影分别明确拒绝，不推定成功。
所有被提供 law 的 atom 必须恰有一条投影，禁止遗漏或额外映射。多个隐藏 atom 可以映到相同 observation_digest。policy 记录的 Refinement.observation_digest 必须等于所取 atom 的独立投影，不能自行填写不同字符串来区分信息集。
initial 表用 context_id 查找证据，但 context_id 不进入信息键。相同 input_sha 与 initial_observation_digest 必须从同一初始信息集开始；不能按 session、seed 或权重另分组。

## 信息键与适应性判据

对每个已通过旧 owner trace 检查的完整叶路径，在每个动作之前构造：
`K = ((input_sha, initial_observation_digest), ((past_action_id, revealed_event_digest), ...))`。
完整历史有序保留；没有压缩成仅当前 observation。key 的 tuple 使用精确字符串/序列相等。
不加入 context/node/session/atom/world/state_id、state_index、计数权重、未来 reward、未来 decoder 输出。过去动作先经过冻结 catalog 验证；以后才把该动作与真正声明已揭示的事件追加到历史。
同一 K 的选择必须等于同一 `(Refine|Emit, action_id)`。比较全局稳定行动身份，而非状态局部 index；Emit 也检查。不同 catalog 状态中相同局部 index 不自动代表同一动作。
所有正质量叶都检查，重复历史不跳过比较。有限 tree、原完整 support、原终端质量和 trace 检查共同保证支持内所有前缀都被覆盖。本条件给出相对于固定投影的有限域适应性；它不认证真实观察是否在决定之前被揭示。

## 冻结 model action catalog

catalog 绑定 common.model_sha 与非零 owner_source_sha。按连续 state_index 的完整声明 states 表固定每个 state_id、可用 emission、原顺序 refinements。每个 refinement 的列表下标就是真实应消费的 action_index。
每项带稳定 action_id、descriptor_sha、parameters_sha、modeled_units。catalog 的 projection_sha 对 model/source/budget/horizon/eta/states 整个投影求 canonical SHA，不是只给一个无内容的模型标签。
同一 action_id 只允许同一 kind、descriptor、parameters 与 modeled_units。每个 node 的 state_id/index、kind/index、action_id 和 modeled cost 必须与 catalog 唯一项相等；所有给定 joint-law action 都必须在 catalog 注册。
这里验证的是与调用方独立冻结 catalog 的一致性。现 Rust owner 没有 action_id/descriptor 投影接口；真实 catalog 必须由拥有原模型及实际执行映射的 producer 产生并由 Root 准入。只有摘要或当前 owner 投影仍 Unsupported。没有从任意 state 字符串推断 executor 身份，也没有把本文件声称为原 Rust 已有 JSON API。

## 原控制与数值门不变

原完整物理 joint law、root moment 和物理期望 MAC 仍用同一精确质量。所有正质量路径逐项加 physical MAC、完成预算与 mandatory decoder；平均成本不能放过稀有超预算路径。
原 160-bit 保存区间逐项原样保留；无宽度区间也不转为 exact。原 128-bit exact reference adapter 不改。F64 无误差界、action Q、平均 conditional CE、tilted cost、未完成 decoder 等拒绝门原样保留。
原 Work 250000 Fraction 返回尝试、4096 返回位帽、2048 输入位帽及 8193 临时整数说明不变；新增核不创建 Fraction、不 exp/log。
额外离散边界明确：最多 256 states、每 state 8 refinements 加一个 Emit，最多 2304 action 项；最多 16384 atom 投影、512 initial contexts；最多 4096×33=135168 路径决定访问、8192 不同信息集。注册 joint action 先建集合，不做 action×law 二重扫描。
原 8 MiB 每输入、8192 nodes、4096 leaves、horizon≤32、modeled/physical budget 和原输入合法性不变。信息访问上限失败报 incomplete，不能当物理不可行或“无改进”证明。

## 40 个声明用例，全部尚未执行

原 32 个名称、顺序、3 正 / 29 指定拒绝及原数值 oracle 均保留。它们现在由 v3 fixture base 附加冻结信息合同，因此必须在 v3 新入口实际运行，不能沿用 v2 结果。
新增 8 例另列于 CASE_PLAN。核心成对例中，同一 r 的两个隐藏 atom 后分别选 Refine 与 Emit：
- 投影均为同一 revealed digest 时，必须拒绝 `nonadapted_policy_same_visible_history`。
- 只有独立冻结投影确有不同已观察值时才通过；人工有限 oracle 为 root moment=1、expected MAC=57/8、maximum path MAC=9、6 次路径决定访问和 5 个信息集。
另五例覆盖相同可见初态但不同 context 标签、缺信息合同、缺 action catalog、局部 action_index 错配，以及 policy 伪造已揭示 digest。
另有 perfect-recall 正对照：两个分支最近 observation 相同、早先已揭示事件不同，允许当前动作不同；固定 oracle 为 expected MAC=29/4、8 次路径决定、7 个信息集。它防止把完整历史误缩成仅当前 observation。
所有 receipt/hash 都标为 synthetic_fixture，不是实际模型、decoder 或 observer 产物。新增正例不是新的科学接受点。40 例合计 5 正 / 35 指定拒绝，源内工作 20 s / 最终 27 s / H 30 s 的后继入口另行冻结，512 MiB / CPU100 不提升。
正在编写的旧 fixture_execution_v1 仅是未冻结、未执行草案；它绑定 v2，不能用来认证 v3。最终入口必须直接绑定本清单和新增八例。

## 可实施 producer 的剩余门

本修订不再把跨分支适应性检查留给外部：源码已逐信息集强制相同行动，并逐 node 核 frozen action map。
仍需外部真实来源的是 catalog 与披露语义：model 参数/状态定义、执行器参数映射、真正已揭示事件、完整反事实支持、physical observer、decoder validator 和叶 moment 数值证据。冻结 SHA 证明字节身份，不证明这些语义真实。
现有 GenerationExecutionSessionV1 只有一条已观察路径的 current/pending/completion，不能由其 current snapshot 补造其余分支。没有 full-support producer 时继续返回 Unsupported。不得拿单条路径的成功代替完整策略列。
