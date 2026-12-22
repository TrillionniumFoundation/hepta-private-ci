# 固定 CVaR 阈值下的风险 promise 增广物理时钟：等价提升、生成元与条件验证

状态：SOURCE ONLY。本文证明一个受明确假设约束的连续模型；没有运行新的资格、训练、云任务或真实多模态模型。
新增内容是风险坐标与物理扩散共享噪声后产生的交叉项及其条件消元。原有限树 aggregator 与本文 BSDE driver 并不自动等价。

## 1. 对象、条件与费用

固定尾质量 \(\tau=1-\alpha\in(0,1)\)、CVaR 阈值 \(K\) 和根选定的 \(\eta\)。令
\[
H=(L_\sigma-\eta)^+,\qquad z_0=\tau(K-\eta),\qquad 0\le H\le M<\infty .
\]
其中 \(\sigma\le T\) 是完成结算的停止时刻；\(L_\sigma\) 含既付、规划、执行、失败及最终提交的全部声明损失。假设 \(L_\sigma\) 可积，\(M\) 对本节全部可实施控制统一有效。
固定 \(\eta\) 的约束为 \(\mathbb E[H]\le z_0\)，它保证 \(\operatorname{CVaR}_\alpha(L_\sigma)\le K\)。只有根上另做 \(\eta\) 优化并满足阈值见证的存在条件，才覆盖完整 CVaR 可行集；执行中不重置 \(\eta\)。
若 \(z_0<0\)，该固定阈值不可行；若 \(z_0\ge M\)，hinge 约束冗余，可用有效 promise \(r_0=M\)。下文处理 \(0\le r_0=z_0\le M\)；\(M=0\) 时取 \(R\equiv0\)。
在允许控制使用的观测滤过 \((\mathcal F_t)\) 上，\(W\) 为物理概率 \(\mathbb P\) 下的 \(m\) 维标准 Brownian，滤过满足通常条件及相对于 \(W\) 的 predictable representation property。完备性本身不推出该表示性质。
若 \(\mathcal F_0\) 含输入、校准或其他公开信息，以下命题逐条件态使用 \(\mathbb E[H\mid\mathcal F_0]\le r_0\)；单独的无条件不等式不够。要保留跨输入的无条件约束，必须另行分配 \(\mathcal F_0\)-可测预算并控制其根期望。
固定 \(\eta\) 必须对应所要保证的同一个根总体；随初始世界改变 \(\eta\) 的条件 CVaR 保证不自动给出混合总体保证。反例：\(\alpha=1/2,K=1\)，公平选择 A/B；A 中 \(L=1,\eta_A=1\)，B 中 \(L=5\) 的概率为 \(1/10\)、其余为0、\(\eta_B=0\)。两条件 CVaR 均为1，混合总体却为 \(7/5\)。
令 \(X\) 是充分的物理状态，\(C\) 为已付资源账本，\(B\) 为剩余硬资源。连续段满足
\[
dX=b^a\,dt+\Sigma^a dW,\qquad dC=c^a\,dt,\qquad dB=-c^a\,dt,\quad c^a\ge0 .
\]
费用单位在 \(B,C,c\) 中一致；损失 \(L\) 使用累计 \(C\)。若效用也扣资源费用，要固定其独立计价规则，不能在同一个效用中重复扣费。多资源以向量账本替换。
假设控制可预测、SDE 有适用的存在唯一性和积分条件、硬预算与完成预留逐路径满足；模型/codec/费用版本固定。encoder 必须已受理并计费，或作为首个受理动作纳入状态，不能免费生成 \(X_0^\theta\)。
本节的原物理控制类允许完整合法历史策略。若原类只准某个窄 Markov actor，新增 \(R\) 反馈可能扩大策略类，不能据下面的提升声称该窄类也等价。

## 2. K1：有界 martingale promise 的等价提升

