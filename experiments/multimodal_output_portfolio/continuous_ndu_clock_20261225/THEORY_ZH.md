# 连续时间 NDU：决策时钟、全局子值单调性与有界 BSDE

## 0. 本文的状态、对象和来源

本文是独立的纯理论切片。没有运行 LP、网格、原生算子、模型、训练或新数据；末尾的数值例只是尚未冻结的候选设计。本文不修改既有 h=1 profile，也不覆盖原 physical-scaling 文稿。

固定版本的现有加权核为

\[
(1+\rho)w+\kappa w^3
 =(1-p)v_-+pv_+-A\tanh^2\!\left(\sqrt{p(1-p)}(v_+-v_-)\right).
\tag{0.1}
\]

其实现、系数范围、当前确定费用在求根后扣除的约定见固定 Git commit
[4a0aba521262405c5d91f99ee01d14c84868e449](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a0aba521262405c5d91f99ee01d14c84868e449/experiments/multimodal_output_portfolio/weighted_implicit_feedback_20261225/weighted_implicit_feedback.py)
及同目录 THEORY_ZH.md。现有实现使用一个充分的有界子值条件；本文证明，在额外限定概率远离端点时，可以得到对全部实数子值成立的更强结论。**这不是修改该旧 API 的接受域或撤销其既有保守检查。**

本文分别证明：

1. 一个精确定义的离散算子族 \(H_h\) 的全局子值单调性、上确界范数收缩和稳定界。
2. 在中心化扩散增量及共同细化的决策时钟下，对一个半线性 PDE 的一致性。
3. 风险系数 \(A\) 为共同常数时，有界终端条件、非负耗散系数对应的 BSDE 在 \(\mathcal S^\infty\times\mathcal H^2\) 中存在且唯一。
4. 对足够光滑的控制 HJB 候选，在明确可实施的最优选择器假设下成立的条件验证定理。

第 3 项可由指数变换降至 Lipschitz BSDE。基础存在性结果参见 Pardoux 作者讲义 [P, 定理 1.2]；为完整交代这里的构造，本文也给出所需特例的 Picard 证明。一般黏性解比较和离散方案收敛只在明确假设成立时引用 [BS]，不将它们视为已经对当前 400 坐标 Hepta 状态证明。

本文所有等式和不等式针对精确实数模型。它们不是浮点舍入、libm 精度、稀有概率转录或实际 root solver 的误差证明。

## 1. 两个时钟及一个不可省略的缩放区别

### 1.1 物理子步和偏好决策步不是同一个参数

设 \(\delta\) 为物理积分子步，\(\Delta\) 为应用一次递归偏好算子的决策时间。

- 固定 \(\Delta>0\)，只令 \(\delta\downarrow0\)：可以在两个决策时点之间细化物理轨迹，而仍只应用一次既定的 \(H_\Delta\)。此时不应因为物理子步变多，额外重复应用 h=1 偏好核。
- 若物理与决策时钟共同细化为 \(h\downarrow0\)，必须重新声明一族带时间单位的偏好算子和费用。本文研究这一族，而不是把旧 h=1 调用次数任意增加。

反例已经出现在常量子值中：令 \(\kappa=A=r=0,\rho>0\)，终端常量为 \(c\ne0\)。把未缩放的 h=1 根重复 \(N=(T-t)/h\) 次，结果为

\[
c(1+\rho)^{-N}\longrightarrow0\quad(t<T),
\]

并不是终端仍为 \(c\) 的标准连续折现过程。正确使用 \(h\rho\) 时，

\[
c(1+h\rho)^{-N}\longrightarrow c\,e^{-\rho(T-t)}.
\]

因而“物理求解更精细”不能自动推导为“偏好与费用也按原强度多收若干次”。

### 1.2 新算子族的精确定义

给定 \(h>0,\rho,\kappa\ge0,A\ge0,p\in(0,1)\)，记

\[
q=1-p,\quad s=\sqrt{pq},\quad
\Delta v=v_+-v_-,\quad m=qv_-+pv_+,\quad z=s\Delta v.
\]

定义

\[
\Phi_h(w)=w+h\rho w+h\kappa w^3,
\qquad
H_h^p(v_-,v_+)=\Phi_h^{-1}\bigl(m-A\tanh^2z\bigr),
\tag{1.1}
\]

以及含当前运行收益的单步算子

\[
S_h^p(v_-,v_+)=H_h^p(v_-,v_+)+h r.
\tag{1.2}
\]

若 \(r=-c\le0\)，当前确定费用是 \(hc\)，在当前求根后收取；后继子值中的未来费用不得重复扣除。不能因连续一阶极限相同，就把不同有限步费用时点当成逐字同一的旧 profile。

当 \(p=1/2\) 时，(1.1) 正是

\[
w+h\rho w+h\kappa w^3
 =\frac{v_-+v_+}{2}
  -A\tanh^2\!\left(\frac{v_+-v_-}{2}\right).
\tag{1.3}
\]

非均匀概率时，不能继续使用半差代替 \(z=\sqrt{pq}\Delta v\)。后面的全局加权单调性结论依赖此标准化。

在扩散尺度下 \(z=O(\sqrt h)\)，故 \(\tanh^2z=O(h)\)。**\(\rho,\kappa\) 乘 \(h\)，但 (1.1) 中的 \(A\) 不再额外乘 \(h\)。** 若误用 \(hA\tanh^2z\)，该项变成 \(O(h^2)\)，一致性极限中的二次风险项消失。若把 \(z/\sqrt h\) 放入同一个 tanh 而不改整个 driver，也会得到另一个模型。

固定每次控制器开销 \(c_0>0\) 若以频率 \(1/h\) 发生，并不满足有界运行率 \(r\) 的合同；其单位时间成本为 \(c_0/h\)。本文不据此重标旧 19、20、37 等离散工作账本，也不声称连续控制具有免费的无限频率决策。固定调用开销需要保留有限决策时钟、控制调用强度或另立脉冲控制问题。

