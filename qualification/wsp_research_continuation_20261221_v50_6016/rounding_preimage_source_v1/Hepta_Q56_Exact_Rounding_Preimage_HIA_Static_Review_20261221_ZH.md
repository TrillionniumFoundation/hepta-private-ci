# Q56 精确舍入逆像：独立实现静审

结论：在声明的固定 319 状态、Q147 的第 56 坐标、同一负 F32 binade、有限 RNE64 逐项 readout 合同内，完整静读的两份实现没有发现阻塞问题。不要求修改源码。本次只读取原文并核 SHA，未 import、实例化 Arithmetic、运行 domain/编译器/reference、生成探针或调用原生核。

## 读入的完整原件

| 文件 | 字节 | SHA256 |
|---|---:|---|
| exact_rounding.py | 5608 | efdd76e5abdbc3e1d29eb542524c3dcc1845b72052bbe047965855e6d1441d7e |
| compile_preimage.py | 9625 | b0c7422c1ec1e99b8f86b03150d0ea8f45eb2d35ae6876ba4af63ba8f7986ca9 |
| THEORY_SOURCE_ONLY.md | 6730 | adafefd15087057c15981ffd40696b3444646d4b82da827733d2a4c20dbd19b4 |

来源是 root 的 `continuation_v50/rounding_preimage_source_v1`。本审阅针对这三份原字，不能自动覆盖将来的 binder、worker、资源监督器或其他 kernel。

## 1. 整数 RNE64 与零符号

`value` 对 normal 使用 `(2^52+fraction)·2^(exponent−1023−52)`，对 subnormal 使用 `fraction·2^-1074`，先拒绝 NaN/Inf。返回 Fraction 时有符号零合并为数值零；word 算术单独保留零符号。

`rounded` 先由分子/分母 bit length 和一次精确比较得到 floor(log2(|x|))，再选择量化格 `2^max(e−52,−1074)`。整数 divmod 和 twice-remainder 比较实现 ties-to-even；mantissa 为 2^53 时进位，subnormal 到最小 normal 的边界也走同一整数舍入逻辑。负值通过绝对值对称舍入，非零负数向零下溢返回 −0。

RNE 加法中，两个 −0 的和是 −0；其他精确零和为 +0，包括异号抵消。`add` 的零符号分支与此一致。乘法使用两个输入符号 XOR，覆盖任意有符号零乘有限数。源没有用宿主 float 完成这些运算。

`neighbour` 将 ±0 看成一个数值位置：上邻是最小正 subnormal，下邻是最小负 subnormal；负数编码方向反转正确。返回数值零时统一 +0，不把它当作原运算的存储零符号。后续逆像只比较数值，并且电路只含固定加法、一次变量乘法与最终 numeric argmax，因此这一数值商空间不改变允许动作谓词。

## 2. 舍入半空间与逐加法逆转

对有限内部 threshold t，`lower_rounding_cut` 使用实际前一个不同数值浮点数，并计算精确 midpoint。threshold 的 bit0 正好是 significand parity；偶数含中点，奇数排除中点。它没有假定二次幂两侧 ULP 相同。

特别地，t 为任一符号零时，下边界是 −2^-1075，且闭合；这正好包含舍入为 −0 的负半格。严格大于零先转换为 `>= min_positive_subnormal`，其下界为 +2^-1075 且开端点。不能将两种情形混用，当前代码没有混用。

`ceil64(d,closed)` 先做正确 RN，再与原精确 d 比较；需要向上时只前进一个不同数值格点。精确格点的开切面同样前进一格。故它给出最小满足闭/开切面的 binary64 数值，而不是对 midpoint 使用普通浮点减法。

因此 `inverse_add(t,c)` 确实反转 `RN64(y+c)>=t`。将 bias、固定后缀 products、prefix 依次从后向前撤销，保持每一步的等价关系。feature 7 时，后缀有 40 项，bias 一项，prefix 一项，合计 42 次逆加法，等于记录的 `49-feature`。

## 3. 变量乘法、负 H 与秩切面

