# worker v9 observed-path 宏歧义：最小源码后继

## 结论

固定父 ref `693c36af535b4dbaa6a2e7705b5eebf04da4392b` 中，父测试模块显式导入 `pretty_assertions::assert_eq`，子模块 `observed_path_tests.rs` 只有 `use super::*;`。这与 Root 从实际 Cargo 101 原 stderr 读取的 35 个 E0659 一致。此次只给子模块增加同一宏的显式导入，避免 glob 导入与标准预导入的名字歧义。

```rust
use pretty_assertions::assert_eq;
```

这是一份待 Root 纳入版本化后继并真实编译的候选；没有重派 v9、执行 Rust、修改宿主或创建 Git ref。

## 精确适用源与变化

- 目标 crate：`codex-hepta-infer-worker-host`。
- integration target：`generation_execution`。
- 父模块：`codex-rs/hepta-infer-worker-host/tests/generation_execution.rs`，blob `15ad5a0b1a0c3f04b03bbf190f4cd1196b015834`，17,124 B。
- 原子模块：`codex-rs/hepta-infer-worker-host/tests/generation_execution/observed_path_tests.rs`，blob `981b65254a997dba369b26641b0f36d68831aedc`，6,776 B。
- 修订子模块：blob `10b599e67c64c214c29041564e020f4e038c1759`，6,810 B；全部原字节仅插入一行 34 B。
- literal patch：1 hunk，+1/−0；独立补丁读取器零模糊正反重构均逐字相等。
- v9 原 SOURCE_INDEX 的父/子项与实际读取完整 bytes/SHA 相等；父与原子源码各首末全文回读相等。此次没有重新审阅 v9 整包或实际完整 RESULT。

## 回归范围

35 个 `assert_eq!` 调用、其参数、所有 `assert!`、辅助函数及四个 `observed_path_*` 测试正文全部保留。测试名如下：

1. `observed_path_borrows_successful_events_and_keeps_all_gaps`
2. `observed_path_does_not_log_pre_begin_rejections`
3. `observed_path_retains_validator_failure_and_modeled_charge`
4. `observed_path_keeps_unknown_terminal_and_does_not_retry`

既有 target 的真实编译本身覆盖该名字解析失败，四例随后仍核原成功事件借用、开始前拒绝、验证失败计费与未知终态不可重试。无需为了该一行新增替身 fixture，也没有改变原 40 项计划、Owner、权限、费用或默认 profile。不能把文本重构写成编译通过。

## 真实失败和后续边界

Root 已报告 v9 H `1a2ad708b9a-d253-26c75` 整数 1、完整/持久/终态确认、211/0 双 EOF，无超时；Cargo 为 101，35 个 E0659 都指向上述子文件。这些实际状态在本报告作为 Root 提供事实保留，作者只独立核了源码成因，没有完整重读该 H 原件。

另外的 `retained_failed_root_unchanged` 属独立收尾失败，仍未定位和修复。本候选不据宏修复推定旧根已经关闭、可复用或收尾通过。Root 必须另行绑定版本化后继的真实源/失败谱系，再按原命令列表编译和执行；旧 v9 原件不覆盖。
