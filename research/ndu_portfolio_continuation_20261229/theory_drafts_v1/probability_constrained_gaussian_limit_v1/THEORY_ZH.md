# 概率约束 G⁺ 的 Gaussian Euler 一致性：平方根风险生成元与有限 fuel 障碍边界

状态：SOURCE_ONLY／作者数学稿，等待根独立全文审阅。本文没有运行数学程序、项目函数、模型、H 作业或数值实验；没有改动任何旧源码、实际结果或 Git ref。名义概率律、风险调整密度、可部署控制分别定义。文中的截断归一仅是比较证明中的可行点，**不是把 clip-renorm 充作 G⁺ 的精确求解器**。

## 0. 固定来源与实际增量

审计截止为 main **f1ed9b4708b50828590ca4a82996b8d679c01470**，root tree **13a758266ef86ef9027a6783816d816b9a757d0f**。本次全文读取以下七件核心正文／README；没有将目录内未读的全部 basis、历史、独审或运行资料计为全文覆盖。

| 固定相对路径（均在 research/ndu_portfolio_continuation_20261229/ 下） | 完整字节 | Git blob |
|---|---:|---|
| continuous_ndu_portfolio_v2/CONDITIONAL_NDU_OPERATOR_V1_ZH.md | 4,264 | e608e75cf48b3a3c2fc66b3b4a4b3321d9980c83 |
| continuous_ndu_portfolio_v2/CONTINUOUS_LIMIT_AND_RESET_V1_ZH.md | 5,299 | b089f859b298807aa886803f2c9d9cd735d8262d |
| continuous_ndu_portfolio_v2/LOCAL_MERTON_OUTPUT_PORTFOLIO_V1_ZH.md | 8,134 | 279e99fdf0ee99c0f82c35753846048b1864eda9 |
| continuous_ndu_portfolio_v2/MODEL_ERROR_AND_POLICY_REGRET_V1_ZH.md | 4,897 | d3f4159eaff7d0d9bd7cdd51d7d9109ce5895619 |
| continuous_ndu_portfolio_v2/README_ZH.md | 1,397 | bd5d4d5bac80d48062c40782aa6ce031b1649d1e |
| continuous_ndu_control_v1/CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md | 17,828 | 3ba27e8240873d0db00aa8b40b0c69c0878e112f |
| continuous_ndu_control_v1/README_ZH.md | 4,550 | 0fc7190f0047616e22f446a93eca12950ab1d212 |

已有 portfolio V2 给出了
\[
G^0_{h,\beta}(Y)=EY-\beta h\{\sqrt{1+\operatorname{Var}(Y)/h}-1\}
\]
在局部矩条件下的连续生成元，并在 \(\beta\,\operatorname{osc}(Y)\le1\) 等值域条件下证明单调性。它还处理了局部组合 Hamiltonian、真正的一次激活费以及条件核误差。**本稿不重新声称这些旧结论是新发现。**

尚缺的一步是：改成非负概率密度约束的 \(G^+\) 后，在没有全盒 \(\beta\,\operatorname{osc}(\phi)\le1\) 条件时，Gaussian 小步长是否仍给出同一个生成元。本稿补上 L² 密度定义、可行修正、精确振幅误差、Gaussian 尾界及其一致性推论。

control V1 则明确使用另一族
\[
EY-\beta(\sqrt{1+\operatorname{Var}(Y)}-1),
\]
其小步长风险极限为 \(-\beta\Gamma/2\)。它与本稿的平方根生成元不同；两族仅在 \(h=1\) 时数值公式重合。本稿不改该稿的有限状态收敛定理或原实验时钟。

## 1. 概率空间上的有限 h 算子

固定一个概率空间 \((\Omega,\mathcal F,P)\)，\(h>0\)、\(\beta\ge0\)。这里的期望和方差始终相对于名义律 \(P\)。对 \(Y\in L^2(P)\)，定义
\[
\mathcal A^+_{h,\beta}
=\{(q,\tau):q\in L^2(P),\ q\ge0\ {\rm a.s.},\
Eq=1,\ \tau\in[0,\infty),\
E(q-1)^2+h\tau^2\le h\beta^2\},
\tag{1}
\]
\[
G^+_{h,\beta}(Y)
=\inf_{(q,\tau)\in\mathcal A^+_{h,\beta}}
\{E(qY)+h(\beta-\tau)\}.
\tag{2}
\]
\(\tau\) 是每次条件评价的一个标量，不是任意随机变量。\(q\) 是对名义律的风险调整密度，不是新的物理转移律或已学得的 law。零名义概率集合上的值不影响任何式子。

