# Persistent sequential helper R2：计时修复与有限因果控制

状态：SOURCE_ONLY。此包未导入、编译或执行任何新增 Python 源；未运行新控制、helper、ELF、模型或 H 进程。旧 V1 的原源码、一次真实失败及全部原件保持不变。分支与实际准入仍由 Root 单独处理。

## 1. 已经证实的失败边界

V1 实际 owner 原件为 8,175 B，SHA256 92327374ab7d06d85ddb54a137e07abcd6bb8be1db0f27dd81b5938e17efff73。它记录 READY 已返回、第一条 query 的 SEND_DEADLINE、完整发送的 query 为 0、reply 为 0、accepted_queries 为 0。helper 最终被回收，终态已知，原件的 native_invocation_unknown=true 仍原样保留。

保存的 stdin 原始流包含 bootstrap 与第一条 query 的完整“发送意图”，但 pipe_write_returned 的 881 B 只覆盖 bootstrap。持久化意图不等于已写入管道。完整 11 原文件共 22,481 B 已保全；这次修复不再读取或重放其 native 调用。

原 owner 62e425f388068f2d1ccef469bcba26cfdb4683e2 在每条 query 的快照、pending 与 intended-stdin 写入及 fsync 之前启动 1 秒时钟；send 在第一处管道写入前检查这一 deadline。源码与保存记录足以确认这些持久化操作被计入旧窗口。旧记录没有逐操作计时，不能把延迟归因于某一次 fsync，也不能把字面控制中指定的 1.25 秒视作旧机器实测。

## 2. 新的三个顺序阶段

每条 query 仍严格串行，最多一条在途；当前阶段全部完成才可进入下一条。

| 阶段 | 内容 | 有效时限 | 保留计量 |
|---|---|---|---|
| 持久化准备 | 两个完整快照、pending JSON、完整 intended stdin frame 的写入/fsync | 原全局 115 秒 | 起止时刻、准备时长、原 IO/fsync 计数 |
| 管道通信 | 一次 send_prepared、selector/pipe read/write、stdout/stderr 原字节 append/hash、完整 frame 检测、canonical decode 与返回检查 | min(全局截止, 当前起点+1秒) | first-write/full-write、完整 frame/decode/return、通信时长 |
| 持久化与核验 | stdout fsync、完整 reply JSON、u64/readbuf/stat/预期结果核验 | 原全局 115 秒 | 后置保全时长、总 query 时长、原 IO 计数 |

prepare_frame 在原全局时限内生成并持久化发送意图。send_prepared 不重新编码、不进行 fsync。通信起点在它的调用前；其中原始 stdout append 仍是实际文件写入，会被通信窗口计费，缓慢 append 仍可导致拒绝。此包没有保证任何机器能通过这些预算。

receive 在进入/循环、解码结束、返回时间戳三个位置检查时限；调用方还检查 receive 返回后的时间。pump 原有“读入、保留后再次观察截止”的门保留。已经缓冲的完整 frame、晚读入的 frame，以及解码后才到期的 frame 都不能绕过时限。迟到数据仍保存在 raw 与 last_receive 中。

完整写入管道与及时完成发送分开记录：即使最后一次 write 已经返回全部字节，随后时限检查失败，物理发送数也不会被错误写为 0；及时发送数仍为 0。这种失败不重发同一帧。每次新 send 清除上一次 last_receive，避免把 READY 或上一条 reply 记到本次失败前缀。

这是一项明确版本化的计时合同变更：1 秒现在约束通信与解码，不再约束整条 query 的端到端持久化过程。数值阈值、次数及全局资源上限没有变化；完整端到端费用另有记录，不能用新的局部时长替代它。

## 3. Bootstrap、finish 与最终接受

Bootstrap 的发送意图先在全局窗口内持久化，再进入原 5 秒通信/READY 窗口。READY 持久化完成后才开始第一条 query。

Finish 的意图同样先持久化；其 5 秒窗口包含发送、stdin EOF、final decode/语义核验、权威 wait4 与两个输出流 EOF。HELPER_FINAL 写入及 stdout fsync 位于实际终态观测之后，并继续受全局窗口限制。终态若晚到，仍为已知失败，不计为预算成功。

