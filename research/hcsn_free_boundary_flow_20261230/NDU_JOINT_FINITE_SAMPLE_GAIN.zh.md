# 联合路径似然下的有限样本 NDU 增益下界

2026-12-30。本文仅作数学推导；科学求值、路径采样、模型前向、资格执行、BP、训练和 checkpoint 编辑均为 **0**。不修改已冻结的源码、协议、旧理论或实验结果。

## 1. 结论与证明对象

本文在 [NDU_JOINT_PARAMETER_FIELD_EDIT.zh.md](NDU_JOINT_PARAMETER_FIELD_EDIT.zh.md) 的共同联合路径 law 上，给出**带明确联合失败概率**的有限编辑 NDU 增益下界。所用前稿为 20,014 B，SHA256 `2c74fca409f01dd55f3592db691b4b277f2adba01b5f03d9aecb956fbcb9f1d6`。

候选在独立验证数据之前固定。对同一基点路径作精确似然重加权，可直接估计有限的均值与方差变化；这一步不需要 BP，也不需要先得到联合梯度的解析式。代价是完整路径采样、有效似然计算与有限样本不确定性，不能将其表述为确定性的解析 oracle。

固定 \(Y\in[A,B]\)、\(R=B-A\)，定义

\[
m=E_\theta Y,\quad v=\operatorname{Var}_\theta Y,
\qquad F=m-\lambda(\sqrt{1+v}-1),
\]

\[
\mathcal H(U)=\kappa U+\varepsilon\log\cosh U=F,
\qquad \lambda\ge0,\quad\kappa>\varepsilon\ge0.
\tag{1}
\]

对实际候选增量 \(\delta\)，用 \(\Delta m=m(\theta+\delta)-m(\theta)\) 等符号表示同一真实模型的有限变化，不是导数或线性响应。

## 2. 候选、验证样本与法则身份

沿用前稿的固定可逆 \(\Sigma\)、共同唯一非爆炸弱 law、冻结有界可预测特征 \(\Psi(t,X)\)、固定 canonical reset／不应期与同一 payoff。记 \(\Xi=\Sigma^{-1}\Psi\)，在当前基点 law 下

\[
Z_\delta=\int_0^T\langle\Xi(t,X)\delta,dW_t^\theta\rangle,
\qquad
Q_\delta=\int_0^T\|\Xi(t,X)\delta\|^2dt
\le e_\delta:=\delta^T\overline G\delta.
\tag{2}
\]

Q 一般随机；\(\overline G\) 是已经包含噪声白化的确定逐路径上界矩阵。本文不假设给定 Q 后 Z 为 Gaussian。

设 \(\mathcal D\) 是训练、提案和已暴露开发数据产生的信息。基点、有限候选列表 \(\delta_1,\ldots,\delta_K\)、其实际存储值、样本量、配对规则和失败概率预算均在读取验证数据前固定，可为 \(\mathcal D\)-可测量。条件于 \(\mathcal D\)，候选视为确定，验证路径须独立同分布于所声明的当前基点 law，且验证随机性独立于 \(\mathcal D\)。

若候选由旧数据挑选，这不妨碍使用新的独立验证样本；但反复看过的数据不能仅改名后就称为独立验证集。本稿每批使用一个冻结基点。多个基点应分别满足各自的采样与似然合同，再联合分配失败概率。

每条验证样本是**整个相关网络的联合路径**。方差估计的每一对由两条独立完整路径组成，各对也独立同分布。若目标还包含固定有限输入分布，输入标签及其条件路径一并重新独立抽取；不能在两个副本间强制共用一个输入，进而丢掉任务间方差。

以下概率论证均可先条件于 \(\mathcal D\) 进行，再通过全期望得到同一无条件失败概率上界。这里的“无条件”指对提案随机性再平均，**不指取消失败概率的确定性增益保证**。后文没有把任意新增拟合或无限次重试纳入合同。

## 3. 随机 Q 下的精确似然与二阶矩

共同 law 的有限似然为

\[
L_\delta=\frac{dP_{\theta+\delta}}{dP_\theta}
=\exp(Z_\delta-Q_\delta/2),\qquad E_\theta L_\delta=1.
\tag{3}
\]

由于 \(Q_\delta\le e_\delta\)，二倍 score 的随机指数也满足 Novikov 条件。记

