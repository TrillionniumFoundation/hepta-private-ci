# 精确 affine envelope ledger：数学 API 与作用范围

本实现来自原 V2，原文保留且未修改。其 Git blob 为
ce238c68d391f2ad6607306bbf65eb754e6bda87；SHA256 为
318f444199539935c58e43e62c0551b21a099e965664243579adc5c183b2fdcc。
提供的发布 commit 为 552b7e4e902462a55ae882608e108d96cf358034；本次
按 blob 读取并以 Git 对象编码重新核对，没有另行声称核验该 commit 的 tree。

## 1. 固定上下文

Context 精确绑定十项 SHA256 身份：完整 parent、字段布局、共同 basis、
约束映射、阈值、来源版本、存储语义、严格后验协议、u 语义、精确系数语义。
另绑定有序且唯一的物理 rows、闭有理数域、全部资源预算。
上下文按完整不可变结构相等比较，不仅比较 parent 或数组形状。

每个身份摘要代表 caller 已冻结的对象或协议。本内核不能仅凭这些字符串
证明实际 parent、basis 或约束推导正确；实际实例须有独立来源绑定。
输入线必须在整个共同域有效地表达 kappa_j >= alpha+beta*u 的下界。
r=0 的独立条件、r<0 的上界或未经转换证明的动态核条件不属于输入。

数值内核接受任意非空有限闭有理数区间，包括负域和 singleton，供一般
仿射代数及合成资格使用。这不扩张当前 PFT 模型的物理 u 域；实际实例
必须绑定自己的已证明共同域。每批包含 len(rows) 个坐标，最多 768。

## 2. 不可变类型与接口

`Line(alpha: Fraction, beta: Fraction)` 是全域有效仿射线。
`Segment(start,end,alpha,beta)` 是规范包络的一段。
`Budget`、`Context`、`Addition`、`Removal`、`State` 都是 frozen dataclass，
内部序列为 tuple。各入口接收可选空 trace，并填入状态和有限工作量计数。

| 接口 | 含义 |
|---|---|
| `empty(context, trace=...)` | 创建全部坐标为零的空历史状态 |
| `prepare_batch(context,tag,origin,raw_columns,trace=...)` | 各列原线去重、排序、规范化，生成一个不可变整批 Addition |
| `apply(state, Addition(...), trace=...)` | 同 tag 相同载荷重传幂等；不同载荷拒绝 |
| `apply(state, Removal(context,tag), trace=...)` | 将整个 tag 永久加入墓碑集；允许先于添加到达 |
| `join(left,right,trace=...)` | 同上下文无冲突历史取并，重建所有活跃列包络 |
| `query(state,u,trace=...)` | 精确求固定域内每列可见包络值 |
| `state_wire` / `restore_state` | 规范 JSON 编码和严格恢复，重新检查所有 batch 与可见缓存 |
| `message_wire` / `restore_message` | 编码和检查完整上下文及 immutable payload |

没有合并局部最优 u、局部权重、局部目标值的接口；未知 payload 字段会被
拒绝。没有单线删除接口；修改批次必须撤销旧 tag 并添加新 tag。

## 3. 精确规范化

对每列加入零线。相同斜率只留最高截距；重复线去重。按精确斜率排序，
使用栈和 Fraction 交点构造上包络；交点不严格增加时弹出中间线。
因此仅在内部单点并列的线被删除。随后裁剪到共同闭域，只保留正长度段。
边界上的孤立 ties 不引入零长度段。相邻真正折点处两段值必须精确相等。

singleton 域不保留偶然斜率：直接计算该点的最大值并表示为常量段。
负域按同一有理数顺序处理。不得用浮点近似决定交点或 tie。

输入中的每条保留线来自原批次的全域有效线；在非退化域把摘要段的原线
再次放入 max 不会抬高原摘要。singleton 常量仅在同一单点上下文安全。

## 4. 批次身份、撤销与历史

