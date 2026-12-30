# 全新进程恢复冻结源：独立只读审查

审查者：本任务 `runtime_wsp` 同行；审查对象由 `checkpoint_audit` 编写。状态为**源码及协议审查完成，未运行恢复实验**。本次没有导入五份任务模块，没有启动 Rust、HIA 或模型，没有暂存远端输入，没有改动被冻结的源码、协议或历史 v1/v2 结果。仅读取文本、JSON 与文件 SHA，核对既有输入声明。

## 结论及绑定

在协议限定的“已确认候选、原 Rust 正常 EOF、原 Python 预定 exit 76、同一协调者存活”的窗口内，没有发现阻断单次资格执行的源码或合同问题。该判断不是执行通过，也不授予未知 RPC、断电、恶意改写、并发全局 owner 或生产崩溃恢复资格。

| 冻结文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| PROTOCOL.json | 10291 | acfd57183349dfa23a0ac24eb86a9bcf3071ff7fe75dd3ad1787b1136ef8e316 |
| PROTOCOL_ZH.md | 8528 | f5a06490b4ef420aaf307036fec0d3f928a3c12b73b03f6ff339e01119cfae9d |
| run_recovery.py | 3922 | ffd4f5b5bb18673ed947bc749d1fb32004d097064056ef2410af25fadbb20874 |
| recovery_support.py | 9752 | 7925fe7d1e636e4ed9b17734af992c4078a89b1f36b4ee2af7ef785f3fa10309 |
| recovery_bindings.py | 9627 | 11585fd27e82f36b5bab244f2c557cfa328e13662d6b18d0da2ab20a7c1b377e |
| recovery_transport.py | 7632 | 3c11b3e8bd64868c7a37fa60d69c91d56b7167b2a6f608302f488d44ab2082b6 |
| recovery_phases.py | 20774 | 665512e809055ad50a712ff49cb598c4253834a2c09dbef35d42c1a434ca2bd4 |

以上七项合计 70526 字节。`SOURCE_MANIFEST.public.json` 为 1654 字节，SHA `faa9530a2e367fc7cdc6a29e638e25b05a9da3a13e4cc98f6972df73d3668a80`；其冻结范围刻意不含后续审查与执行证据。五份源码逐项与协议的 `source_files_sha256` 相符。草稿与最终冻结版的五份源码字节一致。

## 1. 入口与固定输入

`run_recovery.py` 要求 Linux、`-I -S`、唯一任务目录、0700 目录及 0600 单链接常规文件。协议 SHA 由命令参数精确给定；重复 JSON 键被拒绝。五源 inventory 必须恰好匹配，读入的全部源码先校验散列，然后按声明顺序从已经校验的内存字节编译加载。每个新 Python 都重复执行这一入口。阶段 2 没有通过 argv 接收 artifact ID。

`preflight` 绑定旧 binary `ac9ff767…350664`、config `8aacd687…5e4134`，核既有 workspace/state 的原配置值。既有源码版本为 `2d6af0fc259986e2a048c1fc783b800fe987805f`；artifact/tensor 组件身份不等于后来 Runtime 全体代码的资格。协议明确不继承 0d1 或新 FirstPassage guard 的整体资格。

五个输入声明的字节和为 120642，小于 262144 上限。原 v2 协议中私有 patch template 的完整 `bytes/role/sha256` 对象与新协议完全相等。模板只替换新隔离 source path；原 child 为 9988 字节，SHA `94a8a227…880ee0`。Safetensors header 中 A3 的 dtype、shape 与绝对支持 `[6912,9984)` 被实际解析校验，不仅依据猜测的 offset。

768 个顺序索引及原字节逐项验证，replacement 检查 F32 exponent 不是 255，内存预期映射必须得到预选候选 SHA `39f85685…698a68` 和 3022 changed bytes。Python 不写候选权重文件；真正 candidate 和 restore 必须来自旧 Rust 原生 API。

## 2. 工件与磁盘交接

`verify_artifact` 不接受只有 SHA 的弱回执。它同时核 receipt schema、kind、source/target SHA、9988 字节、3022 changed bytes、范围标记、实际 `wa1_` ID、原 state 内的精确返回路径，以及目录仅含原模型和 manifest。完整 manifest 必须逐字段等于预期，包含这次 source path、768 项计划、parent ID、no-op 标记。原文件字节与 manifest 均从磁盘重读。

阶段 1 要求 `reused=false` 且 ID 不同于先前已恢复的 v2 ID。只在 receipt 和全部工件校验成功后调用 `mark_verified`，然后写 durable intent，绑定实际 ID、request/RPC 的长度与 SHA、candidate/manifest 身份及 source/coordinator/Python/Rust 身份。`save` 采用排他创建，完成文件 fsync 后再 fsync 所在目录；新目录及初始日志目录项也有明确的 fsync。

