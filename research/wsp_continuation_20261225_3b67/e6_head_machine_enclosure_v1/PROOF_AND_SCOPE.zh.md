# E6 原 147 坐标头部编辑的机器算术包络

状态：证明、标准库检查器及独立合成样例设计；仅做源码读取和 AST 检查。没有运行这些样例、RN 参考函数、实际 Actor、TRAIN、TEST、拟合、PMF、Core 或 native；没有生成或写入模型参数。本文件补充既有 `e6_zero_preserving_design_v1/PROOF_AND_DESIGN.zh.md` 第 2–3 节，不修改其冻结原件。

## 1. 原始计算图与本切片的范围

固定 `joint_deploy.py`（4,445 B，SHA256 `c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26`）的完整函数是：

```python
def predict(self, public, state):
    mass, bank, pub = self.represent(public, state)
    n = self.network
    out = n["w2"] @ np.tanh(n["w1"] @ np.r_[pub, mass, bank]+n["b1"])+n["b2"]
    p = float(self.sigmoid(out[3]))
    return dict(q=[0., *out[:3].tolist(), 1-2*p, 2*p-1], belief=p, mass=mass.tolist(), bank=bank.tolist(), logit=float(out[3]))
```

原加载器约束 W2 为 4×48、b2 为 4；本编辑域只涉及 W2 前三行和 b2 前三项，共 147 个原坐标。第四行、belief decoder、全部上游表示及输入不在编辑域内。`candidate/graph.py`（SHA256 `1c47ce09de5d42defbccdd59cf64e0d84d78b952bfaddef539a07ffb0134d12d`）用 `np.argmax(np.where(mask, prediction["q"], -np.inf))` 选择合法行动。以下对全部有限 score 使用最低索引平分规则；这一 API 规则也见官方文档[N5]。

本证明条件是同一状态的 hidden48 **保存词完全相同**，不是仅重用了同名 public/state。检查器接收两份 hidden、完整 old/new W2/b2、原六个实际 score 记录，以及候选三个受保护 terminal score 记录；先逐字检查 hidden、第四行及 terminal 记录。它不计算 tanh、sigmoid、mass 或 bank，不认证调用方提供的记录是否来自真实运行。记录来源的可信执行证据是另一个接口条件。

NumPy 官方文档说明 `matmul` 在可用时使用优化 BLAS；这不是某个固定求和树、FMA 开关或中间精度的承诺。[N1] Netlib 的参考 DGEMV 源码展示了按转置/布局分支的不同更新结构，不能据此认定现场 NumPy 使用该源码。[N2] 因此，本版接受的唯一 profile 是下面**明确规定的数学程序**；实际 NumPy/BLAS profile 注册表为空，实际范围请求一律 `NOT_EVALUATED`，不能靠调用方的 `verified=true` 获得资格。

## 2. 保存参数、计划增量与原实际词必须分别保留

用 F 将一个有限 binary64 保存词解释为精确有理数，保留原词以单独处理 signed zero。对一行 Q，令

\[
F_0=\sum_{j=0}^{47}F(w^0_j)F(h_j)+F(b^0),\qquad
F_1=\sum_{j=0}^{47}F(w^1_j)F(h_j)+F(b^1).
\]

原实际输出词为 s0，新实际输出词为 s1；下式中的两个 score 也先提升为精确有理数，**不做浮点减法**：

\[
e_0=F(s_0)-F_0,\quad e_1=F(s_1)-F_1,\quad
D=F_1-F_0=\sum_j\Delta_jF(h_j)+\Delta_b,
\quad \Delta_j=F(w^1_j)-F(w^0_j).
\]

于是严格恒等式为

\[
F(s_1)-F(s_0)=D+e_1-e_0,\qquad \nu=e_1-e_0.\tag{1}
\]

e0 可从原输出词和原保存参数精确计算；无需把原输出重新定义成某个理想点积，也无需先声称原 BLAS 是顺序 RN。如果新程序已有有向误差界 \(e_1\in[l,u]\)，则

\[
\nu\in[l-e_0,u-e_0],\qquad
F(s_1)-F(s_0)\in D+[l-e_0,u-e_0].\tag{2}
\]

用对称新误差 E1 时，应保留 \([-E_1-e_0,E_1-e_0]\)，而不是无必要地放宽成 \(\pm(E_1+|e_0|)\)。原实际词并未被丢掉；把式(2)再加 s0 得到 \(F_1+[-E_1,E_1]\) 只是代数消去，并非假设 e0=0。

若拟合器给出计划增量 d，而写回是保存后的 w1，定义

\[
z_j=\Delta_j-F(d_j),\quad Z=\sum_jz_jF(h_j)+z_b.
\]

