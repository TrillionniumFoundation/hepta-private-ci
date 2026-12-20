# F26-01：Browser 子进程与 reader 的所有权修复设计

状态：仅静态最小设计；没有修改 browser_servo.rs，没有执行子进程、失败重现或测试。原文件 codex-rs/hepta-agentd/src/browser_servo.rs，Git ddbe16856acb1aedc3f533cd080dae392d6e47a2，40,684 字节 / 1,142 行。

## 1. 能由原代码直接确认的缺口

ChildBrowserTransport::spawn 在 690–692 行创建 std::process::Child，之后还要提取两个管道句柄（693–698）及创建 reader 线程（699–716），到 717–722 行才组装有自定义 Drop 的 ChildBrowserTransport。reader 创建失败的返回路径没有显式 kill/wait 或另一个持续持有该 child 的清理 owner。原结构不能把这些 fallible setup 的失败也纳入该类型的 Drop。这里没有宣称实际发生过线程创建失败或某个遗留子进程。

reader 在 capacity=1 的同步通道上 sender.send(result)（699–710）。Drop（758–764）先 kill/wait child，再 join reader；此时 self.frames 接收端仍是存活字段，要等 Drop 结束后才被销毁。若 reader 正在等待有容量的 send，终止 child 并不等于断开通道，join 的前置条件因而没有由该顺序保证。这是静态等待依赖问题；没有构造消息风暴、攻击输入、泄漏重现或实际 hang 证据。

## 2. 最小修复方向

第一，在 child 创建成功后立即交给一个拥有终止/回收责任的 owner。后续 stdin/stdout 提取、reader 创建和最终结构组装均借用或转移该 owner；任何早退必须保留原错误，同时显式请求清理并记录是否实际观察到进程退出。可以采用私有 guard 或先构造带 Option 字段的具体 owner，由实现者选择最小可编译形式。不要仅增加一条日志而保持资源无主。

第二，把接收端的关闭作为 reader join 之前的明确步骤。以 Option<Receiver<...>> 持有并先 take/drop 是一种局部形式；断开接收端后，等待 send 的 reader 能得到正常断开结果并结束。保持 reader 的唯一 handle，避免为了让 Drop 返回而不记账地遗弃线程。进程退出和 stdout 关闭仍要实际观察，不能从 channel 关闭推断所有资源终态。

第三，如果实际产品需要有界关闭，应在显式 close/shutdown 生命周期中报告 child 与 reader 各自的完成/未观察状态，采用项目已有的预算和回收策略。Drop 只能作为兜底；请求 kill、返回 I/O 错误、达到超时、取得 wait 结果是不同事实。此设计不私自给原协议新增阈值或扩资源预算。

所有 final-use、请求身份、序号、artifact pins、authority fence、lease 和 Indeterminate 语义保持原要求。清理请求不能被翻译为 effect 未发生或远端 terminal 已证明。

## 3. 与既有发现的关系

F21-01 处理 CognitiveTestHost 的 Tokio task 构造和取消 owner；本项是生产 Browser transport 的 OS child 与 std::thread/channel，文件和生命周期均不同。二者属于相同的资源责任模式，但 F21 修复不会覆盖本文件。F25-01 的 typed SharedImmutable cell/head 约束是另一项修复，不能用其测试通过来关闭本项。

## 4. 当前测试边界与兼容性

原文件 845–1142 行的三个测试构造 ChannelTransport（862–879、891–952），验证 final-use dispatch boundary、绑定检查和非 effect 路由；没有构造 ChildBrowserTransport。因此当前测试范围不能证明具体 child 的 startup failure 清理或 reader join 收尾。窄回归方案见 REGRESSION_PLAN_ZH.md，全部 NOT_RUN。

这项设计不需要 wire schema、公开 JSON、库依赖或存储迁移变更。若实现过程中实际调整 Cargo 依赖，须按根 AGENTS 执行 just bazel-lock-update 并同步 MODULE.bazel.lock。落地前要对当前分支原字节和现有生命周期约定重新准入，不能直接覆盖其它已发布修复。
