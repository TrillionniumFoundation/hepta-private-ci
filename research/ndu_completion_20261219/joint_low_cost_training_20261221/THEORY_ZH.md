# 320 叶下 encoder、生成器与控制器的联合精确梯度

本稿绑定已发布 [model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c043d9cd19bb54a5bad244f512806554641b7cc5/research/ndu_completion_20261219/joint_low_cost_training_20261221/model.py) 的具体有限生成图，补齐原 actor-only 解析梯度没有更新的生成器参数链。当前未执行资格或训练；“精确”指全部离散叶求和，不表示浮点无误差、对总体分布无误差或已求得全局最优。

## 1. 五条路线与同一因果概率图

固定观测x，经θ的encoder和两head产生h、初始token概率p_k及图像y₀。公开初始token k后，actor给出ρ_S/ρ_T/ρ_I。先T得到qᵀ(j|k)，随后actor给出τ_S/τ_I；先I得到yᴵ(k)，随后actor给出ι_S/ι_T；I后再T的文本概率为qᴵᵀ(j|k)，T后再I的图像为yᵀᴵ(k,j)。T不改图像，I不改token，双refiner后强制结束，无第三次actor调用。

代码对应 `p0/pt/pit`、`image0/image_i/image_ti` 和 `x0/xt/xi`。qᵀ与qᴵᵀ使用不同的当前图像，不能共用。xt读取完成T后的概率，xi仍读取初始文本概率；actor特征不读取目标或未执行refiner的结果。训练提前枚举反事实分支用于积分，不把它们变成运行时可见信息。

| 叶 | 数量 | 概率m | 输出 | 费用C |
|---|---:|---|---|---:|
| S(k) | 10 | p_kρ_S(k) | k,y₀ | 6080 |
| T(k,j) | 100 | p_kρ_T(k)qᵀ(j\|k)τ_S(k,j) | j,y₀ | 9568 |
| TI(k,j) | 100 | p_kρ_T(k)qᵀ(j\|k)τ_I(k,j) | j,yᵀᴵ(k,j) | 14496 |
| I(k) | 10 | p_kρ_I(k)ι_S(k) | k,yᴵ(k) | 11296 |
| IT(k,j) | 100 | p_kρ_I(k)ι_T(k)qᴵᵀ(j\|k) | j,yᴵ(k) | 14496 |

ρ三项、τ两项、ι两项及p/q各在固定合法集合上和为1，先对j后对k求和便得320叶总概率1。18,000预算允许全部五路线，合法支持不随θ或φ改变。

## 2. 连续图像项不能停止求导

训练目标为y*、标签c，固定w_m=1+3y*_m、W*=Σ_mw_m。每叶定义

\[
G_r=\mathbf1\{t_r=c\}\left(1-\frac{\sum_mw_m(y_{r,m}-y_m^*)^2}{W^*}\right),\quad
R_r=G_r-\lambda C_r,\quad J_x=\sum_{r=1}^{320}m_rR_r,\quad\lambda=5\cdot10^{-6}.
\]

这是当前仿射NDU实例，没有额外引入方差／协方差目标或一般递归driver。目标固定，生成图像却随θ变化，故

\[
dR_r=dG_r=-\mathbf1\{t_r=c\}\frac{2}{W^*}\sum_mw_m(y_{r,m}-y_m^*)\,dy_{r,m}.\tag{J1}
\]

叶内token索引固定，其分布变化由m的导数承担，不作离散索引直通估计。每叶dC=0，但期望费用随路径概率而变化，不能detach整个期望MAC项。目标与标签仅进入评分。

## 3. 与代码对应的联合微分

省略k/j索引，将完整路线费用包含在R内，定义

\[
V_T=\tau_SR_T+\tau_IR_{TI},\qquad V_I=\iota_SR_I+\iota_T\sum_jq^{IT}_jR_{IT,j},
\]
\[
Q_{0,S}=R_0,\quad Q_{0,T}=\sum_jq^T_jV_{T,j},\quad Q_{0,I}=V_I,\quad
V_0=\sum_a\rho_aQ_{0,a},\quad J_x=\sum_kp_kV_{0,k}.
\]

对任意联合方向(dθ,dφ)，有限乘积的逐项微分为

