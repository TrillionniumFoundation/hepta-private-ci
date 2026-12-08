# 正即时效用递归 NDU 的分布学习边界

这是独立有限律证明与参考，不是一次新的神经实验。固定终值资格、正在执行的两步 native qualification 和 temporal 训练源均不变。新的精确参考 `recursive_propriety_reference.py` 已实际通过；它逐个枚举终端事件、先构造各信息节点的条件 reciprocal moment，再执行递归，未复用下面手工给出的 quadratic 公式。

## 1. 原 profile 的关键非线性

考虑两层

$$
 U_1=i_1+\beta_1/ q_1,\quad
 q_1=\mathbb E[1/G\mid\mathcal F_1],\quad
 U_0=i_0+\beta_0/\mathbb E[1/U_1\mid\mathcal F_0].
$$

若 $i_1>0,\beta_1>0$ 为常数，则

$$
 \frac1{U_1}=\phi(q_1),\quad
 \phi(q)=\frac q{i_1q+\beta_1},\quad
 \phi'(q)=\frac{\beta_1}{(i_1q+\beta_1)^2}>0,
 \quad\phi''(q)=\frac{-2i_1\beta_1}{(i_1q+\beta_1)^3}<0.
$$

因此根值依赖 $\mathbb E\phi(q_1)$，而不仅是 $\mathbb E q_1=\mathbb E(1/G)$。在总体 reciprocal moment 相同的条件下，条件矩的离散程度可以改变根 utility。正即时效用使原 harmonic tower collapse 失效；这也是实际两步资格值得单独做的原因。

这种偏好可合理表达对风险和信息到达时间的态度。需要避免的结论是：只要终值来自 proper score，原递归 NDU 就自动成为真实条件分布的学习目标。

## 2. 不泄露 target 的最小反例

取输出字母表 {A,B}、delta kernel。目标律 $P(A)=3/4$，生成律 $Q(A)=q$。完整 pair score 与正终值为

$$
 S=\mathbf1_{Y_1=T}+\mathbf1_{Y_2=T}-\mathbf1_{Y_1=Y_2},
 \qquad G=\frac6{5-S}.
$$

两条输出独立生成，target 与其独立。信息与抽样顺序如下；独立变量在实际程序中先后抽取可交换，但这里的条件信息集不能交换。

| 层 | 信息集 | 生成器可以依赖什么 | 未知变量 | 递归计算 |
|---|---|---|---|---|
| 根 | $\mathcal F_0$ 为固定公开任务与分布参数 | 公开任务和模型参数 | 两个输出、实际 target | $U_0=i_0+\beta_0/\mathbb E[1/U_1]$ |
| 输出层 | $\mathcal F_1=\sigma(Y_1,Y_2)$ | 已生成的输出；本例没有后续动作 | 实际 target T | $U_1=i_1+\beta_1/\mathbb E[1/G\mid Y_1,Y_2]$ |
| 终端评分 | $\mathcal F_2=\sigma(Y_1,Y_2,T)$ | 无新生成动作 | 无 | 离线评价 G |

因此这个反例不使用 target-conditioned generation seeds、隐藏 target 的 actor 输入或 learned critic。它只研究原始风险聚合本身。

直接对 target 求期望：

$$
 q_{AA}=\frac34,\qquad q_{BB}=\frac{11}{12},\qquad
 q_{AB}=q_{BA}=\frac23.
$$

令 $i_0=i_1=\beta_0=\beta_1=1/2$。四个 prefix 的概率是 $q^2,(1-q)^2,q(1-q),q(1-q)$，所以

$$
 M(q)=\mathbb E[1/U_1]
 =\frac67q^2+\frac{22}{23}(1-q)^2+\frac85q(1-q),
 \qquad U_0(q)=\frac12+\frac{1/2}{M(q)}.
$$

quadratic 系数 $6/7+22/23-8/5=172/805>0$。因此唯一最大根 utility 的分布为

$$
 q_*={(22/23-4/5)\over(6/7+22/23-8/5)}
     =\frac{63}{86}\ne\frac34.
$$

完整精确结果为

