# Joint R1 源安装 exit 124：独立源码与原件诊断

## 结论

原安装 `1a2bb1a8e24-49c7-41f0` 确实失败，不能补写为成功。已上传的安装器与封存包中的 `executor/prepare_install.py` 完全同字：5052 B / `32e690b64654b97f21ad832c27dc8856fe6d8cbf161b5680a219c3de6b45b380`。其 SIGALRM 和 SIGXCPU 处理器都是 `os._exit(124)`，分别在 60 秒墙钟或 40 秒 CPU 软限到达时直接终止。该出口不会经过 Python 的 except、文件上下文清理、RESULT 保存或 stdout 摘要。

实际 normal 是 failed / exit 124 / timed_out false，两流均 0 B 且完整、持久、未截断；RESULT 的原文件读取返回 FileNotFoundError。这与安装器内部硬截止相容。现有原件没有该进程的 CPU 用时或收到的具体信号，故不能把 SIGALRM 认定为唯一已证原因。normal 的 timed_out=false 只说明外层没有把它标成 90 秒 normal 超时；不否定子程序自己的 60 秒闹钟。

最小后续方案由实际库存决定：若全部 241 件源码已经精确落盘，可在新输出目录执行一次独立只读完整源/AST 资格，直接复用这些原字；不必复制源码或修改科学 MF。若缺件、异字、特殊文件或异常链接，保留当前部分安装原状，不原键重放安装器，不覆盖残件。下面分别给出接受条件与需要根另行批准的操作边界。本报告不执行任何恢复或资格。

## 1. 本次绑定的真实输入

| 对象 | 精确身份 |
| --- | --- |
| 原科学源码 MF | 43555 B / a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4 |
| 原 SOURCE_ORIGINALS.zip | 982486 B / f745c0695abf26dd0c4f80867213754f7905eaf3c737a01504a2cb6d8506452a |
| 原安装器 | 5052 B / 32e690b64654b97f21ad832c27dc8856fe6d8cbf161b5680a219c3de6b45b380 |
| 原 normal job | 1a2bb1a8e24-49c7-41f0 |
| 原幂等键 | ndu-joint-raw-gain-source-install-29c21622-v1r1 |
| 原请求 digest | 4c386b4443c652ed78c32cc1d260d4ef91121ed3a5da1401dba231d0c03ef20d |
| 创建 / 终态时间戳 | 1798435409445 / 1798435477244 ms |
| 原宿主 / 解释器 | rog / /usr/bin/python3.14 |
| 原 normal 资源 | 90 秒，256 MiB，1 CPU，nice 15 |
| 内层资源 | CPU 40/45 秒，AS 256 MiB，单文件 16 MiB，60 秒闹钟 |

创建至终态差为 67799 ms。这是 normal 元数据跨度，包含调度等因素；不是已测安装器用户态 wall，也不能用它反推每个阶段耗时。原上传回执分别证明 5052 B 安装器与 982486 B ZIP 的完整 SHA / size，未据上传成功推断安装完成。

精确远端路径：

- 安装器：`/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1r1.PREPARE_SOURCE.py`
- ZIP：`/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1r1.SOURCE_ORIGINALS.zip`
- 已失败安装目标：`/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1r1/source_package`
- 已失败报告目录：`/home/qian-qi/work/ndu-joint-raw-gain-29c21622-v1r1/source_install_once_v1r1`

root 的平面上传路径与原模板的 incoming 路径不同，但 actual argv 指向的安装器完整 SHA 与包内自检 SHA 相同；这不是已发现的语义错配。

## 2. 精确执行顺序及可留下的证据

以下定位均对应已保存的原 `prepare_install.py`，不修改原字。

