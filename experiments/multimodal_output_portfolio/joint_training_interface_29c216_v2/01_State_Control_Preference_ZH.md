# 同任务 NDU 下的联合训练接口：状态、控制、效用与完整梯度

## 0. 本文结论、对象与证据等级

可执行的联合训练问题应是：**在固定、已校准的偏好与真实费用下，让 encoder 和 generator 改变可达状态与输出，让 actor 选择可行计算，并以同一个 NDU 递归评价训练和推理；外部硬质量另设可验收约束。** 不能把效用数值自身的可学习平移、critic 的任意高估、未实际执行的低 gain 或旧缓存，当成生成能力改善。

本文是新理论与接口设计。全部公式在各自明确条件下推导；没有运行新 forward、gradient、FD、DP、ODE、interval、native、H 或模型，也没有修改已有实验。本文所称“证明”指条件数学命题，不指已有 F64 程序满足了其所有条件。

记号：S 是生成与信息状态，B 是剩余资源，t 是时钟，u 是当前控制；θ 为生成/转移参数，φ 为 encoder 参数，ω 为 actor 参数，ψ 为近似价值 critic 参数，ν 为外部固定的偏好参数。布朗运动维数记 d_W，状态连续部分维数记 d_S。原项目中某些函数也使用 psi 表示 state→偏好映射；本文将这种映射写为 Ψ_ν，以免与可训练价值 critic V_ψ 混同。

两个原始研究来源只提供结构背景：Merton 的消费—投资模型说明应同时写明受控状态、预算与协方差；Duffie–Epstein 的递归效用与经典验证说明价值方程必须满足可容许控制、正则性和反馈解条件。本文对神经生成、离散 codec、费用账本和硬质量的扩展均在下文独立推导，不称这些论文已证明当前程序。[P1][P2]

### 当前事实

下列是已保存值或状态，不是本次重新求值。[E1–E6]

| 实际对象 | 已保存事实 | 可以下的结论 |
|---|---|---|
| Portable raw-aware，第 16 步评价 | NDU 0.6682451343778014；hard-net CE 0.6985004442076028 | 相对 coarse 有改善，仍未达到固定 schedule 或初始硬净质量 |
| 同任务固定单步 [0] | NDU 0.6683224854354548；hard-net CE 0.7100099048520861 | 训练侧选定的原对照；没有 actor 调用，成本须分列 |
| Portable 共同初始 | NDU 0.6622040096629855；hard-net CE 0.7221411175816889 | NDU 上升不推出硬质量上升 |
| Joint raw-gain 原实际 | 保存请求 gain.target_free_probe.request 时触发 typed-node 字节门；receipt passed=false | 失败前缀已保留；不能把目标函数/反向链记成全部实际通过 |
| H2 原实际 | math passed=true、两方向 FD 检查通过；独立读回 1800 秒后 SIGKILL，readback_result=null，outer 失败 | 数学子进程成功与完整独立验收分开；它仍是 target-free probe，非质量训练 |
| Q13 R7 保存数据全读 | 21,201 检查；24 批；candidate 与 baseline 各 4,512 整数字、3,760 组成边、792 跨批边；92 分页与 4 Git 完整 artifact | 有限整数片段的完整 join；没有新增服务/原生计算，也没有浮点整模型或性能结论 |

Q13 原结果保留 all_artifact_historical_pages_reaudited=false 和 performance_claim=false。这里的 4,512 是每套 candidate/baseline 的总字数，不是每批都有 4,512 字。Portable 的 48 行评价已经曝光，今后不能继续称 untouched。完整来源、SHA 与本次读取范围在 SOURCES.json 和 OBSERVED_STATUS.json；已有大归档完整验收继承相应 root/peer 收据，本次未重跑全归档 reader。

## 1. Encoder 初态必须对控制问题充分

### 1.1 从历史到可决策状态

设 H_t 为已公开观测与过去执行的完整历史。合理初态/运行态至少区分：

