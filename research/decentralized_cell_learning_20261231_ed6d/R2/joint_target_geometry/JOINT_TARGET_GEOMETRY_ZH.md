# HCSN rate/Fano 联合目标：可达域、可逆性与编码误差门

## 结论与实证范围

对固定 HCSN 结构、FIELD、reset 和 refractory，令

\[
D(c,s)=h+s\,m(c),\quad r=D^{-1},\quad
F=s^2v(c)D^{-2},\quad C(c)=v(c)/m(c)^2.
\]

这里 \(m,v\) 是同一固定模型的 active-period 矩；\(F\) 是原源码定义的渐近 Fano 量，不是任意有限窗口估计量。

联合目标可以利用结构反演：先计算 \(a_*=F_*/(1-hr_*)^2\)，在已证明单调的 \(C\) 分支确定 \(c_*\)，再设 \(s_*=(1/r_*-h)/m(c_*)\)。**归一化目标位于分支像内、反算 clock 位于允许范围内，必须同时满足。**单独匹配 rate 或 normalized variance 都不是联合资格。

本轮完成了完整 Jacobian、局部与指定分支上的全域可逆条件、联合可达内域、目标误差到参数误差的传播、统一前向量化界，以及实际 encoded 点的联合区间门。实际执行了 **11 项确定性 Fraction 控制、2 份保存域的代数核对、2 个既有 Newton 点的区间复算**。新 HCSN 求解、训练、模型调用和科学模块导入均为 **0**，production=false。

全部原始数学输入、精确结果、源码、成功回执和失败历史保留。没有运行原 solver、重建 FIELD、搜索新 HCSN 编码或重算原 Newton 提议。

## 1. 固定来源与变量含义

来源固定到已发布提交 [8d1dd4dbd400b7e1bb4f6c20127d0a36065eca91](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8d1dd4dbd400b7e1bb4f6c20127d0a36065eca91)。本包 `source/` 是固定文件的原字节快照。

`variance_core.py` 中 `query.mean/mean_c` 对应 \(m,m'\)，`variance/variance_c` 对应 \(v,v'\)。`observables` 固定 \(h=1/5\)、reset \(=17/20\)，core clock 盒为 \([1,3/2]\)；原 editor 采用 clock 和 drift 盒的**严格内部**。四状态 `r,z,w,t` 是矩求解内部状态，内部状态 `r` 不是本文的物理 rate \(r\)。

