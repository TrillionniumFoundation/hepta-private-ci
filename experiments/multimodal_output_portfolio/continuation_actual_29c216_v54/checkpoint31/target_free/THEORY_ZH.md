# 从离线 NDU 训练图到目标不可见推理：有限图误差与观测约束

## 0. 本文解决的连接问题

现有真实联合集成合同用已经生成的完整图和 development target 的硬评分选择训练策略。这提供离线 oracle 与权重候选的评价办法。用户实际输入到来时，系统并没有该 target 的未来硬评分表；部署策略必须由当时可见信息作决定。

本文给出一个可实施的连接：训练时由完整 NDU 图产生 action-value 监督；部署时由预先固定的 critic 和合法动作 mask 选择动作，并用有限图 Bellman 残差约束其损失。同时给出一个可检查的观测别名障碍：仅有 physical/cache/encoded 的 feature15，可能不能区分 reset 后不同的 carried output。扩展状态必须由源码的数据依赖决定。

全部结论是下述有限模型的条件定理与实施合同。本稿没有运行模型、训练 critic、生成新数据或取得新的实际误差界；没有把两个 development 输入当作总体泛化证据。来源为已冻结 5cc537 集成合同、7eb2 联合导数包及 b40d 共享 W 源。

## 1. 同一有限问题与可见信息

固定一个 W、输入、费用、实际联合 law 和完整有限决策图。每个节点 n 的状态包括原输入与当前 embedding、physical state/cache、四模态 raw/output、已生成前缀和 history、现金、剩余 flow/reset、entry 标记、三个明示时钟，以及真实 owner/endpoint/source 身份。flow 至多两次，reset 至多一次；t=0 只有 Stop。所有边降低整数秩。

G+ 是既有概率约束递归风险算子。其对子值保序、保持常数平移、sup 范数 1-Lipschitz。定义完整的动作值（包括本节点 controller 费用）：

- Stop：H_n − emit − C_n；
- Flow：(G+(p_n, F_children) − f_n)/α − e_n − C_n，α=5/4；
- Reset：F_reset − P − C_n。

费用和现金按冻结合同，根前置 c_root 最后减一次。合法动作集合 A_n 在选择前可由当前可见账目计算，不读取未来质量。

部署可见信息记为 I_n。它可含输入、历史上已经实际生成的输出、状态和账目，不可含尚未释放的 target 正文、未来硬质量表或事后最优动作标签。训练所得固定模型参数可以进入 critic；这不使 development 数据变成未见测试数据。

一个部署选择器必须是预先固定的映射 π(I_n)，并只输出 A_n 中的动作。离线 oracle 按更丰富的评分表作选择，属于另一信息类。若把两个策略类放在同一底层模型与同一评价函数中，可见信息较少的策略类是较多信息类的子集，故其最优值不大于后者。集合包含关系本身不证明这个差距为零。

以下误差定理直接评价一个确实由 I_n 计算的 π，无须假设它已经拥有离线 oracle 信息。

## 2. 目标不可见 critic 的 Bellman 残差定理

对每个合法动作，由同一固定 critic 返回 \widehat Q_{n,a}(I_n)。令

\[
\widehat V_n=\max_{a\in A_n}\widehat Q_{n,a},\qquad
\pi(n)\in\arg\max_{a\in A_n}\widehat Q_{n,a}.
\tag{1}
\]

固定并列顺序。本文的 \widehat Q 是完整扣费后的动作值；不把不含 controller 费用的中间 Q 混入。

以 T_{n,a} 表示第1节的真实动作算子，接收各 child 的值。假设对**全部被声明的图节点与合法动作**，已有有效非负界

\[
\left|\widehat Q_{n,a}
      -T_{n,a}(\widehat V_{\operatorname{children}})\right|
\le\varepsilon_{n,a}.
\tag{2}
\]

对 Stop 没有 child；对 Flow 置 γ_a=4/5；对 Reset 置 γ_a=1。逆拓扑定义

\[
E_n=\max_{a\in A_n}
 \left\{\varepsilon_{n,a}
       +\gamma_a\max_{j\in\operatorname{child}(n,a)}E_j\right\},
\quad \max\varnothing=0.
\tag{3}
\]

### 命题1：真实 optimal 与部署 policy 均受同一残差包络约束

在上述条件下，

