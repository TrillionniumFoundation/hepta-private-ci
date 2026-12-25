# 未揭示目标的有限条件律：推导与独立接口计划

状态：仅推导与实施计划，尚未写新的科学执行器、导入新模型或运行资格；旧 PublicGoal 冻结源保持原字。计划基于真实 21 节点资格的源冻结 `65f366d8fdfb29cb6cbd56bc40bbb1cf555be9a5`，不更改现有 32 / 12 模型研究，也不读取 517 行 confirmation。

## 1. 必须改变的是条件化次序

设原始可见输入为 x，尚未揭示的完整目标 Y=(L,I)，其中 L 是 digit，I 是完整图像。每个 x 在任何 forward 前有固定的联合概率律

\[
 \beta_x=\sum_{r=1}^{K_x} b_r(x)\,\delta_{(\ell_r,I_r(x))},\qquad b_r>0,\quad\sum_r b_r=1.
\]

β 是该例推理时可以访问的概率分布，不能由该例真正实现的隐藏 Y 构造。不同标签可以对应多个图像，同一标签也可以有多个图像；禁止把 label 和 image 两个边缘分布相乘替代此联合律。本计划第一步只使用预先声明的有限 β，验证正确接线，不把它称为从真实数据学到的 posterior。

训练数据、固定模型参数及外部律模型身份记入初始信息。生成噪声 ξ 与 Y 在给定 x 和这些固定量后条件独立；所有后续自生成历史 H_t 都是 x、固定参数、ξ 的可测函数。因此

\[
 \mathcal L(Y\mid x,H_t)=\beta_x.
\]

证明：对任意 Y 的事件 A 及历史可测函数 f，条件独立给出 E[1_A(Y)f(H_t)|x]=β_x(A)E[f(H_t)|x]，从而条件分布不变。此结论不允许新的外部观测；有查询结果、传感器或用户反馈时，需要另行规定观测似然与 posterior 更新。固定 θ 条件是必要的，不能把训练时见过目标的随机权重依赖从条件信息中删除。

owner 可见完整物理状态、原输入及 β；受限 actor 继续只读现有 15 维特征：当前 8 边界、5 维 encoded input、时钟/预算。它暂不增加 β 特征。这限制政策表示能力，但不泄漏目标；β 只进入可测的价值/训练目标。不能把 encoded input 当作原始 x 对 Y 的统计充分量。

生成历史仍能改变物理状态和后续质量，因此状态适应性控制可能有价值；上述命题只说明它不自动增加关于 Y 的信息。

## 2. Emit 的联合终端矩

给定节点 s，token 分布 p_k(s)，生成图像 J_s，gross reward 为

\[
 r(s,k,Y)=\tfrac12\mathbf1\{k=L\}+\tfrac12[1-\operatorname{MSE}_{64}(J_s,I)].
\]

token 的随机数也与 Y 条件独立。固定 η=4，令

\[
 a_r=\tfrac12[1-\operatorname{MSE}_{64}(J_s,I_r)],\quad
 c=1-e^{-\eta/2},\quad C_r=1-cp_{\ell_r}.
\]

终端必须先计算

\[
 Z_s=\sum_r b_r e^{-\eta a_r} C_r
     =E_{Y\sim\beta_x,\,K\sim p(s)}[e^{-\eta r(s,K,Y)}],
 \qquad T_s=-\eta^{-1}\log Z_s.
\]

之后才依原 profile 计算 Q_Emit=T_s−3 price；两种 refine 的后继值已经对同一个未揭示 Y 的条件律完成正确条件化，再送入既有两点物理创新 driver，扣 17 price。根最后扣 encoder 1 price，再作跨 context 的 CE4。静态绕过依旧扣 heads 2 / refine 16 / encoder 1，不调用 actor。

Y 在整条实际轨迹中只实现一次。因为 Y 对所有自生成创新独立，β 沿轨迹不变；各 Emit 的条件矩是对同一个条件分布积分，不是每一阶段重新采样一个新目标。物理 flat CE 诊断的原子质量必须为 `context prior × reach × Emit probability × b_r × token probability`，每个完整原子仅含一次 b_r。总 work 与 actor/physics law 不因 β 改变。

### 命题 1：单目标退化与终端可测性

若 K=1、b_1=1，且唯一 (ℓ,I) 等于旧 PublicGoal，终端 T、所有递归值及生成器参数梯度还原旧实现。对原输入的导数，只有在两边都采用“固定目标/固定律”的相同求导合同下才应还原。若新 β 或目标图像支持随 x 变化，其总输入导数本来就不同，不能强求与旧固定 PublicGoal 输入梯度相等。