可行点 \((1,\beta)\) 总存在。集合 (1) 是 Hilbert 空间 \(L^2(P)\times\mathbb R\) 中非空、有界、弱闭的凸集，故弱紧；目标是连续线性函数加常数，最小值取得。这里用到的是 Hilbert 空间的弱紧性事实，不是某个数值算法的终止声称。

删去 \(q\ge0\) 得到 signed 集合 \(\mathcal A^0_{h,\beta}\) 和 \(G^0\)。令
\[
m=EY,\quad v=\operatorname{Var}(Y),\quad S=\sqrt{1+v/h}.
\]
写 \(d=q-1\)，则 \(Ed=0\)。在 \((d,\sqrt h\,\tau)\) 的球上，目标的非恒定部分为
\[
E[d(Y-m)]-h\tau.
\]
Cauchy–Schwarz 给出的下界可由
\[
q_0=1-\frac{\beta(Y-m)}S,\qquad \tau_0=\frac{\beta}S
\tag{3}
\]
达到，且
\[
E(q_0-1)^2+h\tau_0^2
=\frac{\beta^2(v+h)}{1+v/h}=h\beta^2.
\]
因此
\[
G^0_{h,\beta}(Y)=m-\beta h(S-1).
\tag{4}
\]
\(\tau_0\ge0\)，故这里没有偷用负 \(\tau\) 放宽问题。

若 \(\beta=0\)，(1) 强制 \(q=1\)、\(\tau=0\)，于是
\[
G^+=G^0=EY.
\tag{5}
\]
若 \(Y\) 为常数，任何 \(\beta\ge0\) 下同样有 \(G^+(Y)=G^0(Y)=Y\)。

### 有界函数上的全域比较性质

对有界 \(Y,Z\)，由同一可行集、\(q\ge0\) 和 \(Eq=1\)，直接得到：
\[
Y\le Z\Longrightarrow G^+(Y)\le G^+(Z),\qquad
G^+(Y+c)=G^+(Y)+c,
\tag{6}
\]
\[
|G^+(Y)-G^+(Z)|\le\|Y-Z\|_\infty,\qquad
\operatorname{ess\,inf}Y\le G^+(Y)\le EY.
\tag{7}
\]
下界使用 \(\tau\le\beta\)；上界用 \((1,\beta)\)。这些性质无需 \(\beta\,\operatorname{osc}(Y)\le1\)。它们不意味着 signed 闭式 (4) 在全域也单调。

## 2. 正部归一的可行性与系数为 1 的误差界

先给一般引理。设 \(Z\in L^2(P)\)、\(EZ=1\)，定义
\[
Z_+=\max(Z,0),\quad Z_-=\max(-Z,0),\quad
a=EZ_-,\quad W=\frac{Z_+}{1+a}.
\]
由于 \(EZ_+=1+a\)，有 \(W\ge0\)、\(EW=1\)。而
\[
\operatorname{Var}(Z)-\operatorname{Var}(W)
=EZ_-^2+\{1-(1+a)^{-2}\}EZ_+^2\ge0.
\tag{8}
\]
这是精确恒等式；没有额外系数或小误差项。

现在取 \(Z=q_0\)，仍用 (3) 的同一个 \(\tau_0\)，记修正密度
\[
\widetilde q=\frac{(q_0)_+}{1+a},
\qquad a=E(q_0)_- .
\tag{9}
\]
由 (8)，\((\widetilde q,\tau_0)\in\mathcal A^+_{h,\beta}\)。没有增加风险预算，也没有改变 \(\tau_0\)。

若 \(Y\) 有界，令 \(D=\operatorname{osc}(Y)\)。因
\[
\widetilde q-q_0=(q_0)_--a\widetilde q,
\]
当 \(a>0\) 时，
\[
E[(\widetilde q-q_0)Y]
=a\left(E\left[\frac{(q_0)_-}{a}Y\right]-E[\widetilde qY]\right)
\le aD.
\tag{10}
\]
括号内两项均是同一有界 \(Y\) 的概率加权平均。若 \(a=0\)，差为零。signed 最小值不超过受约束最小值，而 (9) 给受约束问题一个可行上界，所以
\[
\boxed{\quad
0\le G^+_{h,\beta}(Y)-G^0_{h,\beta}(Y)
\le D\,E(q_0)_- .
\quad}
\tag{11}
\]
因此振幅系数 **1 正确，无需改成 2**。等价地，\(\widetilde q-q_0\) 的正、负部分各具有质量 \(a\)，其 L¹ 范数为 \(2a\)，但对振幅使用的是半个 L¹ 距离。

