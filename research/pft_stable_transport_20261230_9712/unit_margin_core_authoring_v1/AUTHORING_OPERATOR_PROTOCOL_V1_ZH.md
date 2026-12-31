# 72 对独立 oracle 作者程序：有界 operator V1

## 当前状态

本包只有待审源码、固定请求、输入原字节副本及元数据；没有运行 operator、作者源、oracle、Core、HIA、native、测试或编译。根线程完成源码审阅后，才可按 INVOCATION_V1.private.json 准入唯一一次作者生成。没有新增测试套件。

## 唯一运行内容

执行冻结的 author_unit_margin_vectors_v1.py 一次，最多完成固定 72 对输入的 expected oracle。该源通过 sign/exponent/fraction 将 F32 还原为 2^-149 整数单位；不解释 Core，不调用 HIA/native，不加载模型。Core 只作为有界字节输入读取和 SHA 绑定。

Core 保持 7,231 B、SHA 10d468740291025b8175175c95c4f0e68c6d2de7947d7e18800eb51730209500；
作者源保持 10,402 B、SHA debdb6f725ad4113e2242dc26064c1149c2b99c39537789581086e6c557459cb。
Core 复制直接使用 read_bytes/write，未进行 JSON parse/serialize，bias 的精确整数 token 不变。

成功时作者输出仅为：
- generated/UNIT_MARGIN_WORKLOAD_72_V1.json；
- generated/VECTOR_AUTHORING_MANIFEST_V1.json。

作者 trace 单独写 author.stdout.json；stderr 与 child setup/limits 另存。operator 不重新计算 oracle，也不把 workload 生成说成 Core/native 资格。

## 资源与终态

Linux/POSIX；父进程以 -I -S -B 启动 operator。operator 用 fork+exec 产生唯一子进程，绑定当前允许 CPU 集合中的第一个 CPU。没有安装、网络、runtime、云或外部命令。

| 子进程限制 | 固定值 |
|---|---:|
| CPU affinity | 1 个当前允许 CPU |
| RLIMIT_CPU soft/hard | 10 / 10 秒 |
| RLIMIT_AS soft/hard | 268,435,456 B |
| RLIMIT_FSIZE soft/hard | 1,048,576 B / 每个文件 |
| RLIMIT_CORE | 0 |
| wall supervisor 阈值 | 15 秒 |
| 最长 cleanup 等待 | 5 秒 |

wall 15 秒是子进程监督阈值，按 10ms 轮询观察；OS 调度可能使实际观测略晚。它不是整个 wrapper 含前后文件操作的 15 秒硬中断。预检查、固定数量的有界文件读取及 receipt 写入成本单独记录。建议外层 exec 给至少 30 秒，以便完整收尾；不因此放宽子进程固定限额。

父进程独占 wait4 收取子进程终态与真实 ru_utime、ru_stime、Linux ru_maxrss。setup 或 exec 失败仍由同一 pid 返回 126 并保留 stderr、wait4 和成本。SIGTERM 进入异常收尾；KeyboardInterrupt 同样被记录。

正常结束不重杀；异常时先检查是否已退出，仍活着才 SIGKILL 自己启动的那个 pid，再最多等待 5 秒。冻结作者源没有派生子进程路径，因此这里不操作共享 process group 或其他任务。如果 kill/wait4 不能确证终态，必须保留 terminal_unknown=true 和缺失 child_resource，不伪称已停止，也不重启。

## 不可变身份与输出边界

请求文件的完整 SHA 由启动 argv 固定；请求再次固定 operator、作者、Core 的绝对路径、bytes 和 SHA，以及精确类型/值的固定预算。operator 的实际 __file__ 必须等于请求路径。

source_before/source_after 包含请求、正在执行的 operator、作者、Core 四份完整字节身份。任何读取失败或变化均使状态 failed。HOME 原值继承，不改 HOME；不使用第三方包。

整个输出根目录 create-only。若目录已存在，operator 不枚举、不写入它。子进程 generated 目录也 create-only。普通输入/产物读取均 O_NOFOLLOW、regular file 且至多 file_limit+1 字节。产物清点逐项捕获错误，receipt 文件写入失败时仍在 stdout 输出完整 receipt；不可用 I/O 错误冒充成功。

完成门要求 child exit 0、已确认终态、实际资源限制匹配、作者 attempted/completed 都等于 72、source/core 前后身份相符、两个生成文件 roster 相符、workload 固定 72 cases / warmup 0 / repetitions 1。Core/HIA/native/tests 字段必须为实际整数 0。这里检查元数据和生成物身份，不重复计算任何 expected。

## 成本口径

child_resource 来自一次 wait4，包含 fork 后 setup、解释器启动和作者生成的实际成本。父进程 operator_resource 单列；观测到最终 receipt 序列化前为止，不宣称包括其后的输出传输时间。若子进程未确证，资源字段保持 null。外部模型/费用未知值仍为 null；任何历史模型、HIA 或 UNKNOWN 费用不在此包重写。

本次只准备一次作者生成；旧 comparison UNKNOWN、旧科学和旧 suite 均不动。正式 core_admission / emit / supplied-ELF refinement / native 另由根线程审核、绑定并发起。
