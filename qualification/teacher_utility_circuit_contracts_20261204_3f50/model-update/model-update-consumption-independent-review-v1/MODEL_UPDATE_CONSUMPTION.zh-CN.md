# ModelUpdate 消费链独立审查：准入、原始拟合与历史结果

## 1. 结论与实际阅读范围

当前 Q3 消费端具有明确且有实际 caller 的许可检查链：真实 private observation 与当前 Memory Replay 形成有限样本；真实训练 journal 的 `admit` 读取来源和 ModelUpdate；移动式 permit 的 `run` 再读两者并要求与已持久 admission 完全一致，然后进入原数值 learner，最后持久化真实 completion。此链没有把 teacher FinalUse、Replay、preview、候选文件或完成 receipt 直接当成模型采用权。

没有在本次读到的消费代码中发现违背其已声明 start-admission 合同的新确定缺陷。这个结论具有明确边界：**它不是跨 Memory 与 ModelUpdate owner 的原子授权快照，也不是整个拟合期间一直持有撤回栅栏。** 原 `CellHeadTrainingAuthorizationOwnerV1` 文档已经逐句说明：顺序读取不是跨 owner 的原子撤回事务，读取之后授权可以变化，已经开始的拟合仍须保留历史事实，后续 artifact use 必须经过 host 的当前 withdrawal/adoption 检查。[S1]

本审查独立绑定 24 个实际源文件、391,904 字节到 Q3 的 10,337 项输入映射。完整映射逻辑摘要为 `6d8ff1fb6bcc2399fc290a8a98d0620e881df517fccf429c658866d9b174adba`，gzip SHA256 为 `4d6929c1ad09b9219c59614137c9114909d54567a5696c99513bda7d59b47ffb`。逐文件原物理路径、SHA256、Git blob、mode、大小和全文/分段阅读范围均在 `SOURCE_IDENTITIES.json`；每份 reviewed body 已精确复制到本审查 `source/`。读取并核验整个 metadata 表不等于重新读取全部 10,337 个物理正文。

同时全文读了 root 的 `MODEL_UPDATE_ISSUER_AND_TRUST.zh-CN.md`（16,077 B，SHA256 `8700887003aab21b15c5eefd042efa27a2e03bcd1a88eb69817c34963bf1c686`），独立重算它声明的 25 个正文、587,989 字节身份，全部等于当前映射。这里不冒称自己又全文审过 root 的全部 25 个文件；本人的语义阅读范围单列。

本轮没有执行项目代码、Cargo、rustfmt、Rust 测试、HIA、模型、训练或新的算术检查；没有签发/撤销 lease，没有读取密钥或修改 production source。旧 Worker、Stage A 或 D 的通过结果不继承为当前 Q3 native 资格。

## 2. 真实调用顺序与每一步能证明的事实

| 阶段 | 实际入口 | 本阶段的作用与权限边界 |
|---|---|---|
| 来源生产与读取 | `NativeObservedTurnV1::save_plain_for_replay`、`NativeStoredPlainTurnV1::admit_replay`、`NativePreTargetCellInputV1::read_action_sample` | 真实 live observation 显式保存；实际 Memory owner 返回当前 purpose-bound Replay；每次后续 sample read 再验证。保存和保留对象都不签发 Replay 或 ModelUpdate。 |
| 有限材料 | `NativeTurnObservationOwnerV1::prepare_finite_training_material` | 从原 pre-send 的 private input 与实际 teacher action 组成 one-hot 样本，训练/retention 两组非空、总数不超过 32，并绑定真实 parent/profile/consumer/source cut。 |
| 意图预览 | `NativeFiniteTrainingExecutorV1::prepare` → `journal.preview` | 使用 host 交入的原 journal/witness 和只读 verifier，重建完整实际 learner 输入及预期 lease binding；preview 不创建权限、admission 或 fit。原 journal 的打开、header 初始化和文件锁属于独立存储操作，不能把此处无 admission 误称成整个准备过程从不发生 I/O。 |
| 第一次 current 检查 | `journal.admit` | 从实际 learner 重建 preview，先读 source、再读 ModelUpdate，校验 owner、授权 ID、完整 use digest 和 frontier，随后持久化 admission。 |
| 原始准入 | `Store::persist` → `AdmittedUnknown` | 原文件追加、同步与独立 witness CAS 完成后，返回唯一 live permit。该 permit 不可 Clone/Serialize，不可由冷文件恢复。 |
| 第二次 current 检查 | `permit.run` | 再顺序读取两类授权，要求返回值精确等于 admission 所记录的值；变化、撤回或不可用则在 `learner.propose` 前返回。 |
| 原始拟合与保持 | `CellHeadUpdateLearnerV1::propose` | 进入原 legacy/dual 拟合、量化候选与实际 retention。进入 fit、得到数值 proposal、得到最终 Candidate 是三个不同事件。 |
| 完成落盘 | `completion::validate`、`dual_completion::decode`、`Store::persist` | 验证原 request/预算/冻结参数与 artifact；dual 分支重新验证受预算约束的历史整数证书。只有真实结果通过编码/回读一致性及持久化后才成为 Completed。 |
| 查询与冷恢复 | `readback`、`recover`、`readback_dual_evidence` | 返回原历史或保持拒绝；不签发 permit、不重新 fit、不恢复当前使用权。 |
| 候选导出 | `read_ordered_candidate_export` | 从原 journal 与当前显式 profile 读出历史 Candidate 的有界完整 parent/candidate 材料；输出仍为 `DENY_ALL`，不是签名、当前采用权或跨库训练证明。 |

