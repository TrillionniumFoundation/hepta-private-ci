# Encoder 初值的充分性、NDU 价值误差与策略损失

## 1. 对原始训练／推理设想增加的条件

将文字、声音、图片、视频编码为生成过程的初值，可以定义一个控制问题。要让该问题保留原输入下的最优决策，还需要编码状态足以预测未来效用、动态转移和可行动作。本稿给出有限时域的精确充分性条件与近似误差界。它不假定现有四个768维 embedding 已满足这些条件。

先固定生成器、encoder 和 NDU profile 参数 theta。所有价值最优化只针对这一个固定动力学下的非预见控制；关于共享 theta 的学习误差和优化误差另列。时间索引 k=0,...,K，步长 h_k>0。真实状态 H_k 可以是完整可观察历史；因此不必先断言小型 latent 是 Markov 状态。编码状态 Z_k=psi_k(H_k) 应包含生成 latent、当前输出摘要、剩余预算、模态 mask、已观察反馈和控制 profile 的必要信息。只在 t=0 编码一次输入，不会自动给出未来充分状态。

取共同效用区间 I=[L,U]、D=U-L>0。对概率律 P 与 I 值函数 v 定义

    C_alpha(P,v) = E_P[v] - alpha Var_P(v),
    F_k(u) = u + h_k (beta_k u + eta_k u^3),
    rho_k = 1/(1+h_k beta_k).

假定 alpha_k>=0、2 alpha_k D<=1、beta_k,eta_k>=0。真实与抽象问题使用同一个 F_k 和 alpha_k；若 profile 依赖状态，则必须在同一个编码 fiber 内完全一致，或另外计入 profile 误差。所有可见 continuation、所有允许的 rate 和所有比较路径的 RHS 都处于 F_k(I)。这是真正的共同定义域／区间不变性假设，不能用事后 clipping 代替。

对真实状态 h 和控制 a，单步算子为

    T_k^a V(h) = F_k^{-1}(h_k r_k(h,a)
                       + C_alpha_k(P_k(.|h,a), V)).

抽象算子以 rbar_k(z,a) 和 Kbar_k(.|z,a) 替代 rate 与转移。终端值为 g(h)、gbar(z)。先要求可行控制集合精确对应 A_k(h)=Abar_k(psi_k(h))。预算更新和终止状态属于转移与可行性合同。它们不能仅通过惩罚项猜测保留。

以下证明先针对有限状态／动作集合，因而最大值和策略存在。相同估计对有适当可测选择、良定条件期望和动态规划性质的可测状态空间成立；若只存在 epsilon-optimal selector，将其误差计入第5节，不假定最大值存在。

## 2. 三个算子估计

### 2.1 相同概率律下的一致范数稳定性

沿 v_t=(1-t)v+t w 插值，记 mu_t=E_P[v_t]。直接求导得

    d C_alpha(P,v_t)/dt
      = E_P[(1-2 alpha(v_t-mu_t))(w-v)].

共同区间给出 1-2 alpha(v_t-mu_t)>=1-2 alpha D>=0，而这些权重的 P 积分恰为1。故 C 在该共同域上单调，且

    |C_alpha(P,v)-C_alpha(P,w)| <= ||v-w||_infinity.       (1)

该证明不把方差直接视为单调函数，也不遗漏均值随插值变化的项。边界 2 alpha D=1 允许某些权重为零，不破坏结论。

### 2.2 不同概率律下的 TV 误差

采用 TV(P,Q)=sup_B |P(B)-Q(B)|，有限情形为 l1 距离的一半。令 x=v-L，故0<=x<=D，并沿 P_t=(1-t)P+tQ 插值，mu_t=E_Pt[x]。由于 C 对常数平移等变，分布方向导数只需要

    phi_mu(x)=x-alpha x^2+2 alpha mu x.

在0<=x,mu<=D及2alphaD<=1时，phi_mu 随x非减，振幅为

    phi_mu(D)-phi_mu(0)=D-alpha D^2+2alpha mu D
                         <= D+alpha D^2.

对零质量有号测度 Q-P，积分的绝对值不超过函数振幅乘以 TV。积分 t 得

    |C_alpha(P,v)-C_alpha(Q,v)|
       <= B_alpha TV(P,Q),  B_alpha=D+alpha D^2.           (2)

因此本式不混用 TV 与未除以2的 l1 常数。把 alpha=0 代入，正好恢复有界期望的 D*TV 界。

### 2.3 连续 latent 的耦合误差

