# 从有限输出控制到连续时间多输出 NDU：有条件的严格桥接
版本 v2；未持久化的修订源码。数学/接口交付，未运行候选、模型、H 或宿主命令。旧稿 f7b9e6e6e21ef4c4c0af8b698d9036ba0a422291 保留；旧实际及判据不变。

## 1. 本文解决什么，什么仍是前件

本文给出一个**固定任务、固定生成器、固定外部效用、有限期限**的控制合同，以及三个可逐步核对的结果：
1. 固定根分布族的期望风险约束，等价于同一物理 law 下的条件预算超级鞅；它说明怎样增广状态，而不是把根部 μ 改成逐节点对手。
2. 完整可观察 Markov/信念状态下，含共享扩散、自然跳、付费输出、first-passage/reset 的递归 BSDE 与 HJB/QVI 的验证定理。
3. 对离散实现的误差传播与接受条件；有限 DAG 是其受限离散实例，但八点 PEN 不是已经建立的 h→0 扩散族。

这不是一般神经参数的全局最优定理。存在有限维充分状态、受控方程适定、比较条件、可行预算域、足够光滑的验证函数/数值一致性，均有明确内容，不能由模型名称或运行成功替代。本文同时给出这些前件不成立时的拒绝边界及下一可实现接口，不把它们填写为已通过。

### 1.1 真实定义及版本

[S1] 固定 NF 内部稿 Definition NDU_def 的基本式为
\[
du_t=h_{\theta_t}(u_t,c_t)dt+\sigma^h_{\theta_t}(u_t,c_t)d\mathcal Z^h_t,\quad
dY_t=-[f_{\theta_t}(c_t,u_t,Y_t)-\lambda\mathcal L(u_t,\theta_t)]dt+
\sigma_t\,d\mathcal Z^V_t,\quad Y_T=0. \tag{1}
\]
基本 driver 依赖 y，**没有 z 参数**。其附录提出 forward 再依赖 Y,Z 的 fully-coupled 扩展；这不能靠解一个给定 forward 的 BSDE 自动取得。其动态一致性证明需要可拼接控制及正确的递归运输；不能把改变 continuation 后的旧 running-driver 路径保持不变来代替证明。这里以唯一 BSDE 的停止 tower 重建该步骤。

[S2] 固定 UPA 内部稿采用 additive running payoff，明确一般连续鞅协方差、可能的正交鞅、额外紧域与已定义 Bellman 前件。它不提供本文一般非线性、带跳控制问题的现成全局解。

[S3] 当前 private main da9e4800954dba524804a4e5ad93ca60c29af66e 中 NDU_FBSDE_SPEC 与已核固定原件逐字相同：规范提供 f_\phi(...,U,Z)、独立外部任务 J、受控 joint law、资源及分支一致性接口。[S4] 同 HEAD 的 recursive.rs 亦同旧原件：它对给定最多 512 个事件作 Q32 的 project(instant+discount·next) 反折，没有完整条件 law 或控制搜索。本文 z/jump 的每一项均为**明确扩展合同**，不倒填为 NF 基本定义或现函数已经实现。

hepta-papers 当前 main 是目录分支。本轮读取其 catalog 及两个 venue branch 后，旧两篇 source 路径均返回 404；正文因此引用已完整取得的固定历史稿，不称它们是当前 venue branch 最新全文，也不把 catalog 的目标期刊当正式发表。SSRN 记录仅是原预印本元数据；未取得的 companion 证明不作已读前件。

## 2. 被控制的是完整计算/生成过程

令最多 K 个输出槽，固定 deadline T。公开可执行状态至少为
\[
s=(e,\pi,\{x_i,\ell_i,k_i,h_i,o_i,m_i\}_{i=1}^K,\,
B,A,C,\nu,t,\mathcal H_{\rm needed},\mathrm{epoch}). \tag{2}
\]
e 为实际 encoder context；\pi 为必要信念而不是默认一个有限向量；x_i/h_i 为 latent/内部神经状态，\ell_i 是 local clock，k_i 是 token/point cursor。m_i 区分 Ready、正在计算/解码、已付费输出、失败/关闭；o_i 只含已经实际付费获得的输出。B 为逐路径共享物理/操作余额，A 为累计收益/费用/风险所需统计量，C 为第 5 节的条件风险预算，\nu 为剩余干预次数。epoch 固定权重、dtype、算子顺序、driver、decoder、观察协议与任务单位。

固定完整 x 的 PEN forward 是确定性计算，当前可取 \Sigma=0。后来计算出的 hidden state 对初始 x 已经可测；**适应性不禁止一个程序免费预计算它**。因此 admissible policy 同时需要：
- 过滤适应性：不读未来采样或评分标签；
- 可执行性：仅暴露已计算字段；额外 critic、特征、模型切换、encoder、decoder peek、预计算、票与调用全部扣账；
- 状态权限：已 Emitted 的 child 不能免费恢复 Ready；错误前缀已花成本不退款；
- 同一 law：时间、输出、质量、费用、失败、reset 在同一联合转移上，不能独立拼接其边缘。

跨模态的 encoder 只在它实际存在且具有以下充分性时进入 (2)。没有 encoder 的 PEN 分类实验不获得一个自动成立的全模态 S0。

### 命题 A（停止段充分性）

假设对任意两个可达公开历史 H,H'，若 S(H)=S(H')，则：
(i) 可执行动作及剩余预算菜单相同；
(ii) 每个合法 action-program 到下次决策/强制边界的**完整 filtered segment**，包含内部信息揭示次序、时间、成本、随机输出、失败、driver 系数、终端/跳变换，其条件 law 经 S 表示后相同；
(iii) 下一状态更新可测，且该条件核在同一合同下可拼接；策略的私有随机记忆若影响未来，也在 S 内。
若受控段唯一、存在所用可测选择，历史控制的最优值等于此状态上的停止算子控制值。

证明：最后一段的所有 terminal/费用函数及合法动作由 S 决定，唯一 BSDE 解也由相同 filtered law 决定。若余下 n 段值由 S 决定，把相同 suffix 值作为本段 terminal，(ii) 与解唯一性给相同 backup；(i) 给同一个 supremum。有限干预数反向归纳。连续区间的停止 tower 来自第 4 节唯一性；可测 ε-selector 与有限误差运输允许逐段逼近 supremum。故无需利用被 S 擦除的历史来改善该值。□

仅 endpoint/duration/payoff 联合律相同不满足 (ii)：非线性 y-driver 可区分终值在段首或段末揭示，已接受停止反例保留。只在 endpoint 上拟合 predictor 不能证明此命题。

若状态隐藏，通常需 \pi_t=\mathcal L(\text{隐藏态、累计支付、未知参数}\mid\mathcal G_t)，并由同一 controlled kernel 做 Bayes 更新。任意有限神经 encoder 不保证该信念闭合。若 driver 本身依赖隐藏状态，简单把 f 替成 E[f|\mathcal G_t] 一般不等于先解非线性 BSDE 再过滤。这里要求一个已建立的 separated conditional operator，或保留完整历史/更大信念；不声称有限维 filtering 定理。entropic 隐藏累计因子需要此前 π/σ 双测度状态，不能只用物理 π。

