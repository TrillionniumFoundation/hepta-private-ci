# 持久逐请求 native helper：固定源码可复用点与最小边界合同 V1

状态：SOURCE_ONLY。本文没有启动 helper、调用 ELF、运行模型、重放旧任务或更新 ref。它完成当前源码的可行性审计和有限协议设计；还不是已实现或获准派发的 runner。

## 1. 结论

可以复用现有 sealed ELF 映射、borrowed-byte ABI、参数验证和进程约束，把同一份 ELF 保持在一个进程里，逐个接收 query，并在每次返回后才允许发送下一条。现有 run_native_batch 已经在一次映射内调用多个 case；新增工作主要是有界逐帧通信、生命周期回执和异常收尾。

**当前 API 不能直接这样调用。** 它读 stdin 到 EOF，随后运行全部 case，最后一次性输出报告。保持 stdin 开启不会得到首条回复。现有 Runtime 的成功合同还要求 helper 已确认终止，并由父进程完成退出后的 readbuf 检查。存活中的逐请求 ACK 不能填写旧字段 termination_confirmed=true，也不能伪造成旧 native-done 记录。[S1:140–214,340–451；S7:84–143；S8:171–247]

因此，最小下一步应是独立的有限 route-only sequential owner：单子进程、最多 88 次真实路由、无 warmup、无重试，不运行模型。每条 ACK 只达到 reply_observed；全部成功还要等待 helper 正常终态、所有 readbuf 最终复核、完整日志保全和清理。真实 Runtime 集成另需 generation 范围的延后提交合同，不能只替换 query() 内的一行调用。

## 2. 固定来源与阅读覆盖

完整身份在 SOURCE_BINDING_V1.json。源码引用采用 S 编号与原文件行号；SHA 和 Git blob 用于锁定具体原件。

|编号|原件|本次语义阅读范围|关键位置|
|---|---|---|---|
|S1|Hepta hia_agent_runner.py，23,425 B|全文 1–456|子进程 36–62；batch 97–276；映射 289–324；请求循环 340–451|
|S2|Hepta hia_agent_buffers.py，8,823 B|全文 1–180|descriptor 39–61；参数/总容量 80–107；观测 110–112|
|S3|Hepta hia_native_byte_abi.py，6,602 B|全文 1–143|闭合导出类型 17–53；高 32 位 ABI 状态 56–124|
|S4|Hepta native_mapping_identity.py，5,583 B|全文 1–104|seals、inode、符号所在 r-xp 映射绑定|
|S5|Hepta hia_program_selfhost.py，29,610 B|仅 1–91、350–392|主机条件 79–91；sealed executable 361–379|
|S6|Hepta hia_agent_store.py，24,044 B|仅 1–57、172–206|有界 wire；NOFOLLOW stable_read|
|S7|Runtime hia_index_wire.py，7,178 B|全文 1–143|固定 query/body/generation；完整终态与 readbuf 验收|
|S8|Runtime pythia_indexed12_hia.py **R1**，15,129 B|全文 1–247|339 原件闭包；pending/done；poison；单次调用|
|S9|Runtime pythia_indexed12_engine.py，10,659 B|全文 1–195|真实 hidden 产生后 query；完整 head；76 字段恢复|
|S10|Runtime pythia_indexed12.py，15,272 B|全文 1–270|generation 请求锁；Session evidence；raw 保存；close|

Hepta 固定提交为 2c9b23acfc4d25293797acc22221b1cf0e3e443c。原闭包有 339 件、5,242,035 B：337 Python 文件与两个精确命名资源。本次复用既有全字节身份保全，没有把 339 件的库存核验写成 339 件全部语义阅读。

S8 使用已经实际修复 roster 的 R1 原件 edb0f36eed76e4bb3589626163ead6b821b9b3c7，SHA256 为 4fa286fd8ed54caca24b4fafd994dea991d9193d9c885017ef495cf849c2a4a1。又在已发布 R2 actual 提交 533fa7f9b502dca831bdbe88ff2e2ae2c8a38204 的固定路径读回，全文与该 blob 一致。没有沿用原 V1 的 337/339 名单错误。