Addition 的载荷含 tag、origin、原始规范线集 raw_sha256 和各列独立包络。
raw_sha256 对逐列精确线集合排序去重后的规范 JSON 计算；因此重排或重复
同一原线不会改变批次身份，改变被隐藏原线也会改变身份。隐藏原线不保存在
状态中，摘要仍足以支持整批撤销。接收端检查规范包络本身；raw_sha256 的
真实来源须由实际 binding 提供，摘要单独不能证明原线集合的来源。

State 保留全部 Adds 及全部永久 Tombstones，包括已撤销 batch 的载荷。
活跃集合为 dom(Adds) minus Tombstones。可见包络只是从活跃批次独立摘要
重建的缓存；读取外部状态时重新构建并精确比较缓存。

撤销 A 后，被 A 遮住的 B 摘要仍在，因而可以恢复；不同 tag 即使值相同
也各自保留。先到墓碑、后到旧添加不会复活贡献。恢复必须换新 tag。
墓碑和已撤销载荷不进行静默清理，本实现没有历史稳定性或 epoch GC 协议。
没有认证、授权或“只能撤销已观察贡献”的因果权限语义。

无冲突、同上下文的完整状态并集满足结合、交换、幂等。删除后的可见函数
可能下降；可见函数不能只靠追加 pointwise max 维护。

## 5. 原子性与预算

apply/join 在局部新 dict/set/list 中计算。所有坐标、payload/state bytes、
条数、段数、位数和工作量门全部成功后，才返回新的不可变 State。
任何晚期失败都不修改传入 state；不会只接受前几列或悄悄丢弃超限约束。

默认预算含：768 列、每批每列 128 原线/128 段、union 每列 8192 线、
全局每列 4096 段、128 个永久 Adds、256 个墓碑、4096-bit canonical
Fraction、每次 API 5000000 个计数工作单元、raw 8 MiB、message 2 MiB、
retained state 4 MiB、tag/origin 最长 128 个 ASCII 字符。
构造 Budget 还受源码硬上限约束。所有预算字段都是上下文的一部分。

已有状态、incoming payload 的重新资格也有成本，计入各 API 的 work。
work cap 是每次公开 API 调用的门；CLI 的 decode 和 transition 为分别
记录的调用，不能把两者合称只有一次门控成本。CLI 最多 64 条操作，输入
与输出各 8 MiB，底层执行封装另外限定 CPU、wall、RSS/address-space。

Fraction 位数门指约分后分子/分母；比较、整数乘法、排序和约分内部的
临时整数不被声称都小于该门。work 计数列出高层比较、算术、线验证、
求交、段访问、编码等；它们不是等成本机器指令。完整实际 CPU/wall/RSS
另行记录，未计数的 Python 管理开销仍包含在主成本内。

有限 cap 下，不同消息顺序可能出现不同可完成性。特别是 cap=1 段时，
u 与 1−u 先合并失败，而先加入常量2可以使后续完整 join 仅一段。
拒绝的消息不算已接纳；若以后重传成功，是明确的另一调用。
不宣称所有消息顺序在有限 cap 内都必成功。

## 6. 本地 CLI

命令为 `python envelope_cli.py --input INPUT.json --output OUTPUT.json`。
输入包括已编码 initial_state 和 apply/join/query 操作列表。输出采用
exclusive creation；输入文件不被覆盖且前后 SHA 检查一致。
每个拒绝事件含完整 preserved_state、前后状态 SHA、错误和部分 trace；
后续操作从保留状态继续。整个输出超限时显式失败，不截断历史后声称成功。

JSON 有理数为规范 `[numerator_string, denominator_string]`，要求分母正、
互质、无前导零、无负零；避免 JSON number 的精度问题。
所有未知字段或伪造可见缓存均拒绝。此 CLI 只有本地文件 I/O，没有网络。

## 7. 尚未主张的成果

本实现不构造权重、不优化 u、不跑模型、不完成真实网络去中心化实验。
合成资格通过也不能推出真实 C/D 到共同族的有效性、存储后 floor/概率/
保护条件，或训练效率优势。后续真实42×764约束的四逻辑 shard 比较必须
另行绑定数据、域、上下文、预算和实际成本；逻辑 shard 不能称为运营商
节点或真实通信实验。本文及源码不把这些后续 blocker 标为已经闭合。
