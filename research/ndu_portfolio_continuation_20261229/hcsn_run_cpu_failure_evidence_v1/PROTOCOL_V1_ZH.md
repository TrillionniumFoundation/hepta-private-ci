# CPU 资格编排异常取证修复 V1：执行前候选

## 固定基线与范围

本候选只修改 `tools/hcsn/qualification_20261229/run_cpu.py` 的编排与失败取证。基线为 commit `0b3bc11bfca8ee32417a7e07a99586440f526db2`；原文件 7,641 B，SHA256 `166b2feebc6f53c9d1f50c02b245d372bfb594ba1a33d7ac8d0a521ca8ca6ffc`。原件按字节保存在 `original/run_cpu.py`，同版本 `renewal_inputs.py` 仅作只读审阅证据。候选位于 `candidate/run_cpu.py`；未替换任何 checkout 文件，未运行科学入口。

本包状态为 SOURCE_ONLY。只能在源码审阅通过后运行本包的非模型夹具；真正八入口资格另需已有资源与科学准入。本次不提出重跑八个资格入口。

## 原版真实控制流问题

1. 七个子进程的 `subprocess.run(...capture_output=True,text=True,timeout=180)` 返回后才保存流。超时先抛 `TimeoutExpired`，部分流、当前 section 和末尾 SUMMARY 均被跳过。
2. 结果文件 JSON 解码、非对象 `payload.get`、receipt 匹配异常会跳出整个循环。之前完成的 section 留在内存，后续资格和 SUMMARY 不再发生。
3. 哈希字典 comprehension 必须全部成功才赋值。任一源文件读取失败会丢失已观察的前缀身份，且发生在 SUMMARY 写入之前。
4. unittest 的 StringIO 在正常返回后才写 torch.log。runner 中途异常虽被标记为失败，已有日志仍可丢失。
5. Python 默认 JSON 解析允许 NaN 或过大的浮点指数；这类值若进入 report，最后 `allow_nan=False` 会再次抛错，导致没有可解析 SUMMARY。

这些是源码控制流结论，不是本轮观察到的真实科学失败或重跑结果。

## 最小修复

保留原 schema v4、两 CLI 参数、八入口顺序、源码路径集合、preflight/receipt 函数、torch 1 thread 与 4 tests、theta 42、analytic 41、renewal 1550、positive-weight 195、各成功标志和子进程 180 s 上限。

- 将原计算段移到 `qualify`；main 在 output 目录成功创建后用 try/except/finally 管理 SUMMARY。哈希和 preflight 的原始异常保存后继续抛出，不能写成正常资格完成。
- 源哈希逐项加入 report，并保存当前 active_source。读取失败时已完成身份、失败路径和阶段仍可落盘；不因此启动数值入口。
- 子进程在启动前打开二进制 stdout/stderr 文件，直接写磁盘，不依赖正常返回或文本解码。已真正写入管道/文件的字节得以保存；不声称能恢复子进程尚未 flush 的用户态缓冲。
- 每个 section 先置 failed/returncode=null/result=null，再执行原指令。超时单独记 timed_out；启动、解析、receipt 异常记原 traceback。独立后续 section 可以继续，总报告仍失败，不重试当前任务。
- JSON 对象且可以有限 JSON 序列化后才放入 report。坏 JSON 原文件保留，额外类型/有限性检查属于结果格式验证，不改数值阈值。
- unittest stream 直接写 torch.log，异常时 with 关闭文件后保存失败。
- SUMMARY 先写临时文件、flush/fsync、同目录替换。源阶段原始异常存在时，SUMMARY 写入异常只报到 stderr，不掩盖原始异常。退出成功要求 preflight 为真、至少有一项 section、所有 section 通过且无顶层异常。

此修复不提供任意 kill/power-loss 的事务保证；目录自身不可创建、模块导入前失败或存储不可写时不能保证 SUMMARY。fsync 的对象是临时文件，未声称目录级掉电原子性。原 subprocess 的直接子进程 timeout 语义保持；不新增全进程树回收器或宣称其后代已静止。没有新增源后验哈希、训练、模型调用或自动重试。

## 非模型夹具：17 项

`test_run_cpu_failures.py` 只读取候选源码，临时创建所有身份文件和七个 toy Python 文件。preflight/receipt 在临时测试进程中显式替代；full-toy 两例中的 numpy/scipy/torch/mpmath 都是 stdlib ModuleType stub，unittest 为四个空操作 FunctionTestCase。不会导入真实科学包或权重。

覆盖成功的原始二进制流、真实 timeout 部分流、坏 JSON 原件、非对象 JSON、NaN 与指数溢出、缺结果、非零退出、源哈希中断前缀、preflight 拒绝/异常、receipt 异常、spawn 异常、SUMMARY replace 错误不掩盖源错误、七个 toy 分支继续执行、unittest 半日志、原 renewal 计数门与 receipt 门。

timeout 夹具确认被测调用仍传 180 s，**仅在测试包装器**将 toy 子进程等待缩为 0.5 s；生产候选保持 180 s。17 个 unittest 方法包含一个双输入 nonfinite subTest。完整执行记录尚不存在，不能将 AST/字节核对写为 17/17 通过。

拟议唯一非模型命令（本候选尚未执行）：

```text
/usr/bin/python3 -I -S -B test_run_cpu_failures.py --candidate candidate/run_cpu.py
```

夹具若获准，建议 1 CPU、128 MiB、30 s 外层上限；不调用原八科学入口。标准库测试临时目录只含 toy 来源和产物。成功/失败 stdout、stderr 与权威退出码由实际执行器保存。本包源码审阅阶段只 AST、比较原/新 gate 与路径，零候选 import、零 fixture/模型/native 执行。

## 集成分组

先审并落编排修复，再单独审并落有意义的异常 fixture。两组均低于 AGENTS 每逻辑改动 500 行建议；运行科学、全仓测试和其他无关源不属于本次修复。最终 repo 集成由唯一 writer 完成并执行要求的 just fmt，不能把候选目录的 AST 检查替代格式门。
