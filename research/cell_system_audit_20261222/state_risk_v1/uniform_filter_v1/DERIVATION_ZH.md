# 连续共享扰动与 Q24 量化：联合目标矩的精确参考

日期：2026-12-22。此阶段处理观测模型本身的误差，补充已有有限 nuisance 网格观察器。源生成器的声明分布是均匀 nuisance 与各坐标独立均匀 sensor 噪声；V2 的观察器则使用高斯似然与从 T 估计的有限网格。噪声漂移家庭的 nuisance 范围为 [-1,1]、sensor 范围为 [-3/4,3/4]，超出 V2 约 ±0.456 的网格范围。来源：[冻结观测定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0440519d1c4d19f864fc79385b306742fb9dc58a/research/cell_system_audit_20261222/state_risk_v1/original/observations.py)、[随机初始事件的新生成器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0440519d1c4d19f864fc79385b306742fb9dc58a/research/cell_system_audit_20261222/state_risk_v1/v2/data.py)、[V2 冻结模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0440519d1c4d19f864fc79385b306742fb9dc58a/research/cell_system_audit_20261222/state_risk_v1/v2/FROZEN_MODEL.json)。

下面给出**声明的连续 Uniform 概率模型及其量化观测**下的精确递推。当前实现是最多 8 步的有理数参考，尚未运行新 T/C/S/E、512 步性能比较或 HIA native。参数来自声明的生成机制，没有把它们记作由 1,536 个 T 样本学习所得。

## 1. 条件似然必须积分量化 bin

设静态 nuisance 为 z∼Uniform[-a,a]，事件 e∈{H,W,R} 服从已声明的先验 p。条件于 z 和事件，各坐标传感器相互独立：

\[
Y_j=\mu_{e,j}+n_j z+\epsilon_j,
\quad n_j\in\{-1,+1\},\quad
\epsilon_j\sim\mathrm{Uniform}[-b,b].
\]

观察到的整数 k_j 是 Q·Y_j 的最近整数，Q=2²⁴。因为 b>0，量化边界点的连续概率为零，ties-to-even 不改变 bin 的概率。令 l_j=(k_j−1/2)/Q、u_j=(k_j+1/2)/Q，则

\[
L_{e,j}(z)=\frac{\left[\min\{b,u_j-\mu_{e,j}-n_jz\}
-\max\{-b,l_j-\mu_{e,j}-n_jz\}\right]_+}{2b},
\qquad L_e(z)=\prod_j L_{e,j}(z).
\]

每个单坐标概率关于 z 是分段仿射函数。其断点来自 bin 两端与 sensor 两端相交的位置；d 个坐标的联合似然是分段次数不超过 d 的多项式。若直接把 k/Q 当作无量化的连续观测，便会把宽 1/Q 的边界斜坡替换成区间指示，从而改变后验。

一个可直接复核的反例使用 Q=4、a=1/2、b=3/4、三个均值 (0,1/4,3/4)、等事件先验，观察 k=0。完整 bin 概率分别为 (32,31,16)/192，所以后验为 **(32,31,16)/79**。连续点密度的后验却是 (2,2,1)/5。代码的独立积分检验得到前者，表明不能删去量化边界后仍称为精确。

## 2. 联合密度与目标矩闭合

记历史后的 nuisance 密度为 f(z)。每个 first/latest 槽保存三个**未归一化矩密度**：

\[
g_v(z)=f(z)\mathbb E[I\mid z,\mathcal H],\quad
g_\mu(z)=f(z)\mathbb E[IV\mid z,\mathcal H],\quad
g_\nu(z)=f(z)\mathbb E[(IV)^2\mid z,\mathcal H].
\]

这与“先把 nuisance 积分掉，再沿用旧目标后验”不同：当前观测会改变 z 的后验，从而重新解释旧目标状态。用每段多项式同时保存 f 和六个 g，正好保留这种联系。

令 A_H=p_H L_H、A_W=p_W L_W、A_R=p_R L_R，x 为当前可见的合法 payload。更新后的未归一化密度为

\[
\tilde f=f(A_H+A_W+A_R).
\]

有效位的两个槽各自满足

\[
\tilde g_v=A_Hg_v+A_Wf.
\]

first 的一阶、二阶矩为

