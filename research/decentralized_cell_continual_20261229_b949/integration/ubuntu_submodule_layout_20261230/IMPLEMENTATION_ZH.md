# Ubuntu integration 子模块布局修复

基底 commit：`8c0964a9f1c156b17030dd0df975b90290415d75`。
基底 tree：`998aac181ab37e217ebef6192d1f63f65ec5615c`。

## 实际失败

[作业 52861619810](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52861619810) 的七个原生阶段成功，1,043 项 Rust 用例通过。随后原 `just fix --tests` 编译全部测试目标，Cargo 将 `tests/cell_head_snapshot_reuse_tests.rs` 自动发现为独立 integration crate。它原本通过 `#[path]` 作为 `cell_head_publication` 子模块；其 `use super::*` 在独立 crate 根触发 E0433，连带 23 个名称解析错误。作业最终失败，完整资格没有通过。

## 最小变更

同一固定源中的 ridge/campaign dependency 文件具有相同父模块依赖。把以下三个文件原字节移入既有 `tests/support/`，仅调整两个父 integration 文件的三个 `#[path]`：

| 原文件名 | 未变 Git blob |
|---|---|
| cell_head_snapshot_reuse_tests.rs | 6d34f06e0d4e56767131b8a0160c3091a0afc107 |
| cell_head_ridge_dependency_tests.rs | 00c98606faec3579a4f9da6eeb5c2f40f24eaa18 |
| cell_head_campaign_dependency_tests.rs | d7f045a258c90870119b07668dc732cc354b5193 |

父文件为 `tests/cell_head_publication.rs` 与 `tests/cell_head_campaign_publication.rs`。模块、函数、fixture、断言和数值路径不变；`use super::*` 仍指向原父 integration 模块。没有关闭 autotests、缩小 just fix 范围、修改 Cargo/锁或生产代码。原 `tests/**` 编译数据覆盖子目录。

## 验证边界

已核固定 Git blob 与父模块路径，尚未在本修复源执行 Rust/Clippy。原 8c 的通过记录只归属原 8c 源码；移位后全测试目标编译仍需下一统一固定源资格。未知 Mac 作业不重派。

原 `08-fix` 退出 101，随后 `09-fmt` 实际退出 0；原始 55 路径补丁独立保留，未混入这次布局修复。原 ZIP 没有 JUnit XML，仅依据实际日志、逐阶段 JSON 与源码身份报告。