## 3. 连续 forward、随机采样及资源

在两次显式干预/强制边界之间，采用**未补偿**跳 forward：
\[
dS_t=b^{a_t}(t,S_{t-})dt+\Sigma^{a_t}(t,S_{t-})dW_t
+\sum_r\big[R_r^{a_t}(t,S_{t-})-S_{t-}\big]dN^r_t. \tag{3}
\]
固定 usual filtration（完备、右连续）。W 是一个共同 Brownian；N 是有限、无共同跳的标记计数通道，具有已知有界预测强度 \lambda_r，补偿鞅彼此正交且与 W 正交，并具有本文使用的完整表示。一个直接满足噪声条件的基础 profile 是 W 与有限个独立正强度 Poisson；这不要求各输出独立，同一次联合输出跳由一个 mark 的 R 同时修改多个输出。零强度通道的 driver 不得另依赖其不可识别 integrand；若允许共同跳，必须先改成联合 marks/完整协变差再证明比较，不能沿用逐通道 \gamma≥−1。更一般受控强度需要同样的条件。相同 W 的输出块产生
\[
\tfrac12\mathrm{tr}(\Sigma\Sigma^\top D^2v)
=\tfrac12\sum_{i,j}\mathrm{tr}(\Sigma_i\Sigma_j^\top D^2_{x_jx_i}v). \tag{4}
\]
不得删掉共享相关性的交叉项。仅给协方差而不给噪声坐标时，任意 z-dependent driver 也未被识别：\Sigma 与 \Sigma O 产生同 covariance，但需把 z 与 driver 一起按 O 变换。

例如声明 q_i≥0、\sum q_i≤1 的并行分配 profile 可取 d\ell_i=q_i dt、b_i=q_i\bar b_i、\Sigma_i=\sqrt{q_i}\bar\Sigma_i。它是一个明确模型选择，不是从暂停语义唯一推出的物理扩散。串行 one-hot 的瞬时交叉块为零不意味着所有历史输出独立。

token 的有限类别采样、自然 completion、失败、reset 可用不同 mark/channel；可控的“开始付费 Emit”则是第 6 节的 action，不能混作未经控制的免费跳。连续 first-passage 必须绑定 hitting set、tie priority、reset map、refractory/count cap；当前机器 PEN remainder 不自动等于连续 ODE 首达时间。

逐路径预算独立演化：
\[
dB_t=-c^{a_t}(t,S_t)dt,\qquad
B_\tau=B_{\tau-}-\kappa_r(S_{\tau-})\ \text{或}\ B^+=B^--\kappa_E. \tag{5}
\]
它可为多维向量；费用非负，且每条正概率分支都保持 B≥0。Refine 要保留后续一次合法 Emit 的储备；time 与 operation 是不同单位。未知真实价格不能填写 0。本文通过 A 保存累计量以在终端计算完整风险；不给 moment 使用不正确的逐步加法。

无共同跳是实质前件：若 N¹=N²=N、λ₁=λ₂=1、J=identity、f=−u₁、ξ=0，则任意常数 a 的 Q=(a,−a)、Y_t=−a(T−t) 都满足形式 BSDE，尽管各通道斜率满足逐项下界。这说明对角 H²_λ 与逐通道比较在重复通道上不能给唯一性；本合同须先使用不重复的联合 mark。

所有输出共享同一最终任务效用 G_J(o_1,\ldots,o_K,history)，允许交互项。独立 greedy 仅在动作、预算、joint law、driver 与 terminal 均具有可分解结构时才可能分解；共享 budget 本身已破坏通常的按输出逐一最大化。

## 4. 从真正 driver 到递归停止算子

固定一个外部 task epoch J 和一个生成器参数 epoch \vartheta。它们在以下策略比较中不变。对每个固定合法 forward/control，在有界停止段 [σ,τ]，取
\[
Y_t=\xi+\int_t^\tau \widetilde f(s,S_s,a_s,Y_s,Z_s,Q_s)\,ds
-\int_t^\tau Z_s\,dW_s-\sum_r\int_t^\tau Q_{s,r}\,d\widetilde N^r_s, \quad
\xi\in L^\infty(\mathcal F_\tau). \tag{6}
\]
完整表示是前件；否则须另保正交真鞅，并在数值状态/误差中承担它，不能把未建模正交项设 0。本文经典有限维 HJB 的 profile 假设所需表示成立。

普通 state jump 的 post-value 差为 q_r。若任务还声明保序 continuation aggregator J_r，则设
\[
u_r=J_r(t,s,y+q_r)-y,\qquad
\widetilde f=f(t,s,a,y,z,u)+\sum_r\lambda_r(u_r-q_r). \tag{7}
\]
这是一个**明确选择的递归 jump 合同**：标准 BSDE 的真实 value jump 仍是 q，额外 utility kick 由完整变换 driver 计入；不能把 J 当作已经写入神经 state 的普通值。J=identity 时还原标准 f。物理跳费只走 (5)，若它还影响 task payoff，另由已声明的 G/f/J 使用同一收费记录。

假设 f、J 全域 Lipschitz，或有一个真正不变的共同值盒及合法全域扩展；原点一致有界，所有显式 terminal 有界。对每个 r：
\[
f_{u_r}/\lambda_r\in[-1,\Gamma_r],\quad \Gamma_r<\infty,\qquad
0\le J'_r\le L_{J,r}. \tag{8}
\]
折点必须对全部相邻段斜率成立。则
\[
\widetilde f_{q_r}=(f_{u_r}+\lambda_r)J'_r-\lambda_r\ge-\lambda_r. \tag{9}
\]
单纯 Lipschitz 不代替比较条件；自然跳 J 的误差属于整个 \widetilde f 的误差。

### 引理 B（存在、比较、停止 tower）

在上述前件及 forward 适定下，(6) 对 bounded terminal 有唯一平方可积解，Y 有界；它定义保序停止算子 B^{a}_{σ,τ}。若相同 forward/control/driver，\xi'≥\xi，则 B[\xi']≥B[\xi]。相同合同下 B_{σ,υ}(B_{υ,τ}\xi)=B_{σ,τ}\xi。

证明：在带权 S²×H²×H²_\lambda 中，给定候选 y,z,q 后将 terminal 加 driver 积分取条件期望，用完整鞅表示构造下一迭代。对两个输出用 Itô 的 e^{\beta t}|\Delta Y|²，交叉项以 Young 不等式吸收 Z,Q 的平方项，足够大的 \beta 使迭代收缩；也可先短段收缩再反向拼接。全域 Lipschitz 和 f(0) 界保证空间完备及有限范数。唯一性用同一个能量估计。

