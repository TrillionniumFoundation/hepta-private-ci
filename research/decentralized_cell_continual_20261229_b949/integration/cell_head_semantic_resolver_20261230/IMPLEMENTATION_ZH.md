# CellHead 显式语义记录与真实 owner 解析入口

## 本轮结果与状态

基底为 `e468c34cfab97c3649c9cfb0082ae7f02823c311`；实现源固定在 `4047df0d4fcc2d60bd3b5c9a129f30d8c60952fe`，分支 `feature/cell-head-semantic-resolver-20261230-b949`。本轮新增一个有界、独立版本的语义记录和解析入口，接入现有真实 artifact writer、签名 CURRENT、独立 selection、bundle CAS、已发布 head 及 SharedEncoder 批次。没有安装 CLI provider，没有生成生产授权，也没有修改 Cargo、Cargo.lock 或 Bazel 元数据。

**19 个必要回归已经写入，尚未运行 Rust。** 当前云执行器没有 cargo、rustc、rustfmt 或 just；原生验证继续由既有唯一 Mac 队列安排。这里的源提交、全文读回和静态检查不计为训练、实验成功或 native 测试通过。数字 head、Echo encoder、组件小载荷和签名密钥都是明确的测试夹具，不代表用户数据、生产模型或新的权威证据。

## 原缺口与最小接通

现有 `CellHeadLearningDeclarationV1` 只是可构造的数字 DTO；非零 `semantic_owner_record_digest` 不能证明语义或来源授权。`CellParameterBundleV1` 原格式绑定组成部件和 lineage，没有 ordered action rows、projection、normalization 或 target units。`LoadedPublishedCellHeadV1::declaration()` 则保留产生当前后继 head 的**旧**声明，不能直接当作下一次重新锚定的当前契约。

新增的代码职责：

| 文件 | 职责 |
|---|---|
| `hepta-agentd/src/cell_head_semantics.rs` | 独立 schema、固定数字 profile、错误类型和最小导出 |
| `hepta-agentd/src/cell_head_semantic_record.rs` | 有界 canonical JSON、真实 bundle/component/head 读回、精确 contract 和 manifest 绑定 |
| `hepta-agentd/src/cell_head_semantic_owner.rs` | 明确声明、真实发布、独立选择后的冷载和每次使用复验 |
| `hepta-agentd/src/cell_head_publication.rs` | 提取 crate 内部的 current-head 消费函数；旧 predict 沿同一缓存关闭和 owner 复验逻辑执行 |
| `hepta-agentd/src/lib.rs` | 只导出以上公开入口 |

首版只支持完整、原序的 SharedEncoder 输出直接送入 head：不取子集、不重排、不应用隐藏 adapter 变换，raw Q24 保持原值。one-hot 标签使用被选择动作的 $2^{24}$，其余动作行为零。特征宽度最多 64、动作最多 16、记录最多 16 KiB。入口在读取记录载荷前检查 schema、kind 和 16 KiB 上界。

`cell_head_direct_q24_contract_v1` 是纯数字构造器，**不授予语义或来源权限**。要发布记录，当前 head 的既有声明必须已经具有同一 encoder、feature schema、normalization、target units、objective、feature width 和 ordered action IDs。未知旧含义、任意旧 digest 或动作顺序变化会拒绝，不能借本入口补贴新含义。这里完全没有读取 `activation_index`。

## 当前 head、bundle 与下一次学习契约

记录正文完整绑定 publisher、bundle ID/digest/scope/CAS head/generation、Cell ID、当前 head 的 artifact ID/content/full-manifest/numeric digest/generation、encoder、feature width、动作的原序列表、lambda 和完整 contract digest。

bundle 的组成版本计数与 numeric head 的代际是不同计数器，首版不把两者相等当作前提。记录分别保留它们。新契约只从实际当前 head 导出：

```text
contract.generation = current_head.generation
prior = AnchoredHeadPriorV1::from_cell_head(current_head, ordered_action_ids, lambda)
declaration.source_head_digest = current_head.head_digest
declaration.semantic_owner_record_digest = digest(exact canonical record bytes)
```

