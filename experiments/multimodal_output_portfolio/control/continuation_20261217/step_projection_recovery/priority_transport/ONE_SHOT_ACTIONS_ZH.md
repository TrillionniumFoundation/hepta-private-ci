# 两组新接口的一次性 CPU Actions 验证说明

## 1. 本次范围与冻结状态

本次只执行两组已经逐份静审的新接口检查：

| 检查 | 冻结 verifier | 冻结 bounded runner | 预声明范围 |
| --- | --- | --- | --- |
| Priority integration | `d1b54c948194587cd59eef28bb5d0c1cbba7d157` | `492c7ec0bd0cd9aa399ee9c264c8aa47b7b52951` | I1–I5：镜像、失败留存、七个 wrapper stub、三个短标准库 child、三个无真实进程的 phase 模拟 |
| Scoped science evidence interface | `6bf854bb4f4f7da62b809bc9b5747561b051099b` | `0ab2855213bb6aab69ac68291968d9773a071420` | 5 个合法输入与 15 个拒绝输入；模拟的 provider/文件/三锚接口 |

两组检查使用 synthetic bytes。第二组为装载既有接口而需要 NumPy，但不重算原数值结果，不读取真实训练数组，也不反序列化 PT 文件。它们不执行模型、旧 T1–T8、原 18 格科学实验、HIA 原生评估或新的云 provider 请求。

本说明写成时，维护代理已报告：helper/workflow 在提交 [66d4bf66e7e0cd7f9361d86bbc97846ee429c9be](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/66d4bf66e7e0cd7f9361d86bbc97846ee429c9be) 发布，唯一 RUN 文件在提交 [e226be5debb3fce0dff3cfe1c3c8c70bae51695f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e226be5debb3fce0dff3cfe1c3c8c70bae51695f) 发布。这里记录提交身份，**不把提交或触发当作检查通过**；实际 run/job、终态和下载后原件核验应另存回执。

## 2. 执行闭包

[RUN_PRIORITY_INTERFACES_20261217.json](RUN_PRIORITY_INTERFACES_20261217.json) 的冻结 Git blob 是 `83012e9931be1957551425aa2f5e04e299a115ad`。它逐项绑定 36 个不同路径、合计 459887 字节，包含两个原 runner 的全部输入、两份协议、两份 source manifest、helper、workflow、格式入口及依赖锁。

| 对象 | 冻结 Git blob |
| --- | --- |
| `priority_interfaces_ci.py` | `871800b9d05ccd4e28269892aaf248a06370d091` |
| `.github/workflows/ndu-priority-interfaces-engineering.yml` | `6799ada1f4ba6682faea24112ea29d2f95a473c9` |
| 已冻结的 `priority_phase.py` | `b6e6ffa8e1fad77d9f23b217582d38409198567e` |
| 原 `requirements_cpu.lock` | `289f1d16a94510d97255b08926dca12d01303c1f` |
| 独立静态闭包审阅 | `72cddf4672c572ca3a597607d5ccd70835e56eb7` |

独立审阅全文读了 helper/workflow/RUN/phase，并以 JavaScript 字段核对检查了 36 个唯一路径、总字节数、scope 的 17 个 Git pins 和 integration 的 6 组 bytes/SHA。它没有执行 Python AST、YAML parser、import、安装、child、H 或任何 gate，也没有声称重新独立散列了全部 36 个源文件正文。详见[独立原始审阅对象](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/72cddf4672c572ca3a597607d5ccd70835e56eb7)。

RUN 的 `source_code_commit` 与 `format_base` 为 `dd7bd13a68f8ad74f08c7cf4afdcd752c699f35d`。前者明确只是旧布局和依赖基线；新源与 workflow 由各自 pins 绑定，不能理解成它们都已存在于该旧提交。

## 3. 触发与资源

