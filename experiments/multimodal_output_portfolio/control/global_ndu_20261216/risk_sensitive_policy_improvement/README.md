# 固定环境中的风险敏感 policy improvement

## 1. 作用范围与已有理论

本稿把经典风险敏感动态规划的 policy improvement，接到本仓的有限期、固定预算、可学习 STOP 和 root partition 接口。风险敏感 value/policy iteration 并非本项目的新发明，见 Howard–Matheson [1] 及 Bäuerle–Rieder [2]。下面给出本接口的证明、误差合同与预声明的有限枚举验收设计。冻结 cohort 已完成唯一一次有界标准库运行，7 组通过；完整身份、结果和资源回执见 [RUN_01_ZH.md](RUN_01_ZH.md)。

本轮固定 encoder、每个动作的联合 reward/transition law、decoder、风险与折扣日程、可行集合、预算和费用。只更新策略的动作分布。对当前四通道参考模型，这对应固定非 policy 参数，只允许 policy 参数块 42:127 改变；同时训练全部 147 个参数不满足这个固定环境前提。

状态可以是已证明充分的状态表示，也可以直接采用完整观察历史。所有状态映射、动作概率与 kernel 可测；每个状态的合法动作集有限且非空。若只使用近似 encoder 状态，还须另外计入状态压缩、部署映射与 law 误差，不能在本稿内默认为零。

采用有限 H、固定 0<beta_k<=1，
\[
\gamma_0=1,\qquad \gamma_{k+1}=\gamma_k\beta_k,\qquad
\eta_k=\eta_0\gamma_k,\quad\eta_0>0.
\]
阶段奖励与终端奖励有共同有界域，因而下述 partition、正权重及其期望有限且严格正。eta_0=0 在第 8 节单列。

初始化的固定费用 -f_init 放在 root 值外。本文 V_0 是初始化之后的值；完整请求值为 -f_init+V_0，策略间的 value 差不变。若使用完整请求 partition，它等于本文 partition 乘公共因子 exp(eta_0 f_init)。

## 2. Partition Bellman 与局部改进量

令
\[
({\cal L}_{k,a}F)(s)
=\mathbb E\!\left[e^{-\eta_k R_k}F(S_{k+1})
                 \mid S_k=s,A_k=a\right].
\]
R_k 与 S_{k+1} 可以相关，必须保留这个联合期望。对策略 pi，
\[
Z^\pi_H=e^{-\eta_H G_H},\qquad
K^\pi_k(s,a)=({\cal L}_{k,a}Z^\pi_{k+1})(s),\qquad
Z^\pi_k(s)=\sum_a\pi_k(a\mid s)K^\pi_k(s,a). \tag{1}
\]
同时 V^\pi_k=-log Z^\pi_k/eta_k，满足已声明的条件 entropic 递推。策略自身的动作随机性也在 CE 内，不能把 (1) 换成各动作 CE 的普通加权平均。

对新策略 q，定义旧 continuation 下的 partition advantage
\[
A^{q,\pi}_k(s)
=\sum_a[q_k(a\mid s)-\pi_k(a\mid s)]K^\pi_k(s,a). \tag{2}
\]
此处 A<=0 表示局部改进；K 是 action partition，不是 reward action-value。量 (2) 不能替换为 log K 的线性平均。

### 定理 1：正权重 performance difference

令 S_0=s，路径在新策略 q 下产生，且
\[
W_0=1,\qquad
W_k=\exp\!\left(-\sum_{j<k}\eta_jR_j\right)>0.
\]
则
\[
Z^q_0(s)-Z^\pi_0(s)
=\mathbb E_q\!\left[\sum_{k=0}^{H-1}
                W_k A^{q,\pi}_k(S_k)\mid S_0=s\right]. \tag{3}
\]

