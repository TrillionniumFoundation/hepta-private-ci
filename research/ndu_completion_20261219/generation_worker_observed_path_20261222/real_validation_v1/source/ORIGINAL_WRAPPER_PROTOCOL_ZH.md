# GenerationWorkerSessionV1：只读 observed_path 最小转发

## 本次改动

生产代码只有一个七行插入：三个文档行、三行方法和一个空行。位置在既有 completion 与 plan 之间。

```rust
pub fn observed_path(&self) -> codex_hepta_ndu::GenerationOwnerObservedPathV1<'_> {
    self.control.observed_path()
}
```

完整后继 model_worker_generation.rs 为 10,142 B，SHA256 30294900d659f88cd4f7bc1735ae53698a7ca26ea153c342e37ffac6e185ed68。原 9,816 B / 6fe0f309a0fe71ff2f1f0385bd212a4de6d19dd038ea106a57b839f9d9815193 保留。OBSERVED_PATH.patch 仅一 hunk，+7/-0；已用纯文本补丁回放逐字重建完整后继。

没有改事件类型、owner、execute、local candidate、Native 返回类型、Cargo、BUILD 或请求/授权身份。所有执行、验证、失败分类和费用发生的位置仍是原路径。

## 固定实际基线

固定 Git 父为 3681dd297fe6b30b1bd27ca13b20e4d78c5ab655；实际基础是已构建的 owner overlay 树，不能用一个 clean Git HEAD 替代它。

本轮完整首末读取该 checkout 的四件 owner 源、worker wrapper 和原 generation_execution 集成测试，共六件 66,048 B；bytes/SHA/version 全同。wrapper 和测试同时匹配固定 Git 父的完整原字节。generation_completion.rs 与 lib.rs 的两层公开导出已核。

原 v5 的真实构建证据只覆盖 codex-hepta-ndu 的八例。本次没有 worker-host 的构建或测试结果，不能迁移原通过。SOURCE_BINDINGS 列原实际 RESULT 6,025,693 B / fd2e6343… 与完整独审 blob；Root 复制基线时仍须按该 RESULT 的全部 10,453 项 source_tree_after 核来源，再应用三文件 overlay。当前六件读取不冒充新的全树核查。

## 借用与事件来源

令调用者对 session 的共享借用有效期为 'a。返回类型中的 '_ 沿 &self 绑定到该借用，内部对 self.control 的共享再借用交给原 observed_path。原 owner.view 构造视图时直接使用 &self.events，故事件切片仍是同一私有 Vec 的共享借用。

返回视图允许 Copy，但每份视图及 events() 取出的切片均保留原借用有效期。复制引用不会把生命周期变成 static；session 被销毁或被可变借用之前，所有仍将使用的共享借用必须结束。Rust 的非词法生命周期以最后使用为界，不能写成“变量仍在词法作用域内就永远禁止修改”。

原视图中的 config、tail、phase、utility 等值本来按 Copy 返回；调用者可以保存这些值，也可以显式复制事件用于自己的报告。该行为不允许向私有 owner 日志插入事件，也不把副本变成物理执行权威。本 getter 本身不复制事件列表，不分配 Vec，不哈希，不求解，不 begin/observe/stop，也不调用 driver。

此借用只约束 session；它不锁住调用方另行持有的 worker 或设备，不证明外部系统停止变化。原安全 Rust 中没有通过该视图修改 owner 事件的接口。

## 保持的科学与授权边界

原八项 missing_complete_policy_evidence 保持完整且非空，包括物理 MAC、decoder、完整反事实联合律、数值 moment、真实 executor receipt 和公开观察/action 绑定等。Sealed 仍只是原 caller completion 握手；modeled units 仍不是物理 MAC 或期望成本，有限模型 F64 点也不变成误差区间。

Native 两条 generation 路径内部的局部 session 生命周期未修改。不能从局部 control 返回本借用视图；将来如需有界 owned 报告，必须另行设计真实观测投影及失败保存。本次不根据 steps.len() 重建事件，也没有为 Native 函数伪造新的返回证据。

## 最薄有限验证

新增测试只复用固定 tests/generation_execution.rs 已有内存内 LinearDriver、Validator、fixture 和 request。该 driver 计算固定整数输出；它不是外部模型、decoder 或物理 MAC observer。