若 \(a=0\)，signed 最优点已可行，两算子精确相同。充分条件 \(\beta D\le1\) 可保证此事；本稿的 Gaussian 结论不要求这个全值域条件。

(9) 一般并不是受约束最优密度。有限支持 active-set 求解、其导数资格以及原 candidate_q 的注册含义，都不能由这个比较引理替代。

## 3. Gaussian Euler 下的统一指数尾界

设状态维数为 \(d\)，噪声维数为固定正整数 \(m\)。对抽样前已选定的状态 \(x\) 和动作 \(a\)，定义
\[
X_h^{x,a}=x+h b(x,a)+\sqrt h\,\sigma(x,a)\xi,
\qquad \xi\sim N(0,I_m),
\qquad Y_h^{x,a}=\phi(X_h^{x,a}).
\tag{12}
\]
该步使用 fresh Gaussian 噪声；\(b,\sigma\) 在本步抽样前已确定，不得看见 \(\xi\) 后再选当前动作。先假设 \(\phi\) 全局 \(L\)-Lipschitz、振幅至多 \(D<\infty\)，
\[
\|\sigma(x,a)\|_{\rm op}\le\Sigma,\qquad
0\le\beta(x,a)\le\overline\beta<\infty.
\tag{13}
\]
尾界本身不需要 drift 的界，因为可将中心移到 \(z=x+h b(x,a)\)。由 Lipschitz 性，
\[
|Y_h-EY_h|
\le L\Sigma\sqrt h\,(\|\xi\|+E\|\xi\|)
\le L\Sigma\sqrt h\,(\|\xi\|+\sqrt m).
\tag{14}
\]
最后一步用 \(E\|\xi\|^2=m\)。

若 \(\beta>0\)，负密度事件要求
\[
q_0<0\Longrightarrow Y_h-EY_h>S_h/\beta\ge1/\beta
\ge1/\overline\beta.
\tag{15}
\]
设 \(A=\overline\beta L\Sigma>0\)，取
\[
0<h\le h_0:=\min\{1,(4mA^2)^{-1}\}.
\tag{16}
\]
由 (14)–(16)，
\[
\{q_0<0\}\subset
\{\|\xi\|>(2A\sqrt h)^{-1}\}.
\]
Gaussian 积分逐坐标给 \(E\exp(\|\xi\|^2/4)=2^{m/2}\)，所以 Markov 不等式直接给出
\[
P(q_0<0)\le
2^{m/2}\exp\{-1/(16A^2h)\}.
\tag{17}
\]
这里没有依赖未列假设的浓度黑箱。

在负密度事件上，\((q_0)_-\le\overline\beta D\)。结合 (11)，
\[
a_h:=E(q_0)_-
\le\overline\beta D\,2^{m/2}e^{-1/(16A^2h)},
\]
\[
\boxed{\quad
0\le G^+_{h,\beta}(Y_h)-G^0_{h,\beta}(Y_h)
\le\overline\beta D^2\,2^{m/2}e^{-1/(16A^2h)}.
\quad}
\tag{18}
\]
常数对满足 (13) 的全部 \(x,a\) 一致。特别地，该差为 \(o(h^r)\)，对每个固定 \(r>0\) 成立。

退化情况单列：若 \(\overline\beta=0\)，使用 (5)；若 \(L=0\) 或 \(\Sigma=0\)，\(Y_h\) 无随机性，\(a_h=0\)，两算子精确相同。这些分支不代入含 \(A^{-2}\) 的表达式。某个动作自身 \(\beta=0\) 时也直接按 (5) 处理。

本界要求 \(\overline\beta\)、\(L\)、\(\Sigma\)、噪声维数固定或统一受界；没有覆盖 \(\beta_h\) 随 \(h\downarrow0\) 无界增长的另一族问题。名义 law 仍为 (12) 的 Gaussian Euler law，并未由截断密度替换。

## 4. 带显式余项的局部一致性

