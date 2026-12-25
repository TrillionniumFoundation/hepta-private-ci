# 条件目标律实现：信息合同、完整 VJP 与 terminal geometry

本片的完整推导与实施前决定保留在 [PLAN_ZH.md](PLAN_ZH.md)，该文件保持审阅时 SHA `f5594b9553de5ae4b19bf5d5c8b3673d93c90c6e8a7f3cd62ff558caa4a00c9c` 原字。本文件补充实现合同及已独立复核的 terminal geometry；没有新 benchmark 或训练结果。

物理基线复用[真实 21 节点源冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/65f366d8fdfb29cb6cbd56bc40bbb1cf555be9a5/experiments/multimodal_output_portfolio/hepta_innovation_ndu_20261225)及[原始首次资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c8ad3673e8e992abbae64449f120edc7c2463ed2/experiments/multimodal_output_portfolio/hepta_innovation_ndu_20261225/results/qualification_v1)。本片替换条件化和 terminal VJP，不改原 QVI / driver / preference / actor / tariff；不是另造一个 tanh 物理 body。

## A. 源码接口的精确边界

`JointTargetLaw` 保存正且归一的完整 joint weights、integer digit labels 与 full image support。输入字、联合律内容及来源身份分别绑定；构造后数组拷贝只读。首版批量 API 使用共同 K，零质量原子必须在调用前去掉，单点分布用 K=1。它不接受 realized target，也不把外部声明自动认证为真实 posterior。

`general_score_snapshot` 是一般有限评分律。其可见支持像素可以与 x 不同，以便检查非零直接复制 VJP；这种合成评分合同不能称作真实半遮挡 completion posterior。`masked_completion` 要求所有目标支持在实际可见的 32 像素上逐字复制 x。冻结的 `FrozenAffineLawMap` 只从原始可见 x 生成三个 law logits，并复制 support 的可见像素；label 和 missing-image 模板为事先声明的常量，未使用该例真实目标拟合。

实际生成器 forward 完全不读取 law 的 target/support 作为特征；只先核验该 law 与输入绑定。actor 仍只有原来的 15 维输入。改变公开 β 可以改变评分，但不改变任何同参数物理状态、actor 或 decoder 字。

从信息时序看，可以把未知 Y 在控制停止之后交给离线评分器结算；控制停止前只使用 β。终端 kernel 对未观察的 Y 与生成 token 联合积分，使 Emit 值对停止时的可见信息可测。没有新增真实观测时，自生成噪声不更新 Y 的 posterior。本文不把该有限 terminal kernel 称作一般连续 BSDE 的精确离散化。

## B. 每个节点独立的 target tilt 与 copy VJP

`conditional_terminal` 先求 `log Z=logsumexp(log β + component_log_moment)`，再计算目标倾斜后验 λ。λ 是 log moment 的一次 VJP 权重，不能再额外添加一次 policy score，也不能用 prior β 替代它。

每个节点的完整正 terminal loss credit w 来自 root context CE、action CE 和 monotone implicit driver。可见输入复制 cotangent 必须按节点累加 `Σ_node w_node Σ_r λ_node,r (J_visible−I_r,visible)/64`。不能移植旧 PublicGoal 的“总 terminal mass × 一个公共 visible_difference”，因为不同节点的 λ 一般不同。代码确实逐节点调用 terminal pullback，再将 direct copy、law logits 与 support image 的 cotangent 分别相加。

`gradients` 返回固定 law 快照条件下的 raw-input 偏导，以及对 external law logits/support 的 cotangent。`total_input_gradient` 只接受本 profile 声明的冻结 affine law map，核对同一 law、确切 tree 对象以及该次 gradients 返回的同一个 conditional-input 对象，再加 law 输入链；缺 map 或错 map 明确拒绝。该 φ 不进入 885 个生成器参数，不通过“改变自己的信念”改善目标。在严格 completion map 的基点，复制的目标/输出可见像素相同，所以两条可见残差均为零；资格诚实记录这一事实，并另用一般 snapshot 检查非零 copy 支路。

真实 QVI 的反向链依旧是 20 条完整 400 坐标 child carry、shared body/held-driver/actor-state/preference-state 之和，以及一次 initial pullback。8 条质量约束仍存在，400 不是独立维数。原 8 个 initial-bias gauge 没有因本资格消失。

沿用的 credit_product 会拒绝其显式乘法发生的非零下溢或非有限值；这不是对每个除法、求和及整个 IEEE 浮点梯度误差的证明。资格沿固定有限区间检查，不自动扩大为任意参数幅值的数值保证。

## C. 风险、成本与统计口径

β 在每个最终物理原子中只出现一次，物理 token / action / innovation law 依原 profile；物理 flat CE 单独报告，不能将递归 utility 和 flat CE 的差称作训练收益。七条静态全局路线仍全部报告，静态 bypass 不付 actor，动态按每次调用付费。β 是本资格的外部给定输入；本文不声称已测量实际 learned-posterior 的推理成本，也不把它免费加入旧部署 profile。