| 阶段 | 原源码位置 | 可见持久前缀及失败含义 |
| --- | --- | --- |
| 建报告目录 | main 开始，原第 28 行 | exclusive 创建，在内层 limits / timer 之前。目录存在不证明随后步骤成功。 |
| 设 limits 与两个硬退出信号 | 29–32 | 两种信号共用 exit 124；没有信号种类或阶段记录。 |
| 保存 REQUEST | 33 | 在 try 之前；普通错误或硬退出也可能没有 RESULT。 |
| ZIP / MF / installer 身份门 | 35–49 | 全部是 stdlib 字节和路径检查；不导入候选。 |
| 全 241 成员 SHA / EOF / CRC | 50–51 | 每件先完整读取后比 pin，不在此时写目标源码。 |
| 保存 SOURCE_ARCHIVE_READBACK | 52–53 | 若该完整原件实际存在且匹配，证明当时完整包读取已通过；不证明随后安装完成。 |
| 建 source_package | 54 | exclusive；已有目录会拒绝。 |
| 逐文件写入与完整回读 | 55–58 | 每个 xb 写、file fsync、parent fsync、全字读回后才记入内存 installed。最后被打断的文件可能存在但不完整。 |
| 116 件 Python AST / compile-only | 59–63 | 在全部源码写入之后；不 import、不 exec 编译产物。完成列表只在内存。 |
| 241 件 chmod 0444 与同步 | 64–67 | 在全部 AST 完成之后；每件 chmod、file fsync、parent fsync。可在中途硬退出。 |
| RESULT / stdout | 69–75 | 与前述阶段共用同一 60 秒闹钟，没有独立 closing 预算。 |

没有逐文件 checkpoint 日志。不能由目录数量、某一个文件、最后一个 MF 文件、或 stdout 空串决定完成阶段。即使所有源码同字且权限都是 0444，也应把后来的独立验收作为新证据；不能补造原安装器 RESULT 或声称旧 normal 成功。

## 3. 有界工作量与时间压力

本审用标准库读取原 ZIP 的全部成员、CRC/EOF、SHA 和 MF，确认：

- 240 个 payload 加 SOURCE_MANIFEST，一共 241 件，展开 3263438 B。
- 116 件 Python 源；目标根下 31 个不同子目录。
- 对每件源码，安装器先写入 file fsync + parent directory fsync，再于 chmod 阶段做一次 file fsync + parent directory fsync。
- 因此完成路径至少有 482 次源码文件 fsync、482 次源码父目录 fsync；新目标根及 31 个子目录创建另有 64 次目录同步。仅此已是 1028 次 fsync，不含报告目录和 3 个控制文件写入。
- 完整 ZIP 成员读取为预验证 241 次和写入阶段 241 次，此外先单独读取 MF 一次；完整源码字节读回还有 241 次，Python AST 另读 116 次。

以上是源码静态调用计数，不是 syscall trace 或已测延迟分解。共享磁盘、fsync 等待或 CPU 使用分别贡献多少尚未知。文件总字节很小，不能据此假定 60 秒一定足够；反过来也不能据静态数量断言此次必因 fsync 慢而退出。

## 4. 原流程不支持安全原地重放

`directory(report_dir, True)` 与 `directory(destination, True)` 都拒绝已存在路径；`write` 使用 xb。原正常 key 的结果已终结为失败，重新发送同键不是新资格，也不应被当作补完动作。

因此不可做以下任何一项：

- 删除或覆盖旧 report / source_package，再使用同键伪装首次安装。
- 在旧输出里补一份 passed RESULT。
- 对一份大小相同、名字相同但 SHA 未验的残件直接接受。
- 仅提高外层 normal 90 秒；内层仍会在 60 秒硬退出。
- 修改封存的 5052 B 安装器、a293 MF、科学矩阵或阈值后仍沿用原身份。
- 将源安装失败称为模型、FD、dense codec 或新保全表示的实际失败。

## 5. 库存后的最小恢复决策

### A. 全 241 原字已经存在，且目录关系干净

另一个 create-only 输出目录中的独立只读资格可以完成剩余事实。它不重新 import 原模型、不执行编译产物、不打开 INPUT_FILES 指向的私有输入，只读取源码包和已安装源。最低完整检查是：

