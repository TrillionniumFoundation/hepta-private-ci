# 固定合法预算树上的 NDU 联合生成器梯度接口

本文把 encoder 初值、Hepta 状态演化、离散 token 概率和动态动作选择接到同一条可微递归中。处理对象是已明确选定的**熵风险递归与路径 log-policy 代价**，不是任意 NDU driver；当前已冻结的仿射目标、三臂训练和媒体准备结果均不改变。本文只推导接口，没有运行新的训练或质量实验，也不主张这些有限求导公式具有数学首创性。

## 1. 已有结果与本接口补充

仓内已经存在所需基础，不能把它们重新计为研究增量：

| 已核对来源 | 已有内容 | 本文承接的接口 |
|---|---|---|
| c114 的 [NDU_SEMANTIC_BRIDGE_ZH.md §4][S1]，式 B5 | 指数确定性等价的 pathwise／密度 score 两项；共同支持条件及支持变化反例 | 对每一个合法生成分支使用该导数，并明确 shared state 的依赖 |
| c114 的 [THEORY_ZH.md §9][S2]，式 16 | 同一参数梯度和不得重复计算重参数化／密度变化的限制 | 区分确定性 HCSN VJP、离散概率和额外连续随机性 |
| [策略正则接口](NDU_POLICY_REGULARIZATION_ZH.md) §1–4 | 路径代价放入 CE 后的 softmax、Rényi gap、prior 导数及折扣位置 | 把最优动作权重和风险倾斜条件分支组合成精确递归 |
| [整体框架](FRAMEWORK_ZH.md) §14、[初值桥接](../ndu_hcsn_bridge_20261223/DESIGN_ZH.md) | 仿射有限叶求导，真实 encoder → phase → 两个 heads → VJP | 给出实际 body、初态及 token head 接入递归梯度的位置 |

本文补齐的是上述对象之间的可实现合同：何时能够使用 envelope，固定网络权重的 prior 何时仍有导数，如何把每层信用传给真实物理状态，以及风险中性极限怎样避开两个大数相减。原始 NDU 中的偏好形成控制仍应有自己的状态、费用和导数；它没有因为选用了本熵风险特例而自动实现。[S1]

## 2. 先固定求导对象、信息与支持

令 $\theta$ 包括待训练的 encoder、生成头和合法 Hepta body 参数。考虑一个深度至多为 $H$ 的有限历史树。每个节点 $n$ 包含已观察的输出、连续状态 $x_n$、剩余预算、完成掩码及版本。使用历史树不要求压缩状态先验充分；若实现只保留 latent，仍需另行验证该压缩的控制充分性。

节点的合法动作集合为 $A_n$；动作 $a$ 下的有限离散事件标签为 $j\in J_{na}$。例如 $a$ 决定推进／精修哪个模态或停止，$j$ 是该动作实际生成的 token 或有限随机结果。**动作概率与 token 概率是两层不同的概率。** 对固定标签，连续状态按

$$
x_{naj}=T_{naj,\theta}(x_n)
$$

更新，事件概率为 $p_{naj,\theta}(x_n)$，合法动作 prior 为 $\pi_{0,na,\theta}(x_n)$。以下局部导数要求：

1. 在被求导参数点的一个邻域内，整棵可达树的 $A_n,J_{na}$ 和停止／完成规则不变；预算按每条路径执行，必需交付费用已经预留。
2. 每个合法 prior 与每个列出的条件事件概率均严格为正、归一化且可微。固定确定性边可以写成唯一分支 $p=1$。真正不可能且在整个邻域内不出现的分支可以从支持中删除。
3. $T,r,\beta,G$ 在固定分支内可微；$0\le\beta_{naj}\le1$ 是选定的 continuation 折扣。风险参数 $\kappa>0$ 与温度 $\tau>0$ 固定，本文不对二者求导。
4. 有限节点上的值和导数有限。扩展至积分时另需可以交换积分与导数的支配／可积条件，见 §8。

单有有限预算不保证有限树：若允许零费用循环，还要有固定最大事件数或其他已经证明的终止条件。停止以后锁定实际输出，吸收边不重新抽样、加分或收取未发生的费用。[S1]

