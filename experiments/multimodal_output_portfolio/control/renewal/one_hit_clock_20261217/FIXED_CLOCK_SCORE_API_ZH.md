# Fixed-clock joint score 的最小训练接口

本候选是 [FIXED_CLOCK_SCORE_ZH.md](FIXED_CLOCK_SCORE_ZH.md) 的实现接口；没有改动已通过工程验收的 one-hit/clock sampler。当前已完成 AST 与确切源字节核验，尚未 import、数值验收或训练。

## API 与共同观察

`fixed_clock_log_density_score(hit, observation, g, mu, sigma, barrier, *, clock)`：

- `hit` 只接受 bool 标量/数组；`observation` 在 hit 分支为首次命中时间 s，在 survival 分支为终点 gap U。二者都是固定、已 detach 的观察。
- `clock=h` 是外部固定 Python F64 标量，0<h≤2；首版不提供 h 的梯度。把可训练 clock 转成 float 不会使遗漏的导数合法。
- 四个物理输入与 observation 必须为 float64，支持 NumPy 广播及非连续数组。当前准入 g∈[1/16,2]、μ∈[−1,1]、σ∈[1/2,2]、b∈[1/4,2]，与当前 sampler 的物理 profile 对齐。
- hit 只接受 0<s<h；survival 只接受 U>0。工程 `time_uniform=1` 所构造的 s=h 是零概率边界 witness，不能送入训练 score。没有采样、重采、裁剪或丢弃 world。
- 当前实现要求计算出的 σ²h、hit 的 σ²s 为正常正 F64，拒绝零/subnormal；其余溢出、非有限以及新 hit 分支中被检测到的 underflow 也拒绝。数学正密度不意味着每个实数输入都能在该数值 profile 内计算。

输出的 batch shape 是 mark、observation 和四物理输入的广播结果。`score[..., i]` 的顺序为 (g,μ,σ,b)；`state[..., d]` 为 (duration,post_gap,post_voltage)；`state_jacobian[...,d,i]` 是固定观察下的物理偏导。`parameter_shapes` 保存广播之前的四输入形状，供 VJP 归约。

## Law 与状态路径分开

hit 采用无条件 first-passage 密度
\[
 \log f(s)=\log g-\log\sigma-\tfrac12\log(2\pi)
 -\tfrac32\log s-\frac{(g-\mu s)^2}{2\sigma^2s}.
\]
survival 直接调用冻结 initial-gap kernel 的 n=0 分支，不另写第二个 killed law；它使用 `log(-expm1(-2gU/(sigma²h)))` 的反射差稳定形式。两分支都是联合密度，已包含各自事件概率；不能再加一个 Bernoulli score。

依赖为 `../initial_gap_20261217/initial_gap_kernel.py`，Git blob `607ec103d97a4abb6fa4805a658b5abbfb5fc996`。源码中的常量仅记录此身份，普通 Python import 本身不核文件 hash；工程 gate 必须在执行前后核确切依赖字节，不能把 metadata 当已执行的源身份核验。

| 分支 | state | 固定观察的非零 state Jacobian |
| --- | --- | --- |
| hit | (s,b,0) | ∂post_gap/∂b=1 |
| survival | (h,U,b−U) | ∂post_voltage/∂b=1 |

因此 hit 后下一段 gap=b 的 barrier 路径必须保留；它不是连续抽到的 U，不能 detach 后声称下一段 gap Jacobian 为零。survival 后只有在严格复用同一 barrier 函数时，下一段 gap=U 才无参数路径。换 barrier/mode 时应由调用者重构新的 gap。

若输入独立参数改为 (v,μ,σ,b)，g=b−v，调用者须应用该坐标链式法则；当前 score 的 b 列在固定 g 时严格为零。该零列不表示整个多段模型、decoder 或外部收益对 barrier 没有梯度。

## 接现有 first-order law VJP

给 log-density 的上游 cotangent a 以及 state 的上游 cotangent c_d，局部物理 VJP 为
\[
 G_i=\operatorname{reduce}_{\text{broadcast}}
 \left(aS_i+\sum_d c_d\,J_{d,i}\right).
\]
例如 Torch 包装可保存本模块的 score，在 backward 使用 `sum_to_size`；状态应在 live Tensor 图中按表直接重构，或使用返回 Jacobian。不要既重构状态又额外加一次同一 state Jacobian。此候选本身不 import Torch，不声称已具有自动求导、高阶导数或 GPU 实现。

对理想 law 的期望目标，完整梯度是 E[固定观察 payoff 路径 + payoff×joint score]。已有 partition/CE/多项式 VJP 仍按其各自目标合同设置 cotangent；不能把任意经验非线性 loss 的梯度自动称为总体目标无偏估计。每条轨迹的 policy、随机 encoder 或其他 law 因子也须各计一次。

段内 running/hit 资源与效用、外部已付 policy/action entry、最终 emission reserve 沿用原控制合同。本模块不扣费，也不改变固定的外部 quality/费用/风险评价目标。若模型中允许某个物理状态或费用映射依赖 θ，其固定观察路径由调用者显式求导；参数相关硬预算 mask 不因有了 score 而自动可微。

## 数值范围与后续验收

返回 log-density 而非先 exponentiate 的 density，避免仅因密度很小而直接变成零；这不提供全域 F64 误差上界。旧 n=0 kernel 的数值拒绝及其浮点限制继续保留。当前 computed-CDF sampler 经过的六组数值验收不证明本解析 score 是其有限精度程序 law 的精确 score；真实训练仍须处理数值近似、失败和分布误差，不能静默删除失败样本。

首个后续工程门只需覆盖已批准的窄范围：

1. 固定少量正/零/负 drift 参数，两个分支的 normalization、score 积分分别等于 ±CDF 导数，合并为零。
2. μ 的 stopped-Itô 恒等式：E[Sμ²]=E[min(τ,h)]/σ²；对照与 law score 计算独立的解析或确定性积分。
3. 固定观察的四坐标有限差分、n=0 复用一致性、mixed/noncontiguous 广播和输入形状归约。
4. hit 的 barrier→next-gap、survival 的 barrier→voltage 路径；s=h、无效标记/dtype、紧域和数值拒绝。

这里是前瞻范围，不是已冻结/已运行的 cohort。先完成源码静审，再由 root 确定唯一有界验收的输入、独立 oracle、容差与资源；不重复调用已通过的 sampler，不创建随机训练或大型抽样任务。moving-clock 的 r=s/h 分支只存在于证明，尚未实现。