则相对计划响应的误差为 \(Z+e_1-e_0\)。检查器直接报告实际 D、计划响应和 Z；它没有假设 writer 必然执行某种加法，也不替 writer 补造 RN 身份。若另有明确 writer 合同 `w1=RN64(w0+d)`，才可再用第4节的单操作界约束每个 z，但最终半径仍应检查**实际保存差**。147 域没有在本切片继承旧159半径。

两个边界例子：`1 + 2^-53` 的 nearest-even 保存结果仍为1，计划 d 非零但实际 Δ=0；`-0` 与 `+0` 的精确数值差为0，但保存词不同。前者会影响可实现 margin，后者说明数值范数为0不能替代完整字节身份。

## 3. 唯一接受的 sequential RN64 程序

每个操作都把精确实结果直接舍入到 binary64，模式 round-to-nearest, ties-to-even；不使用 FMA、不保留扩展精度、不双重舍入、不启用 FTZ/DAZ。输入和输出均允许渐进 subnormal。每一行的程序固定为

\[
a_{-1}=+0;\qquad
p_j=\operatorname{RN}_{64}(w_jh_j),\quad
a_j=\operatorname{RN}_{64}(a_{j-1}+p_j)\quad(j=0,\ldots,47);
\quad s=\operatorname{RN}_{64}(a_{47}+b).
\tag{3}
\]

每行48次乘法、49次加法；三行条件程序共291次 RN。**检查器并不执行这291次参考 RN**，而是传播有理误差界。另提供 `sequential_reference` 供未来独立合成资格使用；其调用必须另行计数，不能算成实际模型或原生 kernel。

profile 字段及类型必须与源中的固定合同完全相同。`fma=False` 不能被整数0替代；多余字段、FMA、flush-to-zero、pairwise reduction、extended precision 等均不属于此合同。实际环境字符串、库版本、CPU 型号、编译器选项或一次样本吻合，都不能自动把(3)提升为实际 NumPy 的等价证明。

### 3.1 binary64 保存词

位布局为 sign 一位、指数 E 十一位、fraction f 五十二位。有限词的解释为

\[
F(s,E,f)=(-1)^s\begin{cases}f\,2^{-1074},&E=0,\\
(2^{52}+f)2^{E-1075},&1\le E\le2046.\end{cases}
\]

E=2047 的 NaN/Inf 拒绝。IEEE 格式、nearest-even 与渐进 subnormal 的背景见官方数值指南[N3]；下面的阈值、递推和证书是本文件的推导。

最小正 subnormal 为 \(\eta=2^{-1074}\)，最大有限值
\(M=(2^{53}-1)2^{971}\)。最大有限值与下一个 binade 值 \(2^{1024}\) 的中点是

\[
T_\infty=2^{1024}-2^{970}.
\]

若一次精确操作输入满足 \(|x|<T_\infty\)，nearest-even 输出有限；\(|x|\ge T_\infty\) 时拒绝。中点等号选择下一 binade 的偶数 significand，溢出成无穷，因此有限门必须严格。这里没有把“精确结果超过 M”一概当作溢出：M 到该中点之间仍可舍入回 M。

### 3.2 signed zero、subnormal 和确切参考

非零精确值舍入为零时保留其符号；\(\eta/2\) 以及 \(-\eta/2\) 分别到 +0 与 -0。nearest-even 下，-0+-0 为-0；异号零相加和有限非零精确抵消为+0；乘法零符号为输入符号异或。分数值用于比较时 +0=-0，但原字门不可合并二者。

`round_fraction` 先用整数 bit length 找精确二进制阶，再令量化步长为 \(2^{\max(e-52,-1074)}\)，按商余数实施 ties-to-even，最后编码正规或次正规词。计算不经过 Python float。其输入分子/分母 bit length 有显式上限；NaN、Inf、bool 冒充整数词、非规范 extent 均拒绝。参考实现不是 IEEE 异常 flags 仿真器：不输出 underflow/inexact flags，也不声明这些 flags 与现场机器一致。

## 4. 同时覆盖正规和次正规数的有限误差递推

令 \(u=2^{-53}\)、\(m=2^{-1075}\)。一次最近偶数舍入在输出有限时满足

\[
|\operatorname{RN}_{64}(x)-x|\le u|x|+m.\tag{4}
\]

证明：正规区间用相邻格距的一半和53位有效精度；次正规区间格距固定为 \(2^{-1074}\)，绝对误差至多 m。负数由对称性得到。混合形式保留 m，故不需要错误地假设次正规也有统一相对误差。x=0 的真实误差是0，而式(4)仍给 m；这是保守界的一部分。