参考标签、干净图像或后续真实质量只进入训练时的 $r,G$，不因为求导方便而进入推理可见的 $x,p,\pi_0$。原 digits 的实现已经保持这一边界。[初值桥接代码](../ndu_hcsn_bridge_20261223/bridge.py)

## 3. 同一 forward backup 的两种权重

省略当前 $x_n,\theta$，叶子取 $V_n=G_n$。非终端节点定义

$$
F_{naj}=r_{naj}+\beta_{naj}V_{naj},\qquad
M_{na}=\sum_j p_{naj}e^{-\kappa F_{naj}},\qquad
Q_{na}=-\kappa^{-1}\log M_{na}. \tag{1}
$$

这里净收益 $r$ 包含按已固定价格换算的实际费用；随机费用与相应后继状态共同留在 $F$ 中。把 $\beta V$ 放在指数内部，是所选递归的定义，不能改成同一 $\kappa$ 下的 $\beta\,\mathrm{CE}_{\kappa}(V)$。

当本节点能在全部合法概率分布上优化，并在 CE 内收取路径费用 $\tau\log(\pi/\pi_0)$ 时，已有接口给出

$$
V_n=\tau\log\sum_a\pi_{0,na}e^{Q_{na}/\tau},\qquad
q_{na}=\pi_{0,na}e^{(Q_{na}-V_n)/\tau}. \tag{2}
$$

定义动作内部的风险倾斜概率

$$
\bar p_{naj}=\frac{p_{naj}e^{-\kappa F_{naj}}}{M_{na}}
=p_{naj}e^{-\kappa(F_{naj}-Q_{na})}. \tag{3}
$$

$q$ 和 $\bar p$ 各自归一化且为正。$q$ 是条件 $Q$ 对应的最优动作概率；$\bar p$ 给条件确定性等价对各事件值的导数。实际使用 $q$ 的生成器仍按 $p$ 产生 token，并不自动按 $\bar p$ 重新抽样。把风险信用权重当作物理采样律，会改变模型和目标。

### 3.1 单节点的完整微分

用 $d$ 表示任意参数方向的总微分；固定离散历史标签，但保留连续状态对参数的真实依赖。由有限和逐项求导，

$$
dQ_{na}=\sum_j\bar p_{naj}\left(dF_{naj}-\kappa^{-1}d\log p_{naj}\right), \tag{4}
$$

$$
dV_n=\sum_a q_{na}\left(dQ_{na}+\tau\,d\log\pi_{0,na}\right). \tag{5}
$$

**推导。** $dM=\sum_j e^{-\kappa F_j}dp_j-\kappa\sum_jp_je^{-\kappa F_j}dF_j$，代入 $dQ=-dM/(\kappa M)$ 得式 (4)。对式 (2) 的有限 log-sum-exp 求导得式 (5)。这正是已有式 B5 在每个条件 backup 上的应用，不是只对终局质量做一次普通反传。

由 $dF=dr+V_{naj}d\beta+\beta dV_{naj}$，得到可直接递归的形式

$$
\begin{aligned}
dV_n&=B_n+\sum_{a,j}K_n(a,j)\beta_{naj}\,dV_{naj},\\
K_n(a,j)&=q_{na}\bar p_{naj},\\
B_n&=\sum_aq_{na}\left[\tau d\log\pi_{0,na}
 +\sum_j\bar p_{naj}\left(dr_{naj}+V_{naj}d\beta_{naj}
 -\kappa^{-1}d\log p_{naj}\right)\right].
\end{aligned} \tag{6}
$$

固定折扣时 $d\beta=0$。$K_n$ 是归一化的**梯度传播核**；加入 $\beta$ 后则是折扣信用权重。它在有限风险下通常不同于真实生成核 $q_{na}p_{naj}$。

### 3.2 不同合法路径长度的展开

令根权重 $w_{\mathrm{root}}=1$，每条边按 $w_{naj}=w_nK_n(a,j)\beta_{naj}$ 传播。对式 (6) 逐层代入可得

$$
dV_{\mathrm{root}}=\sum_{n\ \mathrm{nonterminal}}w_nB_n
 +\sum_{l\ \mathrm{terminal}}w_l\,dG_l. \tag{7}