进一步假设 \(\phi\in C_b^3(\mathbb R^d)\)，其一至三阶导数的全局算子范数分别不超过 \(L_1,L_2,L_3\)，且
\[
|b(x,a)|\le B,\qquad \|\sigma(x,a)\|_{\rm op}\le\Sigma .
\tag{19}
\]
可取上一节 \(L=L_1\)、\(D=\sup\phi-\inf\phi\)。定义
\[
\mathcal L^a\phi
=b(x,a)\cdot\nabla\phi(x)
+\tfrac12\operatorname{tr}\{\sigma(x,a)\sigma(x,a)^\top D^2\phi(x)\},
\qquad
\Gamma^a_\phi=|\sigma(x,a)^\top\nabla\phi(x)|^2.
\tag{20}
\]
记固定 Gaussian 矩 \(m_3=E\|\xi\|^3\)、\(m_4=E\|\xi\|^4=m(m+2)\)，并设
\[
C_\mu=\tfrac12L_2B^2+\tfrac23L_3(B^3+\Sigma^3m_3),\quad
C_\zeta=L_1B+L_2(B^2+\Sigma^2\sqrt{m_4}),
\]
\[
C_v=2L_1\Sigma C_\zeta+C_\zeta^2.
\tag{21}
\]
这些常数是保守的显式界，不声称最小。

### 均值展开

令 \(\Delta=h b+\sqrt h\,\sigma\xi\)。二阶 Taylor 及三阶余项给
\[
\phi(x+\Delta)
=\phi(x)+\nabla\phi(x)\cdot\Delta
+\tfrac12\Delta^\top D^2\phi(x)\Delta+R,\qquad
|R|\le L_3|\Delta|^3/6.
\]
\(E\xi=0\)、\(E\xi\xi^\top=I_m\) 使交叉项消失；余下确定漂移平方项的绝对值至多 \(L_2B^2h^2/2\)。由
\[
E|\Delta|^3\le4h^3B^3+4h^{3/2}\Sigma^3m_3
\]
及 \(0<h\le1\)，得到
\[
|EY_h-\phi(x)-h\mathcal L^a\phi(x)|
\le C_\mu h^{3/2}.
\tag{22}
\]

### 方差展开

写
\[
\ell=\sqrt h\,\nabla\phi(x)^\top\sigma\xi,\qquad
\zeta=Y_h-\phi(x)-\ell .
\]
一阶 Taylor 的二阶界给
\[
\|\zeta\|_2
\le hL_1B+\tfrac12L_2\||\Delta|^2\|_2
\le C_\zeta h ,
\]
其中使用
\(\||\Delta|^2\|_2\le2h^2B^2+2h\Sigma^2\sqrt{m_4}\)。
又 \(E\ell=0\)、\(\|\ell\|_2\le\sqrt h L_1\Sigma\)，故
\[
|\operatorname{Var}(Y_h)-h\Gamma^a_\phi|
\le 2L_1\Sigma C_\zeta h^{3/2}+C_\zeta^2h^2.
\]
于是
\[
\left|\frac{\operatorname{Var}(Y_h)}h-\Gamma^a_\phi\right|
\le C_v\sqrt h .
\tag{23}
\]

### G⁺ 的生成元

函数 \(u\mapsto\sqrt{1+u}\) 在 \(u\ge0\) 上的 Lipschitz 常数为 \(1/2\)。由 (4)、(22)、(23)，
\[
\left|
\frac{G^0_{h,\beta}(Y_h)-\phi(x)}h
-\left[\mathcal L^a\phi
-\beta\{\sqrt{1+\Gamma^a_\phi}-1\}\right]
\right|
\le(C_\mu+\tfrac12\overline\beta C_v)\sqrt h.
\tag{24}
\]
若 \(A=\overline\beta L_1\Sigma>0\)，再加 (18) 得到
\[
\boxed{
\begin{aligned}
&\left|
\frac{G^+_{h,\beta}(Y_h)-\phi(x)}h
-\mathcal L^a\phi+\beta\{\sqrt{1+\Gamma^a_\phi}-1\}
\right|\\
&\qquad\le
(C_\mu+\tfrac12\overline\beta C_v)\sqrt h
+\frac{\overline\beta D^2\,2^{m/2}}h
e^{-1/(16A^2h)} ,
\qquad 0<h\le h_0 .
\end{aligned}}
\tag{25}
\]
退化情况的指数项按上一节直接置零，而不是计算一个未定义分母。

**定理。** 在 (12)、(13)、(19) 的条件下，统一于所考察的状态和动作，
\[
\boxed{\quad
\frac{G^+_{h,\beta}(\phi(X_h^{x,a}))-\phi(x)}h
\longrightarrow
\mathcal L^a\phi(x)
-\beta(x,a)\{\sqrt{1+|\sigma(x,a)^\top\nabla\phi(x)|^2}-1\}.
\quad}
\tag{26}
\]
一般非退化分支具有 (25) 的明确余项；其量级为 \(O(\sqrt h)\)。\(\beta=0\) 时只是期望的 Euler 一致性。这个结论不要求 signed 闭式在整值盒上保持单调。