实际路径见 [S2]–[S9]。`prepare` 与 `admit` 分开很关键：外部行政 owner 可以先查看完整待批准意图；拥有 preview 的请求者仍不能替代 `admit` 所需要的真实 authorization adapter。

## 3. 精确的权限绑定，没有把 profile 名字当成 grant

`required_binding` 将 training owner、agent/cell/run、principal、workspace、完整 parent artifact、finite profile、数值 binding 与 numerical recipe 纳入 scope，payload 使用 `preview.use_digest()`。该 use digest 来自原 owner 六元身份和完整 canonical request、parent、binding、supervision、dataset observations 及相应 plan。不是只绑定一个任意 dataset hash 或字符串标签。[S2][S10]

legacy 和 dual 使用封闭的不同 scope domain / operation：`cell.action-only.fit.v1` 与 `cell.action-only.dual-fit.v1`。destination 都固定为 `hepta-neuron.cell-head-training`；相同 destination 不使两种用途互换。实际 `read_model` 还验证 verifier owner、payload、operation、destination 和 numerical-input recipe。[S2]

读取过程是：读 frontier，读精确 lease ID，检查 store revision、authority epoch 和 binding，调用 `verify_use`，再用 `with_verified_use(token, expected, || ())` 检查当前有效性，最后要求 frontier 前后相等。实际 clock 每次检查；稳定 authorization digest 绑定实际 owner/lease 内容而不纳入读取时刻，因此同一有效授权不因相隔一个毫秒就变成不同权限。这里没有行政 `put_lease` 或签名私钥。

`AuthorityLeaseVerifier` 是原行政 registry 的只读句柄，不是新 issuer。它产生的 live token 不能由 JSON 构造；但 **generic journal 的 `CellHeadTrainingAuthorizationOwnerV1` trait 本身是受信 host 扩展接口**。实现该 trait 的 host 必须真实读取权威 owner；journal 不能仅凭某个外部 trait 实现返回的结构体，证明跨机器 issuer 的真实性。当前 Worker adapter 有实际 Registry/Memory 调用，不能把 generic 接口的存在描述成对任意敌对 host 的认证。[S1][S2][S11]

Memory 侧同样要区分两件事。`read_current_sources` 会逐行实际重验 Replay，重建包含具体 policy、source、pre-target row 和 observation 的 cut；其 revision 是本组观察所得的值，不是所有 Memory 政策的事务 checkpoint。多个 source policy 的顺序读取也没有被文档宣称成一个全局原子快照。原 private `NativePlainTurnReplayV1` 只有现场构造和每次读取校验；`retained_cell_source()` 的元数据不是新许可。[S3][S8]

## 4. “入口再检查”与“不可逆边界”是不同合同

### 4.1 已有原语实际区别

`AuthorityLeaseVerifier::with_verified_use` 先在 registry 内检查 token/时间/撤回，再释放 owner mutex 执行 consumer。实际 Worker 传入的是空 callback `|| ()`，没有把数值计算包进去。`with_dispatch_boundary` 则把一个有界本地 callback 放在原 owner mutex 持有期间；文档禁止用它容纳远程等待、长计算或未知结果对账。原测试定义也分别覆盖 callback 中可撤回与 dispatch 序列化的区别。[S11]