\[
dV_T=(d\tau_S)R_T+(d\tau_I)R_{TI}+\tau_SdR_T+\tau_IdR_{TI},
\]
\[
dV_I=(d\iota_S)R_I+\iota_SdR_I+(d\iota_T)\sum_jq^{IT}_jR_{IT,j}
+\iota_T\sum_j[(dq^{IT}_j)R_{IT,j}+q^{IT}_jdR_{IT,j}],
\]
\[
dV_0=\sum_a(d\rho_a)Q_{0,a}+\rho_SdR_0
+\rho_T\sum_j[(dq^T_j)V_{T,j}+q^T_jdV_{T,j}]+\rho_IdV_I,
\]
\[
dJ_x=\sum_k[(dp_k)V_{0,k}+p_kdV_{0,k}].\tag{J2}
\]

**命题。** 在下述光滑条件下，J1–J2等于 `objective(static=False,greedy=False)` 的联合总微分。证明：展开第1节叶概率，再按T后、I后、初始actor、初始token分组即得V；对这些有限和与乘积用链式法则，每条边和每个终端的导数恰出现一次，无无限积分交换步骤。

θ有三类不可省略的来源：p/q生成概率、ρ/τ/ι对当前生成状态的依赖、J1连续图像质量。φ直接改变三层actor概率。令dθ=0，J2退化为既有 `linear_actor.value_and_gradient` 的actor-only结果；本增量恢复的是θ的全部链，并非给旧公式更换参数名。

## 4. 固定标准化下的 actor 链

μ和D=diag(scale)为固定训练坐标，D对角项至少0.001；公开feature为ξ(θ)，z=D⁻¹(ξ−μ)，φ=(α,β)。代码logits为αᵀz+β，因此

\[
d\ell=\alpha^TD^{-1}d\xi+(d\alpha)^Tz+d\beta,\qquad
d\pi_a=\pi_a\left(d\ell_a-\sum_{b\in A}\pi_bd\ell_b\right),\quad a\in A.\tag{J3}
\]

非法动作概率及导数为0。generator_only固定α/β，但J3第一项仍在，actor概率通常会改变；它不是固定整条行为策略。actor_only固定θ，剩后两项；joint保留全部项。关闭φ的requires_grad不会切断feature的θ导数，对action_probability使用no_grad/detach却会错误删除它。

导出的W=D⁻¹α、b=β−Wᵀμ在实数代数中保持同一公开输入函数，部署仍为一次288 MAC；前提是μ/D固定，本研究不重估它们。浮点折回及Torch/NumPy间以资格容差核验，不称逐位恒等；任何旧profile或整数ELF资格都不会自动覆盖新训练权重。

## 5. 光滑范围、强基线和费用

有限实数域中的encoder/tanh/sigmoid/softmax光滑，one-hot在每个枚举叶为常数，动作mask固定。confidence的max/前两名差来自sort，故命题限参与排序分支不变的开邻域；严格排序是充分条件。排序相等或差分扰动跨分支时，不能把中心差分当作同一经典导数。机器下溢、非有限数与浮点梯度误差仍须真实资格检查，不由实数证明排除。

static_T目标为 `Σ_k,j p_k qᵀ(j|k)G_T(k,j)−λ·8992`，无actor或image_refiner调用。其encoder、两head及text_refiner仍更新，未使用image_refiner保持冻结。它是同初值、同数据、同600步的可训练静态对照；dynamic的T路线额外支付两次actor费用576。

按当前显式dense Linear形状，每输入完整dynamic训练前向为 `5792+20·3200+110·4928+120·288=646432` MAC；static_T训练前向为 `5792+10·3200=37792` MAC。这是全部潜在分支的逻辑前向工作，不是单条部署费用，也未包括反向、优化器、非线性、内存或I/O。相同步数不等训练资源，真实CPU/墙钟另报。

mini-batch内全部离散生成随机性已求和，仍有数据批次随机性。完整1078条训练集评分对应经验平均，不代表未见输入总体。J非凸，Adam有限步不保证逐步改善或全局最优；greedy评估也不是上述softmax训练分布。本稿仅建立联合学习与资格的数学关系，不宣称已取得训练增益或全模态基础模型结果。
