# HX 完整有限期限股权价格：九参数前向微分 v3

日期：2026-12-09（America/New_York）。本轮先写 HX_PRICE_GRADIENT_V3_PROTOCOL.md，再实现并执行独立验证。v1、v2 源及结果保持不变。

## 1. 闭合的局部链路

旧增量已经有自由边界 b 的九参数导数，以及价格对 log-margin 的导数，但尚未连接为完整价格参数梯度。v3 将整个有限期限价格求值器放入同一个 forward-mode 程序，包括：

- 九参数内生边界及其依赖；
- 金融 drift、diffusion、特征根、coupon/principal/recovery 的期限缩放；
- 完整有限期限 Gaussian-CDF/首达 resolvent；
- 近边界八节点 Volterra 求积及映射节点；
- harmonic cutoff 和 quintic 拼接权重；
- 输入 margin 对边界的依赖。

九个参数按固定顺序为
\((r,\delta,\sigma,C,P,m,\alpha,\pi,\ell)\)，C/P 均为 aggregate quantities。

实现没有使用九次参数有限差分。它复用已独立验证的 boundary_with_gradient 与 Gaussian-CDF 积分显式偏导，再通过十个方向的 forward-mode tangent 同时计算九参数与一个输入方向。

这是梯度计算。不能称为 gradient-free 学习、全网络 BP 的替代，或从终端标签直接得到最优权重。

## 2. 两种输入语义

### 固定 log-margin

输入 x 独立于金融参数，计算

\[
E(x;\theta),\qquad
\left.\partial_\theta E\right|_x.
\]

这适合直接把归一化 log-margin 作为神经层状态的接口。API 使用 log_margin 参数，input_derivative 返回 \(E_x\)。

### 固定物理 V

输入 V 独立于金融参数，

\[
x=\log(V/b(\theta)),\qquad
\left.\partial_\theta E\right|_V
=\left.\partial_\theta E\right|_x
-E_x\,\frac{b_\theta}{b}.
\]

代码通过 log1p((V−b)/b) 形成 x，并沿同一个 Dual 计算图传播。API 使用 physical_value；input_derivative 返回 \(E_V\)，log_margin_derivative 同时提供 \(E_x=VE_V\)。

qualification 还将 fixed-x 梯度与上述链式项独立拼装，检查其与直接 fixed-V 程序的一致性。

## 3. 数值语义与一般域

一般域保持原始完整有限期限 closed resolvent，而非永久债务替代。近边界保留 v2 数值求积和平滑拼接。所有物理/金融参数穿过 source、kernel、边界和 cutoff，而非只更新局部系数。

零折现的首达项直接使用反射公式

\[
F_m(x)=\Phi((-x-\nu m)/(\sigma\sqrt m))
+e^{-2\nu x/\sigma^2}\Phi((-x+\nu m)/(\sigma\sqrt m)),
\]

以避免把参数化中可消去的 \(|\nu|\) 人为引入零 drift 的微分路径。正折现项使用非退化平方根。

正 smooth-fit 根不自动等于最优股权。输出保留 boundary_cash 和 admissibility 未推定标记；域内真实负延续值不会被截断。x≤0 的零延拓与原停止接口一致；本次数值比较主要针对 x>0。

## 4. 预设验证与结果

六组 maturity/liquidity：
\((.02,.01),(.2,.01),(1,.01),(2,.02),(10,.01),(.02,.2)\)。

其余参数使用历史源：
r=.08、delta=.02、sigma=.23、C=6.39、P=61.68、alpha=.6、pi=.27。
最后一组是此前由边界现金流证明无效的候选，继续作为数学符号保真对照。

主验证包括：

- 固定 x：\(10^{-8},10^{-5}\)、基准 cutoff 的 .75 倍、.02、.1、1、2；
- 固定 V：基准 margin \(10^{-5}\)、cutoff 的 .75 倍、.1、1；
- 每个参数的 oracle 都重新计算高精度自由边界；
- 80 位 mpmath.diff 仅用于独立验证，不参与实现。

共 66 个主输入 case、594 个主参数对照，另有 18 个 fixed-V 贴边压力 case、162 个压力参数对照。

| 主检查 | 最大误差 |
|---|---:|
| normalized price | \(1.06224\times10^{-11}\) |
| normalized \(E_x\) | \(1.88800\times10^{-9}\) |
| normalized 九参数导数 | \(1.94261\times10^{-9}\) |
| 九参数相对误差 | \(8.87327\times10^{-9}\) |
| fixed-V 链式独立拼装 normalized 差 | \(2.73037\times10^{-13}\) |

normalized 指误差除以 \(1+|\text{reference}|\)。固定协议的 price 门为 2e−9，导数门为 2e−7，首次执行全部通过，没有改变 case 或阈值。该次本地资格总运行时间约 6.83 秒，不作为任务训练速度结论。

## 5. 物理 V 极贴边的实际限制

固定 x 的极小值与固定 V 极接近 b 是不同的数值问题。后者需要从两个接近的 float64 物理数恢复其微小差距，b 的计算舍入误差会变成 margin 的相对误差。

压力结果：

| 基准物理 margin | 最大参数相对误差 |
|---:|---:|
| \(10^{-8}\) | \(4.08702\times10^{-7}\) |
| \(10^{-12}\) | 0.00404218 |
| \(10^{-14}\) | 0.389023 |

这些相对误差与恢复出的 margin 相对误差一致；绝对梯度很小，因此 normalized 误差仍小。不能仅展示 normalized 结果，隐藏这类物理边界定位限制。

本轮充分核验的是协议内明确列出的有限参数/输入集合：fixed-x 包括 \(10^{-8}\)，fixed-V 主集合对应 margin 不小于 \(10^{-5}\)，并覆盖拼接与一般域。它不是对全部 \(\theta\)、全部 V 或任意贴边极限的 uniform accuracy 保证。

若产品接口必须接受极贴边物理 V，可改用明确的 log-margin 状态输入，或以更高精度同步保存/求解 V 和 b，再研究其额外成本。简单改成 log1p 只能避免额外舍入，不能恢复输入与边界已经丢失的有效位。

## 6. 新文件与后续接口

- hx_price_gradient_v3.py：完整九参数价格求值与 forward-mode 梯度。
- qualify_hx_price_gradient_v3.py：固定协议的 80 位独立验证。
- HX_PRICE_GRADIENT_V3_PROTOCOL.md：执行前协议。
- hx_price_gradient_v3_results.json：全部主/压力参数、参考、梯度与链式检查。

此前六物理参数 moving-corridor renewal flux 的导数是另一个模块。两者分别具备局部价格与完整通量的敏感性，尚不能合并叙述成所有 feedback/readout/任务网络训练接口已集成。真正集成仍需按模型的同一参数定义连接这些图，并计入完整状态及 release-interface 项。