固定任一物理控制及结算规则 \((a,\sigma)\)，假设 \(H\) 为 \(\mathcal F_\sigma\)-可测。给定时刻 \(t\le\sigma\) 的 \(\mathcal F_t\)-可测 \(r\in[0,M]\)，则
\[
\mathbb E[H\mid\mathcal F_t]\le r
\quad\Longleftrightarrow\quad
\exists\,R_s=r+\int_t^{s\wedge\sigma}\nu_u^\top dW_u:
\quad R\in[0,M],\ R_\sigma\ge H .
\]
这里 \(\nu\) 可预测、平方可积，且 \(R\) 是真 martingale；结算后 \(\nu=0\)。

证明：记 \(h=\mathbb E[H\mid\mathcal F_t]\)。在 \(\{h<M\}\) 上取
\[
\kappa=\frac{r-h}{M-h},\qquad Q=H+\kappa(M-H).
\]
于是 \(0\le\kappa\le1\)、\(H\le Q\le M\)、\(\mathbb E[Q\mid\mathcal F_t]=r\)。在 \(\{h=M\}\) 上，\(H=M\) 条件几乎处处且 \(r=M\)，取 \(Q=M\)。
令 \(R_s=\mathbb E[Q\mid\mathcal F_{s\wedge\sigma}]\)。有界性与表示性质给出所需连续版本和 \(\nu\)，且 \(R_\sigma=Q\)。这也处理严格富余 \(r>h\)，无需使 \(R\) 超过 \(M\)。
对任意 \(t\le\theta\le\sigma\) 的停止时刻，条件等距给出
\[
\mathbb E\!\left[\int_\theta^\sigma|\nu_u|^2du\mid\mathcal F_\theta\right]
=\operatorname{Var}(Q\mid\mathcal F_\theta)\le R_\theta(M-R_\theta)\le M^2/4 .
\]
因此该积分 martingale 为 BMO。反向由有界 martingale 的可选抽样得 \(\mathbb E[H\mid\mathcal F_t]\le\mathbb E[R_\sigma\mid\mathcal F_t]=r\)。证毕。
特别地，若 \(\mathcal F_0\) 已知公平 Bernoulli \(U\)、\(H=MU\)，则无条件 \(\mathbb EH=M/2\) 不支持恒定 \(r_0=M/2\) 的条件提升：在 \(U=1\) 上必须有 \(r_0\ge M\)。

\(\nu\) 是条件责任分配的辅助变量，不是新的 GPU 动作、效用权重或概率测度。提升不改变 \(\mathbb P\)，也不构造一个可学习的精确条件均值。计算该分配的实际费用必须包含在物理动作 \(a\) 的实现合同中。
在任意后继停止时刻 \(\theta\)，始终有 \(\mathbb E[H\mid\mathcal F_\theta]\le R_\theta\)。条件重规划须继承 \(R_\theta,\eta\)，再满足对应终端约束；按可测拼接条件连接的可行后续保持根约束。
若每次直接重算一个新条件 CVaR 限额，则并非这个承诺问题。\(R\) 可以逐路径上升；它不是必须逐路径递减的现金余额。

## 3. STOP、吸收与真正的可行域

这里的 \(\sigma\) 是费用和损失已结算的时刻，不是“发出取消请求”的时刻。结算后冻结 \(X,C,B,R\)，令 BSDE driver 为零；未决失败、异步费用或未交付载荷不能提前终点化。
若立即 STOP 需确定费用 \(k\)，先要求 \(B\ge k\)，用结算映射更新 \(C+k,B-k\) 及完成状态，再计算 \(G_{\rm stop}\) 与 \(H_{\rm stop}=(L_{\rm stop}-\eta)^+\)。只有 \(H_{\rm stop}\le r\) 才能用这一停止障碍。
立即结算映射只用于终端 \(G_{\rm stop},H_{\rm stop}\)；Itô 验证积分至映射前并使用该终值。若映射后还继续控制，须另列跳转算子。
随机/延迟 STOP 应作为实际控制段或明确的联合转移核，不能用平均费用替代逐路径预留。
定义 \(\mathcal D_\eta\) 为存在满足全部硬约束及终点 \(R_\sigma\ge H\) 的延续策略的增广状态域。它通常严格小于 \(B\ge0,\ 0\le r\le M\) 的矩形。
若最小条件 hinge \(m_\eta(t,x,C,B)\) 的下确界可达到，则风险下边界可写成 \(r=m_\eta\)；不能在不证明达到性的情况下把整个闭上图都宣布可行。
有界 martingale 一旦到达 \(R=0\) 或 \(M\)，其后必须分别恒为0或 \(M\)，因而 \(\nu=0\) 几乎处处。前者还要求以后 \(H=0\)；端点吸收并不能代替 \(\mathcal D_\eta\) 内部其他边界的检查。

