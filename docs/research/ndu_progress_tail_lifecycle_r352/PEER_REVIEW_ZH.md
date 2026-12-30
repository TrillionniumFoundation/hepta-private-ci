# progress_tail_ndu_v1 调用首错保留：最小后继维护修复

## 交付状态

最终候选为 `candidate/qualify_tail.py`，**14111 字节 / SHA256 b839f0921d8e8bf1452a1aec9b3bc8cedeb28ee844dc22bfd17873d906ce461b**。修复只涉及 `invoke` 及 `main` 外层异常记录接合；全部图生成、菜单、采样或数值公式、Rust probe、独立 reference、容差、预算和通过门未改。

这份资格器候选仍为 **SOURCE_ONLY，未运行真实 probe 或科学 main**。已执行的是维护函数的标准库 mock 回归：第一阶段 31 个固定用例、766 项检查全部通过；第二阶段仅检查最后的 caller 修订，4 个用例、23 项检查全部通过。总计 789 个检查，但不将其称作 35 次科学资格，也不将它们与旧 63 次 native 实际混算。

原研究源、原实际和 V1 维护候选及其全部回归原件均保留。没有 H、普通 Git ref 写入、Rust/native 构建、真实子进程、模型、优化、求根或 reference 重放。

## 1. 精确父件与范围

固定父提交：`0b3bc11bfca8ee32417a7e07a99586440f526db2`。

父路径：`research/ndu_portfolio_continuation_20261229/rust_moment_ndu/progress_tail_ndu_v1/qualify_tail.py`。

父 Git blob：`20b2ccbcf618d5abe00bddbc699f09438ddfecf3`；9860 字节；SHA256 `264578f8a84348e9f1ceb279a1a2fdb27336d85170e4a9b4912672de4efa3ecb`。它与此前完整审计包 `5e302070707a363c889d9c60196efb0570f527b2` 中该路径原字一致。本次没有把覆盖标签改为其他主树或 Root 当前工作分支。

父 `invoke` 先把 launch/wait 异常存入局部 failure，但其 `finally` 中的 `poll/kill/wait` 不受保护。三文件 `with` 退出时的关闭也在该异常捕获之外；最后 `write_json(RECEIPT)` 又可能失败。因此原首错可以消失，甚至 RECEIPT 根本没有产生。这里是实际可达的维护缺陷，不是数学结果错误。

本次完整阅读 `prior_checks.py::compare_prior` 的调用合同。它只消费成功 receipt 的 `wall_seconds`，没有额外严格 key whitelist；`main` 原正常/非零返回 gate 与数值比较保持原文。

## 2. 最终修复

### 首错对象与后续错误分离

`invoke` 保存第一个原异常对象、原 traceback 和发生位置。每个后续 poll、kill、cleanup wait、输入/输出文件关闭、身份读取和 RECEIPT 写/关闭错误各自追加，不能替代首个对象。每个已返回文件句柄只作一次关闭尝试；关闭抛错记录为未确认，没有偷偷重试或宣称已关闭。

process poll 失败意味着“是否仍活未知”，不能据此当作已经终止。候选仍独立尝试 kill 与 cleanup wait；其中任一失败不会阻止另一步和其他文件的关闭。没有修改进程组或新增子进程。

原输入写入和身份读取的 `with` 生命周期改为显式 try/finally，以避免 read/write 与 close 双故障时覆盖首错。输入的成功字节和文件名不变；短写只推进已成功的字节，零进展或超长返回明确拒绝。

### 失败回执与 caller

正常成功仍返回原 receipt 字典，正常零返回码和非零返回码的全部原字段、完整 JSON 字节及四个产物字节均通过 before/after mock 对比。开始时间仍在输入写入后，原 `wall_seconds` 口径保留。

出现基础设施异常时，候选先尝试 create-only 写 RECEIPT，再抛出原首错。timeout 也保存原 TimeoutExpired，timed_out=true。因为函数不再吞掉首错，任何 I/O 或监控失败都不能在 returncode 恰为 0 时被误当成资格成功；调用者外层失败报告接住原异常。

RECEIPT 写入/关闭失败时，原部分文件保留，不重写。最终错误快照通过原异常的 `progress_tail_receipt` 交给 `main` 外层报告的 `invocation_failure`。尤其 RECEIPT 已写完整、但关闭随后失败时，文件中的快照早于关闭结果；外层报告中的最终快照才包含该错误。不能只看到旧快照的 failure=null 就忽略整个调用已经抛错。

收尾检查发现维护 V1 的 caller 仍先调用 `str(error)`，可能再次遮掉不可渲染的首错。最终 V2 先取保存快照，对这类 invocation failure 直接消费其已有 type/message/traceback，避免二次渲染。没有 invocation snapshot 的其他原异常保留原处理分支。V1 原文件和实际回归没有覆盖或删除。

### 成功与失败兼容性

