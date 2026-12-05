# 原生首达观察器及 full-response 直接反演：最终独立审查

日期：2026-12-05。审查者：并行数学研究代理。方法：读取数学公式、实际 source 与实现，独立核对推导和代码；**未独立重跑实验**。数值结果以实验原始 JSON 为准。

审查的实验脚本为 `native_finite_first_hit.py`，461 行，SHA-256：

`a9b6fae91ac3a1726b3ef175695c04d2f4f5baf34ef806c0d79e5b5f873e7340`

原生来源是 PR #6835 固定提交 `3fea71b963e5106db085c9147ad73c1cdabee550` 的 `population_generator.py` 与 `batched_flow.py`。实验在导入前检查 Git blob 和实际 import 路径；当前研究 PR 未合并，不代表生产 loader 已采用。

## 1. Scalar-q 观察器核对

真实 `finite_volume_generator` 为 row generator：active bins 后为 lower-hit 与 upper-escape 两个吸收态，最后两行均为零。设 transient block 为 Q，lower-hit rates 为 r，active 初始 subprobability 为 α，则

\[
q_\lambda=\int_0^\infty e^{-\lambda t}\alpha e^{Qt}r\,dt
=\alpha(\lambda I-Q)^{-1}r.
\]

代码的方向、列索引和 α 质量处理正确。α 未被无声归一化；检查 `0≤q≤sum α`，因此 initial refractory/escape 不会被解释为新的 eligible active mass。

独立数值路线增设 Exp(λ) killing 吸收态，active block 为 `Q−λI`、kill rates 为 λ，hit/escape 保持原样。有限时间 T 未计尾概率至多 `(sum α)e^{-λT}`。代码的构造、解析尾界和明确的浮点余量匹配此证明。

## 2. 与现有 native risk/call 的区分

新增观察器使用 `_generator` 的第三返回 spatial generator。第一返回包含 refractory phases/reset，不能代入首次吸收公式；实现没有混用。

对 fresh initial state、无 boundary jump 和初始 refractory 的指定条件，原生 step 的 risk 应等于

\[
\alpha e^{G\,dt}_{\mathrm{active},\mathrm{lower-hit}}.
\]

新增 risk 检查使用相同 duration 和 initial distribution，并比较实际 `BatchedFlow.step` 与 SciPy matrix exponential，方向和索引正确。它另外报告 risk 与各 λ 的 q 差异，正确表明 finite-time undiscounted risk 不是 Laplace response。Call 含 running reward、spike cost 和 renewal，代码未将其当作 q。

## 3. 连续 finite-domain benchmark 与 scalar 参数拟合

有限区间 lower-hit 解析式为

\[
h(x)=e^{-mx/s}\frac{\sinh(k(L-x))}{\sinh(kL)},
\qquad k=\sqrt{m^2+2\lambda s}/s.
\]

实现使用等价的指数与 `expm1` 形式，向上正漂移的符号正确。它区分 finite-domain、initial mixture、point start 和 upwind spatial approximation；矩阵指数对有限生成器的精度未被偷换成连续过程精度。

Scalar-q 恢复使用有限差分非线性 least squares，输入只有每 context/discount 的 `αh`。三个初始化、实际 forward-call 计数和 native held-out 调用的记录符合“局部迭代拟合”的范围，不证明全局唯一性或一次直接求解。

计时字段已改为 `fit_and_validation_seconds`，准确表示拟合与后续验证的合计时间。

## 4. Full-response 的原生直接反演定理

这里新增的观察是每个 active 起点的整条向量 `h_λ`，不是单个 `αh_λ`。这项额外信息是直接反演成立的条件。

固定真实 native 网格，定义

\[
D=G(0,\sigma=1),\qquad
A_\pm=G(\mu=\pm1,\sigma=1)-D.
\]

因为真实来源的 upwind 漂移率对各符号分支的漂移幅度线性，扩散率对 `s=σ²` 线性，所以

\[
G(\mu,\sqrt s)=u A_{\operatorname{sign}\mu}+sD,
\qquad u=|\mu|\ge0.
\]

