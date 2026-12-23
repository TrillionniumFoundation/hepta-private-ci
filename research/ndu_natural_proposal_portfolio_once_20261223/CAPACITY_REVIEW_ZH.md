# a16 v3 单次资格与未来实际接线：容量及计数审阅

本文件只据冻结源码和文件 namespace 计算；未导入候选、执行合成资格、打开实际树/质量或测量压缩率。当前 candidate manifest 为 bb557c6ff97394998647c44324e3f22f744a858cfcba8a8869d33d46ba778b6a。若根审发现必须修正，须形成新的显式版本，本文计数也重新核准。

## 来源是 81 件，不是 78 件

完整来源复制为：

| 组成 | 件数 |
|---|---:|
| 新候选 29 件与自己的 manifest | 30 |
| 三个旧 port manifest 与七份旧原文 | 10 |
| a16 新 reader 25 件及自己的 manifest | 26 |
| b86 reader 11 件、manifest 与 protocol | 13 |
| 不变 3ca retainer 与 stdlib 合成 codec/tree helper | 2 |
| 合计 | 81 |

每件已固定单件上限 262144 B，完整来源总和另限 4 MiB。前后 source identity 是两份记录，不再次复制所有来源到 child 原件。控制器独立暂存完整 81 件；那些暂存字节属于 outer 保全，不计入 child 的 192 次写入上限。

## 成功的首次合成资格原件恰为 167 件

| 组成 | 件数 |
|---|---:|
| 完整 source 文件 | 81 |
| SOURCE_IDENTITIES_BEFORE 与 REQUEST | 2 |
| 1/3/5 三个 fixture 的完整压缩输入及 codec metadata | 6 |
| 九个 graph 的原树容器、完整数学 packet、binding | 27 |
| 十八个 case 记录 | 18 |
| 二十六个预定拒绝的完整 traceback | 26 |
| process 与 completion 两个 fixture 记录 | 2 |
| 路径守卫 sentinel | 1 |
| SOURCE_IDENTITIES_AFTER | 1 |
| qualification content、manifest、terminal | 3 |
| 合计 | 167 |

正常阶段写到 164 件，低于 176 次前缀限制；最终化三件后为 167，低于 192。剩余 25 个文件位置不等于无限异常保全承诺。写入尝试先计数，失败尝试不会被删除来回收额度。

资格包括完整 1/3/5 分支的九图、72 棵合成树、5256 来源叶及 5832 条件 atom、18 个求解请求；没有删掉未选候选。过程外控/真实 archive/完整参数原字仍按协议明确 mock，不能把 167 件推成真实 CLI 准入已通过。

## 字节容量必须给出限制，而不是猜测压缩率

正常前缀最多 120 MiB，完整 child 最多 128 MiB；数学 packet 是完整 64 MiB 逻辑 JSON、12 MiB 压缩上限，原树容器 3 MiB。它们是单件拒绝上限，不是所有九图可同时达到的预算。仅九份 packet 的单件上限合计已是 108 MiB，另有三个 fixture 输入与原树，因此不能从单件 cap 推出整个合成资格必然装得下。

本次没有运行候选来估压缩率，也不声称已经证明它必然低于 128 MiB。第一次执行必须保留真实逐件字节/全部 codec 原逻辑与压缩长度；若 aggregate cap 提前耗尽，结果是失败且现存前缀保留，禁止降低精度、删字段、调整测试或自动重跑来凑 PASS。后续扩大资源须作为独立明确版本/请求评审，不能绕过既定 3ca 门。

## 未来实际完整 1/3/5 schedule 的文件计数

每次实际只处理一份完整原 a16 artifact，不把三种 schedule 累加。令 n 为图数，s 为原 selection 数（n=1/3/5 时 s=0/1/2）。包含所有 source、十份外部原件、原完整 a16 terminal/manifest、全部 checkpoint/layout、evaluation/selection 原件、每图三件、全部前后身份和完成门的成功总数为

    files = 107 + 6 n + s.

故分别为 113、126、139 件，三种均低于 192；五图正常阶段 136 件低于 176。每个完整 checkpoint 是 3308588 B；五图的全量参数原字合计 16542940 B，layout 仍另外完整保留。原件/数学/codec 时间分列，费用值仍是原科学 terminal fee，不含新的 phase compute 或保全耗时。

按真实 write() 的每件上限逐项相加，实际 1/3/5 图的成功路径总上界分别为 43285548 B（41.280315 MiB）、81949828 B（78.153446 MiB）、120614108 B（115.026577 MiB）；五图正常前缀（不含 RESULT/manifest/terminal）上界为 115305692 B（109.964077 MiB），分别低于 128/120 MiB。该界已经计入来源4MiB、原审计terminal4MiB/manifest1MiB、四条原stdio各1MiB、其余六外部原件各256KiB、每图原树3MiB/完整压缩packet12MiB/binding128KiB、全部checkpoint/layout/evaluation/selection及前后身份和终态。它只说明每件均被各自门接受时，实际单份1/3/5 schedule不会因这些成功字段的总和越过aggregate预算；不保证某原件或压缩packet本身能通过单件门，更不保证无限异常。

原始日志或故障超大时不能只保留尾部。实际五图接线仍须独立单次外控、真实 a16 完成门/来源闭包和 root GO，不能把合成资格或本计数当实际成功。

## 外控自己的完整保全

拟独立 once control 将严格暂存 81 件原字节，不导入候选来发现依赖；child 在 -I -B 下、完整源门之后执行固定 qualifier。一个 child；LAUNCH_INTENT 在 Popen 前完整留存，300 秒预算从 Popen 前开始、不含暂存及归档。初始 wait 的任何异常与正常 leader 退出后的残留进程组，都进入同一收尾路径：最多一次 SIGKILL、最多一次 wait、共用 10 秒 monotonic deadline 的剩余时长。系统调用和调度延迟如实记录，不能将此逻辑等待预算冒充实时系统保证。leader 退出且整组不存在才允许完整封包；存活或未知时保留 raw/日志和 HOLD，禁止在变动目录上声称完整 ZIP，零自动重试。

child 的 128 MiB/192 门保持不变。outer 的 stage/source 前后、原 child stdout/stderr、控制源码/协议、真实退出/超时记录、完整 inventory/CRC/hash 和 ZIP 另设 160 MiB/512 文件门。它是完整验收上限，不是操作系统硬存储配额。若原 stdout/stderr 或失败前缀超限，仍留磁盘原件，完成状态失败；不能截断以便封包。native outer 自身的 durable process logs/status 必须另外保全，不伪装进一个自包含自身终态的循环 ZIP。

## V3 源码及归档差分

V2 外控闭包 2ab919cd29a7792426a3790332e0946280e37d50c96497cb62f28c8d64b2a06c 与旧候选 23b 原件保留。本版仅接已授权 bb557 helper UTF-8 长度修正，并补齐 postcheck 原异常组保留、单次进程组收尾/HOLD、ZIP close 后 fsync/完整读回及整个 raw namespace 再枚举；不改资格病例、任何数学规则或 child 192/128MiB 门。LAUNCH_INTENT、时段记录属于 outer，不增加 child 167 件计数。最终 archive 只有在 fsync、CRC、逐成员 SHA、原目录全量命名空间一致全部通过后才有完成终态；任何 finalization 失败保留既有前缀，失败回执覆盖残留成功。尚未 import 候选或执行资格。
