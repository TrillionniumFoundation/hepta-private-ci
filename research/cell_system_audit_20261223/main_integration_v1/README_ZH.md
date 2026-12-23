# 共同主线合并与原 CI 结果

本记录对应修复分支 `ef28ec33229ae57aeae60a04e986197756711277`，双亲为 `92cb1daf7ab49e40872bb2eb76177f1be78c073b` 与 main `8ff72549f6972c29fa4466e1b77be918ad353b83`。两支相对共同祖先分别改动 91 与 62 个路径，没有文件重叠。按根目录和 codex-rs 子树逐项选择未变或单边修改对象，得到 tree `84eea8d0b854fc605e5a0b3aa88c35b099851a27`，与 GitHub 产生的合并树完全相同。全部 221 个目录项的身份记录和原 compare 响应在归档中。这里验证的是对象树精确并集，不冒称重新逐行审阅所有未改源码。

分支 CAS 推送及远端读回成功。合并本身没有新合成的逻辑，也没有因纯合并重跑已有科学实验。后续 Sparse/MEM 组合资格另在这个共同基线上冻结和运行，结果不预先计入。

## 已实际观察的 CI

保留的第三次 check-runs 读数共 61 项：25 success、4 skipped、8 failure、5 queued、1 neutral、14 in_progress、4 cancelled。这是当时的快照；不是最终全绿结果。`rust-ci / CI results (required)`、Rust format、canonical branch/contract、Architecture convergence (base-merge) 与 scoped native shards 1/2/3 已成功；shard 0 和 Architecture source-head 当时仍在运行。

8 项失败均已逐项取得原始 job log。四个 release 目标与四个 ptrcomp-sandbox 目标，都在 Bazel 解析/下载 `v8+` 依赖时遇到 BuildBuddy `RemoteExecutionCapabilitiesException` / `UNAVAILABLE`，并以 exit 37 结束。它们没有到达项目源码编译，因此本记录没有据此改写项目源码，也没有把失败当作通过。

| 目标 | 原 job ID |
|---|---:|
| release aarch64 Linux musl | 158672436871 |
| release aarch64 Linux gnu | 158672436805 |
| release x86_64 Linux musl | 158672436686 |
| release x86_64 Linux gnu | 158672436642 |
| ptrcomp-sandbox aarch64 Linux musl | 158672436780 |
| ptrcomp-sandbox aarch64 Linux gnu | 158672436666 |
| ptrcomp-sandbox x86_64 Linux musl | 158672436856 |
| ptrcomp-sandbox x86_64 Linux gnu | 158672437004 |

原工作流入口：[Rust CI](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51357099854)、[release build](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51357099262)、[architecture convergence](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51357099298)。日志中包含输出脚本的文本；判定失败原因使用实际 Error 行和最终退出码，没有把脚本里尚未执行的 error 模板误当额外失败。

## 读数与元数据的区别

在更新研究 PR #8781 后，PR 返回的 base.sha 是较旧祖先 `f3f73e2a24371ddea2d72e50733649bb4c50d298`。立即复查真实 `refs/heads/main` 和修复 PR #8792，二者均仍指向 8ff72549；compare 显示 f3f73e2 比 8ff 落后 34 个提交。因而没有把该 PR 元数据读数解释成 main 倒退或新主线，也没有据此重置任何分支。

原先 92cb 的 base-merge 门禁失败记录仍保留在此前报告中；本次成功属于新的合并头。8 项发布基础设施失败仍是未完成的发行验证，不能用本地 crate 通过数替代。
