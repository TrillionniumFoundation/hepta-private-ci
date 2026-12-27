# 从局部 HJB 状态到 HIA 组合核的系数桥接

## 本轮闭合的具体接口

原有 HIA 实验已经验证一个两路、17 点网格的整数 Hamiltonian 选择核，但其输入是直接给定的 `mu / variance / covariance / gamma`。本轮补上**这些数值如何从明确的状态、critic 导数、漂移、共享 Brownian 扩散和 driver 导出**这一接口。

结果是：105 组单独冻结的新模型输入，在全部 17 个动作上得到 **1,785 次直接 HJB 与系数展开的精确有理数一致结果**。102 组满足现有 HIA 输入域，进一步得到 1,734 次精确整数缩放一致结果；对同一 SHA 的 HIA 原生 ELF 实际调用 102 次，输出全部匹配直接 HJB oracle。2 组非 PSD 和 1 组无法在 ABI 范围内精确整数化的输入，在调用原生核前被明确拒绝。原 282 例协议及其工作负载文件未改变。

这些是声明的有限维研究模型和真实 native selector 调用。这里没有训练 critic，没有读取自然媒体，也没有完成跨时间的随机控制求解。证据只关闭本地系数来源的可执行实例。

## 1. 状态、噪声和 HJB 约定

在固定的时间与状态 \((t,x)\)，设状态维度为 \(d\)，共享 Brownian 维度为 \(k\)，控制为 \(a\in\Delta_M\)。所有 \(B_m\in\mathbb R^{d\times k}\) 的列均对应**同一组 Brownian 坐标**。为避免基线漂移与第零路过程混淆，将前者记为 \(b_{\mathrm{base}}\)：

\[
b(a)=b_{\mathrm{base}}+\sum_m a_m b_m,
\qquad
\Sigma(a)=\sum_m a_m B_m.
\]

设 \(V\) 对状态二阶连续可微，记

\[
p=\nabla_x V(t,x),\qquad H=D_x^2V(t,x),\qquad
z(a)=\Sigma(a)^\top p.
\]

本桥接使用的 driver 是

\[
f(a,z)=g_{\mathrm{base}}+\sum_m a_m g_m-\frac{\eta}{2}\lVert z\rVert^2,
\qquad \eta\ge0.
\]

所有 \(b_m,B_m,g_m,\eta,p,H\) 都在当前同一状态上求值，并在本次动作比较中固定。局部 Hamiltonian 定义为

\[
\mathcal H(a)
=p^\top b(a)
+\frac12\operatorname{tr}\bigl(\Sigma(a)\Sigma(a)^\top H\bigr)
+f(a,z(a)).
\]

若采用 \(\partial_tV+\sup_a\mathcal H(a)=0\) 的 HJB 写法，\(\partial_tV\) 是另一个与当前动作无关的项。本批实验的 critic 不显含时间，不用该项改变选择。

这里实现的是各路 latent 增量在相同时间内共同更新、扩散矩阵线性相加的语义。没有使用 \(\sqrt{a_m}\) 噪声幅度，也没有把各路切成独立时钟。当前公式还假设没有额外的、与动作无关的扩散 \(\Sigma_{\mathrm{base}}\)；若加入它，常数和一次项都必须重新纳入扩散交叉项。

## 2. 系数恒等式与 PSD 条件

定义

\[
h_0=p^\top b_{\mathrm{base}}+g_{\mathrm{base}},
\qquad
\mu_m=p^\top b_m+g_m,
\]

\[
A=\eta pp^\top-H,
\qquad
\Gamma_{mn}=\operatorname{tr}(B_m^\top A B_n).
\]

先展开 Itô 项：

\[
\frac12\operatorname{tr}(\Sigma\Sigma^\top H)
=\frac12\sum_{m,n}a_ma_n\operatorname{tr}(B_m^\top H B_n).
\]

再展开 driver 中的二次项：

\[
\lVert\Sigma^\top p\rVert^2
=\sum_{m,n}a_ma_n\operatorname{tr}(B_m^\top pp^\top B_n).
\]

因此

\[
\boxed{\mathcal H(a)=h_0+\mu^\top a-\frac12a^\top\Gamma a.}
\]

