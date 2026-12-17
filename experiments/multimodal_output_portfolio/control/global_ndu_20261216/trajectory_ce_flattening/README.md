# 加性 entropic 子类：递归效用、整条轨迹与无比值训练目标

## 1. 可实现的桥接结果

对明确声明的 **加性净奖励 + 条件 entropic CE** 子类，递归评价可以精确展平：
无折扣时各层使用同一风险参数；有折扣时，下一层风险参数必须随折扣缩放。
因此，对固定输入和固定策略，可以直接生成完整轨迹，最后只评价一次根 CE。
这消除了该策略评估所需的嵌套条件模拟树，保留轨迹内部的全部相关性。

更直接的训练路线是仿射指数效用 `J_eta`：它与同一个根 CE 有相同的总体最优
策略，并具有一条完整轨迹即可无偏估计的一阶梯度，无需经验 partition 比值。
已有 controlled-CE 多项式仍可用于估计 CE 数值；它也能处理“平均每个输入的
条件 CE”这一不同训练目标的近似，而不能将后者默默改成平均指数效用。

指数效用的乘法 Bellman 结构属于经典 risk-sensitive MDP 方法，见
[Howard–Matheson (1972)](https://doi.org/10.1287/mnsc.18.7.356)；折扣总回报及其
扩展状态处理见 [Bäuerle–Rieder (2014)](https://publikationen.bibliothek.kit.edu/1000039663/3282526)。
一般递归风险度量有更广的结构，见
[Bäuerle–Glauner (2021, European Journal of Operational Research)](https://doi.org/10.1016/j.ejor.2021.04.030)。本补遗的贡献是将这一经典
子类与本仓的固定 gap 联合 score、完整轨迹 cotangent、controlled-CE 和控制
误差账本对齐，并提供精确的小型算例；不把它称作一般 NDU 的唯一形式。

## 2. 固定递推约定和风险日程

给定有限 H、固定策略 pi 及历史过滤 \(\mathcal F_0\subset\cdots\subset\mathcal F_H\)。
净奖励 \(R_k\) 含本步质量增益和成本，在 \(\mathcal F_{k+1}\) 可测；它可以和
下一状态相关。终端奖励 \(G\) 在 \(\mathcal F_H\) 可测。固定确定的
\(\beta_k>0\)，定义 \(\gamma_0=1,\gamma_{k+1}=\gamma_k\beta_k\)。
有限 horizon 的恒等式允许大于 1 的 beta；通常折扣采用 beta<=1。

对 \(\eta_0>0\)，令 \(\eta_k=\eta_0\gamma_k\)，并**采用以下约定**：

\[
V_H^\pi=G,\qquad
V_k^\pi=-{1\over\eta_k}\log E^\pi\left[
 e^{-\eta_k(R_k+\beta_kV_{k+1}^\pi)}\mid\mathcal F_k\right]. \tag{1}
\]

要求相应 exponential moments 有限且为正；固定有界净奖励和终端奖励是充分条件。
本稿 beta、根 eta 都不随训练参数变化。若要学习它们，必须重新计入风险日程、
折扣乘积及 eta 本身的导数。

当 R_k 在当前条件下已知时，cash invariance 和尺度恒等式给出
\(V_k=R_k+\beta_k\operatorname{CE}_{\beta_k\eta_k}(V_{k+1})\)。因此把约定改写为
`r + beta * CE_eta(V_next)` 时，CE 的下标应该是这里的 `eta_(k+1)`；不能继续
使用相同下标再声称是同一折扣目标。随机 R_k 一般不能移出条件 CE。

## 3. 固定策略的精确展平

**定理 1。** 在 (1) 的条件下，令

\[
T=\sum_{k=0}^{H-1}\gamma_kR_k+\gamma_HG.
\]

则 \(V_0^\pi=\operatorname{CE}_{\eta_0}^\pi(T\mid\mathcal F_0)\)。更一般地，
\(V_k^\pi\) 是风险参数 eta_k 下、相对 k 时点折扣的剩余总回报 CE。

**证明。** 写 \(Z_k^\pi=e^{-\eta_kV_k^\pi}\)。由于
\(\eta_{k+1}=\beta_k\eta_k\)，

\[
Z_H^\pi=e^{-\eta_HG},\qquad
Z_k^\pi=E^\pi[e^{-\eta_kR_k}Z_{k+1}^\pi\mid\mathcal F_k]. \tag{2}
\]

\(e^{-\eta_kR_k}\) 在下一层历史可测。反复用条件期望 tower property，得到

\[
Z_k^\pi=E^\pi\left[
\exp\left(-\sum_{j=k}^{H-1}\eta_jR_j-\eta_HG\right)
\mid\mathcal F_k\right].
\]

将 \(\eta_j/\eta_k=\gamma_j/\gamma_k\) 代入，取负对数即得结论。这里没有
把 \(E[e^{-\eta_kR_k}Z_{k+1}]\) 拆成两个期望，也未假设轨迹内部独立。

无折扣 beta=1 时，这正是固定 eta 的 tower 结构。eta0=0 时单独取风险中性
递推和普通期望；不能从恒等于 1 的 partition 恢复 value。若某一步 beta=0，
可在该步截断后续奖励，本文严格正 beta 的除法公式不再用于其后层。
一般非线性 aggregator、任意不同层风险参数和不匹配的折扣约定不满足此证明。

### 风险日程不匹配的精确反例

根节点没有随机性或奖励，beta0=1/2；下一步奖励等概率为 0、ln4，根 eta0=1。
正确日程 eta1=1/2 给根 CE 为 \(-\log(3/4)\)。若仍把 eta1 固定为 1，递归值是
\(-\tfrac12\log(5/8)\)，两者差

\[
\operatorname{CE}_{1}(T)-V_{0,\mathrm{wrong}}
=\tfrac12\log(10/9)>0. \tag{3}
\]

后者仍是一个可定义的递归目标，只是不同目标。终端奖励也必须乘 gamma_H；
例如两步 beta 均为 1/2、仅有确定终端 ln4 时，根值是 `(ln4)/4`。

## 4. 动态最优控制的 partition Bellman

假定状态充分、可行控制按历史可拼接，净奖励/下一状态联合核为
\(P_k(dr,ds'\mid s,a)\)，终端 G 是状态函数。状态需保留时间、预算、输出历史
以及控制所需的信息；对历史任意函数成立的定理 1，不会自动证明压缩 encoder 状态
已经充分。假定可测的最小化选择存在；有限状态/动作及固定 tie-break 是直接例子。

**定理 2。** 最大化 (1) 的 CE 等价于最小化 root partition，而且

\[
Z_H^*(s)=e^{-\eta_HG(s)},\qquad
Z_k^*(s)=\inf_{a\in A_k(s)}\int e^{-\eta_kr}Z_{k+1}^*(s')P_k(dr,ds'\mid s,a),
\quad V_k^*=-\log Z_k^*/\eta_k. \tag{4}
\]

**证明。** 负对数严格递减，将 sup value 转成 inf partition。任一后续策略的
partition 不小于 Z*；乘正权重、取条件期望保留此序。可测的最小化动作和后续
最优选择可以逐历史拼接，给出反向不等式。归纳到根，定理 1 将结果连到完整轨迹
目标。若只存在近似可测选择，保留相应控制 gap。

在没有额外耦合约束的这一动作集内，动作随机化只形成条件 partition 的凸组合，
不会低于最小纯动作。但跨历史的期望资源约束或其他非矩形约束需另行建模，不能
套用这个结论。硬逐路径预算可以进入充分状态和可行控制集。
STOP 可用吸收动作表示：在发生的时点 tau 记入终止净奖励，后续奖励置零；其
权重是 gamma_tau。不得把中途终止奖默认当成 gamma_H 加权的终端奖励。

## 5. 完整轨迹的无比值训练目标

固定同一个根条件，令 \(p_\theta(\tau)\) 为共同参考坐标下的完整轨迹密度。
定义 \(S_\theta=\nabla_\theta\log p_\theta(\tau)\)、
\(D_\theta=\nabla_\theta T_\theta(\tau)\)，后者固定所有随机观测坐标。
在 beta 固定时，\(D_\theta=\sum\gamma_k\partial_\theta R_k+\gamma_H\partial_\theta G\)。
假定可以交换导数和积分，且条件 score 均值为零。参数邻域内的共同可积支配
（例如有界 T 和相应 path/score 导数的统一支配）是一条充分路线；只有单个参数点
的矩有限不能代替这项条件。本仓此前 Fisher/Jacobian 结果可用于验证其中部分矩条件。

固定中心 c、固定 eta>0，写
\(h=e^{-\eta(T-c)}\)、\(Z_c=Eh\)。根 CE 为 \(C=c-\log Z_c/\eta\)，定义

\[
J_\eta={1-Z_c\over\eta}
=E\left[{-\operatorname{expm1}(-\eta(T-c))\over\eta}\right]. \tag{5}
\]

**定理 3。** 对同一个根目标及可行策略类，最大化 J_eta 与最大化 C 有相同的
总体 argmax，且

\[
\nabla J_\eta
=E\left[hD_\theta-{h-1\over\eta}S_\theta\right]
=Z_c\nabla C. \tag{6}
\]

**证明。** J 和 C 都是同一个 Z_c 的严格递减函数。对 Z_c 求导得
\(\nabla Z_c=E[h(S_\theta-\eta D_\theta)]\)；再利用 \(ES_\theta=0\)，即得
(6)。所以括号内的一条完整轨迹就是 J 的无偏一阶梯度估计。eta=0 时连续延拓为
\(J_0=E(T-c)\)、\(\nabla J_0=E[D_\theta+(T-c)S_\theta]\)。

实现可以把 transformed reward `-expm1(-eta*(T-c))/eta` 与一次完整 joint
log-density 送入已有 degree-1 `polynomial_law_value`；eta0 用 `T-c`。
其 payoff VJP 正是 hD，law VJP 是 transformed reward 乘一次 joint score。
有限 M 的均值仍无偏，不需要 self-normalized ratio。J 本身不是 CE 的校准数值。
中心/风险参数、浮点 expm1 的除法域和 exp 权重范围必须保持实现合同；数学恒等式
并不提供全 F64 输入上的稳定性保证。

相邻 API 与三步图协议见 [ENGINEERING_PROTOCOL.md](../trajectory_partition/ENGINEERING_PROTOCOL.md)。
它明确固定一个输入，M 表示该输入的完整轨迹副本。该新 Torch gate 在本稿首次
冻结时尚未执行，其实际状态以独立运行回执为准；本目录的有限树 oracle 不替代它。

完整 joint score 包含每个随机 encoder、action-policy、STOP gate、reset 和
随机 decoder 因子的贡献，各因子只计一次。共享多头、共享 Brownian noise
不能按输出头重复计 score。固定 gap 历史下的下一步 gap 是已观测坐标；
物理 `V=b-U` 的 payoff transport 导数仍在 D 中。确定性控制/encoder 路径计入
其物理参数与 payoff 导数，不为确定动作虚构一个 Lebesgue 密度。
不能同时对同一个重参数化样本使用全部 pathwise 导数和全部 law score 而双计。
参数相关硬可行 mask、改变支持的 argmax 边界和最优 value 的可微性仍需分别处理。

## 6. 在根使用已有 distinct-index controlled CE

若希望报告 CE 数值，取对全部候选策略有效、与 theta 无关的 \([L,U]\)。令
\(m=(L+U)/2,t=\eta(U-L)/2,a=\cosh t\)，
\(Y=e^{-\eta(T-m)}/a-1\)、\(\mu=EY\)、\(r=\tanh t<1\)。则

\[
C=m-\log(a)/\eta-\log(1+\mu)/\eta,
\quad P_d=m-\log(a)/\eta+\sum_{j=1}^d{(-1)^j\mu^j\over\eta j}.
\]

已有的完整轨迹 IID replicas 提供 distinct-index U-statistics，M>=d，满足
\(E\widehat P_d=P_d\)。其 cotangent 给出同一个总体多项式的无偏一阶梯度，
因为每个样本的权重不依赖它自己的 Y。这里每份样本是**整条联合轨迹**，不是四个
非独立模态，也不是同一条轨迹的 H 个时点。轨迹内部依赖完全允许。

对同一个根目标、共用上述常数，甚至无需用截断误差推断最优策略位置：

\[
\nabla P_d=[1-(-\mu)^d]\nabla C,\qquad 1-(-\mu)^d>0. \tag{7}
\]

这是因为两个关于 mu 的导数分别为
\(-[1-(-\mu)^d]/[\eta(1+\mu)]\) 与 \(-1/[\eta(1+\mu)]\)。故所有 d>=1
的**总体** P_d 与真 CE 保持完整排序和 argmax；degree1 已足够保留策略目标。
高阶主要改善 value 与梯度尺度近似，不是为了修正这个子类的总体最优点。
单次高阶 U-statistic 的排序、一般 stagewise 多项式替换，以及依赖同批输出的
任意 nonlinear outer loss 不自动继承这一性质。

仍可沿用已证的误差界

\[
|C-P_d|\le B_d:={r^{d+1}\over\eta(d+1)(1-r)},\quad
\|\nabla C-\nabla P_d\|\le r^d\|\nabla C\|.
\]

其 sampling 方差取决于完整轨迹的 path/score 二阶矩，不能用单步矩替代。
已实现的 cotangent 核省去显式 `[M,P]` 参数梯度表，不意味着整张模型反传图
只占 O(Md) 内存。

## 7. 每个输入的风险与跨输入风险必须区分

令 X 是 prompt，模型参数在不同 prompt 间共享。以下是不同训练目标：

1. 固定输入：\(C_x=\operatorname{CE}_\eta(T\mid X=x)\)。
2. 平均条件风险：\(E_X C_X\)。
3. 联合根风险：\(\operatorname{CE}_\eta(T)\)，其中 prompt 也属于根概率分布。

对 1，(5)--(7) 精确保留 argmax。对 3，使用全局同一个固定中心 c，直接平均
完整 joint-root trajectories 的 J 也保留 argmax。对 2，一般不能用平均 J 替代：
\(E_X\nabla J_X=E_X[Z_{c,X}\nabla C_X]\)，正因子随 prompt 变化。

**两输入反例。** 固定共享策略类只有 A/B，两输入等概率。A 的确定奖励为
\((\log4,-\log2)\)，B 为 \((0,0)\)，eta=1、中心0。平均条件 CE 中，A 的优势
为 \(\log2/2>0\)；平均 J 中 A 为 \(-1/8\)、B 为0，选择反过来。联合根 CE
对 A 为 \(-\log(9/8)<0\)，与平均 J 的选择一致。如果允许各 prompt 任意自由
拼接最优策略，此耦合反例的策略类会改变，不应沿用它的结论。

若中心依赖 prompt，平均 J 对应的是联合 `T-c_X`，不再保证联合 T 的同一最优
策略。上述反例使用 `exp(c_X)=(16,1)` 即再次改变联合选择；全局常数中心才是
该联合目标无害的中心化。用同批数据估计或学习中心也需另算相关性/参数导数。

对平均条件 CE，仍可**逐 prompt 展平后使用根 P_d**。如果整个策略类和全部输入
共用合法幅宽，\(|C_x-P_{d,x}|\le B_d\)，那么
\(|E C_X-E P_{d,X}|\le B_d\)；总体平均 P_d 的 epsilon 最优策略在该类中的
平均条件 CE regret 至多 \(2B_d+\epsilon\)。较细的输入相关界可用 \(2E B_{d,X}\)。
这仍然避免每条轨迹内部的 nested 模拟树，但保留有限采样、输入泛化与优化误差。

## 8. 成本、critic 与控制误差

固定策略生成 M 条完整 horizon-H 轨迹需要 O(MH) 个 transition；根多项式的
固定 degree recurrence 需要 O(Md)。这消除了 branching 树，不保证达到给定误差
所需 M 很小。若每步奖励幅宽为 d_k、终端为 d_G，总幅宽至多
\(D_T=\sum\gamma_kd_k+\gamma_Hd_G\)。无折扣时它可随 H 增长，exp 权重和
r 接近1会恶化方差与近似常数。固定 beta<=bar_beta<1 和统一 stage bounds 可
控制幅宽，但不能单凭此推断无限 horizon 的完整梯度/最优控制结论。

完整 rollout 评价固定策略无需 bootstrap critic。若实际用 critic 替代终端 G，
且统一误差为 delta_G，则根 CE 误差至多 gamma_H*delta_G；其他 stage payoff
误差按 gamma_k 加权。模型 law 误差、控制求解误差和受限策略类 gap 仍分别记账。
用 critic 选动作时，它也会影响最终策略质量；展平不会证明该策略全局最优。

例如对一个固定有限候选策略集，假设 J 的统一评价误差不超过 b、求解器在估计
J 上 epsilon 最优，且每个策略 \(Z_c\ge z_{\min}>0\)，则类内真 CE regret 为

\[
C^*_{\Pi}-C^{\hat\pi}
\le {1\over\eta}\log\left(1+{\eta(2b+\epsilon)\over z_{\min}}\right). \tag{8}
\]

证明先由两次 uniform error 得 \(J^*_{\Pi}-J^{\hat\pi}\le2b+\epsilon\)，再用
\(Z_c^{\hat\pi}-Z_c^*=\eta(J^*_{\Pi}-J^{\hat\pi})\)。若与全部可行策略比较，
还要加上受限策略类 gap。b 的估计须满足固定/可预测 query 和新鲜独立批次条件；
同批先选策略再只按最后一个 query 计置信区间不成立。连续神经策略的全域 uniform
误差与全局 optimizer gap 不能由一个点的无偏梯度替代。eta=0 时类内 regret 界
直接为 `2b+epsilon`。

## 9. 预声明有限树 oracle

`verify_trajectory_ce.py` 固定六组，分别在 Decimal80/120 下执行；所有决策性
概率、partition、U-statistic 等式用 Fraction，Decimal 用于独立 CE/有限差分。

- 三个正 beta 日程、八个完整纯策略：24 个固定策略两步树，各四条终端路径；
  stage 奖励和终端奖励均为 `4*ln2` 的整数倍，精确 exponential partition 为有理数。
  对照直接展平、独立 nested CE、风险中性值和 H=0 边界。
- partition Bellman 与八策略穷举；固定公共 bounds 下 d1..4 的总体多项式、J
  与真 CE 最优策略集合一致。保留 stage/continuation 相关项不能拆期望的反例。
- 不匹配固定 eta 的严格差 `ln(10/9)/2`，及终端 gamma_H 缩放。
- 受耦合的 A/B 两 prompt 反例，以及 prompt-dependent center 改变联合目标。
- 12 个两步可微 joint-law 参数配置，joint score 含两个条件 Bernoulli 因子；
  净奖励也依赖参数。eta=0 / eta=0.6 的 J/CE 梯度分别对两个预定步长做 Decimal 中心差分。
- 三个参数、三个 degree、M3：每组穷举 64 个完整 trajectory sample worlds，
  检查 distinct-index value/score-gradient 精确无偏、plugin 偏差和 CE 截断界。

它是固定小树的代数与工程证据，未运行 reset law、真实模态、模型训练或科学 trial。
源码在执行前冻结，独立复核后只做一次有界标准库运行，保留完整 JSON 与实际回执。

## 10. 实际工程验收

执行源为 `5f630fd18ecfbab0b762a2ddd55bd59e4ccf5d6f`，16609 bytes，SHA256
`d60819fb8c6b1269210d4b7728172cce5c5452c1b5c41148c0e3c40374b19c25`。
初稿 `f0f2a363a1047cf576458d45b3ea490fc10005d9` 未执行；独立审查建议将相关项
反例改为从明确的两原子分布求期望，最终源完成这一修改，cohort/容差不变。
`repo_audit` 完整静审源码和正文，没有数学阻断；其审阅不冒充独立重跑。

实际一次运行使用 Python 3.12.16、单 CPU、256 MiB 地址空间上限、CPU 10 秒和
wall 20 秒上限。六组全部通过，退出码0，stderr为空；源码含写出约 0.5513 秒，
外层约 0.7123 秒，child RSS 峰值16088 KiB。没有随机抽样、reset law、模型调用
或训练更新。

24 个 fixed-policy profiles 的 Decimal80 最大等式误差为 `2e-79`，两步长梯度
有限差分最大误差约 `2.224e-36`，80/120 位结果最大差约 `6.754e-80`。Fraction
partition 与 U-statistic value/gradient 等式均精确成立。三个控制 cohort 的
最优策略都为 `(0,0,0)`，其证据范围是该有限集合上的等价性及最优值核对。

完整 `verification.json` 为352435 bytes，SHA256
`b366837bd2391dd58bbdc3fecbf029a55bef5a4860409fa46fc8e874d5f1ca3d`，Git blob
`37795850d5e07c041b0ae363c8284b48789e587b`。上传后以本地原 bytes 的 Git object
identity 核对，未由摘要重构数据。实际运行回执为
`63a4937c6c31fd450c6b65988eb260a15db25902`，stdout 为
`2c554d9119acbc83296d2011bb2aca759e2a3c36`，有界执行器为
`3ab1ad7704714f25469231905269f68f515a462e`。新多步 Torch 图的验收另由其独立协议
和回执记录。
