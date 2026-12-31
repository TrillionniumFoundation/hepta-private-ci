# 独立的 ClockOwner 客户端确认前沿

目标是让另一台机器记录客户已经确认的事件，以及唯一仍在途的请求。此程序只收定长摘要与协议字段，使用 Python 3 标准库，无模型、网络、设备操作和用户数据。见证的语义成立须由可信的客户端核对主机身份、完整请求、返回内容和重放结果。它本身不能判断一次权重编辑是否有效，也不赋予任何外部行动权限。

## 线协议

`python3 -IB owner_witness.py /absolute/new-or-existing.sqlite` 每次从 stdin 读一行 ASCII JSON 并等待 EOF。含行尾在内至多 4,096 字节。单行 JSON 输出后退出 0，业务拒绝同样退出 0。嵌入测试进程也可用 `exchange(path, msg)` 直接取得 dict。带 fault 的调用只能置于独立测试子进程，故障分支会立即退出整个当前进程。

- 全部消息含 `op`、`identity`、`session`。identity 为 ClockOwner 的规范身份摘要，session 为 1 至 128 个非 NUL ASCII 字符。全部摘要恰为 64 个小写十六进制字符。
- `init` 仅在新文件建库，在同一既有库返回当前状态，绝不重置。正常恢复用 `status`，文件缺失就停止，不能自动 init。初次创建本身中断可遗留不完整文件，必须隔离核实。
- `begin` 增加 `attempt`、`seq`、`kind`、`request`。attempt 为从 1 开始的逻辑尝试号，seq = attempt−1，与不可撤销的主机事件一一对应。传输重试必须沿用原号，不能另领号。kind 为 forecast、observe 或 terminal。先持久登记才可提交给主机。在途时不能替换请求，也没有跳号或清空指令。若登记的请求无法合法执行，必须显式停止并核查；调用方应在 begin 前完成内容与范围预检。
- `commit` 带完全相同的四个字段，另含 `state` 和 `receipt`。只有原登记请求可以首次确认。既有事件按相同字段重试，不再次推进；任一摘要改变则拒绝。
- begin 或 commit 可在实验时额外指定 `"fault":"before"` 或 `"fault":"after"`。仅首次真实变更会在 SQL COMMIT 前或后执行 `os._exit(71)` 或 `os._exit(72)`，没有成功输出。历史重复与拒绝不触发故障。真实运行不应传此字段。

成功返回 `{"ok":true,"code":"…","n":0,"root":"…","pending":null}`。n 是已确认条数，root 仅覆盖已确认事件。pending 非空时含登记的四个字段。即使重试历史，返回的也是**当前**前沿。成功代码为 created、exists、status、begun、pending_repeat、committed、committed_repeat。拒绝返回 `{"ok":false,"code":"…"}`。missing、scope、malformed、attempt、conflict、unpaired、phase、closed 区分库缺失、范围、格式、尝试号、字段冲突、未登记、阶段、已关闭。corrupt、storage、busy 均须停止认定成功，先查 status 并核对原件。重复键和扩展字段拒绝；整数采用 JSON 整数词法，不接受布尔值或 3.0。

## 与实体配对

沿用 `owner_span_physical.py` 的 seed 和 extend。H 为 SHA-256，数组是紧凑 ASCII JSON。初值 R₀ = H(["clock-owner-span/1",identity,H(session)])。第 i 项 Rᵢ₊₁ = H(["append/1",Rᵢ,i,kind,Q,S,P])。

1. 在可信客户端确定绑定身份与会话。按原 owner 的规范 JSON 排序序列化 dtype、kind、sequence、shape，后接单个零字节和观测的小端 f64 原始字节，得到 Q 的摘要。无观测时 dtype 和 shape 为空值且不附数组。先把原始请求留在可恢复的本地队列，再调用见证 begin。
2. 核对返回的 n、root 与 pending。仅在 n=i 且 pending 精确匹配后投递该条主机请求。已完成的历史重试应核对完整前缀，不应重新执行副作用。
3. 检查主机回执的 session、owner_identity_sha256、sequence、revision、kind、request_sha256。S 取 state_sha256，P 为完整回执经 `codec.canonical` 编码后取 SHA-256。见证 commit 成功且核对返回前沿后才能向上层宣告已确认。
4. 恢复时读见证 status，自独立可信冷态重放主机事件并重建每一前缀。主机少于 n 条、或前 n 项 root 不同均拒绝。主机恰有 n 条时，若在途，按本地保留的相同原始请求重试。主机超前 1 项时，必须有唯一匹配的在途记录，重取原回执并完成见证 commit。其他超前或分叉拒绝。没有原始请求不能用摘要猜测内容。

