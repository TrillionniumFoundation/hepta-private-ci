# 独立 Cell generation 与显式 Circuit epoch bundle

日期：2026-12-30。状态：具体兼容设计，尚未实现，也未放宽任何 V1 generation 比较。源码依据固定在 `e9920642b2f2acb6fed9d1dcb1d0e13771635294`。这份方案解决版本组合与实际消费契约，不宣称已经实现自主形成通用 foundation model。

## 1. 当前限制及其作用

`SharedEncoderOwnerV1` 管理一个不可变 encoder digest 与 generation，请求和输出都必须与其一致；`SharedFeatureBatchV1` 保存一个 generation，并以 Arc 共享特征缓冲。`CellHeadV1::evaluate` 要求 batch 的 encoder digest 与 head 相同，同时要求 batch.generation 等于 head.generation。[encoder owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-neuron/src/shared_encoder.rs#L155) · [request/output checks](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-neuron/src/shared_encoder.rs#L238) · [head checks](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-neuron/src/cell_head.rs#L140)

因此在这个 V1 接口内，Cell A 的 g8 与 Cell B 的 g29 不能直接消费同一 batch，即便两者确实使用相同 encoder。简单删除检查或把 batch 的 generation 改成目标 head generation，会让原类型失去版本绑定含义，不能作为修复。

现有 `CircuitDefinitionV2` 已保存 `parameter_bundle_digest`、route policy、typed ports 与有界反馈计划。这是可用的显式组合位置；但它目前不因此获得 bundle 成员的 current/adoption 验证能力。[Circuit V2 definition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-automation/src/circuit_v2.rs#L227) · [bounded feedback validation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-automation/src/circuit_v2.rs#L477)

## 2. 分开三个不同的版本域

| 版本域 | 表示什么 | 更新条件 |
| --- | --- | --- |
| Encoder revision | 产生共享特征的不可变 encoder、输入规范、归一化与数值语义 | encoder 或任何特征契约改变时更新 |
| Cell local generation | 某一 Cell 的实际 head/campaign 更新次序 | 该 Cell 接受一个满足原规则的后继时更新 |
| Circuit execution epoch | 一次明确采用的、不可变的成员与连接组合 | 成员版本、路由、桥接、状态策略或资源契约改变时建立新 epoch |

独立训练可以并发产生各自 local generations；执行时只消费一个已经由实际 owner 采用的 epoch bundle。训练不需要等待全部 Cell 同步升代，而同一次 circuit run 也不能随意混用不同运行 epoch。这是版本职责的分离，不是允许不受约束的跨代数值读取。

## 3. 不可变 bundle 的最小内容

建议新增版本化 schema，例如 `CircuitEpochBundleV1`。下表是数据契约设计，名称尚不是可调用 API。

| 部分 | 必需绑定 |
| --- | --- |
| 身份与前驱 | schema version、scope、circuit ID、execution epoch、精确前一 bundle identity、不可变 bundle digest |
| Encoder contract | artifact identity、payload digest、encoder revision、input/feature schema、feature dimension、normalization、数值格式与运行语义 |
| 成员集合 | 有界且按 Cell ID 规范排序；每个成员的 local generation、head artifact/payload、campaign digest、encoder contract、输出与动作语义 |
| 边集合 | 源/目标 Cell 与端口、端口 schema、顺序/延迟、显式 bridge artifact、语义投影契约、允许的 effect posture |
| 运行策略 | topology 与 routing digest、每个请求的资源预算、最大轮数、反馈延迟、取消/超时策略 |
| 状态策略 | 对实际 state partition 明确 Preserve、Reset 或 Migrate；绑定目标 checkpoint 和已采用的迁移计划 |
| 证据引用 | 原始 source/withdrawal frontier、独立评价、选择、实际 serving owner 采用/切换收据的精确引用 |

这些字段只做不可变绑定。bundle 文件、非零 digest、公开的 `authorized: true` 或客户端声明都不能发行权限。真实宿主必须在原 owners 上重新验证当前对象；只有消费这些实际对象的受控构造函数才能产生内部不可伪造的 running-plan handle。恢复过程也不能仅从 bundle 自签名或本地日志重建 authority。

bundle 应有明确的成员数、边数、字符串、编码字节、反馈轮数与资源上限，canonical ordering 和重复成员检查；同名成员、相同 ID 不同 payload、未声明 bridge、无端点边、隐式反馈和未声明状态迁移都应拒绝。具体数值上限应由实际运行预算测量确定，本设计不虚构容量数据。

## 4. 保持 V1 原义的新消费路径

保留 `SharedFeatureBatchV1` 和 `CellHeadV1::evaluate` 的现有检查。引入单独的 epoch 特征与成员 pin 类型，而不是给旧 batch 增加可任意覆盖 generation 的入口。

一次运行的建议步骤：

1. 实际 circuit/serving owner 验证已采用 bundle、原选择结果、当前 source/withdrawal 状态、head payloads 与运行预算，得到本次 run 的不可变 epoch handle。
2. 同一 encoder revision、输入 bytes、feature schema/normalization 与数值契约只发起一次物理 encoder 计算。结果保留 input digest、encoder contract 和 execution epoch；共享只读缓冲。
3. 对每个 Cell，从 epoch handle 的精确成员映射取得 local generation、head digest 和输出语义。新版本 head-evaluation 路径消费这一经过实际 owner 验证的成员 pin；不能让调用方自行传入“同义” generation。
4. 沿 bundle 已冻结的边运行，显式 bridge 验证输入/输出语义；反馈保持有界且属于同一 epoch。
5. 返回数值结果时继续保持原 effect posture。若要执行工具、发布外部变化或形成奖励，仍进入原实际权限与 FinalUse 边界。

新路径可在实现内部复用现有有界数值内核，但必须把“数学计算”和“版本/来源 admission”清楚分开。不能调用旧 V1 evaluator 前临时改标签来绕过比较。相同维度、相同浮点类型和相同 encoder 名称都不足以证明两个特征空间一致。

只有 encoder revision、输入与完整特征契约完全一致时，才允许复用同一物理 buffer。不同 encoder 或不同语义投影必须分开计算，或经过声明并独立评价的 bridge；这会降低复用比例，应该作为实测结果而不是隐藏成本。

## 5. 与实际 owner 切换结合

`CircuitDefinitionV2.parameter_bundle_digest` 可以引用新 bundle artifact；引用本身没有采用语义。必须由原实际 route/serving owner 对精确 expected-current bundle 做 CAS，完成受独立选择约束的切换。publication registry 仍允许保存多个候选，不承担选择唯一赢家的职责。[artifact publication](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/owner_service.rs#L368) · [selection scope](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/selection.rs#L1-L7)

切换后，新请求绑定新 epoch。已开始的 run 要么完成其旧 epoch，要么按已声明策略取消/排空；不允许在一次反馈回路中途悄悄替换某个 head。持久 checkpoint 记录 bundle identity、成员 identities、状态 contract、source frontier 以及实际采用 receipt。若源撤回或权限变化要求即时停止，应由原 owner 的实际边界执行，而不是只等待下一 epoch。

有状态 Cell 不能因为 shape 相同就复用状态。`CellBundleCutoverPlanV1` 已区分状态转移计划，但其 readback 校验不认证外部 owner receipt；接入时必须继续消费真实 state owner 返回的不透明证据。[state cutover contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs#L1-L5) · [readback](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs#L296)

每个 scope/circuit 可以有独立 epoch CAS，避免把全网训练序列化为一个全局计数器。跨 owner 的运行则需要实际 owner 的持久 intent、当前 readback、fencing、明确的 lease/FinalUse 协调；本设计不承诺网络分区下的全网瞬时原子更新。未知执行结果必须走原恢复协议，不能视作未执行并盲目重试。

rollback 建立新 execution epoch，指向被重新准入的不可变参数组合。它不复活旧 CURRENT、writer lease 或旧 local generation 的写权限。历史 bundle 与原 lineage 必须保留；数据来源撤回仍按当前依赖规则生效。

## 6. Neural Circuit 与 HIA 的适用边界

typed ports、显式有界反馈、状态契约、资源预算和 effect posture 可以减少连接歧义，使一个 Cell 输出能够按已冻结规则成为另一个 Cell 的输入。HIA 若承担这些明确的静态与运行约束，可用于描述、编译和验证 circuit 结构。这是可实现的工程用途。

结构合法不等于学习有效。相同端口 schema 不能证明模型之间具有相同语义，低训练损失不能证明跨 Cell 长期组合后仍有用，source hash 不能证明轨迹获准用于训练。跨 Cell 的输入分布漂移、反馈放大、稀疏路由是否稳定、评价泄漏以及真正的迁移收益仍需要独立实验。HIA 不能替代来源许可、模型采用、保持集评估或 reward owner。

因此，epoch bundle 为可靠组合提供版本基础，但“更多用户会自发产生更强通用模型”仍是经验假说。需要在固定数据协议、冻结评价和实际成本下比较单 Cell、无协作多 Cell、显式 circuit 与可学习路由，并报告失败、负迁移与成本。不能把一次 fixture 数值成功读作 foundation model 能力证明。

## 7. 可以关闭兼容缺口的真实验收项

| 验收 | 必须观察到的实际行为 |
| --- | --- |
| 混合 local generation | 同一 encoder revision 下，真实 A:g8 与 B:g29 通过同一已采用 bundle 消费；物理 encoder 调用计数为 1 |
| 精确成员绑定 | 错 Cell、错 head/payload/campaign、错 encoder/normalization、未声明成员、重复 ID 均被真实入口拒绝 |
| V1 不退化 | 原 V1 generation 不匹配回归继续拒绝，不新增任意重标记入口 |
| 实际采用 CAS | 同一 expected epoch 的并发候选在真实 route owner 中有唯一结果；未知结果靠原 readback 恢复 |
| 重启 | 从固定文件和独立当前 owner 证据重建同一 epoch；旧 receipt、篡改 bundle 或缺失 source frontier 拒绝 |
| 撤回与 expiry | 当前源、artifact 与成员依赖变化在真实消费/效果边界关闭对应 run；历史 ACK 与审计记录保留 |
| 状态转移 | Preserve/Reset/Migrate 都取得真实 state owner 结果；无法认证的 DTO/digest 不通过 |
| 反馈隔离 | 延迟反馈与 checkpoint 全程固定一个 epoch；新旧 run 混合成员或预算超限拒绝 |
| 成本与质量 | 同负载记录物理 encoder 次数、端到端 p50/p95、峰值内存、通信量和保持集质量；不以逻辑计数替代物理执行 |

以上是待实施验收标准，不是已经运行的测试。当前 patch 没有引入这个 bundle，也没有更改 V1 generation 比较。真正的采用 owner adapter 是先决工程工作；若该 adapter 缺失，应保留未闭合状态，而不是先暴露一个未经认证的“epoch handle”。
