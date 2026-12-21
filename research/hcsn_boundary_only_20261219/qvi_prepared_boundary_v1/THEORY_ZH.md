# 固定物理参数的预计算标量 QVI 边界

## 1. 对象、接口与数值域

本目录提供独立的 `prepare(physics)`、`evaluate(prepared, center)`，仅计算已有局部平稳 reset-QVI 的边界及其收益中心导数。它没有接入网络、训练或任何资格运行，也不提供八参数 Jacobian、价值或事件导数。

数学来源是原有 [Lambert 边界说明](../LAMBERT_BOUNDARY_ZH.md)、[双 regime 源码](../../hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py) 和 [正 gap 源码](../../hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/stationary_reset_qvi.py)。本工作是固定几何的缓存及标量数值实现，不是新的 QVI 解析解。

`prepare` 将 `drift/diffusion/discount/refractory/reset_level/reward_slope/event_cost` 转成独立的 Python float，以 tuple 存入 frozen dataclass `PreparedBoundary`。原输入字典及其可变标量容器随后改变，不影响这些副本。只支持使用 `prepare` 返回的对象；手工构造或绕过 frozen 限制修改内部字段不属于接口契约。额外的 `reward_center` 不被读取。

设物理量为漂移 μ、扩散 σ、折扣 ρ、不应期 r、reset 水平 H、收益斜率 a、成本 K。它们须有限，σ、ρ、r、a、K 严格正；方差、判别式、衰减率和其余缓存量须满足源码的有限性检查。此外要求

\[
0<q=e^{-\rho r}<1,\qquad
\epsilon=-\operatorname{expm1}(-\rho r)\ge10^{-8},\qquad |c|\le20.
\]

缓存 λ、q、ε、μ/ρ、λρK/a 及判别式；不生成任何八维基或物理参数 Jacobian。负漂移采用原先避免相减的 λ 表达。每次求值仍按原源码的运算顺序计算

\[
h=(H-c)+\mu/\rho,\quad
\mathrm{gap}=\epsilon(1+\lambda h),\quad
\mathrm{cost}=\lambda\rho K/a,\quad
\delta=\operatorname{fsum}(\mathrm{gap},\mathrm{cost}).
\]

不会改写为预先计算的 `delta0 - epsilon*lambda*center` 或 `c_star-center`。这保留参考实现中这几个 binary64 运算的次序，但不证明它们无舍入误差。prepare 的固定量检查、求值时的有限性和残差检查共同定义准入域；并非所有满足输入不等式的极端浮点元组都会成功。这里也不声称与输出更多量的原八参数求解器具有完全相同的数值接受集合。

## 2. 方程、唯一性和导数

令 y=λ(H-b)。双 regime 方程为

\[
\delta\le0:\quad y=\delta/\epsilon;
\qquad
\delta>0:\quad
f(y)=\epsilon y+qF(y)-\delta=0,\quad y\ge0,
\quad F(y)=\operatorname{expm1}(-y)+y.
\]

**命题。** 固定上述真实物理参数，每个有限 c 都有唯一的相应标量根。边界及固定物理中心导数为

\[
b=H-y/\lambda,\qquad
\frac{db}{dc}=\frac{\epsilon}{\epsilon+q[-\operatorname{expm1}(-\max(y,0))]}.
\]

**证明。** 正分支有 f(0)=−δ<0，f(y)→∞，且

\[
f'(y)=\epsilon+q(1-e^{-y})\ge\epsilon>0,
\qquad f''(y)=qe^{-y}>0.
\]

故存在唯一正根。δ 对 c 的导数为 −λε；对 f=0 隐式求导即得所示导数。负分支直接微分得到 1，同一表达成立。真实算术下 q+ε=1，因而 ε≤db/dc≤1。

接缝位于

\[
c_\star=H+\mu/\rho+1/\lambda+\rho K/(a\epsilon).
\]

当 c 从正 gap 一侧趋向接缝，y→0，边界趋于 H，导数趋于 1。因此映射在接缝为 C¹。左二阶导数趋于 λq/ε，右二阶导数为零，通常不是 C²。这是精确标量映射的性质，不是浮点分支程序处处可微的声明，也不扩展为事件阈值导数或非平稳网络最优控制结论。

## 3. 一次 Lambert 候选与显式修正

真实算术中 q+ε=1，正根可写成已有公式

\[
A=\delta+q,\qquad y=A+W_0(-qe^{-A}).
\]

每次正分支最多调用一次 SciPy `lambertw(..., k=0, tol=1e-13)`。只接受有限且虚部严格为零的输出作为候选；候选坐标还须非负、有限。NaN、非零虚部、异常及负坐标不会被裁剪为一个解。其状态和替代路径会显式记录，随后可由求根修正得到另一个经过检查的结果。

W 参数在接缝附近可能损失到分支点的距离，A 与 W 的相加也可能相消。SciPy 官方 [lambertw 文档](https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.lambertw.html) 说明靠近 −1/e 可能失准或不收敛，并说明内部使用 Halley 迭代。本接口没有其内部迭代次数，返回 `lambertw_internal_iterations=None`；一次函数调用不是零迭代声明。

所有候选都代入稳定残差，不以 Lambert 自身的 `tol` 作为边界误差证明。对 0≤y<10⁻⁴，F 使用从二次至十二次的 Horner 多项式；更大 y 使用 `expm1(-y)+y`。小区间交错级数的精确截断误差不超过 y¹³/13!；这一界未包含 Horner 舍入。导数分母直接使用 `epsilon + q*(-expm1(-y))`。

直接候选未通过时才构造一次单调括区。对任意正 ε、q 的系数方程，精确根满足

