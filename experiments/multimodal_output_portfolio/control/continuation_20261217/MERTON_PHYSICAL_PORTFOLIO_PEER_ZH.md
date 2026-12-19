# 物理输出组合与 entropic NDU：独立数学审查

## 结论与对象

已全文读取 control_theory 的 MERTON_PHYSICAL_PORTFOLIO_NDU_ZH.md 原版及最终版。最终版 162 行/9952 B，SHA256 38a236bfadb2353ded61a7ab0f9210eaf9516701e7e33abdfe185e0311cfdb1f。本文审查作者自导的有限步条件命题，未重新审阅 Merton 连续时间论文，也未运行模型、优化器、抽样或实验。

结论：式 (1)–(9) 的梯度、Hessian、凹性充分条件、约束解、统一余项与次优误差界成立。最终三项范围修正正确：变化密度下重新倾斜 Q；仿射最优点只需满足新增约束即可、预算等号不排除最优；近似最优点必须属于 K。

## 精确导数

固定不依赖 w 的 P，令 \(Z=E_Pe^{-\eta R}\)、\(J=-\log Z/\eta\)、\(dQ=e^{-\eta R}dP/Z\)。在作者所声明的共同可积支配条件下，允许交换两次微分与期望：
\[
\nabla J=E_Q\nabla R,\qquad
\nabla\log(dQ/dP)=-\eta(\nabla R-E_Q\nabla R).
\]
对第一式再微分，准确得到
\[
\nabla^2J=E_Q\nabla^2R-\eta\operatorname{Cov}_Q(\nabla R).
\tag{P1}
\]

这里的协方差属于倾斜 Q；一般不能代入未经转换的普通 P 协方差。R 必须保留 decoder、费用、continuation 及实际生成 law 对 w 的全部依赖。

固定支持、正密度 \(p_w\) 的版本，令 \(s=\nabla\log p_w\)、\(a=\nabla R-s/\eta\)，并按 \(p_we^{-\eta R}\) 重新倾斜。在对应的支配微分条件下，独立推导还给
\[
\nabla J=E_Qa,\qquad
\nabla^2J=E_Q[\nabla^2R-\eta^{-1}\nabla^2\log p_w]-\eta\operatorname{Cov}_Q(a).
\tag{P2}
\]
这显示作者指出的 score Hessian 与交叉项确实不可省。移动支持另需边界处理；离散 count 或硬 mask 也不能仅靠普通路径导数自动覆盖。

## 凹性与约束解

完整 R 逐路径凹时，(P1) 两项都半负定，J 因而凹。紧 K 与连续 J 保证最大点存在；有效仿射方向的严格负曲率保证唯一性。路径凹是充分条件，并非必要条件；也可直接证明 (P1) 在可行方向半负定，但不能从有限探测点外推全域结论。

可微凹目标的全局最优条件是 \(\nabla J(w^\star)\cdot(w-w^\star)\le0\) 对全部 \(w\in K\)。必要性沿可行线段求右导数，充分性由凹函数的一阶上界得到；一般非凹神经驻点没有该充分性。

对 \(R=w^\top Y-c(w),\ Y\sim N(\mu,\Sigma)\)，精确指数矩给
\[
J(w)=\mu^\top w-c(w)-\tfrac\eta2w^\top\Sigma w.
\tag{P3}
\]
取 \(c=k^\top w,\Sigma\succ0,1^\top w=1\)，驻点满足
\[
\eta\Sigma w^\star=\mu-k-\lambda1,\qquad
\lambda=\frac{1^\top\Sigma^{-1}(\mu-k)-\eta}{1^\top\Sigma^{-1}1}.
\]
该仿射集合虽不紧，正定二次项给 coercivity 和唯一最大点。仿射解若满足新增非负/预算约束，仍为子集最优，哪怕恰在预算边界；不可行时必须解受约束问题。

作者最大化 KKT 式 \(\nabla J-\lambda1-\rho b+\nu=0\)、\(\rho,\nu\ge0\)、\(\rho(b^\top w-B)=0,\nu_iw_i=0\) 的符号正确；加原始可行性后，与该多面体的法锥条件等价。