这是测试函数的一步一致性，不是已求得 PDE 解、离散最优值已收敛，或已训练某个最优神经控制器的声明。

## 5. 折扣、运行费用与动作 sup

本节明确选择一个新的有限步合同：
\[
T_h^a\phi(x)=\gamma_h
\{G^+_{h,\beta(x,a)}(\phi(X_h^{x,a}))-h c(x,a)\},
\qquad
\gamma_h=(1+\rho h)^{-1},\quad \rho\ge0 .
\tag{27}
\]
这里 \(c\) 是实际运行的效用费用率，有统一有限界；若同时还消耗物理资源，资源扣减须另进入状态。有限步将费用置于折扣内或外是两种合同，不能在实际结果中互换；本稿固定 (27)。

有精确恒等式
\[
\frac{T_h^a\phi-\phi}h
=\frac{[G^+_{h,\beta}(\phi(X_h))-\phi]/h-c-\rho\phi}
{1+\rho h}.
\tag{28}
\]
因此 (26) 给出
\[
\mathcal H^a[\phi]
=\mathcal L^a\phi-c-\rho\phi
-\beta\{\sqrt{1+|\sigma^\top\nabla\phi|^2}-1\}.
\tag{29}
\]
\(G^+\) 的 (6)–(7) 还给
\(\|T_h^av-T_h^aw\|_\infty\le\gamma_h\|v-w\|_\infty\)，无额外值盒约束。这里只比较同一合法动作、同一名义转移、费用及风险参数；不能让它们随被比较的数值数组任意改变。

若 \(A(x)\) 为有限非空集合，或为紧集且系数关于动作连续，并且上述余项对动作一致，则
\[
\frac{\sup_{a\in A(x)}T_h^a\phi(x)-\phi(x)}h
\longrightarrow\sup_{a\in A(x)}\mathcal H^a[\phi](x).
\tag{30}
\]
证明是 \(|\sup f-\sup g|\le\sup|f-g|\)。紧性与连续性可保证局部动作最大值取得；推广为过程策略还要另核可测选择、状态约束和模型适定性。

旧 portfolio V2 还含独立的 \(h_\delta^{-1}\) 与 \(\lambda\log\cosh\)。当 \(\lambda=0\) 时它的逆恰是本节折扣；\(\lambda>0\) 的有限步算子与 (27) 不同。可另按旧稿的逆函数展开加入 \(-\lambda\log\cosh\phi\)，但本稿没有默默混入该项或把两种 profile 认作同一实际。

## 6. 极限风险的精确鲁棒漂移表示

对 \(z\in\mathbb R^m\)、\(\beta\ge0\)，
\[
\boxed{\quad
-\beta\{\sqrt{1+|z|^2}-1\}
=\inf_{|\eta|\le\beta}
\{\eta\cdot z+\beta-\sqrt{\beta^2-|\eta|^2}\}.
\quad}
\tag{31}
\]
若 \(\beta>0\)，最小点为
\[
\eta^*=-\frac{\beta z}{\sqrt{1+|z|^2}},
\tag{32}
\]
位于球内；\(\beta=0\) 时唯一可行点为 \(\eta=0\)，两边均为零。

证明：\((\eta,-\sqrt{\beta^2-|\eta|^2})\) 的欧氏长度等于 \(\beta\)。它与 \((z,1)\) 的内积不小于 \(-\beta\sqrt{1+|z|^2}\)。加上 \(\beta\) 得下界，而 (32) 使其取得。球边界上的平方根为零，仍属于明确的可行集合，不需要加 epsilon。

取 \(z=\sigma^\top\nabla\phi\)，(29) 因此等于
\[
\inf_{|\eta|\le\beta}\left\{
(b+\sigma\eta)\cdot\nabla\phi+
\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2\phi)
-c-\rho\phi+\beta-\sqrt{\beta^2-|\eta|^2}
\right\}.
\tag{33}
\]
这把有限步全概率约束 \(G^+\) 的一致性极限接到了一个**有界漂移扰动**的局部 Hamiltonian。控制方的顺序是先选 \(a\)，再对同一个 \(a\) 的扰动取 inf，即 \(\sup_a\inf_\eta\)。本文没有交换 sup/inf；没有证明动态博弈值存在、给出全路径测度变换、BSDE 解或 saddle policy。那些结论需要独立条件和证明。

