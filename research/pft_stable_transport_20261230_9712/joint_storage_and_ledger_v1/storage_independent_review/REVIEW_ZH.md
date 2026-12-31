# 任意可行 κ 的统一存储界：独立静态复核 V1

## 结论与审阅范围

对本报告所绑定的理论、exact core、作者合成控制源码及已完成资格记录进行全文静态复核，未发现阻断其既定条件结论的数学或实现错误。
可以将该 core 接到另行审核的 aggregate-only adapter；这份意见不替代实际来源、候选可行性和新全域理想下界的绑定审核。

本次没有运行 `bound_all_kappa`，没有重跑资格，没有实例化实际界，没有打开真实 NPZ，也没有构造候选、调用模型或优化器。
读取和归档 JSON/源码产生了普通文件 I/O 与 CPU 工作，未宣称零计算。本报告不以静态审阅时间冒充新的受限数值实验成本。

核心审阅对象：

| 文件 | SHA-256 |
|---|---|
| `all_kappa_storage_v1/THEORY_ZH.md` | `7ac94c91a063dfe60fe22f3d752d5515ad8c90d2e39813395d2fb5c5686d7198` |
| `all_kappa_storage_v1/all_kappa_bounds.py` | `a5359a2785967aeef6ec09ca9105af91db4a2df5d762ddf4b1f08bd8139581b8` |
| `test_all_kappa_bounds.py` | `5f1694d899c0a58088afde009035d79655b1fd324340f94ffe7a09c05998c860` |
| `qualification_operator.py` | `9414ec61c5be66ed4fa5a73fbf17d6f0d0b8f5f024c3997b06e57922c6545034` |
| `qualification_v1/CONTROLS.json` | `bdeec35086ebd87f90363fd4276b7dfbfd08dd1280f334c998d8b33f3042ddd6` |
| `qualification_v1/OPERATOR_RECEIPT.json` | `7d5a809336fc53ff3fbae762858e865df4e4d3efb6f57f4057a8135bc54ba947` |
| 新实际 gain aggregate | `b52c0b825526eb32be953212bdc7dc62976281c6007b583aaa7c9761b1e486de` |

完整文件身份、首次审读时观察到的 SHA、交付前重新读取的 SHA、作者 source manifest 和 operator 交叉核验结果见 `REVIEW_IDENTITIES_V1.json`。
身份核验只检查这里列出的源、metadata 和公开结果，不递归读取 metadata 引用的真实 NPZ。

## 1. 固定流水线与有效范围

该结论针对同一固定 binary64 方向 a0、a1、v、w，原选中父 body/head 的 binary32 存储字，以及逐次 RNE、分别乘加、渐进下溢的指定流水线。
u 是有限 binary64，0<u≤1；κ 可以是实向量，进入第二外积前单独 RNE64。
域只含所有中间量与输出有限、已完成的流水线点，且 κ≥h(u)。

这允许从理想全实数域的下界限制到 binary64 u 的存储域；反向扩展到任意 F32 参数场没有依据。
理论明确区分有效方向 w 与父存储 head b，也不假设 a0、a1、v 的正交性。
另外八个字段、非选中行、LoRA 和输出/保护集条件仍依赖原逐位身份与输出审计，不能由此能量证明代替。

RNE 原语带有绝对加性项 η=2^-1075、ζ=2^-150。
对有限舍入结果使用相对项加半个最小 subnormal 的界，逐分量转成 Frobenius/Euclidean 范数后出现 η√n 或 ζ√n，方向正确。
溢出点、NaN、未完成计算不属于该有限流水线域；没有使用 FTZ 或省略下溢项的假设。

## 2. body 误差斜率的独立代数核对

写 r=1+δ、t=1+ε、K=||κ||、V=||v||、W=||w||、A=||a0||+||a1||，N=√(dm)。
构造 a 的两次 binary64 舍入满足

\[
E_a=\delta\|a_0\|+(2\delta+\delta^2)\|a_1\|+(2+\delta)\eta\sqrt d.
\]

κ 入口舍入误差为 δK+η√m。两个外积分别舍入后，将误差写成“与 K 无关的非负常数 + VK 系数”，得到

\[
E_P=p_0+(r^2-1)VK,
\quad p_0=rE_aW+\delta AW+rV\eta\sqrt m+2\eta N.
\]

后续三个舍入层分别给出

\[
E_T=rp_0+\delta AW+\eta N+(r^3-1)VK,
\]

\[
E_R=r(rp_0+\delta AW+\eta N)+\delta(B_b+AW)+\eta N+(r^4-1)VK,
\]

\[
E_B=\beta+\rho VK,\qquad \rho=t r^4-1.
\]

因此四个 r 因子分别来自 κ 入口、第二外积、两个外积相加、加父 body；F32 转存贡献 t。
a 的舍入已进入 β，不应再给 VK 斜率重复增加两个 r，也没有少计 a 相关误差。

独立展开 β 后得到

