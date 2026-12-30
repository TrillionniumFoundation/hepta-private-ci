# 静态集成接口

当前尚未建 worktree/编译/格式化。新三个 Rust 源的目标为：
- codex-rs/hepta-bellman-operator/src/progress_tail_table_ndu.rs
- codex-rs/hepta-bellman-operator/src/progress_tail_table_numeric.rs
- codex-rs/hepta-bellman-operator/examples/progress_tail_table_ndu_probe.rs

lib.rs 仅新增：

```rust
mod progress_tail_table_ndu;
pub use progress_tail_table_ndu::{
    ProgressTailTableErrorV1, ProgressTailTablePlanV1, ProgressTailTableStatsV1,
    solve_progress_tail_table_ndu_tsv_controlled_v1,
};
```

原 progress_tail_input.rs 与 progress_tail_numeric.rs 由新父模块的 path 属性逐字引用。它们的 super 类型对应新模块的同字段图类型及旧公共 ErrorKind/NumericStats；旧 parent/API 完全保留。新函数无途中状态、无 external cache 入参。所有冷表工作在一次调用的 WorkControl 内，不能跨调用延续或免单。

公开新 Plan 包含原 BasePlan 与 TableStats；Error 包含旧错误种类、共享计数、旧numeric及新table诊断。probe返回旧格式完整结果，身份由独立binary/source freeze绑定。不能仅因stdout兼容便复用旧binary digest或把它作为已验证old API。

正式集成须先审完整candidate，之后独立 just fmt，再冻结formatted源码和全部既有依赖，最后由sole runtime执行明确批准的构建/科学门。当前只到源候选。
