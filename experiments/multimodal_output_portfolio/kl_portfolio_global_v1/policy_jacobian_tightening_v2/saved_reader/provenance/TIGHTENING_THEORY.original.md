# 利用 simplex 与驻点代数收紧最优策略灵敏度区间

## 1. 延续的对象与精度问题

沿用已审 NDU/KL 有限动作目标 F(p)=CE_eta(Q;p)-tau KL(p||p0)，eta,tau>0、正 prior，gamma>0。原保存近似组合 p_hat 及已证明距离 d 给出最优概率盒 P。既有 v1 区间实现已实际通过，但 C03/C05 的 Q 导数误差系数约 0.80691/0.34201，仍需收紧。本文不变更这些原数据、原求解精度或已冻结的新七窗口候选。

以下恒等式针对实数数学模型。令 a_i=exp[-eta(Q_i-q)]、S=sum p_i a_i、w_i=a_i/S、r_i=p_i w_i、v_i=r_i-p_i，

\[
\kappa=\operatorname{Var}_p(w),\quad
\zeta=1-\kappa/(\eta\tau)>0,\quad
T=\frac{\operatorname{diag}p-pp^T}{\tau}
 +\frac{vv^T}{\eta\tau^2\zeta}.
\]

在全部内部、归一化 p 上，T、w、r、v 是隐式公式的代入对象；真正的策略 Jacobian 在最优 p* 处取值。只有下面明确标注的 tau 驻点恒等式要求最优性。

## 2. 单纯形约束下线性量的精确有理范围

给定 l_i<=p_i<=u_i、sum p_i=1，假设 sum l<=1<=sum u。计算 sum c_i p_i 的最小值：从 p=l 开始，将剩余质量 1-sum l 按 c_i 从小到大填入容量 u_i-l_i；最大值反序填入。同系数按原索引处理即可。

证明：若一个较大 c_j 的坐标已得到额外质量而较小 c_i 尚有容量，将两者间最小可转移质量由 j 移至 i，不增加目标。重复至排序填满形式，得到全局最小；最大值同理。有限 n<=5 时仅排序并填充至多 n 项，无数值迭代。所有端点和质量均为原 Fraction。

因此，对原 exp 区间 A_i=[a_i^-,a_i^+]，严格 S 范围可与

\[
[\min_{p\in P\cap\Delta}\sum_i a_i^-p_i,
\max_{p\in P\cap\Delta}\sum_i a_i^+p_i]
\]

相交。这比把全部 P_i 独立相乘后求和保留更多相关性。一样的有限质量填充可用于 r 的已知归一化盒和 Q 的加权均值。它是保存端点上的范围计算；必须在账本中真实记录，不能冒充新的神经网络求解。

## 3. 无相减消去的方差与均值偏差

由 sum p_i=1 得到

\[
\kappa=\sum_{i<j}p_i p_j\frac{(a_i-a_j)^2}{S^2},
\qquad
v_i=\frac{p_i}{S}\sum_{j\ne i}p_j(a_i-a_j).
\tag{1}
\]

第一式是加权方差的成对形式；第二式由 a_i-S=sum_j p_j(a_i-a_j) 得到。两者允许与 v1 的 kappa=sum_i p_i w_i^2-1、v=r-p 区间相交，并保留 kappa>=0 与原全局 kappa<=eta(tau-gamma)。平方必须使用真正区间平方：若区间跨零，下端为零；不得把跨零乘方当独立相乘后错误取正下界。

任一合法 p 上 E_p w=1，因此

\[
T w=\frac{v}{\tau}+\frac{v\kappa}{\eta\tau^2\zeta}
=\frac{v}{\tau\zeta}.
\tag{2}
\]

这些推导均适用于 hat-p 代入，未使用其最优性。

## 4. Q、eta 与 prior logits 的等价公式

既有 J_Q=T[diag(w)-w r^T]，结合(2)，可改写为

