# 同一 ridge 合同下的候选输出差上界

本推导连接实际保存的候选参数差与输出差。目标沿用 [中心化残差推导](RIDGE_CENTERED_RESIDUAL_BOUND.zh-CN.md)：完整观测 rows 的平方损失总和，非 bias 权重的 ridge 系数 λ>0，bias 不惩罚，样本数 N>0。所有比较共享同一冻结 feature basis、目标含义、参数布局与语义 epoch。

这里的候选参数和 feature 可来自原 producer 保存的有限 FP64 位模式；把这些有限值解释为精确二进有理数后，下面的代数等式和不等式可以精确计算。它们不认证输入来源，不改变 producer 的目标，也不把已暴露样本变成新的独立任务。

## 1. 单个候选与同目标最优解的输出差

沿用 z=(x,1)、A=G+λP、P=diag(I,0)、μ=N⁻¹Σx_i 以及

\[
C=\sum_i(x_i-\mu)(x_i-\mu)^\top+\lambda I.
\]

已知 A 正定，Θ* 是该完整有限数据目标的唯一最优解。设候选误差 ΔΘ=Θ̂−Θ*，其目标差为

\[
g=J(\widehat\Theta)-J(\Theta^*)
=\operatorname{tr}(\Delta\Theta^\top A\Delta\Theta)\ge0.
\]

对任意共同 feature 坐标中的 x，定义

\[
h(x)=z^\top A^{-1}z
=(x-\mu)^\top C^{-1}(x-\mu)+\frac1N.
\]

则有

\[
\|z^\top\Delta\Theta\|_2^2\le h(x)g
\le\left(\frac{\|x-\mu\|_2^2}{\lambda}+\frac1N\right)g.
\]

**证明。** 写 V=A¹ᐟ²ΔΘ、u=A⁻¹ᐟ²z。对每个输出列作 Cauchy–Schwarz，再求和，得到 ||uᵀV||²≤||u||²||V||²_F=h(x)g。中心化分解 A=Tᵀdiag(C,N)T 给出 h 的等式；C≽λI 则给出上界。整个论证不依赖 feature 满列秩。

这不是对真实 teacher 的误差界。即使 g=0，它也只说明候选精确求解了当前声明的训练目标，不能推出该目标充分表达任务效用。

## 2. 两个实际候选可直接比较，不必重新求最优解

给出两份同布局候选 Θ₁、Θ₂，令 D=Θ₁−Θ₂。定义

\[
q=\operatorname{tr}(D^\top A D)
=\sum_{i=1}^N\|z_i^\top D\|_2^2
+\lambda\|D_{\rm nonbias}\|_F^2\ge0.
\]

相同论证直接给出

\[
\|z^\top(\Theta_1-\Theta_2)\|_2^2
\le h(x)q
\le\left(\frac{\|x-\mu\|_2^2}{\lambda}+\frac1N\right)q.
\]

最后一项仅需原 rows、λ 和两份候选位模式。q 可以按上式逐 row 精确求和，不需要浮点求解器、逆矩阵或平方根，也不需要再次调用 encoder 或训练 producer。若参数不同但 q=0，则正定性强迫 D=0，构成一致性检查。

若已经分别验证 g₁、g₂，还可由 A 范数三角不等式得到 q≤(√g₁+√g₂)²≤2(g₁+g₂)。直接计算实际 q 通常更紧，且没有额外的平方根表达。

## 3. 明确 feature box 上的统一界

若另外给定同一 feature basis 中的闭 box ℬ=∏[ℓ_j,u_j]，令

\[
H_{\mathcal B}=\frac1N+
\frac1\lambda\sum_j\max\{(\ell_j-\mu_j)^2,(u_j-\mu_j)^2\}.
\]

则对于所有 x∈ℬ，同时有

\[
\|z^\top(\Theta_1-\Theta_2)\|_2^2\le H_{\mathcal B}q.
\]

若 box 仅由已保存 rows 的逐坐标最小/最大值构造，这就是该明确 box 上的数值合同；它不证明新的真实输入会落入 box。无需穷举 box 内的点，证明只使用每个平方项在区间端点达到最大值。

## 4. 与原生数值和动作语义的边界

上述输出差指保存的有限 FP64 参数与 feature 在精确实数算术下的仿射读出差。实际 BLAS、设备或 Q24 原生算子的舍入、溢出和执行布局另由各自数值合同约束，不能直接把本界冒用为那个程序的逐 bit 输出保证。

对于已经另行声明的唯一 argmax 策略，若两个动作各自的实际输出误差都被 ε 限制，并且原动作 gap>2ε，才可推出动作保持。这里只给参数差的仿射输出界，没有假设原 HCSN readout 自动具有本轮 Q24 CellHead 的动作标签、margin 或量化语义。

该推导适合量化同一 epoch 中顺序/分区计算造成的候选差异。跨 epoch 的 feature、目标、mask、normalization 或 ridge 改变时，A、μ、C 和比较对象都须重新建立。原始轨迹授权、source ID 去重、跨 owner 原子合并、真实成本和生产采用仍由它们各自的 owner 合同负责。