## 4. K2：生成元与一般递归 driver

定义效用 BSDE
\[
Y_s=G(X_\sigma,C_\sigma,B_\sigma)+\int_s^\sigma f(u,X_u,C_u,B_u,a_u,Y_u,Z^Y_u)du-\int_s^\sigma (Z^Y_u)^\top dW_u .
\]
原 driver 与终值不额外依赖辅助 \(\nu,R\)；否则提升同时改变了原目标。逐控制假设 BSDE 在声明解类存在唯一解并具有比较性质。
令 \(V(t,x,C,B,r;\eta)\) 是提升后可行控制的最大效用；只在真正可行域内讨论。对候选光滑函数 \(v\)，Itô 公式严格给出
\[
\mathcal L^{a,\nu}v=b^a\!\cdot v_x+c^a(v_C-v_B)
+\tfrac12\operatorname{tr}(\Sigma^a\Sigma^{a\top}v_{xx})
+\nu^\top\Sigma^{a\top}v_{xr}+\tfrac12|\nu|^2v_{rr},
\qquad Z^v=\Sigma^{a\top}v_x+\nu v_r .
\]
其中 \(v_t\) 另列。交叉项没有额外的 \(1/2\)，因为两个对称协方差块各贡献一半；\(B,C\) 是有限变差，故没有它们的二阶项。
在允许继续且局部控制集合为 \(\mathcal K_\eta(t,x,C,B,r)\) 时，对应候选 Bellman 算子为
\[
v_t+\sup_{(a,\nu)\in\mathcal K_\eta}
\{\mathcal L^{a,\nu}v+f(t,x,C,B,a,v,\Sigma^{a\top}v_x+\nu v_r)\}.
\]
\(\mathcal K_\eta\) 必须保持风险可行域、物理预算和完成责任。它不是未经证明的“任意 \(a\) 加任意 \(\nu\)”。
有可实施立即 STOP 时，候选障碍式为
\[
\max\{G_{\rm stop}-v,\ v_t+\sup_{(a,\nu)\in\mathcal K_\eta}[\mathcal L^{a,\nu}v+f(\cdots)]\}=0 .
\]
停止项只在其准入域有效。在 \(T\) 已结算且 \(H\le r\) 的终端域取 \(v=G\)；域外为不可行，不将 \(-\infty\) 当作可作微分的边界数据。

## 5. K3：光滑验证，而非声称已证明全局 DPP

假设 \(v\) 有上述 Itô 正则性，沿所有可行受控过程具有所需可积性，且属于允许下述非负可积余项的比较解类；对全部继续控制，\(v_t+\mathcal L^{a,\nu}v+f(\cdots)\le0\)，并在可停止处 \(v\ge G_{\rm stop}\)。
在连续存续区间沿任一可行路径令 \(\widehat Y=v(S)\)、\(\widehat Z=Z^v\)、\(k=-(v_t+\mathcal Lv+f)\ge0\)。Itô 给出 \(d\widehat Y=-(f(\widehat Y,\widehat Z)+k)dt+\widehat Z^\top dW\)，终值不低于实际 \(G\)。
由假设的 BSDE 比较性质，\(v\ge Y^{a,\sigma}\)，故 \(v\) 是最优值的上界。必要时先在紧子域停止，再以已假设的可积性通过极限。
若还存在可预测反馈 \((a^*,\nu^*)\) 与停止规则，其闭环真实可行，途中 \(k=0\)、结算时 \(v=G\)，则同一 Itô 过程解原 BSDE；唯一性给出 \(v=Y^*=V\)。
这证明的是给定光滑候选及可行达到者的验证定理。它不证明候选存在、全局光滑性、可测选择、DPP、viscosity 比较或边界解唯一性。
对二次 driver，必须另确认有界解及适用的 BMO/比较条件；K1 的风险积分 BMO 不自动证明全部效用积分 \(Z^Y\) 的条件。

