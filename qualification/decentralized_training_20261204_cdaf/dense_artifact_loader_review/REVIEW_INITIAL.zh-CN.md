# Ordinary dense artifact loader：首稿独立只读复核

审查基础为 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`，tree `1d135473c81fadf42ea8617b2fc6ce8c7de28783`。本报告固定到 `neuron-audit/dense_artifact_packet_v1.json` 中的五份源码内容，而非审查期间继续变化的 worktree；packet SHA-256 为 `8bfed823b4928458c1a8af8f719589748a261ef79774d064849caeb4184e910a`。五份内容逐一匹配 packet 自带 SHA；另核对 14 份原 owner、Memory、codec 与 evaluator 依赖均与该基础 commit 逐字相同。详见同目录 `REVIEW_INITIAL_RECEIPT.json`。

**首稿存在一个已确认、应在资格冻结前修复的本地使用时间窗问题 DENSE-R1。** 其它已审查路径未发现新的独立阻断。这是源码调用顺序审查，没有执行 Rust、启动训练或修改任何产品源文件；不替代实现负责人和资格负责人的 native 验证。

## DENSE-R1：真实 CURRENT I/O 后沿用旧时间

位置：`codex-rs/hepta-agentd/src/dense_cell_head_model.rs` 的 `current_registry`、`DenseCellState::current`、`predict_dense_cell_head`。

预测先读取当前 Memory source，随后取得 `now`。`state.current` 先以这个时间检查来源窗口，再调用 `current_registry`；后者用相同时间做 owner readiness 和两份 manifest 检查，然后调用 `owner.current_registry_view(now)`。该调用实际扫描并验证签名 head chain、寻找 transaction checkpoint、读取和重建 registry snapshot。最后的 `owner.revalidate_current_registry_view(&current, now)` 仍传入最初的 `now`，此后没有取得新时间即进入 evaluator。

可区分的执行顺序为：

1. 在 `t0` 时 source、manifest、lease 与当前 head signer 均有效。
2. CURRENT 或 snapshot 的实际 I/O 持续到 `t1`，某一有效期或 signer 的预定撤权时刻落在 `t0` 与 `t1` 之间。
3. 最后检查仍按 `t0` 判断，因而可能在 `t1` 已失效时进入预测并恢复 `model.state`。

这不要求伪造签名、篡改 digest、修改已借用 owner，或者赢得跨 owner 写入竞争。只需要实际时间跨过已有的截止时刻。`LearningArtifactOwnerService::revalidate_current_registry_view` 的原文档明确要求 Host 在 waits/I/O 后提供实际时间；首稿未满足这个现成接口约束。load 的末次 source await 之后仍会走相同 CURRENT I/O，因此末次 load 检查也有同类窗口。

### 最小修复与有区分力的验证

保留每次真实 source 与 CURRENT 读取。获取 opaque current 后，在同步、有界使用前再调用实际 `NativeMilliseconds.now()`；用新的时间检查来源窗口、parent 和 candidate manifest 窗口、owner readiness，以及 `owner.revalidate_current_registry_view`。后者同时保留真实 service head/binding/records 和 signer 当前状态检查。不要只更新时间而遗漏来源窗口或两份 manifest；也不应以重新执行一轮 I/O 又沿用其开始时间来搬移同一缺陷。

验证宜在同一实际生产检查 helper 上提供私有时钟控制，固定 `t0 < expiry < t1`，覆盖来源、parent/candidate manifest、lease、current head signer 的原检查分支。应证明旧首稿在这些次序下可继续、修订在消费 closure 前拒绝，以及错误后相同 model 再次使用返回 Unavailable。没有要求延时 sleep、降低过期标准或重跑无关矩阵。

这个修复提供的是使用边界上的新鲜本地时间检查。它仍不构成 Memory 与 artifact owner 的跨系统原子撤权锁，也没有承诺时间可以在整个数值评估中停止推进。

## 已审查并确认的具体绑定

### 签名、manifest 与普通 payload

loader 调用实际 `LearningArtifactOwnerService`。CURRENT reader 验证整条 head 链，检查唯一 predecessor、generation/epoch 前进、信任域、Host 配置的 retained floor 和当前 signer 有效期；`verify_signed_head` 最终调用 Ed25519 `verify_strict`。retained floor 为原服务的可选配置，不能把未配置该字段的启动称为已有独立回滚锚。旧的历史签名按签署时刻核验，最新 head 另检查当前 signer 窗口，不能把两者混为所有历史 signer 永久在线。

V2 manifest 本身是结构化内容；它的完整 canonical digest 被放入已认证 registry 的 `support_digest`。loader 对 parent 与 candidate 生成完整 pin，并与实际 current registry 中同 artifact ID 的 pin 全量比较，未发现仅比较 bytes digest 而丢弃 schema/runtime/objective 等 V2 字段的旁路。

传入 snapshot 的可信 receipt 来自实际 current owner，而不是从传入文件重新计算后自我证明。payload reader 要求 regular file、共享锁、精确长度、完整 content digest，并在读取前后核查长度；dense codec 拒绝额外字段、非 canonical 表示、形状、范围和 head digest 不一致。一个具有合法 registry 登记的非 canonical payload 仍无法成为 dense head。

### 父模型、family、generation 与 feature ABI

parent 对象重新编码，bytes digest 与长度必须精确匹配 parent manifest。parent 和 candidate 都必须属于 Parameters，候选恰好是 parent generation 的下一代，唯一 predecessor 和 rollback predecessor 均指向 parent，objective 相同。

两份 manifest 均固定到 ordinary dense codec、checked integer scalar runtime、device 和 normalization profile。compatibility digest 明确包含来源 profile、encoder digest、来源宽度、feature 宽度、action 宽度及有序 candidate IDs。候选 head 必须保持同 cell、同 encoder、同两项维度，并匹配候选 generation 和已注册 lineage 的 head digest。

这证明登记内容一致，不证明任意 encoder digest 所指向的实际特征语义已从上游获得认证。预测接受已有 owner 产生的 `SharedFeatureBatchV1`；实际 evaluator 再检查 encoder、generation、cell membership 和 feature width。代码没有从序列化坐标重新构造 batch 能力，也没有仅凭维度一致声称不同模型的 latent 空间相通。

### 冻结参数与数值解释

形状相同的检查在切片之前；冻结起点是 action row 数乘 feature width。两条 value/uncertainty readout 的全部 weights 和 bias、abstention threshold 必须逐值保持；action rows 至少有一处改变。由原 `CellHeadV1` 构造器保证合法形状及维度上限，未见可达切片越界或乘法溢出。

该 loader 的公开 profile 允许整个 action 区域改变；它未核验某个外部任意细分参数 mask 的训练执行历史。原冻结 training-owner action-only 请求要求其完整 action mask，但两条 owner 路径尚未通过真实生产训练授权 adapter 连成一条证明。因此只能称冻结其它 readout 的 ordinary action-only artifact 适配，不能称已认证原训练完整执行。

### 当前来源、撤回与失败后关闭

`read_source` 经真实 `CognitiveStore::read_shared_experience`，在事务中读取最新 policy、消费者与 workspace、Replay purpose、parameter scope、recipient、revocation、expiry、当前 Memory revision/内容/生命周期/验证状态。load 在 payload I/O 后再次读 source，并要求与初次观察完整相同；每次预测也重新读 source，未使用保存 receipt 代替原 owner 读取。

每次 CURRENT 检查按实际 owner 当前已安装的 withdrawal frontier 检查 parent 与 candidate 的完整 dataset 列表，并检查 current artifact registry 的父子及祖先 eligibility。candidate dataset 列表必须精确等于 parent datasets 加本次 update dataset 的去重集合。远端撤回事件的认证、及时传递及 frontier 安装仍是 Host 的责任，这个引用读取不自行完成分布式撤回传播。

`predict_dense_cell_head` 在第一个 await 之前执行 `model.state.take()`。任何 source/clock/CURRENT/trust/pin/evaluation 错误，或 await 时取消 future，都会丢掉取出的状态。成功路径才放回 `Some(state)`。因此没有发现异常后沿用旧解码模型的分支；这里的关闭指不再可通过该 consumer 使用，不是对内存作安全擦除的声明。

`RevalidatingCandidate` 还要求 registry binding 不变、记录不回退、旧 head 恰为新链前缀、被选 manifest 全量不变且 eligible。信任 digest 亦单独保持。单纯增加无关的合法 registry prefix 可继续使用；回滚、fork、scope 或 pin 不符会关闭。

## 审查期间的来源范围修订

packet v1 只要求 candidate lineage 包含当前 source-use commitment，parent 不受相同 Replay use 约束。审查期间实现负责人已在 worktree 加入 parent 的 head/encoder/source profile/source-use lineage 检查，并注明初版只接受同一个 exact current Replay use。这个并行修订不属于本报告冻结的 v1 内容，也不把它计为本次发现的 DENSE-R1；应在新的 packet 和同源资格中另行核对。

该窄化很关键：旧来源的 dataset withdrawal 与旧来源的 Memory Replay revocation 不是同一个检查。当前 source 一次成功读取不能代表任意其它 parent 来源仍获许可。初版同源约束也不等于跨用户、多来源训练许可已经聚合完成。

## 不得提高的资格措辞

- `training_use_digest` 只作为非零、已注册 lineage commitment；本代码没有用它构造训练许可，也未独立验证真实 fit、数值改进、保留测试或 useful-work 奖励。
- fixture 使用真实 durable Memory 与 artifact owner 路径和真实签名计算，但测试 key、来源内容与候选权重明确是作者编写的资格数据，不是生产训练证据。
- 当前输出以及 publication receipt 继续是 `DENY_ALL`。选择、adoption、FinalUse、实际工具或账户效果仍由各自原 owner 判断。
- 本 profile 不实现生产 model-update 授权 adapter、不把多个来源变成同一个 grant、不提供分布式原子撤权；本地 signed CURRENT 的信任与 retained floor 仍来自 Host 的原配置。
- 父 artifact 重新编码、snapshot 重建和当前签名链扫描有既有字节/记录上限，但没有因此得到整条 Agentd 请求的 CPU/RSS 配额证明或吞吐优势。

首稿结论为 **修复 DENSE-R1 后重新核对差分，再结合一次同源 native 资格决定这个窄适配切片能否发布**。本报告不将随后修订、预期测试或者其它模块已有测试当作已经执行的新结果。