证明：记 D_k=Z^q_k-Z^\pi_k，D_H=0。从 (1) 得到
\[
D_k=A^{q,\pi}_k+{\cal L}^{q}_kD_{k+1},
\qquad {\cal L}^{q}_k=\sum_aq_k(a\mid s){\cal L}_{k,a}.
\]
逐层代入并使用条件期望，得到 (3)。乘子已经包含匹配的 eta_j；partition 差中不再额外乘一次 gamma_k。

这里的 occupancy 是新策略下的未归一化正测度
\[
\nu^q_k(B)=\mathbb E_q[W_k\mathbf1_{\{S_k\in B\}}],
\]
不是普通访问概率，也不是旧策略 occupancy。若从旧策略轨迹估计它，需要另行处理 off-policy importance ratios、支持与矩条件；(3) 不提供免费复用旧路径的许可。

### 推论 1：策略值单调与严格提升

若所有有关状态、所有 k 都有 A^{q,pi}_k<=0，则
\[
Z^q_k\le Z^\pi_k,\qquad V^q_k\ge V^\pi_k.
\]
同一结论也可由正算子递推倒推得到。对给定 root，严格提升当且仅当
\[
D_{\rm gain}:=
\mathbb E_q\sum_k W_k[-A^{q,\pi}_k(S_k)]>0.
\]
只在新策略无法访问的状态严格改善，不足以推出该 root 严格提升。

在 D_gain>0 时，
\[
V^q_0-V^\pi_0
=\eta_0^{-1}\log\frac{Z^\pi_0}{Z^q_0},\qquad
\frac{D_{\rm gain}}{\eta_0 Z^\pi_0}
\le V^q_0-V^\pi_0
\le\frac{D_{\rm gain}}{\eta_0 Z^q_0}. \tag{4}
\]

## 3. KL proximal update：精确下降及投影条件

固定一个状态，略去 k,s。令 pi 在允许更新的动作支持上严格正，lambda>0，考虑
\[
q=\mathop{\rm argmin}_{p\in\Delta}
 \left\{\langle p,K^\pi\rangle
              +\lambda^{-1}{\rm KL}(p\Vert\pi)\right\}. \tag{5}
\]
其唯一解是
\[
q_a=\frac{\pi_a e^{-\lambda K^\pi_a}}
               {\sum_b\pi_b e^{-\lambda K^\pi_b}}. \tag{6}
\]
lambda 是更新步幅，不是风险参数 eta。pi 原本为零的动作仍为零；(6) 不能发现被旧策略完全排除的动作。有限幅度 masked softmax 的合法支持为正，符合这里的支持前提。

将 (6) 代入两个 KL，得到精确恒等式
\[
\langle\pi-q,K^\pi\rangle
=\frac{{\rm KL}(q\Vert\pi)+{\rm KL}(\pi\Vert q)}{\lambda}
=:m\ge0. \tag{7}
\]
因此逐状态执行 (6) 满足定理 1。并且
\[
m\ge\lambda^{-1}\|q-\pi\|_1^2
=4\lambda^{-1}{\rm TV}(q,\pi)^2.
\]
若 K 在旧支持上不是常数，更新严格；如果 K 为常数，q=pi。

对任意同支持分布 p，还有
\[
\langle q-p,K^\pi\rangle
=\lambda^{-1}\!
 \left[{\rm KL}(p\Vert\pi)-{\rm KL}(p\Vert q)
                         -{\rm KL}(q\Vert\pi)\right]. \tag{8}
\]
特别地，若 a_star 是旧支持中的最小 K 动作，
\[
0\le qK^\pi-\min_aK^\pi_a
\le\lambda^{-1}\log(1/\pi_{a_{\rm star}}).
\]
这个局部动作界不是一次更新后的全局最优性保证。

### 3.1 可以保持改进的逐状态投影

神经网络不一定表示 (6)。但并非所有投影都破坏改进。设实际部署分布为 p，则
\[
{\rm KL}(p\Vert q)-{\rm KL}(\pi\Vert q)
={\rm KL}(p\Vert\pi)+\lambda\langle p-\pi,K^\pi\rangle. \tag{9}
\]
所以逐状态通过
\[
{\rm KL}(p\Vert q)\le{\rm KL}(\pi\Vert q)
\]
就有 pK^\pi<=pi K^\pi，甚至保留 KL(p||pi)/lambda 的下降下界。

