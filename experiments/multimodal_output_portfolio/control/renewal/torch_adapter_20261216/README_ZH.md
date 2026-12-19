# Frozen reset-gap law 的一阶 Torch 工程桥

本目录为 2026-12-16 新建的独立工程实现。它没有恢复或替代先前未入 Git 的 source-frozen pending adapter，没有发起新的科学试验。NumPy law 保持原字节，导入时验证其 Git blob：

- 路径：`../reset_gap_law.py`
- Git blob：`1025ab7e0a86d3debfec16744fbcaca5a9070d0f`
- 适用范围：CPU、float64、一阶 reverse-mode VJP。
- 科学范围：一个冻结时间段的联合 reset law；没有新增模型、训练步、GPU 结果或模态质量证据。

## 1. 固定支持坐标是必要条件

物理参数按 \(\theta=(v,\mu,\sigma,b,t)\) 排序，要求有限、\(b>0\)、\(v<b\)、\(\sigma>0\)、\(t>0\)。联合输出采用

\[
(N,U),\qquad U=b-V>0,\qquad V=b-U.
\]

计数 \(N\) 和正 gap \(U\) 在反向传播时固定。与直接把 terminal voltage \(V\) 当固定样本坐标相比，这避免移动支持边界造成的错误 score；原证明也指出直接 voltage 坐标下 barrier score 的二阶矩发散。完整推导见 [RESET_GAP_TRAINING_ZH.md](../RESET_GAP_TRAINING_ZH.md)。

`sample_fixed_gap_from_base` 仅包装原 NumPy 精确 frozen-law sampler：调用者传入 normal / exponential base 数组，函数不创建 RNG，返回 detached count / gap。若用于真正 IID 估计，调用者仍必须保证 base 具有正确分布且相互独立。payoff 需要用可训练 barrier 重构 `voltage = barrier - gap`，保留

\[
\left.\frac{\partial V}{\partial b}\right|_{N,U}=1.
\]

禁止从 floor 的普通路径导数替代 law gradient。失败输入不做隐式裁剪、补零或重采样。\(N>0,U=b\) 的导数 kink 按原 law 明确拒绝；这不授权把发生拒绝的样本丢弃后声称无偏。

## 2. 两个一阶 VJP 的精确契约

### Log-density

`fixed_gap_log_density(N,U,v,mu,sigma,b,t)` 的 forward 使用原函数的 log density，backward 使用原函数已验证的五坐标 score。对于上游 cotangent \(\bar\ell\)，

\[
\bar\theta_j =
\operatorname{sum\_to\_shape(\theta_j)}
\left[\bar\ell\,\partial_{\theta_j}\log p_\theta(N,U)\right].
\]

因此，标量、向量及 broadcast 参数都向原输入形状归约；没有在 wrapper 中重写概率密度或新增近似 sampler。

### Entropic law value

令 \(R_\theta=R_\theta(N,U)\)，\(S_\theta=\nabla_\theta\log p_\theta(N,U)\)，baseline \(c\) 是独立于当前样本、不可训练的常数。对 \(\eta>0\)，定义

\[
h=e^{-\eta(R_\theta-c)},\quad H=E_\theta[h],\quad
J_\eta=c-\eta^{-1}\log H.
\]

在原文的可微交换及可积性条件下，\(E_\theta S_\theta=0\) 给出

\[
\nabla_\theta J_\eta
=
\frac{E_\theta\!\left[
h\nabla_\theta R_\theta-\eta^{-1}(h-1)S_\theta
\right]}{E_\theta h}.
\]

\(\nabla_\theta R_\theta\) 始终固定 \((N,U)\)，包括上面的 barrier payoff 导数。数值实现用 `expm1` 处理 \((h-1)/\eta\)，并在适合的小量区间用 `log1p` 算 partition。精确 \(\eta=0\) 分支为

\[
J_0=E_\theta R_\theta,\qquad
\nabla_\theta J_0=E_\theta[
\nabla_\theta R_\theta+(R_\theta-c)S_\theta].
\]

`entropic_law_value` 的数值 forward 是 empirical CE，backward 则有意返回以上 population law-gradient 的样本比率估计。它不是该固定有限数据 forward 数值的普通导数。因而：