## 3. 当前真实调用路径

Runtime 的 head pre-hook 先收到当前一次 body 的实际最后 hidden，形成 512 B F32 原字节，再调用 router.query。返回合法路由后才复制三行，随后继续原 50,304 × 128 完整 head。每个 probe 仍保存 raw hidden/logits，执行 76 字段恢复，并在持有请求锁时保存 Session 关联回执。[S9:91–160,162–195；S10:69–151,187–222]

router.query 先检查固定闭包、剩余期限和预算，持久写 pending，再进入 run_native_batch。它先保存完整返回对象，后验收终态、全 u32 和 readbuf。无终态证明则保留 UNKNOWN；有终态但拒绝、迟到或留存失败也会 poison。重载时已有失败 done 或未闭合 pending 同样使 generation 不可继续。[S8:109–157,171–247]

原 runner 创建子进程、写完整请求、communicate 到终态。子进程在一个 sealed context 中处理其已知 case 列表；每个 case 的 mmap 在该 case 结束时关闭。父进程在子进程终止后再读取 backing files。所有报告通过才返回正常结果。[S1:117–276,340–451]

这说明三种范围不同：

- 旧 single88：88 个 helper 进程，各自映射一次。
- 旧 batch88：一个 helper，一次映射，启动时已知道全部 88 条。
- 拟议 sequential88：一个 helper，一次映射，但第 i+1 条仅在第 i 条回复已保存和检查后发送。

第三种尚无实现或实测。现有两个 arm 的成功不能替代它的通信、异常和终态控制。

## 4. 可直接复用的具体实现

### 4.1 ELF 生命周期

S1 的 _sealed_native_functions 已经负责 memfd 全字节、seals、实际符号映射身份、CDLL 持有、dlclose 与 fd 关闭的顺序。上下文的整个有效期内可多次调用同一函数对象。无需重新编译 ELF，也不应为每个请求重新加载 CDLL。[S1:289–324；S4:1–104；S5:361–379]

这不是公开稳定 API，而是固定源码中的内部函数。新 helper 必须声明确切闭包依赖和新增入口身份，不能通过安装 selector 或 monkeypatch 改写旧 run_native_batch。现有上下文只在建立映射时调用 verify_loaded_symbols；不能声称它已经在每条请求前重查 /proc/maps。

ELF 映射长期持有与 query/body 映射长期持有是两件事。最小方案只持有 ELF；每条请求仍用全新的 query 和固定 body 副本映射，返回后关闭其映射。这样不会把“复用 ELF”的成本混同为“免掉所有 buffer 拷贝/检查”。

### 4.2 参数与 readbuf

保留原 borrowed-byte ABI、原函数名和完整四参数：query readbuf、body readbuf、generation 低 32 位与高 32 位。query 必须 512 B，body 必须 6,272 B；generation 仍为十进制规范字符串 2，拆分为 2 和 0。不能只比较低半代数或把 generation 当可更新配置。[S7:35–81]

原 ABI 的机器返回类型是 uint64：高 32 位是 ABI 状态，低 32 位才是 Core u32。新回复应先保全完整 16 位十六进制 u64，再判高半为零；之后才允许 0..12、或精确 0x80000000 的父路由语义。其他 Core 错误和未声明值全部拒绝，不得用 &0xffffffff 抹掉高位错误。[S1:421–428；S3:56–124；S7:109–136]

每个请求均使用固定顺序的两个独立 backing file；保留完整初值与返回后的原字节。ACK 前检查两个 readbuf，最终 wait4 后再检查全部 176 个文件。任何改变必须先保留失败字节，再 poison；不能先重置成原值而掩盖变更。总原始快照为 88 × (512 + 6272) = 596,992 B。

### 4.3 进程约束

可复用 _child_setup 在 exec 后建立 PDEATHSIG、PPID 检查、AS/CPU/CORE/FSIZE 和 nondumpable 条件；不要把这些移入多线程父进程的 preexec_fn。[S1:36–62]