每条 ACK 仍只表示 provisional reply_observed。只有原最终门全部成立，才一次接受 88 条：helper 正常终态、完整 owned-tree 清理、176 个快照的 postexit 完整读回、源/输入/runtime 不变、完整有界 raw 与 inventory、receipt 成功输出、外部 exit0 和原字节收齐。中途退出或 UNKNOWN 保持 accepted_queries=0。没有 Runtime 跨 probe generation lease 或实际权重采用；该字段仍为 false。

原 115 秒首个 SIGALRM、5 秒后硬退出、owner CPU 15/25、helper CPU 25、单核、owner AS 512 MiB、helper AS 256 MiB、16 MiB 总输出、512 文件等门均原样。main 内时钟不包含启动前导入；whole-process/H 终态费用应另保留。receipt 内费用与 IO 截止点仍在其自身最终写入之前，不伪称包含未发生的写入。

## 4. 新 14 组有限控制

check_timing_literals.py 仅用内存中的字面时钟、sink、selector 与 pipe facade 调用新 PipeOwner 的相关方法。没有真实 OS pipe、sleep、wait4、helper、ELF、Hepta closure 或模型调用。标准输出/结果文件保全只在独立控制程序真正获准运行时发生。

预先固定 14 组、3 正常返回、11 预期拒绝；手算为 21 个受记录的方法入口、40 个显式 assert_case。其他内部 guard 不冒称也纳入这一显式断言数。所有返回/错误与 literal raw、计时、计数均保存，失败前缀不会被清空。

覆盖旧计时顺序的最小反例、新起点成功、全局准备前后超时、完整但迟到的 write、已缓冲迟到、解码迟到、返回迟到、晚 read、partial EOF、慢 fsync 在全局内/外、finish 先终态后持久化及晚终态。旧 16 组 wire 控制原文件复制不改；它在 V1 已执行过，本 R2 不自动重跑。

新控制的冻结预算为 CPU 3/5 秒、wall 5 秒、AS 128 MiB、单文件与 stdout 各 65,536 B。它能核对这次源码计时和错误路径，不能证明真实 fsync 性能、Linux IPC 故障恢复或未来 native 成功。

## 5. 来源与实际工作范围

本包共 7 个 Python 文件、3 个合同 JSON 与 SOURCE_FREEZE_V1.json。文件名中的 V1 是兼容的格式名；执行 namespace 为 pft971240-native-persistent-saved88-runtime314-v2，owner receipt schema 为 v2。

bench_contract.py、owned_children.py、sequential_helper.py、旧 check_protocol_literals.py 的原字节完全保留。wire 只变 namespace 和新增控制的源 roster；owner 的精确差异见 CORE_V1_TO_V2.diff。当前 runtime 仍是独立已固定的 CPython 3.14.4，不替换成别的 Python。

原 339 个 Hepta 文件、sealed ELF、generation=2 的 6,272 B body、150,421 B saved88 capsule 与 88 个预期完整 u32 均不变。helper 若获准执行，仍实际执行内部 Q16 解码/量化和路由；本轮源准备与字面控制不执行它们。没有新模型、候选重存储、VM、编译 native 或新数据构造。

成功文件布局仍为 361 个 regular 文件。将各独立文件的已冻结上限相加得到 6,806,528 B，低于 16 MiB；这一静态界不把硬 kill、磁盘或进程异常变成完整留存承诺。每次实际失败应保留原部分原件与已观察缺口。

## 6. 发布与准入

R2 目前只创建未引用 Git 对象。新的 source freeze、精确差异、14 控制与私有 create-only staging/AST7/单次 timing-control 请求供 Root 审阅。所有模板的执行授权均为 false；没有自动 native 调度。Root 可先批准这几个有限准备步骤，实际 native owner 仍需单独准入。

原 V1 失败的公开哈希可用于身份对照；包含主机/路径的完整工具回执留在私有 custody。此前私有 PREPARATION_HISTORY_V1.json 位于独立 private prepared 目录，不在本公开源目录，不能据公共 source roster 推断它同目录存在。
