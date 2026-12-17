# Controlled CE 的一个已确认浮点边界

本记录只说明当前 F64 实现的数值域，不改变冻结的五组工程验收或总体多项式定理。审查对象是 `controlled_ce.py` 的 Git blob `e4ef327f494613c3b663cb272028a9eec63399d3`。

## 观察与复现范围

审阅时从该文件 AST 中提取了未修改的纯 Python `ce_profile` 函数，用实际 CPython 调用 `ce_profile(1e-200, (-1.0, 1.0), 2)`，并以 Decimal 500 位计算作参考。本次没有导入或执行 Torch，也没有执行模型、采样或训练。

该调用被当前合同接受，返回：

```text
midpoint = 0.0
radius = 1e-200
log_cosh = 0.0
coefficients = (0.0, -1e200, 5e199)
```

以传入 Python float 的精确实数值作为 eta，参考计算给出

\[
\log\cosh(\eta)\simeq 5\times10^{-401},\qquad
c_0=-\frac{\log\cosh(\eta)}{\eta}\simeq-5\times10^{-201}.
\]

最后一个量是正常范围内可表示的 F64 数。源码先计算 `sinh(t/2)**2`，这个中间量下溢成零，之后再除以 eta 已不能恢复上述常数。当前非零 offset 检查也不排除此例：对 reward 为 ±1，`eta * offset` 的数量级为 `1e-200`，仍在 normal F64 范围。

## 对已有数学结论的含义

固定对称 Rademacher payoff \(R\in\{-1,+1\}\) 且两点各概率 1/2，有 \(E[h]=\cosh\eta\)，故真实的 \(\mu=E[Z]=0\)。这时任意正 degree 的总体多项式都等于 \(c_0\)，而真实 CE 也等于 \(c_0\)：这个特例的总体 Taylor 截断误差恰为零。上面的浮点常数偏差因而属于数值误差，不能归入总体截断误差。

这没有提供整个 Torch forward/backward 的实测误差，也没有声称当前常规 eta 的冻结验收失败。当前源码的 docstring 已明确常数不是浮点误差保证；策略误差定理中的独立 `e_num` 项仍然必要。小 eta 时高次 transformed moments 在乘上较大系数之前也可能下溢，这是需要另行验证的实现风险。

后续若扩展数值域，可以单独审查稳定常数计算、缩放后的 moments 或明确的拒绝条件。任何尺度归一实现都仍需核对抵消、误差单位和导数；它本身不自动产生总体浮点误差上界。此记录不修改旧源、不改变 cohort、不触发重跑。
