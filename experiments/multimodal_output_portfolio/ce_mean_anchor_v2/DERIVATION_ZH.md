# CE critic 的零风险均值锚定：从已收件的决策缺口到固定 v2

日期：2026-12-18。本稿只处理固定终端 law 与固定多项式特征的 critic。源码、风险设计、费用、Newton 合同和旧结果均来自已收件的 `ce_convex_critic_v1`；v2 不涉及媒体生成或 backbone 训练。

## 1. 旧结果证明了什么缺口

归档 `BASELINE_RESULT_V1.json` 记录两档 entropic 拟合均通过数值比较，但在 `eta=0` 错选 safe，真实 regret 为 `0.25`。独立梯度残差约为 `2.48e-17` 与 `5.61e-17`。这说明准确求解原经验目标与正确恢复决策边界是两件事。

训练使用 32 个正风险中点 `(2j+1)/32`，不含零；每个 action 的预测是 `sum_{k=0}^3 c_k(eta/2)^k`，ridge 对全部系数收费，包括截距。旧解在零点的预测为：

| ridge | safe | risky | 真均值差 risky−safe |
|---|---:|---:|---:|
| `1/64` | `0.45338797259214164` | `0.22703329172942244` | `0.25` |
| `1/256` | `0.4818203921259201` | `0.3944482657804053` | `0.25` |

safe 的真 CE 恒为 `1/2`，处于旧多项式类中；但该真曲线在旧目标的截距梯度为 `lambda/2`，故正 ridge 下它不是经验最优解。risky 的真 CE 是

\[
v_r(\eta)=\frac34-\frac{\log\cosh(7\eta/4)}{\eta},\quad
v_r(0)=\frac34.
\]

其展开含 `eta^5` 及更高阶，不能由三次多项式在整个区间精确表示。有限特征、全曲线拟合和全部系数的 ridge 共同允许截距偏离真实均值。这里没有通过新 ablation 把误差量化归因于某一个因素；已经确定的方法缺口是**模型没有强制保持已知的零风险边界恒等式**。继续降低同一目标的求解残差不能消除这一结构缺口。

## 2. v2 只增加一个仿射约束

记旧训练行 `(eta_i,a_i,X_i,w_i)`，权重为原来的精确 Fraction，和为 1。每个 action 的锚点完全由同一训练行计算：

\[
\widehat\mu_a=
\frac{\sum_{i:a_i=a}w_iX_i}{\sum_{i:a_i=a}w_i}.
\]

本例得到 `mu_hat=(1/2,3/4)`。同一终端 law 在各风险中点重复，所以该聚合合法；这既不是读取验证风险的真值，也不是新增独立样本。多步目标若形如 `X_eta=r+D V_child(s',eta D)`，其 law 可以随 eta 变化，此时必须估计 `E[X_0]`，不能直接混合不同风险的目标行来估计零风险锚点。

固定 `x=eta/2`，令每个 action 的自由特征为 `(x,x^2,x^3)`，两个 action 使用分离的参数块：

\[
q_a(\eta;\beta)=\widehat\mu_a+\psi_a(\eta)^\top\beta,
\qquad \psi_a(0)=0.\tag{1}
\]

这就是旧八系数问题施加 `c_{a,0}=mu_hat_a` 后的六自由参数问题。风险点、三次阶数、两档 ridge、目标 outcome、物理费用与预算全部保持不变。

原 proper loss 为

\[
\ell_\eta(q,X)=\frac{e^{\eta(q-X)}-1-\eta(q-X)}{\eta^2},
\qquad \ell_0(q,X)=\frac{(q-X)^2}{2}.
\]

于是 `ell_eta(mu_hat+psi beta,X)=ell_eta(psi beta,X−mu_hat)`。生产代码用中心化 outcome 直接复用原 solver，再恢复完整八系数预测。接受的迭代仍核验原始未中心化预测域，避免把换坐标当成扩大准入域。

旧目标的完整 ridge 是

\[
\frac\lambda2\|c\|^2
=\frac\lambda2\|\beta\|^2+
 \frac\lambda2\sum_a\widehat\mu_a^2.\tag{2}
\]