$$

这是有限递归的精确展开，不以平均物理路径长度代替风险占用。停止节点直接结束；若补齐吸收边，取单一动作／事件、零奖励和单位折扣，式 (7) 不变。所有 $w,K,B$ 在当前 forward 值上计算；这里是在展开已经求出的第一阶导数，不能再添加一次“对 $K$ 的 score”，重复计算同一分布依赖。需要 Hessian 时则须进一步对这些系数求导。

## 4. Envelope 能省去什么

给定当前条件核、后继值和 prior，任意内点策略的节点值为

$$
J_n(\pi)=-\kappa^{-1}\log\sum_a
 \pi_a^{1+\kappa\tau}\pi_{0a}^{-\kappa\tau}e^{-\kappa Q_a}.
$$

记对数内各项归一化为 $W_a^\pi$，直接微分得到

$$
dJ_n=\sum_aW_a^\pi\left[dQ_a+\tau d\log\pi_{0a}
 -(\kappa^{-1}+\tau)d\log\pi_a\right]. \tag{8}
$$

当 $\pi=q$ 是式 (2) 的真实最优策略时，代入可得 $W_a^q=q_a$；于是最后一项为

$$
-(\kappa^{-1}+\tau)\sum_aq_a d\log q_a
=-(\kappa^{-1}+\tau)d\!\left(\sum_aq_a\right)=0.
$$

这给出式 (5)，也给出此有限问题的 envelope 解释：对精确最优节点值求第一阶导数，不需要再反传最优 actor 参数的变化。也可以直接对式 (2) 反传；其自动生成的 soft action 权重就是 $q$。

适用范围必须保留：

- 当前优化变量只能控制动作分布；条件生成核、当前 $Q$ 和 prior 在该次节点优化中固定。若策略概率还直接改变物理生成核，$Q$ 额外依赖当前 $\pi$，必须保留该项。
- 整个树的式 (2) 要求节点策略可分别实现最优分布。一个共享、受限的神经 actor 未必同时实现它们。若只证明共享 actor 达到其参数类内的精确驻点／最优点，可以在相应正则性条件下使用该参数优化问题自己的 envelope；它不因此变成这棵树的逐节点 softmax 解。
- 由近似 critic 得到的 $\widehat q$ 一般不等于真实 $q$。此时式 (8) 的 actor 项不保证为零；用 estimated $Q$ 的 envelope 只是在对估计模型的目标求导。
- actor 与生成器共享权重时，能够消去的是最优**概率分布改变**带来的项，不能 detach 同一权重对 encoder 状态、token 概率、HCSN 轨迹、费用或 prior 的影响。未来各层也只有在对应最优条件成立时才可做同样消去。
- 冻结 actor 的权重、同时让生成器改变 actor 读取的状态，也通常会产生 $d\pi$。对该实际闭环求导时，权重冻结本身不能作为删除式 (8) 最后一项的理由。

本接口不为外置平均 KL 的另一目标提供 softmax 或 envelope 结论；两种目标已有解析反例说明不等价。[策略正则接口](NDU_POLICY_REGULARIZATION_ZH.md)

## 5. Prior 的参数依赖与合法菜单归一化

式 (5) 中 $\tau\sum_aq_a d\log\pi_{0a}$ 通常不能删去。“参考网络权重冻结”也不总是意味着该总微分为零：若 prior 读取随 encoder／生成器参数变化的当前状态，它仍通过状态有导数。只有在当前求导坐标下 prior 的值完全不依赖 $\theta$，这一项才消失。

若固定合法菜单上的 prior 来自 logits $b_a$，$\pi_0=\mathrm{softmax}(b)$，则单独的 prior 通道有

$$
\frac{\partial V_n}{\partial b_a}=\tau(q_a-\pi_{0a}), \tag{9}
$$

这里暂时固定 $Q$。同一参数若还改变 $Q$，继续累加式 (4) 的生成器贡献，不能用式 (9) 替代全部梯度。

若从原参考质量 $\rho_a$ 截取合法菜单后归一化，$\pi_{0a}=\rho_a/\sum_{b\in A_n}\rho_b$，在菜单固定的邻域内