FinalUse 另外有实际 nonce 消费和 active-dispatch/effect 生命周期；其 guard 参与撤回提交。该协议不能因为名字也含 `with_verified_use` 就被自动继承到 ModelUpdate。训练路径没有调用这套 FinalUse effect guard。[S12]

### 4.2 当前能证明和不能证明的时间顺序

真实 `run` 中存在以下允许的顺序：source read 成功 → ModelUpdate read 成功 → 其它线程提交随后撤回 → `learner.propose` 开始。也可能在拟合或 completion I/O 期间发生撤回。这是从实际调用序列得到的可发生交错，不是一次攻击复现。

当前原 trait 明确选择 start-admission 合同，并承认读取后授权可变。因此不能仅凭上述交错，把已有实现宣布为违反其自述合同。两轮读取也不能被升级成以下更强主张：

- 曾存在一个同时覆盖全部 source 与 ModelUpdate 的公共原子时刻。
- 撤回 API 一旦返回，此前已准入的数值运算就必然没有开始、立刻停止或被抹除。
- 拟合完成时仍有当前 source/model-use/采用许可。

若新的产品合同要求“撤回完成后不得再越过数值启动点”，需要在真实不可逆启动处增加可证明的权威 fence/dispatch 意图，或改为明确可持久化的受控启动授权。只把现有空 `with_verified_use` 换名，或在远处再检查一次 bool，都不能实现该合同。也不应把 registry mutex 持有到 Memory await、完整 solver 或磁盘恢复结束。跨两个独立 owner 的全有或全无语义还需单独协议；本报告不提出未接实际 caller 的新 issuer，也不改现有合同。[S1][S4][S11]

## 5. Unknown、一次性与撤回后历史

原 store 持有真实文件锁，边界是 host 交入的同一个原文件和 witness。`persist` 在写入前把自己置为不健康，核原长度、追加完整 frame、同步、推进 witness，成功后才恢复健康。任一步不确定都不能被当成“没发生”，恢复必须核原文件链与 witness。最多两个受限 frame 的状态机是 Empty → AdmittedUnknown → Completed。[S5]

`AdmittedUnknown` 不等于“已经 fit”，也不等于“肯定没有 fit”：它可以来自第二轮权限拒绝，也可以来自数值计算已经发生而完成写入未能确认。没有 live permit 时，冷恢复只返回事实，不能再调用 fitter补齐。若 host 决定新开一次明确的新 attempt，必须重新提供当前权限和预算，保留原 Unknown；不能将其伪装成第一次执行的恢复。

去重范围同样是具体的：同一 journal 的 preview/admit 会拒绝已经准入的原 attempt；同一 learner 的 request fingerprint 与结果防止对同一对象无意重复执行。库要求 host 把 attempt ID 路由到唯一 original file / witness。这不是全主机任意新建文件之间的全局唯一性服务。新建两份自称相同 original 的文件不满足该 host 前提；报告不能拿本地 Rust 借用或一个 lease ID 来证明跨文件全局去重。[S4][S5][S6]

已完成后发生撤回，`readback` 仍返回原 completion；其含义是历史读取，不是继续训练、部署或采用。导出模块也不会清除已发生的参数信息，更不能声称撤回已使权重中所有旧数据影响消失。

## 6. Candidate 与数值证据的真实界限

普通 completion 编码将 Candidate 与实际 artifact 配对，重新核完整 request、dataset、parent、候选 generation、预算、改变参数列表以及冻结的 value/uncertainty 行和 threshold。NoUpdate 或错误只能携带 `artifact: None`。进入过拟合、后续 retention 被拒绝的数值 proposal 不会因此被改标为 Candidate。[S6][S7]

dual completion 可以保存后来被 retention/deadline 拒绝的数值证据。它私下重建 canonical historical rows 与完整 dual plan，重新计算实际整数 statistics/gap/product counts，核对应 candidate 参数、上下文、plan、cost 和 quantization 域；返回历史标量和 certificate，不创建 live `SharedFeatureBatchV1`、新 learner 或 permit，也不再次执行 FP 拟合。保留的 FP diagnostics 与 elapsed 字段是历史观察，不能被冷 readback 宣称成新实测。[S7]