\[
|V_n^*-\widehat V_n|\le E_n,\qquad
|V_n^\pi-\widehat V_n|\le E_n,
\tag{4}
\]

故

\[
0\le V_n^*-V_n^\pi\le2E_n.
\tag{5}
\]

**证明。** 按有限秩归纳。对 optimal，用有限 max 的 sup 范数稳定性、式(2)及每个 T 的 γ_a-Lipschitz 性：

\[
|V_n^*-\widehat V_n|
\le\max_a|T_{n,a}(V^*_{\rm child})-\widehat Q_{n,a}|
\le E_n.
\]

对固定 π，式(1)给 \widehat V_n=\widehat Q_{n,\pi(n)}。同样将其与
T_{n,\pi(n)}(V^\pi_{\rm child}) 比较，得第二式。Stop 为归纳基；所有 reset/flow 边均降低秩。再用可行策略值不超过 optimal 与三角不等式得到式(5)。证毕。

这个证明不要求 critic 误差来自梯度训练，也不把模型的自报 confidence 当作 \varepsilon。式(2)必须由外部有效界或完整保存关系支持。

### 两次 flow / 一次 reset 的显式常数

若所有动作残差均≤ε，则最坏路径上的误差和是

\[
E_{2,1}\le
\left(2+\frac45+\frac{16}{25}\right)\varepsilon
=\frac{86}{25}\varepsilon.
\tag{6}
\]

原因是一次无折扣 reset 的残差放在路径最前时权重最大，两个 flow 后依次乘4/5，终端 Stop 残差也必须计入。可行现金剪枝只能缩小此上界。由此

\[
V^*-V^\pi\le\frac{172}{25}\varepsilon.
\tag{7}
\]

例如，**若**已经取得全图 ε≤10^-4 的有效界，式(7)给损失≤0.000688；这里没有声称实际 critic 已达到这个条件。

两个 row 的根前置费用完全相同时，减去 c_root 不改变两策略的差。若 initial 仍按同一实际 ν(W) 精确计算 G+，保序与1-Lipschitz 性给

\[
0\le U^*(W)-U^\pi(W)\le2\max_r E_{\mathrm{root},r}.
\tag{8}
\]

该式需要同一矩形可行策略类；若额外要求共享神经 actor 的受限实现类，应将 V*明确视为更大控制类的上界，而不能声称其 argmax 已由 actor 实现。

### 近似选择

若选择器仅满足
\widehat V_n-\widehat Q_{n,\pi(n)}≤ζ_n，
则第二个式(4)的界改为 E_n+R_n，其中

\[
R_n=\zeta_n+
\gamma_{\pi(n)}\max_{j\in\operatorname{child}(n,\pi(n))}R_j.
\tag{9}
\]

因此 regret≤2E_n+R_n。区间 max-lower 选择可用实际保存的 action 区间给 ζ 的上界；不能无条件把它称为精确 argmax。

## 3. 生成概率误差如何进入推理损失

以下将 critic 的误差与一个明确定义的预测 law 分开。固定同一 child atom 对应、相同可见状态、相同费用、相同合法动作和同一有限图；若真实与预测模型的 child 状态并不相同，还须另给续值对该状态偏差的有效界，不能只比较概率表。

本 profile 的值盒为 K=[−1/16,1]，宽 M=17/16。因为 βM<1，所有 p∈单纯形及 v∈K^d 下，G+=G0，正支持上的 q 保持非负。对固定 v，归一概率方向的导数代表为

\[
g_i=v_i-\frac{\beta}{2s}(v_i-\mu)^2,\quad
\mu=p\cdot v,\quad s=\sqrt{1+\operatorname{Var}_p(v)/h}\ge1.
\tag{10}
\]

### 命题2：全单纯形的概率稳定界

记 TV(p,\widehat p)=\tfrac12\|p-\widehat p\|_1，则

\[
|G^+_p(v)-G^+_{\widehat p}(v)|
\le K_\beta\,\operatorname{TV}(p,\widehat p),
\qquad K_\beta=M+\frac{\beta M^2}{2}.
\tag{11}
\]

**证明。** 现金平移不改变两算子的差，故将 min(v)移至0，所有 v_i∈[0,M]。式(10)的 g_i∈[−βM²/2,M]，其振幅≤Kβ。对任意零和 d，
|g·d|≤\tfrac12\,osc(g)\|d\|_1。
沿 p 与 \widehat p 的闭单纯形线段积分，即得式(11)。根式内始终≥1，G0 在该线段可微；零参考概率位置由同一连续表达式处理。本固定盒的 G+=G0 证明保证此处不跨入未经处理的负 q 域。证毕。