$$
d\log\pi_{0a}=d\log\rho_a-\sum_{b\in A_n}\pi_{0b} d\log\rho_b. \tag{10}
$$

归一化项不是可以随意丢弃的常数。用未归一化合法质量作为 prior，会使最优值多出 $\tau\log\sum_{b\in A_n}\rho_b$，是另一个目标。若一起训练 prior，它也成为被优化的目标组成部分；没有固定参考或额外约束时，不能继续把该正则解释成相对原冻结模型的同一偏离费用。

## 6. 连续状态 VJP 与直接参数项怎样合并

为了把式 (6) 落到现有细胞代码，区分节点值的状态导数和固定状态下的参数导数：

$$
g_n=\nabla_xV_n(x,\theta),\qquad e_n=\partial_\theta V_n(x,\theta).
$$

在当前节点状态固定时，令 $T=T_{naj,\theta}(x)$，后继的 $g_{naj},e_{naj}$ 在 $T$ 处求值。$r_{naj}(x,\theta)$ 若含新输出的质量，应先包括这条固定分支内的真实连续生成映射，再求下面的导数。由链式法则，

$$
\begin{aligned}
g_n=\sum_aq_{na}\Big[&\tau\nabla_x\log\pi_{0,na}\\
 &+\sum_j\bar p_{naj}\big(\nabla_xr_{naj}+V_{naj}\nabla_x\beta_{naj}
 +\beta_{naj}(D_xT_{naj})^\top g_{naj}
 -\kappa^{-1}\nabla_x\log p_{naj}\big)\Big],
\end{aligned} \tag{11}
$$

$$
\begin{aligned}
e_n=\sum_aq_{na}\Big[&\tau\partial_\theta\log\pi_{0,na}\\
 &+\sum_j\bar p_{naj}\big(\partial_\theta r_{naj}+V_{naj}\partial_\theta\beta_{naj}
 +\beta_{naj}[e_{naj}+(D_\theta T_{naj})^\top g_{naj}]
 -\kappa^{-1}\partial_\theta\log p_{naj}\big)\Big].
\end{aligned} \tag{12}
$$

叶子取 $g_l=\nabla_xG_l$、$e_l=\partial_\theta G_l$。根若由 encoder 初始化 $x_0=E_\theta(u)$，其中可见输入 $u$ 固定，则

$$
\nabla_\theta V_0(E_\theta(u),\theta)
=e_0+(D_\theta E_\theta(u))^\top g_0. \tag{13}
$$

这些式子说明微观状态的信用既来自后继价值，也来自当前 token 概率、即时多输出质量、prior 和可微费用。共享参数对不同用途的贡献需要相加。把状态 VJP 和 score 各算一遍并不自动重复：前者描述固定离散标签下的连续路径，后者描述标签概率的变化；真正的重复发生在同一随机分布变化既按完整密度、又按同一重参数化路径记账，见 §8。

### 6.1 Token logits 的可编程 cotangent

若某个动作内部的事件概率为 $p_j=\mathrm{softmax}(\ell)_j$，固定各 $F_j$，则式 (4) 给出

$$
\frac{\partial Q_a}{\partial\ell_j}
=-\frac{\bar p_j-p_j}{\kappa}. \tag{14}
$$

这是直接可传给 token head 的向量，外层再乘动作信用 $q_a$。其分量和为零。若同一 logits／权重也影响 $F_j$，还必须通过 $\sum_j\bar p_j dF_j$ 回传那些路径；式 (14) 只代表概率通道。用 argmax token 代替整个概率分布再做普通链式导数，会漏掉该项。

## 7. 与当前 Hepta 初值桥的具体连接

当前已执行的桥接采用固定物理参数、两层各四个双状态细胞：

$$
h=E_\phi(u),\quad s_0=c+\alpha\,\mathrm{reshape}(h),\quad
s_K=\Psi_\psi^K(s_0),\quad z_K=(\mathrm{flatten}(s_K)-c)/\alpha,
\qquad c=-0.2,\ \alpha=0.1. \tag{15}
$$

