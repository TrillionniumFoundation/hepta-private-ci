# Restart family V1：新族、分段预算与有限归档

本包将已独立接受的自适应重启定理落实为完整 Rust 源码。状态为 **SOURCE_ONLY / 待独立源码审查**，尚未编译、格式化、运行测试或提交 Git ref；没有自然数据、HIA 或 Colab 执行结果。

提供四个入口：`research_restart_family_new_v1` 固定行语义和全局预留后创建全零新族；`research_restart_advance_v1` 收入最多一个完整新样本并推进全部行的漂移账本；`research_restart_batch_v1` 原子重启指定行并保留旧段；`research_restart_radius_v1` 从当前段的私有完整计数和已分配失败指数重新计算半径。

生产状态全部采用固定数组：最多64行，每行1–16结果，最多128条完整旧段归档。已启用段的预算不退回。每行首段使用 base_k+1，重启段使用 base_k+ceil_log2((r+1)(r+2))；指数或存储耗尽直接返回明确错误。

旧 `41ee3a894030577b5334eb61a0dce45f18fb4d2d` ledger 保持不变。本版复用其中公开的身份、漂移与比较类型，以及原 budget/time-uniform 两个 helper；不调用旧 ledger 的三个入口，不复制其完整模块，不更改任何旧结果或 UNKNOWN。

源码新增四个文件及一份仅追加的 exports 片段。目标 crate 是 `codex-rs/hepta-bellman-operator`，实际 package 名为 `codex-hepta-bellman-operator`。Runtime 必须先把旧依赖精确接入，再追加新文件与导出；片段不得覆盖共享 `lib.rs`。本包记录读取到的 Cargo/justfile 文件对象，未将它们认定为远端已安装的实际编译环境。

14项冻结资格案例覆盖预算、旧段保留、全部行漂移、错误原子性、128条归档耗尽、时间/版本/样本上界、精确半径锚点及整数边界。预计95次新公开入口调用和10次私有分配边界调用；**这些是待执行的固定调用图，实际调用仍为0**。详见资格计划和协议。

本版的相等性校验只约束传入快照。调用者仍须保证真实访问、合法停止时刻、完整标签、有效物理漂移上界，以及一个持久的提交谱系。不同族的全局预算预留、持久 CAS、防回滚、恢复与真实成本没有由纯 Rust 值自动建立。所有返回的执行权限为 DenyAll，物理费用为 None。