新增子模块 observed_path_tests.rs 包含四例：

| 名称尾部 | 独立检查 |
| --- | --- |
| borrows_successful_events_and_keeps_all_gaps | 原两次调用形成 Begun/RefinementObserved/Begun/EmissionObserved；连续快照与 receipt 一致；两次 getter 指向同一事件切片；Sealed 仍有八缺项 |
| does_not_log_pre_begin_rejections | 原 decision 与 lease 拒绝都在 begin 前，事件数和 modeled charge 为零，fixture driver 未调用 |
| retains_validator_failure_and_modeled_charge | 已 begin 的验证失败保留 Begun/Stopped(Failed) 与两 modeled units，不伪造 completion |
| keeps_unknown_terminal_and_does_not_retry | 未知终态保留 Begun/Stopped(Indeterminate)；后续 execute 被原停止门拒绝，无第二次 driver 调用 |

四例共四个有限 fixture、四次 fixture driver 调用、三次 fixture validator 调用、八条 owner 记录；不新增真实 provider 调用。每 fixture 是原三状态、一层、三单位模型，DP cells=24，层数×预算数×edges 的界为 16。原八例和其他过滤掉的测试不计为本轮通过。

只在原集成测试文件末尾增加三行模块声明。TEST_ATTACH.patch 一 hunk +3/-0；完整后继测试文件原 17,042 B →17,124 B，SHA256 eb35d24d1aac294edc260f8cc3f9a2694dfd315d1b415c8a1f42f4d7f8ae1485，保留为不可变物化 blob。发布可复用原文件加小 patch，不必把 529 行完整文件作为一个新研究文稿提交。

另外四个独立 rustc 类型检查输入均不执行函数体：

- borrow_ok.rs：返回同寿命 view、从临时 view 返回同寿命 slice，以及最后使用后允许替换 session。
- borrow_mutation_rejected.rs：仍会使用 view 时替换同一 session，预期 E0502。
- borrow_escape_rejected.rs：把按值传入的 session 的 view 返回为 static，预期 E0515。
- event_write_rejected.rs：经共享事件切片替换元素，预期 E0594。

必须先成功编译真实 worker-host 和正例；负例出现依赖缺失、API 不存在或其他错误不能算借用拒绝。保留完整 JSON diagnostic，并确认声明的错误指向固定输入中的目标操作。Cargo.toml 原 doctest=false，所以这些不是未经运行的 doc-test，也不能用 cargo test 的 doctest 统计代替。

## 待 Root 执行的范围与预算

VALIDATION_PLAN.json 给出实际 package/target、固定四名称过滤和四个 compiler 输入。Cargo 使用原 Cargo.lock、--locked --offline、原 worker-host 默认 features、ci-test、x86_64-unknown-linux-gnu、-j 2。禁止用 mock crate 或 --no-default-features 缩小生产接口。唯一 test executable 和两个依赖 rlib 必须来自本次实际 compiler-artifact；不能猜哈希文件名或复用旧 hepta-ndu 的测试产物。

新测试沿原 bounded owner：H 600 s、work 540 s、最后 stdout 后 580 s、4 GiB、CPU 200、8 GiB/200,000 显式读取、1 GiB 输出、2 GiB owned 磁盘。新六条目标命令中，build 最多 450 s，四次 rustc 各 10 s，四例测试合计 30 s；总 work 门仍优先。全命令 stdout/stderr 原件、退出/EOF/收尾和首错保留；任何失败即后续 not_run，不升帽、重试或补装。

这只是固定有限请求方案，不是新 owner 实现或已发 H。worker-host 比原 hepta-ndu 有更多依赖；原缓存或 2 GiB 空间不足时应如实失败，不能凭原八例证明这次能编译。工具链、owned cache/config 与 source-tree 首末门由既有已审 owner 接续，Root 在新 owned checkout/target 执行，原 checkout/失败目录不改。

## 本轮字节结果

只进行了源码/报告只读、JS 文本补丁重建、哈希与不可变 blob 创建和全文读回。无 host 写入、Rust/Cargo、AST、测试、Native、模型、H 进程或 Git tree/commit/ref。源码包停写后不能把上述 expected 结果改成 actual，必须等待 Root 的独立执行证据。
