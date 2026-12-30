# 已确认候选的受控中断与全新进程恢复：冻结协议

## 状态与研究问题

本目录准备一个新的、单次的工件恢复资格检查。五份执行源和 `PROTOCOL.json` 已冻结；目前只做 Python 语法编译检查，没有导入任务模块、暂存远端任务或启动原生进程。实际执行须先经过 root 和独立 peer 源码审查。

问题是：原生 patch 已返回、候选完整字节及 manifest 已鉴定、原 Rust 进程已正常退出后，原 Python 子进程按预定退出码 76 结束，另一组全新的 Python/Rust 进程能否仅靠磁盘意图和回执，确认这次实际生成的候选，并恢复原 child 的全部 9,988 字节。

策略固定为 `PREDECLARED_INTERRUPTION_IS_REJECT`。`quality_status` 始终为 `null`；新的 HIA、模型前向、训练、拟合及参数提案均为 0。不能把它称作 HIA status 0，或把这个已确认窗口当作未知 RPC、断电和生产崩溃的恢复资格。

## 固定环境与工件

使用既有 x230 Linux、同一个 Rust binary、runtime config 和 native artifact store。binary SHA 为 `ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664`，原 source commit 为 `2d6af0fc259986e2a048c1fc783b800fe987805f`；不继承后来代码整体资格。config SHA 为 `8aacd687664f4fd8d71a904565471541ebd303c58690091b2e6bfc68f15e4134`。不修改 config、policy、owner 或生产服务。

只在原允许 workspace 创建全新 `c072-controlled-fresh-recovery-20261230-v1` 目录。目录为当前用户拥有的真实 0700 目录，任务文件为 0600 单链接常规文件；排他创建，不复用旧输出，不生成 active pointer。

原 child SHA 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，冻结 full-parent-ball 无保护 direct 候选 SHA 为 `39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68`，均为 9,988 字节。沿用原 24 臂同一候选，只变 `model.scorer.3.A`，F32 `[1,768]`，绝对区间 `[6912,9984)`；模板 768 项，实际改变 3,022 字节。

Python 仅在内存检验模板映射，不写候选权重文件。候选和恢复工件由真实 Rust patch/restore 产生。新 source path 参与 native artifact ID，必须使用这次返回的实际 ID，不能拿已恢复的 v2 工件代替。

## 输入与执行源

五个固定输入共 120,642 字节：原 child、私有 patch 模板、原两个 native tool contract、旧 v2 协议和已完成结果。精确大小与 SHA 见机器协议。旧 v2 材料仅用于身份及历史完成状态核对，不运行旧 harness，不加载 HIA ELF，不读 base、激活、tokenizer 或价格 fixture。

| 执行源 | 职责 |
| --- | --- |
| `run_recovery.py` | 在 `-I -S` 下先核协议和五源全部字节，再加载经过核验的模块 |
| `recovery_support.py` | 有界文件读写、身份、文件和目录 fsync、任务锁、进程和限额 |
| `recovery_bindings.py` | 固定输入、参数支持、实际 manifest、完整工件与前后不变性 |
| `recovery_transport.py` | 每阶段只有一项 mutation 的既有 Rust stdio，保存请求/回复和未知效果状态 |
| `recovery_phases.py` | 两阶段、外层协调、实际 wait/reap、磁盘交接和失败保留 |

入口要求恰为冻结任务目录、Linux、隔离 Python、禁用 site。源码全部散列通过后才加载任务模块。每个新 Python 重复核验；阶段 2 不通过 argv 或父进程内存接收 artifact ID。

## 阶段 1：候选鉴定与退出 76

外层 coordinator 创建新输出目录和专属任务锁，记录 PID、启动 tick、boot ID、可执行文件 SHA。这个锁只协调本任务。发现同 config 的已有进程即拒绝，不停止它。外层启动第一个全新 Python。

阶段 1 重验 binary/config/协议/五源/五输入，核父进程身份及任务锁，然后启动全新 Rust stdio。实际 `/proc/PID/exe` 必须匹配冻结 binary。通过 initialize 和完整 tools/list 核对 contract 后，只派发一次 patch。

收到回复不等于效果已鉴定。先核 receipt 类型、范围标记、实际 ID/路径/大小/SHA，读取完整候选及 manifest，逐字段核对新 source path、原/目标 SHA、768 项正向 patch、空 parent ID、3,022 changed bytes。要求 `reused=false`，ID 不同于旧 v2 patch/restore，支持外全部字节不变。