\[
\beta=t r^3E_aW+(t r^3-1)AW+t r^3V\eta\sqrt m
 +[t(2r^2+r+1)\eta+\zeta]N+(t\delta+\epsilon)B_b.
\]

这与理论第 3 节和 core 的 P0/T0/R0/beta 递推逐项一致。
所有项非负，故范数与 √d、√m、√(dm) 采用上端点是合法的上界替换。
core 保留 rho 的完整有理数，包括 δ 的高阶项；没有将它替换为一阶近似 ε+4δ。

## 3. 从存储子水平集推出 κ 上界

令 D_B=B_new-B，差值取存储字的精确实数差。
由 S≤U 得 ||D_B||≤R，R≥√U；另一方面

\[
VK=\|v\kappa^\top\|_F
 \le \|X\|_F+AW
 \le R+\beta+\rho VK+AW.
\]

所以 (1−ρ)VK≤R+AW+β。
推导没有假设 ||X||≤R；即使父值舍入吞掉全部更新、或 a wᵀ 与 vκᵀ 强烈抵消，三角不等式仍成立。
理论中的 R、β、AW 使用上端点，而共同因子 V 保留到最后。

接口计算

\[
Y_+=\frac{R_++A_+W_++\beta_+}{1-\rho},
\quad K_+=\frac{R_++A_+W_++\beta_+}{(1-\rho)V_-},
\quad E_{B,+}=\beta_++\rho Y_+.
\]

三个表达式分别上界 VK、K、子水平集 body 误差，符合代码的返回字段。
没有把 V 的下界和误差斜率的独立上界相减后用作主要 coercivity 分母，避免了不必要的区间膨胀。
实现另检验 V_-−ρV_+>0，下面的保正范数区间使该冗余检查在数值范围内也有数学保证。

## 4. 最小 subnormal、平方根端点与正分母

`sqrt_interval` 先由整数 isqrt 构造绝对 128-bit dyadic 外包区间。
floor(sqrt(floor(x)))=floor(sqrt(x)) 对 x≥0 成立，因此先整除再 isqrt 的下端点方向正确。
若不是精确平方，向上加一个 dyadic 单位给出上端点。

q>0 时，整数 bit length 与一次精确比较得到 e=floor(log2(q))；p=2^floor(e/2) 满足 p²≤q<4p²。
将原区间与 [p,2p] 相交，仍然外包 √q，并得到 0<lo≤hi≤2lo。
这一步对 q=2^-2148 等最小 F64 范数量级保留正下界，不需要任何浮点 log/sqrt。
q=0 的 [0,0] 单独处理也正确。

由于 0<ρ<1/2，V_+≤2V_- 直接给

\[
V_- -\rho V_+\ge(1-2\rho)V_->0.
\]

因此主要分母 (1−ρ)V_- 与字面区间分母都严格正。
这种区间对极小数不保证 128 位相对精度，理论已说明；它保证外向与保正即可。
规范 Fraction 的位数上限仍可造成显式失败，不能把数学存在性改写为所有合法输入都必在 cap 内完成。
平方根移位整数的输入位数上界加 256 来自已验证的输入 cap；代码记录该工作量，最后再次精确检查两个端点平方方向。

## 5. head 截断及统一误差

由于 0<u≤1，RNE 的单调性给 s_hat≥1、g_hat≥0。
反向误差界先得

\[
\widehat g\ge (1-\delta)^2/u-[(1-\delta)+(2-\delta)\eta].
\]

再依次对乘 w、加父 b、转 F32 应用反三角不等式，确实得到 ||b_new−b||≥P/u−Q，其中

\[
P=(1-\epsilon)(1-\delta)^4W,
\]

Q 的父范数项为 [(1−ε)δ+ε]B_h，subnormal 项为 [(1−ε)(2−δ)η+ζ]√m。
这与 core 的 Ah/G0/P/Q 对应；P 采用 W 下端点、Q 采用 W 与 B_h 上端点，方向正确。

于是子水平集上 u≥P_-/(R_++Q_+)；接口保留 u0>0，并拒绝已实现 uc<u0 的矛盾前提。
W>0 和 Q 的正项保证分母严格正。candidate_u 的精确 binary64 检查同时约束有效尾数位数、最小 bit 指数与最大指数。

以 S0=1/u0 上界倒数，core 的 Eg/Et/Er/EH 分别界定倒数与减一、乘 w、加父 b、转 F32 的累计误差。
所有 η/ζ 和父 head 范数项均保留，最终 joint 上界使用两个块平方和的平方根上端点，未错误地将 body 和 head 误差相减。

## 6. 新全域理想下界的域接线

必须独立给出

\[
F(u,\kappa)\ge L_{\rm all}\ge0
\quad\text{对所有实数 }0<u\le1,\ \kappa\ge h(u).
\]

它比旧单值选择器 κ=h(u) 的下界范围更大，不能直接沿用旧 L_h。
在 S≤U 子水平集内，反三角不等式给 √S≥max(0,√L_all−E)；S>U 的点则不低于 min(U,该平方)。
因此理论的两情形拼接有效。实现使用 √L_all 的下端点及 E 的上端点，再平方非负部分；若未 clip 的下界大于已实现 U 则拒绝，未让 min 掩盖矛盾。
无 L_all 时不输出非平凡家族下界的行为也符合条件定理。

