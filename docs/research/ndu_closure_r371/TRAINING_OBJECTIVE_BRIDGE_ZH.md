# NDU 输出组合：训练目标审计与质量约束桥接

状态：保存结果分析与条件数学推导；新增模型调用、标量根求解、反向传播、训练更新均为 0。R371 是工作批次标识，不是运行日期。

## 1. 结论与实现位置

encoder → 完整受控状态 → 条件联合输出过程 → 递归 NDU → 输出与计算资源选择，这条路线在数学上可定义。仓库分别拥有真实全参数更新、有限联合分布、递归导数界及 HIA 数值路径；它们尚未共同构成同一已训练模型、同一语义输入、同一条件联合分布和同一递归目标的端到端结果。

本稿使用固定主仓提交 fc44989916a2832869db235845924ad403825b2d 的训练材料，不代表对随后移动的 main 完成了全仓语义审计。原有 METHOD_AND_PROOFS_V1_ZH.md 已正确说明单层变换的 argmax 等价，本稿不把该已有结论记为新发现。

精确投影输入为 RESULT blob 04d40769c513e279ea3b4175e9b48ccda83dedda，391831 字节，SHA-256 d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080。投影将保存的 binary64 数值提升为有理数，检查方差恒等式；没有重新载入 Tensor、运行模型或复现旧训练。

## 2. 当前 128 原子分布的语义

训练源固定抽取 64 个图像任务和 64 个语音任务，每个原子概率为 1/128：

\[
Y_I=-\tfrac14-\mathrm{MSE}_I,\qquad
Y_S=-\tfrac14-\tfrac12\mathrm{MSE}_S.
\]

语音误差仅取有效 PCM 样本。尺度与任务概率在原实验执行前已固定。两部分不是同一语义输入下的成对输出。记子分布均值和方差为 \(\mu_I,\mu_S,v_I,v_S\)，则

\[
\mu=\tfrac12(\mu_I+\mu_S),\qquad
v=\tfrac12(v_I+v_S)+\tfrac14(\mu_I-\mu_S)^2.
\]

末项是任务间均值差贡献，不能解释为同一输入下输出之间的协方差。末轮保存结果的精确分解为：

| 训练组 | validation 任务间方差占比 | test 任务间方差占比 | test 语音 MSE / 静音基线 MSE |
| --- | ---: | ---: | ---: |
| original_mean | 0.7497893203 | 0.7261189548 | 4.6245357283 |
| original_ndu | 0.7498853746 | 0.7262362165 | 4.6245598081 |
| context_mean | 0.7758716722 | 0.7399568513 | 6.8851836976 |
| context_ndu | 0.7761544267 | 0.7401444736 | 6.8853766328 |

完整材料保留 16 组初末轮分布分解、8 组质量比较、所有有理数分子分母，以及精确提升值与原浮点汇总之差。表中十进制仅为显示值。

原结构两组 test 的共同 NDU 上升约 0.00030905 与 0.00030861，同时语音 MSE 分别增加约 0.000521869 与 0.000521873。context 两组从较差初始化改善了语音误差，但末轮仍高于静音基线。静音比值是现有尺度下的质量诊断；静音本身不满足有语义的输出任务，不能拿它替代所需输出以获得虚假的完成状态。

这些是固定保存结果的事实，不是风险偏好参数的因果结论。context 改变了参数量和输入通路，六次更新也不等于等计算成本。原材料已说明 validation/test 在此前开发中出现过，它们不是新的确认集。

## 3. 边缘分布不能决定输出组合

令 \(Y_1,Y_2\in\{-1,0\}\)，各自两点等概率。两种联合分布可以拥有完全相同的边缘分布：

* 同向耦合 \(Y_2=Y_1\)：任何总权重为 1 的组合均保留方差 1/4。
* 反向耦合 \(Y_2=-1-Y_1\)：等权组合恒为 -1/2，方差为 0。

均值相同时，严格正的风险惩罚使第二种耦合有唯一等权最小方差解，而第一种耦合所有权重等价。因此，分别评价图像和语音的任务混合，不能恢复真实组合所需的联合律。

应建立以同一语义条件 C、同一模型代际和明确联合随机因素为索引的分布
\(q_\theta(y_{\rm text},y_{\rm audio},y_{\rm image},y_{\rm video}\mid C,s,a)\)。
缺失模态须显式标记，不能把无关样本拼接成观察到的联合输出。共享隐变量是一种可实现的联合模型，但共享参数或随机种子本身不证明语义配对成立。