这要求每个实际改变的状态都满足 baseline-relative 的 forward-KL 条件。最小化若干训练状态上的平均 KL、反方向 KL(q||p)、或者只看训练 loss 下降，没有这个逐状态保证。

如果直接在包含旧 pi 的可行分布集合中求解 (5)，任何返回点只要正则化目标不高于旧 pi，即可保证局部不增。凸的逐状态概率约束便于求解；共享神经参数造成的跨状态耦合并未因此解决。有界 logits 的类别也可能不容纳未约束的 Gibbs 分布。

KL 在这里是更新步骤的正则项，不是加入原始 NDU/CE reward 的 entropy bonus。若把熵奖励真正加入目标，需重新定义 K 与费用。

## 4. 近似动作估计、投影与可量化的退化

设在有关全部状态和动作上有一个真正的统一界
\[
\|\widehat K_k-K^\pi_k\|_\infty\le e_k.
\]
e_k 可拆成采样、冻结 critic、law/model 与数值误差，但每个分量都需要依据，不能把缺失项默认为零。

令 q 是对 Khat 的精确 Gibbs 更新，mhat 是其双向 KL 除以 lambda；实际部署 p 可能经过神经投影。则逐状态
\[
A^{p,\pi}
\le-\widehat m
+2e\,{\rm TV}(q,\pi)
+{\rm osc}(K^\pi)\,{\rm TV}(p,q), \tag{10}
\]
其中 osc(K)=max K-min K，且可用
\[
{\rm osc}(K^\pi)\le{\rm osc}(\widehat K)+2e.
\]
式 (10) 来自两个概率差的和为零。它给出明确的 margin：估计与投影误差被下降量覆盖时，保持原来的单调保证。

若内部求解器仅保证
\[
q\widehat K+\lambda^{-1}{\rm KL}(q\Vert\pi)
\le\pi\widehat K+\xi,
\]
则把 (10) 中的 -mhat 换成 -KL(q||pi)/lambda+xi。训练均方误差或平均投影 KL 不自动给出这里的统一 e、xi 或 TV 界。

### 4.1 从局部残差到策略值损失

若实际策略仅能保证 A^{p,pi}_k(s)<=epsilon_k，epsilon_k>=0，并且阶段奖励 R_j>=r_low,j，则
\[
Z^p_0-Z^\pi_0
\le B_{\rm imp}:=
\sum_{k=0}^{H-1}
 \exp\!\left(-\sum_{j<k}\eta_jr_{{\rm low},j}\right)\epsilon_k. \tag{11}
\]
这是 (3) 的直接推论；负阶段费用可能使权重超过 1，因此不能用“beta<1”擅自把这些权重当收缩系数。

如果 Z^\pi_0>=z_min>0，
\[
V^\pi_0-V^p_0
\le\eta_0^{-1}\log(1+B_{\rm imp}/z_{\min}). \tag{12}
\]
更紧的逐状态残差可以直接对真实新策略正权重 occupancy 积分。这里控制的是相对于旧策略的退化，尚不是最优策略 regret。

### 4.2 一个直接的最优性残差

固定环境、完整可行策略类中，令
\[
\rho_k(s)=Z^\pi_k(s)-\min_a K^\pi_k(s,a)\ge0. \tag{13}
\]
若 rho 在所有状态、所有时间为零，Z^\pi 满足有限期最优 partition Bellman 方程。由终端倒推唯一性，pi 达到该固定环境中全部可行状态依赖策略的最优值。

