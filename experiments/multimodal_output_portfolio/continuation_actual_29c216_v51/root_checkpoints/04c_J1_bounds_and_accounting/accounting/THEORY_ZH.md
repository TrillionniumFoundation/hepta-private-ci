# 旧 J 两端点：仅用已存字的有限代数分解

## 适用对象与结论边界

本工具只面向旧 producer `20e1432b7cacb63d38556d765a499e060029b5055ff590e0df0f79a86cf69775` 的真实单次 `1/16` 提案：`00_current`、`00_trial`。完整原始 ZIP 为 207,359,477 字节、29,130 个成员，SHA256 为 `ca4dff83194ef86f1247e936c79e22904cb5d17b2c9de0e0180402fc1d647b87`。它只复用 R2 reader 的实际完整校验；源中的预期 job、MF 和 INPUT pin 本身不构成成功证据。只有实际 normal 成功终态、完整流、原 receipt、reader ZIP 全成员以及 R2 `RESULT` 全部接纳后，才读取该旧 ZIP 内的两个作用域。

本工具不生成新端点，不求解 C0，不计算 exp、log、tanh、sqrt，不重跑 codec、target、Torch、模型、梯度、QP 或任何 native 数值命令。它进行的运算限于原始浮点字的精确有理数解释、有限加减乘除、整数次幂、原有 hard Fraction 的代数关系以及字节描述符比较。R2 完整 typed/causal 关系不会在本工具中再跑一遍；工具重新校验两个 ZIP 的完整字节、SHA、CRC、EOF，随后用冻结 R2 的惰性类型解码器读取选中的原图，保留每条原始 label、phase、sequence、entry pin 与 scope INDEX pin。

源状态必须与实际状态分开：本文件的公式证明不代表该 extractor 已运行，更不代表原 J 或新 trust 实验改善。

## 一、F64 的语义

对有限保存字 `x`，记 `q(x)` 为该 IEEE binary64 字表示的精确有理数。零的符号由原 `f64_le` 字保留；有理差值中正零和负零都映射为 0。两种表示用途不同：字相同性检查使用原 8 字节；数值差额使用有理数。原 hard quality 和 normative fee 使用已存 `Fraction`，不以其浮点近似替换。

因此，以下等式是保存字所表示数之间的精确等式。它们不声称浮点程序的每个中间操作等于无舍入实数计算。输出同时保留原字和原标量的十进制表示；派生有理数以约分后的分子/分母表示。

## 二、可完全闭合的 CE 外包装分解

每个已存 CE cell 含 `value=v`、`raw_value=r`、`zero_value=z`、完整输入值、log words、posterior、prior，以及 `normalized`。对 raw cell 置 `n=0`，对 normalized cell 置 `n=1`，定义

\[
e=q(v)-q(r)+nq(z).
\]

两端点使用相同的 `normalized` 和 eta=4，因此恒有

\[
\Delta q(v)=\Delta q(r)-n\Delta q(z)+\Delta e.
\]

证明只需把两端点的定义相减。raw cell 中 `v` 与 `r` 是同一个已存浮点字，故 `e=0`；normalized cell 中 `e` 记录已存减法的有限舍入差。工具对全部 47 对 cell 检查这个恒等式，保留各自原始 `cell.return` 与完整 scalar-forward 中该 cell 的逐字关系。

这只能把最终 saved value 的差分解成 raw-return、zero-return 以及包装舍入差。输入 values 和 log law 同时改变时，两个端点不足以唯一识别它们对 raw CE 变化的独立因果贡献。保存 posterior/prior 并不等于保存了一条反事实积分路径。工具只报告输入和权重字的差，不把它们相乘后冒充精确有限路径归因。

## 三、native C0 的严格有限账目

原 `NativeScalarStep` 保存 `y=value`、`mu=mean`、`z`、`rho`、`kappa`、`A=amplitude`、导数 denominator、g_z、solver residual、权重及原生 primal tuple。R2 已确认该 tuple 为原 `tuple(sorted(primal.items()))` 的 23 字段 ABI。

原 producer 的计算顺序包含：`t=tanh(z)`，`rhs=mu-A*t*t`，以保存参数调用 cubic solver，再生成各种导数字。但它没有独立保存 `t*t` 或 `rhs` 的原始浮点字。`coefficient_derivatives[2]` 已经是另一条舍入后的除法结果，不能通过乘回 denominator 恢复原 `t*t`。`solver residual` 也是按原浮点计算顺序得到的保存字，不能直接当作精确实数多项式残差。