\[
J_Q=T\operatorname{diag}(w)-\frac{vr^T}{\tau\zeta}
=\frac{\operatorname{diag}r-rr^T}{\tau}
 +\frac{v\,[r\odot(w-1-\kappa)]^T}{\eta\tau^2\zeta}.
\tag{3}
\]

推导：T diag(w)=(diag(r)-p r^T)/tau+v[r(w-1)]^T/(eta tau^2 zeta)，再代 p=r-v；v r^T 的剩余系数为 (1-1/zeta)/tau=-kappa/(eta tau^2 zeta)。实际实现可与 v1 的矩阵乘积逐项相交；两个恒等式不要求对角化或数值逆矩阵。

令 mu=E_r Q，C=Cov_r(w,Q)。原 b_eta=w/eta^2+w(Q-mu)/eta 满足

\[
J_\eta=\frac{r\odot(Q-\mu)}{\eta\tau}
 +\frac{v}{\eta^2\tau\zeta}
 +\frac{v C}{\eta^2\tau^2\zeta}.
\tag{4}
\]

证明：p^T[w(Q-mu)]=0，而 v^T[w(Q-mu)]=C；将 T 直接作用到这两个向量并用(2)。协方差也有成对形式

\[
C=\sum_{i<j}r_i r_j\frac{a_i-a_j}{S}(Q_i-Q_j)\le0.
\tag{5}
\]

符号来自 eta>0 时指数对 Q 单调递减；不依赖相邻 Q 是否相等。可与常规 E_r(wQ)-E_r(w)E_r(Q) 区间相交。共同平移 Q 不改变(3)-(5)，不对 shifted q 的选择规则额外反传。

先验 logits 仍为 J_ell=tau T。这里的 J 名称在 hat p 处仅表示原隐式公式的代入值，与 v1 对象一致。

## 5. 只在最优点成立的温度恒等式

最优驻点有 log(p_i*/p0_i)=-w_i/(eta tau)-log Z0，且 T1=0。因此

\[
\boxed{J_\tau^*=\frac{v}{\eta\tau^2\zeta}}.
\tag{6}
\]

这一步在区间化之前消去对数和公共归一项。它可以与 v1 最优点 -T log(p*/p0) 的原界相交，减少驻点相关性的丢失。**hat-p 通常不是驻点，不能把(6)套给 hat 估计。**该估计继续使用 -T log(hat p/p0) 和原保存 log 区间，仅允许收紧 T 的数学范围。

## 6. 保持真实覆盖并量化改善

每次收紧均为两个包含同一真实量的闭区间之交。若为空，意味着输入、前提或实现不一致，必须真实失败。v1 和新范围都采用精确 Fraction 或严格向外舍入，因此逐次组合保留覆盖。

新最终导数区间还与已经成功保全的 v1 对应导数区间相交。最优点和 hat 估计两组区间都如此处理，故 v1 的逐项绝对误差上界 max(|L-hat U|,|U-hat L|) 不增加；求和/最大得到的诱导范数上界也不增加。应报告实际收紧比例与绝对值，不将“未增加”当作已达到训练容差。

gamma<=0 的 C02 继续保留原无保证状态。未证明的局部唯一性、硬输出可微性、原始浮点超越函数误差、基础网络训练收益不由本定理推出。进一步提高原优化精度应作为另外预声明的实验，而非改写当前矩阵。

## 7. 实现验收

独立源码只读已固定 ZIP、14768-reader、驻点报告和 v1 Jacobian 完整输出；对四个合法案例计算(1)-(6)，保留 C02 空字段。记录排序质量填充次数、每个完整返回、所有相交与归一恒等式检查、旧新逐项误差比较以及资源实耗。禁止新的 exp/log、模型、codec、目标访问、有限差分或神经优化步骤。保留 v1 全部原件。

本稿为 root 新推导，尚待独立同行审阅和实现。依据是本分支已发表的 policy_differentiation_theory_v1 与 policy_jacobian_enclosure_v1 原式；没有从外部文献复制新公式。