比较时逐坐标线性化差 driver 为 A\Delta Y+D\cdot\Delta Z+\sum\lambda_r\gamma_r\Delta Q_r+d，A,D,\gamma 有界、\gamma≥−1。定义正运输
\[
d\Gamma_t=\Gamma_{t-}[A_tdt+D_t\,dW_t+\sum_r\gamma_{t,r}d\widetilde N^r_t],\quad\Gamma_\sigma=1.
\]
每跳乘 1+\gamma≥0，有界系数/有限总强度使停止后的局部鞅为真鞅。乘积公式给
\[
\Delta Y_\sigma=
E_\sigma\!\left[\Gamma_\tau\Delta\xi+\int_\sigma^\tau\Gamma_s d_sds\right]. \tag{10}
\]
因此有比较；\gamma=-1 时不宣称严格比较。相同 driver 的常数 barrier 给 bounded Y。限制同一个解到 [σ,υ] 和 [υ,τ]，唯一性给 tower。□

这个证明也说明，NF 动态规划必须运输**重新计算的** continuation-dependent driver，而不是把旧 f(Y) 积分固定再加一个更大 terminal。D&E 的 Brownian 递归 Bellman 验证提供经典参考；其该文的 Poisson 延伸是另述研究方向，本文不借该段声称带跳结论已在原文证明。[P1]

任务标签只在离线评分/声明的 assessment boundary 出现。若真正 terminal 含在线未见的标签，必须绑定其条件 assessment law 与 aggregator：线性边界可用条件期望，entropic 边界需相应条件 CE，一般递归任务用已声明的 terminal assessment operator。不能无条件把随机标签换成均值、不能偷偷把标签补进 policy state。有限维 Markov terminal G(t,s) 是该 assessment 正确约化后的前件。

## 5. 固定根 μ 的风险预算：连续增广的精确等价

设共同物理 law 为 P_\rho，根输入索引 I 有 \rho_i>0。固定有限根权重族 \mathcal W=conv\{w^1,\ldots,w^m\}，W^\nu=w^\nu_I/\rho_I。给定同一个可执行 policy \pi 的完整终端指标 L^\pi_l，固定 baseline 的条件指标 b_l(I)。定义有界向量
\[
Z^{\pi,\nu l}=W^\nu[L^\pi_l-b_l(I)]. \tag{11}
\]
L 可分别是精确 exp(-ηR)、负 quality、pixel、完整物理成本；这四个是不同约束，不作为一般递归 f 的四个自动分量。absolute raw-cost 门可另用 W^\nu(C_{\rm total}-C_{\max})。若 baseline 自身随机，b 是其在 I 下的原期望；不需要伪造与新 policy 的逐路径同一次采样。

因为 (11) 对 w 线性，整个 \mathcal W 上的根门等价于每个 ν,l 的 E_\rho Z≤0。该线性事实不说一般 BSDE 值关于概率测度线性。也不说 E exp(-ηR) 是任意递归 NDU 的充分指标。

在线过滤记 \mathcal G；它不含禁止读的标签。令 \bar Z=E[Z|\mathcal G_T]。这是用来定义预算的条件标记，不要求运行程序已能精确估计它。

### 定理 C（根约束与条件风险预算）

固定 \pi 和 bounded Z，\mathcal G 满足 usual conditions；预算超级鞅均采用 càdlàg regular version。若根抽样前 \mathcal G_0 平凡，则
\[
E Z\le c_0
\quad\Longleftrightarrow\quad
\exists\,\mathcal G\text{-适应、可积超级鞅 }C,\quad C_0=c_0,\ C_T\ge\bar Z. \tag{12}
\]
各向量坐标分别成立。若初始已公开 x/I，则改为随机可观察 C_0，并要求 E C_0≤c_0；不能把同一个 c_0 强加给每一个初始 context。

证明：正向令 d=c_0-EZ≥0，取 C_t=E[Z|\mathcal G_t]+d。它在 usual conditions 下有 bounded càdlàg martingale version，C_T=\bar Z+d；抽样前 C_0=c_0。反向由超级鞅和条件期望 tower：
E Z=E\bar Z≤EC_T≤EC_0=c_0。
有非平凡 \mathcal G_0 时同一构造给 C_0=E[Z|\mathcal G_0]+d，且 E C_0=c_0；反向不变。□

更一般 \pi 的实际可行类由 (12) 所有坐标、逐路径 (5)、deadline/动作权限共同定义。采用**总终端** Z 时，累计支出已经在 state A 中，C 不重复扣同一次费用。只有 additive remaining-cost profile 才能改用 C-A 作“剩余风险预算”；moment/product 支付要保留其真实累计统计量。

### 5.1 为什么这能拼接，又为什么不意味着免费可解

对决策停止时刻 τ≤σ，使用 bounded 或 class-D 的 C，从而有
\[
E[C_\sigma\mid\mathcal G_\tau]\le C_\tau. \tag{13}
\]
一次分配把同一真实 segment law 的所有正概率 child 预算分配出来；每个 suffix 在得到的预算内可行。把 suffix 拼接后，条件 tower 给 (13) 和终端支配，所以仍满足原根门。反过来，可行完整 policy 的条件期望过程自动给出这些分配。它不要求每个局部 child 单独优于 baseline，也不允许用“一个较安全 sibling 将来补偿”但不保留该承诺。

在具 PRP 的 Brownian/有限 Poisson profile，选择 C 为鞅时有
\[
dC=\alpha\,dW+\sum_r\beta_r\,d\widetilde N^r, \tag{14}
\]
一般 càdlàg class-D 超级鞅的 Doob–Meyer 分解另有 -dK；缺 PRP 要保正交鞅。后续普通 HJB 选 K=0 的 martingale allocation 子类：定理 C 的正向构造表明它对原根可行 policy 的存在性没有损失。若另允许含奇异变差的 K，则需要额外奇异控制边界，不能把它冒充普通 drift。这是**条件风险分配变量**，不是可买卖或可套利的金融资产。bounded C 不推出 \alpha,\beta 有界，也不自动给紧 action space 或 smooth viability set。若实现只接受有界 integrand/有限网格，得到的是受限可行类；要另给逼近误差/裕量，不能把表示定理当成运行算法已具备。

把 (14) 与 (3) 同时加入状态，增广 diffusion 的 block 是 (\Sigma,\alpha)，因而 HJB 还含 state–budget 的交叉二阶项；jump child 同时更新 state 与 C。由于 (3) 使用未补偿 dN，预算分量必须明确 b_C=−\sum_r\lambda_r\beta_r、R_{r,C}=C+\beta_r；这使资本 drift 与跳期望相消。若 K 绝对连续则另减其速率；本文 K=0 profile 不含该附加控制。只加一个名叫“budget”的输入而不实现该联合法则，不满足定理 C。

若终态 \bar Z>C，那个扩展状态对 hard 门是不可行的，不能通过给 failure 一个有限 utility 值就忽略风险违约。可行域/强制终止的资源边界要单独规定；本文的 bounded verification 函数只在非空的声明可行域上使用。failure 的真实指标仍计入 Z，不作成功条件化。

### 5.2 非矩形 μ 没有被改成逐时对手

W^\nu 在根抽取后代表**同一整条轨迹的权重**。在每个 child 独立 inf_\nu 等价于允许换对手，是另一个通常更保守的问题。已实跑两步反例得到 513/1024 与 515/1026 不相等，不能由“风险更保守”称两个 operator 相同。[S7]

