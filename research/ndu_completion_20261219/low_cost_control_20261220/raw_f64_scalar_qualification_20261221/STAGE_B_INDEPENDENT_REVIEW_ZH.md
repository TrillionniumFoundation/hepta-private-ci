# 原始 binary64 标量资格 B 组：独立静态审阅

## 结论与身份

已逐行审阅 `worker.py`、`run_scalar.py`、`outer.py` 共 375 行，独立核对三份源码的字节数、行数、SHA256，并仅作 AST 解析，未发现确定错误。这一结论只支持冻结、发布后的首次资格执行；本审阅没有执行候选、枚举案例、生成 Core、编译、调用原生函数、发送信号或运行模型，不建立任何实际资格通过结论。

作者 B 组清单 SHA256 为 `f37dc89ae4b0c9f0f18c12ada2d68cbd93a8a768c71739742b9f325d7781acfb`。三份实际源码均与清单相符，原字节保存在 `source_snapshots`。本报告衔接 A 组独立审阅，其清单 SHA256 为 `84c841b33d7e593951305c05ee333ef0eae9d103102fc29f0e4ff9762b940ff3`；A 组已经核过固定依赖、全部自有缓冲区布局和 84,035 项的解析计数。引用源的完整身份保存在 `AUDIT.json`，没有重新执行原计数生成器。

| B 组文件 | 行数 | 字节数 | SHA256 |
|---|---:|---:|---|
| worker.py | 158 | 10,211 | 7eca0053bc66885659c77e112516a0614e522b39472eb7507f067d1d70a79902 |
| run_scalar.py | 97 | 5,466 | c15325bbe1a0a30d9a19c554c980f4e9ef72db3d9d0f8a570795ba6c7b7b82da |
| outer.py | 120 | 7,094 | a276ccd8d8fc47afe7852f3e92748057b8f77e9343d50cb4c5ff1670b9285dc9 |

## 1. 构建、真实退出和产物消费

`run_scalar.run_child` 用 `Popen` 创建一个实际子进程，并直接取得 `process.wait()` 返回值。标准输出和错误文件关闭后，先要求该值为 0，再核对完整成员清单以及相应 build／worker RESULT 的 schema、passed 和 exit_code。`BUILD_EXIT.json` 使用固定 helper 的排他创建模式写出，不能覆盖已有回执。第一次失败会抛出并停止剩余阶段。

只有成功返回上述构建回执后，driver 才组装 worker 命令。传入值包含刚取得的构建 MANIFEST 摘要与 BUILD_EXIT 摘要。worker 加载时再次核对回执的完整命令、输出目录、真实退出、validated 字段、两份日志身份、构建 RESULT 和 MANIFEST 身份；还核对完整构建成员、发布 freeze、前后输入身份、固定 compiler commit/tree、干净 Git 状态及 linker 身份。因此该路径不会仅凭一个内层 `passed` 字段消费未闭合的构建产物。

worker 在加载动态库前重建固定 codegen 的 Core 文档并比较保存文档，逐项验证 object/shared/Core 字节及两份构建 receipt。预期只有 native direct backend，receipt 不能自称 self-hosted。这里的 Core 重建和动态库加载均是未来正式资格的实际步骤，本静态审阅没有调用它们。

## 2. 完整 ABI 与调用记录

五个导出的 ctypes 参数均显式设为 `(void*, uint64, void*, uint64)`，返回类型为 `uint64`，保留完整 64 位打包返回值。worker 还要求 LP64、指针和 uint64 均为 8 字节。A 组的 OwnedBuffers 只使用本 worker 持有的 64 字节数组及明确的零指针，不接受外部地址；所有长度 9 的声明也仍在自有实际分配之内。

每次 native 调用前写出 `before_call`，保存原案例、预期完整返回值、精确参照、有效有限输入的 Python 参照和全部前字节；返回后立即保存完整 u64、分解状态、全部后字节、输出切片和调用计时。只有这两条原始记录都已写入后才做比较。成功要求指定 8 字节输出以外所有字节保持，拒绝要求所有自有分配完全不变。比较完整 u64 能同时发现 ABI 高位或 Core 低位错误。

