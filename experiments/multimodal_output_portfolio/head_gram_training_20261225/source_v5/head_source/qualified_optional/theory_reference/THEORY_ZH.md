# 同一 full400 parent 上的可选查询：停止合同、真实费用与完整导数

## 1. 对象、已有来源与本片范围

本文只给有限控制合同及其推导，不执行新模型、资格、训练或数据读取。已有三节点观测图已经在 [42d4bcf2d86c7a6f4be0397cadf8d78051297750](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/42d4bcf2d86c7a6f4be0397cadf8d78051297750/experiments/multimodal_output_portfolio/observation_bayes_full400_20261225) 固定：一次 encoder/ResetDeposit，原 QVI parent16，依赖同一隐藏目标的二值观测，两个各16 tick 的完整400状态 child，以及完整 target×token 终端积分。本文复用该图的 Bayes、终端、隐式 NDU 和物理 VJP，不重做其37图资格，也不把已有导数说成新发现。

此前源码中的 parent16 后 Emit19 只是一项价格参照，旧资格没有运行这条停止分支。这里要新增的对象是**在同一个已完成 parent16 后，可以停止或付费查询**的有限策略类。新停止分支和新 gate 必须先有独立、固定的实现/资格；本文不宣称这项实现已完成。

记 η=4，单位价格 P=0.0005，原 cap40。固定可见输入 x、三个有序隐藏目标 ID 的条件律 β(x)，以及原共享生成参数 θ。β 由事先固定的可见输入映射给出；它是声明的有限模型，不是已经校准的真实后验。ScoreSupport 中的 label 和缺失像素模板仅进入离线评分，不能进入生成器或 gate。以下命题都是给定这些合同的有限实数结论。

## 2. 必须先冻结停止的时间与偏好合同

### 2.1 同一 parent 的两个合法纯策略

令 h 为完成 encoder、一次初始化和16个真实 parent tick 后的完整可见状态及历史。其前缀费用为17P。令 parent 的同一42维 head 输出为 o₀，终端目标律为同一个初始 β，未扣费终端 CE 为 T₀。

查询时，Kₑ(y|h) 是原冻结通道，pₑ=ΣᵧβᵧKₑ(y|h)，βᵉᵧ=βᵧKₑ(y|h)/pₑ。两支 child 都从同一 parent400 继续，后验同时进入 child 的 held input 和终端未知目标积分。其未扣费终端 CE 为 T₋、T₊。

保持原隐式算子 H_h 不变。对 vₑ=Tₑ−18P，u=H_h(v₋,v₊;p₊) 是

\[
(1+\rho_h)u+\kappa_h u^3
=(1-p)v_-+pv_+-A_h\tanh^2\!\left(\sqrt{p(1-p)}(v_+-v_-)\right).
\tag{1}
\]

系数来自原固定的 parent preference map；它们的状态导数仍要保留。沿用原 continuation box、正性和单调准入条件，不改变 h=1 的偏好步长。两个纯策略的完整 NDU 行值定义为

\[
V_{\mathrm{stop19}}=T_0-19P,
\qquad V_{\mathrm{query37}}=H_h(T_--18P,T_+-18P;p)-19P.
\tag{2}
\]

第一项的19是共同前缀17加 head2。第二项保留原 future18 在 H 内、current19 在 H 外的时点：共同前缀17、controller1、query1，之后 child16 加 head2。查询的实际单路径工作为37；两支枚举图的55单位是训练评价成本，不能冒充在线单路径费用。

### 2.2 为什么停止不经过一个“空的” cubic 节点

停止是吸收的终端决策，不调用 K、不形成后验、不继续 child、不调用 H。若人为给停止加 H(v,v;p)，右侧为 v，但左侧仍为 (1+ρ)u+κu³；只要系数非零且 v 非零，一般 u≠v。ρ>0、κ=0 时已是 u=v/(1+ρ)，正负 v 的变化方向还不同。因此附加一个无信息节点会改变偏好价值；它不是无害的图填充。

本合同明确将 preference transition 放在选择查询后的未来区间，并沿用原图在共同 parent 前缀之外的费用/时间定义。没有追溯地给已有 parent 的16个 tick 加额外 NDU 递推。若研究者要比较固定终止时刻、停止后的时间流逝效用或按 dt 缩放的连续 driver，那是另一种合同，必须同时重新定义两条纯策略，不能只给 baseline 加节点。

同理，H 不具一般平移不变性，不能把式(2)重写成 H(T₋,T₊;p)−37P。外部 CE 的费用可在确定费用时平移；这不授权移动非熵 NDU 中的费用。

## 3. 新 gate 的真实费用：停止20、查询37

在 parent 后调用一个可训练 gate 不是免费计算。令 g 为此次 gate 的实际抽象计费单位，且明确它取代原查询路径已有的 controller1；观测仍费1、child16、head2。则