若 rho_k<=r_k 统一成立，则同样得到
\[
0\le Z^\pi_0-Z^*_0
\le B_{\rm opt}:=
\sum_k
 \exp\!\left(-\sum_{j<k}\eta_jr_{{\rm low},j}\right)r_k. \tag{14}
\]
证明可用正 Bellman 算子倒推，也可在 (3) 中取最优策略；局部差 Z^\pi-pi_star K^\pi 不超过 rho。若 Z^*_0>=z_min，真正的固定环境 CE regret 满足
\[
0\le V^*_0-V^\pi_0
\le\eta_0^{-1}\log(1+B_{\rm opt}/z_{\min}). \tag{15}
\]

估计 K 的统一误差为 e 时，rho 不超过
\[
\widehat\rho+2e,\qquad
\widehat\rho=\pi\widehat K-\min_a\widehat K_a.
\]
这给出了可检查的控制最优性残差，但要求全状态、全部合法动作及正确旧策略 continuation。pointwise gradient MSE、优化器驻点、六条 graph replay 或若干 prompt 的平均质量不能代替 (13)--(15)。当前 bounded-logit 类一般也不包含确定性最优控制；类差距必须保留。

## 5. 有限动作的同时区间接受规则

冻结旧策略 pi、物理环境和 critic 后，在一个状态给每个合法动作建立区间
\[
L_a\le K^\pi_a\le U_a.
\]
要求这些不等式处于同一个联合覆盖事件，不只覆盖最后选中的动作。

一个简单充分条件是
\[
\sum_a p_aU_a\le\sum_a\pi_aL_a. \tag{16}
\]
在联合事件上，它直接保证 A^{p,pi}<=0。p 可以使用这批数据自适应计算、选 lambda、做神经投影；因为事件同时覆盖全部动作，线性上界对所有可行 p 同时成立。

还可利用两侧的 K 是同一个向量。记 d=p-pi，更紧的接受量为
\[
{\cal U}(d)=
 \sum_{d_a>0}d_aU_a+\sum_{d_a<0}d_aL_a. \tag{17}
\]
若 U(d)<=0 同样安全。这正是区间矩形中 dK 的最大值。式 (16) 通常更保守；例如 p=pi 时 (17) 恰为零，而 (16) 可能因区间宽度无法通过。保持旧策略是无条件安全的 fallback。

### 5.1 区间的数据合同

