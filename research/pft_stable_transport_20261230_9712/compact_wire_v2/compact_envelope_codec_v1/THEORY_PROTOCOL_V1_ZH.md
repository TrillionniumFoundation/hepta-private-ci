# 固定 context 的 canonical 仿射包络二进制编码 V1

## 1. 目的、范围与不变量

本模块是既有 immutable affine-envelope ledger 的独立 wire codec，不改原 ledger 核心、JSON 格式或任何已冻结数据。
发送对象是原 `Addition` / `Removal`，语义仍为整批加入、永久 tag tombstone、同 tag 不同完整 payload 拒绝。
固定父权重、basis、物理 rows、闭域、storage 语义和预算都由已安装的同一个 `Context` 决定。
本工作不合并节点最优 u 或权重，不执行模型、训练或优化器。

每个接收方预先持有并验证完整 Context；消息只传其 canonical JSON 的 SHA-256 二进制摘要。
原始 Context 本体需计为一次独立的 bootstrap 通信成本，不能当作永远免费。
摘要在本协议中用于选择和核对已绑定 context，不提供身份认证、撤销授权、完整原始约束可追溯性或不同摘要输入的无条件数学单射保证。
所有语义定理都以接收方使用同一完整 context 为前提。

## 2. 为什么可以不传分段端点

设固定闭域 I=[l,r]，原 batch 第 j 列的 canonical envelope 为 H_j=max(0,max lines)。
对 l<r，已有 canonical 定义保留每条在 I 内拥有正长度活动区间的仿射线，并按区间从左至右排序；单点域则只保留该点值作为斜率 0 的常数线。
仅传这些段的 (alpha,beta)，从同一 I 重新取 max(0,lines)，可恢复完全相同的 canonical segment tuple。

证明：每条保留线来自原上包络，故它在整个 I 上不高于 H_j；对每个非折点，至少一条保留线等于 H_j。
端点和交点由连续性同样取到 H_j，零线也始终显式纳入 max。
因此两者逐点相等。正长度片段的仿射系数由该非空开区间的函数唯一决定，片段边界由相邻活动线交点及 I 的端点决定。
去掉重复、隐藏或只在单个 tie 点活动的线后，所得 canonical tuple 唯一。
若 l=r，数值已规范化为常数，接收方重建所得值和零斜率也唯一。

所以原段端点虽然可能有大分母，并不需要每次传输。
发送者必须传完整、最小、按 canonical 顺序排列的活动线列表；接收方重建后将其活动线序列与收到的序列逐项比较。
隐藏线、重复线、错误次序、零长度 tie-only 线、单点域非零斜率表示均拒绝；不默默正规化为另一个合法包。

该证明同样覆盖负域和非 dyadic Fraction。实际后续实例的域仍由原 context 固定为 [0,1]，不会在 codec 内改变。

## 3. 精确 wire 格式

所有字节按下列顺序连接，无 padding，无保留字段，无尾随数据。外部负责 framing；单包 bytes 长度就是完整 frame。

| 字段 | 编码 |
|---|---|
| magic/version | 四字节 ASCII `HAC1` |
| kind | 一个 byte：1=Addition，2=Removal |
| context identity | 32 个原始 digest bytes，来自 canonical `context_wire` JSON |
| tag | canonical unsigned LEB128 字节长度，随后 ASCII bytes |
| origin（仅 add） | 同上 |
| raw batch identity（仅 add） | 原 `raw_sha256` 的 32 个原始 digest bytes |
| column count（仅 add） | canonical unsigned LEB128，必须等于已绑定 rows 数 |
| 每列 line count（仅 add） | canonical unsigned LEB128，至少 1，不超过该 context 的 batch segment cap |
| 每条线（仅 add） | alpha Fraction，然后 beta Fraction；顺序为重建 canonical 的活动次序 |

Fraction 用 numerator 的 ZigZag unsigned LEB128，再用正 denominator 的 unsigned LEB128。
ZigZag(n)=2n（n≥0），否则 −2n−1；反向偶数 z→z/2、奇数 z→−(z+1)/2。
分子分母必须约分，denominator>0；零只能是 0/1。
每个 unsigned LEB128 必须最短：多字节编码的最后一个 7-bit payload 不得为 0。
编码器和解码器均在位数与字节计数 cap 内工作；分子 ZigZag 比允许的有符号绝对值最多多 1 bit。

`raw_sha256` 原字节保留，但无法从只含活动线的压缩摘要重新验证已经隐藏的全部原始线。
这与原 ledger 的 Addition 摘要语义相同；来源真实性仍依赖已有来源绑定，codec 不声称补充原始约束证明。