第二项不影响自由参数求解，但比较两 arm 的原目标时必须补回。本例固定常数为 `13 lambda/32`。因此 v2 的受约束最优目标可以高于 baseline，同时在决策上改善；报告同时保留这两种结果。没有用删除截距罚项后的较小数值冒称原目标改善。

## 3. 继承强凸性与求解误差界

在固定锚点 `nu` 下，去掉 (2) 的常数，写

\[
F_\nu(\beta)=\sum_iw_i\ell_{\eta_i}
 (\nu_{a_i}+\psi_i^\top\beta,X_i)+\frac\lambda2\|\beta\|^2.
\]

**命题 1。** `lambda>0` 时，实数目标强凸、coercive，存在唯一自由参数最优点 `beta_nu*`，且

\[
\nabla^2F_\nu(\beta)
=\sum_iw_i e^{\eta_i(q_i-X_i)}\psi_i\psi_i^\top+\lambda I
\succeq\lambda I.\tag{3}
\]

**证明。** proper loss 的预测二阶导为 `exp(eta(q−X))>0`；特征对 beta 线性，非负权重与正 ridge 给出 (3)。loss 非负，故 ridge 给 coercivity；严格凸性给唯一性。证毕。这是既有固定特征强凸结论在仿射约束子空间上的直接继承。

若计算梯度 `g_hat` 与真实梯度的范数误差至多 `e_g`，令 `r=||g_hat||+e_g`，则

\[
\|\widetilde\beta-\beta_\nu^*\|\le r/\lambda,
\qquad
F_\nu(\widetilde\beta)-F_\nu(\beta_\nu^*)
\le r^2/(2\lambda).\tag{4}
\]

第一式来自梯度的强单调性，第二式来自强凸下界对任意位移的二次最小化。预测的优化误差至多 `||psi_a(eta)|| r/lambda`；由于 `psi_a(0)=0`，零点完全不承受自由参数优化误差。

源码的 mpmath 70 位直接目标求导提供独立数值残差，不提供形式化 `e_g` 上界。因此结果中的 `r_numeric/lambda` 与目标 gap 数值标为 **conditional residual diagnostics**，`reference_gradient_absolute_error_bound` 保持 null。要将其升级为严格数值证书，还需给出实际梯度误差界。数值重复旧解也按相同原则报告，不能靠更多小数位声称形式证明。

safe 的中心化 outcome 全为零，所以该 action 的 loss 与 ridge 同时在零自由系数处达到最小；由唯一性，safe 的锚定真优化曲线恒为 `1/2`。risky 的完整风险曲线仍有特征/正则偏差，均值锚定不保证全区间零 regret。

## 4. 锚点估计误差如何传播

下面固定同一训练 law、特征、权重和 ridge，只改变锚点。令 `mu` 为目标锚点、`nu` 为使用的锚点，`|mu_a−nu_a|<=epsilon_a<=epsilon`。在生产参数 `beta_tilde` 处记 `q_i=nu_{a_i}+psi_i^T beta_tilde`，定义可计算的

\[
D_\nu(\epsilon;\widetilde\beta)
=\sum_iw_i\|\psi_i\|
 e^{\eta_i(q_i-X_i)+\eta_i\epsilon}.\tag{5}
\]

**命题 2。** 若 `||grad F_nu(beta_tilde)||<=r`，则

\[
\|\widetilde\beta-\beta_\mu^*\|
\le\frac{r+\epsilon D_\nu(\epsilon;\widetilde\beta)}{\lambda},\tag{6}
\]
\[
|q_a(\eta;\widetilde\beta,\nu)-q_a(\eta;\beta_\mu^*,\mu)|
\le\epsilon_a+\frac{\|\psi_a(\eta)\|}{\lambda}
 [r+\epsilon D_\nu(\epsilon;\widetilde\beta)].\tag{7}
\]

**证明。** proper loss 的梯度对预测的导数为 `exp(eta(q−X))`。沿锚点 `nu+t(mu−nu)` 积分，且 `eta_i>=0`，得到

`||grad F_mu(beta_tilde)−grad F_nu(beta_tilde)|| <= epsilon D_nu`。

自由参数的 ridge 梯度不随锚点改变。将此梯度差代入 (4) 的参数距离式得到 (6)；再对仿射预测用三角不等式得到 (7)。证毕。若使用近似梯度，`r` 应包含 `e_g`，而非只取显示出的数字。

