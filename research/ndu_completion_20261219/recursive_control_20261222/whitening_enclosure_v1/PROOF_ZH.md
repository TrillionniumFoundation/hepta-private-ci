# Standalone binary64 whitening 的整体误差与严格 Q24 包围

状态：固定源码审阅、数学方案与一次参考核验合同；不改旧 Rust 影子 API、quantizer、域或 owner。执行状态只由另存的 RESULT/EXECUTION 给出。

## 1. 已读原实现与确定缺口

本次唯一原源码是 codex-rs/hepta-ndu/src/z_conversion.rs，blob 23e9ef7089e59b5e7fdeafd1a8a8d26751deebc6，12,441 B，SHA256 634634d71ec56da240fb89449705d6334cb3b78fa62a694969f6cc6872a450b1。

原 admit_z_conversion_profile 接受 driver 维数 1..32、utility 维数 1..8；0<maximum_absolute_z≤2^29；lower 的元素 finite、绝对值≤10^12、上三角为零、对角严格为正。它没有给最小对角或条件数约束。

WhitenedIncrement 的转换逐行求 zL=s。solve_row_against_lower 使用反向 binary64 三角求解：

\[
\hat z_j=\operatorname{fl}\left((s_j-\operatorname{fl}\sum_{i>j}\hat z_iL_{ij})/L_{jj}\right).
\]

随后 convert_z_to_original_q24 对这个近似 \(\hat z\) 做原 Q24 ties-even。receipt.validate 核查的是保存的 original_z 与 raw/Q 的误差，以及身份、尺寸和 bound；没有核查 \(\hat z\) 到真实固定-bit 方程解 z 的误差。crate-private 字段防止外部 struct literal 伪造，但不补足数值求解误差。

所以现有 maximum_absolute_quantization_error 的名字只能解释成近似输出到 Q24 的量化误差，不能解释为完整 whitening 到 canonical true coordinate 的误差。本稿保留这个旧语义，不无声升级其保证。固定参考只复现数值域；没有执行 Rust 的 Digest32/authority gate，也不制造已验证生产 receipt。

## 2. 原域内的精确反例

令 Q=2^24，

\[
a=2^{-40},\quad
r=\operatorname{RN}_{64}(1/3)=\frac{2^{54}-1}{3\,2^{54}}
=\frac{6004799503160661}{18014398509481984},
\quad L=\begin{pmatrix}a&0\\1&3\end{pmatrix},\quad s=(r,1).
\]

在 1/3 所在 binade，binary64 间隔为 2^-54；向下候选的误差是这个间隔的 1/3，向上误差为 2/3，所以 r 确为最近值。

原反向求解先给 \(\hat z_1=r\)，再算 \(\hat z_0=(r-r)/a=0\)。准确解是

\[
z_1=1/3,\qquad z_0=(r-1/3)/a=-1/(3\,2^{14}).
\]

所有输入、lower、准确和计算输出均满足原 maxZ=100 的域。准确第一坐标的 Q24 为

\[
\operatorname{RNE}(Qz_0)=\operatorname{RNE}(-1024/3)=-341,
\]

而原影子返回 0。其真实坐标误差 \(1/49152\) 是半 Q24 tick 的 \(2048/3\) 倍；准确 RNE 后的误差仍只是 \(1/(3Q)\)。

用同一精度计算 residual 也不足：真实 \(1-3r=2^{-54}\)，但 binary64 的 \(3r=1-2^{-54}\) 恰在 1 和前一个 float 的中点，ties-even 取 1，因此浮点 residual 可能为 0。后验 residual 必须 exact 或向外包围，不能用同一舍入路径的零来证明准确。

这与原坐标/whitened 坐标重复逆变换是不同问题。本稿不变更任何主仓调用方的坐标语义。

## 3. 一般有限维的完整求解误差

对每个 utility row，令输入 s、L 和保存的 \(\hat z\) 是它们 binary64 bit pattern 对应的准确实数。定义准确 residual

\[
r_j=s_j-\sum_{i\ge j}\hat z_iL_{ij}.
\]

准确误差 \(e=z-\hat z\) 满足 \(eL=r\)。设对角 \(L_{jj}>0\)，从后往前定义

\[
b_j=\frac{|r_j|+\sum_{i>j}|L_{ij}|b_i}{L_{jj}}.
\]

三角归纳立即给 \(|e_j|≤b_j\)。因而对旧 quantizer 的 raw \(q_j\)，

\[
|z_j-q_j/Q|\le b_j+|\hat z_j-q_j/Q|. \tag{1}
\]

这才包含求解与量化两部分。全矩阵最大绝对误差可取所有 row、coordinate 的右端最大值。不要把原 half-tick 量化界直接当式 (1)。

计算 r 的每个输入都是有限二进制有理数，可以准确解码到 BigInt 有理数；也可逐操作向外算 interval residual。只要 residual 可靠，式 (1) 对任意实际观察到的有限 \(\hat z\) 成立，不要求重现某一种累加顺序。参考 shadow 采用明确的从左到右 f64 顺序；二维反例只有一个 tail 项，不依赖任何多项求和优化。这里不声称已执行 Rust 的一般 32 维实现。

若 source 或 L 本身是未知真实数的近似，本文的 fixed-bit 保证还不涵盖那一层模型/测量误差。必须另声明 input intervals，并保证所有允许 lower 的对角有正下界；不得把输入不确定性省略。

## 4. 直接外向三角包围

为避免用一个过宽的绝对 b 影响 quantization 判定，可以直接求 closed interval \(I_j\ni z_j\)。输入 source 和 L 使用准确 binary64 dyadic 值，对角严格正。已得所有 \(I_i,i>j\) 后，

