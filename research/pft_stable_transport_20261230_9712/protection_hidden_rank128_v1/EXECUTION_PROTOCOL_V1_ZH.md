# 固定 rank128 一次执行协议 V1（SOURCE_ONLY）

## 固定对象与禁止替换

只接受 INPUT.json 原 95,559 字节，blob 3d916451c98da3081167ab2b1752b79292b9cf62，SHA256 04756c8354112a3c43253864760d30a3c1b3a204e5f4739f62f8f20e866add04。JSON 中矩阵 65,536 字节、SHA256 1db117d13202d56df5c1f2e3f8acab5aee292ffd62f8ddd7c5caa71775c7957e；只从这一原件解 base64 一次。没有外部数据下载、NPZ、checkpoint、模型、RNE、gate、候选生成或旧 qualification。

固定模数 65521。四个源码字面量 2×2 控制与一次真实 128×128 消元属于同一个进程，同一累计主要算术门。不得因为秩不足或成本失败换模数、重试、增加控制或修改输入。部分失败原样保留，是否开展另一个新版本由 Root 另行决定。

已曝光点顺序是 old KL_PROTECT32、old PARENT_NEW32 32、new retention64 parent64。整个 JSON 的原 SHA 绑定其来源对象；另外逐块重核 16,384／16,384／32,768 字节，前两个块的 64 条 row SHA 也逐条验证。没有读取新的独立测试集，不把这些点描述为 iid。

## 源与正常命令

文件：

- source/rank128_core.py：纯 stdlib 计算函数 audit(input_bytes, empty_trace, checkpoint)。
- source/run_rank128.py：一个普通 Linux Python 进程，输入 stdin，完整结果 stdout。它不再创建子进程。
- input/INPUT.json：原 Git blob，不改序列化或科学字节。
- THEORY_AND_SCOPE_V1_ZH.md、本文和 SOURCE_FREEZE_V1.json。

Root 在审阅并验证源身份后，可以 create-only staging 到新的独占目录，再使用正常监督入口执行：

`/usr/bin/python3 -I -B /home/qian-qi/pft971240-protection-rank128-v1/source/run_rank128.py`

stdin 为原 INPUT.json 全文。此处只是可审命令，不是派发回执。源路径不是重新打开旧任务的授权。运行前由 Root 绑定具体主机／解释器身份及外部只执行一次的 idempotency key；不得把未知终态当成未运行重发。

runner 对 core 使用固定 bytes/SHA；它在 import 前和计算结束后分别用 O_NOFOLLOW、同 fd 前后 stat、regular/size 与 SHA 读取 core 和自身。自身的期望源身份由 Root 的 freeze／staging 绑定；程序自身只比较前后。read 返回后、close 之前记录实际读取字节。

## 预算

| 项目 | 固定上限／规则 |
|---|---|
| 进程 | 1；不创建子进程 |
| 公开核心调用 | audit 一次 |
| 消元 | 四个 2×2 控制 + 一个 128×128，合计 5 |
| 原 F32 词 | 16,384；两个独立表示各一次 |
| 模数 | 只用 65521 |
| 真实 EA 乘法 | 128³ 乘积累加，128² 最终取模及比较 |
| 包括控制的等式比较 | 16,400 项 |
| 主要算术门 | 每次组合运算进入前检查，总 attempted ≤20,000,000 |
| 固定算法保守上界 | 16,852,218 主要算术，见理论逐式推导 |
| CPU | soft30s / hard35s；1 CPU affinity |
| AS | 256 MiB |
| 内部墙钟 | 45s；每个大循环行间 checkpoint + SIGALRM |
| 正常外部监督 | 建议全进程50s截止，保存权威终态、stdout、stderr；不得扩充算法预算 |
| 输入读取 | stdin cap131072+1探测，实际只接受95559 |
| 源单件读取 | cap32768+1探测 |
| stdout | 最终≤262144B |
| 新科学工件 | 完整 stdout 原件；不另写重复大 ZIP |
| 模型／NPZ／gate／RNE | 全部0 |

内部 timer 在收尾开始时解除，以保全可观察的部分结果；最终科学准入仍核 terminal observation≤45s。最后序列化／stdout 与任何异常收尾由正常外部50s监督兜底。CPU hard35s仍有效。因系统调度而越界只能失败，不能宣称墙钟上界保证必定算完。

所有费用以实际记录为准；静态算术上界不是 CPU 秒数保证。runner 的 RUSAGE_SELF 和 wall snapshot 截止最终序列化之前，不冒充完整外部进程成本。Root 的正常监督终态与费用另行保全。没有额外 supervisor 子 Python 或递归重试。

## 固定独立检查

4 个 2×2 控制的输入、预期 rank/RREF/E 均是手写字面量。除原始控制整数取模外，不读取科学矩阵来生成预言。包括一次模秩低但实秩满的反例，以阻止错误的实亏秩结论。

真实输入两条 F32 路径分别为：

1. 完整有符号整数 h·2^149，再取模。
2. 从四字节重提符号、指数、尾数，使用另一份按模构造的 2 幂表。

全部 16,384 余数必须一致。独立 EA 检查使用第二条路径形成的 A，普通整数点积先累加后取模，不调用消元原语重放行步骤。所有 E 与 RREF 原条目完整保留；输出也保存其规范 u16LE 身份。

主结果允许两种正常完成状态：

- full_real_rank_established：RREF=I 且 EA≡I，全实秩已证。
- real_rank_lower_bound_only：完整检查成功但 r<128，只证实秩≥r。

第二种是诚实完成的弱结论，不是改变输入以寻求成功的理由。无论哪一种，real_rank_deficiency_established 始终 false；native bitwise 与 1/5000 容差不可能性字段始终 false。

## 失败留存与出口

每个主要组合算术先登记 attempted，过门后 admitted，返回后 returned，再做范围验证并登记 validated。计数不包括未列入的位运算／比较／哈希等机器工作；它们受固定循环次数、输入量与进程资源门约束。

core trace 在消元期间即时挂载当前 RREF/E、主元列与阶段，普通异常保留已观察值；独立验证后才移除 active_reduction，把完整见证置于成功结果。控制逐例留原输入、字面预言、完整实际见证与主要操作数。不会把未完成见证称为满秩。

运行器保留固定输入身份、前后源身份、资源限制、实际成本快照、核心结果或部分 trace。输出 cap 失败只发显式不完整摘要并 exit1，绝不称完整结果已保全。外部中止、内存不可分配或 stdout 无法写入时，完整 JSON 不能保证；Root 需按实际权威终态/已接收原字节记为失败或未知，不重发原任务。

## 准备状态

当前仅源码作者化、静态数学推导、原 JSON 文本元数据检查、Git blob/tree 留存；没有 Python import、AST、F32 解码、消元、控制或科学执行。Root 全文审阅与具体运行环境绑定是后续派发前置；本包不提供提前写成 passed 的结果。