这是代数恒等式，本身不要求 PSD。\(H\) 对称，故 \(A\) 和 \(\Gamma\) 对称；当 \(\Gamma\succeq0\) 时，Hamiltonian 对控制 \(a\) 为凹函数。对任意向量 \(v\)，令 \(B(v)=\sum_m v_mB_m\)，则

\[
v^\top\Gamma v
=\operatorname{tr}\bigl(B(v)^\top A B(v)\bigr).
\]

所以 \(A\succeq0\) 足以推出 \(\Gamma\succeq0\)。它不是必要条件，因为控制能够激发的扩散方向可能只是状态空间的一个子空间。

本批有效输入取凹二次 critic

\[
V(x)=c_0+c^\top x-\frac12x^\top Qx,
\qquad Q\succeq0,
\]

于是

\[
p=c-Qx,\quad H=-Q,\quad A=\eta pp^\top+Q\succeq0.
\]

其中 72 组样本直接以 \(Q=LL^\top\) 构造，其他有效结构化样本使用显式半正定 \(Q\)。参考实现还用精确有理数的全部主子式检查记录 critic 凹性。102 个实际进入 HIA 的样本全部满足该条件。

**输入域不能偷换。** 两路 simplex 上的凹性只需要

\[
\kappa=\Gamma_{00}-2\Gamma_{01}+\Gamma_{11}\ge0.
\]

现有 HIA 核采用更强的完整矩阵 PSD profile。本桥接遵守它：必须同时满足 \(\Gamma_{00}\ge0\)、\(\Gamma_{11}\ge0\)、\(\Gamma_{00}\Gamma_{11}-\Gamma_{01}^2\ge0\)，否则拒绝，不做 PSD 投影。例如本批的 \(\Gamma=\begin{pmatrix}1&2\\2&3\end{pmatrix}\) 虽然有 \(\kappa=0\)，行列式为 \(-1\)，仍被明确拒绝。这是现有核的适用域限制，不能表述为该动作问题没有最优解。

## 3. 接到既有 HIA ABI

两路动作采用

\[
a=(\alpha,1-\alpha),\qquad \alpha=j/16,\quad j=0,\ldots,16.
\]

现有导出函数的顺序为：

```text
ndu_correlated_portfolio_grid16(
    mu0: i16, mu1: i16,
    variance0: u16, covariance: i16, variance1: u16,
    gamma: u16
) -> u8
```

若导出系数已是范围内整数，可直接设置

\[
\texttt{mu}_m=\mu_m,\quad
\texttt{variance0}=\Gamma_{00},\quad
\texttt{covariance}=\Gamma_{01},\quad
\texttt{variance1}=\Gamma_{11},\quad
\texttt{gamma}=1.
\]

这里 ABI 名称中的 variance/covariance 是**有效 Hamiltonian 曲率矩阵的元素**。它已经包含 driver 的 \(\eta\) 和 critic Hessian；不能把它误称为纯物理扩散协方差，也不能再用 ABI 的 gamma 乘一次 \(\eta\)。

### 有理数的共同精确缩放

本批输入使用整数和有理数。令五个系数

\[
r=(\mu_0,\mu_1,\Gamma_{00},\Gamma_{01},\Gamma_{11})
\]

的分母最小公倍数为 \(L\)，整数向量 \(Lr\) 的公共最大因数为 \(G\)；全零时取 \(G=1\)。用同一个正比例

\[
s=L/G>0
\]

将五个字段都变成整数。只要这五个整数同时落在对应 ABI 范围，便可使用它们并固定 `gamma=1`。缩放后的核目标为

\[
K_s(a)=s\mu^\top a-\frac12a^\top(s\Gamma)a
=s\bigl(\mathcal H(a)-h_0\bigr).
\]

正比例和动作无关常数不改变最优动作或精确平局；比较完整值时必须恢复

\[
\mathcal H(a)=h_0+K_s(a)/s.
\]

