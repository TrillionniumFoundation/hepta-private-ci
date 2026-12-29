# Plasticity 可信宿主时钟 v2：独立只读审查

日期：2026-12-27。对象为 `plasticity-host-clock-v2.patch` 及 `clock_candidate/` 的三个实际文件。生产基础为固定 `52232ed6968dfb1ab94af122ea11f635ae7b2725`；lifetime 测试基础另叠加既有 readiness 四文件补丁。最新固定 main `16ec62b46dc8b85fab129f9babb329b6b8ca4494` 的相关 codex-rs 源没有变化。

## 结论

**v2 可以按其声明的窄范围进入项目标准 Rust 门：没有发现新增的权限放宽、请求重签、历史时间改写或生产 clock 注入接口。** 它把准入时刻从调用方提交的 `now` 改成 daemon 在每条消息出队、当前 readiness 检查之后采样的 Unix 毫秒；失败在调用 proposal/resolver/writer 之前返回。

v1 曾增加公开 `ClockUnavailable` variant。独立审查与主审都指出：这会影响下游穷尽 match，保留两方法的 `now` 形参并不能保证整个公开 enum 向后兼容。作者已在 v2 删除新增 variant，时钟失败记录内部 tracing 原因并返回既有 `Unavailable`。该兼容性问题已在本次审查的实际字节中修正。

**仍未关闭的边界是采样后的锁等待及完整事务当前性。** 参数证据解析随后仍取得 NDU 的读锁和 neuron 的互斥锁，之后还有同步验证及持久 I/O。当前代码明确没有声称最终 durable commit 瞬间的新鲜度或跨 owner 的时间/撤销原子性；不得把这次修复描述成已经关闭这些更强性质。

本审查没有改作者源码，也没有运行 Rust 测试。下面的测试条目是已读取的具体测试源码及其检查对象，执行通过与否应引用主任务的真实门记录。

## 1. 实际身份

对三个候选文件实际读取并重算 SHA-256，均与作者 v2 manifest 一致。完整结果见同目录 `PLASTICITY_CLOCK_REVIEW_SOURCE_MANIFEST.json`。

| 对象 | SHA-256 |
|---|---|
| `plasticity-host-clock-v2.patch` | `a8dc777f7b7dc3b51da50bc164e123c0c6a762b7511e7db466d40cfad4789d6f` |
| `plasticity_runtime.rs` | `5e692f2f5d3633e3ad6d2d0bc21494ba037a7a849d9ead3daca7ff559c1dc431` |
| `plasticity_runtime_lifetime_tests.rs` | `4cde715f642fa0e14b007aecd57408d12d3882e754980b472c05ec68e40ee438` |
| `plasticity_runtime_clock_tests.rs` | `a5f7d7964e1d5f5353d21e550e455b66a5a2c55ed820b15d3edb0043fd5a9042` |

runtime 原文件 SHA-256 为 `925e2fc780b4dc7ba6b5188076e33ba0aabde1c18471d3098c559ca5d8133df9`。lifetime 的本片 preimage 是已经叠加 readiness 的 `56979f55b672b405a1bf18de35a76b9535545c65c55eeb34f1ea06b42cdb1e45`，不能误当成未经覆盖的原 main 文件。应用顺序与实际测试 fixture 必须保留这一依赖。

## 2. 当前时钟的来源和执行位置

`PlasticityRuntimeCommandV1` 的 Parameter/Topology 分支都移除了 `now`，因此排队消息不再携带调用者提供的准入时间。公开 handle 方法仍叫 `propose_parameter(request, now)` 和 `propose_topology(request, now)`，在入队前用 `let _ = now` 明确忽略该参数。

真实 `PlasticityRuntimeOwnerV1::run` 固定选择私有 enum 的 `NativeMilliseconds`。其调用既有 `authbus_ingress::now_ms()`，即 `SystemTime::now().duration_since(UNIX_EPOCH)` 并受检转换为 u64 毫秒。没有默认 0、旧提交时间或测试值回退；系统时钟读取/转换失败即返回错误。这是宿主墙钟，不是额外证明过的单调时钟或远端时间证明。

`run_owned` 每条实际 `recv` 后先调用 `state.plasticity_admission_ready()`，只有 ready 才采样一次。该 readiness 在本片要求的叠加版本中委托完整 automation 条件。若 readiness 为 false，返回 `Unavailable` 且不采样；若采样失败，记录内部原因、返回同一既有错误，并 continue，未进入两条 proposal 路径。五个目标 owner 文件不会因这个失败分支被写入。

private `run_owned` 在生产代码中有 clock 参数，但其生产 enum 只有固定 native 变体，不能据此说存在调用者可替换的时钟能力。`Test` enum 变体和私有 `run_with_clock` 均有 `#[cfg(test)]`；没有新增 public clock trait、setter、bootstrap 参数或测试绕过的 release 入口。

## 3. 原请求、签名字节和历史时间

runtime 将原 request 整体移动到现有 product adapter，没有改写 attestation `issued_at`、`expires_at`、学习 window、source observation、dataset 或签名。现有 host 虽重建 admission，但先要求 `resolved == request.admission`，再赋回相等值；不是用新时钟生成一份不同的已签名请求。

