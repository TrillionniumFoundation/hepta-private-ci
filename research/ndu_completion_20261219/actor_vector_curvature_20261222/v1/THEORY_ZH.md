# 冻结生成树中共享 actor 的显式曲率与可验证参数步

## 1. 本增量解决的问题

现有共享参数一步准则需要已知的 Hessian 下界，但一般 encoder、物理转移、隐式 NDU 与费用同时变化时，不能直接给真实网络填入一个经验 L。本推导给出一个可以从固定有限生成树计算 L 的子族：冻结 encoder、各历史的生成状态/特征、物理转移、合法动作集、终端联合回报和费用，只编辑所有历史共享的线性 softmax actor 参数。它覆盖多个 actor 参数，而非仅状态标志 c；不把逐历史自由策略替代为共享网络。

源依据：[现有共享参数准则](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7c43fba455eed82aef89ec0ace618a7420909800/research/ndu_completion_20261219/global_parameter_trust_step_20261222)、[单参数 c 推导](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b05d98fc5c23c53ee03868c530a2511bc46dc7ba/research/ndu_completion_20261219/state_flag_scalar_optimization_20261222)、[完整 P*/q+ 评价源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/782698d0e215caabd20d77a6fcacdbe3e2cf5882/research/ndu_completion_20261219/mnist_positive_support_full_path_20261222/v2/source)。下文是新的解析推导，不是训练或生产结果。

## 2. 固定对象与共享策略

对一个固定输入 x，令 Ω_x 为有限的完整生成路径集合。每个公开历史 h 的合法动作集合 A_h 预先固定；预算、同步及必须完成的模态应已经体现在这棵树中。每个正概率终端必须履行完成义务；不能先允许不完整路径，再从结果里删去并归一化。

参数 θ∈R^d 在所有历史共享，动作概率为

\[
 \pi_\theta(a\mid h)=
 \frac{\exp(b_{h,a}+\theta^\top\phi_{h,a})}
      {\sum_{u\in A_h}\exp(b_{h,u}+\theta^\top\phi_{h,u})}.
\]

所有 b、φ、A_h 均与 θ 无关。一个固定的生成历史可以有不同于另一历史的特征；这不允许针对各历史分别选择 θ。普通多输出线性头可用参数向量化及动作对应的特征块表示，偏置可并入常数特征。

令 ν_x(ω) 为冻结的物理转移乘积，包含初始状态及环境随机性。路径律和固定净回报是

\[
 P_\theta(\omega\mid x)=\nu_x(\omega)\prod_{h\in\omega}\pi_\theta(a_h\mid h),
 \qquad R_x(\omega)=G_x(\omega)-\lambda C_x(\omega).
\]

树按完整终端求和，故 Σ_ωP_θ(ω|x)=1。ν=0 的路径保持零；合法 actor 概率在实数模型中严格为正。路径长度可变但有固定上界 H。物理转移、隐藏状态及特征必须逐历史冻结，不能只说“模型名称不变”。

固定 γ>0，定义逐输入目标 f_x(θ)=−log M_x(θ)/γ，M_x=Σ_ωP_θ(ω|x) exp(−γR_x(ω))。训练目标 F 是固定输入的 f_x 算术平均；它不是把所有输入先混成一个概率律再取 CE。一般递归 NDU 聚合器须另行证明，不能直接替换成这里的终端 CE。

## 3. 完整的一阶与二阶公式

在每个历史定义

\[
 \bar\phi_h=\sum_a\pi_\theta(a\mid h)\phi_{h,a},\quad
 s_h=\phi_{h,a_h}-\bar\phi_h,\quad
 C_h=\operatorname{Cov}_{\pi_\theta(\cdot\mid h)}(\phi_{h,a}).
\]

令 S_ω=Σ_{h∈ω}s_h、C_ω=Σ_{h∈ω}C_h。因为特征固定，∇log P_θ(ω)=S_ω，∇²log P_θ(ω)=−C_ω。停止时间不额外生成一个自由导数：它已包含在每个有限完整路径及其动作概率中。

引入倾斜路径律 q̃_θ(ω)=P_θ(ω)exp(−γR_ω)/M。直接对有限和求导可得

