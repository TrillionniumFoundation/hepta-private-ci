# hard codec 前瞻漂移：独立数学与源码同行审阅

## 1. 结论与冻结身份

**结论：在原文明确限定的输入、合法值域、机器舍入和同一候选图条件下，未发现必须修改的数学错误；准入范围为源级条件结论。** RN64 构造、target-free 式 (11) 的四角端点界、四模态 hard 分数及固定 μ 的动态 U 误差传播均可成立。它们不提供 W/α/actor 到完整 post-head 的统一范围证明，不准许跳过原 hard endpoint，也不是普通 paid J 的新误差定理。

本报告绑定作者冻结源 `ndu_theory/hard_codec_prospective_drift_v1`：

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 5753 | cd3563ab57ea90c7803aa3734d72d3b8251ab6a6e65d373bb5b5eef8cd3e4b47 |
| THEORY_ZH.md | 19880 | f668f1264b8c9bc36ec31adc996226eb5e1d78d22c9e257039660e967bdf8511 |
| source/codec_bounds.py | 9402 | 67b84b78d30467e6577fd6b2c67744e15e3d5bcb9384c093930c59a38789505a |
| 完整 SOURCE_ORIGINALS.zip | 151167 | ea3d5df12b10bf08ceb05b092d2121e35a5c79fcbce4e6b3c4075585308e684c |

完整读过 THEORY、唯一新增参考模块、实施证明、输入/实验/负例/独立读取计划，以及全部 13 份所选原 codec、head、endpoint 和 saved 来源 Python。父 217 manifest、505 文件 legacy lock 按完整 JSON 身份和所选成员关系核对；**没有把父树其余正文计为本次语义审阅**。读本全部原字在本报告 `readable/`；作者完整 ZIP 另存。

独立元数据核验为 27 payload、28 ZIP 成员、14 AST、81 项身份/命名空间/成员 CRC 与 EOF/父 pin 关系。此数量不是数学证明的替代物。本次没有导入或调用作者/项目/codec/模型/native/reader 函数，没有 H、云、Git 操作，没有修改冻结作者源。唯一执行的是本报告自有标准库文件/ZIP/AST 元数据核验器。

## 2. 真实算子与来源对应

以 `provenance/legacy58b6/.../vendor/` 的四个完整原文件为依据，`natural400_media.compose` 所做的操作与主稿表格相符：T/I/A/V 顺序，text 是固定 observed byte 长度上的 94 列 first argmax；I/A/V 分别为 3072/16000/12288 个完整 F64 坐标，全部先检查 finite 与 [-1,1]，再只替换原 missing mask。可见整数原样 carry。它调用 `memory.serialize_integers`，不是通用 `neural_media_codecs.emit` 的 EOS 可变长度文本路径。

| mode | 本次原实现的可变数 | 原整数管线 | 原 score 分母 |
|---|---:|---|---|
| T | input-derived missing byte offsets | ASCII 33…126 first argmax | max(1, output byte 长度, target byte 长度) |
| I | 768 | RN64(x+1)，RN64(127.5×前值)，整数 half-even | 3072×255² |
| A | 8000 | RN64(32767×x)，整数 half-even | 16000×65535² |
| V | 6144 | 同 I | 12288×255² |

`natural400_common.checked` 对完整形状、精确 `<f8` 和 finite 做门；未填入 payload 的 numeric visible head 坐标也不能出域。audio 生成值只有 [-32767,32767]，但合法 PCM target 包括 -32768，故 65535 不能换成 65534 或 32768。原 PNG/WAV/AVI 的整数封装没有另加有损量化；实际 payload 仍须完整 decode、visible conservation 和来源核验。

`source/ds_codec.py:27–51`、原 W `ow_codec.py:24–60` 都只在第一 missing text 位置加冻结 94 维 bias，其他 numeric 输出 alias 保留。这是下游固定 head 的定义，**不意味着改变 W/α 后只有这一位置会改变**。新参考判定必须覆盖真正 compose 使用的全部 post-head 坐标。

