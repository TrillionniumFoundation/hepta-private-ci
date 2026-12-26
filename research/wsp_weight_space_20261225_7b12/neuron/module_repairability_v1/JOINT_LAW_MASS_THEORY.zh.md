# 隐藏的 episode-law：66 维可编译价值电路

## 1. 新问题及量词

这是已有33维固定law电路的结构扩展，不重选已曝光的根彩票q或η。两个law的完整环境模型已知；一个episode开始时抽取law，之后固定，策略不能观察law身份。known-prior θ 的Bayes优化与unknown-θ minimax严格区分。

公开控制节点z包含tick、预算、pending、broken、观测历史、累计费用及剩余horizon。隐状态i∈{1,…,33}、law l∈{0,1}。联合未归一化mass为

\[
q=(q^0,q^1)\ge0,\qquad q^l_i=P(L=l,X=i,h).
\]

根可设 `(θb0,(1−θ)b1)`。观测后两block的总质量比例通常改变，不能始终用固定θ乘同一个物理mass。

## 2. 保留law为什么必要

固定law两步是 `θP0²+(1−θ)P1²`；每步使用 `Pbar=θP0+(1−θ)P1` 则得到Pbar²，含P0P1/P1P0交叉路径，允许episode内换law。精确二状态反例：P0=I、P1=swap、θ=1/2，前者两步为I，后者为(I+swap)/2。这是抽象代数，不是E6实际矩阵的测量。

只留物理边缘 `b=q0+q1` 也一般不闭合：`(e_i,0)` 与 `(0,e_i)` 有相同b，后继分布却可不同。若要求对所有mass和未来函数精确闭包，必须满足相应lumpability/价值相关商条件。原E6固定law的42列独立性并不证明新增隐藏law可被33维边缘消去；本推导也不倒过来否定原固定law表示。

## 3. 一个共同动作、两个law核

对合法action a及观测y，取非负substochastic核 `K^l_{z,a,y}`，包含原次序的时间传播、成功/失败和观测似然。要求对各law，`sum_y K^l_{z,a,y} 1=1`。所有结构可能分支保留，零质量分支价值为零。

\[
\mathcal K_{z,a,y}=\operatorname{diag}(K^0_{z,a,y},K^1_{z,a,y}),
\qquad q_y=q\mathcal K_{z,a,y}.
\]

动作a只选一次，不能分block选择。公开后继按同一个原State::successor产生，保留current-at-due/read-source语义。若failure似然在law间不同，必须显式进入各自K；不能默认失败不携带law信息。低层QVI FIFO或RK4 phase不是此E6控制图的替代状态。

## 4. 固定η终端及续行

保持α=19/20、γ=1/4、c=1/100，λ=γ/(1−α)=5，

\[
U_\eta(r)=r-5(-r-\eta)_+.
\]

每个terminal action系数v在两个block按各law的deadline payoff构造。STOP收益为−fee；提前SUBMIT仍预测deadline6符号，须分别传播到deadline再对±1−fee取U，不能用当前sign代替终点。

N包含当前终止调用。定义

\[
T_{z,a}(q)=q\cdot v_{z,a}-c\,q\mathbf1,
\]
\[
C_{z,a}(q)=-c\,q\mathbf1+\sum_yF_{z_y}(q\mathcal K_{z,a,y}),
\qquad F_z(q)=\max_{a\in A(z)}\{T_{z,a}(q)\text{或}C_{z,a}(q)\}.
\]

当前c只扣一次。零q所有值均零，按冻结strict `>`顺序选第一个合法action。此处F包含全部未来调用，不额外加减终止成本。

## 5. 解析编译与Bayes参考

terminal为线性函数。归纳中，固定action的各观测分支分别选择共同后继policy tree，得到系数cross-sum，再对共同根action求并集，所以存在有限Γz，

\[
F_z(q)=\max_{\alpha\in\Gamma_z}q\cdot\alpha.
\]

这是共享动作的66维α-vector表示，通常不等于 `F0(q0)+F1(q1)`：后者允许根动作偷看law，只能作为过强上界。max/sum/kernel因式化可避免物化cross-sum，真实求值工作仍要记账。

对t≥0，正齐次性 `F(tq)=tF(q)` 由归纳成立。m_y=q_y·1>0时，归一化Bayes算法的后继项为 `m_y F(q_y/m_y)=F(q_y)`；m_y=0则直接零，不做0/0。因此未归一化电路与“分支概率×归一化联合后验”相等。共享核/源仍不是独立重建环境。

θ=0/1时零block保持零，退化为相应单law33维公式。只有完整node/η/depth/source身份相符才可使用旧保存值作为回归；没有旧secondary参考时须另记新计算。

## 6. 不自动得到的风险结论

对于固定根分布和策略π，

\[
J(\pi)=\max_\eta\{E_\pi U_\eta(R)-cE_\pi N-\gamma\eta\}.
\]

所以fixed-η最优只是一个下界切片。相对父策略J的保证需要明确的η接触条件；learned law的VaR拿到另一个θ并不自动保持接触。保存二进制费用原子也不能用近似十进制阈值替换。

mean/CVaR/calls三预算独立。unknown-θ鲁棒优化不能逐节点重新min_l，因为那允许自然中途换law；两law各自最优policy也不能拼接为一条可执行策略。可保留完整共同policy的两个条件结果向量，或另冻公共历史一致的realization/occupancy问题；randomized policy类变化必须单列。

固定共同策略下，完整PMF才可按θ混合。CVaR是阈值仿射族的下包络，全θ验收依然需要候选/父双方全部折点或已证明共同阈值，两个端点通常不足。

## 7. 数值和接口边界

以上是精确非负随机核上的恒等式。旧参考把checkpoint F64原字经过明确精确行归一化构成kernel；它不是原F64部署逐位等价。未来运行固定原字/归一化/费用身份并报告修正，不能静默换核。

66维不能直接调用旧恰为33维的HIA ABI；需要新shape、累计宽度和工作量资格。Q48价值外包与Q32预算门仍是不同单位/权限。未完成这些接口，只称有限解析控制器资格，不称已安装或获得全局收益。

此文件仅为证明和待冻设计；新增world、DP、Actor、gradient、参数写入均为零。
