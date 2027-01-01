# Chain 660 固定来源：18 个未知参数、13 项开放义务与工程续接

## 结论与本次范围

固定仓库为 `TrillionniumFoundation/Trillionnium-Chain`，固定提交为 `660e56ddb933c9a30740599d86ea932d07dc6f5e`。本次找到了“18 未知参数 / 13 证明义务”的真实登记：`config/pon/joint-consensus-qualification-v1.json`。18 个值全部仍为 `null`，13 个义务全部仍为 `open`；登记的 `qualification=HOLD_NO_GO`、`production_activation=false`、`security_probability_calibrated=false`、`actual_lifetime_failure_bound=null` 均未改变。它声明的来源范围是 `listed-files-only-not-build-or-runtime-closure`，不能据此把固定源码目录变成已完成的运行资格。[固定登记](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon/joint-consensus-qualification-v1.json)

可以在现有源码上给出的新增结论，是一个**局部资源准入状态守恒证明**和帧读取的**成功条件边界**。它们不闭合联合登记中的端到端交付、概率安全、生产启用或原生完整链义务。当前 `consensus-mainline.json` 仍将 `pon-nakamoto-v1` 列作开发目标，`active_consensus_implementation=null`、`runtime_implemented=false`、`work_profile_qualified=false`；这与存在可读的 Rust 开发组件并不矛盾。[主线声明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/consensus-mainline.json)

另有一项需要保留的证据问题：当前固定提交中的旧 v3 `qualification/20.log` 实际 SHA256 与同包 manifest 所列摘要不一致。两种读取运输给出同一正文。不能更改旧 manifest 来把它补成通过，也不能把该旧日志当作当前六个 admission 单测的合格原件。

本次仅做 Git 固定来源读取、字节身份核对和源码推导；没有导入目标、执行测试、运行 Cargo/模型/host/CI，未修改 Git、主 Page 或原 evidence。受限研究条目只登记原名称和原状态，没有沿其数学基础、成本困难性或攻击研究继续。

## 1. 真实名称与计数边界