### 与真正的同时输出组合相接

例如在财富／资源标量 \(w\) 的局部模型中，共同 Brownian 驱动的份额 \(\pi\) 给出
\[
b(w,\pi)=w(r+\pi^\top b_0),\qquad
\sigma(w,\pi)=w\pi^\top C^{1/2},\quad C\succeq0 .
\]
则该局部 Hamiltonian 的控制部分保留
\[
w\phi_w\,\pi^\top b_0
+\tfrac12w^2\phi_{ww}\,\pi^\top C\pi
-c(w,\pi)
-\beta\{\sqrt{1+w^2\phi_w^2\,\pi^\top C\pi}-1\}.
\tag{34}
\]
这里同一共同噪声产生完整协方差 \(C\)，不是抽签选择单个 kernel。Itô 二阶项没有被删掉。此处的份额凹性子命题另要求：**在固定状态上 \(\beta\ge0\) 不随 \(\pi\) 变化**。在这个条件下，若 \(\phi_{ww}\le0\)、费用关于 \(\pi\) 凸、份额域非空紧凸，则固定状态的目标是凹且在连续条件下取得最大值；退化情形不保证唯一。

这个额外条件不能从前文允许的 \(\beta(x,a)\) 自动得到。反例取 \(w=1,\phi_w=1,\phi_{ww}=0,C=1\)、drift 和费用均为零、\(\pi\in[0,1]\)、\(\beta(\pi)=1-\pi\)。控制目标为
\[
F(\pi)=-(1-\pi)\{\sqrt{1+\pi^2}-1\}.
\]
它满足 \(F(0)=F(1)=0\)，而 \(F(1/2)=-\tfrac12(\sqrt{5/4}-1)<0\)，违反凹函数的中点不等式。所需 \(\phi\) 可取在 \(w=1\) 邻域线性、以光滑紧支撑截断延拓的有界 C³ 函数。因此本例不依赖越出前文测试函数类。此限制只修正份额凹性子命题；(26) 的有界 \(\beta(x,a)\) 一致性以及逐动作 (31)–(33) 不变。

旧 279e 正文中闭式 Merton 子问题额外要求价值生成元的相关部分对份额仿射。式 (34) 的一般二次 Itô 项不能直接套入那个闭式。本稿不重复推导旧解析式，更不以一个局部份额最优点声称网络参数已全局最优。

乘法财富系数通常不在整个无界状态域上有界；(26) 对它的应用限于满足统一界的局部状态／控制集合，或明确且另行审阅的截断／边界方案。不能把此处的局部测试函数论证扩成无界财富问题的完整验证定理。

## 7. 有限 fuel 的 Stop／Reset：条件 QVI 一致性

本节只给同一算子族的**测试函数／障碍一致性**。取 fuel \(k=0,\ldots,K\)，其中 \(K\) 为固定有限整数。状态还须包含影响合法动作、现金、已付费用、持久输出及未来条件 law 的全部信息；encoder 本身不保证充分性。

Flow 消耗时间 \(h\)，采用 (27)。Stop 的收益为 \(g_k(t,x)\)。允许的即时 Reset 标签 \(\zeta\) 取有限集合或具有足够连续性的紧集合，且
\[
k\mapsto k-d_\zeta,\qquad d_\zeta\in\{1,\ldots,k\},
\]
\[
(\mathcal M_k V)(t,x)
=\sup_{\zeta}\{V_{k-d_\zeta}(t,\Gamma_\zeta(t,x))-C_\zeta(t,x)\}.
\tag{35}
\]
费用 \(C_\zeta\) 是有限、非负、与 \(h\) 无关的真实一次费；没有 Flow 时间的 Reset 不额外乘 \(\gamma_h\) 或另插入 \(G^+\)。随机 Reset、耗时 Reset 或带随机费用的联合 law 是其他合同，不能用 (35) 冒认。无 Reset 选项时省去此障碍项，不使用未定义的空最大值。

在 \(t<T\)，形式上的有限步 Bellman 方程为
\[
V_{h,k}(t,x)=\max\left\{
g_k(t,x),\ \mathcal M_k V_h(t,x),\
\sup_a T_h^a[V_{h,k}(t+h,\cdot)](x)
\right\}.
\tag{36}
\]
Fuel 严格下降限制了任一路径至多 \(K\) 次即时 Reset；没有仅靠正费用猜测“不会有无限瞬时循环”。