对(3)，令精确乘积 \(t_j=w_jh_j\)、精确前缀 \(P_j=\sum_{i=0}^jt_i\)。起点 \(E_{-1}=0\)。若所有有限门通过，定义

\[
E^p_j=u|t_j|+m,\qquad
E_j=(1+u)(E_{j-1}+E^p_j)+u|P_j|+m.\tag{5}
\]

归纳假设 \(|a_{j-1}-P_{j-1}|\le E_{j-1}\)，乘积舍入给 \(|p_j-t_j|\le E^p_j\)。因此本次加法的精确输入与 Pj 的差至多 \(E_{j-1}+E^p_j\)。对该输入使用(4)，三角不等式正好得到(5)，没有遗漏也没有重复计算输入误差。

最后 \(F_1=P_{47}+b\)，一次 bias 加法给

\[
E_\mathrm{out}=(1+u)E_{47}+u|F_1|+m,
\qquad |e_1|\le E_\mathrm{out}.\tag{6}
\]

每一步在使用(4)前必须证明输出有限：

\[
|t_j|<T_\infty;\qquad
|P_j|+E_{j-1}+E^p_j<T_\infty;\qquad
|F_1|+E_{47}<T_\infty.\tag{7}
\]

这三个门分别用于乘法、每次累加、末 bias。它们是充分条件，不是溢出充要条件。若(7)失败，检查器返回 `FINITE_BOUND_UNPROVED`，并固定 `actual_overflow_proved=false`，不能把界太宽误报成真实 overflow。例如仅有一个最大有限乘积 M、其余全零的指定程序实际仍有限；统一的 Ep 上界却可能使第一步加法门过宽而未通过。

所有乘积、前缀、误差、参数差、平方范数和最终区间都用 Fraction；输出有理数用十进制字符串的分子/分母编码，不依赖 JSON 接收器的大整数浮点精度。输入固定 finite F64 和48维，递推中每步只再引入已声明的二进制分母。公共 Fraction 入口同时设8,192 bit上限；这个防误用边界不是实际权重大小或优化半径的放宽。

### 4.1 不同归约次序不能共用这个身份

设前三个乘积为 \((2^{53},1,-2^{53})\)，其余为0。严格左折叠得到0；把后两项换序则得到1。两个程序的数学实数和相同，机器输出不同。这是预声明的代数反例设计，尚未执行。

FMA 把一次乘法和加法合并成一次舍入，也改变本证明的操作节点。扩展中间精度再存回 binary64 可能发生双重舍入；Oracle 的官方补充讨论给出这一问题的具体反例。[N4] 因而不得仅凭“最后 dtype 是 float64”就套用(3)的逐字结果。本文没有证明任意 BLAS 都满足某个统一误差常数，也没有把一次符合预期的样本视作对所有编辑参数的 refinement。

## 5. 实际分数差与最低索引 argmax

设每个合法行动的新分数已被包含在 \([L_a,U_a]\)。对于三个 Q，用(2)、(6)得到；对于0/4/5，只有在提供的候选 terminal 记录确实与基线逐字相同且来源条件成立时才取退化区间 \([s^0_a,s^0_a]\)。本检查器只核输入记录的同字，不认证其 producer。

欲保证目标 a 为最低索引 argmax，对每个合法 b≠a，充分条件是

\[
L_a-U_b\begin{cases}>0,&b<a,\\\ge0,&b>a.\end{cases}\tag{8}
\]

若存在 b<a 使 \(U_a-L_b\le0\)，或存在 b>a 使 \(U_a-L_b<0\)，则该目标对区间内所有分数都不可能胜出。除此之外，一般只能标为 `UNRESOLVED`。这些是对给定包络的逻辑结论；区间间相关性未使用，不能把保守门的未通过当作实际错误行动或模型质量拒绝。

用原证明的形式，令 \(g_{ab}=s^0_a-s^0_b\)，Q 行理想响应为 Da，terminal 的 D 为0；令 \(\nu_a\in[l_a,u_a]\)。式(8)等价于

\[
g_{ab}+D_a-D_b+l_a-u_b
\begin{cases}>0,&b<a,\\\ge0,&b>a.\end{cases}\tag{9}
\]

对 Q 的有向区间是 \([-E_a-e_{0,a},E_a-e_{0,a}]\)，terminal 的区间为[0,0]。因此不是把原 baseline 当作无舍入的 affine 输出。score 差也用精确 F64 词之差；如果未来实现先做浮点 `score_a-score_b`，必须另计该一步舍入，不能改用该浮点差再声称(9)完全相同。

### 5.1 与直接求参数的连接

