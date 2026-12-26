# Canary 原生测试与格式修复：来源分开的验证记录

日期：2026-12-21。机器可读原件：[CANARY_NATIVE_VALIDATION.json](CANARY_NATIVE_VALIDATION.json)。

## 已确认的原生测试证据

原 PR #8779 head 为 `020701128df50632221f2c81f5c5ea9ece806256`。GitHub API 对该提交的检查记录与 job steps 独立核验显示：

| 资格 | 已核验结果 | 原件 |
|---|---|---|
| Architecture convergence，source-head | 步骤 19 `Module lifecycle generations and migration rollback` 为 `completed/success` | [source-head job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50939930111/job/157253200087) |
| Architecture convergence，base-merge | 同一步骤为 `completed/success` | [base-merge job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50939930111/job/157253200758) |

固定提交的 [workflow 定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020701128df50632221f2c81f5c5ea9ece806256/.github/workflows/hepta-architecture-convergence.yml) 在该步骤中调用 `scripts/hepta_ci_exec.py --minimum-tests 1`，执行 **`just test --locked -p codex-hepta-plasticity --lib`**。这是真实目标 crate 测试所在步骤成功的证据；本记录没有取得完整日志逐项核对测试名称或数量，也没有把整个 job 宣称为通过。核验时两个完整 job 仍为 `in_progress`。

已有 71 项 Python readiness/audit 测试与这里的原生测试覆盖不同对象，不能用前者替代后者。其他 CI job 的失败或待完成状态也没有被此记录覆盖成全绿。

## Pocket4 的实际执行

沿原搜索 job `1a29b52448f-d253-6f20` 取回结果，没有重派。只读检查十个既有 checkout 后，没有把它们当作本 PR 的 exact source，也没有修改它们。正常 HTTPS Git clone 成功，随后在独立目录 `/home/alex/hepta-cell-audit-aaa23-canary-v1/source` checkout 原提交 `0207011…`，完整仓库 HEAD 与请求一致，格式化前 worktree 干净。详情见 [来源取得记录](CANARY_SOURCE_ACQUISITION.json) 与 [exact checkout 记录](CANARY_EXACT_CHECKOUT.json)。

一次 checkout 日志读取遇到 SSH 连接中断；随后对同一个 durable job `1a29b55156d-d253-6f7a` 读取终态，确认为 `succeeded`、exit 0、输出完整。没有因此另起一个 checkout。全过程没有放宽 TLS、权限或源码契约，也没有使用 stub workspace。

主机已经安装项目固定的 **Rust 1.96.0**，对应 `rustfmt 1.9.0-stable (ac68faa20c 2026-05-25)`。先从 GitHub 原提交逐 blob 核验两个变更源文件、`rustfmt.toml` 和 `rust-toolchain.toml`，再使用相同 edition、配置及仓库 formatter 参数执行：

1. 原文件 `rustfmt --check` 返回 1，复现格式失败。
2. 实际 rustfmt 返回 0。
3. 格式化后 `rustfmt --check` 返回 0。

随后在完整 exact checkout 的 `codex-rs` 中执行仓库入口，均返回 0：

```text
just fmt --base 95db28a351a65fe6b274d38c3eac8ad2213c71f8
just fmt --check --base 95db28a351a65fe6b274d38c3eac8ad2213c71f8
git diff --check
```

仓库入口的输出与独立精确源文件格式化的结果逐字节一致。原配置明确允许的 stable `imports_granularity` warning 保留在 [直接 formatter 原件](CANARY_FORMAT_RESULT.json) 中；未通过更改配置消除告警。[完整仓库 formatter 原件](CANARY_REPOSITORY_FORMAT_RESULT.json) 同时记录唯一变更文件。

## 已交付和推送的修复

[CANARY_RUSTFMT.patch](CANARY_RUSTFMT.patch) 共 5,164 bytes，SHA-256 为 `4df0ad34be25de261bdda8b96ef27b9ab5669af4e0235366d43d9e3fbc15f177`。

`topology_canary.rs` 字节未变；只有 `topology_canary_regression_tests.rs` 的格式变化，格式化后 SHA-256 为 `b09f464158de74ecb86820de7596ce624f931afed4e700659afbcac7dc73c171`。根代理通过 `git apply --check` 后应用，并发布 [格式提交 f20712c54d9dc81a284d08dc4714d8e6e7784704](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f20712c54d9dc81a284d08dc4714d8e6e7784704)。随后再次读取该新提交的两个 GitHub 源文件，其 Git blob 分别为 `96fd988b6c786875855c41187a01f185d63dc99b`、`1825460da933d3cb4493e9441a6f507696e023ee`，与本地仓库文件计算出的 blob 相同。

本次没有改动冻结的 `native_gate_pair/*.py`，也没有修改其他用户 checkout 或训练进程。

## 明确保留的范围

此次本机未重跑目标 Rust 测试或 `just fix`。原目标 CI 步骤已成功，任务随后优先要求关闭格式问题；Pocket4 当前 PATH 的 `cargo nextest --version` 返回 101，错误为 `no such command: nextest`，因此没有把不存在的本机测试运行写成通过，也没有为重复编译安装额外工具或运行全仓测试。格式化后没有重跑测试。

**当前结论是：旧 `0207011…` 的目标原生 CI 步骤成功；新 `f20712c…` 的源文件与实际通过检查的 Rust 1.96 formatter 输出相同。新 head 的原生测试结果、scoped lint 及完整 CI 完成状态仍需由对应的新执行记录确认。**