1. 重新核原 ZIP 整体 bytes/SHA、成员名唯一及 confined、241 件成员的 EOF/CRC/SHA，以及 MF 和包内 installer pin。
2. 对目标完整相对路径集合验精确等于 241 件；不能只验证 MF 列表而忽略目录中的额外可执行源。拒绝 symlink、特殊文件、路径别名或异常链接；完整捕获 modes。
3. 对所有文件做前后 stable stat 与全字 SHA/bytes 核对；对源目录做前后精确 inventory，拒绝检查中变化。文件系统并非事务快照；此门也不声称排除恶意并发的所有 ABA 情形。
4. 用实际 ROG 的 /usr/bin/python3.14 对全部 116 Python 做 AST/compile-only，绝不 exec/import。
5. 保存实际执行请求、前后完整库存、全部 AST 记录、资源用量、错误和新 RESULT；新 normal 两流和退出状态必须完整读回。
6. `original_install_job` 与 `original_install_exit_code:124` 原样绑定，`original_install_success_claimed:false`。新结论仅是当前 installed bytes/AST 完整资格。
7. 0444 是原安装器的结束状态。如果任何件尚非 0444，只读报告必须明列，不能把它称为原权限封口已完成；若根要求完成该后置条件，需另一个显式、已批准的仅元数据操作，不能在只读检查里偷做 chmod。

这条路径保持原源和 MF。科学入口 source_inventory 实际按字节/MF 工作，未读取原 installer RESULT；但 root 的完整审阅、当前 preflight 和独立科学授权仍是必需项，不能由此跳过。

### B. 缺件，但所有已存在件完全同字

当前部分安装保留。最稳妥的新物化是使用新 destination / report namespace 和新来源明确的 source-only 请求，物化相同 241 原字，再完整核验；不能复用已有 destination 的 exclusive installer。若根选择填补 missing-only，则它必须是一份独立审阅的新材料化合同：已存在件只读核同，缺件 O_EXCL 创建，任何 mismatch/特殊文件立即拒绝，全部字节与 AST 再验。该合同不能宣称恢复了旧成功，也不能在未得到库存前自动执行。本报告没有实现或批准该 mutation。

若新外部材料化器优化 fsync，可以在无逐文件 ACK 的情况下，将目录同步集中到最终成功发布前；仍须每个文件数据同步、全部目录项同步、完整回读、最后才发布成功。此处只是可审设计，不是已执行性能结论，也不允许静默削弱原持久性承诺。

### C. 存在异字、额外件、symlink、异常链接或检查中变化

保持旧目录不动并失败。先保存具体差异；不能以名称或大小相似替代 SHA，也不能自动替换。若根授权重新物化，只能用新的 namespace 或另有明确、保留旧原件的操作合同。不能进入原 preflight / science。

### D. 库存自身超时或不完整

仍未知，不能据它缺少结果推断源码缺失或安装未发生。保留其独立 normal 与完整两流。根据已保存前缀安排新的、明确覆盖范围的源资格，不新增科学执行。

## 6. 与 preflight / science 的严格边界

本次全文读了 `preflight.py`、`gain_admission.py` 和 `run_once.py`，并审 `gain_io.source_inventory` / bounded read helpers。

- preflight 是单独原请求：90 秒 normal，内 60 秒 / CPU40,45 / 256 MiB；它检查全部源码和 23 个已声明原输入文件、环境与容量。此任务未运行它或读取那些输入。
- science 的 root review 仍要求同 MF、实际当前主机 preflight 原件、source review、publication 和单次明确授权。安装器失败不能改这些门。
- 原 science 有独立 480/60/540 wall、3 GiB AS 和 500/540 CPU 预算；不是本次 source-only 安装的 60 秒预算。此报告不变更任何科学资源。
- 旧 `verify_saved.py` 的 START 层级问题与独立 causal consumer a08fd747 修订另有报告。本安装失败不能被该 reader 修订解释或修复。

## 7. 本审实际动作、未覆盖范围

实际仅本地读取保存源码、MCP 原件、原 ZIP；做逐字 pin、完整 241 成员 SHA/CRC/EOF 与有限 AST/compile-only。未调用 H、Git、模型、dense codec、native、preflight、reader 或科学函数；没有写 ROG，没有修改任何原源/结果/权限。

root 已准备独立库存 `inspect_installed_source.py`。本审只读其源及请求，核 argv[-1] 与独立脚本完全同字且 AST 可解析，未执行或采纳尚未收到的库存结论。它的 `all_expected_source_bytes_present` 仅是库存门，不含 116 AST、原 chmod 完成或 science 授权。

新目录内 `CHECKS.json` 只计静态身份检查；`DIAGNOSIS.json` 不含安装 PASS。原工具字节复制到 `originals/`，完整来源、SHA 及实际读取范围在 `INPUT_INDEX.json` / `READ_SCOPE.json`。父代理后续取得的 inventory 不被本报告提前认证。