\[
w_s=19+g,\quad w_q=36+g;
\qquad V_s^g=T_0-(19+g)P,
\quad V_q^g=H_h(T_--18P,T_+-18P;p)-(18+g)P.
\tag{3}
\]

g=1 时是动态 stop20/query37。若新 gate 之后仅 query 分支还实际调用原 controller1，则应另记 query 专有费用 d_q=1：stop20/query38，且查询值在式(3)外再减 d_q P；不能把它说成复用。只有两个分支都实际付共同的两单位 gate 费用时，g=2 才表示 stop21/query38。下文各公式和拟实现 profile 固定采用已明确复用的 g=1、d_q=0；其他实现必须按实际分支改费。本片不凭一个新函数名断言硬件成本相等。具体 gate、先验、通道和后验计算的调用数、时间和字节须另行保存。

|入口|prefix|gate/controller|query|child|head|单路径总额|
|---|---:|---:|---:|---:|---:|---:|
|独立 stop19 bypass|17|0|0|0|2|19|
|收费 gate 后停止，g=1|17|1|0|0|2|20|
|收费 gate 后查询，g=1|17|1|1|16|2|37|
|原固定 query37|17|1|1|16|2|37|

所有入口使用 cap40，不因选择停止重置预算。对 g=1，进入决策时剩余23，gate 后22；查询费1后21，child 后5，head 后3。停止则 gate 后22、head 后20。独立 bypass 后剩余21。

原通道的 query15 含 clock=1/2 和 **决策入口时** remaining/cap=23/40。为保持原 query law，必须在 gate 之前捕获该特征，让 K 继续使用同一份历史快照；不能把 gate 后22/40静默塞回原 K，继而宣称查询端点没有变化。线上账本仍必须读到当前真实余额，历史快照不是当前余额的别名。

最终候选集合至少包含独立 stop19、原固定 query37 和收费 gate 策略。对于同一 θ、β、输出以及 g=1，恒停止的收费 gate 的外部 CE 和停止 NDU 都恰比独立 bypass 少 P。故即使 sigmoid logit 可趋向−∞，也不能由它表示免费 stop19。有限 logit 更不能精确表示 q=0 或1；纯端点须作为明确的编译入口或候选，而非用概率截断冒充。

## 4. 一个明确的随机策略扩展与其局限

### 4.1 先有合法纯分支，再声明策略彩票

令 gate q(h)=sigmoid(z(h)) 是选择 query 的概率。gate 只能读 parent 的8个归一化边界、encoded5 和公开 clock/budget2；它不能读未来 O、βᴼ、ScoreSupport、realized Y 或离线 Q 标签。策略币 U 在给定合法历史时与 Y 和后续环境观测条件独立。选择 query 后才生成 O，并按完整 K 和 β 更新后验。

原 profile 只有固定 query 的偏好定义，未唯一规定控制器随机化如何进入 NDU。这里给出一个可审查的扩展：先按式(3)求两个完整分支值，再将同一 η 的现有 root CE 扩展到固定 context prior αᵢ 和策略币，不插入新的 cubic 时间节点：

\[
\mathcal U(\theta,\varphi)
=-\eta^{-1}\log Z_U,
\quad Z_U=\sum_i\alpha_i[(1-q_i)e^{-\eta V_{s,i}^g}+q_i e^{-\eta V_{q,i}^g}].
\tag{4}
\]

这是一个**声明的有限随机策略偏好合同**，不是由一般连续 NDU 自动推出的唯一选择。确定性 action 按同一个原 H 评价：q=1、g=1 还原原 query37；q=0、g=1 还原收费 stop20。免费 stop19 保持独立完整策略值。对于确定性自适应控制，也可以直接在合法动作中比较两个分支值，无需用随机化作为最优性的假设。

冻结两个分支值时，Z_U 对每个 qᵢ 为仿射函数，−log 单调递减，故在两个动作都满足路径预算、且没有额外动作熵奖励、混合下界、共享表示或跨 context 的约束时，最优动作可取 simplex 顶点，即选择更大的分支 NDU。此命题只针对这个未耦合的动作备份；第6节的全局外部 CE 门可以耦合 context/动作，使受约束的最优彩票不在每个局部顶点，不能套用该命题删去合法随机策略。允许按 context 自适应仍可能有益；物理观测和最终 token 的随机性也仍存在。受限共享 sigmoid 只是训练/实现的一种策略类，不能把其彩票说成 Merton 连续资产敞口，也不能声称 greedy 化必然改善一个已受限训练出的完整策略。

### 4.2 root 与 gate 的完整导数

定义正 NDU 梯度权重

\[
W_{is}=\alpha_i(1-q_i)e^{-\eta V_{s,i}^g}/Z_U,
\quad W_{iq}=\alpha_iq_i e^{-\eta V_{q,i}^g}/Z_U.
\]