由于 β、s、decoder 概率及 J_s 均对当前可见信息可测，T_s 是合法 continuation / stopping value。训练时可以使用隐藏目标的离线样本拟合 β 或 critic，但部署时不能把该例真实标签直接放进 T_s。

### 命题 2：先固定 Y 递归、最后在根混合通常是错目标

最小反例不需要复杂政策。设 β 对 terminal value 0 和 1 等权，隐式算子取 B(v,v)=v/a，a>1；没有中间可识别目标的观测。合法值为

\[
 V_{\rm visible}=\frac1a\operatorname{CE}_{\eta}(0,1),
\]

先假装已知 Y 再递归的混合为

\[
 V_{\rm anticipate}=\operatorname{CE}_{\eta}(0,1/a)
 =\frac1a\operatorname{CE}_{\eta/a}(0,1)
 > V_{\rm visible}.
\]

严格不等号来自非退化随机变量的 entropic CE 随风险参数严格下降，亦可直接由 log moment 的严格凸性证明。即使两支政策完全相同，错误的条件化次序也会改变评价，不能把问题归咎于“使用了逐样本 oracle 动作”才发生。

对本次冻结的真实 driver，也能给出同类可核验反例。令两创新子值相等，风险项 z=0，R(v) 是 `(1+rho)R+kappa R³=v` 的逆函数；固定任一合法偏好特征，rho∈[0.05,0.125]、kappa∈[0.02,0.0625]。对非负 v，取 t=e^(−4v)、h(t)=e^(−4R(v))。令 D=1+rho+3kappa R²，计算得 h'' 的符号等于 `4D(1−D)+6kappa R`。而

\[
 4D(D-1)-6\kappa R
 \ge 4(1+\rho)\rho+12(1+\rho)\kappa R^2-6\kappa R
 \ge 4(1+\rho)\rho-\frac{3\kappa}{4(1+\rho)}>0.
\]

故 h 严格凹，Jensen 给出 `R(CE4(V)) < CE4(R(V))`，只要 V 非退化且非负。计划固定偏好特征为零、V=(0.2,0.8)、β=(1/2,1/2) 验证这条反例，不依实际训练或 heldout 选例。

## 3. 完整 terminal VJP

定义目标倾斜后验

\[
 \lambda_r=\frac{b_r e^{-\eta a_r}C_r}{Z_s}.
\]

设完整递归反向传到终端损失 `−T_s` 的正信用为 w；w 已包含根 context、动作后验及隐式 driver 导数，不再重复乘 reach / policy score。已有五条物理/actor反向支路保持不变；只替换 terminal VJP。

令 token logits 为 z_j，p=softmax(z)，则

\[
 \bar z_j=-\frac{wc}{\eta}\sum_r\lambda_r
       \frac{p_{\ell_r}}{C_r}(\mathbf1\{j=\ell_r\}-p_j).
\]

对于连续图像 J_s 的每个坐标，

\[
 \bar J_{s,v}=\frac{w}{64}\sum_r\lambda_r(J_{s,v}-I_{r,v}),
 \qquad
 \bar I_{r,v}=-\frac{w\lambda_r}{64}(J_{s,v}-I_{r,v}).
\]

前式在 32 个缺失像素上继续乘稳定 sigmoid 导数，进入 42 维 head；在 32 个可见复制像素上直接回传原始 x。后式是对律支持图像的导数，不是给隐藏真实目标建可训练参数。若目标图像支持在可见坐标也硬复制 x，两个直接通道精确抵消，且这些坐标误差本来就是零。

若 b=softmax(u) 为外部有限律的 logits，

\[
 \bar u_r=\frac{w}{\eta}(\lambda_r-b_r).
\]

这些式子是对 log-sum-exp 的一次 VJP。λ 已经给出对各目标分量的正确信用，不能再额外对 λ 求一次乘积导数，否则重复计分；也不能用先验 b 代替 λ。所有生成器参数通过完整 terminal 输出梯度继续回到真实状态、shared body、驱动、encoder 与初态。所有旧 actor score 和固定偏好 state VJP 仍然必须保留。

### 输入导数必须声明两种合同