prior 从当前 head 的 action weights 与 bias 提取。原 prior digest 对动作含义采用稳定排序；本记录和 contract 另行保留实际 ordered row，且新声明必须等于已发布声明的原顺序，不能用 prior 的排序性质重排数字行。

记录发布发生在 head 已真实发布之后，因此不存在“当前 head payload 必须事先包含新记录 digest”的循环。后续新 head 由该新声明生成，才将该记录 digest 纳入其 payload/lineage。旧统计保持原 contract；不能更改 generation 后重新入账。回归用同一份旧统计直接尝试新声明，要求 `ContractMismatch`；随后只用真实新批次构造新的夹具行。

该入口表示**以当前 head 开始一次新的锚定**。对于既存固定锚点 campaign，原 contract/prior/window 必须继续通过既有 campaign 接口维护；不能拿新声明重贴旧 retained window 或旧 campaign 统计。冷载 campaign numeric head 也不意味着恢复其训练窗口。

## 真实 owner 与各类权限的边界

1. `PreparedCellHeadSemanticRecordV1::declare` 读取真正的已发布 head；读取 host 指定的当前 bundle CAS；逐一用实际 artifact owner 的 full V2 CURRENT 检查 bundle 中 base、adapter 和 head 的完整 CAS 引用。bundle 中只有一个非零引用并不够。
2. 发布必须由调用方提供真实 writer admission 和 signed CURRENT 请求。发布前再次读取当前绑定，再复用 `LearningArtifactOwnerService::publish`。不创建 writer/selector 密钥、许可或 Ready 状态。
3. 语义记录本身是独立 `Parameters` metadata schema，未声称可执行。`predecessor_ids` 必须为空：现有 V2 predecessor 表示同 kind/objective 的版本祖先，不是异构组件依赖或 neural-circuit 边。组件引用的当前性通过显式真实 owner 复验，不用伪造版本边表达。
4. `LoadedCellHeadSemanticRecordV1::load` 要求外部独立 selector 的真实签名。selection 的 V1 manifest 投影、同一 CURRENT receipt 和 full V2 manifest 必须一致，然后经现有 pinned V2 loader 读取 exact bytes。
5. `declaration_for_features` 每次检查新的 selection/current view、精确 manifest/owner trust/storage binding、原 bundle CAS/作用域、真实 current head/prior、所有组件及实际 SharedEncoder 批次的 encoder/generation/Cell/width。失败关闭该 resolver，必须明确重新加载。
6. 撤回与到期拒绝当前使用；真实历史 publication ACK 仍可通过 owner 原接口核对。写入结果未知时，调用者必须保留原 request 去查 ACK，不能当成未写或重新训练。

**selection 只授权精确内容加载。** 它不证明声明的语义正确，不授予训练、source use、采用、激活或收益权限。语义仍由宿主指定的记录发布者明确声明；真实学习 owner 的 parameter scope、来源 Store/Replay 许可、原终态绑定、独立评价和最终采用门必须另行满足。

bundle owner 仍是现有**进程内 CAS 对象**，可 Clone；本入口不发明 durable bundle owner、唯一 writer 身份或分布式 currentness 证明。宿主必须传入其实际 live owner，并管理跨 owner 最终效果边界。读操作没有全局锁。SharedEncoder 的真实 driver 与 encoder artifact 的执行绑定也仍由现有宿主/worker 和 FinalUse 合同负责；这里检查真实 typed batch 与明确 profile，不从 content digest 推断执行算法。

selection verifier 同样由可信宿主提供当前配置。它不是在线配置获取器；传入改变后的 trust 会关闭旧 resolver，撤销后的冷载会拒绝。调用方若持续提供陈旧 trust，这个库不会凭空知道外部撤销。

## 必要回归源码

测试入口为 `codex-rs/hepta-agentd/tests/cell_head_semantics.rs`；独立的 permission/binding 测试和四个复用/新增 support 模块均位于 tests 下，生产模块中没有 test-only helper。共 19 个 `#[test]`：