## 2. 对全部实数子值的单调性与收缩

以下导数固定当前 \(h,\rho,\kappa,A,p\)。若这些系数由当前可见状态产生，结论仍是固定该状态时的局部算子结论；其状态导数必须在完整 VJP 中另行传播。

### 定理 2.1：实根、精确阈值及统一正下界

对任意有限实数 \(v_-,v_+\)，(1.1) 有唯一实根 \(w\)。记

\[
D=1+h\rho+3h\kappa w^2>0,\qquad
g(z)=\tanh z\,\operatorname{sech}^2z.
\]

则

\[
\partial_{v_-}H_h^p=\frac{q+2As\,g(z)}D,\qquad
\partial_{v_+}H_h^p=\frac{p-2As\,g(z)}D.
\tag{2.1}
\]

固定 \(p\in(0,1)\) 时，\(H_h^p\) 在整个 \(\mathbb R^2\) 上逐子值非减，当且仅当

\[
A\le A_{\rm mon}(p)
 :=\frac{3\sqrt3}{4}\sqrt{\frac{\min(p,q)}{\max(p,q)}}.
\tag{2.2}
\]

特别地：

- \(p=1/2\) 的精确全局非减阈值是 \(A\le3\sqrt3/4\)。
- 若 \(p\in[1/16,15/16]\) 且 \(A\le1/4\)，则对全部实数子值有

\[
\partial_{v_-}H_h^p
 \ge \frac{q(1-\sqrt5/3)}D>\frac{q}{4D},\qquad
\partial_{v_+}H_h^p
 \ge \frac{p(1-\sqrt5/3)}D>\frac{p}{4D}.
\tag{2.3}
\]

因此这个概率与系数域中的子值单调性不需要额外的子值盒宽限制。

