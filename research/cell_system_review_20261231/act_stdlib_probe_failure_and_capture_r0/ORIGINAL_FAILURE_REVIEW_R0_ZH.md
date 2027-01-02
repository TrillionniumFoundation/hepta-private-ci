# ACT 标准库环境探针：原始失败与退出码采集修复

## 原始结果

R70 的首次 push 运行 `53319279721`、job `165124023832`、attempt 1 最终为 failure。原始外层 artifact `18475995080` 共 118,047 B、37 个成员，SHA256 为 `d048b15bde0f8c242152ec59728f9f4e319d8c990987d6bfe29ed1b54516fe89`。全部原始成员已读取并核对 CRC、长度和完整 SHA，原始日志与完整 run/job/artifact REST 回执一并私密保存。

本次没有运行 HIA、Rust、模型、owner 或候选。环境观察使用 `/usr/bin/python3.12`，版本字符串为 CPython 3.12.3。普通文件扫描在 21 个文件、555,371 B 后，于 `/usr/lib/python3.12/sitecustomize.py` 的 lstat 得到符号链接，报 `FILE_NOT_REGULAR`；没有打开或跟随该链接。链接本身的目标未被记录，不能补推。192 MiB 上限剩余 200,771,221 B，故本次不是容量不足。

这是一份新的现场记录。旧 ACT R1 失败没有同等原始诊断，不能把本次发现追认成旧运行的已证原因。修复方向是明确选择并观察独立解释器，保留普通文件、nofollow、稳定 EOF 和原容量检查；现有 native78 R4 已保存的 3.12.16 环境可作为另一环境的实现参考，仍不能替代下一次运行自己的观察。

## 第二个问题：GitHub Bash 的继承选项

原 job 日志记录了真实 shell 启动命令 `/usr/bin/bash --noprofile --norc -e -o pipefail {0}`。observe 步骤只执行 `set -uo pipefail`，它不会取消已有的 `-e`。观察器返回 1 时，shell 在执行 `rc=$?` 之前结束，原 `PROBE_EXIT_CODE.txt` 没有写出。collector 随后读不到原退出码，按原条件拒绝，日志为 `guard rejection is not a successful process`。

因此原 artifact 没有 `STDLIB_PROBE_RAW.zip`、`STDLIB_PROBE_CLOSED.json`、`COLLECTION_STATE.json`，也没有原退出码文件。这些缺失保持原样，不事后补造。外层的 37 个成员和 job log 是真实保留下来的部分结果。两步设置了 `continue-on-error`，REST step conclusion 为 success；bootstrap 中原 `OBSERVE_OUTCOME`、`COLLECT_OUTCOME` 均为 failure，最终工作流也为 failure。不能单看 step conclusion 接受执行。

## 已完成的修复与验证

新 workflow 将单次外部命令置于 `if command; then rc=0; else rc=$?; fi` 中，完整保存 stdout/stderr 和退出码后，再以原退出码结束。仅 observe 控制流变化；标准库检查、失败条件、收集器、原绑定和资源上限没有放宽。

本机实际进行了 10 次有限 shell 控制流验证：使用与原日志相同的 Bash 启动参数，对原版和修复版分别输入预定退出码 0、1、2、124、137。原版四种非零退出均丢失退出码文件；修复版五种情况均保存准确退出码、完整 stdout/stderr，并保持原 shell 退出码。总墙钟约 0.110 秒。124/137 是测试子进程的预定退出值，不代表实际触发了 timeout 或信号。验证未重跑原探针或 collector，也没有证明另一机器 Bash 二进制相同。

修复后的 workflow SHA256 为 `ffed9510775bb2b3a738ac059435dccbe5db5b7caf06d524e91a730a302d6c22`。原 R70 commit 和原始文件永久保持可读。本次修复不触发新的环境任务；已有一次性操作仍绑定其原提交与父提交，新的实际资格仍需自己的准确绑定。

另一次隔离只读审阅对完整原件执行 173 项结构、身份、字节和结果核对并以 exit0 结束。该“审阅通过”表示准确接受了一个原执行失败、原 collector 不完整的记录，不把失败变为运行资格通过。

## 原始可定位来源

- 原提交：https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4ef693bc37ca94730c9626cc913f6c5f910d0e20
- 原运行：https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53319279721
- 原 workflow：https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4ef693bc37ca94730c9626cc913f6c5f910d0e20/.github/workflows/hepta-act-stdlib-environment-probe-r0.yml
- 公开的有限 shell 修复包包含两种实际 shell body、原始与修复后的完整 workflow、完整差异、冻结清单、10 次 REQUEST/RESULT/流文件及总 RESULT/CLOSED。

本结果闭合本次拒绝定位和退出码控制流修复；ACT Rust/原生宿主资格、后继解释器自己的完整观察、业务任务收益仍分别推进。