`native_cell_candidate_export` 要求原 journal 的真实 Completed Candidate，与同 journal 的 dual evidence/proposed artifact 相等，ordered64 profile、parent、完整 actions、encoder、generation、冻结行等均对应。Empty 和 Unknown 分别返回相应状态；NoUpdate/error 只返回历史 completion，不能进入 Candidate export。导出 wire 是受限数据副本，全部 authority 仍 `DENY_ALL`。这个局部模块不证明 Chain 已采用、当前 Memory 同意、模型可获奖励或外部 verifier已验证原 producer 执行。[S9]

成本也有界限：源码把授权读取、完整材料验证、分配、journal I/O、witness 和 host 硬时限列为 enclosing host 的责任，不能把 fitter 内的数值 receipt 冒充整个训练请求的完整计费。[S4]

## 7. 实际测试定义支持哪些分界

本审完整阅读两个 Worker helper 测试文件和其真实 fixture，未执行。它们由原 transport fixture 调用，不把 helper 数量当 test PASS 数量。

| 源码中的控制 | 实际检查的分界 |
|---|---|
| 缺 ModelUpdate、错误 purpose、legacy grant 请求 dual | 使用真实 registry；无 admission/completion 追加，原字节不变。 |
| witness 已提交 admission 后暂停 ACK，再撤回 model/source | 原第二轮读取拒绝；保持 AdmittedUnknown；随后冷读相同历史，没有替代 permit。 |
| 取消一次 `wait` future | 原 handle 仍拥有任务，容量保持占用；不能把 wait 超时当原 fit 不存在。 |
| 完整成功、同 request query、wrong budget query | 实际 Candidate 和参数变化/冻结行/retention 被检查；同 query 不产生新 append；请求变化拒绝。 |
| completion 后撤回并冷开 | 原 completion 与 dual evidence 保持相同；重新 prepare 同 attempt 被拒绝。 |

`prepared.calls` 是 fixture 包装的 **独立 witness `compare_and_swap` 成功次数**：0/1/2 对应未写 admission、只提交 admission、两次原始历史提交。它不是 solver 调用计数。前置撤回案例“不进入拟合”的依据是实际 `run` 的控制流加上失败状态，而不是把这个计数器重新解释成 fitter counter。

fixture 使用真实 `AuthorityLeaseRegistry::open_state_dir_with_trust`、测试 clock、独立文件 frontier 与原 witness；测试 administrator 直接 `put_lease`。文件自身明确不是 production issuer。测试时钟固定为 2,000，fixture frontier 的 Mutex/CAS 服务于测试，不能据此宣称线上 protected clock、跨进程 CAS 服务、私钥 custody 或生产签发政策已完成部署。[S13]

## 8. root issuer / trust 报告的独立复核

### 8.1 FinalUse compatibility 缺口成立，范围必须准确

实际 `UnixFinalUseAuthorizer::from_config` 调用 `FinalUseAuthority::open_state_dir`；后者进入 `SystemAuthorityClock` 路径并设置 `frontier_store: None`。其文档明确不构成 production trust composition。`open_state_dir_with_trust` 和 `open_state_dir_with_issuer_keys` 已存在，分别要求 protected time / 外部 frontier，后者还绑定有界 issuer key ring。[S12][S14]

`FinalUseRevocationFeedVerifier::open_authority_from_feed` 也用 compatibility constructor。它验证 signed feed 与 fresh head，并核实际 head相等；这一事实不能自动提供 protected time 或独立 rollback frontier。实际 peer/process pin 与私有文件安全检查也属于其它边界，不能代替这些外部对象。

这证明的是 **已读具体配置入口尚未接入相应强信任组合**，不是发生过攻击、不是强构造器不存在，也不是整个仓库/部署没有其它正确路径。签发者和 consumer 本来就是不同角色；这里不创建替代签发器。

### 8.2 已提出并接受的文档纠正

root 原稿 §6.1 曾直述“当前 Worker CLI 缺少 … 安装路径”。本审指出，本轮 25 正文限定阅读并未完整覆盖所有 CLI/bootstrap；若无另附完整入口证据，不能把已定位消费链或字面搜索当成这一完备阴性证明。