通过后才把 mutation 状态记为 `ARTIFACT_VERIFIED`，写 `CANDIDATE_INTENT.private.json`，绑定实际 ID、请求/RPC 的大小与 SHA、候选/manifest 身份、源快照和 Python/Rust/coordinator 身份。文件与所在目录均 fsync。

随后关闭 Rust stdin，实际 wait/reap 正常 exit 0；TERM/KILL 不算正常 EOF。保存并同步绑定意图的 native 终态，再核全部固定输入不变、没有剩余或新出现的同 config owner、资源门通过，Python 才返回 **76**。

外层实际 wait/reap，保存退出码、进程身份、阶段结果 SHA 和 stdout/stderr 身份，并同步文件及目录。只有实际 76、阶段记录完整、原 Python 已不存在且无观察到的同 config owner，才进入阶段 2。这是预先安排的已确认交接，不是 SIGKILL、RPC 超时或断电模拟。

## 阶段 2：从磁盘确认并恢复

第二个全新 Python 重新核入口和源码，从磁盘读 coordinator、真实 wait 记录、阶段 1 结果、intent、原请求、原 patch RPC 和正常 EOF 记录。全部引用 SHA 匹配，原 Python/Rust 已终止，固定 config/binary/输入和候选完整字节及 manifest 仍一致，才按预声明的 interruption-reject 策略启动第二个新 Rust。

用从原 RPC 重读的实际 patch ID 调一次 native restore，记录 `quality_status=null`、`HIA_calls=0`。要求恢复工件 `reused=false`，检查实际路径、反向 768 项 patch、candidate source path、parent ID、原/目标 SHA 和 changed bytes；全部 9,988 字节必须等于原 child，候选与原输入也不变。

第二个 Rust 正常 EOF/exit 0 后，第二个 Python 返回 0。外层要求两次 Python PID 不同、两次 Rust PID 不同、均已实际 wait/reap，合计恰为 patch 1 次、restore 1 次，最终身份和资源门通过，才写 `PASS_CONTROLLED_FRESH_PROCESS_NATIVE_RESTORE`。旧 v1/v2 源码、协议、结果保持原样。

## 失败、资源和解释边界

派发 mutation 后，在 receipt 和完整工件鉴定之前，始终保留 `DISPATCHED_UNVERIFIED` 或 `RESPONSE_RECEIVED_UNVERIFIED`。JSON-RPC envelope、tool error 或 parser error 不自动清除此状态。失败记 `UNKNOWN_PARTIAL_EFFECT`，不猜 ID、不再 RPC、不自动恢复或重试。

阶段 1 非 76、记录缺失或异常退出时不启动阶段 2。阶段 2 失败不第二次 restore。任何 `finally` 仅清理本任务拥有的进程和保存证据，不执行 mutation。forced cleanup 不能通过资格。没有 JSON 时保留外层 durable 终态、stderr 和最后同步事件，不能报告成功。

同 config `/proc` 扫描只是当时观察，不是全局事务独占；既有 native 每项操作的锁不改。文件与新目录项 fsync 是明确执行步骤，但没有测试断电、内核丢失、恶意改写或并发 owner 竞争，不获得可信外部回执认证。

一个外层 H 作业、固定 idempotency key、一次执行：512 MiB、1 CPU、nice 10、180 秒。coordinator alarm 140 秒，各阶段 55 秒，每 RPC 30 秒。Python 仅标准库，两个 Rust 顺序运行。保留 harness FSIZE soft 16 MiB/hard 64 MiB、CORE 0；stdio 前检查五项 inherited hard limit 兼容旧 parser。parser 仍是 AS 768 MiB、CPU 25 秒、NOFILE 64、CORE 0、FSIZE 64 MiB；外层 512 MiB cgroup 仍生效，不改模型字节门。

旧同 binary 链峰值约 52 MiB 只是估计依据，新峰值与零 OOM 必须读取本次回执。JSON/intent 各限 512 KiB；旧完整 tools/list 约 1.94 MiB，因此 RPC 回复上限固定 4 MiB。资源限制或检查失败直接保留失败，不加资源后重跑。

通过也只证明这个“已确认候选、正常原生 EOF、受控 Python 退出”窗口中的全新进程原生恢复。不证明模型改善、新样本、可信模型执行回执、新 MCP recovery route、active-pointer 事务、未知 RPC 恢复或任意生产崩溃恢复。

raw RPC、权重、模板与完整生命周期留私有位置。公开材料只含冻结源/协议、去敏结果/事件、durable 终态、大小和 SHA；public projection 对 boot ID 作哈希，原私有证据完整保留。