\[
 S_t=(z_t,\ R_t,\ O_t,\ K_t,\ \iota_t,\ \mathfrak b_t,\
       M_t,\ C^{\rm sunk}_t,\ N_t),
 \qquad X_t=(t,S_t,B_t).
 \tag{1}
\]

这里 z 是内部物理/latent 状态，R 是各模态尚未丢失的 raw/logit，O 是已激活/已发出的 output，K 是带 owner/输入身份的 cache，ι 是 owner、encoder、codec、law、偏好及 source 版本身份；\(\mathfrak b\) 是关于任务未知量的 belief 或足够统计量，M 是可见/缺失/允许动作 mask，C_sunk 是已付且不得重扣的费用账，N 是已用动作、tick 和事件计数。B 可以是多资源向量；式(1)将它单列以显式导出预算项。

并非每个字段都应塞进一个连续神经向量。owner hash、codec 版本、mask、账本和 RNG/法则身份可以是不可微的严格元数据。关键是**不能删除会改变可行控制、转移、终端质量或费用的区别**。同一 raw 可以有不同预算；同一激活输出可以掩盖不同 raw；同一 embedding 可以来自不同 encoder 或不同可见范围。

一种精确充分性条件是：若两个可达历史具有相同压缩态 E_φ(H)，则对每个共同可行控制 u：

1. 两者的可行动作集合相同；
2. 下一压缩态、真实费用、持续时间、观测与事件/reset 的联合条件 law 相同；
3. Stop/终端质量和约束的条件 law 相同；
4. 以后仍能根据该状态构造同样的可容许策略与拼接。

有限时域中由后向归纳即可证明，满足这些条件的历史具有相同最优递归值：终端相同；若下一层值只依赖压缩态，则共同联合 law 和共同聚合器使本层每个 Q 相同，最后对相同行动集合取同一 max/CE。只验证一步预测均值、重建误差或 transition 不足以得到这个结论。

### 1.2 操作充分性与任务信息充分性分开

保留 full400、raw、cache、mask、owner、budget 和 time，可以使已实现程序下一步的计算有完整操作状态；这不证明它对真实目标的条件分布充分。Critic 的 22 个 feature 或 encoder 的固定长度 embedding 均不能靠维数、万能逼近口号或训练损失低来保证充分性。

内部 refinement 消耗计算、改变表示，但若没有新的外部观测，就没有获得新的目标信息。可以把已有信息解码得更好，不能把这个过程描述成“读取了新证据”。如果需要真实观测行动，观测 law、价格、可访问字段和 belief 更新必须是明确接口。

当 φ 更新时，旧 embedding/cache 不能继续以“相同输入”冒充新 E_φ 的返回。需重新前向并保存实际 tape，或者明确整个实验固定 encoder；从保存的旧 embedding 不能补造 encoder 梯度。

## 2. 固定参数下的连续受控模型与条件 HJB

### 2.1 模型与可容许性

先固定 θ、φ、ν，定义价值问题；训练这些参数是外层问题。在有限 T 上，对渐进可测控制 u_t，写

\[
 dS_t=b_\theta(t,S_t,B_t,u_t)\,dt+
       \Gamma_\theta(t,S_t,B_t,u_t)\,dW_t,\qquad
 dB_t=-c_\theta(t,S_t,B_t,u_t)\,dt.
 \tag{2}
\]

c 是实际资源消耗率，要求非负且 B≥0；可行集 \(K(t,S,B)\) 包含 mask、剩余资源、输出支持及停机要求。资源耗尽时没有凭空可行的继续动作。费用若是现金效用扣减，另写 k_cash 或 r_net；资源约束的影子价值与现金扣费不是同一个数。

给定固定终端 G 与 driver f_ν，递归值满足

\[
 dY_t=-f_\nu(t,S_t,B_t,u_t,Y_t,Z_t)\,dt+Z_t\,dW_t,\qquad
 Y_T=G(S_T,B_T).
 \tag{3}
\]