工作流仅接受研究分支 `research/ndu-controlled-generation-20261213` 上对本目录 `RUN_PRIORITY_INTERFACES_20261217.json` 的 push。没有 schedule 或 workflow_dispatch。执行端要求 `GITHUB_RUN_ATTEMPT=1`，并核事件 SHA、checkout HEAD、RUN 的 Git 对象与源快照。这里的“一次性”是本次冻结 RUN 的操作合同；并非声称 GitHub 永远无法再次收到对同一路径的人工修改。

后续原件、说明和结果提交不修改 RUN，也不改既有 required gates。失败需要保存实际原因并评估具体修复；不自动重试、不取消别人的 run、不把失败通过改变门槛变成成功。

| 项目 | 本次预算/版本 |
| --- | --- |
| GitHub job | Ubuntu 24.04；总 job cap 10 分钟 |
| Python / just | CPython 3.12.16 / just 1.51.0；官方 actions 固定 SHA |
| 原 integration child | 1 CPU；AS 256 MiB；CPU 5/6 秒；wall 10 秒；cleanup 2 秒 |
| 原 scope child | 1 CPU；nice 15；CORE 0；AS 1 GiB；CPU 8/9 秒；wall 15 秒；cleanup 2 秒 |
| 每个外层 gate launcher | 30 秒，包含源准入、原 runner 启动与回执读取；不扩大原 child 预算 |
| 格式阶段 | 90 秒 |
| 安装阶段 | 合计 240 秒；零重试 |
| 归档验收 | 最终 payload 包络 32 MiB，其中清单预留 2 MiB；不是文件系统 quota |

Integration 中 CORE 0 由原 runner 设置，但其 observed limits 未记录这一项，且该 runner 不设置 nice；不能把 scope 的观测合同挪用给 integration。外层进程组的退出也不能替代对内层独立拥有的 child/group 原回执的检查。

安装只抽取原锁中的唯一 NumPy 2.4.6 行，建立新的 venv，使用指定 wheel、require-hashes、no-deps、no-cache、retries=0。wheel SHA256 为 `90f9849678c75fe7afa2d348ac842c168b0a4d3d61919687216dfc547976d853`；不安装 Torch。安装报告与 scope 的实际 NumPy 版本必须匹配。历史本地 NumPy 2.3.5 是不同环境记录；本次不是原科学数值结果的跨版本复算。

## 4. 格式和失败原件

格式阶段实际进入 `codex-rs` 执行：

```text
just fmt --base dd7bd13a68f8ad74f08c7cf4afdcd752c699f35d
git diff --exit-code
```

既有 `scripts/format.py` 不把 experiments Python 或 workflow YAML 归给 Ruff owner。因此 actual just fmt 的成功不能写成“本轮 experiments 文件已经由 Ruff 格式化”。

两个 gate 在共同 preflight/format 成功后分别执行。第一组失败不屏蔽第二组；安装失败则不能声称第二组已运行。上传以 always 方式保存实际存在的原 stdout/stderr/receipt、source snapshots、隐藏 workflow、逐文件清单和步骤状态；失败的 checkout/setup 可能使原件不完整，必须如实保留缺失。

原 integration fixture 使用的临时测试树正常退出后会被清理；中途失败也可能没有完整 verification JSON。保留下来的外层日志、源快照和 receipt 不等于保留了所有中间测试文件。

## 5. 结果验收边界

只有实际 job 完成、两个原 runner 的结果与资源回执相符、事件身份和全部 pins 一致，才可报告相应接口 gate 通过。下载 artifact 后还需要核对原 ZIP 的 SHA、成员集合、隐藏文件、逐成员 bytes/SHA 及源清单；runner 上的归档成功不能代替这一步。

这两组接口即使通过，也只支持相应字节传输/分层证据边界及失败处理。它们不使缺失的原科学输出出现，不证明 24 个包实际容纳了完整 167 文件，不证明模型质量改善，也不证明原 provider 的 collect/release 已完成。真实恢复仍须按照既有协议先取得三锚和原文件，再做相应层级与科学审阅。
