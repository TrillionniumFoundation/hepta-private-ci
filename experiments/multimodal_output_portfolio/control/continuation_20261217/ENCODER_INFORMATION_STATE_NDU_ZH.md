# Encoder 作为 forward 初值：控制充分性与风险分布

2026-12-17，America/New_York。这是新增数学推导，不是已训练多模态 encoder 的实验结果。项目依据为 main 8e49e8b6d8ce994d898e19e336b2aa9c6884374c 的 NDU_FBSDE_SPEC（d7ecc62df03eb1cf9456787b5cc7d916c414b258）、recursive.rs（e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d）及 canonical NDU f44cdee08c20f5883f1bd8588245f11301326dd5 的 NF 定义。下文先讨论固定正风险系数的货币效用子类，再单列一般离散递归。

## 1. 初值结构

输入 x 包含文字、声音、图片、视频及输出要求。可以定义
\[
c=E_\phi(x),\quad X_0=I_\phi(c,\xi),\quad
X_{k+1}=F_\theta(X_k,c,a_k,\epsilon_{k+1}),
\]
再以联合 decoder 生成输出组合。可以把 c 并入 X_0 并在后续状态中保留；若每步仍读取原始 x，却只把 X_k 称为完整控制状态，Markov 描述就缺失信息。

生成初值可以是条件分布。确定初值、满足唯一性条件的确定 ODE 和确定控制，对给定 x 只产生一个输出。随机初值、扩散噪声与随机控制是不同选择，其实际 law 均须进入 NDU。

控制器只能使用动作前的可观察历史 H_k。候选状态
\[
Z_k=e_\phi(H_k)=(c,\ell_k^{T,A,I,V},b_k,t_k,m_k,\beta_k,\chi_k)
\]
包含输入条件、各输出 latent、剩余预算、时间、合法动作与输出要求、未观察状态的 belief、缓存和已提交输出。充分性须由条件 law 验证。相近 embedding 不意味着相同的合法动作、费用、声画时序或可撤销性。

## 2. 精确信息状态

考虑有限 horizon、历史与动作；连续空间还需可测选择等条件。实际增量奖励 r_k 在下一决策前已观察，费用使用同一单位；终端 G 不能提前泄漏给控制器。固定 \(\eta>0\)，令
\[
\mathcal C_\eta(W\mid h)=-\eta^{-1}\log E[e^{-\eta W}\mid h].
\]
对可按状态与时刻拼接的反馈策略类定义
\[
V_H(h)=G(h),\quad V_k(h)=\sup_{p\in\Pi_k(h)}
-\eta^{-1}\log\sum_a p_a
E[e^{-\eta(r_k+V_{k+1}(H_{k+1}))}\mid h,a].
\tag{1}
\]
STOP 转入吸收终端，预算进入状态及可行集。若 G 对终端决策信息仍不可测，应把终端 partition 定义为 \(E[e^{-\eta G}\mid H_H]\)，不能让 actor 预知 realized G。

**命题 1。** 以下条件保证 \(V_k(h)=v_k(e_\phi(h))\)，并存在只依赖 Z_k 的最优可行反馈策略。

1. 同一 z 的历史具有同一非空紧致可行概率集合 \(\Pi_k(h)=\bar\Pi_k(z)\)。
2. 每个合法动作的联合 law 满足
   \[
   \mathcal L(r_k,Z_{k+1}\mid H_k=h,A_k=a)
   =\bar P_k(\cdot\mid e_\phi(h),a).
   \tag{2}
   \]
   它对比较策略可达的每个 h 成立，不能只对行为数据集平均成立。
3. 终端 G 是 z 的函数；不可测终端版本则要求条件终端 partition 是 z 的函数。
4. 可行反馈策略能拼接，所需指数矩存在。

**证明。** 终端给出归纳起点。下一步价值若为 \(v_{k+1}(Z_{k+1})\)，式 (2) 使每个动作的指数期望只依赖 z。可行集也只依赖 z，故其上确界只依赖 z。有限动作、紧致概率集合与连续目标保证极值存在，逐步取极值即得所需反馈策略。对所有历史倒推，也覆盖完整历史控制类。证毕。

共享 85 参数网络对所有状态输出有联立限制，一般不能任意拼接；命题不证明逐状态最优反馈都可由该网络实现。局部回退和 actor 投影误差仍需单独处理。

## 3. 均值充分而风险价值不充分的反例

JMLR 2022 的信息状态框架对期望累计奖励保留条件期望奖励及下一信息状态 law，并分析近似状态的控制误差 [1]。该目标与式 (1) 不同。

初始历史 h_0、h_1 各概率 1/2，控制器可观察而 encoder 合并。两动作 A、B，下一 latent 均为同一终端符号。表中的质量作为唯一一步的增量 r_0，随后 G=0；因此不是靠漏掉终端 G 的条件来制造反例：