flow β=1/2 给 Kβ=1377/1024；initial β0=1/4 给 Kβ0=2465/2048。这些是该合法盒的保守常数，不声称最优。

设每个 Stop 的硬质量预测误差≤η_H，每个 flow 的 law TV误差≤η_p，费用、reset 与 child 对应均精确。对任意固定策略及 optimal，有限递推给

\[
E^{\rm model}_{2,1}
\le \eta_H+
 \left(\frac45+\frac{16}{25}\right)\frac{1377}{1024}\eta_p
=\eta_H+\frac{12393}{6400}\eta_p.
\tag{12}
\]

reset 不增加该类局部误差；终端质量项的折扣至多1。预测模型上的精确 greedy policy 因而满足真实 regret≤2E_model。令 D=η_H+(12393/6400)η_p。如果 initial 分布也由另一个模型预测且 TV误差≤η_ν，则任意同一策略的统一模型 value 误差界为 D+Kβ0η_ν。若根据该预测初始目标在同一策略类内选优，则真实 policy regret≤2(D+Kβ0η_ν)；实际优化误差另加。这个统一比较界也适用于预先固定的 shared-parameter 受限策略类，只要两侧确实在同一类比较且误差界对全类有效。

若处于完整矩形策略类，且已由逐节点精确 greedy 同时选得所有节点的预测最优动作，则该选择与 initial ν无关；此特例可保留更紧的 2D。不能将这个特例转用于一般 shared-parameter 受限类。当前实际 ν(W)已有精确公式，不应为了使用这个界而人为换成估计值。

式(12)的分拆只要求真实续值落在 K。对于任意预测续值，使用

\[
|G^+_p(v)-G^+_{\widehat p}(\widehat v)|
\le |G^+_p(v)-G^+_{\widehat p}(v)|
 +|G^+_{\widehat p}(v)-G^+_{\widehat p}(\widehat v)|
\le K_\beta\operatorname{TV}(p,\widehat p)
 +\|v-\widehat v\|_\infty.
\tag{12a}
\]

第一项使用真实 v∈K 下的概率稳定界；第二项使用全域 G+ 的 1-Lipschitz 性。若具体实现只有 G0，所有实际预测续值必须另有 G+=G0 的合法域依据，否则应调用完整 G+ 或拒绝该路径。不得默认预测值在 K，也不得静默裁剪真实续值来满足条件。

式(12)不提供世界 law 的识别方法。真实神经生成状态误差、质量估计偏差和样本外概率校准，只有另有有效输入界时才能填入。两个输入上的实验误差不能被直接扩成总体的 η_H、η_p。

## 4. 为什么仅 feature15 可能不足

冻结源中 kernel 的 feature15 由当前 physical/cache、encoded 和 reference-clock 构成。完整联合状态另保存 raw/output、真实现金、entry 和 history。reset 会把 physical/cache 拉回当前 row/W 的 origin，但 carry 保留 reset 前输出。

因此，两条不同 atom 历史在 depth1 reset 后，可以拥有同一 origin physical/cache、同一 encoded、同一 clock、同一费用账，而带有不同 carried output。若部署 critic 只读取 feature15，连同相同的剩余预算，它就不能区分这两个节点。源码结构允许这种碰撞；是否在当前实际数据上产生不同输出词、不同动作最优次序，需要实际记录判定。本稿不伪造这个实际结论。

一个抽象有限例子说明必要条件。两个节点具有同一可见表示，合法动作都是 Stop/Flow，但完整动作值分别是 (3/4,1/4) 与 (1/4,3/4)。任何仅按该表示决定的确定策略，在至少一个节点损失1/2。这个例子只说明观测受限类的能力边界，不声称它就是当前两个真实输入的数值。

### 命题3：保存区间可给确定 memoryless actor 的别名下界

设一个组 S 中所有节点对拟议 actor 具有完全相同的可见字节和合法动作 mask。对每个节点与动作，已有：

- L^feas_{n,b}：某个完整可行 continuation 的动作值下界；
- U^opt_{n,a}：动作 a 后所有可行 continuation 的真正 optimal 上界。

令

