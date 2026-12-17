# 学习风险后验、critic 与动作选择误差的控制损失界

## 1. 结论和比较对象

本补遗把 risk_sensitive_belief 中的精确信息状态推进到近似滤波器。固定联合模型、奖励、decoder、风险日程和计算费用后，只要对实际部署历史上的滤波误差、最优动作值 critic 误差及动作选择残差有相应界，就能得到完整轨迹根 CE 的策略 regret 界。

核心结果是

\[
A_k^*(h)\le
\min\!\left\{L_k,\,
 2L_k\,{\rm TV}(u_k,\widehat u_k)+2e_k(h)+\varepsilon_k(h)\right\}
=:D_k(h),
\]
\[
0\le Z^q_0-Z^*_0
 =E_q\sum_{k<H}m_k A_k^*(\mathcal H_k)
 \le E_q\sum_{k<H}m_kD_k(\mathcal H_k),
\]
\[
0\le V^*_0-V^q_0
 \le \eta_0^{-1}\log\!\left(1+B/Z^*_0\right)
 \le \eta_0^{-1}\log\!\left(1+B/\underline Z_0\right).
\tag{1}
\]

其中 \(B\) 是中间加权误差和的上界，\(L_k\) 是完整剩余轨迹指数回报的幅宽。公式使用新策略 \(q\) 的真实物理历史分布，且不要求 \(q\) 只依赖精确风险后验。

比较对象 \(V^*\) 是完整、可按信息状态拼接的 observation-admissible 策略类的最优值。它不是任意共享神经参数子类的 Bellman 最优值。本文件不声称已有网络、critic 或多模态 encoder 已满足这些统一误差前提。

本文件只有推导和解析手算边界，没有新增 oracle 执行、随机抽样、训练或科学试验。先前四组有限运行见同目录 README 和 RUN_01_ZH.md。

## 2. 固定模型和共同策略类

沿用同目录 README 的有限时域 \(H\)、隐藏 Markov 状态 \(X_k\)、可观测状态 \(C_k\) 和观察历史 \(\mathcal H_k\)。给定隐藏状态、可观测状态和动作后，联合核为