1. **固定律快照的偏导。** 求 ∂L/∂x 时固定 b、support image、label，返回生成器/copy路径的输入 cotangent；这是条件于该律的敏感度。对参数 θ 的训练默认使用此合同，因为外部 β 从原输入产生，且不依 θ。
2. **经过冻结外部律映射的总导数。** 若明确给定可微外部 `u=u_phi(x)`、`I_r=I_{r,phi}(x)`，且 φ 固定，另加 `J_u(x)^T \bar u + Σ_r J_Ir(x)^T \bar I_r`。律模型的权重不属于生成器可训练参数，但其输入导数不应漏掉。离散 label 无连续导数。没有给定律映射/导数时，API 必须拒绝声称总输入梯度。

禁止把同一个可训练 encoder θ 同时作为 β 的自由参数来源，然后让生成器通过改变自己的“信念”降低评价损失。若以后联合拟合生成器与目标模型，必须另有独立适当评分及数据隔离协议，不能把该操作默认为当前目标的合法梯度。

## 4. joint image / digit 相关性不能省略

固定可见像素为 0，生成的 32 个缺失像素为 1/4；两个目标图像的缺失部分分别全 0 与全 1，故对应 a 为 31/64 和 23/64。令 token 概率 p0=3/5、p1=1/5，其余八类各 1/40。构造两个各半权重的 joint laws：

- βA：配对 (label0,image0)、(label1,image1)。
- βB：配对 (label0,image1)、(label1,image0)。

它们的 label/image 边缘完全相同。记 C_l=1−(1−e^(−2))p_l，则

\[
 Z_A-Z_B=\tfrac12(e^{-31/16}-e^{-23/16})(C_0-C_1)>0.
\]

因此 T_A<T_B；只看两个边缘的任何算法都会错误地判成相等。独立乘积律的矩为 (Z_A+Z_B)/2，也不等于任一原联合律。计划同时核验此解析差、联合 support 同时置换不变性及完整 terminal gradients。

## 5. 目标律误差能传递到哪里

固定生成器、政策、物理创新及外部偏好，设所有可达 x 的真实联合律与近似联合律满足 TV(β_x,βhat_x)≤δ。比较的是整个 `(label,image)` 分布；如果改变 support image，却只计算数组概率差，不能称其为这个 TV。

gross reward 落在 [0,1]。对同一节点，把独立 token kernel 接在两条目标律后，联合 TV 不增加；由既有 `risk_kernel.sharp_tv_radius` 的范围界，

\[
 |T_s-\widehat T_s|\le r_\eta(\delta)
 =\eta^{-1}\log[1+\delta(e^\eta-1)].
\]

这是条件假设，不是算法已估计出的 δ。真实物理 state 与偏好系数不随 β 的评分改变。原两点 driver 的子值导数和为 1/D≤1/1.05，因此在子值上为 sup 范数收缩；动作 CE 与根 context CE 都是单调且 1-Lipschitz。逐层归纳得固定政策的 root utility 误差不超过同一个 r_eta(δ)，不是简单按 21 个节点累加。允许当场 Emit，通常不能把整个 root 误差都乘两次 1/1.05。

如果一个固定候选类中的近似律优化器达到 ε-optimal，且上述同一误差界对全候选类成立，则在真实律下其类内 regret≤2r_eta(δ)+ε。此结论不产生全参数全局优化保证，也不替代 validation/confirmation。成本已经逐边加入，不能再次扣一个平均 controller fee 来宣称改进。若比较的执行政策会随估计 β 在线改变，则应固定最终部署政策后评估，或单独证明其变化界，不能直接套用“同一物理 law”证明。

更弱而实用的条件是仅控制终端矩：若所有固定候选/可达节点的 |Z−Zhat|≤εZ，且两者至少 e^(−η)，则终端及 root 误差≤log(1+εZ e^η)/η。该条件也需要独立证据，不能从训练集平均误差推出逐 x、逐节点的统一误差。后续若只拥有连续高维 x 的少量单次目标观测，有限样本本身不给出分布无关的逐 x 条件律保证。

## 6. 独立代码接口与复用边界

建议新目录 `hepta_conditional_target_law_20261225`，不改旧已冻结文件。接口如下：

```python
JointTargetLaw(log_weights, labels, images, observed_digest, law_source_id)
FrozenLawMap.bind(observed) -> JointTargetLaw
FrozenLawMap.pullback(law_logit_bar, support_image_bar) -> observed_bar
forward(parameters, observed, mean, law) -> ConditionalTree
evaluate(tree) -> ConditionalObjective
gradients(tree, objective) -> parameter_bars, conditional_input_bar, law_bars
```

