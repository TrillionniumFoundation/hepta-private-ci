# Gaussian Pairwise R1 编译封套独立静审

## 结论与范围

在下述固定源码范围内，未发现阻断此限定编译门的必改实现问题。该结论支持继续按已冻结封套取得官方解析、验证、目标代码生成和链接的实际证据；它本身不构成编译通过记录，更不构成 VM、原生数值、完整状态帧、学习或 owner 资格。本次审阅没有导入 Hepta、调用编译器、链接器或执行候选。

审阅对象为 `RUN_OFFICIAL_BUILD_ONLY_R1.py`（28,834 字节，SHA256 `356e30dc757516956f46a1c5ac2dc40aad62948f151431c5a9b403cc918a8554`，Git blob `766b87098ff99d1bcad1b480a0acbb56ef1aa674`）与 `BUILD_PROTOCOL_R1.json`（8,982 字节，SHA256 `834428ea37693a68d1b3440c25ad26027fe63e5daf77d8789bad94c3564295ed`，Git blob `822945fc4682a8090e64e0ed9d848026407bab8c`）。另读实际清单、R1 profile 源码及固定 Hepta `4959d90065628ef211531e7272e74d4f980d11b3` 的原编译和进程捕获实现。

## 源身份与实际调用链

候选导入发生在隔离、无 site、禁写 bytecode 的解释器内，先检查完整候选命名空间、原基底、依赖和工具身份。原基底与候选副本分开，既有 scalar/GEMM 选择保留；新增选择为显式 `gaussian33-pairwise-rne-r1`。R1 的 16 函数、147 块、1,159 个操作加终结指令及两个 borrowed-buffer 导出均被核对。原始 Core 文本、规范化 Core、验证报告、对象、机器文本和实际 ELF 被分别保管。

直接入口先调用原 `assemble_program` 与 `verify_program`，再调用一次 `emit_program_machine`。原 `compile_program_machine` 会以完整程序重新生成并比较对象，所以成功路径要求两次 emission 的进入及成功返回、一次 compile 的进入及成功返回。profile 内发生的额外 assembly/verification 不被折成一次；代码对象级轨迹保留其实际次数，最多 512 条事件。

原链接器固定为 GNU ld。原实现先查询版本，再执行 shared link；封套要求两条原命令都完成且返回 0，并保留 parent-death guard 的记录。实际 ELF 字节与原编译回执的长度、SHA256、导出及 profile 对应。这里只生成和检查 ELF；没有 dlopen 候选、调用导出、模型打包、模型 forward、evaluate、adopt 或 owner 创建。

## 原进程清理和资源边界

已核原 `clang_capture.run_bounded` 在 Linux 使用 `waitid(WNOWAIT)` 观察仍持有的原 leader，在最终信号之前不回收其 PID；原清理路径消费一次进程组终止权限，再回收 leader。失败清理不会以相同数字 PGID 再次发送信号。原 `hia_agent_exec` 设置父进程退出时的 SIGKILL，并核父 PID 后 exec 原 linker。封套复用这些实现，没有自建替代的数字 PID 清理逻辑。

每进程 CPU 为 120/130 秒、地址空间 2 GiB、单文件 32 MiB；150 秒墙钟触发器与外部 180 秒监督界分别保留。链接阶段从剩余绝对预算派生上限，并保留原版本查询 10 秒、原链接 60 秒的子界。CPU 和地址空间不是进程树聚合额度，周期性目录字节监控不是原子磁盘配额，进程组清理也不证明逃逸后代被隔离。协议已明确这些限制。

成功路径中的计时器覆盖原编译、后验身份核验、封闭归档构建、所有成员读回、CRC、RESULT、日志及目录 fsync，最后仍调用截止和空间检查后才关闭计时器。实际验收必须联合原外层退出 0、完整 CLOSED/RESULT、归档读回及无 FAILURE；仅看到对象、ELF 或 RESULT 不够。失败捕获可能保留部分原件，不能由已发终止请求推断所有证据完整或进程已经闭合。

## 一项协议措辞需要限定

协议 `official_build_sequence` 第 9 步写有“归档后再次验证源树”。实际 runner 的输入、工具、原基底、候选和依赖后验检查位于归档之前；归档完成后重新检查的是临时产物树的命名空间、长度和字节。

因此，这个版本准确支持“编译前后完整 source/tool/dependency guard，以及归档后的产物一致性复核”。它没有再次执行归档后的候选源全树扫描。该差异不改变已经固定的编译输入或本门的数值范围；对外报告应采用上述实际口径，不额外宣称覆盖最后归档区间的源文件变化。

## 独立读取的原实现索引

以下路径均来自 Hepta 固定提交 `4959d90065628ef211531e7272e74d4f980d11b3`：

| 文件 | Git blob | 本次核验重点 |
|---|---|---|
| `hepta/hia_program_native.py` | `505343fd31b49fedcd1278fff05cd25532f0dc4f` | 独立重 emission、GNU ld 两调用、实际 ELF 检查、截止及发布回读 |
| `hepta/clang_capture.py` | `6b6c431c6dd5c34ccef6180906c9a4b945d5e188` | WNOWAIT、一次清理、日志上限、异常和剩余截止 |
| `hepta/hia_agent_exec.py` | `88fd9fd335286fc6e2aaf11cd26c116d4f568018` | PDEATHSIG、父 PID 再核、原工具 exec |
| `hepta/hia_agent_assembly.py` | `e197a77670b72a37b5e2ec34b8f8b7f76f8c06fa` | 原 bytes/str 输入及 assemble API 合同 |
| `hepta/hia_scan_simd.py` | `b532d6a9f4e4ebd26d3d33f8ce5c406124e03827` | profile 的原 host 能力检查 |

本次没有重新证明整个编译器、SSE2 叶、软件除法或 Gaussian 递推的正确性。已有 R0 静态数学审查、R1 minimum-normal 边界修订、后续编译及数值门各保留自己的源码和证据身份。