TV 对不同位置的 Dirac 质量始终为1，即使两个 latent 很近。因此不能仅把连续向量的欧氏预测误差直接填入(2)。若 v 对 latent 度量为 ell-Lipschitz，可改用任意耦合(Z,Z')：

    |E v(Z)-E v(Z')| <= ell E d(Z,Z').

利用 Var(X)=E[(X-X_tilde)^2]/2，并对两个独立耦合副本比较平方差，得到

    |Var(X)-Var(Y)| <= 2D E|X-Y|.

于是对所有耦合取下确界，

    |C_alpha(P,v)-C_alpha(Q,v)|
       <= (1+2alpha D) ell W_1(P,Q).                     (3)

这里要求下一层抽象价值函数的实际 Lipschitz 常数；encoder 或网络某一层 Lipschitz 不能直接代替它。硬可行集合跳变也可能使优化后价值不连续。

最后 F'_k(u)=1+h_k beta_k+3h_k eta_k u^2>=1+h_k beta_k，所以共同定义域内 F_k^{-1} 是 rho_k-Lipschitz。结合(1)，固定控制与取最大后的 Bellman 算子都具有 continuation 一致范数收缩系数 rho_k。最大值步骤使用 |max_a f_a-max_a g_a|<=max_a|f_a-g_a|，需要同一个可行动作集合。

## 3. 近似充分 encoder 的条件与定理

对所有可达真实历史 h、所有对应可行控制 a，假定

    |r_k(h,a)-rbar_k(psi_k(h),a)| <= delta_k,
    TV(psi_(k+1)#P_k(.|h,a), Kbar_k(.|psi_k(h),a)) <= epsilon_k,
    |g(h)-gbar(psi_K(h))| <= epsilon_g.                  (4)

上述条件是逐历史、逐控制的一致条件，不能用若干样本的平均拟合误差充当全域保证。使用 pushforward 是因为原状态空间和 latent 空间通常不同，不能直接比较两者概率测度。

令 V_k 为真实历史问题的最优值，Vbar_k 为抽象问题的最优值，并令

    E_K=epsilon_g,
    E_k=rho_k*(E_(k+1)+h_k delta_k+B_alpha_k epsilon_k).  (5)

则

    |V_k(h)-Vbar_k(psi_k(h))| <= E_k.                   (6)

**证明。** 终端由(4)成立。假设下一层误差不超过E_(k+1)。在真实转移下，先把 V_(k+1) 换成 Vbar_(k+1) o psi_(k+1)，由(1)增加至多E_(k+1)。这一步并不要求真实 V 本身在 encoder fiber 上相同。再把 pushforward 概率律换为抽象核，由(2)增加至多B_alpha_k epsilon_k。rate差贡献h_k delta_k。随后应用F inverse的rho_k界，最后对同一动作集合取最大，即得归纳。证毕。

展开后

    E_0 = (product_(j=0..K-1) rho_j)*epsilon_g
        + sum_(i=0..K-1) (product_(j=0..i) rho_j)
                           *(h_i delta_i+B_alpha_i epsilon_i).   (7)

有 W_1 转移界 w_k 且实际下一层抽象价值为ell_(k+1)-Lipschitz时，把 B_alpha_k epsilon_k 替换为 (1+2alpha_kD)ell_(k+1)w_k，证明完全相同。

所有误差为零时，(6)给出精确充分性和最优值等价。任何抽象最优策略提升为 a_k=pi_k(psi_k(H_k)) 后，都是原历史问题的最优策略。这是 encoder 初值／状态可以承载原最优控制的准确条件；潜变量维度大小本身不构成证明。

## 4. 初始 encoder 丢失决策信息的最小例子

输入只有 x0 与 x1，出现概率各为1/2。encoder 将二者编码为同一个 z。只有一步决策，可选 a0 或 a1；选择与输入下标相同的动作得到终端效用1，否则为0。取 alpha=beta=eta=0，所有动作都可行。观察原输入的策略可以处处取得1；任何仅依赖 z 的随机策略，其在这两个输入上的平均条件价值至多为1/2，且事实上恰为1/2。

这里比较的是在各个已观察输入上作条件决策后的平均价值，不是把条件价值的平均冒充一层新的风险聚合。随机策略也不能复原被 encoder 丢失的那个 bit。增加后端精度或隐藏层宽度不改变这一结论；必须使编码或另保留的可观察信息能够区分这两个决策情形。

## 5. 抽象策略提升及共享参数学习

对任意给定的抽象 Markov 策略 pi，真实问题采用提升策略 pi_k(psi_k(H_k))。在同样的共同域、动作对应和一致误差条件下，把第3节证明中的最大值改为该策略指定动作，得到

    |V_k^(lift pi)(h)-Vbar_k^pi(psi_k(h))| <= E_k.       (8)

若抽象策略在所比较的初始状态处满足

    Vbar_0^*(z)-Vbar_0^pi(z) <= epsilon_policy,

则加减两项抽象价值，得到真实策略损失

    0 <= V_0^*(h)-V_0^(lift pi)(h)
       <= 2E_0 + epsilon_policy.                        (9)

对于随机策略，必须明确递归风险是将策略随机性计入单步转移，还是在策略选择外作混合；(8)适用于前一种方式且要求该随机控制的转移误差也满足(4)，不能把两种混合方式视为等价。

epsilon_policy 包含共享神经网络可表达策略类的近似损失以及实际优化尚未达到该类最优值的损失。梯度为零、训练 loss 下降、逐节点分别求到最大值，都不能把它置为零。特别是每个节点自由选择的控制可能不由同一个 theta 同时实现。

本定理先固定 theta；如果训练同时修改 encoder、生成器、转移和策略，(4)中的误差、共同域和可行集合也会随 theta 变化。要把定理用作整个训练区域的保证，需要在该 theta 区域上一致成立的条件，或者每个候选 checkpoint 单独验证相应合同。实际 finite-data 检查能支持相应样本上的结果，不能独自证明所有输入上的一致条件。

## 6. 硬质量约束需要单独的可行性论证

设真实约束为 c(h,a)<=0，抽象预测为 cbar(psi(h),a)，并有 |c-cbar|<=delta_c。使用收紧的抽象集合 cbar<=-delta_c 可以保证真实可行。可是该集合一般是真实可行集合的子集，第3节的动作集合相等条件不再自动成立。因此价值界应首先针对同一个保守控制集合；若要比较原始无收紧问题，还必须给出近最优策略的严格可行余量，或一个可行修复映射及其效用损失界。

小约束误差本身不保证小控制损失。任取 delta>0，令动作 a 的真实约束为 -delta/2、抽象约束为 delta/2、效用为1；动作 b 的真实和抽象约束均为 -2delta、效用为0。二者真实都可行，约束预测误差至多delta，但抽象原始集合及其保守收紧均排除a。即使 delta 趋于0，采用该集合的最优值损失仍为1。

因此在真实序列化、Hamilton 配额、模态停止条件与 codec 输出上，必须重新计算硬约束。已有 index3 的实际 Torch policy forward 在 Hamilton16 情形有一个 video margin 为负，正是一个现有证据中的可行性失败；这里的定理没有将该样本改判为成功，也没有重新执行旧实验。

## 7. 时间细化与实现所需的信息

令均匀步长 h=T/K，误差界为固定有限T上的一致界，且 profile、共同效用区间和需要的 Lipschitz 常数受控。即使 beta>0，由于每步 rho_h=1/(1+h beta) 趋于1，逐步固定的转移误差 epsilon 会在(7)中累计为 O(epsilon/h)。因此不能在加密时间网格时仍把每步建模误差视为一个不变的全程小量。

若希望这一部分总体误差为 O(h^nu)，充分条件为逐步转移误差 epsilon_k=O(h^(1+nu))、rate误差 delta_k=O(h^nu)，同时终端误差也为 O(h^nu)。Wasserstein版本还需要价值 Lipschitz 常数在网格细化时一致有界。上述是足够的误差预算，不声称是所有问题必要的最优速率。

落地时，初值应附带可核查的 encoder 版本与输入处理合同，训练数据需要包含行动后的反馈、生成进度及剩余资源。当前四个768维预计算特征与原始文字、波形、像素和视频的 encoder 联合训练是不同的实验条件。后续训练桥应在同一个模型参数下连接 policy、latent dynamics、四个输出头与递归 NDU，保留真实 checkpoint 序列化、codec、硬质量和 held-out 检查。它们分别检验计算链与样本行为；此稿的条件性证明规定它们还没有自动证明哪些全域条件。

## 8. 本稿状态与来源

这是 ROOT 在本次任务中给出的条件性推导，推导对象是当前使用的均值—方差 certainty equivalent 与隐式立方 NDU 递归。结论由第2节算子估计和逐层归纳得到；没有使用现有数值结果来替代证明。首次写入时尚未经过独立数学审阅，尚未新增科学执行。原实验值和原 UNKNOWN 作业状态保持原证据。

后续独立静态审阅报告 Git 9ad9df9769168eb0dfa2a7c391ae18971d1c7533 完整复核了本稿的TV常数、Wasserstein方差界、价值归纳、2E策略损失与硬约束反例，未发现这些推导的阻塞性错误。伴随Q16稿的叶子误差方向与路径深度限定已按该报告修订；这一审阅不是实验或全域native验证。
