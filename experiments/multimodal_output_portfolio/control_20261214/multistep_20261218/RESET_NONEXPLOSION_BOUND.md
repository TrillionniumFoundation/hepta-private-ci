# 有界反馈扩散下 reset 次数：非爆炸与截断的条件边界

本说明接续 [FIRST_PASSAGE_BUDGET_DERIVATION.md](FIRST_PASSAGE_BUDGET_DERIVATION.md) 第8–10节。有限物理时域本身不保证决策次数有统一上界。本页用指数超鞅和停止时刻方法给出一组足以排除有限时间内无限 reset 累积的条件，以及次数尾界；不声称新的通用 renewal 定理，没有运行新的神经网络实验。

## 1. 过程与假设

固定有限物理截止时间 \(H>0\)，有限个 cell \(m=1,\ldots,M\)。每个 cell 只在连续轨迹达到本周期的上阈值时发生一次 reset。周期阈值可在周期开始时依据历史选择，随后保持不变；初始距离与每次 reset 后距离均满足 \(a_{m,n}\ge a_*>0\)。在两次本 cell 的 reset 之间，以 reset 后位置为零，进展过程满足

\[
dY^m_t=\mu^m_tdt+\sigma^m_t\cdot dW_t,\qquad
\mu^m_t\le\bar\mu<\infty,\qquad
\|\sigma^m_t\|^2\le\bar\sigma^2<\infty.
\tag{1}
\]

假定系数可预见、每一有限段上的过程与停止时刻良定义，局部可积性足以应用 Itô 公式和局部化。可用有界、适当正则的反馈系数满足这些前提。取 \(\bar\sigma>0\) 作为上界，即使部分实际噪声为零也允许。

不同 cell 可以共享 Brownian 噪声、互相影响反馈控制，参数也可随观察改变。证明不要求独立、周期 iid 或常系数。它要求周期内状态连续、没有额外向上跳跃；其他 cell 的消息只能通过满足 (1) 的连续系数作用。直接跳改 latent、周期内移动阈值或立即触发 reset 的机制须重新分析距离过程。

停止 cell、结束任务或耗尽预算只会减少计数。以下先在未强制停止的包络模型上建立上界。不消耗时间的任意 controller 空动作不属于本 reset 计数，须有独立的事件上限或进展规则。

## 2. 每个周期的条件 Laplace 上界

对任意 \(s>0\)，定义

\[
\theta_s=\frac{\sqrt{\bar\mu^2+2\bar\sigma^2s}-\bar\mu}{\bar\sigma^2}>0,
\qquad q_s=e^{-a_*\theta_s}<1.
\tag{2}
\]

设周期在停止时刻 \(R\) 开始，\(\tau\) 为从该时刻到本 cell 下次触及上阈值的持续时间，永不命中记为无穷。则

\[
\mathbb E[e^{-s\tau}\mathbf1_{\{\tau<\infty\}}\mid\mathcal F_R]\le q_s.
\tag{3}
\]

**证明。** 在本周期内部，\(L_u=\exp(\theta_sY_{R+u}-su)\) 的 Itô 漂移为
\(L_u(\theta_s\mu_{R+u}+\tfrac12\theta_s^2\|\sigma_{R+u}\|^2-s)\le0\)，因为 (2) 满足 \(\theta_s\bar\mu+\tfrac12\theta_s^2\bar\sigma^2=s\)。局部化后的非负过程为超鞅。对命中、有限时间及局部化停止时刻取最小值，条件 Fatou 去除局部化与有限时间限制，得
\(\mathbb E[e^{\theta_sa_{m,n}-s\tau}\mathbf1_{\{\tau<\infty\}}\mid\mathcal F_R]\le1\)。距离在 \(\mathcal F_R\) 中已知且至少为 \(a_*\)，即得 (3)。非命中分支的非负项仅被舍去，没有将 defective hit law 重新归一。证毕。

常系数、固定距离恰等于相应上界时，(3) 与标准首达 Laplace 变换一致。这里的用途是在历史依赖控制、共享噪声下仍能接续统一条件上界，不把随机耗时换成平均耗时。

## 3. 次数尾界与非爆炸

令 \(R^m_n\) 为 cell \(m\) 第 \(n\) 次 reset 的绝对时刻，初始时间为0，未发生则记为无穷。对 (3) 反复用塔式法则，
\(\mathbb E[e^{-sR^m_n}\mathbf1_{\{R^m_n<\infty\}}]\le q_s^n\)。于是

\[
\mathbb P(N_m(H)\ge n)\le\min\{1,e^{sH}q_s^n\},\quad
N_m(H)=\#\{n:R^m_n\le H\}.
\tag{4}
\]

右侧随 \(n\to\infty\) 趋零，因此 \(N_m(H)<\infty\) 几乎处处。若总次数 \(N(H)=\sum_mN_m(H)\ge n\)，某个 cell 至少发生 \(\lceil n/M\rceil\) 次；无需独立性，