\[
D_{n,a}=\max\left(0,\max_b L^{\rm feas}_{n,b}
                         -U^{\rm opt}_{n,a}\right),\quad
D_S=\min_{a\in A_S}\max_{n\in S}D_{n,a}.
\tag{13}
\]

则任何只依赖该表示的确定 memoryless actor，在组内至少一个节点的 optimal regret≥D_S。

**证明。** 它在整个组选择同一 a。该节点 optimal 至少为任一可行 continuation 的 lower，而以 a 开头的任意 continuation 至多为其 optimal upper。故其 regret≥D_n,a；先对组内取 max，再对可能选择的 a 取 min，得到式(13)。证毕。

不能用某个 selected policy 的 upper 冒充 U^opt；否则式(13)可能错误夸大障碍。当前 joint producer 若仅保存自己的 selected child 值，应先增加独立的 optimal upper 递推与相应资源计数，或者明确报告该下界尚不可计算。表示相等也须比较完整字节与 domain，不凭短摘要相似或只看范数。

本命题只覆盖声明的确定 memoryless 类；历史记忆、补充 carried output 输入或随机控制是不同策略类，需另行分析。

## 5. 可以直接实现的训练和推理分工

训练图保留全部实际生成原件、hard labels、费用与 NDU action-value 关系，用它们训练目标不可见的 critic。训练 loss 可约束 action-value 拟合或 Bellman residual；全局 NDU仍是候选最终评价目标。梯度代理、loss下降和真实 NDU改善分别保存。

部署状态至少包含决定未来生成和效用所需的可见输入：完整当前 physical/cache、已生成输出或其经过验证的充分表示、现金、entry、剩余 flow/reset、三个时钟、风险参数、owner 与模型版本。不能因 encoder 已经给出初始 latent，就在续步中丢弃这些状态。仅有一个未经充分性论证的压缩向量，不使环境自动成为 Markov 系统。

拟议接口分为：

| 接口 | 输入与返回 | 需要核对的关系 |
|---|---|---|
| VisibleDecisionState | 当前可见状态、已生成前缀、现金、mask、owner | 无 target 正文/未来 hard 表；完整 state/carry/cash 来源 |
| PredictedActionValues | 固定 critic 参数、当前可见状态 | 明确标为 prediction，不冒用真实 hard quality 或离线 oracle |
| PolicyChoice | 预测值、合法 mask、固定 tie | 非预见、可执行、预算内；选择绑定当前同一状态 |
| TrainingOracleGraph | 完整实际图与授权 label | 与部署 critic 的权限和数据流不同；历史 development exposure保留 |
| SavedResidualReview | 固定 critic 的全图预测与真实保存关系 | 式(2)逐项包含、式(3)递推、抽象表示的别名检查 |

上述是后继实现合同；当前没有这些接口的已运行 producer。部署可选择直接 critic 或目标不可见的模型规划。两种方式都不能读取评测 target 来决定在线动作，再将该值称作推理效果。

对于固定有限图，式(2)可以通过读取已经封存的图、真实费用、概率与 hard quality，对预先冻结 critic 的全部预测计算。对更大输入域，需要新的验证域、预测误差和表示充分性依据。不能将 development 图上的完整有限检查替代真实世界总体保证。

## 6. HIA 的具体作用

HIA 适合承载当前可见状态的 ABI、合法 mask/现金扣除、预算内 control dispatch、owner/tape 一次消费，以及有明确定义和误差范围的四原子风险/伴随内核。host 的精确有理保存检查可以继续作为原字关系的独立参考。

新四原子风险、carried-output 观察、预测值 provenance 或 critic/native接口均需自己的实现与验证。已有二原子 C0、旧 selector 的有限运行资格不自动覆盖这些接口。本稿没有给新机器码、没有测量性能，也不把语言切换当作 critic泛化或世界模型正确性的证明。

## 7. 由此可闭合和仍需实际工作的事项

已给出：离线 NDU oracle 到目标不可见 policy 的可量化残差桥；两次flow/一次reset的明确损失系数；同一 child对应下的联合 law误差系数；表示别名对确定 memoryless actor 的可检查下界。

需要落实：固定实际 critic、可见状态 ABI、独立训练/评价输入、全图预测保存、真实 residual计算、部署时零target访问记录，以及必要的输出状态增广。当前联合 forward/reverse 的实现和共享 W 实验继续独立推进；这份推理桥不把尚未运行的模块改记为完成。
