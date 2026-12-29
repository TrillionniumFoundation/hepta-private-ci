# Plasticity 宿主当前时钟：独立实现与验收范围

日期：2026-12-27。生产基础是固定主线 `52232ed6968dfb1ab94af122ea11f635ae7b2725`；测试 fixture 基础叠加已单独通过并审阅的 readiness 四文件片。原实现补丁 `plasticity-host-clock-v2.patch` 保留为过程记录；最终补丁为 `runtime_access_inventory/clock-relative-to-prior-final.patch`，完整三文件在 `clock_candidate/`，身份由 `CLOCK_SOURCE_MANIFEST.json` 记录，最终门与源码审查见 `CLOCK_FINAL_REVIEW.json`。

## 实际修改

`PlasticityRuntimeCommandV1` 不再携带提交者给出的 `now`。公开 `propose_parameter` / `propose_topology` 保留原方法签名和形参名 `now`，并明确文档：这个参数仅为调用形式兼容，不再作为准入时钟；入队前显式忽略。现有 `/*now*/` 调用注释因而仍与形参一致。

真实 `PlasticityRuntimeOwnerV1::run` 固定选用现有 `authbus_ingress::now_ms`。每条请求出队并通过完整 `plasticity_admission_ready` 后，宿主读取一次当前 Unix 毫秒，用于这条同步 proposal admission。readiness 未通过时不取时；宿主时间不可用时记录内部时钟错误并返回既有 `Unavailable`，在进入 proposal/resolver/writer 前结束当前调用，owner 可以继续处理后续请求。

`run_with_clock` 私有入口及 `Test` 时钟 enum 变体均只在 `cfg(test)` 下编译。production 构建没有调用者 clock 替换入口，也没有默认时间回退。v2 保留原公开错误 enum，时钟不可用统一返回既有 `Unavailable`，避免影响外部穷尽 match；内部 tracing 日志保留具体时钟原因。

## 两类时间没有混用

当前准入时刻由宿主产生，用于判断独立 evidence、owner receipts 和 source 是否仍在有效窗口。原始事件时间仍然属于 request/source：attestation `issued_at`、`expires_at`、学习 window、source observation、原 ledger 记录均不修改，也不重新签名。请求整体移入已有 product adapter。

已有冷重开 lifetime fixture 的有效窗口刻意是 `40..=60`。其两次启动改用明确的私有固定 50 测试 helper，没有拓宽任何 expiry。新的 native-clock 测试单独调用真实 `run`，证实生产时钟不会被旧 caller `now=50` 替换。fixture 签名者仍是工程验证输入，不代表普通服务已经完成真实角色部署。

## 五项新增回归

| 测试 | 实际观察边界 |
|---|---|
| queued_plasticity_uses_fresh_time_for_each_parameter_and_topology_call | 两个真实调用先进入同一个队列，再启动 owner；原提交时间均为 50，分别在处理时取 61 和 91，准确拒绝已过期 owner receipt 与 topology evidence；两次取样，原五个 owner 文件无写 |
| plasticity_clock_failure_replies_without_changing_any_owner_file | 两种真实调用都收到既有 Unavailable；每次失败后原 learning ledger、两种 proposal journal 与两种独立 anchor 的完整字节不变 |
| current_plasticity_keeps_original_signed_times_and_ignores_legacy_now | 宿主当前时间 55 时，caller now 为 0 或 u64::MAX 都不控制准入；原六份 attestation 的签名字节摘要精确进入返回 receipt，原 learning window/dataset 保留，source ledger 不改写 |
| native_plasticity_clock_rejects_original_expired_evidence_without_writes | 调用真实 production run/native clock，原 caller 50 不能使已过期 fixture 通过；拒绝后五文件无写 |
| unavailable_plasticity_replies_before_sampling_the_clock | 原 Fleet generation 真实转为 Draining，两类请求均 Unavailable；若取时则测试 panic，五文件保持原字节 |

这些测试复用原实际 Fleet、DurableLedger、参数 registry、topology registry 和独立 anchor。没有新依赖或锁文件改动。标准 Agentd Rust 门已完整通过 333 项，另有 6 项原有 ignored，五项新增测试均在原始 JUnit 中独立确认；scoped fix、fmt、diff-check 均 exit 0。最终三份源码与实际测试源的 454 行 unified diff 全部审阅，只含格式变化；最终补丁从精确前像严格 apply 后三份 postimage 完全一致。readiness 最终 lifetime 字节与原 v2 preimage 相同，因此未做手动重基或整文件替换。

## 尚未覆盖的时间与并发边界

采样以后，`PlasticityDynamicOwnerEvidenceResolverV1::current_modulator` 仍会取得 NDU 的 `RwLock::read`，`current_eligibility` 仍会取得 neuron 的 `Mutex::lock`；后面还有同步验证、proposal journal 和 anchor I/O。这些步骤可能等待。本片关闭的是“队列保留 caller 旧时间”的缺口，未建立从所有 owner 锁到最终 durable commit 的全事务时间/撤销原子性。

同一 live learning writer/trust/frontier 的绑定仍是另一项 composition 工作，详见 `PLASTICITY_CURRENT_OWNER_DESIGN_ZH.md`。本片不改变 ledger/witness 身份，不改变 parameter/model/policy 类型，不启动训练、安装或自动采用。

固定源：[原队列和真实处理入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/plasticity_runtime.rs)、[已有可信宿主毫秒时钟](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/authbus_ingress.rs)、[采样后仍存在的 owner 锁](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs)。