来源链为初始三个固定文件 → README 明确引用的开发计划 → 开发计划 13939–13949 行的 joint qualification 来源 → 独立机器登记。计划原文明确写出“18 unknown joint environment inputs and 13 open proof obligations”，并同时保留 HOLD_NO_GO；这不是从当前测试数或文档章节数反推的清单。[计划固定段](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md#L13939-L13949)

### 18 个未知参数

以下都是原机器字段名；每个当前值都为 null。

- clocks.activation_confirmation_and_recovery_clock_coverage
- clocks.wall_clock_skew_and_drift_bound
- clocks.wall_to_monotonic_to_model_clock_mapping
- delivery.availability_queue_verification_and_state_service_capacity
- delivery.complete_validated_eligible_delivery_delay
- delivery.stale_parent_and_retention_bounds
- lifetime.analysis_horizon_and_adaptive_start_budget
- lifetime.initial_private_inventory_bound
- lifetime.joint_bad_environment_and_cryptographic_failure_budget
- participation.adversarial_complete_credit_upper_tail
- participation.bootstrap_currentness_and_entry_debt_bound
- participation.qualified_honest_production_lower_tail
- participation.variation_window_and_churn_bound
- resources.all_algorithm_classical_cost_lower_envelope
- resources.all_algorithm_quantum_cost_lower_envelope
- resources.cross_fork_batch_cache_and_unpublished_work_composition
- resources.joint_initial_help_preprocessing_and_residual_state_bound
- resources.physical_resource_unit_and_scalarization

这里列名称只为避免遗漏或混名。受限项目保持 null，没有提出估值、算法、校准或替代证明。

### 13 项开放义务

以下全部保存为 open：

```text
adversarial-credit-tail
all-legal-resource-cost
chain-growth
chain-quality
common-prefix
complete-delivery
dynamic-participation
honest-progress-tail
joint-initial-state
lifetime-composition
mixed-resource-calibration
native-to-model
time-target-credit
```

它们不同于下面四组真实存在的清单：

- `pon-nakamoto-v1.json.required_consensus_parameters` 有 16 项配置名称。
- 同文件 `module_targets` 有 18 个 M00–M17 模块目标。
- `invariants-v2.json` 有 21 条工程 invariant 登记。
- `SECURITY_ACCEPTANCE.md` 的 A01–A13 是 13 行整改/验收要求，不能替换上述 13 个 joint obligation ID。

这些计数只用于来源解释，不互相替代通过状态。[目标配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon-nakamoto-v1.json)；[工程 invariant](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon/invariants-v2.json)；[验收要求](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/protocol/pon-nakamoto-v1/SECURITY_ACCEPTANCE.md)

## 2. 现有资源准入组件可以严格证明什么

完整语义读取的当前源码为 `trillionnium/crates/trnm-transport/src/proof_admission.rs`，9,208 B，SHA256 `0b1e848c410be79e6cacf297099757de42e7d21ac92d7e11c4ccfcf3b60e81e3`。它用一个 Mutex 管理 public/recovery 计数、peer 计数、按 lane+digest 区分的 active 集合、generation 与 stopped 状态；Permit 字段私有且没有 Clone。[当前组件](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-transport/src/proof_admission.rs)

### 条件与不变量

设 L 为已经成功返回、尚未执行 Drop 的 Permit 集合；被遗忘但尚未 Drop 的 Permit 仍属于 L。前提是通过该安全 API 使用私有状态，不伪造/复制 Permit；正常状态转移完成，不把分配器中途失败、内存破坏或人为修改私有字段混入此证明。

成立的不变量为：

```math
P=|L_{public}|\le 3,\qquad R=|L_{recovery}|\le 1.
```

```math
P_u=|\{p\in L_{public}:peer(p)=u\}|\le2,
\qquad |active|=P+R\le4.
```

active 恰好保存所有 live Permit 的 `(recovery,digest)` 键，每个键唯一；peer map 只保存正的 public 计数，因此其键数最多为 3。这个上界对匿名 peer 标识变化仍是全局计数上界，但不是独立身份或服务公平性证明。

### 逐转移证明

1. **初始化。** Default 状态的所有计数、map 和集合为空，不变量成立。
2. **拒绝。** poisoned/stopped、重复键、global/peer 满额均在任何计数修改之前返回，正常拒绝不改账。
3. **成功 acquire。** 在同一 Mutex guard 中先检查键不存在和对应容量，再插入 active，且只增加一次对应 lane 与 peer 计数。成功返回的 Permit 记住同一 state、peer、digest、lane 与 generation。因此旧不变量加一个合法元素后仍成立，且小整数不会溢出。
4. **stop/resume。** stop 先设 stopped，再 checked_add generation；不清除任何 live debit。resume 也不清账。旧 Permit 即使跨 resume 仍保留占用，且 generation 不同使其 cancelled 保持 true。
5. **generation 用尽。** checked_add 失败时保持 stopped=true，设置 generation_exhausted，后续 resume 拒绝；不会回绕而使旧 Permit 重新有效。
6. **Drop。** 一个成功创建且未复制的 Permit 最多 Drop 一次。它在同一个 state 锁内删除自己的 active 键，递减自己的 lane/peer，并在 peer 计数为零时删键。因此不扣别人的借项。成功持有后的普通 panic unwind 也由 RAII 执行该释放。
7. **泄漏。** 安全 Rust 的 forget 可令 Permit 永远不 Drop；这保留占用、损害可用性，却不突破上界。不能把 RAII 说成任何退出形态都保证回收。
8. **poison。** 新 acquire 遇 poison 拒绝、cancelled 返回 true。Drop 尝试从 poisoned mutex 回收已有计数；本证明不把“分配过程中任意 panic 后的每个中间结构仍相等”作为额外保证。

### 与真实工作之间还差什么

此证明约束的是 Permit 的存活，不自动约束任意异步子工作、外部进程、CPU、磁盘或内存。只有调用者从昂贵工作开始一直持有 Permit 到该实际工作及其所拥有后代真正结束，Permit 上界才能转成该工作数的上界。提前 Drop 后留下 detached 工作，不在已证明合同内。局部 cancelled 查询也不自动阻止调用者迟到提交效果。

当前源码有 6 个单元测试定义，包括 generation 用尽测试；定义存在不是当前原生执行通过。

## 3. 现有服务器接线：已有控制与真实边界

本次取得 `trnm-pon-node/src/ingress.rs` 全文 221,433 B，但语义审阅只覆盖 framing、serve_inner、permit/dispatch/response 生命周期选段，不声称全文独审。[固定 ingress](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-pon-node/src/ingress.rs)

### 已有的实际调用链

`serve / serve_protected / serve_authenticated / serve_authenticated_protected` 进入 `serve_inner`。该函数先检查允许的网络 profile、loopback/remote admission 条件及 host kernel parent，再创建三个 scoped worker。两条 proof handoff 使用 `sync_channel(0)`；这限制的是该显式交接点，不是系统全部队列。

在 authenticated 与 unauthenticated 两条处理分支中，`public.try_acquire` 成功后存入局部 `_permit`。它跨同步 dispatch、响应生成和当前 socket 写回保持在作用域内；错误 continue/返回也走 Drop。authenticated 分支的缓存响应和 pending/retry 分支同样在该作用域内。这里没有从已读路径看到把 Permit 单独提前释放后再继续同一同步 dispatch 的操作。

但它并不是所有入站成本的统一凭证：framing、request 解析、认证与 `protect_submit` 位于这个 acquire 之前；受保护的非 Submit 请求可以取 None。原 host kernel parent、worker 数和其他预算仍需要各自成立。不能用“3+1”替代对整服务每阶段的资源核算。

### 本地 recovery 能力并未由这个入口消费

`serve_inner` 的确调用：

```rust
let (public, _local_recovery) = bounded_ingress();
```

`_local_recovery` 在该完整文件中仅出现一次，未在此服务器分支中用于 recovery.try_acquire。于是组件“public 不能占用 recovery 账位”已经有代码；“这个服务的真实本地恢复工作已经通过该账位前进”并未由此调用链证明。此结论只限所审的 serve_inner，不推广为全仓不存在其他恢复路径，也不能忽略服务器另有控制/交接通路。

### 消息大小与 deadline 的可证明边界

`read_frame_deadline` 先读 4 字节 BE32 长度，要求 1..=2 MiB，之后才分配对应 Vec；prefix 与 body 用同一个 absolute deadline。`read_exact_deadline` 每轮读前按同一截止点设置剩余 timeout，最终再次要求当前时间仍早于截止点。对应写函数也对长度和共同 deadline 检查。

因此可以说：**正常返回成功的帧有显式 2 MiB payload 上限，而且不会因连续部分读取不断刷新成功期限。**不能说这给出了整个请求所有拷贝/解码结构的 2 MiB 总内存界，也不能说 kernel I/O 或调度在任何环境下都被精确实时终止。

### 终态回应的既有顺序

已读 authenticated 分支把取消/需要重试的 dispatch 留在原 pending nonce，回应 nonterminal；正常结果先生成 terminal reply，再调用 `Node::finish_authenticated_request`，该调用失败则发送 `AUTH_RESPONSE_NOT_COMMITTED` 的 nonterminal 回应。这里的源码顺序避免了直接把“响应提交失败”转换为 terminal 成功。

本次没有连同 store.rs 的完整持久化事务/崩溃恢复实现作独审，因此只能确认所读 caller 的分支与调用顺序。不能据此新记“真实 COMMIT、fsync、故障恢复、业务权限全部闭合”。

## 4. 保存的旧执行证据：能用什么，哪里不能跨用

旧 v3 报告指向实现提交 `242906bae4f281c738c60adbd2c053d2ded1eae5` / tree `160cc493ab4cfb7f3f8c26b2d1621691a0c49502`。报告保存 27 条命令 returncode=0、all_commands_passed=true，同时 independent_accepted=false、production_activation=false。这里转述的是已保存旧结果，不是本轮执行。[旧报告](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/evidence/pon-v3/qualification/report.json)

它记录的 admission 源 SHA 为 `7fdf20c394847f83a4036c00bbe88472b20e86854d2198510ab429729c3adebf`。从该旧实现 ref 直接取得 6,776 B 源码，摘要确实相同；该源有 5 个 admission 测试定义，没有当前的 generation_exhausted 逻辑/测试。当前源 9,208 B / `0b1e848c…` 与旧源不同。

当前固定目录中的 20.log 可读片段保留这 5 条 admission “ok”，其所属 transport suite 保存“12 passed; 0 failed”。但是它的当前整文件身份没有通过同包原 manifest：

- manifest 期望：`892525020681b1c3c392b624b03214423cd21948c4aa2d5ca42b37aa2869fcf3`
- 当前全文：216,306 B，`7db9790f51051f09fecffe0e24eb34e0ec78f3f8910f3fcfdeabf4eb4922638d`
- Git blob：`1b29b59e1272492809f65a573f0f20864fba49fa`
- GitHub UTF-8 与 base64 两种运输解码得到完全相同字节。
- 文本含 `/redacted/host-path-…`；这不是对修改者、原因或时间的认定。本次没有取得一条能把原 manifest 摘要可靠映射到当前发布衍生字节的 custody 说明。
- 同包 README 仍称 raw log 保持 runner 原字节且修改会被 hash 验证拒绝。因此本轮将它保留为**可读历史记录，原 manifest 绑定未闭合**，不自行修旧清单。

另一份 2,316 B 的 `native-components-contracts.log` 则与 manifest 的 `80c6c694f9a86a706ed1c8905910d1b999488e47fcc3ed47a351c1d88fd87fd2` 匹配，全文保存 18 个 Python contract 测试和 OK；它不包含当前六个 admission 单测，不能拿来填补上述差异。

最小证据修复是从已授权历史归档取得原摘要的准确原件，或保留旧 manifest 并提供可验证的独立发布转换链；**不允许把新摘要写回旧 manifest 来制造历史通过**。无论哪一种，当前变更源码仍需要独立的新源码绑定资格，旧结果不能继承。

## 5. 最小可落实的工程续接

### E1：先补证据身份，不扩运行

输入是当前固定 source pin、旧实现 source pin、manifest 和两个日志。当前已经完成上述只读区别。剩余工作是定位原 20.log 的合法历史原件或既有发布转换记录。接受条件是能明确区分“旧执行原件”和“当前发布副本”，而不是把两者摘要混为一个。

### E2：明确真实恢复 owner 怎样持有 local recovery 能力

先在既有本地服务装配中定位实际恢复 owner，不根据报文字段创建权限。若目标正是已读 serve_inner，则其现在没有消费该 capability；最小设计应使本地 owner 明确持有它，并共享同一组状态，不能另建一个不相关的空计数池宣称恢复被保留。具体入口仍须源码审查，当前没有提交补丁。

后继原生功能验收应覆盖：public 三个实际工作占用期间，本地恢复取得同一个 pool 的第四个 permit；第四个 public 拒绝；相同 digest 的不同 lane 不互相封锁；恢复 permit 持有至实际子工作结束；远端输入不能选 recovery lane。这里只规定验收闭集，不启动测试。

### E3：将计数守恒连接到完整生命周期

已有的五个普通 admission 测试与新增 generation 用尽测试应在未来同一固定源码资格中分别保留身份。另需用真实调用者的 owned 工作范围验证“释放 Permit 时没有仍在跑的该笔工作”。重复 stop/resume、错误返回、普通 unwind、永久 generation fence 都应保留原断言。不得把 cooperative cancelled 字段冒充强制杀进程或整个主机资源上限。

### E4：给消息/存储每个阶段单独的确定上界

现有帧上限与共享 deadline 已给出可用起点。后续可在同一实际入口补齐 prefix、body、decode、排队、state service、响应各阶段的有界预算映射，并将存储错误与未知提交结果保持为拒绝/待恢复。这是功能/状态机工作，不要求或宣称得到无条件端到端交付率。

本次没有完整读取当前 store.rs 的事务体，所以 SECURITY_ACCEPTANCE 中 disk-full、partial commit、GC 仍被活跃 fork 需要的数据、durable undo/recovery 等项目只列为真实原义务，没有生成“已解决”状态。应优先取得其明确函数及保存失败/成功原件，再选最小可执行补丁；不以路径名称补造保证。

### E5：保留 native-to-model 与 complete-delivery 的开放状态

可以把上述真实状态变量、局部线性化点和失败出口作为一个明确的工程映射输入。若还要推出全系统交付或活性结论，必须另列当前未给定的环境、服务、调度与状态持久化前提。局部池计数和 frame cap 不决定这些未知字段。受限义务继续原样 open，本报告不提供其算法或概率评估。

## 6. 对主审计的准确影响

本次增加了“18/13真实来源已定位”“资源准入局部守恒有条件成立”“既有帧成功门与服务器 permit 寿命已读”的证据；同时指出一处旧日志 manifest 绑定缺口和一个不能从组件演示外推的恢复 owner 接线边界。

不把任何 joint obligation 改成 closed，不改变原生产 blocker，不把开发组件或旧 Python/native 保存结果称为本轮生产资格。当前协议仍保持按深度/工作策略的概率确认语义；无新增 validator voting、BFT finality 或质量加权 chainwork。这里没有开展相关概率安全或困难性分析。[确认语义](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/protocol/pon-nakamoto-v1/CONSENSUS.md)

## 7. 来源与读取范围

附后的 SOURCE_INDEX 有 18 件全文取得的源/保存记录，共 2,140,526 个 UTF-8 字节；其中一件是明确旧实现 ref，其他为固定 660。**取得字节数不等于逐行语义审阅数。** 每项均列 path、ref、Git blob、长度、SHA256、固定链接与实际阅读范围。巨型开发计划、module-maturity、ingress 与 Cargo 日志均明确列为选段审阅，未声称全仓、全部 CI 或所有证明合同已审完。

STATUS_PROJECTION 仅保留登记名称/状态/资格元信息，不复制或发展受限研究内容。LOG_CUSTODY_CHECK 保留两种运输的一致与 manifest 不一致这一原观察。当前执行器 offline，本交付保存在独立私有 Page 与函数存储；没有声称另造 Library 附件或已落地本地文件。