`ds_endpoint.py:29–43` 先 dynamic seal，再普通 endpoint；`ds_codec.DynamicTargetFence.release:134–159` 核同 endpoint/run/source/input/head、两 durable ACK 的严格序，再只调用一次原 release。`hq_live_targets.py:22–83` 明确保留旧 development target 已暴露、没有新增盲测资格。`dsr_codec.verify:119–157` 独立核同一次释放及两个 seal 的顺序，`inner_protocol:178–236` 核 serializer/decode/visible 的原实参、返回和完整整数。这些是来源关系，不能说旧 saved reader 重新计算过 Levenshtein 或 MSE。

`hq_saved_objective.py:70–75,129–153` 核五列来自 retained hard constants、`derivatives=(None,)*5`、原 raw CE/C0 与费用位置。它不把 hard codec 当可微目标。本文动态 U 的 γ、β、μ 不能覆盖该 ordinary paid J。

## 3. 文本格、字节距离和量化界

### 3.1 first argmax 与 byte score

主稿式 (3)，以及 `codec_bounds.argmax_box:109–124`，对 winner 前面的索引要求严格 `Lw>Ui`，后面的索引允许 `Lw>=Ui`，与 first tie 完全对应。充分性逐词直接成立；必要性需要笛卡尔盒各端能独立取得，主稿已经明确这一额外前提。盒条件失败不代表相关的真实模型一定换字。

严格 baseline gap Δ 下，所有词改变量严格小于 Δ/2 足够。并列时不存在普遍的正对称保证，但可有单侧稳定盒。参考核用 `max(range(94), key=...)` 得到最早最大项，93 个 comparison 全部保存；没有略掉一个竞争者。

同一 observed input 下，两次输出字节长度 n 相同，而 target 长度可以不同。Levenshtein 距离的三角不等式给距离差不超过两输出的距离；最多 r 个 replacement 给后者不超过 r。共同分母 L=max(1,n,nt) 因此给式 (4)。以 n 取代 L 只使 target-free 上界更松。原文本损坏按字符位置发生，替换的是一个 underscore 字节，故 target 的多字节字符不能被误当一个评分符号。主稿对此边界正确。

### 3.2 精确 RN64 参考构造

`rn64_bounded:61–80` 先取正数 n/d。令 e=n.bit_length−d.bit_length，经一次精确比较向下修正，得到 floor(log2(n/d))。正常格距是 2^(e−52)，下限取最小 subnormal 格距 2^-1074。将输入除以格距后作整数 ties-even，再乘回格距；负数使用对称舍入。

这一构造覆盖：普通 binade、跨 binade 的进位、最小 normal 过渡、subnormal、半个最小 subnormal 归零、负数和 exact zero。向下取定 binade 的格距不会遗漏右端点：最上面的整数进位恰落在可表示的下一 binade 边界，且 ties-even 保持正确。范围限于绝对值不超过 2^16，无溢出到 infinity 的情况；不是任意 logits 全域的 binary64 实现。

`word64_le:30–49` 完整读取八字节 finite F64，区分正常数/subnormal 的指数；拒绝 NaN/Infinity。数学值把 ±0 合并，这不影响 argmax 和最终整数，但不能用这个数学等价代替原词的字节同一性。外层仍须保存原 word。

`quantize_record:83–98` 保持实际操作顺序：audio 一次乘法 RN；I/V 分别加一 RN、乘 127.5 RN，再整数 round。不能改为 FMA 或单次实数仿射后 round。对有理区间端点，这给原 finite-word 函数的单调实数扩展，所以即使端点本身不是机器词，端点整数仍包住中间实际词。候选执行环境采用 RNE 的资格是独立前提，源级算式不能代替机器证据。

整数 half-even 格 I_k：k 偶数闭两端，k 奇数开两端；负整数也同样，`k%2` 的奇偶判断正确。`rounding_cell_contains:101–106` 对完整区间做相应包含测试，不把恰好落在偶数 tie 的 baseline 解释成正双侧半径。

### 3.3 机器余项常数

audio 精确乘积绝对值不超过 32767<2^15，最大 binade half-ULP 为 2^-39。I/V 中 x+1∈[0,2]，最坏半格为 2^-53，右端 2 本身精确可表示；RN 后乘积仍在 [0,255]，乘法 half-ULP 为 2^-46。传播加法误差后总界为

\[
127.5\,2^{-53}+2^{-46}=255\,2^{-54}+256\,2^{-54}=511\,2^{-54}.
\]

