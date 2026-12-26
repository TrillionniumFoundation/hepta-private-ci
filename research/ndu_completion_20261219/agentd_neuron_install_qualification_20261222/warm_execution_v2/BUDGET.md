# Agentd warm v2：固定预算与保全账

本候选只复用原 Agentd 任务自己的 `run_v1/workspace`、`cargo_home`、`target` 和 `tmp`。原失败已经完整保存在普通提交 `4f9d3ab5a93027bcc8c20094d8726b2d13cd2ba8`；原 RESULT、全部流、准备记录、源清单和 OUTPUT_MANIFEST 均不覆盖。源审计和本文件的整数加法不构成一次实际编译。

## 保持的原数值上限

| 项目 | 本轮合同 |
|---|---:|
| H / 工作 / 最终收尾 | 1800 / 1680 / 1760 秒 |
| 内存 / CPU | 8 GiB / 200% |
| Cargo / list / 每一 exact | 1500 / 10 / 30 秒 |
| Owner 命令 | 1 Cargo + 1 list + 8 exact = 10 |
| Cargo 每流 / 其余命令每流 | 16 MiB / 1 MiB |
| 受控读取 / read 调用 | 8 GiB / 200000 |
| Python 与 Owner 受控写 | 1 GiB |
| 全部受控 metadata | 32 MiB |
| 同一任务整根逻辑字节 | 12 GiB |
| free reserve | 2 GiB |
| 独立执行产物 | 单件最多 512 MiB |
| 非产物证据 | 最多 64 件 / 96 MiB |

原 source-copy 10492 / 110705193 B 和 cache-copy 2268 / 343508292 B 数值仍在原 LIMITS 中，但新实现的复制调用均为零。它们描述保留输入规模，不授权再复制旧依赖。新文件只有固定执行源码、Root 授权输入及 run_v2 输出；Cargo 获准写原同任务 cargo_home、target、tmp，不获准写 workspace 或旧证据。

## 统一 8 GiB 读取预算

原 byte_inputs 的 8 GiB 在启动时分为两份互斥额度：观察原语 1610612736 B（1.5 GiB）、原 compiler/command/artifact 原语 6979321856 B（6.5 GiB）。调用额度相应为 80000 与 120000。bootstrap 的已读字节和调用先计入前者；原 Owner 返回 stdout 的最大读取量仍由 worker_checks.command 从后者逐命令预留。不是另加一个 8 GiB 额度。

观察侧保守字节表：

| 读项 | 字节 |
|---|---:|
| 10492 源文件两端完整内容，许可链接按原规则 | 221410386 |
| 2268 固定 cache 与最多十 alias 两端 | 841638164 |
| 原失败 10 原件 + 原 MF 两端 | 17508578 |
| 原 22 输入角色两端 | 10072014 |
| 当前观察 13 输出两端，各次总 96 MiB 上界 | 201326592 |
| 15 项 Owner runtime 两端 | 37931164 |
| 两次有限 proc 观察合计子帽 | 67108864 |
| bootstrap、新固定输入、必要重复 keep 读取及固定许可额外读取 allowance | 16777216 |
| 观察 MF、原 AUTH/UNIT、Root 完整 receipt allowance | 8388608 |
| 合计 | 1422161586 |
| 1.5 GiB 内剩余 | 188451150 |

从固定 SOURCE_TREE 和原 private-cache pins 逐条按 1 MiB 块加 EOF 计数：source 两端 41954 次、cache primary 两端 9412 次、十 alias 两端保守 188 次。再加 proc 合计 20000 和其余固定输入 2048 次 allowance，合计 73602 < 80000。source 最大文件 1846236 B，小于原语 2 MiB 门；不是将所有源大小猜成统一上界。

byte_inputs 侧保守字节表：

| 读项 | 字节 |
|---|---:|
| 原完整 compiler profile 两端及其固定 manifests | 4473162066 |
| 单件 512 MiB 产物四遍 | 2147483648 |
| 10 Owner 返回 stdout 预留：16 + 1 + 8 = 25 MiB | 26214400 |
| 10 receipt 各 1 MiB | 10485760 |
| 完整命令双流：32 + 2 + 16 = 50 MiB | 52428800 |
| 完整非产物输出清单读取 | 100663296 |
| RESULT 额外完整回读 allowance | 12582912 |
| MF 额外完整回读 allowance | 12582912 |
| ancestor config allowance | 1048576 |
| 固定 license allowance | 1048576 |
| 合计 | 6837700946 |
| 6.5 GiB 内剩余 | 141620910 |

