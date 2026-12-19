# HIA 原生 Q24 合并内核：有限执行结果

本目录保留实际 HIA Core、直接生成的 object/ELF、原两主机分片对应的工作负载，以及独立本地原生执行。它验证的是最后一步整数合并；完整 dot product、浮点 ridge、整个网络训练与生产 owner 接入不在此完成范围内。

## 本地实际结果

源码、协议及原生映像在 commit 988805901a2f0a077b113c6f767a0133871fd85a 推送冻结后首次执行。Linux x86-64、CPython 3.12.16、glibc 2.41 上直接加载原 HIA ELF，经 ctypes 调用：

| 检查 | 实际结果 |
|---|---:|
| 原工作负载 | 312/312 精确匹配整数 oracle |
| 新增 signed-i64 / 大整数 / bias 边界 | 36/36 精确匹配 |
| 固定种子的有限随机检查 | 256/256 精确匹配 |
| 正常返回合计 | 604/604 |
| 单独进程的溢出检查 | 8/8 按预期 SIGABRT，退出码 -6 |

312 个原用例中，300 项来自真实两主机 Q24 记录，包括 260 个动作分数与 40 个辅助输出，其余 12 项检查符号、截断和 bias。重复零值、随机整数和旧输入重放不增加独立语义任务数量。全部 604 项 arguments/expected/actual 以十进制字符串保存于 local_execution.records.json.gz，避免大整数经过 JSON 浮点通道丢精度；八个 signal 记录位于 local_execution.json。

本地 campaign 墙钟约 0.578 秒，包含一个正常子进程、八个溢出子进程和记录，不是单次 native-call 延迟，也没有与别的语言或训练算法比较。随后工作区短暂断连，恢复后已读取原始压缩记录、核对 SHA，并逐项以任意精度整数重新计算 604 个结果；这是保存记录复核，没有重新执行 native 程序。

## 实际程序及严格适用域

令 Q=2^24。程序先检查 left+right，再检查 bias*Q，再检查两者的和，最后只做一次向零截断的有符号除法。三个中间量均须属于 signed i64。即使最终数学表达式通过后续抵消可以落回范围，先前中间溢出仍会 trap；其中两项控制明确检查了这种情况。

完整原生 CellHead 以 i128 累加并另查输出界；本程序不替代该完整契约。原收集用例的中间值均在本 i64 子域内。两个 owner 分别先截断再相加不是同一操作，既有反例和本目录 hand cases 保留这一差别。

HIA Core 直接生成 x86-64 object；实际构建未用 LLVM IR、LLVM/C/Rust codegen 或外部 assembler，使用 GNU ld 2.42 链接已有 object。ELF 13,712 字节，唯一导出为 finalize(i64,i64,i64)->i64，唯一动态未解析导入为 abort。编译服务仍由 Python 承载，self_hosted=false；不能称作整个工具链已完全 HIA 自举。

| 原件 | SHA-256 |
|---|---|
| 规范化 Core | 90fe302fe22e8333bc312b395fb38f3b2d0d132a17f0efb1b6a1cb511a269070 |
| object，1,144 B | 66b311aa8a06320b7e4b9689b30fbd257b27a44c1e15faf0142d883cab549f46 |
| ELF，13,712 B | 88e8ed37e46c563da27d809dbd013b42b2581ad4b3c42a679a493d3cfd031160 |
| 本地完整压缩记录，20,219 B | 6b1f67f3e3bc37ac76bcefc301eb804a0d67d3656aa768b671058ad4bab38753 |
| 原服务完整测量原件 SHA | 46150cf928227d9f53c72cc93dcc880c9ec3834b8df66cf4d792b7b20de33aa0 |

build.public.json 为带原始 artifact 身份的构建摘录，仅省略含具体主机路径的 linker/process argv；它不冒充原构建文件的逐字节副本。原构建状态是 emitted-not-executed，后续执行由各自评价/本地执行记录证明。

## 原服务评价与证据范围

原服务对同一个 ELF 分别作 baseline 和 candidate，实际 312-case workload 已完成，outcome=unchanged，未采用候选。两个角色相同不构成优化或提速。原服务完整测量文件现已读回并重组为 1,013,657 字节，SHA 与原 artifact 完全一致。`measurements.json.gz` 保留全部原始字节，压缩大小 33,094 字节。主审查器逐项核对 312 个输入的 baseline/candidate native 与 Core 四类结果，共 1,248 条 observations，均与任意精度整数 oracle 一致；两个原生子进程和两个 reference 子进程均报告完整且退出已确认。详见 `root_service_verification.json` 与上级目录 `verify_hia_service_records.py`。这是原记录复核，没有再次执行远端评价。

Core admission 与 encoding-check 已返回相应 proved 结果；后者主要验证同实现重发机器码的一致性，不能替代独立 ISA 语义证明。当前独立 native proof profile 的 unsigned 范围也不覆盖这里的 signed-i64 程序。上述执行信用只覆盖本轮具体有限用例。

## 复现

在受支持 Linux x86-64 环境运行 python verify_local.py。该命令核对固定输入和映像 SHA，直接执行已有 ELF，并创建新的本地记录；不会重新请求远端服务、编译或采用生产候选。只复核已有记录时应读取压缩 JSON 后以整数除法重算，避免把保存记录核验写成又一次原生执行。

原 workload.json 是首次准备的排版形式，超过输入 artifact 大小上限而被拒绝；实际服务接受 workload_compact.json 的同一 JSON 对象。两份字节与哈希均保留。该输入准入拒绝没有执行科学工作，不改写为运行失败或成功。

这里的实际结果说明 HIA 可以承载这个确定的小内核。它没有解决参数可识别性、单输入泛化、分布式通信收益或全模型训练的其他问题。
