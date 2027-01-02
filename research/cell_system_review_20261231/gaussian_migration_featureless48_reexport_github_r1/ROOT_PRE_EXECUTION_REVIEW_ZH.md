# Gaussian 迁移 Rust 后继验证：根审查记录

日期：2027-01-02（America/New_York）。本记录确认提交前的静态审查与文件身份；新的 GitHub 执行结果另存执行记录。

## 原失败与本次改变

原运行 53306869735、job 165085002842 在 `just fix -p codex-hepta-neuron --locked --offline --no-default-features` 返回 101，实际错误为 E0432：测试引用的 GaussianPredecessorObservationV2 缺少父模块重导出。原运行没有开始选定测试，也没有执行 HIA 或原生 ELF。

后继源以原运行实际格式化后的 48 个文件为基底，只在父模块重导出前加一行 `#[cfg(test)]`，增加 13 字节。其余 47 个 after 文件逐字保持，26 个 before 文件与固定生产基底保持，22 个新增路径沿用原契约。“一行差异”相对于原运行实际 after-fmt 镜像。

候选父模块：12,148 字节；SHA-256 `5cccb5b4047c45165f4edf9ba4b6f003d7aab81b3063f27b7a51816e414a429b`；Git blob `72a35420f82f5a4bbd0d59fe83a393c7ecbe95a7`。

## 根审查实际完成范围

- 核对 DELIVERY_MANIFEST 中 16 份载荷的字节数、SHA-256 与 Git blob；另核对清单自身身份。
- 核对 SOURCE_CAPSULE 中 74 份源镜像（48 after、26 before）的字节数、SHA-256 与 Git blob；48 路径集合不变，仅上述一处差异。
- 独立读取完整工作流、CONTROL_DELTA、prepare、launch、source_guard、qualify、协议命令与验收条件，以及固定基底的 runner 磁盘整理策略。
- 协议的 commands、required_tests、resources、scope、source_mutations、acceptance、immutable_context_paths、allowed_overlay_paths 与原版本对象内容一致。
- source_guard.py 与 qualify_ci.py 保持原字节；prepare_ci.py 与 launch_ci.py 只改变各自一个任务目录前缀。工作流使用新的名称、控制路径和固定分支触发条件。
- 52 个测试身份静态映射到 44 个 capsule 内定义及 8 个固定生产源定义。新 nextest 实际列举须由本次运行产生。

SOURCE_CAPSULE：685,808 字节；SHA-256 `794e5754679fdcb0a7fbab5eaad29839ff510b258ba4eaa9e063bfa12aca42b2`；Git blob `3474a49e33fbaae2ac8a803922deff7fd45f82a4`。
PROTOCOL：44,980 字节；SHA-256 `685d734f4f414d4795af995909f53925f494633ce08c576e9f2da143af1a34de`。
工作流包内副本：8,659 字节；SHA-256 `31c7c361a8ed4688ce39470ce4b5a73f8a7596cb549766bf13281f3dcba2d0cb`。

## 执行与资源约束

固定生产基底仍为 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`。实际 push 的 commit 是独立控制源，必须与控制 checkout HEAD 一致；包内与 .github/workflows 内工作流逐字一致。

13 条原命令按原顺序执行：四项工具版本、just fmt、离线 metadata、just fix、just fmt、格式检查、clippy、库构建、nextest 测试列举、just test。最后执行原 52 项筛选，重试 0、测试线程 2。

初始两个文件系统各要求 60 GiB 可用空间，主机内存至少 14 GiB；任务 MemoryMax 12 GiB、交换空间 0、CPU 配额 200% 且两核亲和、构建和测试各两线程。原 target、cache、日志、证据、ELF 和归档上限保持；资格命令截止 7,185 秒、systemd 上限 7,200 秒。原磁盘策略仅针对 GitHub 托管 Linux 的限定 SDK 目录，不操作用户设备。

源守卫读取完整固定树；37 个可变路径和 11 个不可变路径沿用原限制。新运行记录实际格式化和修复产生的变更。测试 ELF 执行前归档、执行后核对；52 项列举、结果、JUnit 和汇总必须一致，不允许选中测试被忽略或重试。最终通过还要求无失败记录、cgroup 关闭且为空、unit 退出 0，以及归档上传成功。

## 触发与权限

工作流只监听 `research/cell-system-audit-20270102-47e68e3d` 的 push，并要求唯一提交标记 `[GAUSSIAN-MIGRATION48-REEXPORT-R1-ONCE]`、attempt 1、精确分支和新包路径。无定时或 workflow_dispatch 入口。权限为 contents: read，cancel-in-progress 为 false，组名含提交身份。本次不重跑旧失败任务。标记不是全局防重放账本，后续普通提交不得复用。

大文件例外只新增 capsule 的一个完整路径，阈值仍为 512,000 字节。原大小检查器仅按精确路径放行；注释中的字节数和摘要不是该检查器的执行条件。载荷身份由交付清单、协议与源守卫分别核对。

## 结论边界

发布前尚未发生新的 Rust 编译、测试或 HIA 原生资格。原失败档案与失败状态保留。本次仍是 featureless Rust 结构验证；通过也不等于 HIA 完成、生产 owner 接入、实际权重收养、下一任务收益或 RSI 闭合。格式化及自动修复产生的实际源差异仍须在执行后审查。