| 退出点 | 重开见证可见 | 正确操作 |
|---|---|---|
| begin 提交前 | 未登记 | 用同一尝试号重试登记，未登记前不向主机提交 |
| begin 提交后失回执 | 已登记 | 重取相同在途，核对后才投递 |
| 主机提交后、见证 commit 提交前 | 已登记，n 未推进 | 确认主机确为同一条超前，再幂等取回并提交 |
| 见证 commit 提交后失回执 | n 已推进、旧在途空 | 核对新 root 或重取 committed_repeat，不产生第二次确认 |

## 不变量和限制

单库单身份单会话。一次 `BEGIN IMMEDIATE` 内重算所有事件、每行摘要、阶段和前沿，之后原子更新事件行和前沿。合法账本为已确认行的连续前缀，后面至多有一行未确认的登记。初态为空。begin 仅在尾部增加这一行，commit 仅能填满这一行，重复不改变记录，拒绝不提交变更。由归纳得任意可见提交前缀保持不变量。每个操作读时和本实现临时空间均为 O(n)，单次逻辑写改动两行；保留所有历史用于严格核查旧尝试号。没有测量字节写放大、物理落盘或吞吐。

保证有条件依赖独立见证的持续可用性、事务原子性、可信客户端和摘要比较有效。程序在 SQLite DELETE 日志与 synchronous=FULL 下运行。普通进程退出无法代替断电、掉盘、跨机分区或任意 SQL 底层时刻的试验。见证无密钥、无传输认证、不检查回执正文，第一次匹配的 commit 所带 S、P 是外部断言。已知 Q 并不能证明 S、P 正确。摘要也不能使两端变成同一个原子事务。若整个见证库回退到旧的自洽副本，单库自检仍可成功；验证脚本明确保留这个反例。需要更强的新鲜度保证时必须另有可信单调前沿。不要把旧文件重新 init，也不要仅凭这份见证驱动设备。

## 证据与复验

`owner_witness_plan.json` 从主线 30b15bf8799f198027663477703f2a422c3f2a03 归档的 continuous.sqlite 取 25 项 [kind,Q,S,P] 和 26 个前缀值，来源已由 `owner_span.cjs` 逐字节核对。没有复制观测和回执正文。tests 每行依次为 op、零基事件号、附加字段、预期代码或退出码、事后 n、是否在途。用跨实现固定向量核对每步。不同符号的并发对照会合成一条不同的 Q，仅用于测字段冲突。

本包已用 V8 执行逻辑参考及固定计划。40 个用例覆盖四种中断位置及负控。前六次变更分别选正常、提交前中断、提交后中断，共 3⁶ = 729 种计划和 2,916 次模拟中断，均可重取同一前沿。25 条主线摘要的前缀逐项相同；累计核对 650 次同字段历史重试及 975 次冲突拒绝。V8 只测状态机，未模拟 SQL 存储。Python 和真实进程退出测试留给独立实机运行，不能从 V8 结果推断实机已通过。

```sh
sha256sum -c owner_witness.sha256
node owner_witness_ref.cjs | cmp - owner_witness_v8.json
python3 -IB owner_witness_check.py --scratch "$TMPDIR" --archive
```

复算参考建议 Node 20+。Python 3.14 仅用标准库，要求可用 sqlite3、允许启动子进程，TMPDIR 指向已有可写的本地独立临时目录。进程测试只需同目录的 `owner_witness.py`、`owner_witness_check.py` 和 `owner_witness_plan.json`。检查程序仅在新建的 TemporaryDirectory 中启动自有试件，逐次打开独立解释器，核对四次无输出硬退出、重开状态、错配拒绝、同号争用、三种不一致副本和一份自洽旧副本。争用用并行启动，未保证操作系统一定安排事务重叠。加 --archive 会继续到 25 项并验证终态；该项仍使用摘要，未执行 ClockOrgan。