## 4. 可逆性与账本语义

对通过原 `validate_addition` 的 Addition 和合法 Removal，且整个 codec 在固定预算内成功时：

1. decode(encode(message), same_context) == message，包含 origin、raw digest 和完整 canonical columns。
2. 对被 decoder 接受的规范 bytes，encode(decode(bytes)) == bytes。
3. 将 decoded message 交给原 ledger apply，得到与原 message 完全相同的 state；原重发、冲突、延迟加入、整批撤销、隐藏线恢复和永久 tombstone 语义全部保留。

第一项由端点恢复定理、最短 varint、约分 Fraction 和逐字段编码得到。
第二项还依赖 decoder 严格核对活动线列表，排除同函数的冗余线表示。
第三项是对原 API 输入对象相等的直接替换，不新增有状态 merge 算法。

`apply_packet` 先完整解码，再调用原 immutable apply；只有整个操作成功才返回新的 state。
任何列、语法、context、工作量或存储预算失败，都不修改调用方已有 state。已经完成的解析和重建工作仍保留在 trace。
有限预算仍可能使某种消息顺序拒绝；不声明所有消息顺序必成功。

## 5. 预算和失败关闭

不扩大原 Context 的任何预算。
binary packet 总长度使用 `max_payload_bytes`；同时 Additions 仍须符合原 JSON payload cap，以保持可交给原 ledger 的同一对象域。
列数、每列 line 数、tag 字节、Fraction bit cap、exact arithmetic 和 hull 工作量继续使用原预算。
编码/解码新增 varint byte、字节块、context 摘要与 line 计数，与原 hull counters 共同记录。
这类 counters 是有界高层操作数，不是假设大整数比较/GCD/哈希为一条 CPU 指令。

解码只接受不可变 `bytes`。解析时先检查 frame 长度，再在读取每个长度/整数前应用 cap；不依据不可信长度申请无界内存。
对 magic、kind、错误 context、非最短 varint、位数超限、分母 0、未约分、错误列数、空列、非 canonical 活动线和尾随数据一律拒绝。
输入截断在已消费位置拒绝并保留 partial trace，不填零或猜测缺失字段。

codec 本身没有网络连接、文件读取或模型入口。
独立本地 CLI 只做 JSON message ↔ binary packet；context 由单独文件提供，结果文件排他创建，拒绝覆盖。
旧 JSON message 入口使用新 CLI 的 duplicate-key-rejecting JSON parser；这不改变旧 ledger CLI 的默认解析行为。

## 6. 字节与重建成本的报告方式

对第 j 列 k_j 条线，去掉了每段 start/end 的两个 Fraction，以及 JSON 键、十进制引号、标点和重复 Context 文本。
代价是接收端按原 exact hull 算法重建端点，并执行严格 canonical 列表核对。
发送端验证也会重建原 canonical 列；接收方之后原 apply 还会按旧语义验证状态与消息。这些调用分别计数，不能将重建当作免费。

纯 payload 比较报告所有消息的累计 bytes；独立报告共享 context canonical JSON bytes，并可列出“一次 bootstrap + 所有消息”的总量。
去掉 context 不改变第一次连接必须持有完整上下文的事实。
编码与解码的实测 CPU/wall/RSS、原 ledger apply 的成本和模型成本分开；不会把文件大小比较称为真实网络吞吐、延迟或跨运营商去中心化性能。

后续实际验证只能使用已经保存的私有 CLI message 原字节，身份冻结后只读转换、解码回原 JSON 做逐字节比较。
不重新加载 C/D，不产生新包络数据集，不构造权重、不 forward、不优化。
本协议阶段尚未读取这些实际消息，也不承诺实际压缩率；真实收益需独立绑定实例验证。

## 7. 一次有界合成资格计划

在独立数学 direct-max oracle、既有 Addition 对象及手写 tiny wire 参考上检查 exact roundtrip、byte canonicality、负域/单点域、端点 ties、非 dyadic/有符号 Fraction 和多坐标。
检查重发、反序、先撤销后迟到加入、同 tag/raw digest 或 payload 冲突、撤销后隐藏线恢复与已有 state 保持。
对一个固定 tiny packet 的所有真前缀检查截断拒绝；另测非最短 varint、超 bit cap、未约分/零分母、乱序/重复/隐藏线、context/域/预算不符和尾随数据。
安排真实本地 encode/decode CLI 和失败 CLI，保存源冻结、每项真实计数、进程退出码、CPU/wall/RSS 和原 state 未改的证据。
只执行一次有界资格；发现问题时保留失败记录，修订另建身份，不悄悄重跑覆盖。