参考程序逐点验证这条关系。它没有逐字段使用不同缩放，没有四舍五入、截断、饱和或隐式 `ctypes` 整数回绕。若 primitive 整数向量仍超出范围，就拒绝该实例。范围控制样本取 \(\mu=(1/257,1/263)\)、\(\Gamma=\operatorname{diag}(1,0)\)，得到 \(s=67591\)，`variance0=67591` 超出 `u16`，因此没有调用 native function。

### 局部网格误差

若 \(\Gamma\succeq0\)，限制到两路 simplex 后二阶导数为 \(-\kappa\)。内点最优值与最近网格点之间的损失满足

\[
0\le\max_{\alpha\in[0,1]}\mathcal H(\alpha)
-\max_{j\in\{0,\ldots,16\}}\mathcal H(j/16)
\le\frac{\kappa}{2048}.
\]

原因是相邻网格间距为 \(1/16\)，离最近点至多 \(1/32\)，凹二次函数损失为 \(\kappa\Delta^2/2\)。边界最优点已经包含在网格；\(\kappa=0\) 时为线性或常数情形。该界在原始、未缩放的 Hamiltonian 单位中成立，只约束当前固定状态的动作离散化误差，不包含 critic 误差、时间离散化误差或闭环长期收益误差。

## 4. 一个可手算的完整实例

`two_state_curvature_only` 使用

\[
x=(1/2,-1/2)^\top,\quad c=(1,-1)^\top,\quad
Q=\begin{pmatrix}1&0\\0&2\end{pmatrix},\quad\eta=0,
\]

\[
b_{\mathrm{base}}=(1,-1)^\top,\quad
b_0=(1,1)^\top,\quad b_1=(-1,2)^\top,
\quad g_{\mathrm{base}}=0,\quad g_0=1/3,\quad g_1=-1/5,
\]

\[
B_0=\begin{pmatrix}1&0\\0&1\end{pmatrix},\qquad
B_1=\begin{pmatrix}1&1\\0&-1\end{pmatrix}.
\]

两列均对应共同的二维 Brownian 坐标。由此得到

\[
p=(1/2,0)^\top,\quad A=Q,\quad h_0=1/2,
\]

\[
\mu=(5/6,-7/10)^\top,\qquad
\Gamma=\begin{pmatrix}3&-1\\-1&4\end{pmatrix}.
\]

取 \(s=30\)，实际调用参数为 `(25, -21, 90, -30, 120, 1)`。直接 HJB oracle 和实际 HIA 均返回 `j=12`，即权重 \((3/4,1/4)\)。这里的负交叉曲率来自同一 Brownian 上两个扩散矩阵的内积，保留在 ABI 输入中。

另一个 `driver_risk_without_curvature` 样本令 \(Q=0\)、\(p=2\)、\(\eta=1/2\)、\(B_0=1\)、\(B_1=2\)，得到 \(A=2\)、\(\Gamma=\begin{pmatrix}2&4\\4&8\end{pmatrix}\)。它将纯 driver 风险项与 Hessian 曲率贡献分开验证。随机生成族还包含两者同时非零的情形。

## 5. 独立直接表达式与实际 native 实验

[coefficient_bridge.py](coefficient_bridge.py) 实现三条计算路径：

1. `coefficient_bridge` 从冻结状态与 critic 求 \(p,H,A,\mu,\Gamma,h_0\)，检查 PSD 并执行共同精确整数化。
2. `direct_hjb` 对每个动作重新构造漂移 \(b(a)\)、完整共享扩散 \(\Sigma(a)\)、Itô trace、\(z(a)\) 和 driver，直接求 Hamiltonian。它不读取 bridge 的 \(A,\Gamma,\mu\)，也不调用旧 282 例 oracle。动作 oracle 从这组原始表达式的有理数值中取最早最大值。
3. 对通过输入条件的案例，通过 `ctypes` 实际调用原来生成的 HIA-direct ELF。调用前核对 ELF 与 HIA source SHA；实际返回字节对照第 2 条路径的结果。

为避免前两条路径共享同一解析导数错误，程序还从原始二次 critic 的函数值计算精确中心差分，独立核对全部 gradient 和 Hessian 元素，共 562 项。中心差分对这里的二次多项式是精确恒等式；没有把它宣称为一般 C² critic 的无误差求导器。