本工具因此定义可观测的合并差额

\[
E_i=q(\mu_i)-(1+q(\rho_i))q(y_i)-q(\kappa_i)q(y_i)^3.
\]

这里 `1+q(rho)` 是精确有理运算；producer 中 `1+rho` 的实际舍入、后续乘法与 cubic 数值残差一并进入 `E`。`E` 包含未分离的非线性风险项及数值差，**不是被独立观测的精确风险惩罚**。

记 `y_i,mu_i,rho_i,kappa_i` 在本段等式中均为精确有理解释。令

\[
D_{01}=1+\rho_1+\kappa_1(y_1^2+y_1y_0+y_0^2).
\]

利用 `y_1^3-y_0^3=(y_1-y_0)(y_1^2+y_1y_0+y_0^2)` 可得

\[
D_{01}(y_1-y_0)=\Delta\mu-y_0\Delta\rho-y_0^3\Delta\kappa-\Delta E.
\]

证明：从 `mu_i=(1+rho_i)y_i+kappa_i*y_i^3+E_i` 相减，先把线性与三次项的参数系数取在端点 1，再将 `y_0 Delta rho` 和 `y_0^3 Delta kappa` 移到右侧，即得该式。对当前固定参数域，工具检查两个 rho 为正、两个 kappa 非负。由于 `y_1^2+y_1y_0+y_0^2=(y_1+y_0/2)^2+3y_0^2/4>=0`，故 `D_01>0`，四项除以它后恰好加总为 `Delta y`。

这是一个有顺序约定的有限差账目：把系数取在另一个端点也能形成另一种完全正确的恒等式。因此这些项不是唯一的因果贡献，更不是新算出的梯度。工具原样报告 `Delta z`、`Delta A`、已存 solver residual 与已存导数 denominator，但不把它们与 `Delta E` 强行拆分成“风险”“舍入”“曲率”的百分比。

## 四、所有原费用位置

原 normative fee 不变，但浮点转换与减法仍可能产生小的包装差。对于已存标量 `v`、左值 `x` 与原 fee `f`，定义

\[
e_f=q(v)-q(x)+f.
\]

两端点 fee 相同，故 `Delta q(v)=Delta q(x)+Delta e_f`。工具分别记录：Stop 的 exact-hard 减 static fee；paid terminal hard 减 terminal fee 后得到 native child 字；native value 减已存 outside-current-fee 字得到 net value；net value 减 dynamic-root fee 后进入 action CE；action CE 减 critic fee后成为 J row。若 fee 在原程序中先转为浮点，使用原 exact fee 定义的差额同时包含转换和减法的差，不把它误称为单次运算误差。native 的 outside fee 已有独立保存 F64，故该处还能单独保留已存减法差。

工具要求两端点原 fee 对象逐字/逐 Fraction 一致。它不会调低 fee、改变收费位置、增加或删除收费项。

## 五、硬终端 joint 的账目

原保存的四个 quality atoms 为 `q_T,q_I,q_A,q_V`，joint 定义为平均质量的一半加最小质量的一半。因此

\[
\Delta h=\frac18\sum_m\Delta q_m+\frac12\Delta\min_m q_m.
\]

该恒等式使用已经保存的精确 Fraction，不重新评估任何 payload 或 target。工具逐个保存 18 个节点的五个 hard atom 变化，以及两个端点的最小模态集合；当最小模态切换或并列时，也只报告集合，不给“某模态导致全局 J 下降”的额外因果结论。

72 对输出仅比较保存的 `bytes`、`sha256` 描述符。描述符变化不等于质量提高或下降；本工具输出 payload pin，不复制媒体载荷。

## 六、原条件梯度与实际有限差

R2 对旧 proposal 保存的完整 F32 位移与同点条件 J bar 的 exact word-dot 已有校验。本工具只读取其原分子/分母，不重做 393,216 项梯度乘积。令其为 `s`，旧两端点真实保存 J 字的差为 `Delta J`，则

\[
R=\Delta J-s
\]

是一个完全可计算的有限条件线性预测残差。硬 codec 可能换表，state-dependent psi 的系数字也可能改变，还有有限步与浮点路径差；仅两个端点不识别这些项的唯一分摊。`R` 因此不是已证明的曲率，不是 hard-gradient 误差上界，也不是 codec 的因果份额。

旧结果的事实继续保留：条件 word-dot 为正、实际硬 J 下降、原提案 HOLD。新 trust 的两个小步长是基于这次已见结果设计的后续探索；本分解不能把它们变成事前独立验证或普遍保证。
