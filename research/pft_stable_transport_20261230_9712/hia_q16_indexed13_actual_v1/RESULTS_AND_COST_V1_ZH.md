# Indexed13：固定十三例的 HIA Core／native 完整观察

## 已经完成的结果

唯一 namespace `pft971240-q16-indexed13-v1` 的正常链完成 8 个 mutation：两件输入登记、一个 context、一个 candidate、Core 准入、直接 emit、完整编码重导出、一次 evaluate。创建 context 1 次，无旧 context 重启，无 adopt，无模型调用。所有静态准备完成后才创建 context。

冻结的保留结果检查器只运行一次，194／194 项通过。13 个固定字面案例在 baseline、candidate 两个角色各执行一次：共 26 次 Core VM 和 26 次实际 native 调用。两角色使用同一个 canonical Core 和同一个 ELF，因此这是有限正确性／接线路径资格；没有优化收益或性能提升结论。

本轮源码是原始 22,550 B／9632aed0…，canonical 为去末尾 LF 的 22,549 B／3170e833…；参数、opcode、13 例字节、profile 和预算均未更改。8 次 mutation 的逐步发行身份、验证结果、完整 artifact 和成本口径均随包保留；全量 RPC 与全局账本另在私有 Library。

## 十三个预先固定案例

| 序号 | 固定条件 | 预期返回 | 两角色 VM／native |
|---|---|---:|---|
| 1 | query 全 +0；只有最后一个中心等于 bias 后的 0；R 全 0 | 12 | 全部吻合 |
| 2 | query 全 −256；body 全 0 | 1 | 全部吻合 |
| 3 | query +0；body 全 0 | 0 | 全部吻合 |
| 4 | query −0；body 全 0 | 0 | 全部吻合 |
| 5 | query +256；body 全 0 | 0 | 全部吻合 |
| 6 | 第一词 −256 之外相邻有限数 | 13 | 全部吻合 |
| 7 | 第一词 +Inf | 13 | 全部吻合 |
| 8 | 第一词 NaN | 13 | 全部吻合 |
| 9 | 前 127 词 −256、末词 NaN | 13 | 全部吻合 |
| 10 | query、body 长度均 0；query 长度门优先 | 13 | 全部吻合 |
| 11 | query 正常 512 B、body 长度 0 | 14 | 全部吻合 |
| 12 | query +0、12384 B body 全 255 | 14 | 全部吻合 |
| 13 | query +0、中心全 0、首半径 2^55+1 | 14 | 全部吻合 |

第 13 例的超界 u64 半径用原字节 `0100000000008000`，未经过不精确的 JavaScript Number。R=0 是这个固定 Core 接口的合法数值；不据此声称旧 V1 factor codec 接受 R=0。第 9 例验证完整 query 域检查不会被前面的潜在命中短路。这里只覆盖所列固定输入；未强制 malloc 失败，也未覆盖所有 NaN payload、所有合法中心/半径及所有 ABI 失效情形。

## 资源和实际机器产物

每个 VM 角色观察 316,458 steps、9 次 allocation/free、1,070 次 loan start/end、142,368 B 外部快照，最大 Core heap 1,024 B。26 次 VM 的返回账本均没有 live owner、live byte、local loan 或 chain；两个角色的资源可观察量相同。这些是 VM 的计量，不冒充 native 的 malloc/free 监测或全部机器指令计数。

第一次 emit 和 encoding check 的第二次重新生成／链接均保留。两个构建的 object 身份一致，ELF 完整字节一致。原始 object 为 9,576 B／cb06313a…；ELF 为 22,216 B／5882ab1e…。两件均已按服务发行 artifact 读取完整字节并核 SHA，不只保留 build receipt。代码生成走直接 machine/object emission 加 ld 链接；没有从这点推导独立 ISA 语义证明。

Core 准入的 proved 是已识别 whole-program checker 对当前 canonical 字节的接受谓词。encoding_check 是相同实现的完整重新导出／链接、object 与字节一致，可保留共同实现缺陷。有限 VM/native 比较也不补成全输入 formal refinement、任意 caller 生命周期、并发、异常资源耗尽、硬件或整个语言的安全定理。

## 费用：只归属于这个实验

全局账本有 8,280 条记录，但公开投影只选择本实验已实际发行的精确 request ID；对于非空 context 字段另要求等于 `ctx-f39e45823bee4288ba459ccf54995f45`。没有按相邻 sequence 猜归属，也没有汇入 indexed8、inline2 或旧 Q16 V1/V2。

| 可观察口径 | 原记录 |
|---|---:|
| 7 个 mutation 的 evaluation 前记录及 3 次关键读取，共 10 条 | 8.113561774 s |
| 本次 evaluation 至报告的服务 wall | 4.755023320 s |
| 上述不重叠两项之和 | 12.868585094 s |
| reference wall（evaluation 内含） | 4.000115005 s |
| native 两子进程 wall（evaluation 内含） | 0.461001957 s |
| baseline native 子进程 wall | 0.228538320 s |
| candidate native 子进程 wall | 0.232463637 s |
| baseline 13 次 ctypes 调用计时合计 | 359,428 ns |
| candidate 13 次 ctypes 调用计时合计 | 368,885 ns |
| context 创建至链末客户端观察 | 143.558 s |
| 第一 RPC 至最后链 RPC 返回 | 220.194 s |
| 后续保全开始至最后读取 RPC 返回 | 1379.011 s |
| 冻结保留结果检查器一次客户端耗时 | 1.690 s |

reference/native 子进程 wall 和函数计时是 evaluation 的内含组成，不能再次加到 12.868585094 s。函数计时含 ctypes/FFI，快照 reset 和完整字节 hash 在函数计时外、在子进程 wall 内。baseline/candidate 相同代码的微小计时差不作为速度结论。两个 build 的费用分别落在 emit 和 encoding verification 的记录中；没有单独 build CPU/RSS 观测。

客户端链 34 次 RPC，后续收取 84 次只读 RPC 均返回；后续 RPC duration 合计 1488.329 s 有并发重叠，不等于 elapsed 或 CPU。保全 wall 还包括中间身份和持久保存动作。服务端完整 CPU/RSS、客户端 CPU/RSS、收取阶段服务端费用、外部和金钱费用没有完整量测，保留 null。原服务 `external_costs_complete=false`、`full_search_cost_complete=false` 不被改成 true，账本缺失费用不记为零。

## 保全与边界

15 件 artifact 共 45 页、2,088,159 payload B，均已到 EOF 并全 SHA 核对，低于 64 artifacts／512 pages／16 MiB 限额。此前 context、diagnostics、build 三份完整读取直接复用，无额外重复科学运行。全局原账本 1,836,797 B／ba619292…、原执行 state 505,011 B／d06a854e…、收取全量 RPC 5,265,825 B／745c549b…均私有持久保留。公共目录严格排除全局历史和完整 RPC，仅保留本实验 artifact、发行身份、受检结果与精确归属投影；`.private` 文件名不被当作隔离措施。

这次没有使用 140 真实 hidden 的 workload，也没有解决其 capture-root 权限／配置缺口；没有新模型或候选构造。未来可变 N、32+520N、generation 和高位错误码 ABI 是另一个 source-only 接口，不能把本轮固定 12-cell 的结果或已经完成的 V2 codec 资格迁移为该 gate 已执行。