本定理的 scalar NDU objective 在一个固定 \rho（或预先指定的一个 μ）下评价，所有根 μ hard 门作为 (11) 的向量同时约束同一个 policy。若目标另要求 \sup_\pi\inf_\nu Y_0^{\pi,\nu} 且每个 Y 是一般 nonlinear BSDE，本文**不把它换成**每状态独立 min。准确有限实现可保留同一个 suffix policy 的 attainable vector (Y^\nu,C^\nu)_\nu，按同一 policy/观察耦合逐段组合，最后才取根 min；连续情形还需相应集合值动态规划/可测选择，不能从 scalar verification 自动获得。若另外证明条件 law 族矩形稳定，才可声明相应 robust Bellman；那是明确增加的假设。

### 5.3 一个可直接使用的两支分配

只有根风险 E Z≤0、两等概率 child 的完整 suffix 风险分别为 1/4 与 -1/4 时，取 child capital 同为 1/4、-1/4，根 C0=0，即合法。若局部都要求 Z≤0，会错误删除第一支。反之两支都擅用 capital 1/4 而仍宣称根 0，违反 (13)。这正是连续鞅接口在有限 DAG 上的原条件预算分配，未引入新样本结论。


### 5.4 保留的 regularity 反例

不能只写 bounded/class-D adapted supermartingale 就对任意停止时刻调用 optional sampling。令 τ 为 rate-1 Poisson 首跳，C_t=1{t=τ}。每个确定 t 都有 C_t=0 a.s.，故满足确定时刻的 bounded/class-D supermartingale 条件；但 C_{τ∧T}=1{τ≤T}，其期望为 1−e^{-T}>0=C0。它不右连续。定理 C 采用 usual filtration 下的 càdlàg regular version，排除这种仅在随机图上出现的尖峰；原 f7b9 前身没有写足此条件，保留而不覆盖。

### 5.5 初始资本分配也要优化，且使用真正根聚合器

下面的 QVI 首先证明**给定 (t,s,c)** 的最优值。若原任务只要求 E C0≤c0，完整根问题另包含可测初始分配 c(X0)，必要的随机化也只用合法已计费 seed；若 I 不公开，c 不可按隐藏 I/标签分配，只能按实际初始公开信息分配。令 A_root 为真实根输入/信息揭示段的递归 aggregator，则根上界是
\[
\sup_{\substack{c(\cdot)\ {\rm measurable}\\E_\rho c(X0)\le c0}}
 A_{\rm root}\big(v(0,S0,c(X0))\big). \tag{14a}
\]
输入 encoder/根收费和随机揭示时序必须在这个真实 root segment 内。一般 A_root 不是 E_\rho v；只在已声明的线性根段才可如此简化。

证明：任何可行完整 policy 经定理 C 给一个可行初始 c，再由定理 D 的逐状态上界及 A_root 保序得到 (14a) 上界。若一个合法 c 达到外层 supremum，且其各可达状态存在可测、可拼接且达到 v 的可行 continuation，那么组合 policy 达到这个上界。没有外层 optimal allocation 或只枚举有限 c 目录时，结论只覆盖相应受限初始分配；本文不把局部 QVI 自动提升成未求解外层的最优值。□

## 6. 非平移不变 driver 的 Emit/reset

### 6.1 真正的边界算子

若业务声明的是瞬时、确定、已付费 action e，则
\[
(\mathcal M_e v)(t,s,c)=J_e(t,s,v(t,\Psi_e(s,c))). \tag{15}
\]
\Psi_e 修改输出状态、活动集合、计数、余额及允许的 conditional-budget allocation；J_e 是单独声明的效用边界。物理成本只意味着 \Psi_e 中资源下降，不蕴含 J_e(w)=w-\text{cost}。即使 driver 非平移不变，也可以**明示**规定 J_e(w)=w-c；它定义一个新 utility impulse，而不是由“花了 c MAC/秒”自然推出。

对正或随机用时的 paid head，令 σ_e 为成功或先遇 failure/deadline/强制终止的停止时刻，各事件按固定优先级互斥完备：
\[
\Xi_e^v=
1_{\rm success}J_e(\sigma_e,S_{\sigma_e},v(\sigma_e,\Psi_e S_{\sigma_e}))
+1_{\rm fail}G_F+1_{\rm deadline}G_D+1_{\rm other}G_O,\quad
\mathcal M_e v=B^{head}_{t,\sigma_e}[\Xi_e^v]. \tag{16}
\]
成功才套 J_e。|J_e(0)|、L_e、各 G 一致有界，所有 continuation 在共同盒内。head 的每个内部状态、随机时延、输出、失败和支出沿同一个段；可以用 busy mode 把 (16) 展开成普通 forward，而不是把 head 等待时间压成免费零时动作。

first-passage 的瞬时强制 reset 可写 v(s^-)=J_H(s^-,v(R_Hs))，但保留全局 t、已花成本、根承诺和非允许重置的输出；正时长 reset 也用 (16)。禁止无穷零时循环：显式干预有固定次数 cap/递减 rank，或另有已证明 non-Zeno 条件及终态处理。自然有限强度 Poisson 次数不由这个 cap 偷换，已完整在 (7) 内。

### 6.2 精确非等价反例

取确定性 driver f(y)=y²/2（在 [0,2] 外作不影响下述轨迹的 Lipschitz 扩展），时长 h=1/2。backward map
\[
\Phi(x)=x/(1-x/4).
\]
同一个 x=1 与数值 c=1/4：
\[
\Phi(x-c)=12/13,\qquad \Phi(x)-c=13/12,\qquad
13/12-12/13=25/156>0. \tag{17}
\]
轨迹均不越 [0,2]。因此“终端财富/奖励减 c 后递归评价”与“当前递归值减 c”不同。affine f(y)=\beta y 时，终端扣费也会被 e^{\beta h} 运输。若成本是输入依赖的共同 k(x)，逐输入平移的 entropic 特例仍会在跨输入根矩中重加权；原同 μ 集不一定闭合于该重加权。绝对路径资源帽永远不因共同费用抵消而消失。