\[
Q_{k,a,c}(dx',dr,dy\mid x)
 =q_{k,a,c}(dx',dr,y\mid x)\lambda(dy).
\tag{2}
\]

阶段奖励、下一状态及观察可以相关；证明不会把这个联合期望拆成独立因子。\(X_k,C_k\) 必须包含决定未来条件 law 的全部必要状态。未建模的历史依赖属于另外的状态充分性或模型误差。

固定 \(\eta_0>0\)、\(\gamma_0=1\)、\(\gamma_{k+1}=\gamma_k\beta_k\)、\(\eta_k=\eta_0\gamma_k\)，其中 \(\beta_k>0\) 预先固定。根目标为

\[
T=\sum_{k<H}\gamma_kR_k+\gamma_HG(X_H,C_H),\qquad
Z^\pi_0=E_\pi[e^{-\eta_0T}],\qquad V^\pi_0=-\eta_0^{-1}\log Z^\pi_0.
\]

STOP 按前文作吸收扩展：若在 \(\tau<H\) 终止，则终端质量和 decoder 费在 \(\gamma_\tau\) 时点计入对应阶段支付，以后奖励及扩展的 \(G_H\) 为零；若到 \(H\) 才终止，终端项只支付一次。下文阶段范围必须包含这些提前终端支付，不能只用 refine 成本范围。强制终止不虚构 policy 调用或其费用。

当前 root 的真实先验固定，\(u_0=b_0\)、\(m_0=1\)。初始化 encoder 对该后验的近似误差计入 \(k=0\)；不改变真实起始分布。若从已经发生隐藏成本的历史开始，则共同的正 \(m_0\) 乘两个 partition，CE regret 中该共同因子抵消。

每个 \(k,c\) 有同一个非空、有限、可测合法动作集合 \(\mathcal A_k(c)\)。比较 \(u\) 与 \(\widehat u\) 时，不改变这个集合或未来历史的可行定义。未来策略树对所有可能观察历史都有合法扩展，包括某个当前后验下零概率的历史；它们不能访问模拟器的隐藏 \(X\)。

使用与前文相同的可测选择和观察后可拼接条件，使完整历史策略类与信息状态 Bellman 相容。若仅允许一组共享神经参数、某个后验相关动作支持或只在训练数据历史上定义的控制器，则不能直接替换成这里的共同策略类。

这里 encoder 有两种不同角色。仅输出后验表示的 encoder 可以作为近似 filter 或 policy 内部模块；若 encoder 同时改变实际 Hepta 的 \(g,b,\mu,\sigma,t\)、物理转移或 decoder，则比较的环境已经改变，不能只把变化归入下面的滤波误差。

## 3. 最优 partition 对风险后验的 TV 稳定性

### 3.1 固定未来策略树的线性表示

对一个固定 \(k,c\) 和可行未来观察策略树 \(\rho\)，定义

\[
f_{k,\rho,c}(x)=E^\rho_{X_k=x,C_k=c}
 \exp\!\left[-\sum_{j=k}^{H-1}\eta_jR_j-\eta_HG(X_H,C_H)\right].
\tag{3}
\]

树 \(\rho\) 的全部未来观察决策已经作为函数固定；它不随着本次比较的输入后验改变。令 \(\mathcal P_k(c)\) 为共同的可行树集合，\(\mathcal P_k(c,a)\) 为首动作固定为 \(a\) 的子集合。

若全后续轨迹具有共同有界奖励
\(R_j\in[\underline r_j,\overline r_j]\)、\(G\in[\underline g,\overline g]\)，则

\[
\underline Z_k=
 e^{-\sum_{j=k}^{H-1}\eta_j\overline r_j-\eta_H\overline g},
\qquad
\overline Z_k=
 e^{-\sum_{j=k}^{H-1}\eta_j\underline r_j-\eta_H\underline g},
\qquad L_k=\overline Z_k-\underline Z_k.
\tag{4}
\]

所以所有 \(x,\rho,c\) 上 \(f_{k,\rho,c}(x)\in[\underline Z_k,\overline Z_k]\)。也可以使用另行证明的更紧共同 suffix 范围；关键是不能只用某一条已观察路径的范围代替全可行轨迹范围。

由于根目标是完整轨迹的指数期望，固定树的条件 partition 为
\(\langle u,f_{k,\rho,c}\rangle\)。因此

\[
Z^*_k(u,c)=\inf_{\rho\in\mathcal P_k(c)}
 \langle u,f_{k,\rho,c}\rangle,
\qquad
K^*_k(u,c,a)=\inf_{\rho\in\mathcal P_k(c,a)}
 \langle u,f_{k,\rho,c}\rangle.
\tag{5}
\]

被选择的最优树可以依赖 \(u\)；式 (5) 取 inf 的整套树集合本身保持不变。联合随机奖励不影响这个线性表示，因为 (3) 已对完整联合 law 积分。

### 3.2 TV Lipschitz 定理

采用 \({\rm TV}(u,v)=\sup_A|u(A)-v(A)|\) 的约定。对任意 \(f\in[\ell,U]\)，常数部分积分为零，故

\[
|\langle u-v,f\rangle|\le(U-\ell){\rm TV}(u,v).
\]

将该不等式用于 (3)，再用
\(|\inf_i a_i-\inf_i b_i|\le\sup_i|a_i-b_i|\)，得到

\[
|Z^*_k(u,c)-Z^*_k(v,c)|\le L_k{\rm TV}(u,v),
\]
\[
|K^*_k(u,c,a)-K^*_k(v,c,a)|\le L_k{\rm TV}(u,v).
\tag{6}
\]

不要求最优树唯一；用任意精度的近优树也能得到同一结论。式 (6) 还表明最优值是后验的凹函数，因为它是线性函数族的下包络。

这一步不能替换为“固定 belief-feedback 网络的值对后验线性”。固定网络仍会在后验变化后选择不同动作，第 10 节给出跳变反例。真正使用的是共同完整策略树族上的 inf。

在前文的风险正核记号下，观察后可拼接给出

\[
K^*_k(u,c,a)=
 \int w_{k,a}(y\mid u)
 Z^*_{k+1}(u'_{a,y},C'_{a,y})\lambda(dy),
\qquad
Z^*_k(u,c)=\min_{a\in\mathcal A_k(c)}K^*_k(u,c,a).
\tag{7}
\]

不能对不封闭的神经子类未经证明交换“选同一组参数”和“每个观察分支分别最优化”。

## 4. 近似 filter、critic 和实际部署动作

实际策略 \(q_k(a\mid h)\) 可以依赖整个可观察历史、近似 filter 的内部记忆及已付费的计算结果。它只需在同一 \(\mathcal A_k(c)\) 上是合法概率分布，不要求只依赖精确 \(u_k\)。

对实际部署历史 \(h\)，令 \(\widehat u_k(h)\) 是有效概率测度，定义

\[
\epsilon^u_k(h)={\rm TV}(u_k(h),\widehat u_k(h)),
\quad
e_k(h)=\max_{a\in\mathcal A_k(c)}
 |\widehat K_k(h,a)-K^*_k(\widehat u_k(h),c,a)|.
\tag{8}
\]

critic 的参照是同一固定环境的最优 suffix 动作值，而不是自动等于某个旧策略的 rollout critic。若使用 \(K^\pi\) 训练 critic，\(K^\pi-K^*\) 的差必须另行进入 \(e_k\)，或改用已有的策略改进和 Bellman residual 定理；不能把抽样误差小当成该最优性差也小。

设实际部署分布满足

\[
\sum_aq_k(a\mid h)\widehat K_k(h,a)
 \le\min_a\widehat K_k(h,a)+\varepsilon_k(h).
\tag{9}
\]

这个残差包括实际投影、随机化、有限求解精度及表示限制的影响。对有限动作，可以从实际输出分布与已计算的 critic 值求出左侧减最小值，不能只记录投影前理想分布的残差。

定义相对完整最优控制器的真实局部残差

\[
A^*_k(h)=
 \sum_aq_k(a\mid h)K^*_k(u_k(h),c,a)-Z^*_k(u_k(h),c)\ge0.
\]

利用 (6) 先把真实后验改成近似后验，两个端点各付 \(L_k\epsilon^u_k\)；再利用 (8) 把真实动作值改成 critic，两个端点各付 \(e_k\)；最后使用 (9)，即得

\[
0\le A^*_k(h)
 \le2L_k\epsilon^u_k(h)+2e_k(h)+\varepsilon_k(h).
\]

又因全部动作值位于 \([\underline Z_k,\overline Z_k]\)，还可取

\[
A^*_k(h)\le
D_k(h):=\min\{L_k,\,2L_k\epsilon^u_k(h)+2e_k(h)+\varepsilon_k(h)\}.
\tag{10}
\]

这些是给定误差事件上的确定性不等式。若误差界由随机数据产生，需要一个覆盖所有实际改变历史及所有合法动作的联合事件。只在旧策略样本、选中的动作或最终挑出的几个点上验证，不足以得到 (10) 的部署版本。同批 adaptive action proposal 可以使用全动作同时区间事件，但不能用 pointwise 事件替代它。

## 5. 任意历史策略的真实质量加权性能差

沿新策略 \(q\) 的真实物理轨迹，仍定义

\[
W_k=e^{-\sum_{j<k}\eta_jR_j},\quad
\nu_k(dx)=E_q[W_k1_{\{X_k\in dx\}}\mid\mathcal H_k],\quad
m_k=\langle\nu_k,1\rangle,\quad u_k=\nu_k/m_k.
\]

令 \(M_k=m_k Z^*_k(u_k,C_k)\)。真实观察条件密度为 \(p_{k,a}(y\mid b_k)\)。由精确滤波更新
\(m_{k+1}=m_k w_{k,a}(Y\mid u_k)/p_{k,a}(Y\mid b_k)\)，可得

\[
E_q[M_{k+1}\mid\mathcal H_k]
 =m_k\sum_aq_k(a\mid\mathcal H_k)K^*_k(u_k,C_k,a)
 =M_k+m_kA^*_k(\mathcal H_k).
\tag{11}
\]

这个条件期望允许 \(q\) 是任意合法 history policy；没有使用 \(q=q(u,c)\) 的假设。

终端精确值为
\(Z_H^*(u,c)=\int u(dx)e^{-\eta_HG(x,c)}\)，所以
\(E_qM_H=Z^q_0\)，而 \(M_0=Z^*_0\)。
对 (11) 求和得到

\[
0\le Z^q_0-Z^*_0
 =E_q\sum_{k<H}m_kA^*_k(\mathcal H_k)
 \le E_q\sum_{k<H}m_kD_k(\mathcal H_k).
\tag{12}
\]

同一个真实终端 \(G\) 被准确支付时，不存在额外终端误差项。近似终端 critic 的影响已进入前面选择动作时的 \(e_k\)。若实际 terminal payoff、decoder 或物理 law 也被更换，这是环境或目标扰动，必须另列，不能继续称固定环境比较。

对确定性统一界
\(\epsilon^u_k\le\bar\epsilon^u_k,\ e_k\le\bar e_k,\ \varepsilon_k\le\bar\varepsilon_k\)，设

\[
\overline m_k=e^{-\sum_{j<k}\eta_j\underline r_j},\qquad
B=\sum_{k<H}\overline m_k
 \min\{L_k,\,2L_k\bar\epsilon^u_k+2\bar e_k+\bar\varepsilon_k\}.
\tag{13}
\]

则 (12) 的右端不超过 \(B\)。这个统一上包络可以保守；若有真正针对新策略风险占用的加权界，应直接用 (12)，不能未经证明改成普通训练分布的平均误差。

## 6. 从 partition 差到 CE regret，以及量纲

因为 \(Z^*_0\ge\underline Z_0>0\)，

\[
V^*_0-V^q_0
 =\frac1{\eta_0}\log\!\left(1+
       \frac{Z^q_0-Z^*_0}{Z^*_0}\right)
 \le\frac1{\eta_0}\log\!\left(1+\frac B{\underline Z_0}\right).
\tag{14}
\]

若根总奖励本身的共同幅宽为 \(\mathcal W\)，还可把右端截为
\(\min\{\mathcal W,\eta_0^{-1}\log(1+B/\underline Z_0)\}\)。
这是对上界取最小值，不是裁剪真实奖励、状态或采样 law。

\(K,Z,L,e,\varepsilon,B\) 都是无量纲的 partition 数值；\(V\) 和 (14) 的结果具有奖励单位。折扣已经进入 \(\eta_j=\eta_0\gamma_j\) 及 \(m_k\)，不能在 (11)–(13) 外再多乘一次 \(\gamma_k\)。

若使用当前时点单位的 CE，可定义
\(V^*_k=-\log Z^*_k/\eta_k\)，但它是风险信息状态的 continuation。它不是把隐藏过去权重删掉后的普通 physical future CE。固定 root、平均 conditional CE 与 joint-root CE 仍遵循同目录 README 的区别，不能通过重新中心化隐式换目标。

在 \(H=0\) 或已强制终止时，没有动作残差，(12) 的和为空，策略 regret 为零。此时用错误后验报告一个错误价值估计，仍是估值误差，不是不存在的动作造成的控制损失。

若 \(\eta_0=0\)，应单独使用均值目标：风险后验退化为普通后验，最优未来 root-discounted 奖励是固定树线性函数族的上包络。其 TV 常数为未来奖励幅宽，局部损失及普通物理占用求和可作同样推导。不能从全部等于 1 的 partition 直接恢复均值最优值。固定不随 \(\eta_0\) 缩小的 partition critic 误差，也不能无条件地穿过 (14) 的 \(1/\eta_0\) 极限；tiny-eta 的数值分支须使用已有显式误差预算。

## 7. 折扣如何影响滤波项

定义根奖励单位下的过去和未来幅宽

\[
\mathcal W^{\rm past}_k=\sum_{j<k}\gamma_j(\overline r_j-\underline r_j),\quad
\mathcal W^{\rm suffix}_k=
 \sum_{j=k}^{H-1}\gamma_j(\overline r_j-\underline r_j)
 +\gamma_H(\overline g-\underline g).
\]

由 (4)、(13) 直接消去奖励位置常数可得

\[
\frac{\overline m_kL_k}{\underline Z_0}
 =e^{\eta_0\mathcal W^{\rm past}_k}
   \left(e^{\eta_0\mathcal W^{\rm suffix}_k}-1\right).
\tag{15}
\]

例如仅有滤波误差、critic 与动作选择精确时，可在 (14) 中使用

\[
\frac B{\underline Z_0}
 \le2\sum_{k<H}\bar\epsilon^u_k
 e^{\eta_0\mathcal W^{\rm past}_k}
 \left(e^{\eta_0\mathcal W^{\rm suffix}_k}-1\right).
\]

若固定 \(0<\beta<1\)、阶段幅宽不超过 \(w\)、终端幅宽不超过 \(g\)、滤波误差统一不超过 \(\epsilon\)，则
\(\mathcal W\le w/(1-\beta)+g\)，且

\[
\sum_{k<H}\mathcal W^{\rm suffix}_k
 =\sum_{j<H}(j+1)\beta^j\Delta r_j+H\beta^H\Delta G
 \le \frac{w}{(1-\beta)^2}+\frac g{1-\beta}.
\]

利用 \(e^x-1\le xe^x\)，得到一个对有限 \(H\) 统一的保守滤波项界

\[
V^*_0-V^q_0
 \le\frac1{\eta_0}\log\!\left[
 1+2\eta_0\epsilon e^{\eta_0\mathcal W}
 \left(\frac{w}{(1-\beta)^2}+\frac g{1-\beta}\right)\right].
\tag{16}
\]

这里仍是“只有滤波误差”的分项结论。critic 和控制残差需要各自的加权可和界；折扣不能自动使任意固定 partition 误差累计有界。无折扣时，奖励总幅宽和相应指数常数可随 \(H\) 增长，本节不承诺统计或计算复杂度一定为多项式。

所有这些是实数范围下的概率不等式，不自动给出全域浮点稳定性。

## 8. 真实观察采样与普通后验的角色

真实物理观察 law 仍由普通后验 \(b_k\) 决定。精确风险 Bellman 使用
\(w(y\mid u)\lambda(dy)\)，因此用真实观察样本估计该积分时需要
\(w(y\mid u)/p(y\mid b)\)。这个比值和新策略占用中的 \(m_k\) 已在 (11) 中出现。

如果要估计 critic 的参照 \(K^*(\widehat u,c,a)\)，则相应正核是
\(w(y\mid\widehat u)\lambda(dy)\)。用实际观察 \(p(y\mid b)\) 估计它还需要绝对连续及相应比值矩条件。精确 \(u\) 的有界前缀奖励 RN 界，不会自动转移给任意近似 \(\widehat u\)。

例如 \(b=u=\delta_0\)、\(\widehat u=(1-\epsilon)\delta_0+\epsilon\delta_1\)，当前奖励为零且观察 \(Y=X\)。尽管 \({\rm TV}(u,\widehat u)=\epsilon\)，实际观察永远不会取 1，而目标正核在 1 上有质量 \(\epsilon\)。小 TV 误差并未保证可以从这些实际观察做无偏重要性采样。

在可用的固定生成模型中，可以另外从声明的目标分布生成未来样本；模型误差与部署策略不可偷看 latent 的合同仍然保留。若直接估计完整物理轨迹的根 partition 或 \(J_\eta\)，已有完整指数回报不能再乘一遍这些信息态换测度因子。

## 9. 共享神经类、训练数据和可验收条件

令 \(\mathcal N\) 是声明的共享神经策略类，\(V^*_{\mathcal N}=\sup_{\pi\in\mathcal N}V^\pi_0\)。对部署的 \(q\in\mathcal N\)，有纯定义分解

\[
V^*_0-V^q_0
 =(V^*_0-V^*_{\mathcal N})+(V^*_{\mathcal N}-V^q_0).
\tag{17}
\]

第一项是表示或策略类约束造成的差距，第二项是该类内的求解距离。它们不是梯度范数或训练 loss 的同义词。

有界 logits、跨历史共享权重、受限 memory 或低维 encoder 可能使 (9) 的残差无法同时在所有历史上为零。(10) 必须使用实际部署分布的残差。不能先在每个状态独立构造理想 argmin，再默认同一个网络能全部实现它。

实际验收至少需要明确：后验估计的概率含义和距离；critic 的目标与全动作误差；实际投影后的动作残差；新策略会访问的历史范围；以及 filter/critic 的真实计算开销是否已进入预算。参数误差、单点 score 梯度或已有一阶接线 gate，不直接提供这些统一控制误差。

若目标是跨 prompt 的平均 conditional CE，可在每个固定 root 上得到相应 regret 界后按声明的 prompt 分布平均。若采用 joint-root CE，则应在那个联合根目标下重新声明共同范围；不能只把不同 prompt 的 partition 比值先平均后套用 (14)。

## 10. 解析手算反例与边界

以下数值只作推导边界，未新增执行或科学试验。

**滤波常数 2 可达。** 单决策两隐藏状态，两个动作的指数 payoff 为
\(f_a=(1,3),f_b=(3,1)\)。
真实 \(u=(3/4,1/4)\)，近似 \(\widehat u=(1/2,1/2)\)，TV 为 \(1/4\)，\(L=2\)。
近似值都为 2，固定 tie-break 选择 b；真实 a、b 值分别为 \(3/2,5/2\)，所以损失恰为
\(1=2L\,{\rm TV}\)，CE regret 在 \(\eta_0=1\) 时为 \(\log(5/3)\)。
把近似后验轻微移到错误一侧可使最优动作唯一，并任意逼近同一系数。

**critic 常数 2 可达。** 真实动作值为 \(1,3/2\)，估计同时为 \(5/4\)，故全动作误差 \(e=1/4\)。错误 tie-break 选择第二动作，真实 partition 损失为 \(1/2=2e\)。只检查选中动作的单侧误差不够。

**固定 belief-feedback 值不一定满足 (6)。** 动作 a 的指数 payoff 恒为 1，b 恒为 4。固定策略在后验第一坐标小于 \(1/2\) 时选 a，否则选 b。两个相距 TV \(1/50\) 的后验 \((49/100,51/100)\)、\((51/100,49/100)\) 使该策略值从 1 跳到 4；完整类最优值却恒为 1。这说明“固定网络/反馈规则”不等于 (3) 中不随被比较后验改变的固定观察树。

**后验相关可行集合会破坏共同树前提。** 若 STOP 恒合法且因子为 2，因子为 1 的动作仅在后验第一坐标大于 \(1/2\) 时合法，上述两个邻近后验的最优值可从 2 跳到 1。不能把这种支持变化藏进仅有 TV 的误差项；固定整数预算和历史动作决定的原 actor mask 不具有这种后验阈值变化。

**物理平均小误差不能替代风险占用误差。** 某历史概率为 \(1/100\)，其已发生指数质量 \(m=100\)，其他历史质量为 1。只在该稀有历史上把 suffix factor 从最优 1 选成 2，则普通平均局部误差为 \(1/100\)，但根 partition 损失为 1。最优及部署 partition 分别为 \(199/100,299/100\)，CE regret 为 \(\log(299/199)\)。统一奖励范围会对 \(m\) 给出上界，但不能把该因子直接删去。

**有限粒子不自动在 TV 中逼近连续后验。** 若真实 \(u\) 无原子，而 \(\widehat u_M\) 支持在有限粒子集 \(A_M\)，则 \(u(A_M)=0,\widehat u_M(A_M)=1\)，所以 TV 恒为 1。粒子数增加本身不提供本定理需要的 TV 收敛率。

最后一条可用更合适的函数类误差处理。设
\(\mathcal F_k(c)=\{f_{k,\rho,c}:\rho\in\mathcal P_k(c)\}\)，定义

\[
d_{\mathcal F_k}(u,v)=
 \sup_{f\in\mathcal F_k(c)}|\langle u-v,f\rangle|.
\]

式 (6) 的证明仍给出最优值和动作值差不超过该 IPM，(10) 中的 \(2L_k{\rm TV}\) 可替换成 \(2d_{\mathcal F_k}\)。若再证明这些完整未来树函数对隐藏状态度量统一 Lipschitz，才可用相应常数乘 Wasserstein 距离；有界 payoff 本身不能推出这个条件。

## 11. 与已有工作的关系

经典风险敏感 POMDP 提供扩展信息状态和正核动态规划框架。[1] 本文使用共同未来策略树表示，证明本仓固定完整轨迹 CE 目标下的后验误差、critic 误差与实际控制残差如何进入 root regret；它没有把一般非线性 NDU 改写成同一个目标。

相关文件：[精确信息状态及四组实际有限验收](README.md)、[固定环境策略改进](../risk_sensitive_policy_improvement/README.md)、[完整轨迹 CE 展平](../trajectory_ce_flattening/README.md)。

[1] Bäuerle, N. and Rieder, U. (2017). Partially Observable Risk-Sensitive Markov Decision Processes. Mathematics of Operations Research 42(4), 1180–1196. [正式 DOI](https://doi.org/10.1287/moor.2016.0844)；[作者预印本](https://arxiv.org/pdf/1504.03530)。