$\Psi$ 是原 PhaseNetwork 的逐层 sample-and-hold RK4；当前 $K=4$、每宏步两个子步，首层外部输入为零、$U_0=0$。实际训练的 body 只有 $\mathrm{bias}_0,U_1,\mathrm{bias}_1$ 共 24 个参数，域为 $|U_1|\le1,|\mathrm{bias}|\le4$。这里没有执行 first-passage/reset，也不是同时耦合所有层的精确连续流。[设计与原源身份](../ndu_hcsn_bridge_20261223/DESIGN_ZH.md)

从式 (11)–(14) 或终端目标收集作用于 readout 的 $\lambda_z$ 后，真实调用顺序是

$$
\lambda_{s_K}=\mathrm{reshape}(\lambda_z/\alpha),\qquad
(\lambda_{s_0},\bar\psi)=\mathrm{VJP}_{\Psi}(\lambda_{s_K}),\qquad
\lambda_h=\alpha\,\mathrm{flatten}(\lambda_{s_0}). \tag{16}
$$

随后把 $\lambda_h$ 送回 encoder，把 $\bar\psi$ 加入 body 梯度。当前 `bridge.py` 已把两层全部终端 cotangent 传给 `network.pullback`，使用 `backward.initial` 而非零外部输入的 `backward.inputs` 回传 encoder。两个 $\alpha$ 来自不同接口；轨迹是在缩放后的实际初态上求值，不能先删掉初值缩放、再声称得到相同模型。[真实桥接代码](../ndu_hcsn_bridge_20261223/bridge.py)

对当前 digits 的风险中性、单次终端评价，令 $y$ 为真实数字标签、$\widehat I$ 为连续图像，已有目标为

$$
m=\frac{\sum_k(1+3I_k)(\widehat I_k-I_k)^2}{\sum_k(1+3I_k)},\qquad
E[G]=p_y(1-m).
$$

因此 token logits 和像素的导数分别是

$$
\partial_{\ell_j}E[G]=(1-m)p_y(\mathbf1_{j=y}-p_j),\qquad
\nabla_{\widehat I}E[G]=-p_y\nabla_{\widehat I}m. \tag{17}
$$

再乘 sigmoid 的导数就得到图像 logits cotangent。现有训练程序最小化负的 batch 平均 $G$，所以实际梯度多一个负号和 batch 归一化。它已经精确积分了十类 token，并沿式 (16) 更新 encoder、heads 与 body；这里不是另造一个离散梯度实验。[已执行资格](../ndu_hcsn_bridge_20261223/QUALIFICATION_ZH.md)、[真实三臂结果](../ndu_hcsn_bridge_20261223/TRAINING_RESULTS_ZH.md)

加入动态递归时还须补的接线有明确位置：

- 不同动作结束处返回实际状态、输出和预算；分段调用继承前一段状态，而不重复把新的隐藏态映射成一个与前段无关的初态。
- 反馈／预算／mask 对后继的作用进入 $T$ 及其 VJP。现有四模态 `advance` 有 28 维上下文；当前固定零输入的 digits bridge 不能自动替代它。已有接线稿给出新的 $4\times28$ 首层输入矩阵与总计 136 个仿射参数，需要独立资格。[四模态接口](../ndu_hcsn_bridge_20261223/FOUR_MODAL_CONNECTION_ZH.md)
- 若 $r$ 在中间阶段计分，需要在对应宏步或 RK4 stage 注入 cotangent，或用数学等价的分段反向累计。只在最终状态调用当前 terminal-only 桥接，不足以覆盖任意 running reward。
- 参数框上的投影更新与计算环境内的光滑参数导数是两件事。边界处可以使用规定的投影优化步骤，但不能由此声称任意穿过投影／硬阈值的高阶导数成立。

现在的资格与训练支持固定 profile 下的真实离散 VJP，不能把它升级为完整风险递归 actor–generator 联合训练已经执行。新批量 forward 的正确性／性能核验同样不自动提供批量 VJP 或训练加速。

## 8. 连续随机性、硬事件与坐标选择

当前固定 profile 的 phase 演化是确定性数值映射，给定初态没有额外状态密度。应使用其离散 VJP，不能为方便写 score 而虚构一个可微的 Lebesgue 密度。