\[
 \boxed{\nabla f_x=-\frac1\gamma\mathbb E_{\widetilde q_\theta}S},\qquad
 \boxed{\nabla^2 f_x=\frac1\gamma
   \left(\mathbb E_{\widetilde q_\theta}C-
         \operatorname{Cov}_{\widetilde q_\theta}(S)\right)}.
\]

证明：∇q̃_ω=q̃_ω(S_ω−E_q̃S)，所以 ∇E_q̃S=E_q̃(−C)+Cov_q̃(S)，代入一阶式即得。该公式保留全部访问 actor 节点的 score；不能只保留最后一个动作或用物理概率直接替代倾斜概率。它利用解析导数，不能称为“完全无梯度”；它可以避免对已冻结骨干运行反向传播。

## 4. 可计算的全段曲率界

选一个固定正定矩阵 G；它必须在候选更新前冻结，不能在证明同一段时随 θ 改变。定义

\[
 D_h=\max_{a,b\in A_h}\|\phi_{h,a}-\phi_{h,b}\|_{G^{-1}},\quad
 B_x=\max_{\omega\in\Omega_x}\sum_{h\in\omega}D_h,\quad
 A_x=\max_{\omega\in\Omega_x}\sum_{h\in\omega}D_h^2.
\]

单动作节点 D_h=0。上述量只依赖冻结特征、合法树和 G，均与 θ 无关，可用有限树动态规划求最大值。无需计算平方根时，可用 B_x²≤H A_x 替代；这是较保守但仍成立的上界。

对任何向量 v，vᵀs_h 是动作投影减去其加权均值，因此 |vᵀs_h|≤D_h||v||_G。由三角不等式，|vᵀS_ω|≤B_x||v||_G。于是 Var_q̃(vᵀS)≤B_x²||v||²_G。

另一方面，随机变量 vᵀφ 的值域宽度不超过 D_h||v||_G。若 Y∈[a,b]，(Y−a)(b−Y)≥0 推出 Var(Y)≤(E Y−a)(b−E Y)≤(b−a)²/4。故 vᵀC_hv≤D_h²||v||²_G/4。

代入二阶公式，得到对全部 θ 均成立的界

\[
 \boxed{-\frac{B_x^2}{\gamma}G\preceq\nabla^2f_x(\theta)
        \preceq\frac{A_x}{4\gamma}G.}
\]

对固定输入平均 F，可取 L=mean_x(B_x²/γ)、U=mean_x(A_x/(4γ))。若每个输入有不同但冻结的 γ_x>0，对应分母逐输入取 γ_x 再平均。沿段改变风险参数、特征、合法树、物理转移或费用都会使本结论的前提改变。

当仅有一次二元可编辑决策，特征差为1且 G=1 时，B=A=1；本式还原单参数 −1/γ≤f''≤1/(4γ)。因此它给现有共享参数一步准则提供一个明确 L，而不是从若干 Hessian 采样点猜出全段界。

## 5. 实际参数步与误差门

若 ||ĝ−∇F(θ)||_{G⁻¹}≤ε，且实际参数差 s 的整段保持上述固定对象，则积分 Taylor 公式给出

\[
 F(\theta+s)-F(\theta)\ge
 \widehat g^\top s-\varepsilon\|s\|_G-\frac12L\|s\|_G^2
 =:\operatorname{LB}(s).
\]

取 a=||ĝ||_{G⁻¹}。若 a>ε、L>0，且沿该方向允许半径 r_max>0，可选 r=min((a−ε)/L,r_max)、s=rG⁻¹ĝ/a；此时 LB≥r(a−ε)/2>0。G 对角时不需要大型矩阵求解。若 L=0，则所有有效路径的 actor 特征差都为零，该参数族的真实目标梯度为零；不应据数值噪声制造一个严格改善步。

生产参数由实际存储格式决定。应从更新前后权重字节重建实际 s，再计算 LB；对候选做逐坐标裁剪、量化或网格投影后必须重新评价下界。近似 G⁻¹ 方向不影响“对任意 s”的不等式，但不能省略实际内积、范数与 L 的数值包络。

ε 是导数误差上界，不能由两个有限差分值相近代替。有限和可以用外向舍入或经证明的指数/对数区间计算导数和目标包络；算法、精度、超时、失败与成本需在运行前冻结。当前本文件没有给任何真实 checkpoint 填入一个未经计算的 ε。

