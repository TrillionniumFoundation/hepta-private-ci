# Stage10：独立编译边界审查

## 结论与身份

**静态审查未发现必须先修复的类型、可见性或接口合同问题；允许进入真实 Linux 编译与测试门。尚无 Rust 编译、测试或部署通过结论。**

审查的是 9 份冻结候选文件、7 份父文件补丁与原输入传输包。传输包为 `OBJECTIVE_INPUT_STAGE10_TRANSPORT_R0.json`，471,488 字节，SHA256 `35181cb34ce4d0dd772a4a719c2679ea19985a5e2cfc643b727a1910a1856444`。本次逐字计算九文件的 SHA256 和 Git blob，全部符合 `STAGE10_SOURCE_MANIFEST.json`，没有修改候选。

原候选基线为 `b648eab6a6f50d3cd557733480c1595c17cb6bdb`；实际待检 PR 为 [#8916](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8916)，head `c8ea58d13037de322383c1380ee290b516aa3ade`。根审查者确认发布父提交的七份原父文件与候选基线相同。本审查又从该 PR 的精确 head 读取了 Objective 类型、测试祖先模块与 Bazel 定义，并保存其原字节和 blob 身份。没有把此前固定 5a39 加 Stage1 overlay 的 macOS 结果归到这个 PR。

## 原输入与签发边界

`AgentdCanonicalObjectiveMaterialV1` 的字段私有，构造器仅向 `objective_runtime` 父模块可见；公开接口只有不可变借用。构造位置在实际 AuthBus 身份验证、RunStart 发布、原 journal 读回及当前信任复核之后。视图持有原 envelope、宿主 profile、实际 admission context、实际 publication 和原 record，不从摘要补造缺失输入，也没有提供新 Cell、模型或 effect 权限。[输入视图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-agentd/src/objective_canonical_input.rs)；[实际发布路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-agentd/src/objective_runtime.rs)。

State 先复核当前 RunStart 和原 publication，调用 provider 后，再对返回 envelope/profile/context 作**完整值相等比较**。检查发生在任何 canonical runner 调用前，所以覆盖 provider 默认实现或覆写实现的返回值。runner await 之后既有 current-run 检查仍保留；当前生成代次、fence、认证序号或原输入的替换没有新增通过路径。重开 reconcile 仍等待真实认证重试，没有凭 RunStart 摘要启动尚未恢复的七 owner composition。[State 边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-agentd/src/state.rs)。

## Rust 接口与类型核验

| 核验项 | 已观察的源码事实 | 静态判断 |
| --- | --- | --- |
| 原 publication 可复制并整体比较 | `PublishedObjectiveRunV1` 明确派生 Clone、Debug、Eq、PartialEq | 新测试的 Captured 派生要求有对应类型支持 |
| 三类原输入可整体比较 | Envelope、Profile、Context 均明确派生 Clone、Debug、Eq、PartialEq；字段是普通拥有值 | 新完整值相等校验有对应 trait 支持 |
| provider 兼容 | 原必需 `build` 签名保留；新增 `build_published` 提供默认委托 | 旧实现不需新增方法；覆写返回值仍受 State 检查 |
| trait object | 新方法使用接收者、普通引用与生命周期，没有新增类型泛型、关联常量或返回 Self | 未发现破坏现有 `dyn ... + Send + Sync` 使用的接口形态 |
| 借用与异步 | 同步 provider 接收临时借用；输入返回拥有值；视图没有引用计数可变容器或公开可变字段 | 未发现新增跨 await 的非 Send/Sync 字段；最终以 rustc 判定 |
| 测试 helper | helper 为 `pub(crate)`，通过 cfg(test) re-export；原 fixture 没有 Drop 实现 | 只移动其 request/inputs 字段的写法没有已观察的 Drop 阻碍 |
| 构造器可见性 | `pub(super)` 仅向真正发布父模块开放；crate re-export 不扩大构造器可见性 | 调用方不能通过公开 API 制造该视图 |

定义来源：[publication](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-intelligence/src/objective_run.rs)，blob `e06168476c00792fa1780cb0443e30042b0a2d84`；[admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-objective/src/objective_admission.rs)，blob `427e6c01db0629c2b1609509bfca972ec6470f4c`；[envelope](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-objective/src/source_envelope_v1.rs)，blob `9b0dc479046889fa3fc5fca11899f2336b30b41f`。

GitHub 默认分支索引 `1ffb237c37a71c1145ecfc411a39e6d2ca75e370` 的名字搜索只返回两个 Rust 源命中：State 定义、ObjectiveRuntime 调用；其他命中是说明或已归档补丁。当前两个调用端已实际逐读。由于远端执行通道中断，本审查没有进行 PR head 的全仓 `rg`，因此不把索引搜索说成精确提交的完整编译证明。

## 测试接线和 Bazel

四个新测试通过如下真实模块链引入：`authbus_dispatch.rs` 的 `cfg(test)` 与 `cfg(unix)` → `authbus_dispatch_tests.rs` → `objective_input_tests.rs` → `objective_canonical_input_tests.rs`。因此 Linux 属于应编译范围；它不是此前 macOS 被 `cfg(target_os = "linux")` 排除的 WorkerHost 新测试。父 Fixture 的私有字段和辅助函数对其后代测试模块可见。[祖先声明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-agentd/src/authbus_dispatch.rs)；[父 fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-agentd/src/authbus_dispatch_tests.rs)。

| 新测试 | 应验证的真实边界 |
| --- | --- |
| 原 publication 与 exact retry | 真实 control socket/AuthBus/RunStart WAL；原完整输入传递；重试除实际 admission clock 与 replay disposition 外保持一致；WAL 不重写 |
| 半配置与 production closed | runner/provider 仅一侧存在时拒绝；未配置 production host 不进入兼容路径 |
| provider 返回替换 | 原 envelope/profile/context 任一字段被替换，State 在 runner 前拒绝；不生成 authority 文件或运行状态 |
| 旧 provider 与预算 | 默认方法仍调用旧 build；超过原 32 KiB source 上限的签名请求在 provider/WAL 前拒绝 |

这些测试没有返回成功的 prepared run，也没有将 fixture 当作真实七 owner 已准备就绪的证明。测试正文未新增依赖或环境变量变更。候选尚未 rustfmt；格式或 lint 的实际问题应按本 PR 的真实输出修正。

[BUILD.bazel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-agentd/BUILD.bazel) blob `29d11ac51601ebe3004e82d44cfcd212e718e979` 调用 `codex_rust_crate` 且没有覆写 `crate_srcs`；[defs.bzl](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/defs.bzl) blob `2192bc6d945bf42bf02393d4d196ab0817760226` 默认包含 `src/**/*.rs`。额外 qualification library 也直接使用同类 glob。两新文件均为 Rust 源，没有新增 `include_str!`、`include_bytes!` 或额外数据路径，因此未发现需要新增 Bazel compile_data 的源输入。

## 尚待实际门禁与不涵盖范围

本审查的 Rust 执行次数为 **0**。真实 Linux 编译、四个新测试、原 crate 及 affected reverse consumers 的结果须归属于本 PR 的实际 head、原 lock 与工作流终态。原未知 Mac Stage2 作业没有重投或宣称已退出。

本切片闭合的是原 Objective 输入到既有 provider 的有类型、不可伪造借用入口。同步 provider 的耗时预算、默认 Cell registry/model/Reader 组合、实际 Cell permit 与 ACK、物理 effect、冷恢复及普通任务自学习仍分别需要其真实实现和门禁。静态审查通过不代表这些目标已闭合。
