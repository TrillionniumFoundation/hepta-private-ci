# 从终端费用到逐决策运行成本：有限 DAG 的目标与反向接口

状态：仅理论与接口设计；未修改冻结模型、价格、训练协议或后端，未执行模型、资格或新实验。本说明把已有有限 DAG 递归式接到有时间归属的资源成本，不提出新算法或神经网络全局最优性。

## 1. 固定图上的精确定义

在一个已生成、固定合法支持的有限 DAG 上，动作概率为 π_s(a)，条件核为 K_s(e|a)，物理联合质量 p_se=π_s(a)K_s(e|a)>0。令

\[
X_{se}=r_{se}+\beta_{se}V_{t(e)},\qquad
C_s=-\kappa_s^{-1}\log\sum_ep_{se}e^{-\kappa_sX_{se}},\qquad
V_s=c_s+\gamma_sC_s. \tag{1}
\]

κ_s=0 时 C_s=Σp_seX_se。终端边 t(e)=∅、β_se=0，r_se支付一次终端回报。这里 γ、β≥0；后续涉及除法的等价变换另要求正值。κ、γ、β是预先固定的偏好/时钟合同，不能通过改变计分规则来冒充模型改进。

加入真实运行成本时，建议明确采用

\[
c_s=c_s^0-d_s,\qquad r_{se}=u_{se}-k_{se}. \tag{2}
\]

d_s是在该决策前已经确定、所有可选动作共同承担的当前值单位成本；k_se是动作/结果相关、以 X 的单位计的成本。u在非终端通常为0，终端为不含费用的质量效用。成本若随随机输出、时间或设备噪声变化，必须与后继观察一起成为条件核的联合结果，不能默默替换成条件均值。

固定训练输入的目标仍可选 J=Σ_i q_iV_root(i)，本轮合同 q_i=1/8。它不是跨输入 pooled CE；后者应另建有声明 κ 的虚拟根。两者的根 cotangent 不同，不因更好结果互换。

## 2. 完整局部导数与共享节点反传

令 b_s=∂J/∂V_s 为所有父节点累加后的 cotangent，定义风险倾斜质量

\[
w_{se}=\frac{p_{se}e^{-\kappa_sX_{se}}}{\sum_jp_{sj}e^{-\kappa_sX_{sj}}}.
\]

固定支持下，反拓扑反传为

\[
\bar c_s=b_s,\quad \bar\gamma_s=b_sC_s,\quad
\bar r_{se}=b_s\gamma_sw_{se},\quad
\bar\beta_{se}=b_s\gamma_sw_{se}V_{t(e)},\quad
b_{t(e)}\mathrel{+}=b_s\gamma_sw_{se}\beta_{se}. \tag{3}
\]

终端 β 是固定结构零，不作为可训练方向。成本的直接敏感性因此为

\[
\bar d_s=-b_s,\qquad \bar k_{se}=-b_s\gamma_sw_{se}. \tag{4}
\]

若 π、K 分别由动作 logits z_a、条件 logits h_e 的 softmax 给出，W_sa=Σ_{e∈a}w_se，则 κ_s>0 时

\[
\bar z_{sa}=\frac{b_s\gamma_s}{\kappa_s}(\pi_{sa}-W_{sa}),\quad
\bar h_{se}=\frac{b_s\gamma_s}{\kappa_s}(K_{se}W_{sa}-w_{se}),\quad
\bar\kappa_s=b_s\gamma_s\frac{E_wX-C_s}{\kappa_s}. \tag{5}
\]

κ=0的极限分别为 bγπ_a(E_{K_a}X−C)、bγp_e(X_e−E_{K_a}X) 和 −bγ Var_p(X)/2。实际后端用稳定 exprel/核表达计算这些量，不要求调用者以小κ直接相除。

共享 child 的 b 必须先累加全部父贡献。然后将式(3)–(5)接入实际 state、head、policy、公开反馈投影的 VJP；若 r、p、c、β本身依赖 θ，各项均须保留。b、w是效用导数权重，不能当作物理访问概率或资源平均占用量。物理期望资源仍用 πK 的访问质量计算。

这些式子是理想实数固定支持模型的一阶导数。实际 count16、EOS/argmax、字节量化、硬预算换支持或设备计时程序没有因此获得处处可微性。

## 3. 从 c 扣成本与从 r 扣成本不等价

对节点已知的共同 d，γ_s>0 时，CE的平移等变性给出精确恒等式

\[
(c_s^0-d)+\gamma_sC_{\kappa_s}(X)
=c_s^0+\gamma_sC_{\kappa_s}(X-d/\gamma_s). \tag{6}
\]