\[
\mathcal E(2Z)_T=\exp(2Z_\delta-2Q_\delta),
\qquad E_\theta\mathcal E(2Z)_T=1.
\]

\[
E_\theta L_\delta^2
=E_\theta[\mathcal E(2Z)_T e^{Q_\delta}]
\le e^{e_\delta}.
\tag{4}
\]

这一步使用逐路径确定上界，没有把 \(Q_\delta\) 与随机指数视为独立。以下允许使用任意已证明的确定数 \(C_\delta\ge E L_\delta^2\)，其中 \(C_\delta\ge1\)；式(4)给一种选择 \(C_\delta=e^{e_\delta}\)。于是

\[
E_\theta(L_\delta-1)^2
=E_\theta L_\delta^2-1\le C_\delta-1.
\tag{5}
\]

有限能量没有使 L 成为有界随机变量。本文使用有限二阶矩的尾界，不套用需要样本逐点有界的 Hoeffding 界。

## 4. 有限输入与确定不变的特例

如果输入 i 按固定 \(p_i\) 抽取，每个条件路径具有确定上界 \(e_{i,\delta}\)，则正确的联合二阶矩上界是

\[
C_\delta=\sum_i p_i\exp(e_{i,\delta}).
\tag{6}
\]

因为任务概率不变，联合似然就是对应条件路径似然，先条件化即可证明式(6)。也可使用 \(\exp(\max_{i:p_i>0}e_{i,\delta})\) 这一较粗上界。

只拥有平均能量 \(\sum_i p_ie_{i,\delta}=\delta^T\overline G_{\rm avg}\delta\) 时，不能把式(6)替换成其指数：指数凸性给的方向是

\[
\exp\!\left(\sum_i p_i e_{i,\delta}\right)
\le\sum_i p_i\exp(e_{i,\delta}),
\tag{7}
\]

而非所需的上界。此前有限输入 Hessian 定理可用平均 Gram，是因为相关二阶导数界线性于条件能量；这不使指数二阶矩也服从相同平均规则。

若 \(e_\delta=0\)，则 \(Q_\delta=0\)，Itô 等距给 \(Z_\delta=0\) 几乎处处，故 L=1、编辑前后 law 相同。更一般地，只要已证明 \(C_\delta=1\)，式(5)也给 L=1。此时

\[
\Delta m=\Delta v=\Delta F=\Delta U=0.
\tag{8}
\]

这是确定不变的情形，不应通过带舍入噪声的统计值声称正增益。\(R=0\) 时收益恒定，同样直接给式(8)。以下非退化统计门只用于需要验证的候选。

## 5. 中心化有限增量及其二阶矩

令 \(c_Y=(A+B)/2\)。由 \(E(L-1)=0\)，

\[
\Delta m=E_\theta[Y(L-1)]
=E_\theta H_m,
\qquad H_m=(Y-c_Y)(L-1).
\]

\[
E_\theta H_m^2
\le\frac{R^2}{4}(C_\delta-1)
=:V_{m,\delta}.
\tag{9}
\]

这是有限差的恒等式，没有把 \(L-1\) 线性化为 score。中心化用的是固定范围中点，不是从验证样本另行拟合的中心。

对两个独立完整联合路径，写 \(Y_1,Y_2,L_1,L_2\)，并令

\[
D=\frac{(Y_1-Y_2)^2}{2},\qquad
0\le D\le R^2/2,\qquad
E_{\theta\otimes\theta}D=v(\theta).
\tag{10}
\]

编辑后的双副本 law 相对基点双副本的似然是 \(L_1L_2\)。两个输入与路径均独立时，

\[
E(L_1L_2)=1,\qquad
E[(L_1L_2)^2]=(EL^2)^2\le C_\delta^2.
\tag{11}
\]

于是

\[
\Delta v=E[D(L_1L_2-1)]=E H_v,
\qquad H_v=(D-R^2/4)(L_1L_2-1),
\]

\[
E H_v^2\le\frac{R^4}{16}(C_\delta^2-1)
=:V_{v,\delta}.
\tag{12}
\]

使用式(4)时，两项分别为 \(R^2(e^{e_\delta}-1)/4\) 与 \(R^4(e^{2e_\delta}-1)/16\)。使用有限输入式(6)时，分别为 \(R^2(C_\delta-1)/4\) 与 \(R^4(C_\delta^2-1)/16\)。不能将第二项的平方遗漏，也不能只独立复制同标签下的条件路径。

