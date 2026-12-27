# 本地环境恢复后的原始产物状态

日期：2026-12-19。本条追加当前观察，不改写先前故障和已发布实验状态。

本会话的本地 `exec_command` 再次可用。只读检查得到：

- `/workspace/scratch/b9636a0b2dfd/hepta-private-ci` 仍存在，主工作树 HEAD 为 `45f4d808197b04a6a68ba4b2ac3d6f0c80944573`。
- 原 `/tmp/hcsn-b963` 与 `/tmp/hcsn-b963-deps` 均返回不存在。
- Git worktree 元数据仍指向原临时路径、HEAD `ff7e1d11a7bf8e9d0ab29d4f1115f286ee74fecb`，并标为 gitdir 路径不存在、可修剪。没有运行修剪、reset、clean 或删除操作。
- /tmp 为 4.9 GiB tmpfs，当次使用约 138 MiB；/workspace 20 GiB，剩余约 491 MiB。
- 收取先前尚未读取的退出会话 26839，得到原 `OSError: [Errno 28] No space left on device` 写入失败 traceback；没有由该会话获得额外科学数组。
- workspace 的已保存 inventory、原始 main checkout、若干早期 recheck JSON 仍存在；文件清单中未观察到原临时目录的 V3/coupled raw 副本。

因此，原 V3 和 coupled V1 的 NPZ 尚未恢复，不能把先前观察转录提升为当前可重放原数组。路径缺失的原因未通过运行平台日志独立确认；不声称所有存储层均不可恢复。

已提交 GitHub 的源码、V1/V2 原始实验、原 UCI HAR 三种子归档与其 6,720 项审核不受本地临时路径缺失影响。新的跨主机 coupled 面板属于明确标注的独立重现/细化；新的 implicit adjoint 和 exact-latent SOCP 也有独立冻结身份与结果目录，不能冒称原 V3/coupled 数组的恢复。