## 6. K4：entropic driver 的局部消元与修正曲率

取明确的新 driver profile
\[
f=g^a-\lambda_c c^a-\delta Y-\tfrac{\rho}{2}|Z^Y|^2,\qquad \rho\ge0 .
\]
\(\lambda_c\) 是资源价格，不是 NDU adjoint。这里不把该 driver 与旧有限树 aggregator 或任意有折扣的终局 entropic CE 混同。
固定当前 \(v\) 的导数，定义
\[
Q=v_{xx}-\rho v_xv_x^\top,\quad e=v_{xr}-\rho v_rv_x,\quad
A=v_{rr}-\rho v_r^2,\quad d=\Sigma^{a\top}e .
\]
则 Hamiltonian 中与 \(\nu\) 有关的全部项恰为
\[
d^\top\nu+\tfrac A2|\nu|^2 .
\]
这是展开 \( -\rho|\Sigma^{a\top}v_x+\nu v_r|^2/2\) 与生成元交叉项后的结果；遗漏任何一项都会改变 \(d,A\)。
若 \(A<0\)，且该可行域内部的局部 \(\nu\) 优化确实无活动限制，则配方得到
\[
\nu^*=-d/A,\qquad
\sup_\nu(d^\top\nu+A|\nu|^2/2)=-|d|^2/(2A).
\]
相应二阶项为
\[
\tfrac12\operatorname{tr}(\Sigma^a\Sigma^{a\top}\widehat Q),
\qquad \widehat Q=Q-ee^\top/A .
\]
这是块矩阵 \(\begin{pmatrix}Q&e\\e^\top&A\end{pmatrix}\) 对 \(A\) 的 Schur 补。由于 \(A<0\)，修正是加上半正定项，不能描述成自动增加凹性。
\(\rho\ge0\) 不保证 \(A<0\)。若 \(A=0,d=0\)，局部表达式与 \(\nu\) 无关；若 \(A=0,d\ne0\) 或 \(A>0\)，无约束局部 supremum 无界，不能套用上式，也不据此宣称真正受约束价值无穷。
当存在 \(\nu\) 资格限制时，须保留受约束最大化；形式 \(\nu^*\) 的逐点解并不保证它能在整个时间区间保持 \(R\in[0,M]\) 或终点责任。

## 7. K5：独立物理时钟何时仍为线性配置

设各 Brownian 创新独立，\(\Sigma^a\) 的第 \(i\) 列为 \(\sqrt{a_i}\sigma_i\)，且
\[
b^a=b_0+\sum_i a_i b_i,\quad c^a=c_0+\sum_i a_i c_i,\quad g^a=g_0+\sum_i a_i g_i,\quad
a_i\ge0,\quad\sum_i a_i\le U .
\]
在K4自由消元有效、上述系数对 \(a\) 仿射、且可行性不再缩小该单纯形的点，消元后 Hamiltonian 等于与 \(a\) 无关的项加
\[
\sum_i a_i\kappa_i,\qquad
\kappa_i=g_i+b_i\!\cdot v_x+c_i(v_C-v_B-\lambda_c)+\tfrac12\sigma_i^\top\widehat Q\sigma_i .
\]
证明：\(\Sigma^a\Sigma^{a\top}=\sum_i a_i\sigma_i\sigma_i^\top\)，代入上一节即可；同时 \(\nu_i^*=-\sqrt{a_i}\sigma_i^\top e/A\)。风险坐标的消元本身没有产生独立通道之间的 \(\sqrt{a_i a_j}\) 项。
对 \(U>0\)，若 \(\max_i\kappa_i>0\)，全部最优解将总量 \(U\) 分配给最大系数通道；唯一最大时为角点。若最大值小于0，只取 \(a=0\)；若最大值为0，任意仅支持于零系数通道、总量不超过 \(U\) 的配置均最优。
这个角点结论只属于上述局部 Hamiltonian。相关创新、非仿射吞吐/费用、规划成本依赖 \(\nu\)、最低服务率、动作切换或风险边界限制均可能改变它。\(a=0\) 仍可支付 \(c_0\)，不是免费 STOP。