对共同完整 joint support 的已知概率 perturbation，资格复用已冻结 `risk_kernel.sharp_tv_radius` 检查范围界。该检查没有估计真实数据的 TV。现实连续图像上的经验原子 prior 可能有 TV=1；有限 train 平均误差不能代替逐 x、逐节点的一致 conditional guarantee。517 confirmation 不读取，旧 32 / 12 模型研究不改变。

## D. terminal geometry 的独立证明

## 1. 固定生成图像时，token 的可实现上界仍是确定性顶点

令 A_r=exp[−η a_r]，c=1−exp(−η/2)，以及

\[
 \bar A=\sum_r b_r A_r,\qquad
 k_j=\sum_{r:\ell_r=j}b_r A_r.
\]

联合终端矩为 `Z=Ā−c Σ_j k_j p_j`。对整个 token simplex 最大化 `−log Z/η` 等价于最大化线性函数 `k·p`，最优值可由 `p=e_j, j∈argmax k` 取得。没有额外熵奖励或混合约束时，风险厌恶不会要求一个自由 token 概率彩票。共享有限 softmax 的函数类可能无法精确取得该顶点，此结论不声称神经网络的全局最优可达。

若所有目标分量的图像质量相同，则 k_j 与 label marginal 成正比，最优 token 为先验最可能的标签。若 label 和目标图像相关，risk tilt 可以改变最优标签：较难生成的图像具有更大的 A_r，因此该标签的正确 token 有更高的风险补偿权重。这是联合 reward 的可计算耦合，不是将两条独立质量平均后再宣称风险分散。

例如沿 PLAN 的两图像模板，A_good=e^(−31/16)、A_hard=e^(−23/16)。令 β 的两种 joint atoms 为 `(label0, good image)` 权重 3/5、`(label1, hard image)` 权重 2/5。则

\[
 k_1/k_0=(2/3)e^{1/2}>1.
\]

所以固定图像下，joint CE 的自由 token 最优选择是 label1，虽然它的先验概率较小。这里使用的是已声明 β，而不是实际 Y；指数不等式由 `e^(1/2)>1+1/2=3/2` 直接得到，无需数据或数值实验。这个有限 Bayes 决策例不证明动态 refine 带来收益，也不证明现实 posterior 已知。

## 2. 固定 token law 时，连续 image 子问题具有明确几何

只考虑 32 个可生成像素 J，保持可见复制部分固定，固定 p。损失

\[
 F(J)=\eta^{-1}\log\sum_r b_r C_r
  \exp\left[-\eta/2+\frac{\eta}{128}\|J_{\rm full}-I_r\|^2\right]
\]

在自由 J∈[0,1]^32 上满足

\[
 \nabla F(J)=\frac{J-E_\lambda[I_{r,missing}]}{64},
 \qquad
 \nabla^2 F(J)=\frac{\mathrm{Id}}{64}
    +\frac{\eta}{4096}\operatorname{Cov}_\lambda(I_{r,missing})\succeq\frac{\mathrm{Id}}{64}.
\]

因此这是唯一最优值对应的强凸子问题；内点最优满足 `J=E_lambda I_missing`。λ 依赖当前误差，是 exponential tilt 的目标分布，通常不同于 β 的普通均值。这一结论是自由 terminal image 空间的几何，不会自动转移为 sigmoid head + QVI + 共享 encoder 参数空间的凸性。边界或盒约束用通常一阶最优条件处理。

## 3. 这个上界如何用于方法诊断

在固定 β 和可自由输出 terminal token/image 的理想类里，可以分别对十个确定性 token 解各自的强凸图像问题，再比较十个值；它是有限维 terminal Bayes 上界。若把该求解器部署为实际候选，计算 β、求解、选择、decoder 的真实成本都要计入。不能把这个理论上界免费塞进已有 38-unit 推理 profile，也不能按真实标签选择某一个 terminal 输出。

它能够帮助拆分“posterior 不准确”“terminal 表示类受限”“控制路线不足”三个缺口。当前优先工作仍是 PLAN 中的条件化、完整 VJP 和可见信息资格；不因此更改已经冻结的 32 / 12 模型实验或重新选择 validation。

## E. 冻结前接口修正记录

初版 manifest `d4b5d3b3d3eb6c8645bd9b977824763ae53f4afa635fc52323201adfac034fc9` 的全部原件保留；未运行科学资格。根独审指出，两棵不同参数的树可共用同一 JointTargetLaw，因此仅比 law 对象不足以绑定总输入 cotangent。现 LawCotangents 显式保存 tree 与同次 partial-input 对象，拒绝跨树或替换部分输入信用；新增两项拒绝用例，拒绝总数17，差分112不变。此项是运行内身份约束，不声称任意修改 NumPy 对象仍可保持缓存正确。