Linux x86-64 little-endian LP64、memfd 与 fcntl/seals 是实际条件。新 owner 还需真实 child handle、owned process group、有限清理窗口及 wait4。父亲消失、pipe 断开或子进程超时，不得通过新 key 重开 helper 来补回可能已经执行的请求。[S5:79–91；S1:170–198]

## 5. 最小逐请求合同

PERSISTENT_SEQUENTIAL_PROTOCOL_V1.json 固定以下候选设计，authorized=false；还没有可执行 helper 源码。

1. 新 create-only 输出目录，保存完整 source/input/runtime identity、generation binding 与会话 intent。原 339 源保持逐字不变。
2. 只启动一个新 helper。bootstrap 只给固定 ELF/body/闭包/函数/预算，不给 88 条预期结果或全部 query。helper 完成受控初始化和一次 sealed 映射后输出 ready。
3. 父进程按 ordinal 1..88 建立两份新的 backing file，保存 query 原字节和 pending，再发送一条有界 frame。始终最多一条 outstanding。
4. helper 对该条重新验证 query/body/generation 与函数签名，只调用一次原 native 函数。保留完整 u64、两个 readbuf 观测和 ctypes 时间；关闭该条的全部 loan/mmap 后输出 reply。
5. 父进程原样保存 frame，再检查 ordinal、输入身份、u64、readbuf 与期限；完成后才发送下一条。expected_u32 留在父侧最终验收，不传给 helper，不允许缓存回放替代实际调用。
6. 第 88 条之后发送 finish。helper 退出 sealed context，发有限 final frame并退出。父进程确认 wait4、无剩余 owned process、完整 stdout/stderr、全部 backing files 最终一致、source/input/runtime 前后一致后，才写 generation 的最终接受记录。
7. 没有完整最终证据时，已有 reply_observed 仍保留，但整轮不写 completed。已知异常终态记 failed；不能确认终态记 UNKNOWN。两者都不自动重启或重发。

framing 使用 4 B 小端无符号长度加规范 UTF-8 JSON；拒绝重复键、bool 充整数、非有限值、未知字段及超长 frame。bootstrap 上限 64 KiB，request 4 KiB，reply 8 KiB，final 16 KiB。full-u64 使用固定 16 位小写 hex，纳秒使用规范十进制字符串；不依赖可能丢精度的 JSON Number。

## 6. 新鲜 hidden、递归依赖与 Runtime 集成边界

teacher/protection 的 token prefix 预先固定，并不意味着本轮 body 尚未执行时就已获得本轮 hidden。旧保存 hidden 可用于路由子实验；它不能冒充本轮模型刚产生的 hidden。

递归路径更强：下一 prefix 取决于前一步真实 full-head argmax，下一 hidden 必须等下一次 body 执行后才存在。不能提前发送“未来 query”。逐请求 helper 适合这种到达次序；一次已知 88 输入的 batch 不能证明它已经接入真实递归。[S9:96–126；S10:187–222]

当前 S7 accept_result 要求 termination_confirmed 和退出后 snapshots，S8 done 同样以进程终态为条件。新 helper 存活时，两项尚未成立。所以新 ACK 应使用新 schema 中的 reply_observed/helper_terminal=false，不调用旧 accept_result 并谎造一个已结束结果。

真实 Runtime 最小后续改动需共同审：

- 新 NativeSequentialRouter 的 session 级 pending/reply/final ledger；未 final 的 generation 重载只可观察，禁止继续执行。
- 单独的新 wire 验收函数，区分“可暂供本次内部计算的 reply”和“终态后可对外提交的完整结果”。
- Provider/Session 的 generation 范围 lease：最终 helper 终态前不得把依赖该路由的模型输出作为旧 completed 回执公开提交。每次 head 的 76 字段恢复仍照做，但本地恢复成功不等于 helper generation 已终态。

现有 request_context 的锁只覆盖一次 probe 与该次证据，不是已经实现的跨全部请求持久 helper lease，也不是跨进程 CAS。[S10:69–151,246–270] 若坚持旧每次 probe 完成前必须 helper 退出，便没有这项跨 probe 持久化收益。不能同时宣称旧终态语义未变和子进程仍在服务下一请求。

