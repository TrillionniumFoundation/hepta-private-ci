# 持久顺序 helper R2：88 个原查询的实际结果

## 结果与适用范围

R2 已由 Root 独立准入并执行一次，权威终态为 exit 0，原始输出完整且耐久。一个 helper 在同一个 sealed ELF 映射生命周期内顺序处理 88 个已保存查询；每个请求获得回复并完成落盘与 readbuf 检查后，才发送下一条。88 个完整 uint64 返回值均接受，176 个查询/规则体快照通过最终检查，最终 wait4 为 exit 0，owned process tree 为空，错误数为 0。

本轮没有模型前向、VM、新编译或 adoption。88 条数据包括既有 12 条 teacher、64 条保护和 12 条递归轨迹中的已保存 hidden；这里的递归数据已经保存，不能据此声称已接通真实模型逐步产生的新 hidden。外部 Runtime generation lease 仍为 false。原 Hepta 339 件依赖、sealed ELF、generation 2 的 6272 字节规则体与原候选保持既定身份。

## 接受语义

回复只表示 reply_observed，全部保持 provisional。只有最终 helper 协议结束、双方 EOF、wait4、owned-tree 清理、176 个 postexit 快照以及 source/input/runtime 后置检查闭合后，owner 才统一接受 88 条查询。full uint64 的高 32 位先核验，未截断错误返回。

R2 保持全局 115 秒主预算和 5 秒清理边界。它把 snapshot、pending 以及 intended frame 的耐久准备放在全局预算内；1 秒局部通信窗口从 send_prepared 前开始，覆盖写管道、读管道、原始 stdout append/hash、完整帧识别、canonical decode 和 caller 返回观察。stdout fsync、reply 文件和 readbuf 后验核验仍在全局预算内，并在下一请求前完成。原 V1 的 SEND_DEADLINE 失败及其不确定标记没有覆盖或重写。

## 实际记录的成本

| 范围 | 实际观察 |
| --- | ---: |
| helper 完整生命周期 wait4 CPU | 0.183011 秒 |
| helper peak RSS | 42460 KiB |
| owner 自身 receipt 前缀 CPU | 0.152963461 秒 |
| owner receipt 前缀 wall | 3.369214747 秒 |
| 88 次耐久准备 wall 合计 | 1.760868142 秒 |
| 88 次通信 wall 合计 | 0.065436971 秒 |
| 88 次回复后保全 wall 合计 | 0.823595130 秒 |
| 88 次完整查询区间 wall 合计 | 2.649900243 秒 |
| 单次通信最大 wall | 0.003463368 秒 |
| 单次查询含保全最大 wall | 0.234252678 秒 |
| native ctypes 内层区间合计 | 0.002968073 秒 |

三段查询 wall 的合计等于完整查询区间合计。ctypes 是内层区间，不能再加进通信或 helper 生命周期；owner 与 helper wall 也有重叠。owner 的成本字段在最后 receipt 写入、fsync 和 stdout 前截止，不能叫 whole-owner 成本。每条查询的独立 CPU/RSS 仍为 null。本记录没有据此计算端到端模型速度比、训练加速比或多运营商效率。

native 内部实际执行了 Q16 解码和量化。保全审查自身没有重新解码 Q16、运行 native 或重新存储候选 F32，二者不能混为“本轮量化为零”。

## 原件与独立保存记录核对

完整原件为 361 个文件、1151643 字节：其中 owner receipt 为 247509 字节，其余 360 个原件合计 904134 字节。原 stdin 为 43697 字节，stdout 为 83563 字节，stderr 为空。双向各 90 个帧包括 bootstrap/ready、88 组 query/reply、finish/final。全部原件及原始控制面响应保存在私有归档。

一次独立 saved-byte checker 通过 5700 项检查：逐件长度/SHA、完整帧 canonical 编码与边界、88 个 u64/记录绑定、176 个快照 SHA、临时 ACK 与最终终态区分，以及整数纳秒的阶段等式。它没有重算路由预言，未重新读取原输入 capsule，也没有再次远端观测原运行结束时的 source/runtime 状态；这些范围在机器结果中明确保留。它检查的是已保存证据的一致性，原生计算只来自 Root 的那一次实际运行。

本地 workspace 收取时曾 ENOSPC；失败的 524288 字节前缀和工具原件保留，后续完整副本转到独立 home 卷。完整 ZIP 为 728664 字节，SHA256 bcb7f3b0f341de9da032bc301ad0f4c95143fb2422dadfcd8bf79869edb6bbda。所有 361 原件的 SHA/CRC 均核过。Git 文本原件逐字读回；二进制 canonical PUT 和树身份成立，但通用 GET 工具拒绝非 UTF-8，完整二进制原件与 ZIP 另外通过逐字 base64 envelope GET 和重新组装 SHA 核验。此传输边界没有被写成 canonical binary GET 成功。

## 尚未闭合的真实集成

本次关闭的是“一个 native helper 持续存在、请求顺序到达、最终统一接受”的有限执行与保全路径。下一步应接入真实 worker 的 held-generation 会话和参数恢复生命周期，同时保留旧的逐调用 terminal wire 语义。不能将中间 ACK 伪写成 termination_confirmed，也不能在 helper 尚存活时提前释放外部 generation lease。