`||psi_a(eta)||<=sqrt(3)*eta/2`，因此自由参数误差向预测的传播在零风险附近线性消失；零点有精确关系

\[
q_a(0;\widetilde\beta,\nu)-\mathrm{CE}_0(X_a)
=\nu_a-\mu_a.\tag{8}
\]

(7) 仅控制锚点改变及求解误差，不包含同时改变经验 law 的统计误差。相对真实 CE，还须另加正确锚点下的固定特征/正则偏差；若 empirical-to-population 梯度另有统一界，可在分子继续加入该项。无需假设锚点与拟合数据独立才能使用上述确定性条件界。

若均值来自每个 action 内 `n_a` 个真正独立、有界的样本，支持宽度为 `R_a`，可使用

\[
\epsilon_a=R_a\sqrt{\frac{\log(2M/\alpha)}{2n_a}}
\]

与 union bound 获得 M 个均值同时至少 `1−alpha` 的覆盖；依据是 [Hoeffding (1963)](https://doi.org/10.1080/01621459.1963.10500830) 的有界独立变量尾界。重复同一 outcome law 的风险 quadrature 行不是新的独立样本。本例是完整已知 law 的精确积分，所以均值积分误差为零，不在结果中虚构采样置信区间。

## 5. 对动作选择的可证明影响

给定正确物理 mask，设实际选择为最大预测均值。在零风险时，最优 action `a*` 与所选 action `a_hat` 满足

\[
\mu_{a^*}-\mu_{\hat a}
\le\epsilon_{a^*}+\epsilon_{\hat a}
\le2\max_a\epsilon_a.\tag{9}
\]

证明是把真实均值差拆成两个估计误差与一个非正的预测差。本例 `B=2` 时真实差为 `1/4`；若 `epsilon_safe+epsilon_risky<1/4`，锚定预测严格选 risky。当前精确均值使零风险 regret 精确为零；`B=1` 仍只能选 safe。

连续性还给出一个非零风险邻域。记两个拟合多项式的 Lipschitz 常数之和为 `L_q`，旧 binary64 预测误差包络之和为 `e_fp`。本例真实 risky−safe 至少为 `1/4−(49/32)eta`，拟合分数差至少为 `1/4−L_q eta−e_fp`。因此，当

\[
0\le\eta<\min\left\{\frac8{49},\frac{1/4-e_{\rm fp}}{L_q}\right\}
\]

且分子为正时，两种排序均严格偏向 risky；`L_q=0` 的第二上界视为无穷。这是可由拟合系数计算的充分邻域，不等于识别整条最优切换边界，也不保证最大 regret 一定降低。

## 6. 固定实验如何评价这次改动

v2 恰有四个 fit：baseline 原八自由系数与 anchored 六自由系数，各用 `lambda=1/64,1/256`。原 proper loss、32 中点训练设计、40 次 Newton 上限和原费用 `(1,2)` 保持。原 33 点风险网格保留，另在采样或拟合前固定 `eta=j/2048,j=0..4096` 的 4097 点诊断网格；它不是独立内容测试或新的泛化样本。

所有生产系数、完整原目标、自由参数目标、固定均值 ridge 常数和迭代 trace 在参考计算前保存。随后从原始未中心化 outcome 直接构造 70 位目标并求导；anchored 只对六个自由坐标检查 stationarity，截距方向的非零导数是约束问题的正常现象。

每个 fit 保存零点和全网格预测、实际 strict-argmax 选择及真 regret。全域误差继续调用未修改的 `curve_bounds.py`：其有理包围、真实 CE 的 `49/32` Lipschitz 界和浮点假设原样继承。新增密网格只提供更细的数值诊断，没有替换原全域证据。

结果分别记录“四个预定 fit 已尝试”和“所有数值检查通过”。任一失败、任一正 regret，以及 constrained objective 高于 baseline 都保留；不改变 seed、费用、风险区间、特征阶数、ridge 或更新上限，不把反复运行到通过当成改进。

这次改动闭合的具体缺口是：在固定训练 law 的均值可获得时，critic 不再因正风险拟合与 ridge 改写零风险的数学边界。正风险的逼近误差、未知 law 的统计误差，以及实际生成系统的条件数据仍需要分别评价。
