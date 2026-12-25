# 固定特征 CE 的样本对偶与单样本参数编辑

本文是独立解析推导，没有新增 solver、拟合、采样或运行结果。考虑一个被选 action 的 N≥1 条真实数值行；其它 action 使用各自样本和归一化。feature、target、风险率和 prior 在问题内冻结，unit weights，eta>0、lambda>0。x_i 含 bias，X 的第 i 行是 x_iᵀ，y∈Rᴺ，prior p∈Rᵈ。优化变量为无约束实数 theta；CellHead 的 Q24、参数/输出域、来源与采用条件在部署时另外检查。

## 1. Primal 与精确共轭

令

\[
\ell_\eta(r)=\frac{e^{\eta r}-1-\eta r}{\eta^2},\qquad
J(\theta)=\frac1N\sum_i\ell_\eta(x_i^\top\theta-y_i)
+\frac\lambda2\|\theta-p\|_2^2.
\tag{1}
\]

因为 ell≥0，J 连续，且当 ||theta||→∞ 时 J→∞；Hessian 至少为 lambda I，所以存在唯一有限最优点 theta*。这里 bias 也按同一 prior 正则化。

由共轭定义 `ell*(v)=sup_r [v r−ell(r)]`，当 v>−1/eta 时，一阶条件给 `r=log(1+eta v)/eta`。代回得到

\[
\ell_\eta^*(v)=
\begin{cases}
\displaystyle\frac{(1+\eta v)\log(1+\eta v)-\eta v}{\eta^2},&v\ge-1/\eta,\\
+\infty,&v<-1/\eta.
\end{cases}
\tag{2}
\]

端点按 `0 log 0=0` 延拓，值为 1/eta²：在 v=−1/eta 时，`v r−ell(r)=(1−exp(eta r))/eta²`，其 supremum 在 r→−∞ 得到，但没有有限 r 达到。若 v<−1/eta，同一 r→−∞ 使目标无界。这也说明有限 primal residual 对应的最优 v 一定位于开域。

## 2. 对偶、零 gap 和样本张成空间

设 r0=Xp−y。对任意可行 v∈[−1/eta,∞)ᴺ，Fenchel 不等式给出 J 的下界。对该下界中的 theta 完成平方，得到

\[
\theta(v)=p-\frac{X^\top v}{\lambda N},\qquad
D(v)=\frac1N\sum_i\bigl(v_i r_{0i}-\ell_\eta^*(v_i)\bigr)
-\frac{\|X^\top v\|_2^2}{2\lambda N^2}.
\tag{3}
\]

可直接验证更强的恒等式。令 r=Xtheta−y，则

\[
J(\theta)-D(v)=
\frac1N\sum_i\left[\ell_\eta(r_i)+\ell_\eta^*(v_i)-v_i r_i\right]
+\frac\lambda2\|\theta-\theta(v)\|_2^2\ge0.
\tag{4}
\]

这同时证明弱对偶，且没有交换 min/sup 的隐藏条件。取唯一 primal 最优点并定义

\[
v_i^*=\ell_\eta'(x_i^\top\theta^*-y_i)
=\frac{e^{\eta(x_i^\top\theta^*-y_i)}-1}{\eta}>-1/\eta.
\]

Primal 的一阶条件正是 `Xᵀv*/N+lambda(theta*−p)=0`，所以 theta(v*)=theta*；逐项 Fenchel 等号也成立。(4) 因而给出 `D(v*)=J(theta*)`，直接证明对偶最大值存在且无 gap。

`u log u−u+1` 在 u≥0 上严格凸，因此 D 在整个可行域严格凹，最优 v* 唯一。在开域内，其负 Hessian 为

\[
-\nabla^2D(v)=
\operatorname{diag}\!\left(\frac1{N(1+\eta v_i)}\right)
+\frac{XX^\top}{\lambda N^2}\succ0.
\tag{5}
\]

这不自动给出整个无界域上的统一强凹常数。由 (3)，最优编辑 `theta*−p` 属于实际样本向量的张成空间；对其正交方向，最优参数保持 prior。这个结论针对固定 feature 的线性 head，不假设 X 满秩，也不意味着样本方向覆盖了所有自然输入。

## 3. 单样本只剩一个严格单调方程