| 范围 | 实际控制 |
|---|---|
| 当前契约 | current head generation/prior；旧统计 digest 不变且被新契约拒绝 |
| 语义保留 | ordered rows 反序拒绝；legacy arbitrary profile 拒绝 |
| 后继 | 真正发布 generation 9 head、推进 bundle CAS、拒绝旧记录、发布/选择新记录并重新计算 prior |
| 冷载 | 关闭并重开实际 artifact owner；bundle 明确保留同一进程对象 |
| 独立选择 | 真实签名成功；无效签名不能以 publication ACK 代替 |
| selection 生命周期 | 到期、改变后的撤销 trust、撤销后的冷载和 cache closed |
| 撤回 | 实际 dataset withdrawal 拒绝使用，同时历史 ACK 仍存在 |
| manifest 生命周期 | manifest 过期，即使 selection 尚未过期也拒绝 |
| 实际 batch | 通过真实 SharedEncoder owner 产生错误 generation、encoder、Cell 或 width 的批次并拒绝 |
| bundle 内容 | 合法 CAS 推进使旧记录失效；合法 CAS 内的错误 component pin 被 full owner 读回拒绝 |
| scope | 另一合法 bundle scope 不能满足原记录 |
| 内容边界 | 真正发布并选择的错误 generation、未知字段、重复字段、非 canonical 内容、超界载荷不能取得语义 capability |
| 正确签名但错误含义 | 经真实签名的新 manifest 不能改变 record normalization |
| 原 owner generation | 旧 owner 的新代请求在 driver 前拒绝；新 owner 真实调用 driver 后才生成匹配 batch |
| lambda pin | 越界 lambda、与当前 prior 不一致的 solver lambda、替换 wire lambda 拒绝；合法新声明另有新 pin |
| selector 轮换 | 新 trust 需要重新签名冷载，不继承旧 resolver |
| CURRENT 变更 | registry 实际 append 后，旧 selection 拒绝，新的当前选择才能重新加载 |
| 完整 manifest 失效 | 载入后 base/adapter/head/semantic 四个 manifest body 分别缺失，均关闭使用 |
| 磁盘 payload 替换 | 冷载失败；原 immutable cache 不能换入新含义，其他 current/permission 检查不省略 |

这些控制未运行，不能从测试源码数量推断通过率。生产 batch/adoption、selector 轮换及 immutable-cache 的精确边界见同目录 `GENERATION_AND_CACHE_AUDIT_ZH.md`。没有调用新四 seed 拟合；原未知云 request 没有重投。

## 源核对和后续验证

实现提交的 11 个源文件已完成 11/11 全文远端读回和 11/11 本地 Git blob 一致性核对。静态 `git diff --no-index --check base work` 没有 whitespace 诊断；exit 1 是有差异的 no-index diff，不写成 native test success。每个阶段保持独立小提交。

待既有 Mac 队列对统一源执行：

```text
just test -p codex-hepta-agentd --test cell_head_semantics
just test -p codex-hepta-agentd --test cell_head_publication
just test -p codex-hepta-agentd --test cell_head_campaign_publication
just test -p codex-hepta-agentd --test cell_head_native_trajectory
just fix -p codex-hepta-agentd
just fmt
```

依照当前 AGENTS，先在固定测试源执行必要测试，再运行最终 fix/fmt，之后不重跑测试。若最终 fix/fmt 修改源码，分别记录实际测试 SHA 与最终源码 SHA；不把原测试结果自动归属到未测试的后继源码。本轮无依赖变化，不要求重新生成 Cargo 或 Bazel 锁；前一 Native Replay 内部依赖边的锁更新仍按原队列安排。

当前可接入的是明确配置的真实宿主调用：已有 published head 和 live bundle → 声明并发布记录 → 外部 selector 指定 exact record → 实际批次解析成数字声明 → 现有来源/学习 owner 校验后才允许下一步。普通 CLI 的 provider 安装、来源标签与业务 action 含义、独立 evaluation、active-head adoption 仍不能由这个记录替代。细化源 pin、测试名、状态及命令见同目录 `SOURCE_SCOPE.json`。