阶段 2 依次从磁盘重读真实 wait、阶段结果、intent、原请求、原 RPC 和原 native EOF 记录。引用记录的长度与 SHA 相符，原请求等于当前重新验证的固定请求，实际 ID 来自原 RPC 并与 intent 一致。候选和 manifest 再次完整校验。它恢复的是此次实际生成并被确认的候选，不使用历史 v2 的恢复工件，也不依靠旧 Python 的内存对象。

## 3. 进程身份、EOF 与 exit 76

Linux `/proc/PID/stat` 的切片从 comm 后的 state 字段开始，`tail[19]` 对应 starttime，`tail[2]`、`tail[3]` 对应 process group/session。身份另含 uid、boot ID、可执行文件 SHA/大小。判断原进程终止时检查 PID 与 boot/start tick，避免仅以 PID 数字解释重用。新 Rust 还须匹配固定 binary 的实际 `/proc/PID/exe`，并属于自己的新 session/group。

外层创建本任务专属 `flock`，子进程同时核真实 PPID、完整父身份、锁文件身份和非阻塞锁仍由外层持有。外层在阶段 1 后实际 `wait/reap`，记录实际 exit 76、子身份和阶段结果 SHA；只有状态完整、实际 76、原 Python 已不存在且未观察到同 config owner 时才进入阶段 2。

原 native 终态必须来自关闭 stdin 后的正常 EOF/exit 0，`pre_eof_returncode` 尚未结束、无 cleanup signals；原 native 身份还必须已消失。随后才允许阶段 1 正常返回 76。这个退出是预定返回值，不能描述为 SIGKILL 或异常 RPC 故障注入。阶段 2 是另一 Python/Rust，最终要求两组 PID 不同并各自真正 wait/reap。

`/proc` 同 config 扫描是时点观察；任务锁也只协调自己的两阶段，不是全局事务锁。协议已明确此限制，没有改既有 native 每项操作的锁或 global owner/config。

## 4. 恢复分支及未知效果

每个 stdio 对象只允许一个预声明 mutation，除此之外仅 initialize/tools-list 元数据调用。计划合计 initialize 2、tools/list 2、patch 1、restore 1。pending mutation 在派发前设置；收到 JSON-RPC envelope 后仍是 `RESPONSE_RECEIVED_UNVERIFIED`，不会被误当作工件已鉴定。只有完整验证才清除 pending。

派发后但完整鉴定前的错误保留 `UNKNOWN_PARTIAL_EFFECT`；错误 envelope、tool error 或 parser error 不自动证明零效果。此时没有额外 RPC、猜测 ID 或自动第二次 restore。`finally` 只清理自己拥有的进程及写证据，不实施 mutation。

新恢复策略是预声明的 `PREDECLARED_INTERRUPTION_IS_REJECT`，`quality_status=null`，HIA 及模型调用均为 0。阶段 2 调用 restore 的参数只含重读的实际 patch ID；反向 manifest 逐字段校验后，还要求所有 9988 字节等于原 child、候选及固定输入不变、`reused=false`、正常 Rust EOF 和 Python exit 0。它不是 HIA status 0 质量决策，也不是新收益证据。

## 5. 资源和必须等待的实际证据

源码保留 outer 512 MiB cgroup、1 CPU、nice 至少 10、180 秒外层时限，coordinator/phase/RPC 分别为 140/55/30 秒。实际 cgroup memory/CPU/OOM 记录必须通过，旧约 52 MiB 峰值只作估计，不是本次测量。

stdio 前检查 inherited hard limit 可容纳旧 parser 的 AS 768 MiB、CPU 25 秒、NOFILE 64、CORE 0、FSIZE 64 MiB。harness FSIZE soft 16 MiB/hard 64 MiB，CORE 0；没有降低旧 parser 保护或提高不兼容的外部 hard limit。原 v1 hard 16 MiB 冲突不会被静默继承。各输入/JSON/intent/source/日志/RPC 有显式大小界；完整 tools/list 允许 4 MiB，阶段 2 重读的小 patch 回执不需要重读那份大目录。

只有实际执行回执才能判定一次 patch、一次 restore、两组正常进程终态、完整工件等字节、零 OOM 和固定输入不变是否全部成立。若失败或缺少最终 JSON，应保存实际 durable terminal、原 stderr 和最后同步日志，不能从本源审推出运行通过。root 完成审查前，本 reviewer 没有进行暂存、部署或执行。

本次独立审查计数：任务模块导入 0，远端暂存 0，native RPC 0，HIA 0，model 0，源码修改 0；新增文件仅本审查记录。