因此，把同一个数 d直接从每个r扣掉会改变成本为γ_sd；只有γ_s=1或事先做单位换算才一致。γ_s=0时r中的成本完全无影响，c中的成本仍直接影响V，不能使用除法变换。

动作相关或尚未观察的成本不是一个共同 d。即使γ=1，将其期望移到c通常也错：两等概率结果、质量均0、成本(0,log2)、κ=1时，内部收费的值为−log(3/2)，外部减均值为−(log2)/2。前者包含成本风险以及它与质量/后继的相关性。只有风险中性、合适的尺度与完整条件期望等专门条件下，才能作相应简化。

## 4. “延后记账”与“折合单个终端 CE”是两个问题

**费用延后但仍保留原递归图。** 当所有γ=1、所有非终端β=1时，沿路径把已付费用存为C_acc，并在终端只付 G−C_acc，与逐节点/逐边扣费等价。证明是归纳 W_s(C_acc)=V_s−C_acc：后继累加 d_s+k_se，当前CE将已知共同C_acc+d_s移出。这个结论允许κ随节点变化，不要求风险时钟兼容。

但必须保留同一条件信息图和策略。如果不同过去费用的发生被合并到同一个评价节点，应带上累计费用/历史，或证明该偏移可分离；不得把隐藏目标或未公开的成本实现加入actor可见状态。费用必须只记一次，时间预算账本也不能因“费用已在终端扣除”而停止真实消耗。

**进一步折合为一个物理终端分布上的CE。** 对正γ和正非终端β，设

\[
\lambda_s=\kappa_s/\gamma_s,\qquad
\alpha_{se}=\gamma_s\beta_{se}.
\]

若每条非终端边满足兼容时钟
\[
\lambda_{t(e)}=\lambda_s\alpha_{se}
\quad\Longleftrightarrow\quad
\kappa_{t(e)}=\kappa_s\beta_{se}\gamma_{t(e)}, \tag{7}
\]
沿路径取 A_root=1、A_t=A_sα_se，则

\[
V_{\rm root}
=C_{\lambda_{\rm root}}\!\left(
\sum_{\text{visited }s}A_sc_s+
\sum_{\text{taken }se}A_s\gamma_sr_{se}
\right). \tag{8}
\]

式(8)由指数变换后的条件期望塔性质得到；是既有风险时钟条件的直接应用。正根风险下，兼容性也约束共享节点的到达尺度一致；不一致历史需明确展开，不能任意合并。全κ=0另有普通加权期望展开；零γ/β边界直接用式(1)，不要除以零。

原 FixedPathPrices.charge 只是未经尺度换算的路径加法。本轮γ=β=κ=1、c=0使其既可解释为费用延后，也可折合终端CE。一般式(8)中的费用权重是A_s或A_sγ_s，终端效用也受A_terminalγ_terminal缩放，不能把原未加权总费用照抄进去。

**一个费用反例。** 两个确定性节点，root设c=−1、γ=2、κ=2、r=0、β=1；child设c=0、γ=1、κ=1并终端r=1。真正运行费用模型给 V_child=1、V_root=1。若清空root成本，将1移到终端，child变0、root变0。当前路径收费代码在这里改变了目标；确定性并不能消除尺度错误。

**另一个不能混淆的边界。** γ=β=1、root κ=2、child κ=1时费用仍可按上述方式延后，但单个终端CE一般不成立。既有后端的两级手算例：root等概率直接得0或进入child；child等概率得0或log2。递归值是−½log(25/32)，同一终端物理分布的κ=2 CE是−½log(13/16)。该例已在旧后端说明中，不是本说明的新实验。

因此，固定θ的现有终端occupancy LP只有在明确的等价终端目标、完整公开状态/历史增广及已固定约束下才能复用；非兼容递归通常不能换成同一个线性终端指数目标。既有有限DAG后端仍能直接求式(1)与其梯度，但这不提供一般策略或神经参数的全局最优算法。

## 5. 最小可实施 State/Price 改动

保留已冻结模型与本轮实验；另定义新profile，不能仅修改 FixedPathPrices 的注释。现后端的Node.c/gamma/kappa、Edge.r/beta与Torch槽位已经足够，缺的是生成事件、观测时点和新调用者的绑定。

~~~python
ResourceState:
    physical_f64              # 完整持久16态；F32读出不回写
    payload_cache, public_history
    refinements_left
    resource_remaining        # 已声明单位的硬预算；只含真实公开累计信息
    elapsed_clock, preference_clock
    observation_boundary      # policy调用前的规范时点