为使用下面的经典论证，至少明确：有限 T、通常条件的 Brownian 过滤；适应且可测的系数；对 S/B 的统一 Lipschitz/线性增长足以保证每个可容许控制下 SDE 唯一；有界终端或足够平方可积；标量 BSDE 在相关域唯一且可比较；局部 martingale 可积成为真 martingale。一个便于直接使用的充分组是有界数据和 f 对 (Y,Z) 统一 Lipschitz。若采用非负系数的 −βY−κY³，则需先以有界终端、确定性 barrier 与 Y 截断建立有界解，再在该盒内应用 Lipschitz/比较；不能直接宣称三次项全域 Lipschitz。

动作集紧、Hamiltonian 连续可以给点态 argmax 存在，但**仍需**可测选择以及该反馈闭环 SDE 的可解性。训练共享神经策略类通常不是任意逐点可拼接的控制类，不能把全控制空间的最优性自动归给某个网络。

### 2.2 从 Itô 推出方程

若存在足够光滑的候选 V(t,s,B)，则 Itô 公式给出

\[
 dV=\left[V_t+b_\theta\!\cdot V_s-c_\theta V_B
 +\frac12\operatorname{Tr}(\Gamma_\theta\Gamma_\theta^\top V_{ss})\right]dt
 +(\Gamma_\theta^\top V_s)\!\cdot dW .
 \tag{4}
\]

B 没有扩散，因此此模型没有 V_BB 或 S/B 二阶交叉项；若真实预算或价格本身带随机扩散，必须扩充联合协方差，而不是沿用式(4)。

与(3)匹配，得到条件经典 HJB：

\[
 0=V_t+\sup_{u\in K(t,s,B)}
 \left\{b_\theta\!\cdot V_s-c_\theta V_B+
 \tfrac12\operatorname{Tr}(\Gamma_\theta\Gamma_\theta^\top V_{ss})
 +f_\nu(t,s,B,u,V,\Gamma_\theta^\top V_s)\right\},
 \quad V(T,s,B)=G(s,B).
 \tag{5}
\]

这是给定 smooth V 时的验证接口；本文未证明一般 DPP、黏性解唯一性或硬 codec 具有此正则性。

### 2.3 上界与可取等号

令 H^u(V) 表示大括号内表达式，\(\delta_t=\sup_uH^u(V)-H^{u_t}(V)\ge0\)。
沿任意可容许 u，\(\bar Y_t=V(t,S_t,B_t)\)、\(\bar Z_t=\Gamma^\top V_s\) 满足

\[
 d\bar Y_t=-[f_\nu(t,S_t,B_t,u_t,\bar Y_t,\bar Z_t)+\delta_t]dt+
 \bar Z_t\,dW_t .
 \tag{6}
\]

与同状态、同终端的(3)比较，标量 BSDE 比较给 \(\bar Y_t\ge Y_t^u\)。若一个可测 argmax 反馈真正可容许、闭环解存在，则 δ=0，唯一性给等号。因此 V 是该控制类的值。这也说明 approximate actor 留下的 deficit 不能凭一句 envelope theorem 消失。

对于神经策略 π_ω，\(Y^{\pi_\omega}\le V^\theta\)；即使精确求出 V，也没有证明外层 θ、φ 或共享 ω 的全局最优。Duffie–Epstein 的经典验证同样明确要求平滑候选、可测最优反馈和反馈 SDE 解；本文没有从该背景引用中省掉这些条件。[P2]

## 3. 连续 portfolio 的噪声语义与真实成本

### 3.1 独立 clock

若模态 m 的单位 operational time 协方差为 \(A_m=\sigma_m\sigma_m^\top\)，独立 Brownian clock 以非负 rate r_m 运行，则

\[
 dS=\sum_m r_m b_m\,dt+\sum_m\sqrt{r_m}\sigma_m\,dW^m,\qquad
 \Gamma\Gamma^\top=\sum_m r_m A_m .
 \tag{7}
\]

其协方差对 rate 线性。将 r 误当 noise amplitude 会改变 law。

### 3.2 共享 amplitude

若所有模态受同一个 W 驱动，且 amplitude 为 a_m，则