截零再归一化一般不正确。纯解析例：\(\eta=1,\Sigma=I,\mu=(2,1,-2),c=0\)，仿射解 (2,1,-2) 截零归一化为 (2/3,1/3,0)，J=25/18；simplex 真解 (1,0,0) 的 J=3/2，严格高出 1/9。这里没有运行优化器。

## 余项与近似最优性

真实总体 \(|Y_i|\le M\)、w 位于非负 simplex 时，\(X=w^\top Y\in[-M,M]\)。令 \(f_w(t)=\log Ee^{tX}\)，其三阶导为倾斜分布下的三阶中心矩，故 \(|f_w'''(t)|\le8M^3\) 对全部 w、t 成立。
\[
f_w(-\eta)=-\eta EX+\tfrac{\eta^2}{2}\operatorname{Var}X+\mathcal R,\quad
|\mathcal R|\le\tfrac43\eta^3M^3.
\]
由 \(J=-c-f_w(-\eta)/\eta\)，作者的统一余项 \(\delta=\tfrac43\eta^2M^3\) 正确。样本最大值不能代替总体 M；Gaussian 子类用精确 (P3)，不套用有界支持条件。

在同一 simplex 子集上，\(\|w\|_1=1,\|w\|_2\le1\)，所以
\[
\sup_K|J-\widehat J|
\le e=\delta+e_\mu+\tfrac\eta2 e_\Sigma+e_c.
\]
若 \(\widehat w\in K\) 且真正有全局代理误差 \(\sup_K\widehat J-\widehat J(\widehat w)\le\epsilon_{\rm opt}\)，则在真实最优点与候选点各付一次 e，得到
\[
0\le\sup_KJ-J(\widehat w)\le2e+\epsilon_{\rm opt}.
\tag{P4}
\]
这不依赖估计代理必然凹，但非凹时全局 \(\epsilon_{\rm opt}\) 仍须另证；一次梯度或局部驻点不足。协方差 PSD 投影、费用漂移和候选自适应选择都需落在相应统一误差事件内。

## 动态接线与声明范围

在固定 eta、现金可加且信息时序正确的子类，\(R=r+V_{\rm next}(S')\) 的条件 CE 是一步备份。隐藏累计收益若与未来相关，需要正确的风险加权信息态，不能只因有 encoder 初值就删去过去信息。

固定同一真实转移与费用，当 \(\|V-W\|_\infty\le a\)，指数矩分别被 \(e^{-\eta a}\) 和 \(e^{\eta a}\) 夹住，因此这类真实备份满足 \(\|B(V)-B(W)\|_\infty\le a\)。只有在这些前提下，才能把逐步模型/critic/优化误差接入一般 NDU 账本的 L=1 分支；含一般 \(g_y/g_z\) 的算子仍使用自己的比较与稳定条件。

实际使用均值—方差近似时，线性/总体范围假设必须覆盖包含 continuation 的完整 R，不能只覆盖即时质量。逐路径凹性、连续可分资源、可实现的 K、counterfactual joint law、STOP decoder 和费用都需要实际准入；本稿没有证明当前全模态模型满足它们。

物理组合与动作彩票的反例也成立：在共同 \(Z=\pm1\) 下，\((Y_1,Y_2)=(Z,-Z)\) 的物理半半组合恒为0，CE=0；在观察 Z 前独立随机选一个仍是对称 ±1，CE=\(-\log\cosh(\eta)/\eta<0\)。同时执行的新增费用和资源必须另外计入，不能免费外推收益。

有限步 Gaussian/CARA 解提供的是一个条件子问题，不是已经实现连续时间 Merton 消费/财富模型，也不是全参数神经训练的全局最优解。共享网络不能任意按状态拼接，真实动作和参数可行域不得替换为免费的反馈 oracle。

最终判定：作者有限步公式在明示条件下通过独立审查；实际 Gaussian/凹性、自然任务收益、运行误差与神经训练结果均未据此改成通过。此审查没有新增实验或改变旧 accepted 字段。