需要分清评价者固定的模态偏好权重、采样概率、实际输出与计算资源配置。让系统自由降低困难模态的评价权重会改变题目本身；必须输出的模态、最低质量和预算应进入可行集。

## 4. 单层隐式效用与实际更新

原训练取 \(\delta=1,\rho=.02,\lambda=.005,\beta\in\{0,.1\}\)，定义

\[
F=\mu-\delta\beta(\sqrt{1+v/\delta}-1),\qquad
h(U)=(1+\rho\delta)U+\lambda\delta\log\cosh U=F.
\]

由于 \(h'(U)\ge1+\delta(\rho-|\lambda|)>0\)，单层固定 profile 下有
\(\arg\max_\theta U=\arg\max_\theta F\)。
原 source 构造 \(g_F=h'(U)g_U\)，按 F 做 Armijo 判定。因此精确实数算术中，固定 beta 的这个具体算法轨迹也不因仅改变 h 中 rho/lambda 而改变；实际浮点差异仍需评价。该论断不能外推到每个中间节点都应用 h 的递归目标。

固定概率时，令 \(s=\sqrt{1+v/\delta}\)，有

\[
w_i=\partial F/\partial Y_i
=p_i\left(1-\beta(Y_i-\mu)/s\right),\qquad
\partial U/\partial Y_i=w_i/h'(U).
\]

投影中 relative_F_weight_deviation_upper 指

\[
|w_i/p_i-1|\le\beta\max_j|Y_j-\mu|,
\]

并未把 U 的 cotangent 错当作和为 1 的权重。末轮上界约 1.14%–1.39%，全部严格小于 1。这既不证明逐模态质量不会下降，也不确定已观察变化的原因。

实际分组方向为

\[
d_G=\frac{R_Gg_G}{\max(\|g_G\|,10^{-8})},\qquad R_G=\max(1,\|\theta_G\|).
\]

存在非零梯度时，其与梯度的内积为正。高于范数下限时，正的公共梯度缩放被归一化抵消。它是一条分组上升方向，没有 Merton 最优组合闭式解的含义。固定六个步长也不保证覆盖任意局部曲率所需的小步长；原 \(8\times10^{-12}\) 接受裕量不是已证明的向外舍入误差界。

## 5. 静态冻结联合律的凸子问题

若联合随机向量 Y 的分布在配置求解中冻结，均值为 \(\mu\)，协方差为 \(\Sigma\succeq0\)，配置向量 \(a\in A\)，A 为凸集，成本 c 为凸函数，则

\[
F(a)=a^\top\mu-c(a)-\delta\beta
\left(\sqrt{1+a^\top\Sigma a/\delta}-1\right)
\]

为凹函数。证明：平方根等于向量 \((1,\Sigma^{1/2}a/\sqrt\delta)\) 的二范数，是仿射映射的凸函数。递增 \(h^{-1}\) 保留最大点集合，未必保留同样的凹性。

两输出、等均值、无配置成本、\(a=(w,1-w)\)、\(w\in[0,1]\)、beta>0 时，令 \(d=v_1+v_2-2c_{12}>0\)，唯一最优权重为

\[
w^*=\operatorname{clip}_{[0,1]}\left(\frac{v_2-c_{12}}d\right),
\]

即
\(w^*=\min(1,\max(0,(v_2-c_{12})/d))\)。
若 \(d=\operatorname{Var}(Y_1-Y_2)=0\) 且均值相等，则两输出几乎处处相同，所有权重等价；beta=0 时也不能声称唯一风险最优解。

真实生成动作 a 通常同时改变条件分布、状态转移、语义覆盖和预算，训练参数又改变全部这些对象。静态凹性不能据此外推到整个生成器或参数空间。

## 6. 有限预算递归控制与 encoder

初始状态应包含
\(s_0=E_\theta(x)=(C,\text{decoder state},\text{retained memory},\text{belief},\text{budget},\text{required outputs},\text{clock})\)。
encoder 要保留受控预测所需的信息，或者对信息损失给出界。八维特征的数值一致性不等于任意模态压缩后的充分状态定理。冻结特征上的 head 导数界不能代替 encoder 及循环动力学的完整链式求导。

在有限状态和有限动作的 Markov 模型中，取有限层 H、固定下一状态映射、明确的每层成本与可行动作，并令 \(\delta_t>0,\beta_t\ge0,\gamma_t\ge0\)。还要求所有可行动作共用不变值盒，条件联合律和策略可逐状态拼接，且各层风险算子在该共同盒内单调。一个充分条件是 continuation 跨度 \(W_t\) 满足 \(\beta_tW_t\le1\)、\(h_t\) 严格递增。满足这些条件，以下递推才表示同一策略类的最优递归控制值（跨时间质量约束另按第 7 节处理）：

\[
V_H(s)=G_H(s),\qquad
V_t(s)=\max\left\{G_t(s),
\max_{a\in A_t(s)}h_t^{-1}\left(
\mathcal R_t^{q_\theta(\cdot\mid s,a)}
[r_t(s,a,Y)+\gamma_tV_{t+1}(s')]
\right)\right\}.
\]

这里 \(\mathcal R(Y)=E[Y]-\delta\beta(\sqrt{1+\operatorname{Var}(Y)/\delta}-1)\)，G 是独立 STOP 分支。未满足必须输出的内容时，STOP 应不可行，或按事先规定的未完成终端奖励处理，不能默认成功。预算状态排除超预算动作。

此处有限动作保证 max 可取到。推广到连续动作时应先使用 sup；声称存在最优动作还需紧致性、连续性及相应可测选择条件。单状态、beta=0、h=id、动作 \(a\in(0,1)\)、奖励 a、STOP=0 已说明：有限层和单调本身不能保证最大动作存在。

有限层本身不能替代单调性。反例：根节点两等概率后继，一支终值固定为 0，另一子状态可选终值 2 或 4；取 delta=1、beta=2、h=id。子状态局部选 4，但根值 \(4-2\sqrt5\) 小于选择 2 时的 \(3-2\sqrt2\)。因此缺少上述条件时，逐层 max 只是一个局部递推，不能直接等同于策略效用的 supremum。第 7 节直接比较策略 supremum 的命题不依赖这个 Bellman 等同性。

有限 H 可允许 gamma=1，终止依赖真实有限层数。已有八层生成及一层 setup 的顺序和成本应原样保留，不能为套用无穷期公式改变层数或重复折扣。

训练与推理应使用同一个递归任务定义。推理固定 theta 求策略；训练改变 theta 时，要计入条件联合律、encoder、动力学、继续价值及成本的全部依赖。冻结 critic 求局部方向可以是算法阶段，不能记为已获得整个递归目标的精确梯度。

## 7. 带质量下限的 retained-policy 改进命题

本节是条件数学结果，尚未在自然输入模型上执行。设 \(J_\theta(\pi)\) 为精确定义的递归效用，\(Q_{m,\theta}(\pi)\) 为越大越好的模态质量。未来实验前固定阈值 \(\tau_m\)，定义

\[
K_\theta=\{\pi:Q_{m,\theta}(\pi)\ge\tau_m\ \forall m,
\ \pi\text{满足预算、覆盖及其他规定}\}.
\]

取旧策略 \(\pi_0\in K_{\theta_0}\)。同一个策略须在整个参数区域有定义，且新参数下的预算、覆盖等非质量条件仍成立。对固定策略函数 \(f(\theta)=J_\theta(\pi_0)\) 或 \(Q_{m,\theta}(\pi_0)\)，要求：

* f 在同一凸信赖域邻域 C2，Hessian 算子范数界 \(L_f\ge0\) 对域内全部候选线段有效。
* 旧点梯度与保存近似的坐标误差界 \(e_{f,j}\ge0\) 满足 \(|g_{f,j}-\widehat g_{f,j}|\le e_{f,j}\)，并在本次子问题中固定。
* \(\Delta=\theta_1-\theta_0\) 是实际写入参数的差，不是舍入前名义步长。
* 概率支持、状态映射及全部误差界适用同一个 context、时间聚合合同和有效事件。连续 encoder 改变状态时，要获得完整链式导数，不能仅使用冻结 head 常数。

由 Taylor 积分余项，

\[
f(\theta_1)-f(\theta_0)\ge
B_f(\Delta):=\widehat g_f^\top\Delta-e_f^\top|\Delta|
-\tfrac12L_f\|\Delta\|_2^2. \tag{1}
\]

若保存的旧质量 \(\widehat Q_{m,0}\) 的绝对数值误差不超过 \(E_{m,0}\)，且

\[
\widehat Q_{m,0}-E_{m,0}+B_{Q_m}(\Delta)\ge\tau_m
\quad\forall m, \tag{2}
\]

则旧策略在新参数下仍满足真实质量下限，即 \(\pi_0\in K_{\theta_1}\)。若还要求新保存读数本身过阈值，左侧再减对应新读数误差 \(E_{m,1}\)。已有旧质量下界时，不重复扣同一个旧误差。该新误差仅适用于其实际覆盖的策略，不能由 pi0 自动转给新部署策略 pi1。

若阈值依赖 theta，应对 \(Q_m(\theta)-\tau_m(\theta)\) 计算完整导数及误差，而不能把动态阈值当作固定常数。

令 \(J_\theta^*=\sup_{\pi\in K_\theta}J_\theta(\pi)\)，旧策略差距满足
\(0\le J_{\theta_0}^*-J_{\theta_0}(\pi_0)\le\varepsilon_\pi\)。
新可行集中仍包含 pi0，因此

\[
J_{\theta_1}^*-J_{\theta_0}^*
\ge B_J(\Delta)-\varepsilon_\pi. \tag{3}
\]

此证明不对最优值的 max 求二阶导，也不要求最优策略相同。若实际新策略 \(\pi_1\in K_{\theta_1}\) 的最优性差距不超过 \(\xi_1\)，则

\[
J_{\theta_1}(\pi_1)-J_{\theta_0}^*
\ge B_J(\Delta)-\varepsilon_\pi-\xi_1. \tag{4}
\]

比较前后实际保存策略的机器读数，有

\[
\widehat J_{\theta_1}(\pi_1)-\widehat J_{\theta_0}(\pi_0)
\ge B_J(\Delta)-\xi_1-E_{J,1}-E_{J,0}. \tag{5}
\]

E 是对应实际策略值的数值评价误差，EJ1 必须覆盖 pi1；它不代替求解器差距 xi。式 (5) 比较实际旧策略，无需再次扣旧最优性差距。只检查旧策略质量后切换到无约束最优策略，不满足本命题。

对固定非负 L、e，每个 \(B_f\) 为凹函数。因此最大化 \(B_J\)，约束式 (2)、凸信赖域及其他凸步长条件，是实数 Delta 上的凸子问题。若每个候选自适应改变这些界，不能直接声称凸性。实际 binary64 写入集合及舍入映射也不凸；连续子问题只生成提议，写入后必须用真实 Delta 重验全部质量与改进界。

若旧策略未达到某阈值，就不存在上述可行 incumbent。应另定义可行性恢复阶段及失败状态；拒绝步、零步、调低阈值或删除失败模态不能记为闭合。现有静音比较也不能支持“全部已训练策略已满足所需质量下限”。

若 Q 是跨时间期望约束，无约束的单一标量 Bellman max 一般不足以保持它。实现需要显式质量预算/可行性状态、受约束策略求解，或验证候选完整策略。未经推导的固定乘子惩罚不会自动等价于原约束。

## 8. HIA 与实现衔接

HIA 可承担 encoder、循环状态、联合 head、数值基本算子及预算控制的机器码执行。接入应验证实际 ABI、参数布局、源版本、编译器、逐步舍入规则与失败证据保存。更换语言本身不会补出联合语义分布、质量指标或最优性差距。

七特征 leaf 门不能直接代表八特征组合；新增 HIA 数值菜单仍待正常构建与执行。源码审查发现的 CPU600 单文件上限问题通过分块留存修复，不能调高限制后把旧门记为通过。

端到端接入应固定同一模型和同一配对语义任务，建立含成本与 STOP 的联合条件律，验证策略可行性和完整梯度，再执行受约束更新及策略重求解。每轮保存实际参数差、完整联合概率、逐模态质量、预算、求解误差与失败前缀。已用开发集不再称为独立确认集。

## 9. 来源与重算材料

原方法和五件源码在固定提交下的目录：
research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/

* [原方法与证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/METHOD_AND_PROOFS_V1_ZH.md)
* [训练轮与真实结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/README.md)
* [递归导数界 V3.1](RECURSIVE_HEAD_DERIVATIVE_BOUNDS_ZH.md)，包括独立 STOP、有限层 gamma=1、隐式逆函数及机器误差传播。
* saved_training_projection_v2/ 保留执行过的 JS 源码、完整有理数结果、原始输出 blob 及输入/源码身份。第一次仅在内存中的投影在运行时重置时丢失；V2 是同一保存数据的第二次只读算术投影，不是第二次科学训练。