改变效用坐标也必须改变全部合同。若 \widehat y=\chi(y)、\chi 严格递增 C²，在所用域 \chi'>0 且可逆，标准 BSDE 的变换 driver 为
\[
\widehat f=\chi'(y)\widetilde f-\tfrac12\chi''(y)|z|^2
-\sum_r\lambda_r[\chi(y+q_r)-\chi(y)-\chi'(y)q_r],
\quad \widehat J=\chi\circ J\circ\chi^{-1}. \tag{18}
\]
其中 \widehat z=\chi' z、\widehat q_r=\chi(y+q_r)-\chi(y)，并以逆关系表达右端。由 Itô 直接得出。只换 critic 输出尺度、却保留旧 G/f/J，不是同一个任务。该代数变换可引入 quadratic z 项，不能自动继承引理 B 的全域 Lipschitz profile，必须重新检查其适用域和可积条件。

## 7. HJB/QVI 与验证定理

对增广连续 state（包含 C）定义 q^v_r=v(t,R_r^a s)-v(t,s)，z_v=\Sigma_{\rm aug}^{a\top}Dv，u^v_r=J_r(t,s,v(t,R_r^as))-v(t,s)。在 mode 内：
\[
H^a[v]=v_t+b_{\rm aug}^a\!\cdot Dv+
\tfrac12\mathrm{tr}(\Sigma_{\rm aug}^a\Sigma_{\rm aug}^{a\top}D^2v)
+\sum_r\lambda_r u^v_r+f(t,s,a,v,z_v,u^v). \tag{19}
\]
本式由未补偿 forward 与 (7) 相抵得到；不遗漏自然 jump compensation 或共享 Brownian/预算协方差。

在有至少一个合法选择的非强制终止域：
\[
\max\left\{\sup_{a\in A_{\rm feasible}(t,s,c)}H^a[v],\
\sup_{e\in E_{\rm feasible}(t,s,c)}(\mathcal M_ev-v)\right\}=0. \tag{20}
\]
空菜单不是额外的零效用动作。所有 deadline/failure/完成/不可继续的强制终端取相应原 G；强制 reset 用相应 J/B_head 边界。若规定 T 不能开始 Emit，则 terminal 不擅自换成 max(G,MG)。风险资本不满足可行 terminal 条件的点在 admissible domain 外。

### 定理 D（固定合同的 classical verification）

假设：
D1. 命题 A 的充分状态/完整程序菜单；forward 强解或已固定唯一弱 law、停止可测、非爆炸；usual filtration、càdlàg regular processes、无共同跳/正交 mark 表示成立。
D2. 引理 B 的 driver/跳比较/界；显式 J 保序 Lipschitz、有限次数，终端盒不变；自然 jumps 已计入 \widetilde f。
D3. 同一 law 下 (5),(12)–(14) 的可行分配；可拼接后仍可执行，不能读标签或免费提前算未来。
D4. 存在 bounded v，在各连续 mode 为 C^{1,2}、边界极限正确，所有 Itô/停止局部化的积分实际为真鞅。
若对全部合法 a 有 H^a[v]≤0，对全部合法 e 有 v≥M_ev，对每个强制 reset 有对应上界，对每个强制终端有 v≥G，则 v 上界全部该合同可行 policy 的 NDU。
若另存在可测且实际 admissible 的 policy，使其运行区间 H=0，所选 e/reset 边界等号、所达终端 v=G，则该 policy 取得 v，故相对这个完整控制合同最优。

证明：固定任意 admissible policy，在下一显式边界前，由 Itô 与 (7)：
\[
dv=-\widetilde f(v,z_v,q_v)dt-k_tdt+z_vdW+\sum q_vd\widetilde N,\quad k=-H^a[v]\ge0.
\]
即 v 是该段带额外非负 running-driver 的 BSDE。式 (10) 给 v 至少为以它自己边界值为 terminal 的真实段算子。边界处 v≥J(vpost) 或 v≥B_head[\Xi^v]，终态 v≥G。利用保序性从最后边界逆向替换，到根仍保持上界；自然跳没有被截掉，它已在每段 BSDE 中。有限干预数、boundedness 与真鞅条件允许合法停止/取期望。若 policy 达到每一个等号，同样拼接给等号；定理 C 保证其根风险可行，因此它在相同可行类中取得上确界。□

本定理既不从 Lipschitz 自动推出 v 光滑，也不自动提供 attaining feedback 或紧预算控制。fully-coupled b/\Sigma 依赖未知 Y/Z 时还需独立的短时/单调性解理论及隐式 z=\Sigma(y,z)^\top Dv 的唯一解；本文不把那个问题归入 D1。无光滑 v 时只能另用 viscosity comparison/existence；不能用定理 D 的形式表达充当证明。

这个定理适用于固定标量 G_J，输出有交互和共同预算均可；不要求输出独立。它没有声称该固定标量代表所有人或全模态的唯一偏好。扩到新模态必须逐项补真实 encoder/decoder、条件 law、费用与评估来源。

## 8. 从离散联合 Bellman 到连续问题：可比较但不偷换的误差

### 8.1 现有有限实现是哪个子问题

当前两步图 44→64/46→84/66/48 是固定 point、固定共享操作预算的有限程序；它可使用终端 entropic 目标，也可调用已冻结的有限递归 backup。真实 PEN 当前没有 Brownian forward，paid Emit 不能省略，LR/RL 终态一致不证明中间 filtered operator 相同。[S5,S7] 训练数据上的有限经验 task law 也不是连续时空模型的外部识别证据。

要讨论 h→0，必须先给一族 h-indexed kernels：同一真实时钟、同一状态/边界/任务、中心化的联合 Brownian/mark increments、成本/停止/first-passage 近似、网格及可执行 action approximation。改变 point 数或把八点称连续极限不是这样的族。

### 8.2 一个与有限 g(y,z) 核相接的可审 stencil

令 child 值向量 y，p_i≥0、\sum p_i=1。令 m_i 是同一联合 law 的 centered noise increment，C_h=\sum p_i m_im_i^\top；非退化子空间上
\[
Z(y)=C_h^{-1}\sum_i p_i m_i y_i,\qquad \sum p_i m_i=0. \tag{21}
\]
相应 jump 回归 Q(y) 也由同一 law/协方差产生；完整有限残差必须记录，不把未表示的分量当 0。退化时须明确可识别子空间及 driver 对 null direction 的不变性，否则拒绝。一般含非独立 Brownian/mark basis 时应使用完整 block covariance，而不是分别套两个不一致回归。

可采用与原 atom-average 形式对应的
\[
B_h(y)=\sum_i p_i\{y_i+h\,\widetilde f_i(y_i,Z(y),Q(y))\}. \tag{22}
\]
这只是一个候选离散 profile，不修改现存核。设 Z_j=\partial Z/\partial y_j、Q_{rj}=\partial Q_r/\partial y_j。其整盒导数为
\[
w_j=p_j(1+h f_{i=j,y})
+h(\sum_i p_i f_{i,z})^\top Z_j
+h\sum_r(\sum_i p_i f_{i,q_r})Q_{rj}. \tag{23}
\]
若对全部可行 y/动作 w_j≥0，且 \sum_jw_j≤1+Lh，则 backup 单调且 sup 范数 Lipschitz≤1+Lh。证明用线段积分；所有中间值必须仍在共同盒内。没有 jump 的式 (21) 中，充分比较条件可由
h[L_y^-+L_z\max_j\|C_h^{-1}m_j\|]≤1
给出；ReLU 断点要核整个斜率区间。并非任意采样步长或任意 neural z-driver 自动满足。若 \sum Z_j=\sum Q_{rj}=0，行和可由 1+h\sum_i p_i f_{i,y} 控制；未中心化时不能删除额外项。

资源 child 分配与 (22) **共享 p/状态/时间/成功失败分类**，逐正支 B≥0，且 \sum p_iC_i≤C_parent（总终端预算约定）。clip 只有在任务明确是该投影 profile、或真解不触 clip 且有独立界时可用；不能靠 clip 修复数值后声称原 NDU 不变。

### 定理 E（有限图误差与策略接受）

固定同一个可行、可拼接菜单及同一个不变盒。每个真实/数值段在相同已绑定边界下有整盒内部误差 δ_e；改变成功/失败分类及 utility J 的额外边界缺陷为 β_e，从而完整 |B_e−\widehat B_e|≤δ_e+β_e。两项范围不重复。对 child 误差的单调导数上界为 M_{ej}≥0。对任一固定可行 policy \pi，令
\[
E^\pi_s=\rho^\pi_s+\delta_e+\beta_e+\sum_jM_{ej}E^\pi_j,\qquad
\rho^\pi_s=|\widehat v^\pi_s-\widehat B_e(\widehat v^\pi_{\rm child})|, \tag{24}
\]
terminal 以真实 terminal/数值评估误差初始化。则 |V^\pi_s-\widehat v^\pi_s|≤E^\pi_s。
若 actor 只近似最大化完整同一菜单，令
\alpha_s=\max_{e\in A_s}\widehat B_e(\widehat v_{\rm child})
-\widehat B_{\sigma_s}(\widehat v_{\rm child})≥0，
若只存最大值 backup residual \rho_s^{max}，则所选 policy 的 residual 上界是 \rho_s^{max}+\alpha_s；已经直接计算 \rho_s^\sigma 时不再重复加入 \alpha。无预算准入的 action 不得进入这个 max。

证明：terminal 成立。对某父节点，加减 B_e(\widehat v_child) 和 \widehat B_e(\widehat v_child)，三角不等式给 ρ+δ+β，整盒导数积分给 child 项。按 rank 归纳即得 (24)；max 的差不超过最大逐项差，故同法处理最优 backup/近似 actor。□

因此对固定**外部同一任务 J**、同根 law 的旧新 policy：
\[
V^{new}_0-V^{old}_0\ge
(\widehat v^{new}_0-\widehat v^{old}_0)-E^{new}_0-E^{old}_0. \tag{25}
\]
严格正下界且所有资源门有保留误差裕量才接受。预测风险非上界时不能把它直接作为准入依据。对于 signed gain lower bound 的进一步精化，负 child 下界必须乘导数上界 M，正下界才可乘下界 m；本式用非负绝对误差，避免该符号陷阱。

### 8.3 连续时钟、边界和误差来源

在确定时间网格且每段时长相加≤T、每条路径至多 N 个显式 J 的情形，(24) 给
\[
E_0\le e^{LT}L_*^N
\left[E_T+\sum_e(\rho_e+\alpha_e+\delta_e+\beta_e)\right],\quad
L_*=\max(1,\max_e L_{J_e}), \tag{26}
\]
右侧求和取对应最坏路径/统一层界，L≥0；正时长 head 的 terminal J 也计入 N，不能漏掉其倍率。若是随机时长，安全公式首先是 (24) 的实际停止算子界；要简化为 Tε，必须有**同一个**正运输下的
\[
E_{\rm parent}\le \sup_{\Gamma\in\mathcal A}
E[\Gamma_\tau E_{\rm child}+\int_\sigma^\tau\Gamma_s\varepsilon_sds\mid\mathcal F_\sigma], \tag{27}
\]
并沿实际拼接时钟传递。分别取 sup EΓτ 和 sup EΓ(T−τ) 后相加，不保证得到 T；已保存 5/4 反例不删除。[S6]

δ_e 至少按可验证来源拆为：encoder/过滤误差、joint transition/driver 参数误差、停止/first-passage 与时钟误差、自然 reset 的完整 \widetilde f 误差、算术/库实现误差；β_e 记录边界 J、成功/failure/deadline 分类和 terminal 绑定误差。critic residual ρ、actor gap α 与任务校准误差另记，不能把同一误差重复计算，也不能把未知项置零。共享的 input-dependent cost 已在同一 G/f/J 或资源项出现，跨根 μ 不任意抵消。

若真解足够光滑、可行菜单/边界近似保持相同含义、局部离散缺陷 O(h^{1+p})，确定网格 (26) 给 O(h^p) 外加其他误差。碰触资源/停止边界的菜单变化没有统一连续裕量时，这个率不成立。没有光滑解时，单调、稳定、**非局部一致**且 limiting QVI 有相应比较原则，才可借 [P3] 类型框架证明收敛；该文的特定 additive QVI 假设并非本文所有 nonlinear/budget QVI 的既成结论。当前固定 dtype 和真实 library 误差未知，故不给 PEN h 收敛率或全输入误差为 0 的声明。

### 8.4 不依赖 sample ULP 的可计算 operator 误差

对共同 domain 内的同一个 C^{1,2} 函数 v，若已有认证上界
\|Dv\|≤K1、\|D²v\|_F≤K2，且真实/模型 b、A=ΣΣ^\top、Σ 的误差分别为 ε_b、ε_A、ε_Σ，driver 的统一系数误差 ε_f、z/u Lipschitz 常数 L_z,L_{u,r} 已给出。令
d_r=ε_{J,r}+L_{J,r}K1 ε_{R,r}，
其中 ε_J 是共同 continuation 盒上的 J 差，ε_R 是 reset-state 差，|u_r^v|≤U_r，强度差≤ε_{\lambda,r}。则按 (19) 逐项加减：
\[
|H[v]-\widehat H[v]|
\le K1\,ε_b+\tfrac12K2\,ε_A+ε_f+L_zK1\,ε_\Sigma
+\sum_r[(\widehat\lambda_r+L_{u,r})d_r+
ε_{\lambda,r}U_r]. \tag{27a}
\]
此处 \widehat\lambda_r≥0；时间导数使用同一 v，故无差。证明是 Cauchy–Schwarz、J 的 Lipschitz 及完整 f 的三角分解，未用轨迹样本最大 ULP。若 covariance 相同但 Σ 坐标不同，ε_Σ 项仍不能省略。存在额外 driver 显式强度/模型参数依赖时计入 ε_f。

在已经相同的边界/动作域上，(27a) 加 \widehat H[v] 的整域 residual 便给可由 (10) 运输的 running 缺陷；不要求凭终点样本估计全域误差。若 first-passage 集、deadline 分类、可行菜单变化，则本式不包含该改变，必须另外有 β 或合法可达 lift，否则拒绝。获取 K1/K2、全域系数误差和 viability margin 是实质工作；经验均方拟合本身不给这些界。

### 8.5 entropic 的准确嵌入和限制

在同一 filtration、固定 η>0、已建立指数可积性与解的情形，单一 terminal entropic law
Y_t=−η^{-1}\log E[e^{-ηG}|\mathcal F_t]
的标准 Brownian/Poisson driver 是
\[
f_{\rm ent}(z,q)=
-\tfrac{\eta}{2}\|z\|^2
-\sum_r\tfrac{\lambda_r}{\eta}\big(e^{-\eta q_r}-1+\eta q_r\big). \tag{27b}
\]
对 e^{-ηY} 用 Itô，使其 drift 为零即可验证符号；\partial_{q_r}f_{\rm ent}=\lambda_r(e^{-ηq_r}-1)≥-\lambda_r。该 driver 不依赖 y，固定 η 与同一 law 下才有对应 moment tower；一般 f(y,z,q) 不具此线性化。

(27b) 有 quadratic/exponential growth，不满足本文全域 Lipschitz 条件。若要直接使用引理 B/定理 D，须先证真实 Z,Q 位于声明的 bounded box 并使用合法 Lipschitz 扩展，或另外提供适用的 quadratic-BSDE 理论；bounded terminal 单独不保证 Z 点态有界。当前 saved η5 terminal-law 成果不能据此被改称一般 NF driver 的实际求解。

一个无需此增长扩展的可实现起点是 fixed affine profile f=r(t,s,a)−βy、保序 affine boundary J_e(w)=a_ew+d_e；它的 stopped operator 为
E[e^{-β(τ−t)}ξ+∫_t^τe^{-β(s−t)}r_sds|\mathcal F_t]。
β=0、有限有理核时直接落到已有有限算术接口；β≠0 使用已接受的指数区间核。这是明确受限 profile，而非一般 nonlinear NDU 的替代。

## 9. 学习什么，如何不让目标被自己改大

### 9.1 参数分层与识别

固定外部 epoch J=(terminal/assessment、driver family、J/reset、单位/价格、root law/约束、允许的 preference controls)。训练参数分开：
- encoder \theta_E 与状态/信念模型 \theta_B；
- controlled drift/diffusion/mark-duration model \theta_G；
- decoder \theta_D；
- 同一 J 的 value/Z/jump/risk critic \omega；
- 可执行 policy \psi。

NF 的可调 preference control \theta_t 只能解释为一个**固定已校准 family 内的真实任务 action**，其允许域、代价 λL、作用于 u/f 的机制预先固定。把作为 metric 的所有 utility 网络权重直接自由最大化是另一件事：例如 f_\eta=\eta、G=0 给 Y0=\eta T，而输出质量完全不变。无界 η 可让目标无界；compact η 也只给有限的自报增长，不自动给外部收益。改变外部偏好参数/标尺须重新定义 task epoch 并与旧任务单独比较，不能当 critic 学习进步。

学习 \theta_G 至少要有同一可见状态的联合增量/mark/延迟/费用、策略条件概率、覆盖与可识别性；仅有末端质量不能识别 Σ、first-passage law 或可拼接 continuation。共同 Brownian 的方向/gauge 对 f(z) 有意义；只拟合每输出边缘方差不够。action 的 off-policy ratio 需完整条件 propensity 和支持；扩散系数改变时连续路径 law 未必绝对连续，不能无条件复用一个 drift-only Girsanov 权重。

学习 decoder 先冻结，再用分离的 fit 子集产生同头的 critic targets；否则旧 target 与新 decoder 不是同一个 terminal map。当前 stop-readout 前 256 pairs/后 256 pairs 分工、λ=1、cal 控制和 exposed-test 诊断保持原固定计划；本文不重训、重选或改变它们。风险估计不称置信上界。仅 joint scalar 不识别各输出风险：
\[
M=a^2+a(1-a)(q_L+q_R)+(1-a)^2p_{11},\quad a=e^{-5/2},
\quad \max(0,q_L+q_R-1)\le p_{11}\le\min(q_L,q_R). \tag{28}
\]
这里 q_L,q_R 是两个错误率，p11 为二者均错的概率，reward=(correct_L+correct_R)/2。独立 clip 的九分数不自动满足此相容域。后继可在同一四格 simplex 上估计 joint errors；那仍只是 binary terminal error law，尚不是 latent/时间/成本的完整 transition。式 (28) 不推广为任意多模态联合分布可由三个数恢复。

### 9.2 真正可求导的递归目标

在 fixed law reparameterization、光滑系数/decoder、合法 dominated differentiation、固定或可微停止边界等**额外条件**下，对某参数方向：
\[
\dot Y_t=\dot G+\int_t^T[
\widetilde f_y\dot Y+\widetilde f_z\!\cdot\dot Z+\sum_r\widetilde f_{q_r}\dot Q_r+
\widetilde f_s\dot S+\widetilde f_\theta]ds-\text{对应鞅积分}. \tag{29}
\]
forward tangent 同时微分 b、Σ、reset、费用和 decoder。用 (10) 的伴随运输可写 \dot Y0 为同一 Γ 下的 terminal tangent 与 running tangent 的期望；显式 J 还需 J_w\dot Ypost+J_s\dot S+J_\theta。若动作概率/mark强度随参数变化，需在固定驱动的合法表示中计入其变化，或另加正确 likelihood 项，不能在 (29) 中无声省略。

first-passage 时间、离散 token、错误码、预算边界与 F32 分支通常不满足这套光滑前件。停止时间导数/边界通量不是 0；pathwise 自动微分不能越过未定义的分支。可改用训练分区内的有限完整菜单比较与 (25) 的有界改进，而不是假称从标签反传就解出连续最优控制。

critic 的 Z 是 noise sensitivity，不是网络权重梯度；critic 拟合 residual 只能提高同一 J 的估值精度。generator 改动后需 state lift、joint law 漂移界、资源分配再验及新 numeric epoch。两时间尺度可令每次慢参数提案前先把 critic 的 ρ 降到声明阈值；它本身不是全局收敛定理。每次接受仍需 (25) 与独立资源裕量。

### 9.3 接在现有真实 PEN 之后的最小可实施接口

不改当前 split/menu/λ/α/16规则。独立 continuation epoch 的输入是：
(i) 同一冻结 encoder/decoder/model/runtime 与任务 J；
(ii) 44、64、46 的真实 Ready state（包括未 Emitted、余额、local/global clock），及实际 paid terminal；
(iii) fit-only 完整可达菜单与 labels 仅用于其离线 assessment；
(iv) 每条段的共同 law/费用/失败字段、risk allocation 和盒/误差来源。

train 阶段按 rank 先拟合 suffix 再 root；一个 terminal M critic 不能直接充当 B_{44,64}(V64) 的 critic。每步 target 必须使用相同 frozen continuation、同一 J 的完整段算子；对 entropic 固定 η 的可加 payoff 子类可在线性 moment 坐标做 tower，对一般 NDU 使用 (6)/(7)。不得把三个局部 CE 平均或用旧 terminal 分类表填未知 Z/时延。

infer 阶段每次仅：
1. 读取当前真实 Ready/Busy/paid state 与已计算字段，验证 epoch 和预算；
2. 构造实际可达菜单及正分支条件预算。64 不能回退到不可达 48；
3. 付费调用 critic/特征，计算所有合法 backup 区间与风险上界；
4. 满足严格改进和资源 margin 才更换 continuation；否则继续原已承诺可行 suffix，若不存在则进入原 failure/拒绝语义；
5. 执行一个原 step 或 paid Emit，扣实际发生的所有工作，保存失败前缀后再更新状态。

离线已付 teacher words 可用于拟合/比较当且仅当状态、权重、dtype、算术顺序、decoder与费用来源逐字/逐项一致；这不等于线上执行新 actor。现有 live8 机制仅证明被测路径下真正 Ready 续算/paid Emit，未识别新的任务效用收益或随机 completion law。下一个有识别力的实验是训练前预定的同一 fit-only 两步 state/operator 验证，而不是看到 test 后扩候选；实际资格仍由 Root 独立启动。

## 10. Merton 可以提供的特殊结构

Merton 的原消费—投资问题控制可交易资产的财富配置，财富受自融资/消费预算及资产扩散约束；其原 Bellman/FOC 依赖该金融模型。[P2] 一个单 risky asset 的示意特例为
\[
dX=[rX+\pi(\mu-r)-c]dt+\pi\sigma dW.
\]
若递归 driver 无 π 的直接项，只经 z=\pi\sigma v_x 依赖风险，则 interior FOC 为
\[
0=(\mu-r)v_x+\pi\sigma^2v_{xx}+\sigma v_x f_z. \tag{30}
\]
若 f_z=0、无其他 hedging state、v 是合适 CRRA 分离解，才化成熟悉的 \pi/X=(\mu-r)/(\gamma\sigma²)。这是在相应金融正则性、凹性、约束和 integrability 下的特殊结构，不是本文对 unbounded CRRA 全域另行证明存在性。复制/完备市场论证需要其额外可交易/表示假设；本文条件预算鞅并不是这种复制组合。

多输出生成的资源不是可以按资产收益率再投资的财富；token 不是可交易收益，paid head 可能失败、reset/stop 是非局部边界，G 有任务交互，decoder/critic 都付费。一般 f_z≠0 或有这些约束时，(30) 自身也不是一个预先常数权重公式。HIA 可约束整数分支、数据/资源权限及真实执行 ABI；它不自动证明 model law、偏好识别、PDE solution 或非凸神经参数全局最优。

## 11. 当前闭合点与明确未闭合点

已在本文证明：在列出的条件下，停止段充分性、scalar BSDE 比较/tower、固定根线性风险的条件预算等价、完整跳/付费边界的 classical verification、有限离散误差接受界，以及非现金平移反例。它们是可检查条件下的数学结论，不依赖新测试通过。

当前真实实现仍缺的连续桥接条件是：跨模态 finite sufficient/filter state 的识别；连续 latent/mark/时间/费用联合 law；合法 h-family 的 first-passage 和数值误差；真实外部 task utility 的校准与可行风险裕量；足够正则或可比较的 QVI；受限预算控制逼近及可实施 optimizer。当前数据可以识别某些固定经验分类/计算分配结果，不能识别这些全部条件。缺项不会阻止对固定已核目录进行真实小步改进，但会阻止把其成功宣称为一般连续全模态最优。

[S7] 新两步诊断已由 Root 单次执行 5 cases/25 checks、18 API；本作者未重跑。它验证固定有理接口/反例，不证明上列数据/连续前件。其他旧科学及失败结果保持原字；本文新增模型/训练/H/宿主执行次数均为 0。

## 12. 精确来源与审阅范围

全部完整 byte/SHA/ref/path 在 SOURCE_BINDINGS.json，以下编号与正文一一对应。
- [S1] hepta-papers 固定 3ddf2f71bd0feb1100519ac10fa270805ed5ffb0 的 Neural Foundations；ECTA.tex blob 93e6a870384a0bad9b57ea091810ed4142ea1675。重点实际定义 551–567、假设与 existence sketch、dynamic-consistency 证明、fully-coupled 附录。内部稿/预印本，不称正式发表。
- [S2] hepta-papers 固定 647bd8d8ae1b0e4c81b46b47c919ce00dc27e19a 的 A Structural Universal Approximation Theorem for Neural Differential Utility；main.tex blob d8ee80c6ddb25d64d4d7edeb3ed6f13d159665b8。明确 additive objective 与一般鞅/紧域范围。
- [S3] private main da9e4800954dba524804a4e5ad93ca60c29af66e，docs/learning/NDU_FBSDE_SPEC.md，blob d7ecc62df03eb1cf9456787b5cc7d916c414b258。
- [S4] 同 HEAD codex-rs/hepta-ndu/src/recursive.rs，blob e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d；给定单路径、scalar/Q32/zero-noise 的实际范围。
- [S5] hcsn_pen_point.rs b421c3b84f95dacabecfe573ca8bff83eb82b56d；hcsn_pen_portfolio.rs ac26a4f90343f55a19e6464cd8050efc78c16121；count-profile DP f9c5671c6a705e5f71a3a83cbf9b8b78639523d2。它们不提供一般任务 value。
- [S6] 最终 QVI 主文 1882887590b861696479db730d31b6d06d659adf、合同 18c4972e2dfa8f724a73b081b69560d6e722ddd3；停止算子 cadfdbdbff148ae84c26b043cfb9eb3f1efcfb54；条件预算 1ae6f0c09df6af5d8196b511666b96aefee5d2fd。所有已修正 same-Γ/paid-head/terminal 边界保留。
- [S7] 两步源 index 43e35b115639c13abd914d1c04557ef6cb887f60；Root 单次实际 normal 8f92c6cb685d750010020c83d7d64901bf984921，actual_v1/RESULT.json blob abef16e512d57d77f3b138c750ba97e10be3f414（7434B，SHA 3a187ee59042804f6e389f71af71bcc7d2742dd792499ca8226924c7b7e359fd）。本轮已完整只读原结果与 ROOT_REVIEW，没有重执行。
- [S8] stop-readout 三头/九目标核 17510ca6f2fbea0499da40fd286ee8f97a16bfb0、保存数据核 976f06e895f1c72ef0c393eba28d6e83ebea25ca；只引用冻结接口，不据此假填新的科学收益。

外部一级原文仅使用已实际阅读的部分：
- [P1] Duffie, D. & Epstein, L. G. (1992), Stochastic Differential Utility, Econometrica 60(2):353–394。作者公开 PDF： https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf 。已核定义、§6 Proposition9 的假设/证明及 §7.1 的 Poisson 延伸范围。
- [P2] Merton, R. C. (1971), Optimum Consumption and Portfolio Rules in a Continuous-Time Model, Journal of Economic Theory 3:373–413，DOI 10.1016/0022-0531(71)90038-X。原论文 PDF： https://www.sfu.ca/~kkasa/Merton_71.pdf 。已核 §§2–4 的财富约束、动态规划与 FOC；不是用摘要推导本文广义结论。
- [P3] Azimzadeh, P., Bayraktar, E. & Labahn, G. (2018), Convergence of Implicit Schemes for Hamilton–Jacobi–Bellman Quasi-Variational Inequalities, SIAM J. Control Optim. 56(6):3994–4016，DOI 10.1137/18M1171965。作者公开 PDF： https://cs.uwaterloo.ca/~glabahn/Papers/HJB-Inequalities.pdf 。已核 §3 非局部一致性/比较条件与 Theorem4 证明、§4 具体范围；不将其 additive impulse 自动推广本文全部边界。

本包不复制这些外部论文全文或长引文。尚未合法取得全文的 companion/跳 BSDE 文献只在来源记录中标为未读，不作隐含证明。正文定理的比较、预算与验证证明均在上述显式前件下给出。