若将来某个固定事件分支还含连续噪声，可选参数无关基测度 $\mu(d\varepsilon)$，令

$$
T_{naj,\theta}=T_{naj,\theta}(x,\varepsilon),\qquad
M_{na}=\sum_jp_{naj}\int e^{-\kappa F_{naj,\theta}(\varepsilon)}\mu(d\varepsilon).
$$

在合法交换导数与积分的条件下，把式 (3) 换成 $(j,\varepsilon)$ 上的倾斜分布即可。固定 $j,\varepsilon$ 后，对 $F$ 做真实 pathwise 导数；离散标签概率的变化留在 $d\log p_j$。若离散概率本身依赖已观察的基噪声，应在联合积分内使用相应条件概率和其导数，不能仍把它错误地移到积分外。

也可以完全采用参数相关密度的坐标表示，但随后必须对固定轨迹坐标求直接导数，并按该坐标下的密度变化计算 score。对同一个随机变量，先使用重参数化的总路径导数，又添加原密度 score，通常会重复计算。旧语义桥已经明确这一限制。[S1][S2]

以下变化超出当前光滑固定支持接口：

- token top-k／硬截断改变候选集合，dyadic 概率产生或删去零质量，或硬 argmax、量化器跨越阈值；
- 预算越过可行动作门槛、完成状态切换，或参数更新改变离散停止拓扑；
- 首达触发／reset 改变事件时刻和后继初值。确定性横截事件需要正确的事件时间与 reset 敏感度；Brownian first-passage 不能未经分布或核的论证套用同一公式。

固定支持的邻域可以在具有严格可行性 margin 时成立。若实际跨过边界，就应重新确定模型与可行菜单，并处理相应方向导数、边界质量或选择其他合法估计器。不能只把新出现分支的 score 设成零。旧 B5 已给出两点分布的明确支持边界反例，因此本文不新增一个重复的 toy 质量实验。[S1]

## 9. $\kappa\to0$ 的精确改写与数值接口

式 (4) 虽然正确，但直接计算 $\kappa^{-1}E_{\bar p}[d\log p]$ 在小风险系数时不稳定。利用归一化的恒等式 $\sum_jp_j d\log p_j=\sum_jdp_j=0$，可以等价写为

$$
\begin{aligned}
dQ_a
 &=\sum_j\bar p_j dF_j
   +\sum_j p_j A_\kappa(F_j-Q_a)\,d\log p_j,\\
A_\kappa(v)&=\frac{1-e^{-\kappa v}}{\kappa}
=-\frac{\operatorname{expm1}(-\kappa v)}{\kappa}.
\end{aligned} \tag{18}
$$

因此式 (14) 也可表示为 $\partial Q_a/\partial\ell_j=p_jA_\kappa(F_j-Q_a)$。使用 `expm1` 避免直接计算两个接近的概率之差；它没有改变目标或去掉概率导数。

固定一个 backup 的分支值 $F$ 时，有限有界求和给出

$$
Q_a=E_pF-\frac\kappa2\operatorname{Var}_p(F)+O(\kappa^2),\qquad
\bar p_j\longrightarrow p_j,\qquad
A_\kappa(F_j-Q_a)\longrightarrow F_j-E_pF.
$$

于是风险中性节点导数为

$$
dQ_a\big|_{\kappa=0}
=E_p[dF]+E_p[(F-E_pF)\,d\log p]. \tag{19}
$$

这仍含概率 score；它没有在风险中性极限消失。对整个有限树，若分支值、导数和 scores 在局部有共同界，且 $\tau>0$ 固定，可以归纳得到式 (1)–(6) 及其参数导数的相应极限。递归的 $F_\kappa$ 本身随后继 $V_\kappa$ 变化；上述固定 $F$ 的单节点展开不能被当作整棵树忽略后继风险变化的展开。

forward 实现应分别使用稳定的 log-sum-exp 和小参数表达。任取平移中心 $c$，有精确恒等式

$$
Q_a=c-\kappa^{-1}\log\left[1+\sum_jp_j\operatorname{expm1}(-\kappa(F_j-c))\right]. \tag{20}
$$

