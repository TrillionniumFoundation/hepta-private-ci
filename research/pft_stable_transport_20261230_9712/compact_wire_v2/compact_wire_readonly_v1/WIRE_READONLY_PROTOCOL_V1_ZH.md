# 原封存消息的紧凑 wire 只读实例协议 V1

## 1. 目的、来源与实际执行边界

本协议只把既有四逻辑分片消息转换成已经资格通过的 HAC1 精确二进制格式，
测量通信载荷与本地接收重建成本，并重放原封存账本的固定操作序列。
它不重新提取 C/D，不重新创建 envelope batch，不运行 NPZ、模型、优化器或候选构造，
也不进行物理分布式网络实验。

输入来自 envelope_ledger_actual_v1 原成功唯一实例。来源公共结果为
16abd9a0168df005284d9f1bd95811dde16fb61bacbb8a7b8f90ac4cd803a66c，
原 source/input/context freeze 为
b393d473b2feaecf4c2fc836971a4aa3b911514010cd843cc538d4411663a6dc。
新 profile 固定两者及原 seal/operator/context/input-profile 的完整 SHA256；
继承原成功结果的 117 项绑定、114 个不同 pathname 的规范摘要。
本次不重新打开这些旧绑定中的任何 NPZ。旧证据与本次独立操作计数分开。

新资格与实际执行分开。先保存本协议、全部源码、来源 profile、合成资格及
合并 source/input/context freeze，根代理全文审阅后显式执行实际 operator 一次。
不得根据未知进程终态或记录写入失败自动重跑。当前协议交付时实际 wire 运行数为 0。

## 2. 唯一数据输入与固定 Context

实际子进程读取四个不同私有 JSON 文件：
FORWARD_INPUT.private.json、WITHDRAWAL_INPUT.private.json、
FORWARD_OUTPUT.private.json、WITHDRAWAL_OUTPUT.private.json。
后两者只用于验证旧最终状态及其封存 SHA；不构造第二份包络原始数据。
输入先通过公共 provenance 检查，再读取上述四个私有文档，每份 JSON 解析一次。
显式输入字节在运行前后各哈希一遍；因此“四份”指不同文档，不声称仅四次物理读取。

Context 完全沿用原身份、parent、basis、gauge 来源映射、选行 4..767、
域 [0,1]、storage semantics 与 budget。42 条约束原分片区间为
[0,11)、[11,22)、[22,32)、[32,42)。所有路径保持 max(0,lines) 的原规范语义。
同 Context 摘要只是精确身份绑定，不是身份认证协议。
旧 JSON CLI 未承诺拒绝重复 object keys；本次 loader 使用已资格 strict_json 拒绝它们。
本次读入文件有封存逐字节身份，因此不扩大旧 CLI 的安全性质。

不把父目录扫描、文件大小或旧源中的 NPZ pathname 当作实际数组读取。
全部显式文件读取记录 attempts/completions、字节和 before/after 身份；
Python imports、OS cache、磁盘物理 I/O 字节没有单独测量。

## 3. 固定五条消息与单次转换

只提取 forward 的四个互异 Addition，tag 为 logical-shard-0..3；
第五条为 withdrawal 中 logical-shard-1 的 whole-batch Removal。
验证原正序重复消息等于 Addition 2，撤销序列确为 remove 1 / add 1 / remove 1，
且原 forward 输出状态与 withdrawal 输入状态逐字段相等。

共享 Context 解析一次；五条 JSON 消息各恢复为原 immutable 类型一次，
各 encode_message 一次、各 decode_message 一次。解码重建分段端点的全部
Fraction 工作及失败 partial trace 保留；不使用会重复解码的 apply_packet。
解码后 message_wire 的 canonical JSON 必须与封存原消息逐字节相等，
并与恢复出的原 immutable message 相等。raw batch digest、tag、origin、
Context 以及 tombstone 语义保持完整。不能由已压缩包络反推出隐藏原始线，
故不把 raw digest 的保留称为重新证明原始约束。

