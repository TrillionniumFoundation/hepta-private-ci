# 原输出与正式 private CPU600 容量合同

## 输出逐项上限

| 原件/运输 | 单件上限 | 数量 | 合计硬帽 |
|---|---:|---:|---:|
| 原 TRACE_00..07.jsonl | 3 MiB | 8 | 24 MiB |
| 原 STATE/RESULT/SOURCE_BEFORE/SOURCE_AFTER | 128 KiB | 4 | 512 KiB |
| 原完整数学 SOURCE ZIP | 108257 B | 1 input | 108257 B |
| 根 review | 128 KiB | 1 input | 128 KiB |
| 原数学源码展开 | 最大成员 29426 B | 37 | 278620 B |
| 子进程 stdout/stderr（成功还要求原单行 STATE/空 stderr） | 4 MiB | 2 | 8 MiB |
| 云上完整 work 原件 | 单件 4 MiB | 至多 95（不含 INDEX） | 40 MiB |
| FILE_INDEX | 128 KiB | 1 | 128 KiB |
| 完整逻辑 ZIP（只在内存） | 48 MiB | 1 | 48 MiB |
| ORIGINALS_00..15.part | 3 MiB | 16 | 48 MiB |
| TRANSPORT_INDEX / CARRIER_STATE | 128 KiB | 2 | 256 KiB |
| 官方 input/process attestation | 128 KiB | 2 自动添加 | 256 KiB |

因此 private input 为 2 件、至多 239329 B，小于正式 16 件/8 MiB；申报 artifact 为 18 件，正式协议再加 2 attestation，总 20 件，小于 32。全部实际收集文件各不超过 4 MiB，总上限 48.5 MiB，小于正式 96 MiB。父代码 stdout/stderr 属平台独立 8 MiB stream cap，不伪装成数学原件。子进程原始 stream 则已完整进入逻辑 ZIP。

完整逻辑 ZIP 不写入云 filesystem；16 片是连续未压缩的原字节切段，不是 16 个修改后的数学输出。合并 SHA/长度、全成员 CRC/EOF 必须都成立。16 片全部预先列为 artifact，空尾也必须收集到；任何缺片、隐藏成员、重复成员、越界、字节变化或失败均不得准入。不假设 DEFLATE 压缩率。新 carrier 没有改变原数学 IO，也没有把 4 MiB/profile 扩大。

## 真实进程边界

| 角色 | 工作/关闭/绝对 wall | CPU soft/hard | AS | FSIZE | 命令数 |
|---|---|---|---:|---:|---:|
| 官方 private scientific-child 容器协议 | 平台 600 s hard wall | 550/560 s | 16 GiB | 4 MiB | 一次 entry |
| 本 cloud 外层 | 195/45/240 s | 180/210 s | 256 MiB | 4 MiB | 一次原 producer child |
| 原 R1 producer（完全原字） | 120/30/150 s | 110/140 s | 256 MiB | 4 MiB | 原八案，≤969 点 |
| collected reader 外层（ROG） | 105/45/150 s | 120/150 s | 512 MiB | 64 MiB | 一次原 saved child |
| 原 R1 independent checker（完全原字） | 60/15/75 s | 60/75 s | 256 MiB | 4 MiB | 八完整原 trace |
| 安装 | 90/30/120 s | 90/120 s | 256 MiB | 4 MiB | 仅源码/AST |
| private metadata | 60/15/75 s | 60/75 s | 256 MiB | 4 MiB | 仅源/JSON |

cloud child `Popen.wait` 最多 180 秒；saved child 最多 90 秒。两个外层使用一个允许 CPU、nice≥15、NOFILE64、CORE0，无自动 retry、无网络/cloud调用、无模型导入。子进程启动新 session，超期由父只 kill 自有进程组；父 work alarm 转入一次锁定 close，close alarm 直接 kill+`os._exit(124)`，不能吞掉并继续。平台 600 秒是额外外界，不是替代本包 240 秒。

资源是执行硬帽，不是运行时间或 AS 充分性定理。R1 在原上限内仍可能失败；本包不为求通过追加点数或放宽预算。源解包与本地 saved restore 均 create-only、显式 mode0400、文件 fsync、目录 fsync、全文读回，失败保留已有原件及已完成前缀。

## 失败保全与有限性

bootstrap 期间成功读到的完整源码/输入/平台原件先登记；失败时同样保存在 work prefix 并尝试完整封装。数学工作失败时保全其实际已生成全部文件及完整 child streams，源前后异常和保存异常明确分栏；不把 partial result 或旧资格当新成功。硬 close 到期只能保证已经完成 fsync 的前缀，不保证故障时仍来得及生成最终 state 或所有运输片；缺件即保持失败，由根保全平台 stream/normal。

本地 saved reader 的输入捕获上限 64 MiB、≤288 件；实际冻结源总字节加本 20 artifact 上限须在封包时核为小于 63 MiB。完整 read-prefix ZIP 上限64 MiB；source/原输出 restore、独立 checker 小报告与完整流同目录持久化。本地输出父目录需≥512 MiB可用。其 normal 超时210 s，内层150秒不增加。失败时不自动再发 key。

三个原数学文件、CASES、所有原证明/元数据只作为同字源传入。数学上限969点/960updates以及各旧 HOLD 的真假只能由一次未来实际与独立保存算术决定，本次源构造没有计算未来结果。