它们在全部 context 和 action 上求和为1，且

\[
\bar V_{is}=W_{is},\quad \bar V_{iq}=W_{iq},
\qquad
\frac{\partial\mathcal U}{\partial z_i}
=\frac{q_iW_{is}-(1-q_i)W_{iq}}{\eta}.
\tag{5}
\]

证明：对式(4)直接求微分，d(−log Z)/η=−dZ/(ηZ)，再用 dq=q(1−q)dz。若优化 loss=−U，只整体取负一次。不能复用原 fixed-query 的 root 权重代替 Wᵢq，也不能把每个 context 独立归一后再平均。

对 query 分支，记 s=√(p(1−p))、Δ=v₊−v₋、t=tanh(sΔ)、D=1+ρ+3κu²，则

\[
H_{v_-}=\frac{1-p+2Ast(1-t^2)}D,
\quad H_{v_+}=\frac{p-2Ast(1-t^2)}D,
\]
\[
H_p=\frac{\Delta-A\Delta(1-2p)t(1-t^2)/s}D,
\quad H_\rho=-u/D,\quad H_\kappa=-u^3/D,\quad H_A=-t^2/D.
\tag{6}
\]

原 positive-floor K 给 p∈[1/16,15/16]，此式无零事件除法问题。将全部项乘 Wᵢq；stop 终端使用 Wᵢs。保留原 preference map 对 parent 的梯度，当前固定整数费用没有参数导数。

## 5. 后验与共享物理状态的余切不能断开

### 5.1 联合事件 / belief 路径

令 μᵧe=βᵧKₑ(y)，pₑ=Σᵧμᵧe，βᵉᵧ=μᵧe/pₑ。已得到完整 event cotangent p̄ₑ 和 posterior cotangent b̄ᵉᵧ 后，

\[
\bar\mu_{ye}=\bar p_e+
\frac{\bar b^e_y-\sum_j\beta^e_j\bar b^e_j}{p_e},
\quad \bar\beta_y=\sum_e K_e(y)\bar\mu_{ye},
\quad \bar K_+(y)=\beta_y(\bar\mu_{y+}-\bar\mu_{y-}).
\tag{7}
\]

b̄ᵉ 包含终端 target-law 积分和 posterior→child held-input 两项；不能只回传 terminal。查询的 Hₚ 可用 p̄₊=Wᵢq Hₚ、p̄₋=0 表示，因为 p₋=1−p₊，也可用等价 gauge。式(7)与此前 [bayes_weighted_interface](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7a6496026fdb5b650ba55086c20037faa4754260/experiments/multimodal_output_portfolio/bayes_weighted_interface_20261225) 的已发布联合 VJP 是同一链式法则；本片只接入新增 stop/gate。

stop 的 T₀ 必须使用 query 所用的**同一个精确归一化 β**。已有图保存原 F64 prior 和它经 Fraction 归一化后的 law，二者不能因“本来是 softmax”而当成逐字相同。新增 stop 接口应从 law.weights 取得相同 β，stop 和 query 的 β 余切相加后再过归一化及冻结 prior softmax 的输入 VJP。固定 prior 参数不意味着可见输入导数为零。

### 5.2 共同 parent 只反向一次

新 tape 需要保存同一 parent 的 stop head 返回；不能再初始化一次“停止模型”。完整反向顺序是：

1. 两个 query terminal / head / child16 各自反向，完整 boundary/active/age/escape cotangent 回同一 parent400；posterior-driver、held-input、body 和 head 的共享项累加。
2. stop terminal / parent head 的 cotangent 加到 parent；gate15 的前8坐标经2/SPAN加到 parent boundary，后5坐标加到 encoded；clock/budget 是此固定 profile 的离散常量。
3. K(state) 和 preference-state 余切也加到 parent；总和进行唯一一次 parent16 的 q.pullback。
4. 一次 initial_pullback 回 body[68:76]、adapter、encoded；与 parent/child held-input、gate、K 的 encoded 项相加，再过唯一 encoder。

先验的可见输入项与 visible-copy 的评分合同一并保留。原完成任务的 visible target 与 visible output 都复制同一 x；其 squared-error 项的输入效应按现有合同相消，不能把这项结论推广到任意 target-law map。这里没有把847存储坐标称作可辨识维度，也没有删掉八个初态 bias gauge。

## 6. 外部 CE 与绝对可行门：随机费用必须在矩内

令 M₀ᵢ=Eβ,token exp(−ηQ₀)，Mₑᵢ=Eβᵉ,token exp(−ηQₑ)，均未扣费用。外部 pooled 指数矩是

\[
Z_E=\sum_i\alpha_i[(1-q_i)e^{\eta P(19+g)}M_{0i}
+q_i e^{\eta P(36+g)}\sum_e p_{ie}M_{ie}],
\quad C_E=-\log Z_E/\eta.
\tag{8}
\]