## 8. 内部与边界不可混用

若可行域的光滑下边界是 \(r=m(t,x,C,B)\)，边界不越界的必要局部条件为
\[
\nu=\Sigma^{a\top}m_x,\qquad
m_t+b^a\!\cdot m_x+c^a(m_C-m_B)+\tfrac12\operatorname{tr}(\Sigma^a\Sigma^{a\top}m_{xx})\le0 .
\]
证明：对 \(R-m\) 用 Itô；边界处法向扩散必须为零，法向漂移必须非负。这些是声明正则条件下的必要条件，不是任意可行域的完整 invariance 充分定理。
若同一继续区域的 \(m\) 还满足 minimum-risk HJB，则每个继续动作的上述算子均非负；该风险下边界可用动作还须使它等于0。这仍不证明最小值达到、全局可行性或反馈适定性。
因此即使 \(0<r<M\)，也可能已位于风险可行域边界，不能应用自由 \(\nu^*\)。数值实现也不能把越界 \(R\) 直接 clip 后仍声称原 martingale 等式成立。

## 9. 与实际生成系统的接入边界

第一接口须返回固定 \(\eta,M\)、真实物理核、允许观测滤过、累计 \(C\)、预算/完成预留，以及可核对的 risk promise；critic/求解/日志费用先受理。\(R,\nu\) 不替代真实 \(\mu p\) 或递归 adjoint。
即时 categorical token、外部独立 randomizer 或公开事件跳跃未由上述连续 Brownian 模型覆盖；需要联合跳转预算核，或增加相应 compensated jump martingale 和非局部生成元。
若真实 \(H\) 在允许信息下尚不可知，不能偷偷扩大到全知滤过。可另以准确的条件 hinge \(\mathbb E[(L-\eta)^+\mid\mathcal F_\sigma]\) 建模并核对表示条件，不能换成 \((\mathbb E[L\mid\mathcal F_\sigma]-\eta)^+\)。此时保持的是根期望约束；终点逐路径支配对象已换成该条件 hinge，不能仍宣称支配未观测的真实 \(H\)。
本节固定模型/控制版本。训练仍需保留 \(X_0^\theta\)、\(b,\Sigma,L,G,f\) 的完整参数链；近似条件均值、学习风险覆盖和可实施的 \(\nu\) 估计需要新的误差控制，存在性证明不提供这些量。
由此闭合的是增广生成元与条件光滑验证，不是一般NDU目标等价、真实四模态控制器、全局 PDE 求解或305世界评价。

## 10. 已读取的一手数学背景

期望约束通过受控 martingale 提升为 almost-sure target 是既有 stochastic-target 方法；本文给出其有界 hinge、共享噪声、费用状态和指定 BSDE profile 的明确特化，而非该方法的首创主张。

- Bouchard–Elie–Imbert，*Optimal Control under Stochastic Target Constraints*，§5.1、Lemma 5.1；内部/边界区别见§1：[作者论文 PDF](https://www.ceremade.dauphine.fr/~bouchard/pdf/BEI09.pdf)
- Bouchard–Dang，*Optimal Control versus Stochastic Target Problems: An Equivalence Result*，Lemma 2.1、Remark 2.2：[作者论文 PDF](https://www.ceremade.dauphine.fr/~bouchard/pdf/BD10note.pdf)