| 对象 | 保持或变化 |
|---|---|
| 成功 `invoke` 返回类型/原字段/文件字节 | 保持；两种返回码逐字验证 |
| `subprocess.Popen` argv、stdin/stdout/stderr、进程组 | 保持 |
| 初始 wait timeout | 保持 45 秒 |
| 63 件科学菜单、解码、reference、阈值 | 原字保持 |
| 原 `write_json`、`source_identity` 函数 | 原字/AST 保持 |
| `main` 除外层异常 handler 外 | AST 全相同 |
| 首次 I/O/监控/timeout 错误 | 保存回执后按原对象抛出，保留已完成前缀并失败退出 |
| 未开始 Popen 的失败 | launch_attempts=0，不伪称已尝试启动 |
| RECEIPT 失败 | 保部分文件和最终 caller 快照，不替换首错 |

不将原 cleanup `wait()` 改成新的定时器或异步终止方案；它仍依赖原外层 whole-tree 时间帽。45 秒是原首个 wait 的限制，不能冒称函数所有收口步骤的独立硬上界。本次 mock 不验证真实操作系统的进程清理时延。

## 3. 实际回归及原件

### 第一阶段：31 用例 / 766 检查

实际一次运行 `REGRESSION.py`，退出 0，内部 0.8691098679992137 秒。完整结果 811160 字节 / SHA256 `b6dccb90036c040e004d0762dd8c26a758171b91353b8ee37f67df898ddf959c`，stdout 97 字节，stderr 0 字节。

该程序从父本/候选 AST 精确选择 `invoke` 和原 `write_json` 定义，注入假 Popen 和有界文件包装器。没有 import 原科学依赖，也没有运行 `main`。测试真实使用标准库临时文件保留部分字节，但所有进程行为都是 mock。

- 两组正常 before/after 对：returncode 0 与 7。成功 receipt 对象、JSON 文件及输入/stdout/stderr 全字相同。
- 三个原版双故障见证：wait 首错随后 poll 失败、wait 首错随后关闭失败、wait 首错随后 RECEIPT 写入失败。三例都真实观察到旧版抛出了次错；这三次预期缺陷不是隐藏的测试失败。
- 24 个候选故障/短写用例覆盖 Popen、wait、timeout、poll、kill、cleanup wait、三流 open/close、输入 write/close、短写/零写/超长返回、身份 read/close、RECEIPT open/write/close、原错加回执双故障、KeyboardInterrupt 和不可渲染异常。

每个被注入的原首错均通过对象 identity 检查保留；后续故障逐条进入 secondary_errors。所有句柄关闭尝试独立继续且不重试同一 mock handle。fixture 实际文件完整保留；它们是合成诊断字节，不能当作真实 probe stdout。

### 第二阶段：4 用例 / 23 检查

最终 V2 只改 caller。`CALLER_REGRESSION.py` 一次运行退出 0，内部 0.12964709699735977 秒。完整结果 15058 字节 / SHA256 `0fa5c178474835ac1dd123d656a623b5d25f9433fb8fad127fe93b78c40ca8a3`。它没有重复第一阶段 31 个函数用例。

四项分别为：V1 caller 的不可渲染异常覆盖见证；V2 不可渲染异常；V2 普通 invocation failure 和其两个 RECEIPT 次错；非 invocation ValueError 的原兼容分支。另核对最终 `invoke` 全文与第一阶段执行过的候选完全相同，`main` 除最终 handler 之外与原父本完全相同，以及全部输入前后身份不变。

这项分开记账避免把 V1 的整文件 hash 冒充最终 V2 整文件资格：第一阶段支持原字相同的 invoke，第二阶段支持最终 caller；完整的真实 native 科学仍未执行。

## 4. 采用边界

此包是后继维护候选和 mock 实际，不是对旧已冻结资格源码的覆盖。`SOURCE_CANDIDATE_V1.json`、原 INPUT/preflight/旧请求和已有 native 结果没有修改。若将来运行真正资格，应由 Root 另冻该后继源码身份与正常请求；旧 source gate 会正确拒绝直接拿新文件冒充旧 pin。

本次没有扩展 NDU eligibility、改变 HCSN publication guard 或重新证明神经/生产优势。也没有扩大到整个 qualifier 的所有其他 JSON 出口：`main` 原最后 QUALIFICATION 写入和其他科学文件 helper 仍是原文。本包声明的是所修 `invoke` 生命周期与它的最终诊断接合，不是任意文件系统耗尽时仍必能持久化全部证据的保证。

## 5. 文件

最终完整源与 `MINIMAL_FROM_PARENT.patch`、窄 `NARROW_FROM_V1.patch` 随包；父本及 provenance、V1 完整候选/patch/协议/测试代码/实际输出、所有 fixture 原文件、V2 窄测试及实际输出均保留。Root 可逐字审阅并选择采用；本代理未写普通 ref。