对光滑测试族 \(\varphi_0,\ldots,\varphi_K\)，假设其空间 C³ 界统一，\(\partial_t\varphi_k\) 与 \(\nabla_x\varphi_k\) 在完整测试函数定义域有界且一致连续，转移与动作条件满足前文。将 \(\phi\) 换成 \(\varphi_k(t+h,\cdot)\) 后，均值项额外给 \(\partial_t\varphi_k\)，而 \(\sigma^\top\nabla\varphi_k(t+h)\to\sigma^\top\nabla\varphi_k(t)\)。因而 (36) 的相等解方程可写成的残差
\[
\mathcal F_h[\varphi]_k
=\min\left\{
\varphi_k-g_k,\ \varphi_k-\mathcal M_k\varphi,\
\frac{\varphi_k-\sup_a T_h^a[\varphi_k(t+h)]}{h}
\right\}
\tag{37}
\]
在测试函数上趋于
\[
\boxed{\quad
\min\left\{
\varphi_k-g_k,\ \varphi_k-\mathcal M_k\varphi,\
-\partial_t\varphi_k-\sup_a\mathcal H^a[\varphi_k]
\right\}.
\quad}
\tag{38}
\]
(37) 将 Flow 差除以正数 \(h\)，不会改变原离散方程的零点与逐项非负条件。Reset 项使用相同当前时点、真实映射与固定费用，故该项不是小步长 Taylor 近似。只要其所列 sup 有定义，min/sup 的有限误差比较完成 (38) 的一致性证明。

状态／资源边界、动作集变化点和可预测 first-passage 触界需要其自己的传递条件；Gaussian 在边界外的落点不能被未声明的裁剪消失。上述局部论证不替代这些条件，也不自动提供 viscosity 比较原则、PDE 存在唯一性或 \(V_h\) 的收敛。

### 固定启动费与终点不能被悄悄改变

一次启动费 \(\kappa>0\) 若保留在每步 Flow 内而每 \(h\) 又收一次，除以 \(h\) 后会产生 \(-\kappa/h\)；改成 \(h\kappa\) 则改变了问题。正确做法是保留已激活状态及明确的 activation／impulse／有限 fuel 分支，或保留其真实耗时，而不是把固定费用改写成运行率。

若合同规定在 \(T\) 禁止 Reset，而 \(t<T\) 允许 Reset 后立即 Stop，则未必有 \(V(T-)=g_T\)。例如某状态的 \(g_T=0\)，Reset 后状态的 \(g_T=2\)，固定 Reset 费为 1，则 \(t<T\) 的该策略可得到接近 1，而 \(T\) 的值仍是 0。需要相容条件或另定左极限递归包络，不能仅凭“terminal reset 禁用”声明终值连续或一致收敛。本稿保留这个边界。

## 8. 必须保留的反例：局部前两矩不够

Gaussian／小幅扩散条件有实质作用。仅有 \(EY_h=\phi+hL+o(h)\)、\(\operatorname{Var}(Y_h)=h\Gamma+o(h)\)，不足以把 signed 一致性自动转给 \(G^+\)。

取两原子名义律
\[
P(Y_h=1)=h,\qquad P(Y_h=0)=1-h,\qquad
0<h\le1/4,\qquad\beta=2 .
\tag{39}
\]
它满足 \(EY_h=h\)、\(\operatorname{Var}(Y_h)=h(1-h)\)，但稀有跳变的幅度不随 \(h\) 缩小。signed 值为
\[
G^0_h/h=3-2\sqrt{2-h}.
\tag{40}
\]

令 \(z\) 是调整后赋予高值原子的概率质量。则
\[
E(q-1)^2=\frac{(z-h)^2}{h(1-h)},\qquad
\tau_{\max}(z)
=\sqrt{4-\frac{(z-h)^2}{h^2(1-h)}},
\]
且目标是
\[
J_h(z)=z+h\{2-\tau_{\max}(z)\}
\tag{41}
\]
在其合法区间与 \(0\le z\le1\) 上的最小值。\(z=0\) 可行；\(J_h\) 为凸函数，并且
\[
J_h'(0+)=1-\frac1{(1-h)\sqrt{4-1/(1-h)}}>0
\quad(0<h\le1/4).
\]
例如平方比较的差为 \(2-7h+4h^2>0\)，故此符号不依赖数值求根。于是最小值在 \(z=0\)：
\[
G^+_h/h=2-\sqrt{4-\frac1{1-h}} .
\tag{42}
\]
因此
\[
\lim_{h\downarrow0}\frac{G^+_h-G^0_h}h
=2\sqrt2-\sqrt3-1>0.
\tag{43}
\]
最后的严格正性等价于 \(2>\sqrt3\)，可直接平方核验。