原总体漂移允许盒为 \([-7/10,-1/4]\)，但已保存的单调/逆函数证书只覆盖其中两个小区间。本轮没有给整个总体盒建立统一 \(C'\) 符号或可逆资格。

| 原件 | SHA256 |
|---|---|
| `variance_core.py` | `cdf685c52bfc02a44bb315f861692807b25ec1ac0d7eff9dfe1dedd6eeb49623` |
| 原 `editor.py` | `3c6843f13427461d60816349a0734383d2e7925f82363f86b3f2cf6fa85627e7` |
| R11 finite inverse 结果 | `bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8` |
| `monotone_domain.py` | `ef2ab72f001b95ffffcbd37ec6dba287fa7491de6c7c80532631a8188a330e9d` |
| monotone fixed-box 结果 | `38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d` |
| Newton 实际完整结果 | `00b0fec50ead5a2893e64253624091b10e27567921aa8883718cf19a1b12b2b6` |
| `ROOT_COMPACT_RESULT.json` | `f25aa9453a62c80d9846b16912fbf5d2149304094689a8be513092b228ef74b6` |

门槛比较使用完整 Fraction 原件，不使用紧凑显示中的十进制。FIELD 身份仍为原 `46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6`。本轮没有重新读取 6.86 MB FIELD 正文、重建它，或另行重证原始 kernel/ODE 的统一界。宽域源码明确引用 `monotonicity_basis_commit=93bbb130433dc0a2579e82bfa99a7682cee342ec`；这些原证明与固定输入是下文证书结论的依赖，不因复算分数而消失。

## 2. Jacobian 与局部可逆条件

假设 \(m,v\in C^1(I)\)，且 \(m>0,v>0,s>0\)，固定 \(h\ge0\)。于是 \(D>0\)，逐项微分得到

\[
\frac{\partial(r,F)}{\partial(c,s)}=
\begin{pmatrix}
-s m'/D^2&-m/D^2\\[3pt]
s^2v'/D^2-2s^3vm'/D^3&2svh/D^3
\end{pmatrix}.
\]

行列式化简为

\[
\begin{aligned}
\det J
&=\frac{s^2}{D^5}\left[mv'D-2svmm'-2hvm'\right]\\
&=\boxed{\frac{s^2(mv'-2vm')}{D^4}
=\frac{s^2m^3 C'}{D^4}}.
\end{aligned}
\]

因此，某点 \(C'(c)\ne0\) 当且仅当该点 Jacobian 非奇异，逆函数定理给出附近的 \(C^1\) 局部逆。反之，若存在 \(C^1\) 逆，链式法则也要求非奇异。

严格单调并不保证每点都有非零导数。例如 \(C(c)=2+c^3\) 全域严格递增，但在 0 的逆不具有限的一阶导数。一个点的非零 determinant 也不自动给出有限半径或整个参数盒的资格。

当 \(h=0\)，\(F=C(c)\)、\(F_s=0\)，但只要 \(C'\ne0\)，联合映射仍可逆。原 `observables` 的 determinant 公式与本推导一致，其自身 scope 也仅声明逐点局部条件。

## 3. 精确可达域与分支上的全域唯一逆

设 \(I=(c_L,c_U)\)、\(S=(s_L,s_U)\)，其中 \(0<s_L<s_U\)，并且 \(C\) 在 \(I\) 上连续、严格单调。令

\[
q=1-hr=\frac{sm}{h+sm}>0,
\qquad F=C(c)q^2.
\]

目标 \((r,F)\) 属于这个分支的精确像域，当且仅当

\[
r>0,\quad q>0,\quad a=F/q^2\in C(I),
\]

并且

\[
\boxed{c=C^{-1}(a),\qquad s=(1/r-h)/m(c)\in(s_L,s_U).}
\]

当 \(h>0\)，\(q>0\) 等价于 \(r<1/h\)；\(h=0\) 时没有这个有限上界。

**证明。**模型恒等式给出必要性。反算得到 \(c,s\) 后代回原式，得到存在性。若两组参数产生相同 \((r,F)\)，它们的 \(C(c)=F/q^2\) 相同；严格单调性给出相同 \(c\)，随后正均值与 rate 公式给出相同 \(s\)，故唯一。证毕。

也可把精确像域写成

\[
\bigcup_{c\in I}\left\{(r,F):
\frac1{h+s_Um(c)}<r<\frac1{h+s_Lm(c)},\quad
F=C(c)(1-hr)^2\right\}.
\]

这个集合通常不是 rate/Fano 的轴对齐矩形。固定 \(c\) 时，曲线上

\[
\frac{dF}{dr}=-2hC(c)(1-hr).
\]

所以 \(h>0\) 时沿同一 drift 改 clock，会使 rate 与 Fano 反向变化。

在本节的**连通漂移区间与固定非零宽度 clock 开区间的完整笛卡尔积**上，连续的 \(C\) 严格单调也是全域单射的必要条件。证明如下：任取 \(c_0\) 和内部 \(s_0\)，固定它们产生的 \(r_0\)。由 \(m>0\) 且连续，\(s(c)=(1/r_0-h)/m(c)\) 在 \(c_0\) 的某邻域仍位于 clock 开区间。若联合映射单射，那么该邻域上的 \(C(c)(1-hr_0)^2\) 必须单射，所以 \(C\) 在每点附近局部严格单调。连续函数在连通区间内若处处局部单射，其相邻开邻域的单调方向必须一致，故全区间严格单调。

因此，在这些明确条件下，**全域唯一连续逆等价于 \(C\) 严格单调**；取得 \(C^1\) 逆另需 \(C'\ne0\)。如果 clock 是单个固定值、clock 范围依赖 \(c\)，或漂移域不连通，则不能沿用这个必要性证明。更一般的准确碰撞条件是：存在 \(c_1\ne c_2\) 满足 \(C(c_1)=C(c_2)\)，且两者允许的 rate 区间相交。

本轮用 \(m=1,C=1+c^2,s=1\) 构造明确碰撞：\(c=-1/2\) 与 \(1/2\) 的联合输出相同。这是合成反例，不是声称原 HCSN 小域存在该碰撞。

## 4. 共同 rate 窗口与保存证书的联合内域

### 4.1 内窗口不是外包络

若整个漂移区间有统一界

\[
0<m_L\le m(c)\le m_U,
\]

则对全部允许 \(c\) 同时保证 clock 合法的充分 rate 窗口是

\[
\boxed{\frac1{h+s_Um_L}<r<\frac1{h+s_Lm_U}.}
\]

证明：写 \(t=1/r-h\)。对所有 \(m\in[m_L,m_U]\) 保证 \(s_L<t/m<s_U\)，等价于 \(s_Lm_U<t<s_Um_L\)，取正倒数即可。

这与所有实际 rate 的外包络

\[
\frac1{h+s_Um_U}\le r\le\frac1{h+s_Lm_L}
\]

不是同一回事。共同内窗口可以为空，即使精确像域非空。例如 \(m\in[2,3]\)、\(s\in[1,3/2]\) 时，共同窗口两端相同，但每个固定 \(c\) 仍有非空 clock 区间。因此，目标落在保守内域之外，应记为“此证书未覆盖”，不能一律宣称物理不可达。

### 4.2 中心矩区间和统一导数下界给出的 normalized 内窗口

若

\[
C(c_0)\in[C_{0L},C_{0U}],\qquad
C'(c)\ge k>0\quad(c\in[c_0-\rho,c_0+\rho]),
\]

则积分导数得到

\[
C(c_0-\rho)\le C_{0U}-k\rho,
\qquad C(c_0+\rho)\ge C_{0L}+k\rho.
\]

所以任意 \(C_{0U}-k\rho<a<C_{0L}+k\rho\) 都在该分支像内并有唯一根。这个结论保留中心矩包络宽度，没有把中心近似值当成真值。

### 4.3 两个可用的简单有理数内域

保存中心是

\[
c_0=-1944656781398585/4503599627370496.
\]

旧 finite-domain 的半径是原件中的长分数，阅读近似为 \(3.32977\times10^{-6}\)；宽 monotone-domain 的半径精确为 \(1/200\)。半径近似值不用于资格。

本轮用原始 Fraction 比较，确认以下更简单的窗口**严格包含于**相应保存证书：

| 证书 | rate 内窗口 | normalized 内窗口 \(a=F/(1-r/5)^2\) |
|---|---|---|
| 原 finite inverse | \(9/25<r<12/25\) | \(1729198/10^6<a<1729211/10^6\) |
| 宽 monotone fixed box | \(9/25<r<12/25\) | \(17153/10000<a<17431/10000\) |

第二行等价于一个直接可判定的联合内域：

\[
\boxed{\frac9{25}<r<\frac{12}{25},\qquad
\frac{17153}{10000}(1-r/5)^2<F<
\frac{17431}{10000}(1-r/5)^2.}
\]

它没有扩大生产编辑器权限。原 editor 与本次 Newton 完成请求仍绑定旧小域、原固定目标；上式是基于保存统一证书的新数学接口结果。

宽证书的 normalized 窗口严格更宽，但其共同 rate 窗口比旧窗口窄。两项关系均已用原分数检查。因此不能说宽证书的整个二维域包含旧整个二维域；共同 rate 窗口上的 normalized 扩展才成立。

## 5. 联合逆映射的误差传播

在 \(C'\ne0\) 的分支上，令 \(a=F/q^2,q=1-hr\)。有

\[
da=\frac{dF}{q^2}+\frac{2hF}{q^3}dr,
\quad dc=da/C',
\]

\[
c_r=\frac{2hF}{q^3C'},\quad c_F=\frac1{q^2C'},
\]

\[
s_r=-\frac1{r^2m}-s\frac{m'}m c_r,
\quad s_F=-s\frac{m'}m c_F.
\]

三个病态来源不同：\(C'\to0\) 放大 drift 变化，\(q\to0\) 放大 normalized 反算误差，\(r\to0\) 或 \(m\to0\) 放大 clock 反算误差。非零 determinant 不等于在给定精度下条件良好。

若同一覆盖区间有 \(r\ge r_{\min}>0\)、\(q\ge q_{\min}>0\)、\(0<F\le F_{\max}\)、\(m\ge m_L>0\)、\(|m'|\le M_1\)、\(|C'|\ge k>0\)，且比较的 normalized 目标及中间值都在该分支内，则均值定理给出

\[
|\Delta c|\le\frac1k\left(
\frac{|\Delta F|}{q_{\min}^2}
+\frac{2hF_{\max}}{q_{\min}^3}|\Delta r|\right),
\]

\[
|\Delta s|\le\frac{|\Delta r|}{r_{\min}^2m_L}
+\frac{(1/r_{\min}-h)M_1}{m_L^2}|\Delta c|.
\]

第二式分别沿 rate 与 drift 方向应用一维均值定理。统一界必须覆盖比较路径，不能拿单点导数代替整个路径上的界。

## 6. 从已有统一证书继续推导前向量化界

记标量 \(J_0=mv'-2vm'=m^3C'\)，与完整二维 Jacobian 区分。

宽域证书提供同一区间上的 \(J_L>0\)、\(J_0\) 的 Lipschitz 上界 \(L_J\)、\(m_L,m_U\)、\(|m'|\le M_1\)，以及中心 \(J_0,C\) 的严格区间。由此可推导

\[
J_U=J_{0U}+L_J\rho,\quad K_C=J_U/m_L^3,
\]

\[
C_{\rm lo}=C_{0L}-K_C\rho,
\quad C_{\rm hi}=C_{0U}+K_C\rho.
\]

本轮分数运算确认 \(C_{\rm lo}>0\)。由 \(v=Cm^2\) 继续得到

\[
v\le V_U=C_{\rm hi}m_U^2,
\quad |v'|\le V_1=K_Cm_U^2+2C_{\rm hi}m_UM_1.
\]

这些是已有统一证书的代数后果，不是从两个采样点插值出的全域界。它们仍以原 FIELD/kernel 单调性、点包络和区间覆盖为前提。

在同一矩形 \(I\times[s_L,s_U]\) 上，要求 \(s_L>0\) 且 \(D_{\min}=h+s_Lm_L>0\)，则

\[
L_{rc}=s_UM_1/D_{\min}^2,\qquad L_{rs}=m_U/D_{\min}^2,
\]

\[
L_{Fc}=s_U^2V_1/D_{\min}^2+2s_U^3V_UM_1/D_{\min}^3,
\quad L_{Fs}=2s_UV_Uh/D_{\min}^3.
\]

若真实参数至 encoded 参数的线段都留在该矩形内，积分导数即得

\[
|\Delta r|\le L_{rc}|\Delta c|+L_{rs}|\Delta s|,
\quad
|\Delta F|\le L_{Fc}|\Delta c|+L_{Fs}|\Delta s|.
\]

并且整个矩形有

\[
\det J\ge s_L^2J_L/(h+s_Um_U)^4>0.
\]

特别是 \(h=0\) 时，逐点 \(s>0\) 不能代替统一正下界。缺少 FIELD、覆盖区间或数值矩包络宽度的统一证据时，不能自动扩展资格。本轮也未证明整个宽域上原 solver 的数值包络宽度始终足以满足 F32/F64 门。

## 7. 实际 encoded 点的联合区间门

读取实际字节，解码为 \((\widehat c,\widehat s)\)。在**这个 \(\widehat c\)**、同一固定模型上取得

\[
m(\widehat c)\in[m_-,m_+],\quad v(\widehat c)\in[v_-,v_+],
\quad m_->0,v_->0,\widehat s>0.
\]

固定 \(h\) 不变，严格输出包络为

\[
\mathcal R=\left[\frac1{h+\widehat s m_+},\frac1{h+\widehat s m_-}\right],
\]

\[
\mathcal F=\left[
\frac{\widehat s^2v_-}{(h+\widehat s m_+)^2},
\frac{\widehat s^2v_+}{(h+\widehat s m_-)^2}\right].
\]

这个笛卡尔区间法可能保守，但覆盖同一个实际点的联合输出。应同时要求

\[
E_r=\max_{x\in\partial\mathcal R}|x-r_*|\le\tau_r,
\quad E_F=\max_{x\in\partial\mathcal F}|x-F_*|\le\tau_F.
\]

门使用完整端点分数，而非中心浮点显示；“区间与目标相交”也不等于全区间误差门通过。还须绑定参数 bytes/格式、矩查询的实际 drift、FIELD/source、固定 \(h\)、reset、参数域和目标身份。未编码 \(c\) 上的矩查询不能直接转用于另一 encoded drift。

## 8. clock 量化与 normalized 残差的联合传播

### 8.1 由实际 encoded drift 的 mean 区间计算 clock

令

\[
\bar m=(m_-+m_+)/2,\quad\eta_m=(m_+-m_-)/2,
\quad t_*=1/r_*-h,\quad s_p=t_*/\bar m.
\]

这正是原 editor 的 clock 构造。读回 \(\widehat s\) 后，

\[
\widehat s\,m(\widehat c)-t_*
=\widehat s[m(\widehat c)-\bar m]+(\widehat s-s_p)\bar m.
\]

当 \(\widehat s\ge0,\bar m>0\)，

\[
B=\widehat s\eta_m+|\widehat s-s_p|\bar m
\]

覆盖 active-cycle 的绝对误差。若允许负 clock，首项必须用绝对值；本模型不允许负 clock。

设 \(D_*=1/r_*>0\)。若 \(B<D_*\)，由倒数差可得精确的非线性误差界

\[
\boxed{|r-r_*|\le B/[D_*(D_*-B)].}
\]

它不是一阶近似。\(\eta_m\) 必须确实覆盖 encoded drift 的 mean，\(h\) 在比较中必须固定。

### 8.2 normalized 残差不是完整 Fano 残差

若真实误差满足 \(|C-C_*|\le E_C\)、\(|r-r_*|\le E_r\)，且 \(r_*>0,q_*=1-hr_*>0\)，则

\[
\boxed{|F-F_*|\le
E_C(q_*+hE_r)^2+|C_*|hE_r(2q_*+hE_r).}
\]

证明：令 \(q=1-hr\)，则 \(|q-q_*|\le hE_r\)、\(|q|\le q_*+hE_r\)。将
\(F-F_*=(C-C_*)q^2+C_*(q^2-q_*^2)\) 分项取界即可。

即使 \(E_C=0\)，rate 误差仍可造成 Fano 误差；只有精确匹配 rate 时，Fano 残差才是 normalized 残差乘以 \(q_*^2\)。这里 \(E_C\) 是绝对误差，而非相对误差。

## 9. 两个既有 Newton 点的复核结果

本轮只对完整原 `NEWTON_RESULTS.json` 做保存结果算术：解码原 bytes；关联每个点自己的 query；由 mean/variance 区间重建三个输出区间；验证它们与原 `observables` 逐项相同；重算三个残差并与原分数完全相等；复核原联合门。再用第 8 节新增误差界，两点仍满足各自原门。

| 格式 | 实际 \(c\) | 实际 \(s\) | 原联合门 |
|---|---|---|---|
| F64 | \(-1944653033727023/4503599627370496\) | \(1364183098875133/1125899906842624\) | rate/Fano 各 \(\le10^{-9}\) |
| F32 | \(-7244397/16777216\) | \(2540989/2097152\) | rate/Fano 各 \(\le10^{-7}\) |

原 rate 目标为 \(21/50\)。normalized/Fano 目标继续使用原长分数，不从显示小数重建。F64 的额外 normalized 残差 \(10^{-10}\) 门保留原协议含义，没有给 F32 偷加门或改变阈值。

这两点只证明同一个固定目标、两个实际编码。宽域每个新目标的数值求解残差、编码可达性、矩区间宽度、字节采用仍需具体证明或新的统一数值误差证书，不能从两点插值得到。

## 10. 后继 admissible-target 接口

`ADMISSIBLE_TARGET_INTERFACE.json` 给出机器可读研究合同，不连接生产 writer，不授予消费或奖励权限。

输入应包括精确有理目标、固定 \(h\)/reset、所选具体证书哈希、FIELD/表示/参数语义身份，以及严格 clock/drift 域。取得编码资格还需实际 bytes、解码值、同点严格矩区间与绝对误差门。

1. 类型错误、非有限、\(r_*\le0\)、\(F_*\le0\)、\(1-hr_*\le0\)：拒绝相应模型或格式条件。
2. 精确计算 \(a_*=F_*/(1-hr_*)^2\)，检查 rate/normalized 是否严格位于所选已证明内窗口。
3. 内窗口通过，只返回“本证书内存在唯一理想参数”。未通过保守窗口，返回“此证书未覆盖”，不自动判全模型不可能。
4. 对实际候选核对 bytes、同点矩来源、参数严格内部和两个全区间误差门；全部通过才返回“这个 encoded pair 对这个目标通过”。
5. 生产消费、owner、撤销和结算状态保持不变。

这个准入核心只需有限有理数运算与比较。但实际生成 \(c\) 仍可能需要有界数值逆过程；可判定目标内域不等于任意参数免费生成。原冻结 editor 仍只执行其固定目标与原小域；本报告没有更改它。

## 11. 结构编辑相对 BP 的局部优势和限制

局部优势来自两个参数与两个观测量之间的可逆结构：normalized 变量消去了 clock，使联合反演成为有证书的一维问题加解析 clock 公式。对这个固定问题，可直接给出构造、可达域、误差预算和拒绝条件，不必靠多轮梯度下降猜同一对参数。

这不等于无导数、无计算或完整训练更便宜。原严格求解仍计算四个矩/导数状态；FIELD、先前资格、初始化、历史失败与新点验证都有成本。原两点科学段 22.107343319 秒属于原固定任务，既不是完整训练成本，也不是 BP 同目标对照。本轮没有做新的 BP 时间比较。

修改 FIELD、表示、结构方程、reset、目标语义或越过单调分支，会改变 \(m,v,C\) 及证书。网络级泛化、Neural Circuit 涌现、foundation model 优势不由这个二参数逆映射自动推出。

## 12. 实际成本、失败历史与保存方式

成功的有限 Fraction 控制在 Mac Python 3.9.6 上运行，11/11 控制、2 份保存域关系、2 个既有点的区间和新增误差界通过。wall time **0.371666625 s**，user CPU **0.158475 s**，system CPU **0.04055 s**，子进程 maximum RSS **23,871,488 B**。这些是本轮纯算术进程成本，不含 Git 传输、文档工作，也不算成原训练成本。

此前一次启动因 Python 3.9 缺少 `sys.set_int_max_str_digits`，在任何控制前退出，wall time 0.212371292 s。该次源码和日志在 `history/attempt_001_python_feature/` 原样保存。随后只加版本兼容检查，数学、原始数据和阈值未变。

另一次接收器把 Git blob framing 的 NUL 错写成文本转义，被身份断言拒绝，未写入首个源文件。失败回执与修复后的 SHA256/Git blob 核对均保留；这是接收器问题，不是原科学模型失败。

cloud 曾离线，本轮因此先在 Mac 隔离持久目录保存原件。原 Newton 和 participant-scaling 实验均未重跑。成功、环境失败和接收失败分别保留，不用最后成功覆盖历史。

本轮源码 SHA256：`9c8db11305d6da1cc080b384827546e009cfe2f9f39baf924ee59352f2f355eb`。

本轮 `RESULTS.json`：275,960 B，SHA256 `9cfefa0753d0d3848763ec3fd65a8e5d7cbc55c0946e5c70135f857fca0f2347`。

推导经同队只读公式复核，明确补齐固定 \(h\)、正均值、encoded clock 非负、目标 \(q_*>0\)、同一区间覆盖和 \(D_{\min}>0\) 条件。这不是外部用户或独立 operator 证据。本轮没有任何密码分析、攻击或困难性工作。
