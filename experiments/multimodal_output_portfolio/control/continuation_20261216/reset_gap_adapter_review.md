# Frozen reset-gap Torch adapter：独立代码复核

## 复核对象和范围

- 冻结 NumPy law Git blob：`1025ab7e0a86d3debfec16744fbcaca5a9070d0f`，原路径 `experiments/multimodal_output_portfolio/control/renewal/reset_gap_law.py`。
- 初版 adapter blob：`a90334c3494deb42b2f1d0a108abd69c2a4037ba`。
- 已复核修订 adapter blob：`967abe62c1694a3c8deb4da3a173e0490dcb8a8f`。
- 已复核修订 tests blob：`15e1e2af41b407c26b27192b1785582d438e5646`。
- README blob：`80ea0f5a4a4e946eef4c03f826de71c2a452f646`。

本次为独立静态代码与数值反例审查。没有运行 Torch verifier，也没有执行科学训练。本地 exec 恢复后探测确认当前默认 Python 未安装 torch；这不是工程 verifier 的失败回执。最终执行判定须以相同 source hashes 的实际 CPU job / artifact 为准。

## 1. 已发现并修复：正 eta 的乘法下溢

初版对所有有限 eta>=0 进行形式准入，但当 eta 为最小正 binary64（约 5e-324），reward=[0.1,0.3]、baseline=0 时，`centered=-eta*(reward-baseline)` 两项都会舍入为 0。随后 h=[1,1]、expm1(centered)=[0,0]，原代码会返回 CE=0、law VJP=[0,0]，并通过全部 finite guards；而 eta→0 的正常极限为 CE≈0.2、law VJP≈[0.05,0.15]。这里针对 scalar IEEE-754 等价运算做了确定性数值确认，不宣称原 Torch 代码已经被执行。

仅拒绝 subnormal eta 不能覆盖正常 eta 与极小 reward offset 相乘的情况；例如 eta=1e-200、reward=[1e-200,3e-200] 同样下溢。

修订版新增：

```python
offset = reward - baseline
centered = -eta * offset
underflow = (offset != 0) & (centered.abs() < torch.finfo(torch.float64).tiny)
if bool(underflow.any()):
    raise ArithmeticError(...)
```

该条件明确拒绝非零 offset 乘以正 eta 后得到零或 subnormal 的数值域，封闭上述两类反例；零 offset 不误拒，极小 eta 搭配大 offset 且乘积正常的情形也不被笼统禁用。冻结 NumPy law 未修改。tests 已加入两个拒绝案例，现有数值容限未放宽。这是执行数值域的收紧，不是宣称所有极端 binary64 输入都可精确计算。

## 2. Broadcasting 和样本轴

`_FixedGapLogDensity` 的 score shape 为完整广播结果加末尾五坐标轴；每个物理参数 j 的 VJP 以 `(grad_output * score[...,j]).sum_to_size(original_shape)` 回归原输入形状。该规则正确处理 scalar、参数向量、保留单例维的参数和样本广播；不会把广播到多个样本的共享参数误返回为逐样本参数。

CE 要求 reward/log_density 同 shape，只沿指定 sample_dim 归约。backward 用 `grad_output.unsqueeze(normalized_dim)` 恢复 sample 轴后乘权重，保留其余 batch 轴和非平凡上游 cotangent。测试有负轴、两行 batch 及不同 cotangent 的对照。没有发现这两处广播逻辑错误。

## 3. Population law gradient 语义

固定 count 和 gap=(barrier-terminal_voltage) 作为 sample coordinates 是关键。adapter sampler 返回 detached count/gap，payoff 必须通过 `voltage=barrier-gap` 重构，保留固定 gap 下的 dV/db=1。density wrapper 和 payoff 路径的两个贡献会在同一物理参数图上相加。

对 eta>0，令 h=exp(-eta*(reward-baseline))。代码的 payoff VJP 是 h/(n*mean(h))；law VJP 是 -expm1(-eta*(reward-baseline))/(eta*n*mean(h))。结合 density score 后，与冻结 law 的 population CE score-gradient ratio 估计式一致。eta=0 时变为直接 payoff 平均梯度加 (reward-baseline)*score 的平均。

forward 输出 empirical CE，backward 故意估计分布随参数变化的 population law gradient，因而对固定有限样本的 CE 普通有限差分不是正确验收标准。文档已明确这点。eta>0 的 ratio 通常有限样本有偏，但在正确抽样和可积性条件下一致；工程给定数组不能被当作 IID 科学估计。

eta=0 的无偏性限定于 J0 本身的线性期望梯度。若进一步对 empirical J0 套非线性外层目标，随机上游 cotangent 与 score 估计相乘通常不再有限样本无偏；不能把 adapter 支持一阶链式传播泛化成任意非线性组合的无偏性保证。

## 4. 一阶限制

两处 backward 都先检查 torch.is_grad_enabled() 并拒绝 create_graph=True，再调用 once_differentiable 包装；这比只依靠输出 detach 更明确，避免非线性 payoff 的其他路径留下不完整 Hessian。代码不提供二阶、forward-mode、vmap、compile 或 GPU 的支持声明。

该设计在逻辑上与所声称的一阶 reverse-mode 范围一致。普通 density gradcheck、显式 create_graph 拒绝及 CE 参考比率对照仍需实际 PyTorch 环境运行，不能由本静态审查替代。

## 5. 测试修正和结论

修订 tests 在连续 reward 中先把 integer count 转为 float64，避免整数张量乘 Python 小数时产生默认 float32 中间值；没有降低比较容限。

本轮明确识别的 eta 下溢缺陷已经在修订源码中封闭。广播、固定 gap/payoff 分解和 population ratio 的代数关系未发现额外错误。待闭合项是相同修订源码的实际 CPU/F64 verifier 成功回执；科学层面的全模态训练、OOD 成功和 T4 cohort 均不属于此桥的通过结论。
