# 时钟域候选的审阅落实

原始 R0 的六份源码和 peer 审阅分别保留；本轮只产生新的 R1 候选，不修改那些原件。

R1 在测试中引入仓库要求的 `pretty_assertions::assert_eq`，补齐对 monotonic 纳秒偏移字段的区分检查，并在真实错误域测试中增加 offset 48。七个测试的身份保持不变，尚未运行 Rust 测试。

模块文档明确：host 必须保证采样期间当前线程不发生命名空间切换。前后完整域观察可拒绝观测到的变化，并非对特权代码或重入信号处理器完成 A→B→A 切换的原子证明。保留原 namespace fd 只能固定已观察对象的生命周期。

固定 f935 Cargo.lock 对 worker 实际选择 rustix 1.1.6；workspace 中 1.1.4 是兼容范围的起点。peer 已对照该版本的 Boottime、Timespec 和 fstatfs 接口。正式资格仍须包含真实 Rust 构建、七个指定测试、fmt/clippy，以及 AGENTS 规定的 Bazel lock update/check；新增 feature 不是免除这些门的理由。

原工具环境未暴露 time/time_for_children 的实际失败记录仍保留。新环境或 GitHub runner 的能力须以自身原次观察为准；不复用缺失结论，也不据此静默跳过两项真实 Linux 测试。

R1 没有修改时钟读取算法、赋予 writer/worker 权限、迁移旧 HPTAGC01 或改变生产源码。下一步先冻结四份候选与两份完整父像，再执行独立 host feature 资格。