式(9)/(12)界的是二阶矩，因而也界对应方差；不需要事先知道真实 \(\Delta m\) 或 \(\Delta v\)。

## 6. 单个候选的单侧尾界

对候选 k，使用 \(n_k\ge1\) 条 iid 路径估计均值变化，使用 \(s_k\ge1\) 个 iid 完整路径对估计方差变化：

\[
\widehat d_{m,k}=\frac1{n_k}\sum_{j=1}^{n_k}H_{m,k}(X_j),
\qquad
\widehat d_{v,k}=\frac1{s_k}\sum_{j=1}^{s_k}
 H_{v,k}(X_{j,1},X_{j,2}).
\tag{13}
\]

均值估计可以共享这些配对路径；两个统计量之间不要求独立。要求的是各自平均内部的观测独立同分布，特别是各完整路径对内部独立且各对 iid。把同一批路径的所有重叠二元组合当成 \(n(n-1)/2\) 个 iid 观测，会错误缩小这里的方差界。

由式(9)/(12)，两个平均的方差分别不超过 \(V_{m,k}/n_k\)、\(V_{v,k}/s_k\)。Cantelli 不等式对 \(\operatorname{Var}(W)\le w\) 给

\[
\Pr(W-EW\ge r)\le\frac{w}{w+r^2},\qquad r>0.
\tag{14}
\]

预先分配 \(\alpha_{m,k},\alpha_{v,k}\in(0,1)\)，取

\[
r_{m,k}=\sqrt{\frac{1-\alpha_{m,k}}{\alpha_{m,k}}
 \frac{V_{m,k}}{n_k}},
\qquad
r_{v,k}=\sqrt{\frac{1-\alpha_{v,k}}{\alpha_{v,k}}
 \frac{V_{v,k}}{s_k}}.
\tag{15}
\]

于是分别以失败概率至多 \(\alpha_{m,k}\)、\(\alpha_{v,k}\)，

\[
\Delta m_k\ge \ell_{m,k}:=\widehat d_{m,k}-r_{m,k},
\qquad
\Delta v_k\le u_{v,k}:=\widehat d_{v,k}+r_{v,k}.
\tag{16}
\]

均值用上偏差的尾界，方差用下偏差的尾界；后者是对 \(-\widehat d_{v,k}\) 应用 Cantelli。若某个方差上界为零，相应平均等于真实期望几乎处处，直接使用零半径，不把 \(0/0\) 代进式(14)。

也可用 Chebyshev 的双侧界，预先选择

\[
r^{\rm Ch}_{m,k}=\sqrt{\frac{V_{m,k}}{n_k\alpha_{m,k}}},
\qquad
r^{\rm Ch}_{v,k}=\sqrt{\frac{V_{v,k}}{s_k\alpha_{v,k}}},
\tag{17}
\]

则对应的绝对误差在这些半径内的失败概率不超过各自 alpha。本稿不允许事后从验证数据选择更有利的尾界或半径，而不维持其联合失败预算。

## 7. 固定有限候选池的联合控制

取总失败预算 \(\alpha\in(0,1)\)，在验证前固定满足

\[
\sum_{k=1}^{K}(\alpha_{m,k}+\alpha_{v,k})\le\alpha
\tag{18}
\]

的分配。由联合界，以至少 \(1-\alpha\) 的概率，式(16)对全部候选同时成立。候选之间可以共享样本、具有相关统计量；联合界不需要它们彼此独立。

在这个统一事件上，可查看全部候选的下界后挑选其中一个或不采用任何候选。保证适用于已列入的整个有限池，所以这种池内选择不增加失败概率。若用同一批验证结果重新生成任意新候选，它不在这个统一事件覆盖的候选集合中；须采用后文的新批次方案或另证更强的统一过程界。

等分预算时可取 \(\alpha_{m,k}=\alpha_{v,k}=\alpha/(2K)\)。式(15)中的系数变为 \(2K/\alpha-1\)。所有概率也可条件于提案信息 \(\mathcal D\) 成立；只要每种历史下预算都满足式(18)，再平均后仍得到同一联合失败概率控制。