## 6. 正支持执行律和真实 actor 数值偏差

上面的 f 是实数 log-linear 策略目标。实际 F64 actor 运算、原 P、精确 binary64 归一 P*、新整数 q+ 是不同对象。设已实际建立 |F_P*(θ)−F(θ)|≤e_θ，及同回报表上 |F_q+(θ)−F_P*(θ)|≤b_θ，则

\[
 F_{q^+}(\theta+s)-F_{q^+}(\theta)
 \ge \operatorname{LB}(s)-e_{\theta+s}-e_\theta-b_{\theta+s}-b_\theta.
\]

该右侧严格为正才是对应执行 profile 的充分改善门。e 必须包含实际 logits/softmax/归一化与参考实数策略的差异；另外计算库的 exp/log 和累计误差也需在端点区间中计入，不能把路径 TV 界当浮点函数误差。

现有固定 MNIST 树的保支持 profile 给路径 TV≤25/Q、Q=2^52，且固定净回报满足5ΔR<6；对应保守 b≤(728/5)(25/Q)。这是该树的界，不能原样拿给具有不同模态、动作数或深度的真实大模型。一般新树必须重新沿路径累积节点支配系数；若上游 F64 已下溢为零，reserve-one 不会恢复实数正支持。

## 7. 质量约束可以与同一参数步一同检查

NDU 增益不保证每项质量提高。若实验要比较“同质量成本”，可在新协议中明确加入冻结质量读数 J_m(θ)=E_{Pθ}T_m(ω) 的约束；不回写此前使用另一目标的结果。

设 T_m∈[l_m,u_m]，Δ_m=u_m−l_m。由 ∇²P=P(SSᵀ−C)、Σ∇²P=0，先把 T_m 中心化到 [−Δ_m/2,Δ_m/2]，再用前述界，得

\[
 |v^\top\nabla^2J_m v|\le
 K_{m,x}\|v\|_G^2,\qquad
 K_{m,x}=\frac{\Delta_m}{2}(B_x^2+A_x/4).
\]

固定输入平均后对 K 取均值。若质量梯度误差为 ε_m，则可同时要求

\[
 \widehat g_m^\top s-\varepsilon_m\|s\|_G-\frac12K_m\|s\|_G^2\ge0.
\]

这些约束与半径约束均为凸可行集；LB 的超水平集也为凸集。可以最大化该凹二次减范数下界，同时满足这些质量门。可行解可能只有 s=0；这意味着当前参数子空间和保守界未提供同时改善的步，不能更改质量权重来伪装通过。数值求解器的返回值也须用实际 s 独立代回全部门。

## 8. 全局最优、一般 NDU 与实现范围

该目标一般不凹。一个输入先以各1/2进入两个公开历史，二元策略概率分别为 r₁=σ(c−log3)、r₂=σ(c+log3)；第一历史 action I 获得1，第二历史 action S 获得1，其余为0。成功概率 p(c)=(1+r₁−r₂)/2 在0处一阶为0、二阶为3/32>0。CE=−log(1−p+p exp(−γ))/γ 随 p 严格增加，因此 c=0 是严格局部极小点。已知全段曲率不把驻点变成全局最大值。

一般递归 NDU 的链式伴随、参数化 encoder/生成器、神经元首次通过与 reset、连续媒体状态、推理中的有限采样估计，仍需其各自状态与误差分析。这里不能删除这些导数，或把固定有限树的严格步扩大成全部 foundation model 已被训练。

HIA 可承载固定特征/动作表、score 与 covariance 累计、预算和实际步检查；须分别验证 F64/F32/定点实现。现有 MP1 的确定性 supplied-value 选择接口与本 softmax 训练律不是同一个协议，接入需声明执行 profile。枚举全树、生成特征、计算区间及校验成本都应进入训练/规划的实际账，不能从逻辑路径 MAC 推断端到端加速。

本推导的直接下一项是：固定训练缓存、冻结 G 与全部参数/费用，实施一次共享 actor 候选，保存实际梯度包络、LB、前后权重和全部 P*/q+结果；用明确的新协议与原 BP/编辑基线比较完整耗时与任务质量。本文当前只关闭这一冻结 actor 子族的解析 L 缺口，尚无新增实验数字。
