# 序列化反馈改变路径律时的 NDU 转移

本切片解决一个明确的比较问题：连续 soft 生成过程与实际 codec 生成过程沿相同动作、创新和停止序列展开时，序列化反馈会同时改变后续状态、动作概率和最终质量。终端一次量化、固定路径律下的误差界不能直接控制这种差异。

这里沿用已有 `recursive_training_20261224/risk_kernel.py` 的 entropic backup 和 sharp TV radius，不替换 NDU 定义。结果是有限情景的离线恒等式与误差界；它不提供未知输入的泛化保证，也不声称求解非凸参数优化的全局最优。

## 1. 同一动作序列配对，不要求内部状态相同

设完整有限叶支持为 J。每个标签明确包含可见 context、全部动作、外生创新与停止时刻。reference 过程给出正概率 q_j 和终端净 payoff R_j，actual 过程给出正概率 p_j 和净 payoff S_j。所有真实执行费用在每个 payoff 内先扣除。两种过程可以有不同的序列化反馈、内部 carry、actor 输出以及 payload。

需要相同的合法支持、终止契约和 leaf 标签。只保留选中分支、把缺失动作概率补零，或依据模型输出改变标签对应关系，都不满足前提。若某过程的可行动作或输出长度改变，应先显式构造共同事件空间，不能直接调用本比较器。

对于固定 eta > 0，记

\[
C_q(R)=-\eta^{-1}\log\sum_jq_j e^{-\eta R_j},\qquad
\rho_j=\frac{q_j e^{-\eta R_j}}{\sum_kq_k e^{-\eta R_k}},
\quad d_j=\log(p_j/q_j)-\eta(S_j-R_j).
\]

直接代入并约去 reference moment，得到精确关系

\[
\boxed{C_p(S)-C_q(R)=-\eta^{-1}\log\sum_j\rho_j e^{d_j}.}
\]

其中 rho 是离线风险倾斜权重。实际生成仍按 p 或 q 执行，不能用 rho 替换物理事件律。

## 2. 三组可以同时使用的界

令 a=min d、b=max d、mu=sum rho*d。单调性给出

\[
-b/\eta\le C_p(S)-C_q(R)\le-a/\eta.
\]

对 rho 下的有界随机变量 d，Jensen 不等式给出 log E exp(d) >= mu；将 d 平移到均值零后，有界指数矩不等式给出 log E exp(d) <= mu+(b-a)^2/8。因此另有

\[
-[\mu+(b-a)^2/8]/\eta\le C_p(S)-C_q(R)\le-\mu/\eta.
\]

该指数矩上界也可在本有限支持内直接证明。令 phi(t)=log sum(rho*exp(t*d))；两次求导得到 phi''(t)=Var_t(d)。由 (d-a)(b-d)>=0，可得任意倾斜律下 Var_t(d)<=(E_t[d]-a)(b-E_t[d])<=(b-a)^2/4。结合 phi(0)=0、phi'(0)=mu，积分两次即得 phi(1)<=mu+(b-a)^2/8，不需要额外分布假设。

若 D=max R-min R，v=TV(p,q)，已有 sharp range-only modulus 为

\[
B_\eta(D,v)=\eta^{-1}\log[1+v(e^{\eta D}-1)].
\]

这里的 TV 界来自有界函数 exp(-eta*R)：其期望差至多 v 乘值域宽度，两边期望都不小于 exp(-eta*max R)，故任一方向的期望比至多 1+v(exp(eta*D)-1)。在闭概率单纯形上选择两个端点 payoff 可达到该界；坚持共同严格正支持时它是可逼近的上确界，不要求某个内部点精确取等。

令 e_min=min(S-R)、e_max=max(S-R)，分别在 actual 律下使用 payoff 单调性与 reference payoff 上的律误差界，得到

\[
e_{min}-B_\eta(D,v)\le C_p(S)-C_q(R)
\le e_{max}+B_\eta(D,v).
\]

三组区间可以求交。真实值一定在交集中；数值实现使用 F64 评价这些实数公式，并未实现 directed rounding，不能把最后一位浮点输出当作严格外包区间。

若已知每个 j 的 |S_j-R_j|<=epsilon 且 |log(p_j/q_j)|<=lambda，则立即得到 |C_p(S)-C_q(R)|<=epsilon+lambda/eta。只有 p=q 时，才能省略律误差项。

## 3. 闭环路径如何得到概率比

对于同一条路径，概率是 context prior、每步 actor 概率与外生创新概率的乘积。若 context prior 与创新律相同，它们在 p/q 中相消，留下沿路径的 actor log-ratio 之和；actor 分别在两个过程各自的真实可见状态上求值。状态不同不破坏上述恒等式。

假设各步所有合法动作在各自配对历史上的 log-ratio 绝对值不超过 lambda_t，则任一终端路径的比值不超过其实际决策步之和。该条件必须覆盖所有合法历史，不能只检查均值或贪心路径。根 context 混合必须进入同一个联合律；不能把各 context 的 CE 平均后使用同一公式。

当前自然媒体两次 refinement 的树有 9 个决策节点、76 份 payload 和 73 个终端叶。count16 和 soft floor 均对 5 个动作保留正概率，因此在同一输入和同一停止契约下可以按路径标签配对。最终一次 refinement 没有多余 carry；计费与标签都必须沿用实际实现。本模块不读取这些私有媒体，也不修改该实验的选择规则。

## 4. 一个省略律项就失败的反馈例子

第一份连续中间输出为 u=0.49/255，最近 RGB8 量化后为 0。后继成功动作的概率定义为 p_good(v)=0.2+0.6*v/u，在两个被比较的状态 v=0 与 v=u 上分别为 0.2 和 0.8。根以概率 1/4 停止并获得 payoff 1/2，否则进入这个二动作后继节点，成功/失败 payoff 分别为 1/0。

三个终端 payoff 在两个过程中完全相同，但 reference 律为 (1/4,3/5,3/20)，actual 律为 (1/4,3/20,3/5)。eta4 下 actual CE 严格下降。逐叶 payoff 误差为零，无法推出 CE 误差为零；中间量化通过后继策略改变了路径律。这个例子没有声称实际自然模型具有同样的放大系数，它只否定未经条件化的固定律转移主张。

## 5. 诊断、接受与优化的边界

可以将总变化精确拆成

\[
[C_p(R)-C_q(R)]+[C_p(S)-C_p(R)].
\]

第一项固定 reference payoff 比较律，第二项固定 actual 律比较 payoff。这是带明确锚点的代数分解，并非唯一的因果归因；换一个锚点会改变两个分量。

对于同一冻结候选的 finite actual tree，完整展开可以直接计算 actual CE；这比依据 soft 改善猜测 actual 改善更可靠。soft 梯度可以产生提案，实际接受应继续按预先固定的 actual 全局目标和各模态门槛判断。一次拒绝只能说明该提案没有通过，不能说明模型达到局部或全局最优。

源码和人工资格协议先发布，再执行首轮资格。这里不增加真实训练更新，不使用验证集或确认集，也不把人工反例当作模型性能结果。
