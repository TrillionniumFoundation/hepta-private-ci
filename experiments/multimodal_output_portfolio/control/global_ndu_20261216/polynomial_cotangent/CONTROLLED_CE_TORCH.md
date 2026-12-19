# Controlled CE 的 Torch 接口与完整神经梯度链

本模块把已有固定系数多项式 law-VJP 接到 bounded entropic CE。它是 CPU/F64 的一阶训练图接口；完整工程运行结果另行绑定源码保存。

## 目标与调用合同

固定条件分支、固定模型邻域内的奖励域 `[L,U]`、固定 `eta>=0` 和 degree。条件样本轴的每个样本是一条完整联合 law 的独立副本。四个模态共享一个 latent 时，该 latent 的 log density 只出现一次；模态轴不是独立副本轴。

当 eta>0，设 `m=(L+U)/2`、`t=eta*(U-L)/2`、`c=cosh(t)`，接口计算

\[
Z=\exp[-\eta(R-m)]/c-1,
\quad P_d(EZ)=m-\log(c)/\eta+
\sum_{k=1}^{d}\frac{(-1)^k}{\eta k}(EZ)^k.
\]

`controlled_ce_law_value` 返回 distinct-index U-statistic，backward 给这个总体多项式的 payoff 与 law-score 梯度估计。固定系数、正确 law/path 偏导以及条件 IID 合同下，其期望梯度等于 `grad P_d`。与原 CE 的函数和导数差由 [controlled_ce_approximation](../controlled_ce_approximation/README.md) 的截断项控制，方差条件见 [controlled_ce_variance](../controlled_ce_variance/README.md)。任意同批次非线性外层乘子仍可能改变无偏性；不能把任意嵌套训练目标直接接在这个随机输出后就继承结论。

eta=0 时有效多项式精确降为一次函数，返回条件均值及其正确 score/pathwise VJP。这时无需高阶乘积，用户给定 degree 不改变有效阶数 1。eta>0 时要求独立副本数 `M>=degree>=1`。

```python
# reward and joint_log_density have shape [requests, independent_replicas].
# All constants are fixed independently of those draws and model parameters.
objective = controlled_ce_law_value(
    reward, joint_log_density, eta=0.7, bounds=(0.0, 1.0),
    degree=4, sample_dim=-1,
)
loss = -objective.mean()
loss.backward()
```

请求维上的确定性平均保持一阶估计合同。这里的零 baseline 位于变换后的 Z 坐标，固定且独立于样本；eta=0 则在原 reward 坐标。接口不拟合 baseline、不选择 degree，也不训练 eta 或多项式系数。

## F64 与状态合同

实现使用 `expm1` 和小幅度下稳定的 `log1p(2*sinh(t/2)^2)`，并拒绝非法域、非有限量、半径在 F64 中舍入到 1、系数溢出及已检测到的非零 offset 下溢。底层乘积核保留它自己的数值拒绝。观测到的 reward 范围检查只检查本批数组，不能证明整个 law 或整个模型邻域都满足 `[L,U]`。

`ce_profile` 返回的是浮点计算常数，不是包含浮点舍入误差的严格数值上界。理论截断界针对实数总体目标；当前接口没有把该界扩展成 GPU/HIA 的执行误差证明。

reset 样本遵循已有 fixed-gap 合同：采样后的 `(N,U)` 分离梯度，payoff 重新构造 `V=barrier-U`；参数通过固定观测坐标的联合 log-density VJP 影响 law。不能直接对采样的 floor 求导，也不能遗漏 `dV/db=1`。

## 验证设计

预声明的工程验证包含五组：

1. 12 个固定 Bernoulli/payoff/degree 配置，每个枚举 16 个世界；用独立 80 位 Decimal 推导的总体多项式值和双参数梯度核对真实 Torch 期望，保留原 CE 与截断目标之间的差。
2. eta=0 的均值与 law/path 梯度，以及 `eta=1e-12,.7,3` 的 reward-only gradcheck。log density 的 score-VJP 不作为普通固定数据函数做数值导数检查。
3. 18 个可训练参数的完整图：两维 encoder、五物理坐标 Hepta reset law、同一 latent 的四个 decoder head、联合 bounded reward、CE 近似。独立参考分离 payoff-Jacobian 与五物理 score-Jacobian 后相加，检查完整参数梯度及共享 score 只计一次。这里使用固定 supplied bases 检查接线，不从它们声称随机采样一致性。
4. 两个条件分支的非连续张量、正/负 sample axis 与逐分支执行一致性。
5. 数值、shape、独立副本数量、固定参数域与二阶梯度拒绝。

这些检查没有优化器更新、模型训练或自然媒体质量评测。encoder/decoder 使用小型显式神经图验证可微接线；真实科学训练仍应保留匹配预算、完整选模规则、原始预测和独立持出评价。

复现：`python verify_controlled_ce_torch.py --output controlled_ce_torch_result.json`。完整 CI 必须读取冻结 manifest 指定的源码，保留全部五组结果和失败输出；单纯语法检查不能代替该工程运行。