ResourceEvent:
    occurrence, operation, phase, predecessors
    quantity, unit, start_counter, end_counter
    meter_version, hardware_profile, model_sha
    observed_before_action     # 或该edge完成后才可见
    retention_sha256

RunningPriceContract:
    node_current_value_prices
    edge_X_unit_prices
    operation_coverage
    fixed_conversion_and_clock
    stochastic_cost_kernel
    calibration_source, measurement_scope

RunningCostGraph:
    generated_tree
    node_events, edge_events   # 完整覆盖；同一事件不重复收费
    preference_by_node
    beta_by_edge
~~~

“价格”是外部确定的资源到效用换算，不是设备计数本身。node与edge单位及式(6)换算必须显式；不把价格、风险厌恶或预算上限交给同一最大化器自由降低。

对于当前两步模型，直接的事件分配是：root入场成本覆盖stem、初始phase、四个初始head/codec和root actor；首个非STOP edge覆盖新增head/codec、反馈、projection和carry；child actor可作为child共同入场成本；STOP edge仅收退出成本；最后非STOP edge仅新增head/codec，不再虚构无后续用途的carry。若选择把child actor并入前edge，也必须在child成本中排除它。终端 r仅有未收费效用减该终端edge的局部成本，不再调用原完整路径charge。

生成接口仍先完成目标无关的state/head/policy/事件图，再由训练评分端接入targets。actor只取得声明的公开状态、当前预算、已观察反馈/资源及公开时钟；不能得到目标、跨目标质量矩阵、未来计时实现或隐藏context标签。测量应围绕实际操作，target quality/scoring、全部反事实分支枚举、反传、优化器、证据写入分别记为训练/审计开销，不自动作为单次部署路径的成本。

CPU时间、经过时间、能源和输出字节各用明确计量与换算；内存峰值是max账本，不能像累计CPU时间一样逐事件相加。硬预算准入需依赖预先可用的安全上界/保留额；只有事后计时不能保证绝不超额。若成本随机且可超预算，应明确超限终止结果与质量/费用处理，不能删除失败分支以维持正概率门。

## 6. “用实测成本训练”的准确承诺

固定已测表可以立即作为 detached F64 的 d、k填入式(1)，policy对路径选择的成本导数仍由式(3)–(5)正确传递。但这只是在该固定成本表下的目标；硬件时间对θ的变化没有被自动微分。若要覆盖输出相关成本，须声明并冻结联合(cost,observation,next-state)核或单独资格的可微成本模型，并区分预测值、实际计数及估计误差。把实际wall-time常数直接放进Torch，不会产生硬件计算时间的正确梯度。

如果成本来源是一次计时样本，声明的是该样本图上的目标，不是已精确求得设备随机时间的风险CE。进一步随机估计的偏差和不确定性另行处理，不能用E[cost]替代随机成本后沿用同一风险结论。

新运行时应保存所有节点参数、边局部回报/成本/β、联合物理质量、风险权重、完整资源事件与前后账本，再按原后端单图值和adjoint对接。现有SOURCE与资格只证明原合同；支持/时钟/测量事件改变必须重新明确来源及数值域。这里不启动该运行、不追加资格，也不改变正在执行的一次joint update。

## 来源与范围

下列已读源码直接给出本说明的基础合同；本稿仅补逐决策成本与部署计量接口：

| 来源 | SHA256 |
|---|---|
| recursive_ndu.py：式(1)、Node/Edge、forward/pullback | 2a1e2512fa221dee16bd86cd5643b5dd76685830f62dfbc1a0437edc054e5606 |
| 同后端README_ZH.md：稳定导数、条件图及旧手算反例 | e814282f663bf33c4f3ac33e115545d13b17da18e2bfef8969a8f656c1f96dd4 |
| stateful_recursive.py：当前两步图、偏好槽位、终端完整收费 | ae0f4946df5082d0635de014abbf7216a1cfd6713086fa4f8b783540a9754c42 |

风险时钟来源为已发表[recursive profile DESIGN](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da6be95fbbc1c9fa34d8ddb6625ab358c20ade9b/research/ndu_recursive_profile_20261223/DESIGN_ZH.md)。当前[一次joint更新源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/185d1384ab4e639d5d942301bb061aecc5fab003/research/ndu_stateful_joint_update_20261223)仍固定mean8条件NDU、原价格及一次提议；本说明不为其追加运行成本实测或一般recursive NDU的实验证明。