\[
\mathbb P(N(H)\ge n)\le\min\{1,M e^{sH}q_s^{\lceil n/M\rceil}\},\qquad
\mathbb EN(H)\le M e^{sH}\frac{q_s}{1-q_s}.
\tag{5}
\]

可对 \(s>0\) 取下确界收紧这些界。几乎处处有限不等于确定性有界：纯噪声模型仍可能在很短时间完成任意给定有限次数。若只有 reset 后有统一距离，而初始状态任意接近阈值，则先免计每个 cell 的第一次 reset，对剩余次数应用同一界，总次数额外至多 \(M\)。

对任意 \(r>0\)，当 \(e^r q_s<1\) 时，非负整数的尾和恒等式给出

\[
\mathbb E e^{rN_m(H)}
\le1+(e^r-1)e^{sH}\frac{q_s}{1-e^r q_s}.
\tag{6}
\]

因 \(q_s\to0\) 随 \(s\to\infty\)，任何有限 \(r\) 都能选到合法 \(s\)。对总次数用 Hölder，
\(\mathbb E e^{r\sum_mN_m}\le\prod_m(\mathbb Ee^{rMN_m})^{1/M}\)，以 (6) 中的 \(rM\) 得到有限上界。共享噪声不破坏该步骤。次数有所有正指数矩仍不证明任意终端 payoff 指数可积；未命中位置的负四次方价值仍有原文所示的问题。

## 4. 物理预算的确定性界

若每次实际 reset 至少支付共享物理预算中的 \(k_*>0\)，所有其他物理费用非负，且始终保留输出费 \(e_B\)，则

\[
N(H)\le\left\lfloor\frac{B_0-e_B}{k_*}\right\rfloor.
\tag{7}
\]

此界不需要扩散假设，依赖逐路径真实扣费及预算合法性。平均 reset 费、效用价格、风险折扣或可趋零的费用均不能替代统一正下界。未纳入实际计量的硬件开销不能用于宣称 (7) 已成立。

## 5. 截断误差的适用范围

(4)–(6) 控制次数非爆炸和矩；它们不自动给出状态相关风险、逐步折扣、内层控制可变的一般动态 NDU 截断误差。

额外明确以下合约：固定 \(\rho\ge0\)，一次全局 \(CE_\rho\) 评价共同路径上的终值；完整策略与次数上限 \(K\) 的策略在 \(\{N(H)\le K\}\) 上产生相同 payoff；二者 payoff 都在同一 \([m_0,m_1]\) 中。设跨度 \(R=m_1-m_0\)、\(p_K=\mathbb P(N(H)>K)\)，则

\[
|CE_\rho(X)-CE_\rho(X_K)|\le\frac{e^{\rho R}-1}{\rho}p_K\quad(\rho>0),
\qquad |\mathbb EX-\mathbb EX_K|\le R p_K\quad(\rho=0).
\tag{8}
\]

**证明。** 两个指数 payoff 只在尾事件上不同，故期望之差至多 \((e^{-\rho m_0}-e^{-\rho m_1})p_K\)。两个期望至少为 \(e^{-\rho m_1}\)，用 \(|\log x-\log y|\le|x-y|/\min(x,y)\) 得 (8)。风险中性式直接按尾事件分解。共同前缀耦合及 payoff 界是前提，不可把不同 law 的实验当成同一前缀。证毕。

若实现是在第 \(K\) 次 reset 后立即截断，通常只能保证 \(\{N(H)<K\}\) 上相同，必须将尾事件改为 \(\{N(H)\ge K\}\)。不能忽略达到上限后仍可能产生的无事件费用／终值而误用严格大于的尾概率。

固定风险、无折扣、可加成本的合法 conditional-entropic 递归可借塔式一致性使用一次评价结果；一般动态 NDU 须另证风险倾斜尾部控制或使用有限层误差链。若每次 reset 收取效用费而次数无确定性上界，总 payoff 未必满足共同有界前提；(6) 提供指数矩工具，但不能直接宣称 (8) 已适用。

## 6. 缺少条件的反例与运行时含义

恒速1、噪声0，若第 \(n\) 周期距离为 \(2^{-n}\)，所有距离均严格为正，却在总时间1内完成无限 reset；没有统一 \(a_*>0\) 不能用 (4)。若距离恒1、速度为 \(2^n\)，同样有限时间累积，说明系数上界不可省。零时间 controller 空动作在本 reset 计数之外。

实际接口应登记有限 cell 数、距离和系数范围、直接消息跳跃语义、reset 物理扣费、截止时间及零时间动作规则。固定事件上限是实际策略的一部分，应保留达到上限时的可交付／失败合约和成本。本页提供条件尾界及确定性费用界；没有把条件宣称为已在真实四模态模型上验证，也没有证明未经约束的整个 Hepta 系统不存在无限循环。