预声明拒绝不会进入有限浮点参照；零长度、null、extent 超界、交叠和 Core 解码错误的优先级来自冻结的 buffer fixtures。包括 signaling-NaN 搭配输出长度 0 的案例，应先返回 Core 11，原始位没有先经过浮点运算。

gzip 只是原始行的压缩容器。逐例 flush 涵盖文本、gzip 和原文件流，但没有逐例 fsync 的承诺；若进程异常导致 gzip 尾部缺失，应保留部分原件，不补写返回记录。源码和协议都没有将这类部分输出标为完成。

## 3. 固定范围与首次失败

worker 严格使用原生成器顺序：全部数学案例，再全部缓冲区案例，不去重、不挑选。每次只在返回值及字节比较成功之后增加 verified 和各项计数。结束时要求 attempted、returned、verified 都等于 84,035，并逐项核对组数、完整状态数、五尺度调用数及成功数；driver 又对实际 worker RESULT 重复这些总量条件。

固定预声明为 81,920 grid、1,860 midpoint、20 个 r54、140 个 named edge、95 个 buffer；预期成功 43,250，其他 40,785 是有明确状态的拒绝。A 组的解析计数支持这些常数，本审阅没有把常数或 AST 通过写成实际运行结果。循环内第一个未预声明差异会立即抛出，后续案例不执行，不存在重试分支。

调用完成后 worker 重新验证完整构建成员、所有输入身份和 BUILD_EXIT 摘要；driver 也核对输入前后身份。任何后检查异常都会把最终 exit_code 设为 1，不能保留前面的局部 code=0 作为通过。

## 4. 所有权、超时和外层判据

outer 首先核对 freeze、固定环境和指定发布 commit 的实际 Git blob；执行命令固定为本目录 `run_scalar.py`，没有可替换的任意 driver 入口。输出目录必须全新且位于研究仓库、编译器 checkout、既有 ABI 资格目录之外。

外层随后加载固定 SHA 的 Owner。其准备阶段要求新进程初始 ECHILD、单线程、受审的 SIGCHLD 处置和同一 PID namespace，再启用子进程收养。leader 使用新 session 创建；终止动作只针对尚未回收的自有 leader 所在组，并保留自己的系统调用坐标。B 组没有新增 PID 猜测、进程扫描或信号路径。

worker 的 CPU 限额为 60 秒、地址空间为 512 MiB、core dump 禁用；outer 的 180 秒仅是 owned driver wait 窗口。清理按 group termination、leader reap、adopted drain 的顺序实际调用，任何异常都会失败。整体通过还要求真实 driver 退出 0、未超时、已回收 leader、complete、最终 ECHILD 以及 observed=[]。既有 Owner 对任意逃组后代并无完整终止保证，协议和 RESULT 已明确保留这一边界。

最终 ECHILD 后的 `verify` 只读取和散列冻结依赖；publication_after 逐文件对比先前已检查的 Git blob 摘要，不再运行 Git 或创建新子进程。之后完整内层 manifest、driver RESULT、完成阶段和 not_started 也须通过，才记录整体 passed。180 秒加两个 5 秒不能据此改写为全部 I/O 的绝对截止。

## 5. 后续执行仍需提供的证据

本次已完成三份候选的静态接线核对，没有剩余确定源码缺陷。后续仍必须先冻结并发布全部七源及 SOURCE_FREEZE，再按明确授权仅执行一次。整体通过需由外层调用者保存 outer 自身的真实 OS／工具退出 0；outer 自己写出的 RESULT 不能证明自己已经退出，源码中的该布尔提示也不能替代父层回执。

所有源码和来源身份在此封存后停止改写。本资格范围仅为五尺度的标量位转换；即使未来全部通过，也不自动覆盖 96 字段输入约束、真实 actor、模型质量、NDU 最优性或性能提升。