变量项前的 prefix 从 +0 开始，依次完成前 7 个 separate multiply/add；后缀 products 每项先单独舍入。由此反转的正是理论中声明的 48 次乘法、48 次累加和最后 bias 加法序列，没有把 bias 移到开头、使用 FMA 或改变归约顺序。与原生实现的联系仍以指定 kernel/profile 的既有字节绑定为前提，本次没有重新执行或扩展原生资格。

H>0 时，乘法舍入切面除以 H 后保留方向和开闭；H<0 时反转不等式方向，但不改变开闭。`projected_cut(..., h>0, closed)` 与此一致。H=±0 的分支只检查数值零是否满足 product threshold，正确返回全域或空域，不除以零。

最终除以极小非零 H 的切面可能超出 binary64；代码保持 Fraction 并直接投影到固定 F32 网格，没有强行 round 回 F64。因此这里不会丢掉远离权重域的有效空/全判定。

两端词 `bbddf92c`、`bbdde83a` 位于同一负 normal binade，编码幅值差为 4338；数值随秩递增，步长 2^-31。闭下界用 ceil，开下界用 floor+1，闭上界用 floor，开上界用 ceil−1，负商也使用数学 floor/ceil。域外切面保留 lower>upper 的空集信号；没有把空集强行夹成一个端点。

## 4. First-legal 与完整状态交集

固定竞争动作按 0..5 的顺序扫描，只有严格更大的数值才替换 winner，所以固定动作内部的平局选择首合法项，±0 平局也按同一规则。变量动作是 action 2，固定 winner 的索引更小时必须 strict-greater，否则 greater-or-equal；严格比较通过 actual numeric neighbour 转换。

只有变量动作与固定 winner 可能胜出。二者均允许时为全域、均不允许时为空、只允许变量动作时取赢区间、只允许固定动作时取其补半区间。target 非法或唯一合法的分支与该语义一致。互补函数要求裁剪后仍为半区间，这正是单变量单调电路提供的结构。

`compile_all` 在出现单状态空集或全局 lower>upper 后仍处理并保留全部 319 行，记录各自允许动作、逆像、冲突及上下界见证。对给定允许动作集合，它输出完整交集；允许动作集合究竟是 Bellman 内域还是外域，必须由上游合同决定，不能由此把非空区间写成 NDU 可行或全局最优。

## 5. 范围、成本与保留限制

|H|≤1 和 |weight|、|bias|≤2^500 下，每个舍入 product 的绝对值仍≤2^500；对逐项和可用整数倍 2^500 的可表示上界归纳，49 项总和不超过 49·2^500。加上 fixed terminal 门及严格邻点，理论给出的 2^507 正向界和 2^510 内部保守界留有余量。反转至多 49 次固定加法仍由这些有限小系数控制；每一步实际 range/bit guard 保持 fail-closed。

8192-bit 门针对约分后的 Fraction 分子/分母，并不独立证明任意 Fraction 内部临时量或整个进程内存上限。新的实际协议仍须明确输入绑定、CPU/wall/内存和失败保全。当前 `arithmetic_api_operations` 是显式 API 计数，不应称每条底层 bigint 指令计数。

固定竞争 readout、prefix、suffix 的软件 RN64 是新的数值工作。`parameter_queries=0` 只表示没有在变量权重域查询候选分数，不能写成零宿主算术或零固定 readout 成本。理论已明确这一点。

本次不认可任何跨 profile 推广：FTZ/DAZ、舍入模式、FMA、不同序列、实际 H/body 或 NumPy/BLAS 的等价性都不能由本源码推定。后继 binder 仍须固定完整模型、H、原 STOP/Call/Put words、mask、允许动作集合及完整状态顺序；后继执行协议和实际结果另行准入。

## 静审成本口径

源码完整文本读取与 SHA 核对；新 import/fixture/reference/native/compiler/Actor/DP/训练执行均为 0。没有修改 root 的三份源码，也没有调用 Arithmetic 或求任何真实状态的逆像。