| 历史 | A 的质量 | B 的质量 |
|---|---|---|
| h_0 | 恒为 1/2 | 0、1 各概率 1/2 |
| h_1 | 0、1 各概率 1/2 | 恒为 1/2 |

所有历史—动作的期望质量均为 1/2，下一 latent law 相同。完整历史策略在 h_0 选 A、h_1 选 B，CE 为 1/2。合并 latent 策略必须使用同一动作概率；无论该概率是多少，其全局 partition 都为
\[
\tfrac12e^{-\eta/2}+\tfrac14(1+e^{-\eta})
=e^{-\eta/2}\frac{1+\cosh(\eta/2)}2.
\]
它与完整历史最优 CE 的差恰为
\[
\eta^{-1}\log\frac{1+\cosh(\eta/2)}2>0.
\tag{3}
\]
后端优化再精确也不能恢复被 encoder 丢失的区别。重构误差、均值质量或平均 embedding 对齐单独均不保证风险敏感充分性。若被合并历史分别仅允许 A 和仅允许 B，则不存在共同可行概率，应首先修正状态与可行性。

## 4. 近似编码的全局误差

设 latent 模型为 \(\widehat P_k(dr,dz'\mid z,a)\)。真实历史条件 law 推送到 (r,z') 后，与模型的 total variation 距离至多 \(\delta_k\)，采用 \(\sup_B|P(B)-Q(B)|\) 约定。此界须对所有相关历史和合法动作成立，动作集合精确保留，终端价值误差至多 \(\varepsilon_H\)。每步所比较的
\[
W_k=r+\widehat v_{k+1}(z')
\]
在真实和模型 support 上具有共同确定范围宽度 \(D_k\)。范围须同时覆盖模型最优值和被评价的 latent 策略，不能事后只取一条样本轨迹的范围。

定义
\[
\kappa_\eta(\delta,D)=\eta^{-1}\log[1+\delta(e^{\eta D}-1)],\quad
E_H=\varepsilon_H,\quad E_k=E_{k+1}+\kappa_\eta(\delta_k,D_k).
\tag{4}
\]
**命题 2。** 真实完整历史最优值与 latent 最优值相差至多 E_k；任一固定 latent 策略提升到真实历史后的评价误差也至多 E_k。

**证明。** 同一 law 上 \(\|U-W\|_\infty\le e\) 时，两指数期望比在 \([e^{-\eta e},e^{\eta e}]\)，故 CE 相差至多 e。两个 TV 相差 \(\delta\) 的 law 对正函数 \(f=e^{-\eta W}\) 的均值差至多 \(\delta(\max f-\min f)\)。均值都至少为 \(\min f\)，故比值至多 \(1+\delta(e^{\eta D}-1)\)，反向同理。相同动作概率的混合不增大 TV。将 continuation 的归纳误差与 law 误差相加，再使用相同集合上 \(|\sup F-\sup\widehat F|\le\sup|F-\widehat F|\)，得到式 (4)。固定策略省去上确界即可。证毕。

若 latent 求解器每步 Bellman 选择误差至多 \(\tau_k\)，其策略 \(\widehat\pi\) 满足
\[
V_0^*(h)-V_0^{\widehat\pi}(h)\le2E_0+\sum_{k=0}^{H-1}\tau_k.
\tag{5}
\]
三项分别为模型最优值误差、模型内求解误差、固定策略评价误差。每步非扩张性来自固定 \(\eta\) 的 CE；一般 y-dependent NDU 不自动具备它。

这是条件界。TT 的 16 prompt 区间结果不提供现实 encoder 的 \(\delta_k\)，也不覆盖所有可达状态。连续 feature 的离散近似可能与真实 law 互相奇异，TV 可为 1；小 feature MSE 不推出小 TV。

若 W 对共同度量为 L-Lipschitz、范围宽度 D，Wasserstein-1 距离具有确定上界 w，则另有
\[
|\mathcal C_\eta^P(W)-\mathcal C_\eta^Q(W)|
\le\eta^{-1}\log(1+\eta L e^{\eta D}w).
\tag{6}
\]
证明用 \(e^{-\eta W}\) 的 Lipschitz 常数 \(\eta L e^{-\eta\inf W}\)，再除以均值下界。必须提供实际 L、w 与共同范围；未约束 critic 不自动提供这些量。若直接有耦合下逐点 \(|W-\widehat W|\le e\)，则 CE 差≤e 已足够。

## 5. 未观察的历史费用

若累计已实现奖励 C_k 未被观察，而目标为
\[
E[e^{-\eta(C_k+R_{\mathrm{future}})}\mid H_k],
\]
普通 posterior \(P(S_k\mid H_k)\) 一般不足。对应的未归一化风险权重为
\[
\nu_k(ds)=E[e^{-\eta C_k}\mathbf1_{\{S_k\in ds\}}\mid H_k].
\]
未来条件 law 对 S_k 充分时，目标是未来 partition 对 \(\nu_k\) 的积分。已观察 C_k 可作为已知乘数提出，未观察 C_k 不能无理由删除。这里没有构造一般风险加权滤波器。

实际推理计算费应直接记录 token/算子/解码成本与预算余量，避免人为隐藏历史。质量标签和未来输出不得提前进入 actor。

## 6. 训练与推理接口

| 部件 | 必须学习或保留的对象 | 直接证据 |
|---|---|---|
| encoder | 输入要求、时序与控制相关差异；递归更新状态 | 历史碰撞对上的动作条件未来分布、质量及费用 |
| forward | 给定状态/动作的联合下一状态、增量费、输出 law | 固定输入/动作轨迹、范围与偏差分析 |
| NDU critic | 同一目标及同一 continuation policy 的条件值 | 独立外部质量、预算计量和未泄漏的 held-out 状态 |
| portfolio controller | 合法概率或控制强度、STOP、输出要求 | 可行性、局部优化误差、未覆盖状态回退 |
| joint decoder | 与输入相符的文字/声画输出及跨模态一致性 | 真实 decoder 输出、分模态质量与联合要求 |

可先固定 forward 与终端质量，学习状态、critic 和 controller，再解冻 encoder 或生成器并更新 law 与误差分析。encoder 改变会使旧 critic 的状态含义和转移 law 改变，不能沿用旧版状态回执声称新模型仍满足同一 E_0。

固定 \(\eta\) 下可以用多个 continuation 测试函数的条件 Laplace 量辅助训练；只拟合当前单个 critic 的一个标量，不保证其他 continuation、动作及更新后的策略仍充分。分布模型、耦合或函数类 IPM 需要明确函数类与数据支持，训练 loss 不自动等于式 (4) 的统一界。

输出组合可含资源分配、候选保留/撤回、跨模态通信和联合生成控制。必需输出的完成要求及一致性须进入可行集或固定外部终端评价。若仅奖励容易的模态，最优解可能省略其他模态；求解器不能自行纠正这个目标定义。

## 7. 一般离散递归 driver

若明确采用
\[
(\mathcal T_k^p v)(h)=\sum_a p_a
E[\Phi_k(h,a,r_k,v(H_{k+1}))\mid h,a],\quad
\Phi_k=y+\Delta_k g_k(h,a,r,y),
\]
编码还须保留整个相关 continuation 区间上的 driver，而非某个已算出的值。假设真实与模型 \(\Phi\) 的统一误差≤\(\epsilon_k^\Phi\)，y-Lipschitz 常数≤L_k，所比较模型 \(\Phi\) 的范围宽度≤S_k，联合 law TV≤\(\delta_k\)，则
\[
E_k\le L_kE_{k+1}+\epsilon_k^\Phi+S_k\delta_k.
\tag{7}
\]
证明分别使用 continuation 的 Lipschitz 界、driver 的统一误差以及 \(|E_Pf-E_Qf|\le S_k\delta_k\)，再取相同可行集上的上确界。可微情形 \(L_k\le1+\Delta_k\sup|g_y|\)；比较/单调性还要求适当的 \(1+\Delta_k g_y\ge0\)。不能直接套用第 4 节的 CE 非扩张性。

新两阶段 reference 使用固定 y-dependent driver、完整反向 adjoint 与漏 g_y 对照，验证其有限离散合同。含 Z、控制相关扩散或路径依赖的 canonical BSDE 还需保留 martingale/noise 条件结构；式 (7) 没有证明那些扩展或连续极限。

## 8. HIA 与剩余事项

HIA 可以固定 encoder 版本、状态布局、合法 mask、预算算术、选择器返回字、随机数与回退契约。输入版本、预算和输出要求应作为显式字段；字段缺失时字节码验证器无法猜出其语义。

已有 rational native selector 与 TT 请求消费解决下游整数选择行为。它们不证明 learned embedding 满足式 (2)，不估计现实输入的 \(\delta_k\)，也不实现完整声画 decoder。内存、算术和调用边界的保证帮助可靠执行已定义控制；语义充分性仍需要 encoder、环境与外部评价证据。

本推导闭合初值建模的条件、均值状态不足反例、状态误差到 entropic 损失的条件界、一般离散递归的独立误差式。仍待实际闭合：四模态 encoder/forward/decoder 同版本连通，真实 joint-quality/成本，支持内统一误差或可靠替代保证，全可达反馈策略与共享参数可表达性，以及真实模型的训练和推理收益。

## 参考文献

[1] Jayakumar Subramanian, Amit Sinha, Raihan Seraj, Aditya Mahajan. Approximate Information State for Approximate Planning and Reinforcement Learning in Partially Observed Systems. Journal of Machine Learning Research 23(12):1–83, 2022. https://www.jmlr.org/papers/v23/20-1165.html 。实读其有限期望奖励目标与 Definition 3 的 P1/P2。式 (1)–(7) 是本文针对所声明目标的推导，不把这些风险敏感结论归给该论文。