参数路径的 owner receipt 验证用新的 `query.now` 检查原 `observed_at..expires_at`，其证据摘要仍绑定原 receipt 的时间与字段，不把 `query.now` 写成历史 observation。两个 product adapter 继续以当前 now 调用原独立角色与证据验证，而 proposal window 和 authentication digest 取自原请求。

`propose_*` 是当前提案准入，不是免当前授权的历史查询。旧提案的幂等重试若证据现在已过期，可以被当前准入拒绝；本片没有提供一个以旧 `now` 复活授权的兼容例外。它保持历史字节不变，不承诺所有过期 proposal 都能通过同一提案 API 完成恢复。

旧 lifetime fixture 仍使用原短有效窗口。两个 fixture owner 的启动改走明确的 test-only 固定 50 helper；未拓宽 expiry，也未把 50 写进生产分支。真实 native clock 路径由新增独立用例覆盖。固定 fixture 时钟是保持工程测试主题的手段，不能作为当前真实角色有效性的证据。

## 4. 公开 API 与序列化审查

固定 `lib.rs` 明确 `pub use plasticity_runtime::PlasticityRuntimeCallErrorV1`；该 enum 不是内部不可见类型，且没有 `#[non_exhaustive]`。所以 v1 增加 variant 的问题真实存在于公开 Rust 类型契约，即使仓库内当前没有某个穷尽 match，也不能保证外部使用者不受影响。

已读 enum 只有 `Debug`，以及基于 Debug 的 `Display` 和 `StdError`，没有 serde derive；消息为进程内 typed channel。已读 state/producer 仅透传 Result。GitHub 索引检索返回 runtime、lib、state、producer 及研究补丁引用，没有提供一个可以据以证明“所有外部消费者均不存在”的完整索引，故本审查不作这种断言。

v2 恢复了原错误 variant 集合，沿用 `Unavailable`，避免这项不必要的公共类型扩展。两方法签名、形参名和原 `/*now*/` 调用注释保持；新方法文档清楚说明旧 `now` 只保留调用形式，不控制准入。这是刻意改变时间授权语义，同时保留该调用形式，不能写成旧 `now` 行为完全不变。

## 5. 已读五项新增回归

| 用例 | 已看到的检查 |
|---|---|
| 排队后每次重新采样 | 两请求先实际进入队列，再启动 owner；样本分别为 61、91。参数 owner receipt 与 topology evidence 分别过期，样本次数为 2，五文件完整字节不变。 |
| 时钟失败 | 两类请求都收到既有 `Unavailable`，每次失败后 ledger、两个 proposal registry、两个 anchor 的完整字节不变。 |
| 原始字节与旧参数兼容 | 宿主值 55；参数调用传 0、topology 调用传 u64::MAX。成功回执保留原六份 authentication digest、window、dataset，原 source ledger 未变。 |
| 真实 native 时钟 | 实际调用 production `run`，旧 caller 50 不能让已过期 fixture 通过，两类请求拒绝且五文件不变。 |
| readiness 先于采时 | 真实 Fleet 转为 Draining，两类调用均不可用；clock callback 若被调用即 panic，五文件保持。 |

这些用例没有伪造新的成功 receipt，也没有改原信任窗口。它们不覆盖“采样后真实锁长期阻塞直至 expiry”或全事务撤销竞争；本片的范围说明已经保留这一限制。

## 6. 采样后锁与最终提交的限制

具体路径是 `run_owned` 采样 → `propose_agentd_plasticity_v1` → admission/source 解析 → `PlasticityDynamicOwnerEvidenceResolverV1::current_modulator` 的 `RwLock::read`，以及 `current_eligibility` 的 `Mutex::lock`。这些锁在采样以后，且整个同步过程沿用同一 now。若锁等待跨过 expiry，后续校验仍针对采样值，而非锁释放或提交时刻。

两种提案还涉及同步验证、registry 与 anchor I/O；runtime 没有在每个后续边界重新取时或持有覆盖全部 owner 的生命周期租约。因此此片关闭的是“不可信 caller 时间”和“排队保存旧时间”，不是“任何阻塞后仍保证最终时刻有效”。后者应作为独立剩余工作，不应通过改写原证据时间来处理。

## 固定依赖源码

- [原 runtime 与 API](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/codex-rs/hepta-agentd/src/plasticity_runtime.rs)、[公开 re-export](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/codex-rs/hepta-agentd/src/lib.rs)。
- [原生 Unix 毫秒来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/codex-rs/hepta-agentd/src/authbus_ingress.rs)。
- [参数 host 的相等 admission 与原时间验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/codex-rs/hepta-agentd/src/plasticity_host.rs)、[采样后 NDU/neuron 锁](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs)。
- [参数 product](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/codex-rs/hepta-intelligence/src/plasticity_product.rs)、[topology host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/codex-rs/hepta-agentd/src/topology_plasticity_host.rs)、[topology product](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/16ec62b46dc8b85fab129f9babb329b6b8ca4494/codex-rs/hepta-intelligence/src/topology_product.rs)。

以上远端链接是未叠加 clock 的固定依赖；本次 v2 候选以本报告的实测 hash 表为准。没有把原源码链接当作候选已经合入的证据。