## 8. 方差增减时的精确风险差上包络

令 \(V=R^2/4\)，则编辑前后均有 \(v,v'\in[0,V]\)，所以 \(\Delta v\in[-V,V]\)。给定可行的 d，考虑

\[
H_V(d)=\max_{0\le w\le V,\ 0\le w+d\le V}
 \left(\sqrt{1+w+d}-\sqrt{1+w}\right).
\tag{19}
\]

若 \(d\ge0\)，括号内表达式随 w 减小而增大，最大值在 w=0；若 \(d<0\)，它随 w 增大而增大，最大值在 w=V。因此

\[
\boxed{
H_V(d)=
\begin{cases}
\sqrt{1+d}-1,&0\le d\le V,\\
\sqrt{1+V+d}-\sqrt{1+V},&-V\le d<0.
\end{cases}}
\tag{20}
\]

这是仅给定共同方差范围和 d 时的精确最大值；它在 \([-V,V]\) 上连续且递增。正负分支均可写成有理化的根号差，避免数值消去。

对式(16)的原始上界 \(u_{v,k}\)，先做一致性检查：若 \(u_{v,k}<-V\)，它与真实可行范围的交集为空，须返回**不一致／不接受**，不能夹成一个貌似有效的确定值。否则取

\[
u_k=\min(V,u_{v,k}),\qquad -V\le u_k\le V.
\tag{21}
\]

在联合置信事件上，\(\Delta v_k\le u_k\)，故

\[
\sqrt{1+v_k'}-\sqrt{1+v}
\le H_V(\Delta v_k)\le H_V(u_k).
\tag{22}
\]

均值下界也可与 \(\Delta m\in[-R,R]\) 相交：若原始 \(\ell_{m,k}>R\) 则不接受；否则可将它提高到 \(\max(-R,\ell_{m,k})\)。下文的 \(\ell_{m,k}\) 允许指该合法收紧后的值。置信事件可能以约定小概率失败；范围检查用于保留这种可能性，而非把矛盾输出掩盖为成功。

较粗但合法的上界是

\[
H_V(u)\le
\begin{cases}
u/2,&u\ge0,\\
u/(2\sqrt{1+V}),&u<0.
\end{cases}
\tag{23}
\]

负数分支必须保持不等式方向；\(u/2\) 不能统一充当方差下降时的上界。式(20)则能够安全地利用被验证的方差下降，对风险惩罚的减少给出收益。

## 9. 从有限矩变化到 NDU 增益

定义

\[
G_k=\ell_{m,k}-\lambda H_V(u_k).
\tag{24}
\]

在同一个联合事件上，\(\Delta F_k\ge G_k\)。由于
\(\kappa-\varepsilon\le\mathcal H'\le\kappa+\varepsilon\)，对所有符号均合法的 U 下界为

\[
\Delta U_k\ge
\begin{cases}
G_k/(\kappa+\varepsilon),&G_k\ge0,\\
G_k/(\kappa-\varepsilon),&G_k<0.
\end{cases}
\tag{25}
\]

证明可对真实 \(\Delta F_k\) 分正负使用平均导数；若 \(G_k<0\) 而真实变化为正，第二行仍自然成立。不能在负下界时继续一律除以 \(\kappa+\varepsilon\)。

只采用满足所有范围、模型和存储身份条件且 \(G_k>0\) 的候选，则以至少 \(1-\alpha\) 的联合概率，对所有这种采用决定均有

\[
\boxed{\Delta U_k\ge G_k/(\kappa+\varepsilon)>0.}
\tag{26}
\]

这是概率意义下对真实期望效用的有限增益控制，不是验证样本上的经验收益提高，更不是取消失败概率的确定性保证。采用一个候选后，不能将同批其他候选的原基点下界直接当成新基点上的下一步下界。

## 10. 精确似然、数值误差与模拟法则

式(3)要求同一连续路径 law 的真实 Radon–Nikodym 似然。固定可预测特征时，\(Z_\delta\) 包含随机积分，Q 包含路径积分；由有限时间格上的近似量组成的指数，并不会自动等于该连续 law 的精确似然。更改扩散、reset、payoff、输入概率或参数化也会改变这个合同。

若路径样本本身满足真实 law，且能对每个观测的 \(H_m,H_v\) 给出有效数值包含，则可以先将它们平均成包含精确样本均值的区间。记这些区间端点为 \(\widehat d_{m,k}^{-},\widehat d_{m,k}^{+}\) 和 \(\widehat d_{v,k}^{-},\widehat d_{v,k}^{+}\)，使用向上取整后的置信半径 \(\overline r\)，改用

\[
\ell_{m,k}=\widehat d_{m,k}^{-}-\overline r_{m,k},
\qquad
u_{v,k}=\widehat d_{v,k}^{+}+\overline r_{v,k}.
\tag{27}
\]

候选、\(\overline G\)、C、范围常数和 NDU profile 也须按绑定的真实值或有效包含向外计算。对负的风险差上界，乘以区间风险系数时必须保留正确端点方向。若仅有“全部数值包含以概率至少 \(1-\alpha_{\rm num}\) 同时有效”，须把 \(\alpha_{\rm num}\) 另行计入总失败预算；若总预算仍记为 alpha，应将式(18)收紧为各统计尾概率之和加 \(\alpha_{\rm num}\) 不超过 alpha。

逐路径能量上界和 payoff 范围不能用验证批次中观测到的最大值、最小值代替。实际权重必须在验证前就按 Q32 或其他存储规则冻结；验证之后再舍入或重新求盒解，会改变被验证的候选。

L 通常无界，因此有固定指数输入域的数值原语未必覆盖所有可能的观测。若不能计算有效包含，应保留该失败并返回未决／不接受；不能丢弃大权重路径后仍沿用原 iid law。截断重要性权重、自归一化权重或选择性重采样，都会改变估计量或抽样法则，需要新的偏差与矩分析。

如果真实执行采样的是离散模拟 law \(\widetilde P\)，仅控制某个指数的浮点误差还不够。一个可另行证明的充分接口是：对实际采样估计量 \(\widetilde H_m,\widetilde H_v\)，同时给出

\[
|E_{\widetilde P}\widetilde H_m-\Delta m|\le\beta_m,
\qquad \operatorname{Var}_{\widetilde P}(\widetilde H_m)\le\widetilde V_m,
\]

\[
|E_{\widetilde P\otimes\widetilde P}\widetilde H_v-\Delta v|\le\beta_v,
\qquad \operatorname{Var}(\widetilde H_v)\le\widetilde V_v.
\tag{28}
\]

然后以这些实际采样方差上界构造半径，并作

\[
\ell_m=\widehat{\widetilde d}_m-r_m-\beta_m,
\qquad
u_v=\widehat{\widetilde d}_v+r_v+\beta_v,
\tag{29}
\]

再叠加数值包含。不能只添加一个模拟均值偏差，却无依据地继续使用另一 law 下的方差上界。单路径 spike payoff 不光滑，也不能仅从一般路径误差大小推定其 payoff 偏差。

本文没有构造式(27)的路径似然包含器，也没有给出式(28)的联合模拟误差常数。现有单 cell 解析结果、固定离散图数值通过或浮点 quad 误差估计，都不自动提供这些缺失接口。

## 11. 每步使用新验证批次的序贯推论

令 \(\mathcal F_{t-1}\) 表示此前全部历史。第 t 步的基点 \(\theta_t\)、有限候选池、实际存储增量与样本设计可以依赖该历史，但必须在该步验证数据产生前冻结。新完整路径批次条件于 \(\mathcal F_{t-1}\) iid 于当前 \(P_{\theta_t}\)，由独立的新验证随机性生成，并满足前述配对与数值合同。

预先分配 \(\alpha_t>0\)，使

\[
\sum_{t=1}^{\infty}\alpha_t\le\alpha.
\tag{30}
\]

每步将其候选尾界及任何概率数值误差预算合计控制在 \(\alpha_t\) 内。于是该步统一事件 \(E_t\) 满足

\[
\Pr(E_t^c\mid\mathcal F_{t-1})\le\alpha_t,
\qquad
\Pr\!\left(\bigcap_{t\ge1}E_t\right)\ge1-\alpha.
\tag{31}
\]

第二式由全期望和可数联合界得到，不要求不同步骤的基点、候选或统计量独立。若该步只采用一个通过所有条件且 \(G_{t,k}>0\) 的候选，令 \(g_t=G_{t,k}/(\kappa+\varepsilon)\)；未采用则保持基点并令 \(g_t=0\)。在同一个统一事件上，对所有有限 N，

\[
U(\theta_{t+1})\ge U(\theta_t)+g_t,
\qquad
U(\theta_{N+1})-U(\theta_1)\ge\sum_{t=1}^{N}g_t\ge0.
\tag{32}
\]

因此实际采用步具有同时成立的正增益下界，并可望远镜相加。可以基于历史决定停止；每步仍需自己的新批次和预算。固定有界 payoff 使效用也有统一有限范围，因此这些被证明的正增益不能无限累积到无穷。

必须在整个序列保持同一个 canonical payoff、\(\lambda,\kappa,\varepsilon\)、噪声、输入分布与冻结特征模型。改变 stem 架构、目标、输入概率或其他模型定义，需要另立共同模型与验证合同，不能直接继承式(32)。此推论既不保证每步存在可接受候选，也不证明参数收敛、全局最优、表征质量或已实现的自我改进系统。

## 12. 指数能量成本与可复用的计算

若希望式(15)中的统计半径分别不超过给定 \(\epsilon_m,\epsilon_v>0\)，相应的充分样本量条件为

\[
n_k\ge\frac{1-\alpha_{m,k}}{\alpha_{m,k}}
 \frac{R^2(C_k-1)}{4\epsilon_m^2},
\qquad
s_k\ge\frac{1-\alpha_{v,k}}{\alpha_{v,k}}
 \frac{R^4(C_k^2-1)}{16\epsilon_v^2},
\tag{33}
\]

并取满足这些式子的正整数。它们只控制统计精度，不保证真实候选具有正增益或最终通过门。

当 \(C_k=e^{e_k}\) 时，均值所需样本量上界含 \(e^{e_k}-1\)，完整双副本方差含 \(e^{2e_k}-1\)。大能量编辑可能使这种验证非常昂贵。有限候选的联合预算还引入与候选池规模有关的代价。能量 e 是换测度控制量，不是硬件能耗，不能从“不做 BP”直接推出总计算节省。

若均值与方差使用分开的观测，成本是 \(n_k+2s_k\) 条完整路径。也可预先取一个偶数 N 的 iid 验证批次，令

\[
n_k=N,\qquad s_k=N/2,
\tag{34}
\]

用全部路径估计均值、按固定不重叠配对估计方差。这样每个批次只需 N 条不同的完整路径；两个统计量虽相关，前述联合尾界仍成立。不同候选也可以共享同一批次，前提是整个候选池和采样设计提前冻结。

对于冻结线性参数场，每条路径的向量 score 与随机矩阵

\[
Z=\int_0^T\Xi(t,X)^T dW_t^\theta,
\qquad \Gamma=\int_0^T\Xi(t,X)^T\Xi(t,X)\,dt
\]

\[
L_{\delta_k}=\exp\!\left(\delta_k^TZ-\tfrac12\delta_k^T\Gamma\delta_k\right)
\tag{35}
\]

可以在数学上被多个候选复用。实际生成完整基点轨迹、处理输入和 reset、提取 payoff、计算随机积分及其有效数值包含、求似然指数、双副本统计与置信修正，全部是真实工作。保存完整矩阵还可能有较大的存储与乘法成本；本文未宣称这些费用可以忽略。

这种表示不必直接生成每个候选 law 的新轨迹，但仍包含基点完整网络的路径生成，不能写成“全部前向为零”。本稿自身没有执行这些工作；本稿所报告的执行次数为零，仅描述未来若实现该方法需要计量的成本。

## 13. 交付范围

本文证明了随机 Q 下的有限似然矩界、中心化矩变化估计、有限候选联合尾界、方差增减的正确风险包络、真实 NDU 的概率增益下界，以及使用新验证批次的序贯推论。它们不依赖 cell 边际独立或条件 Gaussian 假设，也不依赖 BP。

要形成实际验证器，仍需一个满足共同 law 的完整路径采样方案、有效路径似然与数值误差控制、同一个原任务 payoff 的身份，以及被验证候选的实际存储绑定。统计保证必须始终附带失败概率和样本设计。当前文档没有构造联合解析 oracle，没有运行新采样器、确认真实 checkpoint 增益或比较训练成本，也不把该序贯推论表述为已经实现的递归自我改进。
