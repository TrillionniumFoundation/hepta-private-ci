# near_integral 的解析误差与原固定输入结论的范围修正

本记录绑定 `UPSTREAM_SOURCE_IDENTITY.json` 中未经修改的 7fe 源码。它补充 `recurrent_protection_v1` 的适用范围，不改其冻结字节、输入、阈值或云端结果。这里的 110 位 Decimal 点值与 NumPy/SciPy 对照是新增独立参考计算，没有执行实际 Torch 模型。

## 1. 两个真实分支

对单个通道，令 beta=3/4、lambda=1/2+hit、tau=dt、x=(lambda-beta)tau、db=exp(-beta tau)，并定义

\[
f(x)=\int_0^1 e^{-xt}\,dt=\frac{1-e^{-x}}x,\quad f(0)=1.
\]

理想 ODE 的交叉系数是 g_ODE=kappa tau db f(x)，其中 kappa=beta hit/4。源码远离近重根阈值时，以较慢衰减及 `expm1(-abs(x))` 重写同一积分；这在实数代数中与 f(x) 完全相同，避免先产生正指数溢出。

在 `abs(x)<1e-4` 时，源码改用 `db*(1+x*(-.5+x*(1/6-x/24)))`。若把其中 1/6 理想化为精确有理数，得到

\[
P_3(x)=1-\frac{x}{2}+\frac{x^2}{6}-\frac{x^3}{24}.
\]

Taylor 积分余项直接给出

\[
\frac{e^{-|x|}|x|^4}{120}
\le f(x)-P_3(x)
\le\frac{e^{|x|}|x|^4}{120}.
\]

非零 x 时误差严格为正。推导不依赖数值拟合：对每个 t，对 e^(-xt) 截断三阶，四阶 Lagrange 余项为正，并被 e^(+/-|x|)x^4t^4/24 夹住；积分 t^4 得到 1/5。

## 2. 源码中的 1/6 还有字面值量化

实际 Python `1/6` 先成为 binary64 常量，再参与 Torch 表达式。对于本记录的 binary64 算术范围，令

\[
c_{64}=\operatorname{Float64}(1/6),\qquad
\epsilon_6=\frac16-c_{64}
=\frac1{108086391056891904}>0.
\]

把源码图的运算提升到实数但保留这个实际常量后，近分支的多项式为 P_src=P_3-epsilon_6 x^2。因此

\[
\epsilon_6x^2+\frac{e^{-|x|}|x|^4}{120}
\le f(x)-P_{src}(x)
\le\epsilon_6x^2+\frac{e^{|x|}|x|^4}{120}.
\]

纯有理数三阶 Taylor 多项式的误差是 O(x^4)；保留 binary64 字面值后应写成 O(epsilon_6 x^2+x^4)，在趋近零的极限中不能省略这个二阶项。F32 路径会再次量化常量，不能自动沿用本节的 epsilon_6 或误差方向。

源码比较阈值也是 binary64 的 `1e-4`。记其精确实数值为 a；整个近分支的因子误差上界为

\[
E_a=\epsilon_6 a^2+e^a a^4/120
<8.334168\times10^{-19}.
\]

这个上界只描述实数提升后的源码分支与理想积分的差异，不是逐步浮点舍入的总误差界。

## 3. 误差如何进入真实状态与读出

记 delta_g=g_ODE-g_src。在近分支且 hit>0、x非零时，delta_g>0，且

\[
\delta_g\le\kappa\tau e^{-\beta\tau}
\left(\epsilon_6x^2+e^{|x|}|x|^4/120\right).
\]

由于 0<=hit<=1、beta tau exp(-beta tau)<=1/e，还可得到与正 duration 无关的保守统一上界

\[
0\le\delta_g\le E_a/(4e)<7.664923\times10^{-20}.
\]

源码的 readiness 更新不依赖 g；boundary 截距为 rb=(1-db)steady-g equilibrium。因此在同一前态下

\[
b_{src}'-b_{ODE}'=\delta_g(equilibrium-a_{previous}).
\]

当 readiness 恰好等于 equilibrium 时，两条单步路径可相同，即使矩阵本身不同。对 readiness∈[0,1]，单步 boundary 偏差绝对值不超过 delta_g。hidden 偏差再经过 6 gamma W_out diag(gate)；其大小须带上实际读出矩阵和尺度，不能直接把 boundary 界称为所有 head 的通用误差界。

这些界不包含通道函数、矩阵乘法、归一化、状态递推或读出中的浮点舍入，也不自动给出无限词浮点累计误差。

## 4. 合法 HCSN 参数的阈值内外对照

四个 width=1 配置均可令 input=0、input projection 固定，drive.weight=0、drive.bias 为下表 binary64 值；dt_min=dt_max=1，time 前激活为 0。取 boundary=3/8、readiness=0、gate=1/2、out.weight=1、out.bias=0、残差尺度=1。所有通道状态与配置都在原模型允许范围内。

| 位置 | drive.bias 的精确 binary64 hex | 实数 gap 约值 | g_ODE-g_src 的内在截断差约值 | 独立 binary64 公式与 expm 最大差 |
| --- | --- | ---: | ---: | ---: |
| 负侧阈值外 | `0x1.354fe758c4fa5p-3` | -1.0001e-4 | 0（远分支实数代数恒等） | 2.78e-17 |
| 负侧阈值内 | `0x1.354fee9a7e47dp-3` | -9.999e-5 | 1.843737111369e-20 | 0 |
| 正侧阈值内 | `0x1.366b453dfc4a1p-3` | 9.999e-5 | 1.845151043771e-20 | 1.11e-16 |
| 正侧阈值外 | `0x1.366b4c7e682c6p-3` | 1.0001e-4 | 0（远分支实数代数恒等） | 5.55e-17 |

两项近分支的上界分别约为 1.843890746965e-20、1.845366302214e-20；ready=0 时对应 boundary 偏差约为 1.229321967451e-20、1.229936720684e-20。

`near_gap_analysis.py` 以 110 位 Decimal 从这些精确 binary64 参数重新计算实数表达式，并以原独立 `channels_scalar`、一个直接 binary64 系数公式和 SciPy expm 作另外一条有限对照。Decimal 是高精度点计算，不是区间算术；解析不等式来自上一节证明。实际 Torch `affine_coefficients` 或完整 Stem 前向并未在本阶段调用，不能把表格标为 Torch 模型验收。

负侧近分支案例尤其有辨别力：binary64 公式与 expm 差为零，但实数提升的两个系数仍有严格正差。这给出具体反例，说明有限浮点一致并不足以证明精确源码与 ODE 同一。

## 5. 冻结 v1 的报告方式

原 v1 使用 exp(G) 的精确实数 Krylov 定理应明确标为理想 ODE 映射的结论。相同线性代数定理也适用于由实际源码分支组装的固定 A_src，但两者不能未经说明地互换。原 v1 对实际 Torch 的有限数值对照仍按原冻结协议执行、原计数保存；本修正不预测该运行会失败，也不把数值通过扩张为全参数精确等价。

新有限字母表定理直接以已声明的 A_u/C_u 为前提，不依赖 A_u 必须是某个矩阵指数。后续实际模型适配应读取真实系数并保存相应来源，把 ODE 矩阵指数作为独立数值参照。若要求真实浮点无限时保证，还需要另外证明统一状态域、逐步运算误差界及其传播；本轮没有这些界限。