本轮建议先做独立 route-only协议，最终回复统一验收；不改现有 Provider、bool/indexed profile、模型、候选或 76 字段合同。

## 7. 异常、恢复和迟到

|观察|可记事实|不得执行|
|---|---|---|
|Popen/启动返回前异常，没有可信 handle|start_attempted；终态不能证明则 UNKNOWN|再建 helper 或重发同一 intent|
|pending 已落盘，frame 部分发送/回复部分接收|保存所有部分原字节、已发送/接收数量|将未收到 reply 推成“native 没运行”|
|已收到 reply，随后 helper crash|reply_observed；终态可确认则 failed；最终接受仍 false|把早先 ACK 改成旧 done，或释放成功 generation|
|有效终态观察晚于截止|真实 wait4 与 late=true；不接受为预算内成功|借 cleanup 窗口把迟到结果算通过|
|readbuf 改变、错 generation、错 u64、留存失败|原件、具体失败层、poisoned=true|修复 buffer 后继续下一条|
|重启读到没有 final 的 ledger|只读核原 pending/reply/进程身份|从 ordinal 接着跑或自动补算|

异常时仍退出当前上下文并尝试关闭全部 mappings、dlclose 与 fd；所有清理步骤分别记录，保留主异常。强制终止情况下不能声称 Python finally 已运行，必须靠 owned process terminal/资源退出事实与剩余文件观测给出范围。

## 8. 有限预算与成本口径

候选上限：1 个 helper、88 次 native call、warmup0、repetition1、无模型/VM/build/adopt、无自动重试。父进程单 CPU/nice15，AS512MiB、CPU soft/hard15/20s；helper AS256MiB、CPU25/25s，CORE0、FSIZE8MiB。bootstrap5s，每条 native 回复期限1s且受全局期限约束；正常主窗口115s、清理5s，outer120s。输出合计16MiB、最多512文件、stdout2MiB、stderr64KiB。它是新候选预算，不是旧实际的追加权限或已验证适配。

新 owner 应保存：

- helper 从创建到终态的 wait4 user/system CPU、maxRSS 原单位及终态；
- owner 自身 CPU、外层整体 wall，与 helper wait4 分开；
- ready 延迟、逐条发送到 reply 完整观测的 wall、验证/落盘时间、最终清理时间；
- child 报告的每条 ctypes 区间；只作为 native 函数包围的 wall；
- 所有 IPC、snapshot复制、哈希、完整源检查、ledger/fsync与日志字节成本。

不能把 helper 生命周期 CPU 除以 88 就称为独立测得的每条 native CPU。持久进程等待新鲜 hidden 的 idle wall 也属于生命周期，需单列；不能从真实模型 end-to-end 时间中删除。若外层 wait4 已包含后代成本，不得再加内部同一费用；以明确计量范围并列展示。

已发布 single88/batch88 是固定顺序单观测，可作为历史事实，不能代替新 sequential 测量；没有授权重跑两旧 arm。即使未来 sequential 实际通过，它也首先证明有限路由协议，而非 LLM训练、完整推理或多运营商去中心化速度。

## 9. 本次交付边界与下一步

交付包含源码映射、完整固定身份、机器可读的小协议和状态。没有 executable helper、framing 实际控制或新 dispatch。下一次实现可限于三个小模块：有界 frame 编解码、单 child 在线循环、owning parent/ledger；全部置于新命名空间并显式依赖固定 Hepta 闭包。先审完整源码，再由 Root 决定一次有限资格和一次 saved88 路由实际。原 helper、旧 profile、原实际与失败历史均保持。

独立短语义核来自 interval_verify：仅根据上述已读合同，同意 ACK 不等于 terminal，且中途失败不能把已 ACK 的 query 当最终接受；其未重新全文读取 runner，也没有执行。本文不将该短核写成完整源码 peer。

本次准备过程中仅发生元数据读取错误：首次引用 source 文件的父目录不正确、一次 V8 摘要工具没有 TextEncoder、一次把返回的 Python 文本误当 API JSON解析；均在科学调用前失败并按实际响应修正。它们没有改变源码/实际原件，也没有触发 native、模型或 H 请求。
