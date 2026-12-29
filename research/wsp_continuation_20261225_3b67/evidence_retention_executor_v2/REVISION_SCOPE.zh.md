# 执行器 v2：启动前最后一次时钟检查

这是独立维护版本，不覆盖已发布的 v1 源码、首轮结果或原件。父版本出版提交为 `0c809281bb9b7d788ee4c7619f4390f9743d341f`，维护科学源 manifest 为 `91d25a2273adb3b32f7fc8ca3e89866413b92359559343daa335863c0a3da34e`，原执行器 manifest 为 `5401e630b39d18cc68a898314b9fc571834c502d2d3cfa71006b354b9afb3e30`。

## 已发现的边界

原执行器在写入并 fsync CHILD_INTENT、创建 stdout/stderr 之前计算 remaining。若这些 I/O 消耗了最后的时间，原代码仍会进入 Popen。首轮实际完成与原 10 个虚拟返回、4 个受控进程通过，证明的是该次执行和已覆盖的保全行为；它不证明所有 I/O 调度下都有一般 30 秒启动或结束上界。该静态问题在原首轮之后提出，原成功结果不重标为 v2 的结果。

新 `launch_before_deadline` 在调用给定 launcher 的紧前位置重新读取时钟。`execute_once.py` 在原两个输出文件已经打开之后通过该函数启动原来的子进程；函数内部从读取时钟到调用 launcher 之间没有日志或文件 I/O。记录和资源限额、原输入和原 10+4 任务均不改；本轮明确不再执行它们。精确差异保存在 V1_TO_V2.patch。

该合同是 deadline accounting 和观察时点的准入拒绝，不是硬实时。父进程的阻塞 I/O、OS 调度和 Popen 本身没有被异步 alarm 中断，最后一次 clock 读取与操作系统实际创建进程不是原子操作。30 秒参与准入与等待的剩余时间计算；失败清理及归档在该预算外。不能将这个修补解释为消除了任意调度延迟或所有进程创建竞态。

## 唯一拟议窄资格

完整源码和执行计划发布后，只运行 LAUNCH_GATE_PLAN.json 的三个固定 fake-clock 情形。三者原初始检查都尚有 1 秒；模拟日志和文件 I/O 后，时钟分别是 31、29.75、30 秒，deadline 固定为 30 秒。预期 fake launcher 次数分别是 0、1、0。资格调用真实新 helper，使用纯虚拟 launcher，不调用 Popen、不 sleep、不读取模型、标签、私有媒体或原 WSP 记录。每例 INTENT 和 RETURNED 都在断言前单独 create-only 落盘并 fsync。

实际外层 `execute_launch_gate_qualification.py` 单次启动这一个纯资格子进程：精确 CPython 3.12.16、完整源清单准入、源码快照、新进程组、5 秒准入/等待预算、CPU 2/3 秒、128 MiB AS、4 MiB 文件上限、0 retry。它也使用新的最后时钟门，清理及完整原件 ZIP 在工作预算外。所有失败前缀、stdout/stderr、执行收据和归档均保留，32 MiB 是归档后的传输门；存储自身失败时只报告实际幸存原件。

命令形式（只有 root 完整发布后才能替换实际 pin 并执行）：

```text
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12 -I -S -B execute_launch_gate_qualification.py --manifest-sha256 <完整新清单SHA256> --source-commit <完整新出版Git提交> --output <不存在且位于源码外的目录>
```

本轮不运行 execute_once.py 的原维护主体，不重放 10+4，不运行 ACT 72 头、WSP 592 记录或 native 模型。这三个用例仅验证有限的后置准入行为；生产 OS 调度边界和一般硬截止性质不在证明范围内。