使用正漂移幅度 u 可避免负分支的符号混乱。这里 basis 的构造也遵守 source API 的正 sigma 要求，没有调用不允许的 `sigma=0`。

对观察到的 active 向量 h，令 `z=[h,1,0]`，最后两项是已知 lower/upper payoff。折现方程是

\[
u(A_\pm z)_{\rm active}+s(Dz)_{\rm active}=\lambda h.
\]

把所有起点与 λ 的行堆叠成 `B_±[u,s]ᵀ=b`。每个分支在 `rank(B_±)=2` 时至多有一个解，且必须满足 `u≥0,s>0`。符号未知时分别求两个分支，保留所有满足符号、正扩散、残差和真实 backend 回代的物理解；两个分支若均给出零漂移的同一物理解，只计一次。

**实现检查：** 正/负 basis、`z=[h,1,0]`、按 λ/active 排列的右端、分支线性系统、正扩散/rank 筛选、原始 residual、真实 backend 回代及零漂移物理解去重均匹配上述公式。声明的数值容差用于有限精度 qualification，不应解释为统计置信区间。

当前 direct case 是 9 contexts × 24 active starts × 3 discounts，即 648 个标量观察；scalar NLS 是 27 个。代码明确记录两者，不能将结果描述为同样信息量下 direct 必然优于 NLS。

## 5. 从有效 drift 映射回 native drive 参数的条件

Native 参数化为

\[
\mu(x)=\mu_{base}+c\tanh(b+w^\top x).
\]

必须先有 `c>0` 和严格的 `|(μ−μ_base)/c|<1`，才可写

\[
\operatorname{atanh}((\mu-\mu_{base})/c)=b+w^\top x.
\]

各 context 独立恢复的 s 还必须相同；atanh 后的值必须属于 `[1,inputs]` 的列空间，且该设计矩阵满列秩。否则独立物理参数虽可能有解，却不对应同一个声明的 native 模型。

审查后实现已加入这些明确条件：先检查 scale 再除法；共同 variance spread 不超过声明的 `1e-9`；drive rank=3；affine residual 不超过 `1e-9`。不满足时 `performed=False` 并记录原因，而不是先平均不相容 sigma 再声称直接恢复成功。atanh 没有裁剪。通过后才进入 actual-native held-out 检查。

这项 direct subset 恢复的是 drive bias、两个 drive weights 和一个 sigma 配置值。Sigma 不是生产 `nn.Parameter`；writer/readout/LLM 参数不被这些响应识别。Source 的 writer 不进入概率生成器，不能由此声称训练了完整 cell。

## 6. 直接求解不等于对响应噪声不敏感

固定正确分支，假设 `ĥ=h+e`，吸收 payoff 无误差，使用 noisy h 构成 `B̂,b̂`。若 `B̂` 满列秩，则

\[
\widehat\theta-\theta
=\widehat B^\dagger(\lambda I-Q)e,
\qquad \theta=(u,s).
\]

**证明。** `B̂θ=λh+Qe`，而 `b̂=λh+λe`，相减并使用 `B̂†B̂=I` 即得。多个 λ 使用相同堆叠形式。

因此

\[
\|\widehat\theta-\theta\|
\le\frac{\|\lambda I-Q\|\,\|e\|}
{\sigma_{\min}(\widehat B)}.
\]

细网格生成器含 `O(h_grid^{-2})` 级别的率，观察精度与条件数依然重要。当前 exact-response qualification 不建立 noisy empirical response 的稳定恢复或统计覆盖保证。

## 7. 最终结论与未验证范围

在本次只读审查覆盖的固定源码与脚本版本中，没有发现阻断该条件实验的数学或实现问题。两条观察路线、实际 native 参数来源、scalar 迭代拟合和 full-response 线性子类已清楚区分。

本记录是独立数学/代码 review，不是独立重复实验。Synthetic truth 先由已知 native family 生成响应，随后反演，证明的是实现和条件识别关系；真实 agent 的终端答案是否提供这些完整起点响应、真实新任务收益、主分支 native 集成与跨机器采用都仍需另外的证据。