这里 \(\beta\,\operatorname{osc}(Y_h)=2>1\)，没有违反旧稿的盒内合法结论。它说明：在有有限强度大跳变、某些 Reset 或其他 \(O(h)\) 罕见大输出的模型中，概率约束可能修改一阶生成元。不得仅根据 \(\Gamma\) 或平均事件数，把本稿 Gaussian 指数尾结论搬过去。对那类系统应重新推导其受约束跳变算子。

## 9. 可以声称什么，实施仍缺什么

本稿已给出的数学结论是：

1. 原 finite-h 概率约束的自然 L² 密度扩展；signed 闭式与 \(\beta=0\) 分支。
2. 同 \(\tau\) 正部归一保预算，精确系数 1 的振幅差界。
3. 固定有界参数下 Gaussian Euler 的统一指数小约束代价。
4. C³ 测试函数的显式局部余项，故 G⁺ 与 G⁰ 有相同的平方根扩散生成元。
5. 规定折扣／运行费用位置后的动作 sup 一致性、精确有界漂移对偶，以及有限 fuel Stop／Reset 的条件障碍一致性。
6. 局部矩条件不能替代小幅／Gaussian 尾条件的明确反例。

这些结论没有声称：

- 原 DS、finite-support fixtures 或 128 个固定终端样本已经是 Gaussian Euler 的真实条件 law；
- 固定名义初始 \(\mu\) 或终端 law 可重标为任意小 \(h\)；固定初始聚合必须保留自身风险时标；
- encoder 自动给出 Markov 充分状态，或已经识别自然总体的 drift、diffusion、联合协方差；
- 任意 HCSN first-passage／Reset 具有本文的可积性、边界和时间尺度；
- PDE／BSDE 存在唯一、整体离散最优值收敛、神经参数全局最优、泛化或实际性能；
- clipped density 已是精确最优 q，或高精度浮点差就是严格误差上界。

若要把此证明接入后续可运行 profile，至少应预先固定并保存：

| 项目 | 必需的明确对象 |
|---|---|
| 算子身份 | 式 (1)–(2) 的 scaled-h G⁺；不能与未缩放风险或隐式 logcosh profile 混用 |
| 状态与信息 | 包含现金、激活、历史、持久输出和 fuel 的状态；动作在 fresh noise 前确定 |
| 名义律 | 真实使用的共同 Gaussian Euler／其他明确核；有限求积或采样近似另计误差 |
| 系数与测试域 | \(B,\Sigma,\overline\beta,L_1,L_2,L_3,D,m\) 的有效界和适用区域 |
| 费用／时钟 | 运行费 \(hc\)、折扣位置、固定 startup／Reset 费、终点禁令分别登记 |
| 数值误差 | G⁺ 求解、期望／积分、动作搜索及舍入误差分别保全；不能将未知项填零 |
| 局部资格 | 若要依据本稿检验 h→0，一步总近似误差必须为 \(o(h)\)，而不只是固定精度小常数 |
| 完整控制结果 | 另需稳定性、边界处理、比较／验证条件及明确的可部署策略类 |

这些是未来实现的条件，不是本次执行输入或已满足的 root flags。本次没有新运行 profile 派发，也没有生成任何未来 PASS。

## 10. 审阅与保存边界

两份目录的精确 direct tree 原返回，以及七份全文 Git blob 原返回，已合并为
**SOURCE_READS.original.json**：123,761 B，Git blob **05b3b90a00edbec3c4f5932934b8db2689cebe24**，完整 fetch 回读相等。固定主树祖先关系复用本轮已封的全仓增量原始返回 **521f16982ac88115c218bce9b2451ae4f05962b5**；没有追逐后续 main。

§2 的密度引理与 §3 的尾界已获另一代理的纸面窄核；根也给出同一引理的独立窄核。这不计作本文全部正文的独立审阅。本文的完整数学接受状态仍待根另行审定。

所有数学式均为纸面推导；工具仅用于 Git 原文读取、文本与字节元数据、不可变 blob 保存及逐字回读。没有运行候选、求根、积分、矩阵、模型、训练、H 服务或本地程序。旧源码、旧实际、UNKNOWN、FAILED、HOLD 与原部署门均未改写。