\[
I_j=\frac{s_j-\sum_{i>j}L_{ij}I_i}{L_{jj}},
\]

所有乘、加、减、除都使用向外端点。

一个不依赖硬件舍入模式的可实现方案是固定 dyadic grid 2^-p：每个 exact rational 操作后，下端 floor 到 grid、上端 ceil 到 grid。负数 floor 必须处理截零的差别。乘一个已知符号 coefficient 时，先取两个端点乘积的 min/max。除数严格正，保留端点顺序。由 interval induction，每个返回包含准确 z。

本次固定 p=64、128；p 只按预定次序使用，不据结果临时增加。更大的维数、极小对角或消去可能让区间宽、端点越域或耗尽资源；这时结果应未决或耗尽，不能缩 interval、clip 系数或放松 maxZ。

另一实现可用正确的 IEEE next_down/next_up 包围每个 binary64 运算，但必须同时证明 underflow、subnormal、overflow 和 zero 的行为。本文实际参考不用这个未经执行的替代实现，而使用 exact rational 加 dyadic 外向舍入。

## 5. 严格 Q24 ties-even 判定

对任何准确 rational x，先准确计算 Qx，再以最近、恰好半单位取偶舍入。对整数 k，RNE 的闭单元取决于 parity：

- k 为偶数时，两个中点 k±1/2 都归 k。
- k 为奇数时，这两个中点都不归 k。
- 不能将闭边界一律改成开边界，也不能加入 EPSILON 把另一侧纳入。

RNE 是单调函数。因此对 closed interval [l,u]，如果准确 RNE(Ql)=RNE(Qu)=k，整个 interval 的 Q24 结果唯一为 k。若端点结果不同，只凭该包围不能采用任何一个结果。

接受还需要整个 interval 包含于原 \([-maxZ,maxZ]\)，并保留原 raw 范围。不能先与希望成立的 maxZ 域相交来掩盖真解越域。如果 interval 完全在域外，可以拒绝；部分越域是 domain_unresolved。进一步证明可以改善判定，但不允许把未决当已满足域。

固定半单位例采用

\[
L=\begin{pmatrix}1&0\\3&3\end{pmatrix},\quad
s=(1+h,1),\quad h\in\{1,3,-1,-3\}/(2Q).
\]

准确解为 (h,1/3)。任何本次预定 dyadic 层都因 1/3 的包围传播而在 h 的两侧留出非零宽度；因此 endpoint RNE 不同，必须保持未决。允许的 exact fallback 逐项准确有理三角求解，得到准确 h，才分别返回 0、2、0、-2。禁止把“无限接近半单位”偷换为“恰好半单位”。

未授权 exact fallback 的同一输入，在两层后明确返回 ambiguous_quantization，而不是错误取偶或无限追加精度。

## 6. 有界 exact fallback 与状态

固定输入是有理数，有限三角解也是有理数。可以预先允许一次 exact fallback，并沿同一后向递推准确计算；不存在改变模型或近似目标的问题。但是分子/分母增长仍需硬帽。超过帽时保存已完成的坐标和已返回的 interval，不把它叫 SingularTransform。

建议 stronger profile 的结果分为：

- certified：原域完全成立，且 Q24 单元唯一；或 exact point 已准确取偶。
- ambiguous_quantization：有效区间仍跨 RNE 边界，未得到 exact 证明。
- domain_unresolved：真解所在区间部分越过原 maxZ，尚不能确认是否越域。
- outside_original_domain：准确解或整个包围已证明违反原 maxZ。
- invalid_input：原 finite/dimension/lower/positive diagonal 等准入失败。
- budget_exhausted：预定算术/位宽/步骤帽用尽，保留 prefix。
- internal_failure：实现断言异常，不能冒称数学不可行。

旧影子 API 可以继续返回现有 receipt；stronger profile 必须有独立版本和语义，绑定原输入 words、profile、后端、precisions、资源帽、完整包围与选择依据。不能把上述结果冒装为旧 receipt 已经携带的证明，也不授予新的 authority。

未决不执行新下游动作；已发生的 shadow、residual、interval 和 exact 计算成本仍应如实记账，不能因未决免费或退款。

## 7. 固定一次参考验证

本次固定 9 个小输入：原二维消去例、四个带非 dyadic 中间解的有符号 half ties、同一 half 在不允许 exact 时的未决、准确输出 200 违反 maxZ=100、OriginalIncrement 的有符号 ties、零对角的原准入拒绝。

每个允许输入的准确 expected rational 解预先写入 FIXED_CASES。独立 checker 通过 \(zL=s\) 与原 IEEE words 核实这些解析解，不调用求解函数来生成自己的期望。它还独立采用绝对值 parity 算法核 RNE，和核每个 interval 包含 truth、nested refinement、residual 与 b、原域、已采用 raw 及实际计数。

全局复用已接受的有理核：500,000 rational results、20,000,000 GCD steps、8,192 reduced bits、16,386 intermediate bits。新外壳固定 cases≤9、decode≤4096、component steps≤4096、grid rounding≤262144。每个 general profile 仍限 driver32/utility8；这些资源帽允许返回耗尽，不保证整个输入域都能被有限精度确定。

预定实际路径：8 个 shadow row、13 个 shadow component；7 个 exact residual row；13 个 interval level；33 个总坐标递推（含 4 个 exact fallback row）、148 个 grid roundings；另有 1 个原准入拒绝。所有固定源和输入先封存，再一次入口。若第一入口不符，保存原失败和全部前缀，不修改帽或期望覆盖失败。

没有 H、Rust、Reader、模型、owner、新参数或旧 fixture 调用；这个参考证据是严格数值方案的实现与反例，不是新的生产部署或训练结果。