这包含 subnormal，因为其半格更小。不能把这个余项遗漏。主稿 x=0±2^-50 和 x=1/2±2^-50 的跳点说明与这些严格余项相容；证明否定的是不带 margin 的平滑替代，不声称 finite F64 集不存在任何离散 Lipschitz 常数。

## 4. target-free 式 (11) 的独立证明

令 a≤k≤b，候选整数 x∈[l,h]⊆[a,b]，合法 target t∈[a,b]，S=b−a>0。定义

\[
D(x,t)=(x-t)^2-(k-t)^2=(x-k)(x+k-2t).
\]

对固定 x，D 对 t 仿射，因此 |D| 对 t 凸，最大值在 t=a 或 t=b。现在固定 t=a，(x−a)² 随 x 单调递增；固定 t=b，(x−b)² 随 x 单调递减。各自减去固定的 (k−t)² 后仍单调，单调函数的绝对值在闭区间上最大于端点。所以

\[
\max_{x\in[l,h],t\in[a,b]}|D(x,t)|
=\max_{x\in\{l,h\},t\in\{a,b\}}|D(x,t)|.
\]

这不是把一般凸二次函数的最小值错当端点：关键是先将 target 固定到**共同合法域的端点**，此时平方项在整个候选域上单调。baseline k 不必落在 [l,h]，只须在共同合法域中。因此原式 (11) 可用于不包含 baseline 的候选区间。

`numeric_quality_bounds:143–185` 对完整数组、完整原 mask、所有 head 坐标域作门；missing baseline 先由原顺序 quantize 连接到保存整数，再对两个 candidate RN endpoint 计算四角。返回总和除原 N S²。每项不超过 S²，因两个平方误差都在 [0,S²]；总界不会超过 missing/N。该实现未读取 target。visible carry 是它的外部来源前提，`visible_samples_carried` 是按 mask 得到的计数，不能单凭此字段就称实际 payload conservation 已验证。

式 (10) 同样成立：若两整数距离 u，则最大平方差≤u(2S−u)；在 [0,S] 上该表达式单调，所以以 d_i≥u 代入安全。逐坐标绝对值求和可能保守，不声称各极值由一个模型实现。

可选 target-aware 函数 `interval_quality_from_authorized_target:188–205` 用 target 向候选整数区间的投影得到最小平方误差，端点得到最大误差，再反向变换成 quality 区间，方向正确。它不验证 target release；函数注释和输入合同已经把授权责任留在外层。

## 5. hard joint 与动态 NDU 传播

H(q)=Σq/8+min(q)/2。min 对 sup 范数非扩张，所以式 (13) 为 Σ ε/8+max ε/2，再以 1 截顶。最差模态可换位，不要求对 min 求导。原 masks 给 εI≤1/4、εA≤1/2、εV≤1/2；文本 missing 字符数≤observed 字符数的一半≤observed 字节数的一半，故 εT≤1/2。于是 Σ ε=7/4，得到 7/32+1/4=15/32。所有这些是两输出之差的界，不是质量正下界。

对所引用动态风险

\[
G_{h,\beta}(p,v)=m-h\beta\left(\sqrt{1+\operatorname{Var}_p(v)/h}-1\right),\quad m=p\cdot v,
\]

固定 p 后，其 value 导数为 q_j=p_j[1−β(v_j−m)/S]，S=√(1+Var/h)≥1，且 Σq=1。共同现金盒 K=[−1/16,1] 直径17/16，因此 flow 的 β=1/2 给 q_j/p_j≥15/32≥0；initial 的 β0=1/4 给 q_j/p_j∈[47/64,81/64]。这些是对盒内全线段的界，不是全域保序声明。

对**同一个候选**的生成图、概率、策略、费用和 reset 指向，分别放入真实 hard table 与冻结 baseline hard table；若两张表及插值的完整 continuation 都在 K 中，积分上述非负 q 且 Σq=1 得到 sup 非扩张。于是 Stop 的误差为 εH，reset 原样传 child error，flow 以 γ=4/5 乘最大 child error。费用在两次同候选评估中逐项相消，不能在递推外重复减现金。主稿固定 root 必 flow 的策略，统一再乘4/5，得3/8。