**证明。** \(\Phi'_h(w)=D\ge1\)，且 \(\Phi_h(w)\to\pm\infty\) 当 \(w\to\pm\infty\)，故其为严格递增满射；隐函数定理给出 (2.1)。

令 \(t=\tanh z\in(-1,1)\)，则 \(|g(z)|=|t|(1-t^2)\)。对 \(t\in[0,1]\)，导数为 \(1-3t^2\)，所以

\[
\sup_{z\in\mathbb R}|g(z)|=\frac{2}{3\sqrt3},
\tag{2.4}
\]

并在有限 \(z\) 的 \(\tanh z=\pm1/\sqrt3\) 处达到。两个分子的最小可能值分别是
\(q-4As/(3\sqrt3)\) 与 \(p-4As/(3\sqrt3)\)。二者非负恰好等价于 (2.2)。反之，若 (2.2) 失败，选择达到相应极值符号的 \(z\)，再取 \(\Delta v=z/s\)，就得到一个负的子值偏导，故不可能全局非减。这也证明阈值的必要性。

在指定概率区间，\(\max(p,q)/\min(p,q)\le15\)。故每个子值权重的最大相对减量至多

\[
\frac{4A}{3\sqrt3}
 \sqrt{\frac{\max(p,q)}{\min(p,q)}}
 \le\frac{\sqrt5}{3}<\frac34.
\]

代回 (2.1) 即得 (2.3)。最后一个严格不等式仅用
\(5<81/16\)，并非浮点近似。证毕。

端点 \(p=0,1\) 可以作为单一真实分支的另外合同：活跃子值进入确定性 \(\Phi_h^{-1}\)，其导数为 \(1/D\)。这个扩展不构造不可能分支的后验或子值，也不自动定义其概率偏导。

### 定理 2.2：上确界范数收缩和稳定性

在定理 2.1 的非减域内，

\[
\partial_{v_-}H_h^p+\partial_{v_+}H_h^p=\frac1D
 \le\frac1{1+h\rho}.
\tag{2.5}
\]

于是任意 \(v,\widetilde v\in\mathbb R^2\) 满足

\[
|H_h^p(v)-H_h^p(\widetilde v)|
 \le\frac{\|v-\widetilde v\|_\infty}{1+h\rho}.
\tag{2.6}
\]

若所有节点的 \(\rho\ge\rho_0\ge0\)，统一因子为
\((1+h\rho_0)^{-1}\)。只有 \(\rho_0>0\) 时这是严格收缩；\(\rho_0=0\) 时只保证非扩张。

若终端值满足 \(|g|\le G\)，每步 \(|r|\le R\)，总时长为 \(T\)，则后向递归解满足

\[
|Y_n|\le G+R(T-t_n).
\tag{2.7}
\]

同样结论适用于每步对同一合法动作集取上确界，或对若干具有相同界的算子作凸组合。

**证明。** 沿 \(v\) 与 \(\widetilde v\) 之间线段积分 (2.1)，利用两导数非负和 (2.5)，得到 (2.6)。对常量 \(c\)，风险项为零且
\(H_h^p(c,c)=\Phi_h^{-1}(c)\)。当 \(c\ge0\) 时该根位于 \([0,c]\)；当 \(c\le0\) 时位于 \([c,0]\)。若两子值均在 \([-M,M]\)，单调性给出
\(-M\le H_h^p(v_-,v_+)\le M\)。加上 \(hr\) 后绝对值至多 \(M+hR\)，从终端逐层归纳即得 (2.7)。上确界和凸组合保留同一个上下界；不同函数在同一动作集上取上确界还保留共同的 Lipschitz 因子。证毕。

这不把“收益率有界”解释成已测得的实际计算成本，也不允许在两个被比较函数之间更换合法动作集。

### 2.3 概率导数与系数导数仍有各自的范围条件

在 \(0<p<1\) 且固定两个真实子值时，

\[
\partial_pH_h^p
 =\frac{\Delta v-
 A\frac{1-2p}{\sqrt{pq}}\Delta v\,
 g(\sqrt{pq}\Delta v)}D.
\tag{2.8}
\]

等价形式为

\[
\partial_pH_h^p
 =\frac{\Delta v-A(1-2p)(\Delta v)^2
       \frac{\tanh z}{z}\operatorname{sech}^2z}{D},
\tag{2.9}
\]

其中 \(\tanh z/z\) 在零处取连续延拓 1。后式与现有加权核的代数形式一致。

若 \(p\in[\varepsilon,1-\varepsilon]\) 且 \(|\Delta v|\le L_v\)，则

\[
|\partial_pH_h^p|
 \le\frac{L_v}{D}
 \left[1+\frac{2A}{3\sqrt3}
 \frac{1-2\varepsilon}{\sqrt{\varepsilon(1-\varepsilon)}}\right].
\tag{2.10}
\]

全局子值单调性并不给出与子值跨度无关的概率敏感度：例如
\(\rho=\kappa=A=0\) 时 \(\partial_pH=\Delta v\)。即使固定正的 \(\rho,\kappa,A\)，取 \(p=1/2\)、\(v_\pm=\pm L/2\)，\(w\) 与 \(D\) 仍在固定有界区间，而 (2.8) 的分子为 \(L\)，因此概率偏导仍可无界。概率/条件律误差传播必须保留值域或其他真实增长界，不能仅用 (2.3) 替代。

新时间族的系数偏导为

\[
\partial_\rho H_h=-\frac{hw}{D},\qquad
\partial_\kappa H_h=-\frac{hw^3}{D},\qquad
\partial_A H_h=-\frac{\tanh^2z}{D}.
\tag{2.11}
\]

这再次显示 \(\rho,\kappa\) 和 \(A\) 的不同缩放。当前状态驱动的系数、真实事件概率、后验及物理状态链都要分别回传；这里只证明局部核导数，不把它冒称完整全模态训练梯度。


## 3. 扩散一致性：风险项为什么已经是一阶时间量

### 3.1 一个 Brownian 方向

设状态 \(x\in\mathbb T^d\)，或在局部一致性论证中 \(x\in\mathbb R^d\)。这里先取一个 Brownian 方向，即 \(\sigma(t,x,a)\in\mathbb R^d\)。动作 \(a\) 及当前系数在单步内固定。

当 \(p=1/2\) 时用

\[
x_\pm=x+h b(t,x,a)\pm\sqrt h\,\sigma(t,x,a).
\tag{3.1}
\]

一般 \(p\in[\varepsilon,1-\varepsilon]\) 时，一个相容的中心化选择是

\[
\xi_-=-\sqrt{\frac{hp}{q}},\quad
\xi_+= \sqrt{\frac{hq}{p}},\qquad
x_\pm=x+hb+\sigma\xi_\pm.
\tag{3.2}
\]

它满足 \(q\xi_-+p\xi_+=0\)、\(q\xi_-^2+p\xi_+^2=h\)。
如果把不等权重直接放在未中心化的 \(\pm\sqrt h\) 上，均值通常含
\((2p-1)\sqrt h\) 项；除非另有明确的概率缩放，这不是下面的有限漂移扩散。

定义测试函数算子

\[
\mathcal S_h^a[\phi](t,x)
 := H_h^p\bigl(\phi(t+h,x_-),\phi(t+h,x_+)\bigr)+h r(t,x,a).
\]

### 定理 3.1：局部一致性

设 \(b,\sigma,\rho,\kappa,r\) 在考虑的集合上有界，\(\rho,\kappa\ge0\)，\(p\) 具有上述统一端点间隔；测试函数 \(\phi\) 为 \(C^{1,2}\)，其有关导数在该集合邻域一致连续。\(A\) 在本定理中可以是固定当前点的有界系数。则

\[
\frac{\mathcal S_h^a[\phi](t,x)-\phi(t,x)}h
 \longrightarrow
 \phi_t+\mathcal L^a\phi+r-\rho\phi-\kappa\phi^3
 -A|\sigma^\top\nabla\phi|^2,
\tag{3.3}
\]

其中

\[
\mathcal L^a\phi
 =b\cdot\nabla\phi+\tfrac12\sigma\sigma^\top:D^2\phi.
\]

若上述正则性和界对动作统一，则收敛对动作统一。因而对同一紧动作集取上确界的格式一致于

\[
v_t+\sup_{a\in\mathcal A}
 \left\{\mathcal L^a v+r^a-\rho^a v-\kappa^a v^3
 -A^a|(\sigma^a)^\top\nabla v|^2\right\}=0.
\tag{3.4}
\]

**证明。** 在 (3.2) 的精确一、二阶矩下，Taylor 展开给出

\[
m=\phi+h(\phi_t+\mathcal L^a\phi)+o(h),\qquad
z=\sqrt{pq}\,[\phi(t+h,x_+)-\phi(t+h,x_-)]
 =\sqrt h\,\sigma^\top\nabla\phi+o(\sqrt h).
\]

由于 \(\tanh^2z=z^2+o(z^2)\)，

\[
m-A\tanh^2z
 =\phi+h(\phi_t+\mathcal L^a\phi
             -A|\sigma^\top\nabla\phi|^2)+o(h).
\]

同时 \(\Phi_h(\phi)=\phi+h\rho\phi+h\kappa\phi^3\)。
以 \(w=H_h^p\) 表示根，精确因式分解为

\[
(w-\phi)
 [1+h\rho+h\kappa(w^2+w\phi+\phi^2)]
 =m-A\tanh^2z-\Phi_h(\phi).
\tag{3.5}
\]

右侧为 \(O(h)\)，左侧括号至少为 1，因为
\(w^2+w\phi+\phi^2\ge0\)。于是 \(w-\phi=O(h)\)，括号为 \(1+O(h)\)，从而
\((w-\phi)/h\) 收敛至 (3.3) 中除 \(r\) 外的表达式。加上 \(hr\) 得结论。
动作一致性成立时，统一的 \(o(h)\) 余项在取上确界后仍为 \(o(h)\)，即得 (3.4)。证毕。

这个一致性证明本身不要求 \(A\) 为共同常数；后面的指数变换与完整 BSDE/HJB 验证定理则需要该更强条件。不要混淆两者的适用范围。

### 3.2 多 Brownian 方向必须有相应的数值设计

一对正负空间点只能直接产生秩至多一的扩散协方差。不能把该二点格式直接称为任意矩阵 \(\sigma\in\mathbb R^{d\times m}\) 的格式。

一个可行的纯数学扩展是对每一列 \(\sigma_j\) 使用

\[
v_{j,\pm}=\phi(t+h,x+hb\pm\sqrt{mh}\,\sigma_j),\qquad
\mathcal S_h[\phi]
 =hr+\frac1m\sum_{j=1}^m H_h^{1/2}(v_{j,-},v_{j,+}).
\tag{3.6}
\]

对第 \(j\) 对，二阶空间项为
\(mh\,\sigma_j\sigma_j^\top:D^2\phi/2\)，风险项为
\(Amh\,|\sigma_j^\top\nabla\phi|^2\)；对 \(j\) 平均后分别得到
\(h\sigma\sigma^\top:D^2\phi/2\) 与
\(Ah|\sigma^\top\nabla\phi|^2\)。每对根中的反应项仍只在平均意义下贡献
\(-h\rho\phi-h\kappa\phi^3\)。故 (3.6) 一致于相应的多维 PDE，也保留定理 2.2 的共同单调性和收缩界。

(3.6) 是明确的新离散族，不声称是现有 QVI 二创新实现的逐字重写。其模拟成本、动作可实施性和实际噪声语义均需单独注册。

### 3.3 空间插值和一般收敛仍须有正确前提

若 \(x_\pm\) 不落在空间网格上，使用非负权重插值可以保留单调性；但一致性还要求该插值对光滑测试函数造成的单步误差为 \(o(h)\)，或把其真实领先误差纳入极限生成元。不能仅凭插值误差为 \(O(\Delta x^2)\)，就在 \(h=\Delta x^2\) 时自动把它除以 \(h\) 后丢掉。

在满足终端一致性、离散解存在、统一稳定性、整体格式单调性与一致性，并且**极限边值问题确有适用的比较原理**时，可以按 Barles–Souganidis [BS] 的框架推断离散解收敛到唯一连续黏性解。本文没有把这个条件式推论替换成对一般可变风险、跳跃、reset 或年龄状态的比较定理，也没有从局部 Taylor 展开直接宣称全局收敛。

## 4. 有界 BSDE 的完整构造

### 4.1 过滤、系数和解空间

在有限时域 \([0,T]\) 上，给定满足通常条件的过滤概率空间和 \(m\) 维 Brownian motion \(W\)。**假设该过滤具有相对于 \(W\) 的平方可积 martingale representation property。** 完备增广的 Brownian 自然过滤是一个充分例子；若另有初始信息，也必须明确保留相应表示假设。

给定：

\[
|\xi|\le G,\qquad |r_t|\le R,\qquad
0\le\rho_t\le\overline\rho,\qquad
0\le\kappa_t\le\overline\kappa,
\tag{4.1}
\]

其中 \(\xi\) 为 \(\mathcal F_T\)-可测，系数为渐进可测，界均为确定有限常数。风险系数 \(A\ge0\) 是固定常数，不随 \(t,x,a\) 或样本路径改变。

研究

\[
Y_t=\xi+\int_t^T
 \bigl(r_s-\rho_sY_s-\kappa_sY_s^3-A|Z_s|^2\bigr)\,ds
 -\int_t^T Z_s\,dW_s.
\tag{4.2}
\]

\(\mathcal S^\infty\) 指连续适应过程的本质一致有界空间；
\(\mathcal H^2\) 指渐进可测 \(Z\) 且
\(E\int_0^T|Z_s|^2ds<\infty\)。所有不可区分性和唯一性均按这些空间的通常约定。

未知隐藏目标不能在未揭示时被擅自加入可见过滤。若终端评分依赖一个额外、尚未被 Brownian 过滤表示的随机变量，必须另行声明可见终端条件、条件目标律或额外 martingale 项；不能直接援引 (4.2) 的表示假设。本文没有证明真实 posterior 已学得。

### 引理 4.1：本文所需的 Lipschitz BSDE 特例

设 \(\zeta\in L^2(\mathcal F_T)\)，\(F(t,u)\) 渐进可测、对 \(u\) 具有统一 Lipschitz 常数 \(L\)，且
\(E\int_0^T|F(t,0)|^2dt<\infty\)。则

\[
U_t=\zeta+\int_t^T F(s,U_s)\,ds-\int_t^T V_s\,dW_s
\tag{4.3}
\]

存在唯一 \((U,V)\in\mathcal S^2\times\mathcal H^2\)。

**证明。** 给定 \(u\in\mathcal H^2\)，令

\[
X=\zeta+\int_0^T F(s,u_s)\,ds,\quad M_t=E[X\mid\mathcal F_t].
\]

\(X\in L^2\)。由表示假设，存在唯一 \(V\in\mathcal H^2\) 使
\(M_t=M_0+\int_0^tV_s\,dW_s\)。设
\(U_t=M_t-\int_0^tF(s,u_s)\,ds\)，则得到以 \(u\) 为输入的映射
\(\mathcal T:u\mapsto U\)，且 \(U\in\mathcal S^2\)。

对两个输入的差，终端差为零。Itô 公式和
\(2ab\le(\lambda/2)a^2+(2/\lambda)b^2\) 给出

\[
\frac\lambda2 E\int_0^T e^{\lambda s}|\delta U_s|^2ds
 +E\int_0^T e^{\lambda s}|\delta V_s|^2ds
 \le\frac{2L^2}{\lambda}
 E\int_0^T e^{\lambda s}|\delta u_s|^2ds.
\]

取 \(\lambda>2L\)，\(\mathcal T\) 在带权 \(\mathcal H^2\) 中为严格收缩。固定点给出解。鞅最大不等式及 \(F(s,U_s)\in\mathcal H^2\) 给出其 \(\mathcal S^2\) 性质；同一估计给出唯一的 \(U\)，再由鞅表示或二次变差得到唯一的 \(V\)。这是 [P, 定理 1.2] 的一个不依赖 \(V\) 的特例。证毕。

### 引理 4.2：沿过程的标量比较

若两个 \(\mathcal S^2\times\mathcal H^2\) 过程的差满足

\[
D_t=D_T+\int_t^T(a_sD_s+d_s)\,ds-\int_t^T N_s\,dW_s,
\tag{4.4}
\]

其中 \(a\) 有界，\(D_T\ge0,d_s\ge0\)，且各项满足上述平方可积条件，则 \(D_t\ge0\) 几乎处处。

**证明。** 乘以 \(\exp(\int_0^t a_sds)\) 并使用 Itô 乘积公式。该因子及其逆在有限时域有界，相关随机积分是真鞅，故

\[
D_t=E_t\!\left[
 e^{\int_t^T a_sds}D_T+
 \int_t^T e^{\int_t^s a_\ell d\ell}d_s\,ds
 \right]\ge0.
\tag{4.5}
\]

Lipschitz 函数的差可以写成有界斜率 \(a_s\) 乘过程差，因此只需在被比较过程处验证 driver 的顺序。本文后续不需要借用未说明条件的一般二次 BSDE 比较定理。证毕。

### 定理 4.3：共同常数 \(A>0\) 的存在、统一有界与唯一性

在 (4.1) 和上述过滤假设下，(4.2) 在
\(\mathcal S^\infty\times\mathcal H^2\) 中存在唯一解，并满足

\[
|Y_t|\le M(t):=G+R(T-t).
\tag{4.6}
\]

**第一步：精确指数变换。** 设 \(\beta=2A>0\)，并暂形式定义

\[
U=e^{-\beta Y},\qquad V=-\beta UZ.
\tag{4.7}
\]

由 \(dY=-f\,dt+Z\,dW\) 和 Itô 公式，

\[
dU=\beta U(r-\rho Y-\kappa Y^3)\,dt
 +\bigl(-\beta A+\tfrac12\beta^2\bigr)U|Z|^2dt
 -\beta UZ\,dW.
\]

二次项因 \(\beta=2A\) 恰好消失。代入 \(Y=-\log U/\beta\)，得到

\[
U_t=e^{-\beta\xi}+\int_t^T F(s,U_s)\,ds
 -\int_t^T V_s\,dW_s,
\tag{4.8}
\]

\[
F(t,u)=-\rho_tu\log u
       -\frac{\kappa_t}{\beta^2}u(\log u)^3
       -\beta r_tu,\qquad u>0.
\tag{4.9}
\]

注意三个负号；\(F\) 没有 \(V\) 依赖。

**第二步：先构造一个全局 Lipschitz 问题。** 记
\(M_0=G+RT\)，
\(J=[e^{-\beta M_0},e^{\beta M_0}]\)，令 \(\Pi_J\) 为投影到该闭区间。
定义 \(F^J(t,u)=F(t,\Pi_Ju)\)。

对 \(u\in J\)，

\[
F_u=-\rho_t(1+\log u)
-\frac{\kappa_t}{\beta^2}
 [(\log u)^3+3(\log u)^2]-\beta r_t
\tag{4.10}
\]

有统一确定上界。因投影为 1-Lipschitz，\(F^J\) 对全部实数为全局 Lipschitz；
\(F^J(t,0)\) 也有界。终端 \(e^{-\beta\xi}\) 有界。引理 4.1 给出
\((U,V)\in\mathcal S^2\times\mathcal H^2\)。

**第三步：证明投影实际不生效。** 令

\[
\ell(t)=e^{-\beta M(t)},\qquad Q(t)=e^{\beta M(t)}.
\]

它们处于 \(J\) 内，且
\(\ell'(t)=\beta R\ell(t)\)、\(Q'(t)=-\beta RQ(t)\)。
作为 BSDE 中零噪声过程，其 driver 分别为
\(-\beta R\ell\) 和 \(+\beta RQ\)。由 \(\rho,\kappa,M\ge0\)、\(|r|\le R\)，

\[
F(t,\ell)=\beta\ell(\rho_tM+\kappa_tM^3-r_t)
 \ge-\beta R\ell,
\tag{4.11}
\]

\[
F(t,Q)=-\beta Q(\rho_tM+\kappa_tM^3+r_t)
 \le\beta RQ.
\tag{4.12}
\]

终端满足
\(\ell(T)\le e^{-\beta\xi}\le Q(T)\)。
对 \(U-\ell\) 线性化 \(F^J(t,U)-F^J(t,\ell)\)，其额外 driver 为
\(F^J(t,\ell)+\beta R\ell\ge0\)；引理 4.2 给出 \(U\ge\ell\)。
同理对 \(Q-U\)，额外 driver 为
\(\beta RQ-F^J(t,Q)\ge0\)，得到 \(U\le Q\)。
所以

\[
0<e^{-\beta M_0}\le\ell(t)\le U_t\le Q(t)\le e^{\beta M_0}.
\tag{4.13}
\]

投影对所构造的过程恒等，(4.8) 是原未截断方程。

**第四步：逆变换的可积性和方程。** 定义

\[
Y_t=-\frac{\log U_t}{\beta},\qquad
Z_t=-\frac{V_t}{\beta U_t}.
\]

(4.13) 直接给出 (4.6)，且

\[
E\int_0^T|Z_t|^2dt
 \le \frac{e^{2\beta M_0}}{\beta^2}
 E\int_0^T|V_t|^2dt<\infty.
\tag{4.14}
\]

在正的紧区间上对 \(-\log u/\beta\) 应用 Itô 公式，漂移恰为
\(-r+\rho Y+\kappa Y^3+A|Z|^2\)，故恢复 (4.2)。有界 \(Y\) 与
\(Z\in\mathcal H^2\) 也保证原 generator 的时间积分可积。

**第五步：在整个声明解类中唯一。** 任取另一个
\((\widetilde Y,\widetilde Z)\in\mathcal S^\infty\times\mathcal H^2\) 解。
其指数变换为正、有界、离零有确定距离，且
\(\widetilde V=-\beta e^{-\beta\widetilde Y}\widetilde Z\in\mathcal H^2\)。
选择一个正紧区间同时包含 \(U\) 与 \(\widetilde U\) 的值域；两者均满足相同的、在此区间外投影后的全局 Lipschitz BSDE。引理 4.1 的唯一性给出
\(U=\widetilde U,V=\widetilde V\)，逆变换后得到原解唯一。

这里没有先假定另一解已满足 (4.6) 才证明唯一性；唯一性是对整个有界解类成立，然后统一界自然适用于该唯一解。证毕。

### 定理 4.4：\(A=0\) 的单独构造

在相同条件下，\(A=0\) 的 (4.2) 也在
\(\mathcal S^\infty\times\mathcal H^2\) 中存在唯一解，满足 (4.6)。

**证明。** 不使用含 \(1/\beta\) 的公式。对
\(f_0(t,y)=r_t-\rho_ty-\kappa_ty^3\) 在
\([-M_0,M_0]\) 投影，得到全局 Lipschitz driver。引理 4.1 给出解。
下屏障 \(-M(t)\) 的 driver 为 \(-R\)，且

\[
f_0(t,-M)=r_t+\rho_tM+\kappa_tM^3\ge-R.
\]

上屏障 \(M(t)\) 的 driver 为 \(R\)，且
\(f_0(t,M)=r_t-\rho_tM-\kappa_tM^3\le R\)。
引理 4.2 证明解处于这两个屏障之间，因此投影不生效。
对任意两个有界解，在覆盖二者的紧区间上使用 Lipschitz 唯一性即可。证毕。

这分别证明 \(A>0\) 与 \(A=0\) 的结论；没有把 \(A\downarrow0\) 的参数收敛作为已证明结果，也没有把指数变换中的大常数当作浮点实现可直接计算的保证。


## 5. 与 PDE 的符号核对及共同常数风险下的控制验证

### 5.1 固定控制的 PDE 符号

对一个给定的合法控制 \(\alpha\)，前向扩散为

\[
dX_s=b(s,X_s,\alpha_s)\,ds+\sigma(s,X_s,\alpha_s)\,dW_s.
\tag{5.1}
\]

若 \(Y_s=v(s,X_s)\) 且
\(Z_s=\sigma^\top(s,X_s,\alpha_s)\nabla v(s,X_s)\)，Itô 公式与 (4.2) 的微分形式要求

\[
v_t+\mathcal L^\alpha v+r^\alpha
-\rho^\alpha v-\kappa^\alpha v^3
-A|(\sigma^\alpha)^\top\nabla v|^2=0.
\tag{5.2}
\]

这与定理 3.1 的一致性完全同号。特别地，风险项和耗散项均以负号进入价值 PDE；原 BSDE 的前向漂移则是 generator 的负号。将这两种记法混用会反转验证方向。

### 定理 5.1：条件式经典 HJB 验证

假设：

1. 状态空间为紧周期空间 \(\mathbb T^d\)，动作空间 \(\mathcal A\) 紧。
2. \(b,\sigma\) 对状态统一 Lipschitz、对 \((t,x,a)\) 连续且有界；所有所考虑的渐进可测控制的前向方程均在同一声明过滤中适定。
3. \(r,\rho,\kappa,g\) 有界且满足第 4 节条件；其中 \(\rho,\kappa\ge0\)。这些偏好与评分函数在控制优化前固定。\(A\ge0\) 为对所有动作共同的常数。
4. 存在 \(v\in C^{1,2}([0,T]\times\mathbb T^d)\)，满足终端 \(v(T,x)=g(x)\) 及

\[
v_t+\sup_{a\in\mathcal A}
\left\{b^a\cdot\nabla v+
\tfrac12\sigma^a(\sigma^a)^\top:D^2v+r^a
-\rho^av-\kappa^av^3
-A|(\sigma^a)^\top\nabla v|^2\right\}=0.
\tag{5.3}
\]

则对任意合法控制及确定初态 \((t,x)\)，有

\[
v(t,x)\ge Y_t^\alpha.
\tag{5.4}
\]

若另存在一个可测最大选择器 \(a^\star(t,x)\)，其反馈控制确实属于合法类且闭环前向方程适定，则

\[
v(t,x)=Y_t^{\alpha^\star}
=\sup_{\alpha\ {\rm admissible}}Y_t^\alpha.
\tag{5.5}
\]

“可测”本身不自动保证闭环 SDE 适定：即使原 \(b(t,x,a)\) 对 \(x\) 统一 Lipschitz，任意可测的 \(a^\star(t,x)\) 合成后仍可能丧失该性质。因此最后一个条件是实际假设，不以可测选择定理替代。

**证明，先取 \(A>0\)。** 给定合法 \(\alpha\)，沿其状态定义

\[
\widehat Y_s=v(s,X_s^\alpha),\qquad
\widehat Z_s=(\sigma^\alpha)^\top\nabla v(s,X_s^\alpha),
\]

以及以下**非负残差**：

\[
\mathcal R_s^\alpha
=-\left[v_t+\mathcal L^\alpha v+r^\alpha
-\rho^\alpha v-\kappa^\alpha v^3
-A|(\sigma^\alpha)^\top\nabla v|^2\right](s,X_s^\alpha)
\ge0.
\tag{5.6}
\]

这里残差是方括号 PDE 表达式的负号。若反而把方括号本身称为“非负残差”，后续比较方向就不对。

由 (5.3)，每个固定动作的表达式不大于上确界的零，故 (5.6) 成立。Itô 公式给出

\[
d\widehat Y_s
=-\bigl[f^\alpha(s,\widehat Y_s,\widehat Z_s)
        +\mathcal R_s^\alpha\bigr]\,ds
 +\widehat Z_s\,dW_s.
\]

令 \(\beta=2A\)，\(\widehat U=e^{-\beta\widehat Y}\)。
第 4 节的同一变换给出

\[
d\widehat U_s
=-\bigl[F^\alpha(s,\widehat U_s)
        -\beta\widehat U_s\mathcal R_s^\alpha\bigr]\,ds
 +\widehat V_s\,dW_s.
\tag{5.7}
\]

由紧周期空间及候选的正则性，\(\widehat Y,\widehat Z,\mathcal R^\alpha\) 有界。
实际策略的 \(U^\alpha=e^{-\beta Y^\alpha}\) 由定理 4.3 构造。
二者均处于某个正紧区间，\(F^\alpha\) 在此区间的斜率一致有界。
对 \(D=U^\alpha-\widehat U\)：

- 终端差为零；
- driver 差是一个有界线性化系数乘 \(D\)，再加
  \(\beta\widehat U\mathcal R^\alpha\ge0\)。

引理 4.2 给出 \(U^\alpha\ge\widehat U\)。
由于 \(u\mapsto-\log u/\beta\) 严格递减，得到
\(Y^\alpha\le\widehat Y\)，特别是 (5.4)。

若选择器合法且达到最大值，则沿其轨迹
\(\mathcal R^{\alpha^\star}=0\)。变换后的两过程具有相同终端与相同 driver；
唯一性给出等号。对 \(A=0\)，直接在覆盖 \(\widehat Y,Y^\alpha\) 的紧区间上线性化
\(f_0^\alpha\)，对 \(\widehat Y-Y^\alpha\) 使用非负残差
\(\mathcal R^\alpha\) 和引理 4.2，得到同样结论。证毕。

同样推理可处理一个具有正确终端顺序的经典上界候选，但这里不把这种验证扩展为一般黏性解比较。证明没有构造光滑 HJB 解，也没有证明最优选择器自动合法。

### 5.2 指数变换没有把一般递归 NDU 变成终端 CE

当 \(\rho=\kappa=0\) 时，变换后的 driver 是线性的
\(-\beta rU\)，可以恢复相应的熵型表达。一般情形的
\(u\log u\) 与 \(u(\log u)^3\) 仍然是非线性的递归项；指数变换只是适定性工具。

例如 \(r=\rho=0,\kappa>0\)、终端是确定常量 \(c\) 时，解为

\[
Y_t=\frac{c}{\sqrt{1+2\kappa c^2(T-t)}},\qquad Z=0.
\tag{5.8}
\]

直接微分有 \(dY_t/dt=\kappa Y_t^3\)，符合原 BSDE。
同一确定终端常量的普通 CE 始终为 \(c\)，而 (5.8) 一般不同。
因此本文没有通过变换把所有递归偏好改名为一次全局终端 CE。
终端本身若是另一个预先固定的条件输出 CE，也必须独立声明其参数；
它不必等于这里的 \(\beta=2A\)。

### 5.3 与原研究目标的连接范围

本定理固定了前向 law、终端评分、偏好字段和合法控制类。它允许控制改变前向扩散、状态和生成路径，但不允许通过任意改大 utility 定义来制造收益。

给定输入的 encoder 初态，可以作为 \((t,x)\) 的来源；这不证明共享 encoder、输出 head 和全体神经参数的联合训练全局最优。对多个初始 context 的共同目标，还须固定初始分布和根聚合器；条件价值 \(Y_0\) 的普通均值不能自动代替用户所指的全局递归目标。

外部净 CE 非劣约束是整个输出 law 上的约束。若要在连续时间内逐状态重规划，必须增添相应风险承诺/预算状态并证明其动态可行性；不能把本节无约束 HJB 的逐动作上确界直接作为该全局受约束问题的解。

## 6. 未被本次定理消除的条件

下列事项保持独立，不因第 2–5 节成立而自动闭合：

1. **可变风险幅度。** 定理 3.1 的局部一致性允许固定当前点的 \(A(t,x,a)\)，但第 4–5 节使用的是共同常数 \(A\)。若令 \(\beta=2A(t,X_t,a_t)\)，时间变动、空间变动或控制切换会在 Itô 公式中产生附加项，不能照搬 (4.9)。
2. **真实跳跃、reset、first passage、年龄律。** Brownian 表示和连续扩散并不覆盖离散 reset 或有独立跳跃 martingale 的信号。固定宽度 FIFO 年龄状态的细化，也不自动给出本文的有限维生成元。本文不修改已有 full400、剩余年龄 PDE 或保持物理延迟的网格研究。
3. **过滤和未知目标。** 真实可见观测、Bayes 条件律及隐藏目标的联合 law 必须相容。原 finite promised-risk、joint Bayes VJP、observation/full400 切片仍各自具有其既定信息合同；它们不因本文而自动成为 Brownian BSDE。
4. **费用与随机费用时点。** \(hr\) 是本族声明的当前运行收益。固定调用费、随结果变化的费用、停止解码保留资源及硬 max-path work 均需另设合同。
5. **一般比较、HJB 解存在与 selector。** 本文给出有界 BSDE 适定性和经典候选验证；一般控制 PDE 的黏性比较、状态约束和光滑性不是从该验证定理反推出的。
6. **浮点计算与训练。** 全局实数偏导下界不等于每种 binary64 求值次序均保持正性；没有推出 root solver、exp/log 或罕见事件的完整机器误差界，也没有产生新训练或真实媒体收益结果。

## 7. 尚未冻结的 manufactured periodic 1D 候选

以下是后续独立协议的候选，不是已执行网格、已冻结验收线或结果。

取 \(x\in\mathbb T^1,t\in[0,1]\)，声明精确函数

\[
v^\star(t,x)=0.3+0.1\sin(2\pi x)+0.02t,
\quad b=0,\quad \sigma=1,
\quad \rho=0.2,\quad\kappa=0.1,\quad A=0.25.
\tag{7.1}
\]

令终端 \(g(x)=v^\star(1,x)\)，并按同一实数公式定义

\[
r(t,x)= -v^\star_t-\tfrac12v^\star_{xx}
       +\rho v^\star+\kappa(v^\star)^3+A(v^\star_x)^2.
\tag{7.2}
\]

其中

\[
v^\star_t=0.02,\qquad
v^\star_x=0.2\pi\cos(2\pi x),\qquad
v^\star_{xx}=-0.4\pi^2\sin(2\pi x).
\]

把 (7.2) 代入 (5.2)，残差符号严格抵消。
这项 manufactured construction 的用途是检查新时间族与预定 PDE 的关系，
不用于证明 Hepta 生成质量、学习到了条件分布或优于基线。

一种待审网格建议是 \(M\in\{8,16,32,64\}\)，
\(\Delta x=1/M,h=\Delta x^2,N=M^2\)，周期索引 \(j\pm1\)。
因为 \(b=0,\sigma=1\)，两个子点恰好落在邻接网格上，不存在插值误差：

\[
u_{n,j}=
H_h^{1/2}(u_{n+1,j-1},u_{n+1,j+1})+h r(t_n,x_j).
\tag{7.3}
\]

若使用精确求根和精确实数算术，光滑性与对称 Taylor 展开使单步代入误差为
\(O(h^2)\)。由 (2.6) 的非扩张性，误差递推

\[
e_n\le e_{n+1}+C h^2,\qquad e_N=0
\]

给出 \(e_n\le CTh\)。这是对这个光滑 manufactured 解及其精确格式的解析估计；
它不替代一般黏性比较，也不预先赋予未来机器误差、root 容差或观测误差一个数值。

实际实现前仍须单独冻结：\(\pi\)、三角函数和指数函数的输入语义；求根方法和停止条件；网格、精度、误差评价；所有失败与已付迭代的原件保存；wall/CPU/内存/归档上限；以及独立 oracle 与符号错误负例。每个网格需要 \(M^3\) 次标量后向 backup，具体求根内部工作必须另计。本文没有注册实际 executor 或运行上述任何一次 backup。

## 8. 证明与证据的分界

| 结论 | 本文已经给出的依据 | 未声称的事项 |
|---|---|---|
| 加权子值全局单调 | (2.1)–(2.4) 的精确最大值与必要充分阈值 | 任意稀有 \(p\)、任意 \(A\) 都单调 |
| 收缩与有界 | 导数和、常量比较、后向归纳 | 原子浮点逐次运算的严格界 |
| 扩散 PDE 一致性 | 中心化一二阶矩、Taylor、隐式差分恒等式 | reset/age 已连续化 |
| 有界 BSDE 适定性 | Lipschitz 构造、投影、比较屏障、逆变换和唯一性 | 可变 \(A\)、额外未表示的 martingale |
| 控制验证 | 正确残差、共同指数变换、合法最大选择器 | 一般 HJB 光滑解存在或全神经参数全局最优 |
| 格式黏性收敛 | 仅在完整 [BS] 假设和比较原理下的条件推论 | 把一般比较列为本轮已证明 |
| manufactured 例 | 解析函数与源项的符号恒等式 | 任何实际网格误差、实验 PASS 或生成收益 |

## 参考文献与固定源码

[P] Étienne Pardoux, *Backward Stochastic Differential Equations and Viscosity Solutions of Systems of Semilinear Parabolic and Elliptic PDEs of Second Order*. 作者托管讲义：
https://www.i2m.univ-amu.fr/perso/etienne.pardoux/_media/geilo.pdf 。
本次直接核读第 1 节假设、定理 1.2、定理 1.6 及第 2 节经典 PDE/BSDE 连接；
本文只借助其 Lipschitz BSDE 基础，并对所需特例及本族的变换/屏障另给证明。

[BS] Guy Barles and Panagiotis E. Souganidis, “Convergence of approximation schemes for fully nonlinear second order equations”, *Asymptotic Analysis* 4(3), 271–283 (1991).
https://doi.org/10.3233/ASY-1991-4305 。
本文只条件式使用单调、稳定、一致及极限比较原理的收敛框架。

[H1] 原加权有限核，固定 commit：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a0aba521262405c5d91f99ee01d14c84868e449/experiments/multimodal_output_portfolio/weighted_implicit_feedback_20261225/weighted_implicit_feedback.py 。
原文档：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a0aba521262405c5d91f99ee01d14c84868e449/experiments/multimodal_output_portfolio/weighted_implicit_feedback_20261225/THEORY_ZH.md 。
只读查重，不导入、不重跑其资格，不把他方已有结果记为本次新增验证。