两侧表合计 8259862532 B，距原 8589934592 B 帽余 330072060 B。表中的 allowance 是保守收费槽，不是预称真实读取次数。运行时仍逐读预留、到帽停止并保存失败。正常 byte_inputs 文件角色与完整块/EOF 计数远小于其 120000 调用帽；不把 OS loader、Python import、Cargo 自身的所有内核 I/O 冒充已计入显式 Python 读取计数。

观察原语的 metadata 1000000、opens 600000、每树 100000 文件 / 30000 目录、深度 40 等原固定上限不扩大；bootstrap 预留 8192 metadata / 4096 opens。目标树及系统进程的当前数量仍未知，达到原语限额会保留失败，不能以字节表证明任意 12 GiB 树都必可扫完。独立 proc 子帽为两次合计 64 MiB / 20000 read calls，同时保留每次 16384 PID、256 matched PID、32768 fd links 等原门。

## 产物独立保全与写账

只有原 Cargo 成功、完整 Owner 关闭且 JSON 仅有一个真实 codex_hepta_agentd lib-test artifact 后，才复制该文件。原目标必须普通、单链接、可执行、无 set-id/sticky 位，大小为 1..536870912。复制前另做完整 strict 整根计量并验证 A + S ≤ 12 GiB 和 F ≥ S + 2 GiB。

四遍完整读取严格是：

1. 读取原文件，边做完整 hash 边写 create-only 独立副本；
2. 对副本完整读回；
3. 所有命令后对原文件完整再读；
4. 对副本完整再读。

不是先 hash 一遍再另读复制。两文件 dev/inode 不同，副本 nlink=1；mode、uid、全内容 pin 和两端 stat 明确保存。list 与八 exact 使用副本；每条命令前后只检查两文件 metadata，不再额外全读大产物。若 copy 中途失败，部分文件保留；其身份未闭合不能成为执行产物。

写量最大为 artifact 536870912 + Owner 双流 52428800 + metadata 33554432 = 622854144 B < 1 GiB。Owner metadata 先留 10 × (1 MiB + 65536) = 11141120 B，其他 JSON 由原 put 累计预留。正常非产物证据 57 件，最多额外一件 FINALIZATION_FAILED；独立二进制不藏进 96 MiB 日志帽，而同时受明确 512 MiB 单件、1 GiB 写帽和同根 12 GiB 盘帽约束。

副本只保全这一个 ELF 原件；动态链接器、共享库、测试数据、工作目录及 Cargo target 的其他内容不因此成为独立闭包。不能宣称后续任意时刻仍可执行。原 target 内容也可能消失或变化；本次 Cargo 后实际选出的原件及副本有本轮完整 pin，旧失败 target 仅是经前置观察和当前检查允许复用的生成域。

## 时间、磁盘和失败边界

新 Owner 是已资格的 Linux subreaper Owner7 原字，仅 DISK_INTERVAL_NS 从 10 秒变 60 秒；关闭、kill、drain、wait、ECHILD、自然/清理 group-reap 和 signal/subreaper 恢复函数体逐字不变。七个历史资格并未执行新 cadence，本轮仍须十个真实 Owner 全部关闭。

整根计量涵盖旧失败证据、保留源码、生成域、新 source_v2/transport_v2 和 run_v2。准入以当前完整 strict scan 的 A 使用 F ≥ (12 GiB − A) + 2 GiB。执行中完整扫描间隔以完成时刻起算，60 秒是触发阈值。原 Owner 的每次 poll/等待回调以及 walk 内会调用 cheap-free，1 秒是节流阈值；阻塞的 stat/walk/read/调度仍可造成更长间隔，**没有硬最大间隔或全机独占 free 保证**。原 78128961620 ns 最大间隔及 107/108 扫描、deadline 失败保留，不以净增长推未来峰值。

正常/失败收尾均尝试全 source/cache 内容、target/tmp metadata、受限 proc、compiler/runtime/全部输入、独立产物两端和最后整根/free 检查。第一错误不被后续 close 错覆盖；观察 I/O 的延迟 close 错在 Cargo 前及最终输出前明确拒绝。输出后错误另写 create-only FINALIZATION_FAILED 并非零退出，不能只读较早 RESULT.passed 判断整个 H 成功。

本计划不证明历史缺失 PID/PGID 对应的所有后代已无写者；旧 unit not-found 只保留为具体当前观察。全机无 writer、不受限进程调查、外部磁盘预约均未获得或声称。没有清理、回滚、自动重试、其他项目扫描、网络下载或新科学数值函数。