initial 固定 μ=(1/2,1/2)，故两导数系数分别在 [47/128,81/128] 且和1。沿比较线段积分后的系数仍在同一盒；将大误差配最大系数，就得

\[
E_U\le(81/128)\max(E_0,E_1)+(47/128)\min(E_0,E_1).
\]

`fixed_initial_error:223–227` 实现这一已传播 row error 的组合，并不自己证明现金盒、策略递推或 candidate law 同一性。若概率随 W 变化，允许本次 candidate p 与 baseline p 不同，但比较的两张 hard table 必须共用 **candidate p**；候选 law 的作用留在 surrogate 中。换成 baseline p 会遗漏 law 项，不在本结论内。

普通 paid J 的原 raw CE/C0、η=4、固定状态依赖 ψ 与费用位置没有被此定理替换。旧 hard endpoint 严格门与独立读取仍必要；全量化格稳定、ε=0，也不自动授权省掉原实际调用。

## 6. 一项明确的实现域说明：中间有理数帽

发现 **HC-Q01，范围说明，不是错误 bound 或当前有限案例的 must-fix**。参考实现所有 `rational()` 调用均要求分子/分母不超过8192bit，`rn64_bounded:79` 在除格距后还调用 `round_even_integer→rational`。所以“输入分子/分母各≤8192bit”本身不保证函数完成。

精确纸面例：x=(2^8192−1)/(2^8192−3)。两个奇数互素，各8192bit，且1<x<2，最初的类型、位数和数值域均通过。e=0、step=2^-52；缩放后的分子为 (2^8192−1)2^52，因分母奇数不会约掉2，位长8244，于是中间 `rational()` 安全拒绝。此推导未调用参考函数。

这不造成错误数值准入；它意味着完成域还包含中间整数位数限制。建议未来通用接口文档明确该条件，或为另版选择足够输入余量并证明所有中间界。不能泛称“全部8192bit输入都已支持”。当前 finite-arithmetic 草稿的 F64 词、1075 次幂附近 RN 边界和小 dyadic points 不触及这一反例；本报告没有代其执行或冻结批准。

另两个外层条件也需保留：`argmax_box` 不核区间由哪份参数球得到；target-free numeric 返回的 visible 计数不核真实 packet/payload。这些均已在原文/注释标作调用者义务，不是本次应删掉的门。

## 7. 原未来 assay 与正在编写的小实验不同

本冻结包的 §9 是未来两份真实 packet 的 26-bundle assay 计划：104 payload、338生成调用、234评分调用，总572；26×31360=815360个 numeric 项，text DP 上界26×63²=103194。必须另写自己的26-bundle target release，不能把新 seal 送给旧18/72门，也不能用旧seal借资格。完整输入和真实字节尚无本次准入，16负例是计划，非已运行测试。

作者正在另外编写 `hard_codec_finite_arithmetic_v1`。预读其 fixture/producer 和独立算术 reader 时，所见定义为两份**合成**输入、26点、完整 base head＋精确 patch、24 numeric machine points、10辅助RN点、byte-DP/MSE独立重算和16保存记录负例。它不执行原媒体 encoder/serializer/codec，不取得真实 target release，也不证明真实 W/α 的统一球。该小包的最终 MF、输入身份、独立 reader、180秒/3MiB关闭和正式 owned-runtime 来源须另成报告；此报告不把未冻结草稿列入已准入 source。

## 8. 后续可启动边界及剩余义务

源级可接受的下一步是：固定有限输入和资源的纯算术资格，完整保留机器中间词及独立 midpoint/cell/整数评分读取。实际派发须由 root 单独审完整新源、normal、所有输入与生命周期。

真实模型/图上的前瞻门仍需：完整 post-head 每坐标区间的统一证明；含全部前向路径和机器误差的 W/α/actor 映射；同 observed mask、合法 target law、费用、π/reset 与完整 reachable Stop；共同现金盒及初始 μ 身份；本次真实封包/目标读取/严格 hard endpoint 和独立 reader。单点 JVP、零梯度、两条有限 step 或历史正收益都不能替代这些条件。

原实际、root flags、旧 HOLD/FAIL 和 frozen source 保持不动。当前结论不包含新的模型、训练、云运行或科学 PASS。