root 保留原稿，并在 `MODEL_UPDATE_ISSUER_AND_TRUST_V3.zh-CN.md`（16,294 B，SHA256 `02dda434ec51dba88335bc61113926590af8a660b6efca03e34ec9a1d44e804c`）只修改该段：改为本次尚未确认完整安装链，明确 25 正文不能证明所有 CLI/bootstrap没有路径，另把跨进程 owner 接线锚定冻结的 L2 设计。`REPORT_SCOPE_CORRECTION_V3.patch` 保留原/新差异。本审接受这个限定，不要求重做已完成扫描。

root 的 55 秒字面扫描仍是原 FAILED；后续独立 namespace 观察单独 exit 0。已输出的 63 命中可作定位，8 个定义/文档、54 个已核 cfg(test) 和一个未分类 nonce 模块不能升级成全局 issuer absence。本人未重新读取全部 6,580 个 Rust 正文；本审依赖 root 明示的定位范围，并只对实际消费端与构造器给独立源码结论。

## 9. 可以关闭与仍需真实实施的事项

可以关闭本轮源码审查项：精确 profile/use binding、两轮 current 消费、Unknown/原 journal 生命周期、retention 后 Candidate 关系、冷历史不 mint live capability，以及具体 compatibility constructor 的范围判断。没有新增 native 结果。

仍需真实 owner/caller 才能关闭的事项是：受信生产授权政策如何生成该 exact lease；原 attempt 如何唯一映射到真实持久文件及独立 witness；真实 Memory/teacher producer 与 verifier 如何安装到 host；protected clock/frontier 的部署与不一致恢复；候选采用前的当前 parent/source/model-policy 及独立质量检查。若希望改变 start-admission 为更强的撤回/dispatch 合同，应单独设计并审核，而不能将其默认为当前代码已经实现。

## 源码锚点

所有路径都位于本目录 `source/`；完整原路径和精确身份在 `SOURCE_IDENTITIES.json`。

- **[S1]** `codex-rs/hepta-neuron/src/cell_head_training_types.rs`，127–151：受信 host adapter、start admission、顺序非原子与后续采用义务。
- **[S2]** `codex-rs/hepta-infer-worker-host/src/native_cell_training_authorization.rs` 全文；`native_cell_training_dual.rs` 全文：scope/use/用途分派与实际 verifier读取。
- **[S3]** 同 Worker `native_cell_training.rs`，162 起材料准备、354 起逐 source读取、423 起实际重读。
- **[S4]** Neuron `cell_head_training.rs` 全文，尤其 107–244：preview、admit、run与完成；文件开头明确唯一 original file/witness host前提。
- **[S5]** Neuron `cell_head_training_storage.rs` 全文，尤其 90 起 recovery、177 起 persist。
- **[S6]** Neuron `cell_head_update.rs` 全文；`cell_head_training_completion.rs` 全文：原 proposal、retention、结果与 artifact关系。
- **[S7]** Neuron `cell_head_training_material.rs`、`cell_head_training_dual_material.rs`、`cell_head_training_dual_completion.rs` 全文：canonical历史材料和证书复核，不反序列化 live batch。
- **[S8]** Worker `native_plain_replay.rs`、`native_cell_sample.rs` 全文；`native_cell_input.rs` 1–220：实际 Replay、private pre-target、target绑定。
- **[S9]** Worker `native_cell_candidate_export.rs` 全文；`native_cell_training_owner.rs` 全文：实际原 journal读取、双任务与共享slot。
- **[S10]** Neuron `cell_head_training_codec.rs` 1–380，尤其 200 起 `use_digest_for_profile`、294 起 `validate_auth`。
- **[S11]** Contracts `authority_lease.rs` 1–912与1330–1425，尤其 670–751：当前校验、普通回调与dispatch锁边界。
- **[S12]** Contracts `final_use.rs` 330–475与655–825：兼容/强构造器、effect/dispatch区别；`final_use_control.rs` 555–615：signed feed bootstrap。
- **[S13]** Worker `native_cell_training_tests.rs`、`native_cell_training_dual_tests.rs`、`native_cell_training_test_support.rs` 全文：真实 fixture 与尚未在本审执行的断言。
- **[S14]** Worker `final_use_authorizer.rs` 70–180：实际 config/from_config及调用的构造器。