$$
 \begin{aligned}
 U_0(P)&=5931/5422, &U_0(q_*)&=198/181,\\
 U_0(q_*)-U_0(P)&=45/981382>0,
 &U_0'(P)&=-38640/7349521\ne0.
 \end{aligned}
$$

相同的终端随机变量 G，如果中间信息集退化为 trivial sigma-field，根值为 $153/140$，也不同于观察两输出时的 $5931/5422$。因此同一终端 law 不能单独决定原 profile 的价值；路径和 filtration 也是偏好对象。

### 任意小的正内层 flow 也可出现偏移

令一般 $P(A)=p\in(0,1)$，内层 $i>0,\beta>0$。置

$$
 a=1-p/3,\quad b=2/3+p/3,\quad c=2/3.
$$

根 denominator 的 quadratic 权重是 $\phi(a),\phi(b),\phi(c)$。其唯一最优点满足

$$
 q_*=\frac{p(ia+\beta)}{(1-p)(ib+\beta)+p(ia+\beta)},
 \qquad
 q_*-p=\frac{p(1-p)i(1-2p)}{3[(1-p)(ib+\beta)+p(ia+\beta)]}.
$$

除 $p=1/2$ 的对称情形或 $i=0$ 外，偏移非零。本例偏向更均衡的生成率；别的风险偏好或信息结构也可能造成集中化。不能把所有不 proper 的目标都笼统叫作 mode collapse。

参考程序枚举七个 p、五个 flow（含 0、1/100、1/2、1、10）的 35 组完整有限模型，逐项验证公式、stationarity 和真实律处的导数；其中的 0-flow 是明确的边界对照。

## 3. 单个 terminal remapping 的普遍局限

令非退化随机变量 $X=1/G$ 固定。若中间信息集 trivial，根 denominator 是 $\phi(\mathbb E X)$；若中间信息足以确定 X，它是 $\mathbb E\phi(X)$。严格 Jensen 不等式给出二者不同。因此，在正内层 flow 下，任何非恒定 terminal remapping 都不能使原 profile 对所有信息到达方式只依赖相同的 terminal law。

另一个更明确但范围有限的结论：若希望对**任意有界 score 的混合**，coarse 与 fully revealed 两种 filtration 都只通过 $\mathbb E S$ 严格保留评分排序，则 $f(S)=1/G(S)$ 与 $\phi(f(S))=1/(i+\beta G(S))$ 都必须是 S 的仿射函数。理由是对任意分布，$\mathbb E f(S)$ 仅由均值决定会强制 Jensen 等号，故 f 仿射。非恒定仿射 f 与严格凹的 φ 复合不再仿射，所以 $i>0$ 时这两个要求不能同时满足。

这不是对所有特殊数据模型、所有可能的 proper loss 或所有受限 filtration 的无条件不可能定理。下面的充分条件说明，某些有结构的正 flow 系统仍能保留正确条件律。

## 4. 原 aggregator 下仍可成立的充分条件

### 4.1 内部 flow 为零的 harmonic tower

若所有非根递归层 $i_t=0$，且 β 为固定正确定数，则 reciprocal tower 可以折叠成 scaled terminal harmonic moment。根额外加一个与模型无关的即时常数也不影响分布最优点。这正是不能把纯 terminal harmonic 结果当作正 flow 新结果的原因。

### 4.2 每层 continuation 条件矩不随状态变化

若在相关模型类中，所有下游条件 reciprocal 矩始终等于同一个总体 $q_\theta$，则递归只是 q 的严格单调标量复合，保留其最优点。这个条件非常强；当前真实 sampled generator 的随机状态不能默认满足。

### 4.3 外生信息分区与逐状态的 proper 学习

设中间状态 z 的分布固定且与 generator/actor 无关。每个 z 的 target 条件律 $P_z$ 在当地 reciprocal 期望内正确平均，每个子目标在 $Q_z=P_z$ 唯一最大，flow 与 β 也不依赖被优化模型。各子评分的 characteristic kernel、embedding 和带宽相对于 generator 参数固定，不能由 generator 同时优化。若所有真实条件律能被同时表示，则原递归 aggregator 对每个正概率子值严格递增，故把每个子律都设为真实律是全局唯一的条件分布最优点。