查询与停止的费用不同，必须和对应 action law 配对；减去平均工作费用不是式(8)。若后续事件费用不同，应将各自 e^{ηcₑ} 放进对应事件项，不能沿用当前两支共同费用的提取。

对固定原 baseline θ₀，Z_b=Σᵢαᵢ e^{η19P}M₀ᵢ(θ₀)。外部绝对门

\[
C_E\ge C_b+\delta
\quad\Longleftrightarrow\quad
Z_E\le e^{-\eta\delta}Z_b
\tag{9}
\]

只约束同一完整策略的真实声明 law，NDU 在满足门和 pathwise cap 的候选中排序。若 δ=0，保留独立 stop19 使整个候选并集至少含 baseline；这不证明收费 gate 子类非空，也不证明 δ>0 可行。训练 θ 时 baseline θ₀ 仍须固定，不能降低 baseline 获得进步。仅训练 gate 而冻结生成器时，T、M 与 baseline 自然固定；后续联合生成训练是另一个需冻结的实验。

外部 VJP 使用完整 tilted mass

\[
\widetilde W_{is}=\alpha_i(1-q_i)e^{\eta P(19+g)}M_{0i}/Z_E,
\quad
\widetilde W_{iqe}=\alpha_iq_i e^{\eta P(36+g)}p_{ie}M_{ie}/Z_E.
\]

terminal CE 的正 cotangent 分别是 W̃ᵢs、W̃ᵢqe，gate bar 为

\[
\bar z_i=[q_i\widetilde W_{is}-(1-q_i)\sum_e\widetilde W_{iqe}]/\eta.
\tag{10}
\]

event bar 可直接写成

\[
\bar p_{ie}=-\frac{\alpha_iq_i e^{\eta P(36+g)}M_{ie}}{\eta Z_E}.
\tag{11}
\]

再与 posterior→terminal/child 的余切合用式(7)。外部反向**不调用 H 的 preference 导数**；仍需完整 gate、K、Bayes 和物理状态链。若接口返回 C_E−C_b 对输入 x 的导数，必须减去 baseline 的输入导数；baseline 只对独立候选参数块 θ 是常量，不对输入是常量。

### 6.1 一个必须保留的反例/消去合同

若 query 两支完全使用与 stop 相同的固定输出，且输出不依赖 O，则
ΣₑpₑMₑ=M₀。K 的 event 与 posterior 梯度在外部矩中相消。这是已发布图的 tower 检查，不是本片新发现。

在此情况下，相对于同一 context 的 stop19，动态 gate 的矩倍率为

\[
(1-q)e^{\eta gP}+q e^{\eta(17+g)P}.
\tag{12}
\]

g>0 时对全部 q∈[0,1] 严格大于1；故不利用信息且同输出的收费 gate 外部 CE 严格更差。g=0、q>0、P>0 时也更差。这个结论不能直接替换非熵 H 的 NDU 比较；式(1)的时间/偏好递推仍是另一目标。外部门用于阻止把偏好时间效应冒称任务质量净收益。

## 7. 实现与下一资格的明确边界

新增实现应复用原物理 tape，并新增 stop-terminal/head、gate tape、双目标 root weights 和完整 action/event atom 表。完整 counterfactual训练图共享 parent 前缀，只增加 stop head；在 g=1且确实替换原controller的抽象账本下，双事件 query 图55加stophead2为57/context。新 gate 的实际调用仍须在运行账本中单列，不能从抽象57推断算力等价。

在线 owner 必须先完成同一个 prefix，再调用合法 gate；stop 不访问 K 或未来 posterior，query 只执行实际抽中的 child。完整枚举用于训练/评价，不能称为 lazy 的实测节省。独立 stop19 bypass 不调用 gate。所有路径必须保持 owner、request、parent-state 及原 law 身份；仅输出一个 branch token 不能授权外部主机注入未来信息。

未来资格至少要覆盖：纯 query 端点还原原37合同；收费恒 stop 比 bypass 精确少 P；dummy H 不保持 stop 值；同一 β 归一化；完整 gate score 与 gate-input state 项；stop/query 合流后 parent和initial各反向一次；无信息消去和错误漏 event/belief 的负例；完整实际费用及 cap；target/support 扰动不能改变 forward/gate；非法请求在任何物理调用前拒绝。这里仅列接口所需命题，不预报新的数值案例数或通过状态。

目标 law 和 measurement law 的真实性仍待独立建模/校准；有独立误差上界时才可接已证明的联合轨迹 TV 外部门。当前声明的 β/K 以及有限差分不能构成人口收益保证。本文也没有证明自然四模态效果、全局神经最优、连续 FBSDE 收敛或 Merton 闭式解。