当前候选检查器的 E 依赖实际新参数，不是预先固定的线性约束。若未来独立规划先声明每个坐标 \(|w_j|\le W_j\)、\(|b|\le B\)，则可用
\(S_j=\sum_{i\le j}W_i|h_i|\) 代替 \(|P_j|\)，用 \(uW_j|h_j|+m\) 代替 Ep，并以 \(S_{47}+B\) 代替 \(|F_1|\)，得到与待选参数无关的统一 E。

全部相应有限门通过后，(9)就是带固定机器 reserve 的严格/弱 affine 条件，可以交给原 E6 的反链动作计划与共享147坐标约束。若另有球半径 R，\(W_j=|w^0_j|+R\) 是一个可用但很松的坐标界；这只是条件构造，没有选择新 R、求解候选或使用旧159半径。保护全部非目标正概率后继、mean/tail/calls 及世界来源仍由原全局证明负责。

## 6. 零编辑与实际环境资格是两道独立门

如果 old/new 参数词、hidden、所有保护输入完全相同，且执行的是同一个确定操作图，则每一步输入词和输出词都相同，得到完整输出同字。这个归纳对零编辑很强，不需要正 margin。它要求复制原字或 no-op，不能把 `old+0` 当作同字复制；也要求真实执行图、环境及上游记录满足合同。

本版基线 s0 允许来自尚未被证明等价于(3)的实际 NumPy。e0 精确锚定并不会补足这种等价性。因此即使 `head_words_identical=true`，检查器仍保留 `zero_edit_actual_forward_identity=null`，不能仅靠一个条件包络认定现场零编辑已经通过完整 forward 门。式(5)的 m 项还可能使零边界保护的包络过宽；这不否定上述同操作图的精确零编辑定理。

要把本条件证书用于实际 E6，至少需单独固定并核验：记录来源、数据 dtype/布局/shape、hidden 捕获位置、实际 NumPy/BLAS binary、调用分派及指令/归约结构、FMA/中间精度、舍入模式、FTZ/DAZ、线程/CPU 和输入域；并给出该实现到目标 profile 的有效证明或另一个足以覆盖它的已证明包络。列出这些元数据本身不是证明。另一条较窄路线是直接核验固定 old/new 实际输出词和行动，这只覆盖那次输入/编辑，不能外推全部候选。

当前 source 中没有实际 profile 激活接口、动态导入 provider、路径读取或新 backend fallback。未知 profile、不同 source、改变的 hidden/受保护词、缺记录和有限界未证都不能得到实际质量或采纳许可。任何结果的 `decision` 都是 null，`adoption_authorized`、`quality_evaluated`、`actual_e6_action_certified` 和 `actual_numeric_profile_qualified` 都是 false。

## 7. 准备的独立资格及成本边界

`test_enclosure.py` 与 `FIXTURE_DESIGN.json` 冻结12类小型合成边界；预期由位模式、幂次与手推等式给定，不从本检查器回填 expected。它们覆盖 baseline 有向偏差、计划增量被吸收、signed zero、subnormal、中点、溢出、两种顺序的反例、严格/弱平分、未核实 profile、词身份/extent/type 以及保守有限门未证。

此阶段只做 AST parse、文件大小及 SHA256 记录，资格执行次数仍为0。未来若获单独批准，合成 reference、包络调用与异常拒绝次数须分别实计；三行291次是**被证明的条件程序操作数**，不是本次原生调用计数。没有任何 checkpoint、TRAIN/TEST、NDU图、PMF、拟合器或现场 provider 输入进入样例。

## 原始资料

- [N1] NumPy 2.2 官方 `numpy.matmul` 文档：<https://numpy.org/doc/2.2/reference/generated/numpy.matmul.html>。引用仅说明 API 使用 BLAS 的可能性，不声明当前环境版本。
- [N2] Netlib LAPACK/BLAS 参考 `dgemv.f`：<https://netlib.org/lapack/explore-html/dc/da8/dgemv_8f_source.html>。引用仅作具体参考程序，不把它归为现场实现。
- [N3] Oracle Numerical Computation Guide，IEEE Arithmetic：<https://docs.oracle.com/cd/E19059-01/stud.10/819-0499/ncg_math.html>。
- [N4] Oracle 收录的 Goldberg 原论文及 extended precision 补充：<https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html>。
- [N5] NumPy 2.2 官方 `numpy.argmax` 文档：<https://numpy.org/doc/2.2/reference/generated/numpy.argmax.html>。版本化文档仅用于 API 语义，不是本次运行环境身份。

这些文档是背景来源；本稿的有向 baseline 恒等式、有限递推、严格/弱门及权限限制是本切片明确给出的条件推导，不是论文实验结果。