\[
0<y\le \min\left(\frac\delta\epsilon,
                         \frac{\delta+q}{\epsilon+q}\right).
\]

这由 F(y)≥0 以及 F(y)≥y−1 得出。源码检查计算出的上端残差，至多向上移动八个浮点邻点；仍不能得到可用端点则拒绝。端点本身满足残差准入时也可直接返回，无需宣称已获得严格浮点括区。

需要替代初值时使用二次近似下界

\[
y_0=\frac{\delta}{\epsilon/2+\sqrt{\epsilon^2/4+q\delta/2}},
\]

因为 F(y)≤y²/2，精确算术有 y₀≤y。若其浮点值不在计算括区内部，改用中点作为求根初值。这里替换的是数值初值，不是裁剪最终模型边界。

随后最多八轮尝试括区内 Newton 步，越界时采用中点；再最多九十六轮中点修正。每次更新均实际计算残差，且拒绝无法满足容限的停滞或预算耗尽。理想精确算术下括区符号保持根在区间内，二分阶段每步缩半；固定预算并不保证任意极端物理输入均通过。

## 4. 条件误差界和 binary64 限制

**残差命题。** 对非负候选 ŷ，若 R=εŷ+qF(ŷ)−δ 是精确残差，则

\[
|\widehat y-y_*|\le |R|/\epsilon,
\qquad
|\widehat b-b_*|\le |R|/(\lambda\epsilon).
\]

证明由 f'≥ε 和中值定理立即得到。负分支的线性残差给出相同界。对固定正分支系数，斜率作为 y 的函数，其导数绝对值至多 q/ε，所以还可用 q|R|/ε² 控制根近似所引起的中心导数误差。

源码的根准入条件为

\[
\frac{|\widehat R|}{\epsilon}\le
\tau_y=2\times10^{-13}+2\times10^{-13}|\widehat y|.
\]

返回原始 `root_residual`、`scaled_root_residual`、`root_tolerance=τ_y` 和 `residual_tolerance=epsilon*τ_y`。`computed_boundary_error_estimate=abs(root_residual)/epsilon/lambda` 仅是计算诊断。与原参考的最终宽度检查不同，直接 Lambert 或修正候选使用残差准入，未额外宣称小括区宽度。

根误差在最小 ε 的接缝附近可能放大为明显的导数误差，所以另加导数准入。精确算术下令 r_y=|R|/ε、ℓ=max(0,ŷ−r_y)，以及 D(ℓ)=ε+q(1−e⁻ˡ)。整个可能根区间内的斜率变化界为

\[
|S(\widehat y)-S(y_*)|\le
\frac{\epsilon q e^{-\ell}}{D(\ell)^2}\,r_y,
\qquad S(y)=\frac\epsilon{\epsilon+q(1-e^{-y})}.
\]

这是因为 |S′(y)|=εqe⁻ʸ/D(y)² 随 y≥0 单调下降。源码用计算残差形成该诊断，并要求其不超过 `center_derivative_tolerance = 2e-13 + 2e-13*abs(center_derivative)`；返回 `computed_center_derivative_error_estimate`。负分支的中心导数恒为 1，根误差引入的导数误差为零。该额外检查避免只因边界根误差已小就提前接受不准确的斜率，仍受下一段的浮点限制约束。

若另有 |R−R̂|≤η 的有效误差界，可将命题右侧替换为 (|R̂|+η)/(λε)。当前实现没有全域 η：系数生成、F 核、乘积、`fsum`、最终除法及相减都有舍入，浮点 q 与 ε 作为精确实数之和也未必恰为 1。因此该命题不能直接升级为当前返回值的有向舍入证书，亦不包含真实物理输入到浮点系数的误差。Lambert 只作候选，最终残差始终使用分别保存的 q、ε。

沿用 `64*machine_epsilon*max(1,abs(gap)+abs(cost))` 给出 `regime_uncertainty_band`。`regime` 由计算 δ 的符号决定，带内显式标记 `regime_uncertain=True`，不宣称该处物理分支符号已被严格认证。

## 5. 工作记录与失败语义

返回值中的 `work` 含下列字段；它们仅覆盖本次 `evaluate`，prepare 的固定工作不摊作零成本。

| 字段 | 定义 |
|---|---|
| `lambertw_calls` | 实际发起的 Lambert 调用数，负分支 0，正分支至多 1；抛异常的调用仍计入。 |
| `lambertw_internal_iterations` | 始终为 `None`，内部迭代未知。 |
| `newton_steps` | 实际构造的括区内 Newton 修正步数，包含最终停滞检查未通过的尝试。 |
| `bisection_steps` | 修正循环实际构造的中点步数，包含停滞尝试，不含初值选择。 |
| `bracket_expansions` | 上端点实际执行 `nextafter` 的次数。 |
| `root_function_evaluations` | 实际尝试的残差计算次数，包含解析分支的残差复核及失败尝试。 |
| `fallbacks` | 本次是否使用替代初值或中点回退，0/1；不是迭代次数。 |

`method` 区分 `analytic_cycle`、未经修正且通过检查的 `lambert_candidate`、仅经正常修正的 `lambert_corrected`、以及 `safeguarded_fallback`。`lambert_candidate_status` 和 `fallback_reasons` 保留路径原因；失败会抛出带已知 `work`、`fallback_reasons` 的 `DomainError`。这些字段没有将回退求根伪装成原始闭式输出。

本版本不报告性能收益，不运行科学数据、训练、实验 RNG 或性能基准。固定几何缓存取消的是实现中的重复几何和无关八参数导数构造；是否带来端到端提速，需要在源码和相应协议发布后另行测量。
