# 有限资源与完整保全预算

## 固定逻辑工作

本包固定读取 82 份父原件，完整处理 13 点、6 个对称段、12 个候选，所有证书同时启用。它不读取 13 张 GRAPH 来重建物理图，不重跑父 18 张表或 45 次 jet；父数值资格由精确 root admission 连接。新逻辑是有理区间四则、比较、中心差分关系重建和有限候选选择。

每个被解析的有理分子／分母最多 8,192 bit，规范十进制字符串各至多 2,500 字符；每次返回的 helper 算术结果也受 bit 帽约束。MAX_OPS=50,000 是 ce_exact 显式计数的 helper 调用上限，不宣称计数所有 Python 比较、字典操作或内部大整数指令。超限立即拒绝。中间数可能比输入更大，因此输入合法不意味着任意输入必能在帽内完成。

## 时钟和系统资源

| 项目 | 固定上限 |
| --- | ---: |
| 内部工作期 | 120 秒 |
| 首次关闭后的最大时间 | 60 秒 |
| Clock 起点后的绝对截止 | 180 秒 |
| 外部 timeout | 210 秒，TERM 后 5 秒 KILL |
| RLIMIT_CPU | soft 90 / hard 120 秒 |
| RLIMIT_AS | 768 MiB |
| 单 CPU / nice | affinity 1 / nice 至少 15 |
| RLIMIT_FSIZE | 40 MiB |
| 单逻辑输入／输出文件 | 32 MiB |
| RLIMIT_NOFILE | 64 |

这些是失败边界，当前没有完成耗时测量。v1r1 不改变任何帽，也不增加另一只钟；写前 binding、root review、source 原字和 self observation 的读取均计入同一工作期。外部工具并没有因此获得一个已实施的工具级内存帽；RLIMIT_AS 的 self observation 会保存，外部身份由 root 的实际 exec/poll 回执另接。

## 读取预算

父原件总读取额度 256 MiB，预留依据已固定或 manifest 绑定的完整 bytes，在读前计入且失败不退。源／root review／input binding 有各自固定 32 MiB 或 64 KiB 单件帽；父输入预算不冒称统计任意外部所有系统读取。

纯 stdlib metadata 已核固定 82 件一次合计 46,740,602 B；再完整复读一次为 93,481,204 B，最大单件 2,191,825 B。这是完整 raw byte 的观察，不是执行新消费者或数学函数。源原件规模由最终 MF 全文给出。

## 新输出预算

总新输出硬帽 128 MiB，最多 256 个新文件名、单件 32 MiB。所有 emit 先将 `(reserved_bytes,reserved_names)` 完整发布，然后开 O_EXCL 文件，失败、partial、fsync/读回失败均不退款。成功完成必须有 reserved 等于全部完整 written 的累计；否则不得发成功 receipt。

完整父原件副本占 46,740,602 B。新增 JSON 只含 13 点值／3方向 jet、6 条 FD、12 候选和82份路径/pin/token；不会重复输出其父 full graph 或 ledger 的重编码副本。保留 source-originals、所有 raw 父件和12完整候选后仍按统一硬帽收束；不以估算替代 runtime 上限。每个返回有理数受 8,192-bit 帽，单字符串最多约 2,500 字符；最终静态 manifest 计数与单件 JSON 帽共同约束可达产物。

固定字段和循环给一个刻意放宽的成功结构界：把 evidence、总结果、12份单件、selection、forward handoff 和最终 summary 中重复的数值都计入，少于 1,024 个 interval 对象和 1,024 个额外 rational 对。一个 interval 的四条字符串连同键和标点以 10,032 B 计，一个 rational 对以 5,016 B 计，再给路径/pin/token/名称等非数值字段 4 MiB，合计不足 20 MiB。source 全包必须在最终字节清单中小于 1 MiB。故本固定成功结构的 raw 父副本+派生结果+source 副本小于 46,740,602 B+21 MiB，显著小于128 MiB帽；单件派生结果也低于32 MiB帽。此处是源码有限结构界，不是实测输出长度。

成功文件数为 `110+S`，其中 S 是 source 中含 MF 的完整成员数：5份初始化原件、82份父原件、17份 body 原件、6份尾部原件和 S 份 source 副本。S<=64，因此成功最多174件；两个失败保全件仍在256名硬帽内。无论失败发生在哪一步，写前预留规则仍然适用。

若原件变大、产生更长派生端点或关闭失败导致额外前缀，硬帽可能使本次任务失败；不得为完成而删候选、截断 ledger 原件、关闭证书或扩大资源。失败原件按原规则保存。

## 保全界限

本版只保存全部被消费的82份原件，不替代两父整个目录的完整档案。输出写前准入失败时不创建 out，只有外部日志和退出回执；这不计作丢失一个已获准写入的任务前缀。新 output manifest 不含自身和 receipt，receipt 分别绑定它们；root 后验收集必须保留这两件尾部文件。hard-close 保护截至最后 stdout，极端失败只能保证已经 fsync 的前缀，不保证完整 bundle 或成功 manifest 存在。