冻结输入包含 17 组状态扫描、4 组精确半格平局、9 组结构化场景、72 组 \(Q=LL^\top\) 的固定 seed 样本，以及 3 组拒绝控制。状态维度和 Brownian 维度均为 1–3。有效情形覆盖无噪声、退化曲率、共享噪声抵消、相同扩散、负交叉项、正 driver 风险和动作无关常数变化。

| 本次观察 | 实际结果 |
| --- | ---: |
| 新冻结案例 | 105 |
| 从 critic 函数值独立核对的一、二阶导数 | 562 / 562 一致 |
| 全部直接 HJB / 系数展开精确比较 | 1,785 / 1,785 一致 |
| 通过输入条件且 critic 凹的案例 | 102 |
| 接受案例的共同整数缩放逐点比较 | 1,734 / 1,734 一致 |
| 实际 native 返回与直接 HJB oracle | 102 / 102 一致 |
| 被选中的不同网格索引 | 全部 17 个 |
| 接受案例中的精确平局 | 5 |
| 接受案例中的负交叉曲率 | 29 |
| 接受案例中 \(\eta>0\) | 55 |
| 非 PSD、调用前拒绝 | 2 |
| 精确整数化超 ABI 范围、调用前拒绝 | 1 |
| PSD 投影或数值舍入 | 0 |

两组非 PSD 诊断本身仍参与代数恒等式的 17 点核验，因为恒等式不要求凹性；它们不参与 native 通过数。拒绝记录中的 `native_called=false` 与 `native_result=null` 明确区分“桥接拒绝”和“原生核执行后返回拒绝码”。

### 文件与复现

- [coefficient_bridge_inputs.json](coefficient_bridge_inputs.json)：独立冻结的 state、critic、drift、共享 Brownian matrices、driver 参数与期望准入结果。
- [coefficient_bridge_coefficients.json](evidence/coefficient_bridge_coefficients.json)：逐例导数、\(A,\mu,\Gamma,h_0\)、PSD/凹性、共同缩放、整数 ABI 与拒绝原因。
- [coefficient_bridge_grid.csv](evidence/coefficient_bridge_grid.csv)：全部 1,785 个网格点的直接 HJB、系数 Hamiltonian 与可用时的缩放核目标。
- [coefficient_bridge_native.json](evidence/coefficient_bridge_native.json)：逐例 oracle 最优点/全部平局点、实际 native 参数、是否调用及返回值。
- [coefficient_bridge_summary.json](evidence/coefficient_bridge_summary.json)：统计、文件 SHA、原冻结文件不变性及执行边界。

使用同一保留的 Linux x86_64 ELF，在仓库根目录运行：

```bash
python research/ndu_portfolio_20261226/hia/coefficient_bridge.py \
  --artifact /path/to/selector_closed.so
```

`--write-inputs` 只用于按本参考生成器重建这套新输入；正常复核读取已冻结文件，并核对其与生成器的完整结构一致性。

| 绑定 | SHA-256 |
| --- | --- |
| 既有 closed HIA source | `fede8a958175f7a6901877843d399959fbf0e7e8da7318a13ed4e95e5d7ec4dc` |
| 实际调用的既有 ELF | `96ffaee5861732d784414c5e00e362b2cc27b2a03645b6dcfb34e39225d9f547` |
| 新冻结模型输入 | `525a33ac4f507ce40e35a294ec3211548295dca665422cc0c2c5bd76c5a62836` |

本次执行发生在单独的临时 Linux x86_64 工作区，未重新生成/替换 native kernel，没有采用或部署到 runtime，也未进行延迟或模型性能比较。参考程序在运行前后核对原 `workload.json`、`objective.json`、`cost_policy.json` 和两个 HIA source 的 SHA 相同。

## 6. 剩余范围

这一步使 HIA 参数不再只能手填为抽象收益/协方差：可以从一个声明清楚、C² critic 可求导、噪声语义明确的局部 HJB 模型导出，并在既有数值核上真实执行。后续实际全模态系统仍需学习到的 encoder/decoder/critic、可信状态与漂移/扩散估计、模型误差控制、约束和终态输出收益，以及按时间滚动求解的闭环。当前实验没有把这些部分假定为已完成。
