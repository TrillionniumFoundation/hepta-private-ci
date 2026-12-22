# 最新主线功能增量的三方整合候选

日期：2026-12-21（America/New_York）。状态：结构核验通过，尚未应用到生产源码，尚未取得该合并树的 Rust 测试结果。

本包把固定 main `6007681c4e37a4d99ea03890a670628737e0cb5f` 的有效增量与研究分支 `f070929d1e6c1dacba13ab3a16726d404ffbffad` 合并为可重放的候选。共同祖先是 `45f4d808197b04a6a68ba4b2ac3d6f0c80944573`。这补足前一份静态分叉审计：实际生成完整补丁，并在独立索引重放，未创建虚构的合并提交。

## 已核对的内容

| 项目 | 实际结果 |
| --- | --- |
| 共同祖先 / main / research 非 tree entries | 12,595 / 12,637 / 13,525 |
| main 独有改动路径 | 69 |
| research 改动路径 | 944，其中 910 在 codex-rs 外 |
| 双方同时修改 | 仅 codex-rs/hepta-neuron/src/lib.rs |
| 非 codex-rs 交集 | 0 |
| 保留研究分支的原 blob | 943 个改动路径 |
| 唯一冲突的解决 | 加 7 行，删 0 行；移除这 7 行逐字节还原研究版本 |
| main 增量的保留 | 68 个路径原 blob，lib.rs 为双方导出并集 |
| 最终候选非 tree entries | 13,567 |
| 候选 tree | `8f5ee2914a6c5c4148d0fe0d788aa0b7e6cf7fb8` |

7 行包括 cell_population 模块、5 个 population 导出以及 NeuronRecordedExecution 导出；研究侧 cell_ridge_update 模块和全部既有导出保留。Source-row v4 的 16 个文件保持原 blob，Cargo.lock 保持研究侧 serde/serde_core/serde_derive 1.0.230 的版本。本候选不以 main 覆盖研究求解器和 artifact。

生成者以完整文件映射核对预期并集；root 又从实际 Git 对象独立重建四棵树、计算交集并检查全部研究路径、锁文件及 7 行插入。两次独立索引重放得到相同 tree。完整路径清单、原始映射、补丁和复核记录均在压缩包，逐文件 SHA256 在 MANIFEST.json。

## 在隔离工作树重放

先取得上面的固定 research 提交，在独立工作树检出该提交，再对压缩包内 `main-600768-onto-research-f070.preview.patch` 执行 `git apply --index --check`，随后 `git apply --index`。`git write-tree` 应得到上面的候选 tree。完整补丁是 436,110 字节，SHA256 为 `04aef0595262636fa7733f5bb1b05edd40779534e7b84f780fa67306b74ee0b0`。

这只验证文件整合和可重放性。现有 v4 或 Circuit/restore 的单独编译、测试记录不能替代此合并树的功能回归。正式整合需要实际运行受影响的 native capture、Automation、Fleet、CellPopulation、FeatureV2 与研究路径验收，并保留同一源树身份。

## 当前主线再次推进的边界

随后通过 GitHub 插件复核 main 已到 `95db28a351a65fe6b274d38c3eac8ad2213c71f8`。GitHub compare 报告相对 600768 前进 85 个提交。完整的两份 root tree 各 56 个条目，逐条比较 path/type/mode/blob 后，唯一变化是 research 子树；codex-rs 均为 `72e4b67887554cc41f7750496b1edd9687cde22c`。根 AGENTS.md、构建脚本、锁文件所在源码树等未随这次推进变化。

本包仍冻结 600768 的三方候选；新增 research 目录没有被悄然算进候选，也未声称已逐行审完。最新根树原始响应及比较保存在 latest-main-root-observation.json。其研究内容的新增证据应另行审阅并保留。

发布本包时研究分支的 e117d5d 只在 f070 之后新增/修改 6 个 experiments/trace_useful_learning_v2 文档与证据路径，Rust 源码未变。此包的提交只增加整合证据，不安装未验收的生产功能。