- 普通 finite-difference / gradcheck 适用于 fixed-gap log density。
- 对整个 CE 持固定样本做 ordinary gradcheck 是错误验收目标，因为那会故意漏掉分布对参数的依赖。
- \(\eta=0\) 时，在正确 IID 抽样和可积性条件下，\(J_0\) 本身的线性期望梯度估计无偏。若在 empirical value 外再套非线性 loss，上游 cotangent 会依赖这些样本，所得乘积一般不再有限样本无偏；嵌套 NDU backup 也须单独分析。
- \(\eta>0\) 的比率梯度一般有限样本有偏，在分子可积且 \(0<H<\infty\) 等条件下由大数律一致。工程 fixture 不声称是 IID 科学估计或置信区间。
- 对于非零 payoff offset，若乘以正 eta 后变为 0 或 subnormal，则明确拒绝，避免 CE / law VJP 静默变为 0；这也覆盖 normal eta 与极小 payoff 的乘积下溢。
- 此 API 不估计 \(\partial J/\partial\eta\)，也不对 baseline 求导。
- batch 只沿指定 sample dimension 归约。独立神经元可以相加 log density；有相关噪声时必须提供正确联合 law，不能把边缘 score 相加冒充联合梯度。

## 3. 为什么明确拒绝二阶 AD

单靠 `once_differentiable`，非线性 payoff 的外层图仍可能留下一个不完整的二阶导数路径。本实现另外在 backward 入口拒绝 `create_graph=True`。因此普通 SGD / AdamW 所需的一阶反向传播可以使用；Hessian、meta-gradient、forward-mode、vmap、compile 和 GPU 没有在本目录获得支持或验证。

普通 density gradcheck 不请求 create_graph；gradgradcheck 会请求。本目录分别检查一阶正确性和二阶显式拒绝，不把拒绝伪装成通过二阶验证。

## 4. 工程验证与判定口径

在仓库已有 CPU wheel lock 对应环境中运行：

```bash
python experiments/multimodal_output_portfolio/control/renewal/torch_adapter_20261216/verify_adapter.py --output artifacts/reset_gap_torch_adapter/result.json
```

脚本执行八组确定性检查：

1. 五坐标 log-density 的普通 double-precision gradcheck。
2. 多种输入形状的 broadcast VJP 与逐输入有限差分。
3. 给定 base 数组的精确 NumPy sampling 对照、detached 输出和 \(dV/db=1\)。
4. 非线性 payoff 在 \(\eta=0,10^{-12},0.7,3\) 下与原 NumPy ratio 梯度逐坐标一致。
5. 刻意漏掉 \(dV/db\) 的负对照，线性 payoff 导数差应为 \(0.4\)。
6. 负 sample_dim、两行 batch 及非平凡上游 cotangent。
7. 两个 VJP 对 create_graph 的显式拒绝。
8. dtype、固定样本坐标、物理域、kink 和常数参数等拒绝条件。

count 用于连续 payoff 前显式转为 float64，避免整数张量与 Python 小数运算先经过默认 float32 的误差。脚本输出实际 Python / NumPy / Torch 版本、三份源文件 SHA256、frozen law blob、逐项误差和运行时间，且标记 scientific_trial=false、training_updates=0、gpu_used=false。只有成功执行后的 JSON 和对应 GitHub run / artifact 才能作为工程闭合证据；静态源码或排队状态均不能替代执行。

## 5. 与项目总体目标的边界

该桥使现有固定参数 reset 联合概率 law 能经标准 Torch 图向 encoder / neuron 参数回传一阶 law gradient。它仍未证明动态 adaptive reset 过程与这个冻结 transition 相同；原 Core 的第一步输出是否读取新 voltage，也必须按 [CORE_LAW_BRIDGE_ZH.md](../CORE_LAW_BRIDGE_ZH.md) 的实际执行顺序处理。

完整全模态方案仍需真实计算图、共享联合状态、预算和 STOP 的可行控制、全局 NDU backup、部署成本、跨模态任务及 OOD 泛化证据。工程 adapter 通过不等于这些科学命题通过。HIA / Rust 后续可实现同契约的原生 kernel，但需保持 fixed-gap 坐标、联合 law、广播归约和明确阶数语义，并对照本参考实现验证；本次没有声称已完成这一步。