`JointTargetLaw` 只存整条联合有限律，不接受 realized target。正权重支持可 ragged；首资格可先用同 K 的批量实现。零权重原子在绑定前剔除，singleton 直接 K=1。数组拷贝后只读，检查 shape、finite、概率归一、digit 范围、图像 [0,1]、原输入身份及 law source digest。异常必须在 `initial_state / rollout / actor / decoder` 前拒绝。Objective 仍绑定生成它的 tree 对象，不仅检查同名 profile。

新 physical assembly 只替换 PublicGoal 容器为 law 容器，保持旧 all8 QVI、Node、16 tick rollout、21 节点拓扑、actor、固定创新、费用、readout 原公式。选择写薄的 target-free forward 组装而不塞一个假真实标签给旧 evaluate；singleton 测试要求所有物理 state / actor / output 与旧合法 PublicGoal 同字。

`conditional_terminal.py` 独立实现稳定 joint log moment、λ 和上述 VJP；`conditional_objective.py` 复用冻结 `innovation_driver`、有限 entropic kernel 与旧费用次序；`conditional_adjoint.py` 接回完全相同的 20 条 full-state reverse + 唯一 initial pullback。单独报告递归 utility、真实物理 flat CE、β 下 token 正确概率与图像 MSE、abstract work；这些是声明 β 下的期望，不能称为真实未知目标的实测准确率。

外部 law logits / support 的 cotangent 可以用于数学资格与已声明的输入链，但默认不能加入 optimizer 参数字典。生成器仍是原 885 参数集合；未来优化协议应继续处理 8 个初态 bias gauge，不在本资格偷换盒约束。

## 7. 资格设计草案：冻结后才运行

第一阶段只做有限、已声明 posterior，零 benchmark。沿原 teacher、模型/输入种子与两步长原则，新增固定三原子 posterior：label / 缺失图像模板独立于原 fixture 的 realized goal；权重来自预先写死的可见 x 的 affine-softmax，完整图像的可见部分复制 x。它是已知生成合同，不是学习结果。

必须包含以下可审查项目，具体计数与阈值在代码独审后写入冻结协议：

- K=1 对旧 public-goal 的 loss、全部参数梯度、固定律输入偏导、七静态值还原；physical states / actor / outputs 原字一致。
- 相同 support 重复与联合原子置换不变；跨 image/token 相关性解析反例；同均值非交换反例采用第 2 节的固定 driver。
- 混合目标完整 terminal VJP：token、missing pixels、law logits、support image；完整 root 参数/输入方向核对至少覆盖 encoder、body、adapter、driver、actor 和两头。
- 固定律输入偏导和通过 law map 的总导数分别核对；故意漏 law-input 链、用 b 代 λ、先 per-Y 递归再根混合，必须在预设方向/例子暴露错误。
- 改变未传入生成器的假 realized Y 不得改变 β、任何 forward、actor 或目标值；改变预先公开 β 可改变评分但不得改变物理 rollout。未知目标不能出现在控制 features。
- 完整 21×K×10 原子平坦物理律与独立终端求和一致；β 只计一次；计费/七静态绕过保留；错树/错输入绑定/非归一/非法支持/缺失总导数接口等拒绝。
- 目标律 perturbation 的 TV 上界只在固定完整 joint support 上验证；对全 target law 变化、sup 误差假设与有界费用的范围明确限定。

未来真实 prior 可以在 model-fit 512 上建模，在与其独立的 critic-fit 512 上校准；这两个 split 在旧研究中的历史使用如实保留，不能称为从未使用。冻结 prior 与生成器/候选后才进行后续 validation，517 confirmation 保持未读。经验原子库对新连续图像的精确 joint TV 常会等于 1；近邻或 kernel posterior 并不自动给出有用 TV 保证。若只校准有限候选的 bounded moments，应明确这是较弱的价值预测合同，而非已经恢复真实联合条件分布。

## 8. 本片能够和不能够关闭的缺口

成功资格将关闭：未知但有已声明条件律的目标，在真实 QVI 中间创新递归下的非 anticipatory 条件化、完整共享梯度、相关目标 joint moment，以及律对输入依赖的合法接口。

仍然保留：从现实多模态数据学习并独立校准该条件律；新外部观测下的 posterior 更新；完整可见信息的充分统计/记忆；大模型训练净收益与规模；实际费用；连续时间 NDU 的另外假设。不能通过把 β 设置为真实 Y 的点质量来声称已解决未知目标。