本次还静态读取了 gain 理论 `9e4fe50e6fc2753b02a82e311abe2f14950953722a10dd7a22a9174c6bd2c92f`、计算源码 `a75d76b4653022b0f7101a3f3ac40b908ade1e8e8b138675a2923e367c5af560` 及新公开结果 `b52c0b...`。
其独立数学关系为

\[
F_h(u)-\min_{\kappa\ge h(u)}F(u,\kappa)
=g\sum_j(\ell_j(u)-h_j(u))_+^2
\le g\,n_{\rm bad}\max(0,-s)^2,
\]

其中 g=||v||²、s 是整个 [0,1] 的全列最小 slack，n_bad 是存在负 slack 的列数。
由此 L_all=max(0,L_h−该收益上界) 是有效的全域修正，不要求各列最坏点出现在同一 u。
u=0 仅用于连续仿射 slack 的界，能量结论仍限于 0<u≤1。

新 aggregate 记录 n_bad=201、其余 563 列支配；原 domination=false 和原未修正迁移=false 均保留。
gain 文档字段 `V=201` 表示违反列数，不是 storage 理论的 V=||v||；接线时应按各自精确字段语义区分。

本审阅确认这套推导与已读计算源码的字段方向相符，没有重新运行实际有理数计算，也没有替 runtime adapter 重新载入两个原 aggregate。
后者仍须验证新 gain 原字节、同一 parent/十项 artifact identity/完整 a0,a1,v,w,C,D 几何/旧 L_h/uc/U/全正域覆盖及已通过候选的证据链。
字符串 `all_feasible_kappa` 只是接口前提声明，不能单独充当这些事实的证明。

## 7. 已有资格记录的核对

原作者一次受限资格记录为 22/22 项 PASS、进程 exit 0。
19 次 bound API 入口包含 8 次成功和 11 次预期拒绝，其中一次非空 trace 在入口拒绝且原字典不变。
另有 11 个平方根值检查，8 个 tiny exact-RNE 流水线点。
RNE64 161 attempted / 160 completed、RNE32 48 attempted / 47 completed，分别少一次来自明确的 overflow 拒绝控制。

已读控制源码独立用整数/Fraction 实现逐步 IEEE RNE，含 tie-to-even、subnormal 和 overflow 检查。
完整点覆盖非正交抵消、父值吞更新、非 binary64 κ 的入口舍入、F32 subnormal 父值、最小 F64 v/w、大有限 v 配小 κ、有效正下界与 selector 扩域反例。
这些是有限代表控制，不是所有 IEEE bit pattern 或所有参数族的枚举验证。

原 operator 记录 wall 0.1231047290002607 秒、user CPU 0.060509 秒、system CPU 0.016138 秒、peak RSS 8832 KiB；四份执行源的 before/after SHA 一致。
wall 计时从 operator 中启动前开始并覆盖源核验和结果读取，因此是围绕该唯一 child 的保守外层时段，不能当作仅函数本体时间。
另有资格前 smoke API 调用 1 次，whole-process 成本未单独测量并保持 null；不能删掉或并入上述已量取时段。

本审阅没有执行任何新数值控制。此次意见基于独立数学推导、源码静态对应及既有记录的身份核验。

## 8. 非阻断边界与放行意见

没有要求修改当前理论或 core。
V=0 时理论的 κ 无关简化有效，但接口明确拒绝；W=0 的独立简化同样未实现。
这些属于接口范围，不构成对已限定 V,W>0 实例的阻断。

实际 aggregate 实例化仍应作为独立只读执行，单独记录来源、成本、失败和返回身份。
审阅后可使用此 core 进入该已授权流程；不能把这份静态接受意见写成实际数值下界已完成，更不能扩称整个 LLM 或全部 F32 权重的全局最优。

## 附录：联合 κ 消元原始 core 的附带静态复核

另完整静态读过 `kappa_joint_domination_v1/kappa_domination.py`，SHA `9e975571133463e30a3a5005aefd0b2c1170a0046a47aac8a49b039d6e27878e`，及 THEORY SHA `641535c33f98ffb63a461d69da44e87c1777a291617cba6913dcbc99fe784082`。
固定 u 的 κ*=max(h,−w q/g) 投影、gvv=0 的 PSD 交叉项归零、全部七个主子式、同斜率 hull 去重、交点 ties/pop、全部真折点及闭域端点检查，均未发现错误。
负 slack 最小点为 0 时转为严格正 u 的解析反例也正确；所用 active line 为 0 右侧段，选点不跨越第一正折点。
在 c>0、0<u≤1 上，G−c u² 与凸可行集共同保证部分最小化 φ 为 2c 强凸；c=0 只有凸性，gvv=0 时 κ 最优不唯一。
该附带意见没有重跑原作者控制，也不替代其实际绑定审计。