对固定状态、动作，可采样
\[
Y_{a,i}=e^{-\eta_kR_{a,i}}\,
         Z^\pi_{k+1}(S'_{a,i}),
\]
或直接在先固定动作 a、随后执行旧策略 pi 的完整 suffix 轨迹上计算对应指数总回报。后者可以避免嵌套模拟树，前提仍是固定旧策略、正确风险日程和合法共同回报界。

若每个动作的 Y_i 在条件于过去后 IID、位于预先固定的 [l_a,u_a]，样本量 M_a 预先固定，则 Hoeffding 与动作 union bound 给出
\[
\widehat K_a\ \pm\
(u_a-l_a)\sqrt{\frac{\log(2n/\delta_{\rm query})}{2M_a}},
\qquad n=|{\cal A}(s)|.
\tag{18}
\]
不同动作可以使用 common random numbers；union bound 不要求动作间独立，但每个动作的重复样本条件须成立。若根据同批数据自适应停止或挑选 M_a，需要 time-uniform 区间或新的有效性证明，不能继续引用固定 M 的 (18)。

冻结 critic W_{k+1} 只使条件采样对象固定，并不让它自动等于 Z^\pi。如果
\[
\|W_{k+1}-Z^\pi_{k+1}\|_\infty\le\zeta_{k+1},
\]
则其动作 bias 不超过
\[
e^{-\eta_k r_{{\rm low},k}}\zeta_{k+1}. \tag{19}
\]
对 W 的采样区间还须按该 bias 与其他误差向外扩展。若 critic 与本次区间共用数据拟合，条件 Hoeffding 不能无条件照用；fresh split/cross-fitting 也只处理这部分数据依赖，不能替代真实 continuation 偏差界。

若只知道 V-critic 的统一误差 delta_V，可先用
\[
\zeta_{k+1}\le
Z^\pi_{\max,k+1}\operatorname{expm1}(\eta_{k+1}\delta_V)
\]
转换；训练 MSE 不自动提供 delta_V。

### 5.2 状态覆盖与复用

若有限状态/时间的全部更新节点都被共同覆盖，可以把 delta_query 预先分配，使总失败概率不超过 delta。查询状态也可在当前 fresh batch 之前由过去数据可测地选定；这不允许先看当前批次再选择未被统一控制的目标。

在该全局事件上，(16) 或 (17) 使策略值不降。若全策略回报共同幅宽为 W_total，则失败事件之外不退化，故对数据随机性的期望正损失不超过 delta W_total；这仍以前述全域覆盖为前提。

连续 Hepta 状态和共享神经网络并没有因为动作只有五个而变成有限状态。只在少数训练状态通过 gate，不保证网络在其余状态的改变。可行路线是全域误差界、带模量的合法 cover、明确限制更新区域且其余处严格保持旧策略，或另行证明新策略加权 occupancy 误差。未经证明的神经插值不属于这些路线。

## 6. STOP、预算与计算算法的费用

沿用 [可学习 STOP 协议](../budgeted_action_reference/LEARNED_ACTION_STOP_ZH.md)：

- 显式 STOP 发生前已有一次 policy 调用，因此 R_k=-f_policy+G(s_k)-f_dec；后继为零奖励吸收态，Z_next=1。
- 预算/H guard 若在调用 policy 前触发，不造 policy factor，也不收 f_policy。k<H 的强制终端使用 R_k=G(s_k)-f_dec；H 终端使用 G_H-f_dec。
- refine 动作使用 R_k=-f_policy-f_j，按固定 index 折扣；其物理 duration 不暗中修改 beta。
- 初始化及 decoder 的资源账各一次，随机 STOP 时点的折扣已经进入 R_k 与 eta_k，不能再补一个 gamma_tau 乘子到 (3)。

这些规定让 pi 和新策略真正共享同一个 reward/kernel。若把线上评估 K、做 lookahead 或算 Gibbs 分布作为新的部署算法，其额外运行成本必须计入预算与效用合同，不能沿用旧单次 policy 费用却免费增加计算。本稿的 improvement step 可以离线计算再更新 policy；并不证明任意在线规划开销已被覆盖。

不调用 policy NN 的 cheap static STOP 是另一种算法路径，必须省去它未发生的 policy 费用。将它纳入比较需要按其实际账本评估；不能给它虚假收费，也不能把当前策略类的改善称为对所有控制算法的全局最优。

若 encoder、reset 参数、decoder、terminal 或成本随本次训练一起改变，则 (3) 的公共 operator/terminal 前提被破坏。可以另行加入 model 与 terminal 残差，但当前 policy-only 定理不直接覆盖这种联合更新。

## 7. 预声明的有限枚举 oracle

本节保留首次执行前已经冻结的设计。实际实现仅使用标准库 Fraction/Decimal，并按单 CPU、256 MiB、10 秒墙钟合同执行一次；没有使用 RNG、Torch、训练或真实模态数据。全部数学输入、源码与容差在运行前固定，没有根据结果变更，完整原件见 RUN_01_ZH.md。

### 7.1 两阶段树与真实正权重 occupancy

设 H=2、beta=1/2、eta_0=1、eta_1=1/2、eta_2=1/4。每个非终端节点有 STOP/refine 两个合法动作；旧策略在三节点都为 (1/2,1/2)。

root STOP 奖励为 0。root refine 阶段奖励为 -log 2，并等概率到达 x 或 y，因此其阶段指数因子为 2。第二阶段奖励/终端值固定如下：

| 节点动作 | 奖励或终端约定 | action partition K_old |
|---|---|---|
| x STOP | 阶段奖励 0，随后吸收 | 1 |
| x refine | 阶段奖励 0；H 终端 G=4 log 2 | 1/2 |
| y STOP | 阶段奖励 4 log 2，随后吸收 | 1/4 |
| y refine | 阶段奖励 0；H 终端 G=0 | 1 |

因而旧 child partitions 为 3/4、5/8，root K_old=(1,11/8)，Z_old=19/16。root 使用 lambda=8 log 2，children 使用 lambda=4 log 2，精确 Gibbs 分布为
\[
q_0=(8/9,1/9),\qquad
q_x=(1/5,4/5),\qquad
q_y=(8/9,1/9).
\]
所有五条完整终端路径都可以用 Fraction 枚举；它们的指数回报因子依次为 1、2、1、1/2、2。新 child partitions 为 3/5、1/3，新 root Z=134/135。

局部 A 分别为
\[
A_0=-7/48,\qquad A_x=-3/20,\qquad A_y=-7/24.
\]
新策略的两个 child 普通访问概率各为 1/18，而正权重 occupancy 各为 1/9。应验证
\[
-7/48+\frac19(-3/20-7/24)
=-421/2160
=134/135-19/16.
\]
错误地使用普通 occupancy 会给出 -23/135，必须明确不等于真正差值。

未来 oracle 同时验证直接完整路径期望、Bellman 倒推、KL 双向恒等式和所有八个确定性策略。最优 partition 为 3/4；一次 Gibbs 更新不被称为全局最优。CE 与 KL 的对数只需 Decimal 80/120 位交叉对照，Fraction 负责所有概率与 partition 的精确等式。

### 7.2 同批选 q 的区间代数

使用上述 root 的 K=(1,11/8)、pi=(1/2,1/2)。

第一组半宽 e=1/8；固定真值 K=(1,11/8)，令 Khat=K+e sigma，sigma 的两个坐标分别取 -1 或 +1，共四组“观察值”。每组区间必须重新以本组 Khat 为中心：L=Khat-e、U=Khat+e，不能继续使用以真值 K 为中心的固定区间。真值属于每组区间。

对每组 Khat，使用 lambda=8 log 2 计算 Gibbs q，所得概率仍为有理数。依次以 sigma=(-1,-1)、(-1,+1)、(+1,-1)、(+1,+1) 排序，q 的 STOP 概率为 8/9、32/33、2/3、8/9。对每组 q，保存区间矩形四个可能真实 K 顶点及其 dK，验证 (17) 等于精确矩形最大值。

这四组的 tight gate 接受结果应为 true、true、false、true；simple gate 结果为 false、true、false、false。第三组虽然在真实 K 下改善，但估计的动作差只有 1/8；其区间 worst margin 为 +1/48，必须拒绝，不能用“实际真值恰好不错”绕过不确定性。

另加以真值为中心、半宽 1/64、固定上述 canonical q 的窄区间；(16) 的差应为 -11/96，严格通过。保持 pi 时 (17) 为零。

这是区间逻辑的有限枚举，不声称已经验证某个真实 sampler 的覆盖概率或 critic 的准确率。

### 7.3 共享神经投影的反例

另设两个单阶段状态，旧策略都为 (1/2,1/2)，lambda=log 2，
\[
K_1=(1,4),\qquad K_2=(3,1).
\]
各自 exact tilt 为 q_1=(8/9,1/9)、q_2=(1/5,4/5)。限制部署网络在两个状态使用同一个概率 p。若按两个训练状态等权最小化 KL(q_s||p)，其精确最优第一动作概率为
\[
p_1=\tfrac12(8/9+1/5)=49/90.
\]
若实际 root 是状态 2，旧 partition 为 2，新 partition 为 94/45，发生严格恶化；CE 损失为 log(47/45)，eta=1。

此时 ideal q_2 的下降为 3/5，projection penalty osc(K_2) TV(p,q_2)=31/45，二者差恰为 4/45，核对 (10) 的投影项。逐状态 (9) gate 应拒绝状态 2。这说明平均投影 loss 下降不能替代新策略 root 的改进条件。

在同一个 K_2、pi 与 q_2 上，另登记四个实际投影：p=pi、p=q_2、p=(1/3,2/3)、p=(49/90,41/90)。逐状态 forward-KL gate 前三者通过，最后一者失败；两种 Decimal 精度均验证 (9) 的数值恒等式。

### 7.4 风险中性边界

预声明一个 eta=0 的单阶段两动作 reward Q=(1,0)、旧 pi=(1/2,1/2)。partition K 恒为 (1,1)，对它做 (6) 只能得到原 pi。采用下一节的中性 reward update、lambda=log 2，得到 (2/3,1/3)，期望回报提升 1/6。此例防止把退化的 K=1 当成中性控制已经求解。

### 7.5 误差 margin 与最优性距离

固定 Khat=(3,1)、pi=(1/2,1/2)，lambda=log 2，proposal q=(1/5,4/5)，估计下降量为 3/5。预声明 e=1/10、1、2，真实 K=(3-e,1+e)。每例均达到误差上界
\[
A^{q,\pi}=-3/5+(3/5)e.
\]
因此三例分别严格改进、恰好相等、明确退化；第三例不能被标为有保证的改善。

树中旧策略 rho=(3/16,1/4,3/8)、新策略 rho=(8/135,1/10,1/12)，最优确定策略的 rho 全为零。统一传播 (14) 分别给 15/16、7/27、0，均与精确八策略枚举的实际 partition gap 比较。采用完整五路径支持得到的共同 z_min=1/2 验证 (15)，不拿当前随机样本 extrema 充当总体域。Fraction 负责精确关系，Decimal 80/120 位负责 CE、KL 及跨精度对照。

## 8. eta=0 与 tiny eta

当 eta_0=0，所有 partition 为 1，不能再用 -log Z/eta 或对常数 K 的 proximal update 表示普通控制问题。

应改用
\[
Q^\pi_k(s,a)=\mathbb E[R_k+\beta_kV^\pi_{k+1}(S')\mid s,a],
\qquad B_k=(q-\pi)Q^\pi_k,
\]
以及
\[
V^q_0-V^\pi_0
=\mathbb E_q\sum_k\gamma_k B_k(S_k).
\]
此时安全条件是 B>=0，Gibbs 方向为 q proportional to pi exp(+lambda Q)，下降/提升恒等式相应换号。

eta>0 很小时，K 接近 1，partition 误差转换为 CE 误差可能被 1/eta 放大。不能因为“理论上趋向风险中性”而默默把 eta 设为零；启用均值分支必须遵守 [near-neutral 误差预算](../tiny_eta_profile/NEAR_NEUTRAL_BOUNDS_ZH.md)。本稿不宣称所有 lambda、eta 与指数权重都在 F64 上安全。

## 9. 下一步可实现的验收顺序

先冻结旧策略、非 policy 参数、root/状态域、费用与 reward bounds；取得与该旧策略绑定的 action partition 估计及全部动作联合区间。生成 proposal 后，验收实际部署分布，不只验收理想 Gibbs target；未通过时保持旧策略。

有限树可完整检查 (3)、(7)、(13) 与 gate。连续 Hepta 图的下一阶段则需要证明状态覆盖、冻结 critic 的 continuation 偏差、完整数值误差与实际部署参数的统一 residual。只有这些量进入 (10)--(15)，才能把“梯度能够反传”升级为有条件的控制值改善或最优性距离。

## 参考来源

1. Ronald A. Howard and James E. Matheson, Risk-Sensitive Markov Decision Processes, Management Science 18(7):356–369, 1972. [正式论文](https://doi.org/10.1287/mnsc.18.7.356)。
2. Nicole Bäuerle and Ulrich Rieder, More Risk-Sensitive Markov Decision Processes, Mathematics of Operations Research 39(1):105–120, 2014. [正式 DOI](https://doi.org/10.1287/moor.2013.0601)；[作者机构论文原文](https://publikationen.bibliothek.kit.edu/1000039663/3282526)。本文的有限期停止/费用接口与误差接受条件在上文自行推导，不把这些工程条件冒充两篇文献的逐字结论。
