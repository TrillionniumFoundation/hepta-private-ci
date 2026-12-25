# 正常分支 owner observed-path 接线独立源码审阅

## 1. 结论与范围

限定本次已完整读取的 34 件、304639 B，未发现新的确定源码阻断。新增的 owner 类型、方法、模块附件和公开导出闭合；正常 worker 的转发方法确实返回原 control 的借用视图。五份 owner 文件与 v5 实际构建所冻结的五份来源逐件同字节，worker v2 的方法、测试父文件和四测试模块也与当前正常分支同字节。

本轮直接完整回读了正常提交 `506d85fd0ff0319c272e0650ab2be4872f24bb74` 的五份 owner、五份 worker/模块/测试文件以及三份 Cargo 清单。候选基线为 `e167b8595493fa045abe03a34f76531b1cc6248b`。Root 后续发布的两次生产变化分别为 `e456ba49b0aa3ca264bcc05d92164b823281435d` 和 `b2487fd230d4472ff87faccc39922d29e05d4aca`；本报告实际消费的是上述固定最终提交。

本轮只有 Git 原文读取、JS 字节/hash/补丁核对及不可变报告 blob 创建。没有 H、host 写入、Cargo、Rust 测试、AST/import、SMT、Native、模型或 Git tree/commit/ref 写入。worker v2 的未来实际结果和新正常分支编译结果均未由本报告填为通过。

## 2. 五文件与实际 v5 来源

下列候选全文分别与 v5 SOURCE_FREEZE.external_files 的实际原路径相接，再与正常提交对应路径完整比较。不是仅匹配短摘要或文件名。

| codex-rs/hepta-ndu/src/ 下文件 | 字节 | SHA256 | 正常 Git blob |
|---|---:|---|---|
| generation_execution.rs | 11080 | 68a383d8435451ed59bdece6bb945170f300ae2dbcd32e0ad9f93fe092a697bc | 0317e270189f838bb8fc942becbc9a78c4b65cca |
| generation_completion.rs | 8757 | c15a5f46f18ce9b2f6ae6c0669b2da9eb136d3040486246a189ca0264d4a838f | 1046258e8c2beb9de15554bda516b65133033b02 |
| lib.rs | 10740 | d08e436c97d4a8b344b3c90ad3951710493a593d6699c9c25013b118937947db | a011dc42c7b278d89dc134d28ad18be0a60b943b |
| generation_execution_evidence.rs | 8613 | d4bdf870588d36c0dafbefa5bf42446ebd6148c77d32c25e101c66c85a31776a | 930fede60066127dd6326726323a81dcadde0a5b |
| generation_execution_evidence_tests.rs | 10133 | ec009f87da6441645ce34729cf1e988907c7ab4e8c3998204fc577e2ee793dab | b27b497e1488d6848923e18444ad884ff591d742 |

v5 冻结清单是 13573 B / `0bae7132e5494e1765054fc3c7e1945721c1695b4beb8b19dfa317e3ce2c8bc1`，blob `155cccd2a81cda7d80fe9172b206bd09e1c2a0a4`。本轮全文重读了该清单、原 compile receipt、eight-owner-tests receipt 和 1101 B 完整 stdout；stdout 的八个实际测试名逐一匹配候选测试函数，明确为 8 passed / 179 filtered out。

原 compile receipt 的目标是 `codex-hepta-ndu --lib --no-run`，原测试执行的是其真实产物，不是 worker-host。原 H 为 `1a2ab434c79-d253-22c60`。6 MB 完整 RESULT 的历史核收沿用 Root 已完成的记录，本轮没有重复全文读取该大 RESULT，也不新增“整套 v5 实验重审通过”的声明。

三份旧父全文与 OWNER_EVENT_HOOKS.patch 零偏移正反重构相等：8+1+1 个 hunk，合计 +56/−1。两个新增模块的补丁各从空文件精确生成全文，244+235=479 行。全部五文件变化为 +535/−1，仍按 479 和 57 行两组发表；没有扩大旧测试或构造新 owner。

## 3. 类型、模块和借用闭包

`generation_completion.rs` 第 18–28 行附近同时挂接原 execution 与新 execution_evidence 模块，并公开四个 evidence 类型。NDU `lib.rs` 再公开导出；worker Cargo 直接依赖 `../hepta-ndu`，库名为 `codex_hepta_ndu`，不是另一个同名替身。

正常 worker 的 `model_worker.rs` 通过路径模块挂接 `model_worker_generation.rs` 并导出 GenerationWorkerSessionV1。其第 156–157 行方法为：
`observed_path(&self) -> codex_hepta_ndu::GenerationOwnerObservedPathV1<'_>`，
函数体只有 `self.control.observed_path()`。

owner 第 167 行的方法将当前 snapshot、phase、completion 交给私有 event log 的 view。GenerationOwnerObservedPathV1 的事件字段为共享 slice，生命周期绑定当前 `&self`；getter 返回同一生命周期的 slice。复制 view 或提取 slice 不会延长 session 寿命，且没有暴露可变日志或 interior-mutability 通道。仍在使用的共享借用会与后续 `&mut execute` 冲突；NLL 可在最后使用后结束借用，不能说变量整个词法作用域都会锁定 owner。