\[
\tilde g_{\mu,f}=(A_H+A_W)g_{\mu,f}
+A_Wx(f-g_{v,f}),
\]
\[
\tilde g_{\nu,f}=(A_H+A_W)g_{\nu,f}
+A_Wx^2(f-g_{v,f}).
\]

latest 对应为

\[
\tilde g_{\mu,l}=A_Hg_{\mu,l}+A_Wxf,\qquad
\tilde g_{\nu,l}=A_Hg_{\nu,l}+A_Wx^2f.
\]

RESET 分支的所有目标矩为零。最后只进行一次全局归一化 Z=∫\tilde f dz，把全部七个密度除以 Z，再逐段解析积分获取目标矩和当前事件后验。对旧状态、当前事件和 nuisance 的关系没有额外独立性近似。

**正确性证明。** 初始 f 为均匀密度，六个目标矩为零。假定上一步各密度代表正确的联合条件矩；给定 z，当前事件与过去目标状态按声明的独立事件模型生成，传感器只依赖当前事件和 z。因此逐事件乘以相应 A 后，H 保留原值，W 按 first/latest 原语更新，R 清零，恰好得到以上七式。全局 Bayes 归一化完成下一步联合条件分布。归纳即可覆盖所有在资源界内且 Z>0 的历史。

## 3. 有限表示与资源边界

所有模型常数、payload 与量化边界为有理数。初始密度为常数；每次乘以次数≤d 的分段多项式、做线性组合并除以一个非零有理数，因此状态一直能精确表示为分段有理系数多项式。

每次最多引入 3×d×2×2=12d 个新断点。第 t 步分段数至多 1+12dt，次数至多 dt；七个密度的系数总数至多 7(1+12dt)(1+dt)。这些界是表示规模上界，不是固定精度或运行时常数界：有理数分子、分母的位数仍可增长。当前 API 明确限制 d≤4、步数≤8、分段≤4096，超出就拒绝，没有截断 z、合并近似状态或静默降低次数。

该参考没有枚举全部 3^t 事件历史。实现按区间切分并执行联合密度的线性更新；只有独立测试的短路径 oracle 才枚举事件路径。后续部署若转为浮点、Bernstein 基或区间数，必须重新给出数值误差与归一化误差界，不能把有理数参考的精确性直接转移过去。

## 4. 独立资格

测试没有复用被测多项式更新或积分器。它枚举潜事件历史，用单独的 scalar min/max 公式计算每个量化 bin 概率，再解有理数矩方程构造 Newton–Cotes 权重，对每段次数已知的多项式进行精确积分。事件路径上的 first/latest 原语也单独实现。

6 项测试全部通过，覆盖一维三步模糊事件、二维正负 nuisance 方向、实际 Q24 四维重合边界、量化后验反例、零概率证据和显式步数上限。实际 Q24 重复边界的似然包含八次多项式；不是只验证了斜坡以外的平坦区域。

| 项目 | 实际结果 |
|---|---:|
| 独立事件路径 | 93 |
| 独立有理积分节点 | 6,987 |
| 独立标量似然计算 | 12,753 |
| 实现测试 | 6 通过，0 失败 |
| wall / CPU | 0.418138107 / 0.409465053 秒 |
| 最大 RSS | 12,928 KiB |
| 新 T/C/S、E、native | 均为 0 |

结果文件保存每个前缀的分段数、次数、系数个数、精确事件概率和六个目标矩。有限测试检查实现，代数证明支撑上述模型内的递推结论。

## 5. 下一步与比较条件

这个结果修复了“真实声明分布是 Uniform、观察器却默认 Gaussian”这一模型层问题的数学参考部分，还没有给出开发任务收益。当前参考使用明确的 shared/shift profile；在线策略不能由 evaluator 直接告知 family。面向实际比较，需要让所有候选与强基线得到同一组已声明 profile、同一历史与同一计算预算，并在未知 IID/shared、噪声幅度及事件规律的混合后验上工作。

因此后续工作依次是：构建含不同 profile 的外层联合后验；实现有界数值表示及独立误差资格；把正确条件模型交给完整剩余时域基线 rollout；先在新冻结开发数据上比较同信息 MAP、保守 HOLD-margin 和状态风险控制。只有候选通过开发选择并锁定预算，才使用新的 E。当前 V2 的负结果和预留 E 均保持不变。