N=1，令 a=||x||²>0（bias 为一保证此条件）、alpha=a/lambda、r0=xᵀp−y，z=eta r。由 (3) 与 v=ell'(r)，得到

\[
z+\alpha\operatorname{expm1}(z)=\eta r_0,\qquad
\theta^*=p+\frac{x}{a}\left(\frac z\eta-r_0\right).
\tag{6}
\]

左侧导数为 `1+alpha exp(z)>1`，两端极限分别为 −∞、+∞，所以根唯一。代入 0 和 eta r0 即得根处于它们之间；r0≠0 时严格位于内部。故最优**预测**处于 prior 预测 xᵀp 与标签 y 之间。各个参数坐标则未必位于合法 CellHead 参数域，部署检查仍不能省略。

eta→0 时，r 始终处于 0 与 r0 之间，`expm1(eta r)/eta` 在这个紧区间上一致趋于 r。因此 (6) 的每个收敛子列都满足 `(1+alpha)r=r0`；唯一性给出整个极限

\[
\theta^*\longrightarrow p+\frac{x(y-x^\top p)}{\lambda+\|x\|^2}.
\tag{7}
\]

这就是 G 单样本均值 ridge 的连续参数解；G 的 Q24 舍入和直接整数误差界仍是其独立 eta=0 实现，本文没有把它改成非零 eta 验证器。

形式上令 B=eta r0+alpha，(6) 可写成 `z=B−W0(alpha exp(B))`，W0 为正实参数上的 Lambert W 主支。该式由 `w=B−z`、`w exp(w)=alpha exp(B)` 直接得到。直接计算可能发生 exp 溢出/下溢或 B 与 W 的严重消去，不能把这个形式表达式当成已验证数值算法；本文不实现 Lambert W 或求根器。

单样本的无正则经验 CE 恒等于 y；lambda=0 时，proper loss 的最优预测也是 y，而满足 `xᵀtheta=y` 的参数一般不唯一。正 ridge 下 eta 改变 prior 与这个样本的折中，不能据此宣称已经学会条件随机风险分布。

## 4. Gap 可以验证参数误差，但需要严格数值界

由 J 的 lambda 强凸性及弱对偶，对任意有限 theta 与可行 v，

\[
\|\theta-\theta^*\|_2
\le\sqrt{\frac{2\,[J(\theta)-D(v)]}{\lambda}}.
\tag{8}
\]

如果实际只有数值计算，需合法可行的 v、J 的严格上界和 D 的严格下界，再以 `J_upper−D_lower` 控制 gap。普通浮点差值、把负差截成零、未计入误差的 exp/log，均不能产生这个保证。要验证 Q24 部署参数，应对实际部署 theta 评价该目标；再单独检查参数域、预测量化/输出域及原来源资格。这里的误差是固定经验目标的参数求解误差，不是总体 CE、控制价值或自然任务泛化误差。

## 5. 分片只合并原数据对应的对偶贡献

对互不重叠、完整覆盖同一 action 数据的 shard，冻结同一 X/y/profile、eta、lambda、prior 和对偶坐标身份。节点可以返回

\[
z_k=\sum_{i\in k}x_i v_i,\quad
c_k=\sum_{i\in k}\bigl(v_i r_{0i}-\ell_\eta^*(v_i)\bigr),\quad N_k.
\]

聚合后 N=ΣN_k、z=Σz_k、c=Σc_k，故 `D=c/N−||z||²/(2 lambda N²)`，`theta(v)=p−z/(lambda N)`。**必须先合并 z 再平方**；相加局部范数会丢掉跨 shard 内积，也不能各 shard 重复添加 prior/正则项。不同 action 沿各自 N_a 处理。

这仍要求同一候选/目标身份、精确 sample 去重、当前可读 source、原更正/撤回规则及数值误差处理。不同的 v 或 target critic 会改变贡献，旧摘要不是永久充分统计。对偶坐标数为 N，未必比 d 小；没有实测加速结论。

固定特征的这一个 critic 问题不要求对 encoder 做反向传播；若学习 encoder、改变生成 forward law、使 bootstrap target 随当前参数变化，(1) 已不是同一固定问题，以上对偶不能直接替代相应导数或递归估计。它也没有自动学习一般 NDU driver、Z、跨模态联合 law 或在线最优策略。