## 4. 唯一固定账本操作序列

从原封存空状态恢复一次，复用五条已解码 immutable 消息：

| 序列 | 消息索引 | 操作数 | 初始状态 |
| --- | --- | ---: | --- |
| 正序 | 0,1,2,3,2 | 5 | 原空状态 |
| 逆序 | 3,2,1,0 | 4 | 同一 immutable 原空状态 |
| 撤销 | 4,1,4 | 3 | 本次正序最终状态 |

不做排列全扫，不重复解码。正序加入四条及重复后、逆序最后一步各与旧 full
状态的 canonical SHA 比较；撤销三步各与旧 withdrawn 状态比较。
另比较本次正/逆序 immutable 状态相等、初始状态未变，共 13 项比较：
5 项 message wire+object、6 项旧状态 SHA、1 项正逆序 object、1 项初态保持。
SHA 比较按既有来源绑定语义使用，非形式认证或密码学研究。

12 次 ledger_apply 都保持原 finite budget 和永久历史/tombstone 语义。
如果任何一步拒绝，保存已完成尝试及 partial work；不自动扩预算。
有限 cap 不保证任意消息流都能成功。本实例不合并不同节点的最优 u 或权重。

## 5. 字节与计算成本的口径

分别报告四 addition packet 之和、removal packet、五 packet 总和、
一次共享 canonical Context bootstrap、四 addition 加 Context、
五 packet 加 Context。Context bootstrap 不使用原漂亮打印文件的长度。
比较旧四条 canonical JSON 消息 613283 B；原 C/D 两数组载荷 513408 B
仅作为不同表示的参考，后者不含原约束来源及 Context/撤销消息的协议载荷。
任何比值保留明确分子与分母，不能把数组字节说成原网络发送量。

分别计时 context parse、legacy JSON restore、binary encode、
binary decode+canonical envelope rebuild、initial restore、ledger_apply、
SHA/序列化、来源检查。API 的尝试先挂在 caller-owned result，finally 写入
wall/CPU；发生错误仍保留已进入的 nested trace。重建成本有代价，
不能仅凭编码体积宣称端到端加速。所有测量都是本机 logical-shard 实例，
不包含网络、共识、重传、transport framing 或运营者间延迟。

operator 记录整个子进程树 wall、wait4 CPU、peak RSS、终态和 source 前后检查。
内部 section 时间是该 whole-child 成本的子集，不得再相加为“总成本”。
输出为新目录，0700 目录 / 0600 文件，全部 exclusive create，禁止覆盖。

## 6. 资源界与失败封存

唯一实际 operator：1 CPU affinity、数值线程 1、nice 增量 15、
地址空间 512 MiB、CPU soft 180 s / hard 181 s、wall 180 s、
单文件 8 MiB。超 wall 向独立 process group 发送 SIGKILL 并尝试收终态；
若仍未知，记录 terminal_unknown，禁止推断完成或自动重跑。

原四个文档最大约 2.7 MB，各在 8 MiB cap 内；新消息仍受原 Context
max_payload_bytes/max_fraction_bits/work caps 限制。已知原消息共 5143 个
保留分段，预计这次不需要扩任何数学预算。运行预算不是成功承诺。
所有输出、source/profile/freeze/public/receipt 的 bytes/SHA 保留。
文件在 Library 持久化；不将 tmpfs 当作唯一副本。

## 7. 最小合成资格

单次有界资格，只用新造小 JSON 与 mock 数学/转换 API：
来源 SHA 错误、旧 seal/operator/context 身份错配、NPZ 路径入口拒绝、
错误 metadata 下私有文档未读、两个晚期缺文件均记账、
callback/trace 的 partial attempts、文件/目录不覆盖、固定 5/5/12 编排
及真正 CLI 的错误 freeze/合成 profile 拒绝。冻结源码前后 SHA 必须相同。
旧 codec 14 项、旧 ledger 10 项均不重跑；本资格不代替它们。
合成例不作为真实数据成功，mock 调用数明确标记，不记为真实 codec 实例。