\[
 \Gamma=\sum_m a_m\sigma_m,\qquad
 \Gamma\Gamma^\top=\sum_m a_m^2 A_m+
 \sum_{m\ne n}a_ma_n\sigma_m\sigma_n^\top .
 \tag{8}
\]

交叉项不能删除。以 r 作为 amplitude 时就是 a_m=r_m；以 sqrt(r_m) 作为 amplitude 时，交叉项为 sqrt(r_m r_n)。对相关但不完全相同的噪声，需显式给相关矩阵。输入的噪声维数与坐标、旋转语义亦须固定。

Merton 1971 的 portfolio 问题有明示的 wealth 动态和资产回报协方差；这里可借鉴“状态—控制—协方差—预算—效用”的结构，不能将任意 neural gain 解释成金融权重、用独立 clock 公式替换共享噪声，或借用其内点最优结论。[P1]

### 3.3 当前 gain 不是算力 allocation

已封 JointStepPrimitive.forward 在读取每个 gain 之前已预留完整工作，并对 range(4) 四个模态全部调用真实 candidate。即使 gain=0，候选、指数、混合与激活算术仍执行；仅写回保留旧字。故当前 gain 控制“采用多少已算出的 raw 更新”，**没有控制是否计算该 candidate**。[E5]

真实的 compute allocation 必须让执行路径在零预算/零分配时合法跳过工作，并同时保存：跳过的理由、实际未调用计数、fallback 状态、资源扣账、law/支持改变及对应梯度规则。若候选已经计算出来，就不能仅按 gain 的小数值少记费用。规范化单价、实测 CPU/墙钟/峰值内存、实际调用数、存储与读回开销应分开报告；本次没有重新标定硬件成本。

## 4. 为什么不能把偏好与生成能力一起自由最大化

固定终端 G、有限 T>0、β>0，取 driver

\[
 f_a(t,Y)=r_t+a-\beta Y,
 \tag{9}
\]

其中 r_t 可积且与 a 无关，a 是允许任意增大的可训练标量。对(3)乘积分因子 \(e^{-\beta t}\)，得到

\[
 d(e^{-\beta t}Y_t)=-e^{-\beta t}(r_t+a)\,dt+
 e^{-\beta t}Z_t\,dW_t.
\]

取条件期望并用终端条件：

\[
 Y_0=e^{-\beta T}\mathbb E G+
 \mathbb E\!\int_0^T e^{-\beta t}r_t\,dt+
 a\frac{1-e^{-\beta T}}{\beta}\ \longrightarrow\ +\infty .
 \tag{10}
\]

若 r、G 确定，去掉期望即为题设形式；β=0 时最后一项为 aT，仍退化。状态、输出和质量完全没改变。将 a 限在紧区间只把退化变成“永远选上边界”，不是解决可辨识性。

因此参数应按职责区分：

| 参数 | 职责 | 合法更新依据 |
|---|---|---|
| ν | 偏好、η、risk、耗散、质量尺度及费用位置 | 外部任务规范或独立校准；同一次候选比较固定 |
| ψ | 价值/条件分布 critic | 对同 ν、同费用的真实/认证返回拟合，预测不得直接当接受证据 |
| ω | 动作/停止/分配 actor | 同 NDU 的 policy/value 全链，或明确近似且保留残差 |
| θ | generator、受控转移和可声明学习的 readout | 实际 successor/raw/output 与完整 child Q 导数 |
| φ | encoder/输入表示 | 实际初态与后续观测编码的反传；更新后 cache 重新生成 |

固定 Ψ_ν 的权重不等于固定所有节点的 ρ/κ/A：如果 Ψ_ν(S) 随状态变化，改变 θ/φ 会改变偏好系数，必须把状态链算入，而且这就是预声明的 state-dependent 目标。若不想让生成状态改变偏好，应使用外生固定系数或来自不受策略操纵的观测。价值 critic ψ 更不能通过提高预测值代替真实 J。

Critic 的辅助拟合可以作为独立训练步骤。若将 −λ·critic_loss 直接加到 actor/generator 的目标，就应明示这是新的多目标损失，不能仍称数值上完全同一个 NDU。