小 $\kappa$ 可配合 `log1p`，$c$ 可选当前加权均值；大幅值时用 log-sum-exp 的平移形式防止溢出。$c$ 可以依赖参数，但不能漏掉概率归一化；在精确恒等式中，单独的平移导数会相消。$\kappa=0$ 应执行式 (19) 对应的明确分支，不把一个任意正数当作零。有限浮点误差、何时切换表达及其容限需要固定资格；这些代数式不构成全域 IEEE 误差证明。

动作层仍是 $q\propto\pi_0e^{Q/\tau}$，只是 $Q$ 取风险中性递归值。$\tau\to0$ 则涉及最大值与 ties 的另一极限，不能沿用本文依赖正温度和唯一内点最优策略的平滑结论。

## 10. 接入训练时可执行的边界

有限树的精确实现可以先对每个实际分支执行生成与评分，再按式 (1)–(3) 自叶向根求值；反向阶段按式 (11)–(14) 汇集 decoder／token cotangent，并调用真实 phase VJP 和 encoder VJP。成本、预算、支持、prior、评分及模型版本需要与同一轮 forward 绑定。generator 更新后，旧 continuation 数据不再自动代表新转移律。

大树不能完整枚举时，式 (18) 也给出一个采样接口。若按实际条件律 $p_j$ 抽样，定义 $\rho_j=\bar p_j/p_j$，则

$$
dQ_a=E_p[\rho_j dF_j+A_\kappa(F_j-Q_a)\,d\log p_j]. \tag{21}
$$

这个恒等式要求真实 $Q_a$／归一化矩已知；用同批有限 Monte Carlo 样本估计分母再自归一化，一般不是有限样本无偏梯度。整条闭环若按 $q p$ 采样，还须保留由 $\rho$ 逐步乘积产生的风险信用与折扣，不能直接换成普通物理路径平均。重要性权重的方差、覆盖和数值范围均需检验。未知 $Q$ 或转移核引入的是另一个估计误差；已有 critic 均方误差不提供统一控制保证。[critic 误差接口](NDU_CRITIC_PROPAGATION_ZH.md)

现有代码的可复用部分是实际 encoder 初值链、合法 body 的精确离散 VJP，以及 digits token 的完整概率期望。待接入的部分包括多动作风险 backup、递归状态／概率的联合信用、非零上下文、运行奖励位置与真实媒体 codec 的目标关系。四模态 worker 自身已经区分 soft proposal 的梯度和实际序列化目标；新 phase VJP 接入不能消除量化／离散输出的这条差异。[四模态接口](../ndu_hcsn_bridge_20261223/FOUR_MODAL_CONNECTION_ZH.md)

HIA 若承载这一接口，需要实现并核验实际采用的 log-probability、log-sum-exp、`expm1`、风险权重、预算支持和 VJP／导数归约。已有 Q24 选择器的路径一致性不等于这组浮点梯度算子的正确性或速度证据。当前优化仍使用明确的链式法则与离散伴随；只有另行比较一个局部更新估计器与这些完整导数的偏差、方差及任务结果，才可讨论减少反向传播的代价。

这条接口把全局递归信用送到 encoder 初值、微观生成动力学和真实输出概率，而不是只训练外部 scheduler。它也保留了尚未被实验关闭的界限：本文没有使完整自然四模态风险递归训练、学习到的条件律准确性、最强静态对照收益或全模态泛化自动成立。

## 来源与核验范围

- [S1]：直接读取固定 c114 文件的 §4／B5，包括支持变化反例和重参数化限制；Git blob `078856ceaf131ec9d563118dceaa37c098524ab1`。
- [S2]：直接读取固定 c114 文件的 §9／式 16；Git blob `f3f091ae5da89ffe4daebf56e4ca439687618011`。
- 本轮策略正则、critic 传播、初值桥、训练结果和四模态接线均使用上文相对链接的仓内源。单节点导数、递归展开和极限在本文逐项推导，不把未核验的外部定理条件移植到当前模型。
- 本文没有更改任何冻结协议、训练目标、实际样本、代码权重或已保存结果；没有为推导新增轨迹实验。

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/NDU_SEMANTIC_BRIDGE_ZH.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/THEORY_ZH.md