新 evidence 模块自身挂接 `generation_execution_evidence_tests.rs`。worker integration 父测试第 528–529 行另挂接 `generation_execution/observed_path_tests.rs`；两条测试附件均是真正 Rust 模块路径，不是文稿中声称已运行的独立文件。

## 4. 日志事件与成本没有换义

原 solver 仍只在 owner 创建时调用一次。事件只在原状态迁移成功后追加；plan、失败的 begin/observe/stop 不追加成功事件，也没有为获得日志再执行动作。

Begun、RefinementObserved、EmissionObserved、Stopped 的 before/after 都取原 session 状态。构造模型摘要固定的是获准有限模型的原浮点位值；它不是神经权重、运行时参数或误差界的替代身份。

在原 horizon≤32 合同下，refine 每次产生至多 begin+observe 两事件，随后 emit/stop 至多两事件，故最大 66；原版本计数仍在既有限界内。日志保存的 spent_modeled_units 是初始 remaining_units 减尾状态 remaining_units。它既没有测量真实物理 MAC，也没有把 worker token 或保留内存改称该物理量。

即使 phase=Sealed，接口仍原样返回全部八项缺口：
冻结输入/目标、动作目录、认证公开观察投影、完整反事实联合计数律、实际物理 MAC/路径预算、验证 decoder bundle、根 moment/数值证据、耐久执行回执。caller completion 和有限事件日志不会抹掉这些缺口。

## 5. worker v2 四例是否命中同一实现

已经逐字比较以下三件正常源与 v2 SOURCE_FREEZE 中的冻结 overlay：
- model_worker_generation.rs：10142 B / 30294900d659f88cd4f7bc1735ae53698a7ca26ea153c342e37ffac6e185ed68。
- tests/generation_execution.rs：17124 B / eb35d24d1aac294edc260f8cc3f9a2694dfd315d1b415c8a1f42f4d7f8ae1485。
- observed_path_tests.rs：6776 B / e2ea5a4f9d9de3b6414240b12478db81bc8f73ff75cbff2d4efdbaa1e29a8fa2。

v2 的 copy_parent 先核实际 v5 10453 件树及原 RESULT，再创建独立复制。更改表只有 worker 方法/测试父附件和五份明确的 scalarization overlay；上述五份 owner 来源沿原完整树逐字复制，没有用新同名替身替换。新四测试模块由固定冻结字节新增，复制后再核完整后继树。

worker_build 选择 `cargo test -p codex-hepta-infer-worker-host --test generation_execution --no-run`。worker_checks.select_artifacts 同时核真实 manifest_path、target.name、kind、src_path、test profile、唯一 executable，以及真实 worker-host/NDU 两个 rlib；四项运行检查执行这个新产物。borrow 检查再把这两个 rlib 作为 rustc --extern，不只对 NDU crate 的近似类型做检查。源码保留编译/四 borrow/四路径的实际失败、未运行和日志区分。

| 四测试 | 实际覆盖的接口性质 | 不覆盖的范围 |
|---|---|---|
| borrows_successful_events_and_keeps_all_gaps | 两次视图 slice 同址；plan 无副作用；refine→emit 事件/尾态/原 modeled charge | 神经 encoder 和物理 decoder |
| does_not_log_pre_begin_rejections | 错 decision/lease 在 begin 前拒绝，无事件/driver 调用 | 任意恶意 provider 认证 |
| retains_validator_failure_and_modeled_charge | begin 后验证失败保留花费与 Stopped(Failed)，无完成 | 完整反事实路径律 |
| keeps_unknown_terminal_and_does_not_retry | Indeterminate 保留花费，禁止重试，validator 不运行 | 未知硬件执行的事后证明 |

四例使用原 integration fixture 的 LinearDriver，真实调用 wrapper、InferenceWorker 和 caller validator；driver 的内容是整数线性计算及 fixture 存储。故“测试命中正常树的同字节接口实现”成立，不能据此写成真实神经/四模态/HIA后端 qualification。正常分支其它依赖是否整体与隔离树相同不是本轮证明结论；全 workspace 的新正常 ref 编译仍是独立事实。

## 6. 已读证据和未扩大部分

READ_IDENTITIES.json 精确列出 34 件全文的 bytes/SHA256/blob、原 e167 父、v5 四原件、v2 六直接消费者和固定正常 ref 的回读清单。全部首末全文相等，约 304639 B 不含重复读流量。必要 Cargo 清单中的 worker→NDU 直接路径与 lib 名相接。

本轮没有把 CURRENT_PARENT_JOIN 中作者对 f107 的观察当作自己完整读过 f107；独立读取的是原 e167 父和已实际发布的 506d85 正常源。新路径在旧树的缺省由作者/Root 另行目录检查；本轮精确核新文件补丁及最终正常文件。

对后继 HIA 接线的直接限制已经在现有源中可见：ModelDriver/GenerationOutputValidatorV1 仍是具体 backend/caller 提供的接口，observed_path 只观察已发生的 owner 迁移。真实 encoder 参数/状态、continuation、完整输出预算和物理成本必须来自相应实际 backend 链，不能由这次日志接线或有限 HIA 算术/复制窗口推出。

本报告没有修改任何候选、原 v5/v2 冻结文件或历史失败；也没有新增执行门。限定源码结论为：正常树缺失方法/类型/模块的接线现已闭合，尚未观测的新编译或测试不能由源码同一替代。