证明不需要原 operator 是 proper scoring rule：任何严格 coordinatewise increasing 的父节点函数都保留同时可达到的各子节点最大值。具体地，$U_0=i_0+\beta_0/[\sum_z w_z/U_1(z)]$ 对每个 $U_1(z)>0$ 的导数为正。

参考中的两个外生状态权重为 $(1/3,2/3)$，目标率为 $(3/4,1/2)$，flow 和 β 都为 1/2。25 个 rational grid 候选只有真实条件律达到最大值。

局限很重要：内生生成 latent 的 law 往往依赖 θ；共享参数可能不能同时实现全部 $P_z$；数据 target 的条件律也不能凭空写成观察到的一个样本。该充分条件不能从 encoder、critic 的名称或全图 finite gradient 自动推出。

## 5. Utility-level conjugation 可以保留 proper，但它是新 profile

令 S 为 bounded terminal proper pair score，$h_t$ 为可逆严格递增函数。定义

$$
 U_T=h_T(S),\qquad
 U_t=h_t\left(\mathbb E[h_{t+1}^{-1}(U_{t+1})\mid\mathcal F_t]\right).
$$

归纳与 tower 给出

$$
 U_t=h_t(\mathbb E[S\mid\mathcal F_t]).
$$

所以只要根的 target 期望顺序正确，根最优分布仍由 proper score 决定。这个构造适用于任意给定 filtration；不要求将 target 送给 generator。

若取

$$
 h_t(m)=i_t+\frac{\beta_t}{a-bm},\quad a=5/6,\ b=1/6,
$$

并令 terminal $i_T=0,\beta_T=1$，则转换后的 backup 是

$$
 U_t=i_t+\frac{\beta_t}
 {\mathbb E[\beta_{t+1}/(U_{t+1}-i_{t+1})\mid\mathcal F_t]}.
$$

它要求 $U_{t+1}>i_{t+1}$，并在 continuation 里明确去掉下一层即时 offset 和 scale。它不同于原式 $i_t+\beta_t/\mathbb E(1/U_{t+1})$。原本的中间即时效用不再以原方式累计；对 deterministic i、β，根值最终只剩 $h_0(\mathbb E S)$，中间的坐标变换全部消掉。

本反例中，改型根值变成 $1/2+(1/2)/\mathbb E(1/G)$，最优率回到 3/4。对于三种 p、四种 q、四种信息分区（trivial、第一输出、两个输出、仅评价器观察 target），48 个完整有限树的 value 和 forward-Dual gradient 均严格等于 tower 结果。

这提供一个可实现的 proper-compatible 动态坐标体系，但不能把它解释为原始正即时效用 NDU 已经保持了 truth recovery，更不能把被消掉的中间成本仍叫作参与了原目标的 portfolio 管理。

## 6. 对训练与推理工程的直接含义

1. **保留模型分布学习与控制偏好的两条证据链。** proper fitting 用联合数据 law、完整生成梯度和独立 TEST 评价；NDU controller 用外部偏好、完整状态和成本，另证 policy improvement。两条证据不能互相替代。
2. **偏好 fine-tuning 可以有意离开数据律。** 应报告校准与 proper-score 退化/约束，而不是把这种偏移当成证明失效后仍宣称“生成完整真实分布”。
3. **新 conjugated profile 需要新协议。** 源、终值、filtration、actor/critic 值、梯度与 continuation 都要重新登记；不能借用当前原 NDU 两步资格的结果。
4. **不要为这个反例启动新神经实验。** 它是有限模型上的严格反例，已经足够否决无条件等价主张。下一 native 工作应是明确选择 A/B/C 之一并检查新接口，而不是复跑固定终值来覆盖这个理论缺口。

## 精确执行记录

- `recursive_propriety_reference.py`：独立完整八叶终端树、35 组 flow/target family、48 组 conjugated value/gradient、25 个外生分区候选。
- `recursive_propriety_reference_results.json`：实际执行成功，0 neural、0 RNG、0 optimizer、未读 TRAIN/DEV/TEST。
- 引入的 Dual/Fraction 原语来自已冻结 `proper_harmonic_reference.py`，程序执行前核对其 SHA-256；具体 recursive 公式与全 outcome 枚举在新文件中独立实现。
