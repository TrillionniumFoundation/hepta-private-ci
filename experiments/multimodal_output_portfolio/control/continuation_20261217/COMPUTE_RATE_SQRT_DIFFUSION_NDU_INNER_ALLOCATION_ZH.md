# 独立计算时钟的平方根扩散、一般 NDU 内层分配与真实策略误差

状态：条件命题与实现验收推导；没有新增采样、算术实验、模型、训练、候选执行或 HIA 执行。
本页沿 [1–4] 的最大化标量递归效用符号，补上 compute-rate 的扩散尺度、可解内层与误差传播。
计算速率 \(q\)、随机选择一个输出的概率 \(p\)、物理投资组合的暴露权重是不同控制量。
下文称 \(q_iB_i\)“错误”，只针对独立计算时钟模型；线性金融暴露或物理输出混合本来就可能以 \(q_i\) 线性加载噪声 [5]。

## 1. 冻结目标与非预见计算时钟

固定任务 law、decoder／评分、费用单位、创新坐标、可观察信息和合法菜单；\(m\) 个通道共用真实墙钟 \(t\)。
充分状态 \(S\) 须含会改变未来 law／菜单／评分的实际 prefix、时间、剩余预算、mask、required-completion 与 decoder 状态 [1,3]。
同维 latent、有限 bank 无碰撞或“768→16”均不单独证明充分性。下述光滑计算只限固定离散模式下的连续状态。
bytes、STOP、reset／完成事件另用冻结边界或跳转算子连接，不自动成为可微坐标；实际新增费用不能重复记账。
速率 \(q_t\) 可预测、非负、有统一上界；每个闭环须有规定的适定 law，不能由 \(\sqrt q\) 连续推出任意反馈强唯一性。
固定 \(R>0\)，本页基础内层域为 \(K_R=\{q\ge0:\sum_iq_i=R\}\)；其他硬约束必须保留，不能求完再投影而称同一最优类。

通道 \(i\) 的累计计算时钟为 \(\tau_i(t)=\int_0^tq_i(s)\,ds\)。
“独立 operational 创新”在此精确定义为：合法非预见调度后的 \(M_i\) 是连续局部鞅，且
\[
d\langle M_i,M_j\rangle_t=\mathbf1_{\{i=j\}}q_i(t)I\,dt.
\]
可预测地领取各独立通道尚未观察的 Brownian 增量是基本构造；连续时间实现仍须满足上述鞅与括号合同。
任意依赖未来的时钟不满足该条件；适应调度后的 \(M_i\) 过程本身也不必相互独立。
在 \(q_i>0\) 处积分 \(q_i^{-1/2}dM_i\)，在零速率处补独立辅助 Brownian；联合括号为单位矩阵，Lévy 表征给墙钟 Brownian \(W\)。
因此 \(dM_i=\sqrt{q_i}\,dW_i\)；零速率处原 \(M_i\) 括号为零，辅助创新不改变状态，也不得扩大 actor 的可见信息／策略类。
这可作为弱 law 构造；后文 BSDE 另要求所用初始信息与 \(W\) 的增广滤过具有鞅表示性质，不从时间变换自动推出。

单位计算量 drift 为 \(b_i\)，noise loading 为 \(B_i\in\mathbb R^{d\times r_i}\)，记 \(A_i=B_iB_i^\top\)。
有独立于计算量的墙钟 drift \(b_0\) 时，模型为
\[
dS_t=\bigl(b_0+\sum_iq_i b_i\bigr)(t,S_t)\,dt+
 \sum_i\sqrt{q_i(t)}B_i(t,S_t)\,dW_i(t),\quad
\sigma_q=[\sqrt{q_1}B_1,\ldots,\sqrt{q_m}B_m],\quad A_q=\sum_iq_iA_i. \tag{1}
\]
证明是 drift 的 \(d\tau_i=q_i\,dt\) 与联合括号相加；“分配了 CPU”本身不证明真实生成器满足 (1)。
墙钟／预算可作为 \(b_0,b_i\) 的额外状态分量。若约束为 \(\sum_ic_iq_i=C,\ c_i>0\) 固定，令 \(w_i=c_iq_i\) 必须同时改
\[
b_i\mapsto b_i/c_i,\qquad B_i\mapsto B_i/\sqrt{c_i},\qquad A_i\mapsto A_i/c_i. \tag{2}
\]
只改 simplex 而保留旧系数会改变 law 与单位；费用、driver 中其他 \(q_i\) 项也须代入 \(w_i/c_i\)。

## 2. 错误混合与相关创新

在 (1) 的解释下错写 \(\sum_iq_iB_i\,dW_i\)，独立创新协方差变成 \(\sum_iq_i^2A_i\)。
取两个标量通道 \(B_1=B_2=1,\ q_1=q_2=1/2\)：正确每单位时间方差为 \(1\)，错误版本为 \(1/2\)。
另先随机选 \(\sigma=\pm1\) 各半，再抽独立标准创新 \(\xi\)，则 \(\operatorname{Var}(\sigma\xi)=1\)；
先把 \(\sigma\) 平均成零再乘 \(\xi\)，方差为零。应混合联合转移核／生成元，不能平均 loading 代替随机动作。
这是解析反例，没有新随机运行；边缘方差正确也不保证一般 \(g_z\) 的创新配对正确 [3]。
若 \(d\langle W_i,W_j\rangle=\rho_{ij}\,dt\)，其中块相关矩阵相容且半正定，实际协方差是
\[
A_q=\sum_{i,j}\sqrt{q_iq_j}\,B_i\rho_{ij}B_j^\top, \tag{3}
\]
一般不再线性于 \(q\)；标量完全负相关且相同 loading 时，均分可抵消而单通道不能。
须保留完整联合 law 与 noise／driver 坐标；白化后同步改变有效 loading 与 \(g\)，不能只保 \(A_q\)。
正交重命名 \(W'=QW\) 要同时用 \(\sigma'=\sigma Q^\top,\ g'(z')=g(Q^\top z')\) [3]。
后文线性熵型结论只针对 (1) 的独立分块创新，不把 (3) 偷换回独立情形。

## 3. 局部 Euler 生成元一致性

冻结 \((t,s,q)\)，令 \(\Delta S=b^qh+\sqrt h\,\sigma_q\xi\)，其中 \(b^q=b_0+\sum_iq_ib_i\)、\(\xi\sim N(0,I)\)、\(0<h\le1\)。
假定所述域内系数与 \(q\) 一致有界，维数固定，\(\varphi\in C_b^3(\mathbb R\times\mathbb R^d)\)。
二阶 Taylor 给 \(E\Delta S=b^qh,\ E[\Delta S\Delta S^\top]=hA_q+h^2b^qb^{q\top}\)；
第三阶余项由 \(C E|(h,\Delta S)|^3\) 控制，Gaussian 第三矩有限给 \(E|(h,\Delta S)|^3\le C'h^{3/2}\)。
故
\[
\left|\frac{E\varphi(t+h,s+\Delta S)-\varphi(t,s)}h-
 \left(\varphi_t+b^q\!\cdot D\varphi+\tfrac12\operatorname{Tr}(A_qD^2\varphi)\right)\right|
 \le C''\sqrt h. \tag{4}
\]
时间二阶项与 drift 二次项除以 \(h\) 后为 \(O(h)\)，被该界吸收；常数须在声称统一的域内统一。
(4) 是冻结系数的一步生成元一致性，不是完整弱收敛、最优控制收敛或 BSDE 离散比较性。
跨 codec 不连续点、硬 STOP／预算边界、额外跳跃或不满足矩条件时，不能直接套用。

## 4. 一般 NDU 的局部控制量与熵型极点

采用 \(dY=-g(t,S,Y,Z,q)\,dt+Z^\top dW,\ Y_T=G(S_T)\) 的最大化约定 [1]。
若充分状态、合法反馈拼接、适定性、比较性、正则性与验证条件已成立，真值 \(V\) 满足
\[
V_t+\sup_{q\in K_R}\mathcal H(t,s,V,DV,D^2V;q)=0,\quad
\mathcal H=b^q\!\cdot p+\tfrac12\operatorname{Tr}(A_qM)+g(t,s,v,\sigma_q^\top p,q). \tag{5}
\]
这里 \(z_i=\sqrt{q_i}B_i^\top p\)，不能求内层时冻结 \(z\) 不动；control 对 drift、covariance 与 driver 的影响都在 (5) 内。
定义 (5) 不等于已经证明真实模型的光滑 \(V\)、比较或验证；硬停止可能对应变分不等式而非全域 (5)。

在所选子类 \(g=-\beta y+\sum_i\rho_iq_i-\eta|z|^2/2,\ \eta>0\) 下，
\[
\mathcal H=b_0\!\cdot p-\beta v+\sum_i h_iq_i,\quad
h_i=b_i\!\cdot p+\tfrac12\operatorname{Tr}(A_iM)+\rho_i-\tfrac\eta2p^\top A_ip. \tag{6}
\]
证明是独立分块下 \(|z|^2=\sum_iq_i p^\top A_ip\)；此处 \(\rho_i\) 是 driver 系数，不是 (3) 的相关矩阵。
所以基础 simplex 上与 \(q\) 有关部分的最大值为 \(R\max_i h_i\)，最优集合是最大 \(h_i\) 对应顶点的凸包。
若最大系数唯一，唯一瞬时解把全部速率给该通道；这不禁止随状态／时间切换，也不免除最终全模态完成条件。
若实际菜单／可行域要求并发、最小速率或完成约束，须在真实域重求；不能用 simplex 解跳过这些条件。
\(q=0\) 即使在不等式预算域合法，也只是零计算速率；墙钟 drift／费用仍可继续，不自动等于 STOP。
这里 \(g_z=-\eta z\) 不全局 Lipschitz；(6) 是严格代数恒等式，其动态使用仍需二次 BSDE 的适定／验证或有效域条件。

## 5. affine-\(z\) 的严格凹内层与拥塞例

另取 \(g=-\beta y+\sum_i\rho_iq_i+\sum_i\kappa_i^\top z_i\)，冻结局部 \((t,s,v,p,M)\) 与各系数。
去掉不含 \(q\) 的常数后，
\[
F(q)=\sum_i h_iq_i+\sum_i d_i\sqrt{q_i},\quad
h_i=b_i\!\cdot p+\tfrac12\operatorname{Tr}(A_iM)+\rho_i,\quad d_i=\kappa_i^\top B_i^\top p. \tag{7}
\]
此 \(h_i\) 没有 (6) 的熵项；正 \(d_i\) 的零速率边界激励来自此特定递归 driver，不是未经标定的自然定律。
**命题一。** 在等式 \(K_R\)、\(R>0\)、所有 \(d_i>0\) 下，\(F\) 有唯一全局内层最优解且所有坐标严格正。
证明：紧集连续性保证存在。若 \(q_i=0\)，从一个正 \(q_j\) 转移 \(\varepsilon\)，收益为 \(d_i\sqrt\varepsilon+O(\varepsilon)>0\)，故边界不能最优。
内点 Hessian 为 \(\operatorname{diag}[-d_i/(4q_i^{3/2})]\)，严格负定；严格凹性给唯一性，KKT 给
\[
h_i+\frac{d_i}{2\sqrt{q_i}}=\nu,\quad
q_i^*=\frac{d_i^2}{4(\nu-h_i)^2},\quad
\nu>\max_i h_i,\quad \sum_i\frac{d_i^2}{4(\nu-h_i)^2}=R. \tag{8}
\]
最后左侧在 \((\max h,\infty)\) 连续严格递减，左端趋于无穷、右端趋于零，故恰一个根；这也构成实数域可解的标量括根问题。
\(m=1\) 时可行点唯一，(8) 同样成立；不因此声称浮点求根已有严格区间实现。
若原约束为 \(\sum_iq_i\le R\)，还要 \(\nu\ge0,\ \nu(\sum_iq_i-R)=0\)；正 \(d_i\) 不保证用满预算，不能无条件强制 (8) 最后一式。
若有 \(d_i=0\)，相应坐标可在边界，唯一性／全内点不再自动成立；须按真实活动集求解。
若有 \(d_i<0\)，一般不凹：两维 \(h=0,d=(-1,-1),R=1\) 时 \(F=-\sqrt{q_1}-\sqrt{q_2}\)，两个顶点都最大，均分反而更小。
此命题仅解给定真 \(V,DV,D^2V\) 的内层；没有求出 \(V\)，也没有证明共享 encoder／decoder／policy 参数训练全局最优。

若真实账本另有确定的瞬时二次拥塞费用 \(\tfrac12q^\top Kq\)，对称 \(K\succ0\)，它在**线性**内层中给严格凹 QP：
\[
\max_{K_R}\ h^\top q-\tfrac12q^\top Kq,\qquad
h-Kq-\nu\mathbf1+\mu=0,\quad \mu\ge0,\quad \mu_iq_i=0. \tag{9}
\]
在对角 \(K\) 情形，\(q_i=\max\{(h_i-\nu)/K_{ii},0\}\)，再由总和确定 \(\nu\)。
一般 \(K\) 需耦合活动集：若正坐标为 \(I\)，\(q_I=K_{II}^{-1}(h_I-\nu\mathbf1)\)，并核其正性、总和与未活动坐标 \(h_i-(Kq)_i\le\nu\)。
不能把一般逆矩阵结果逐项截断再归一化冒充该解。若同时保留 (7) 的平方根项，问题仍可严格凹，但已不是二次规划。
费用必须来自真实目标；为了制造 Merton 型闭式而新增惩罚，就改变了 NDU。金融暴露的线性 loading／二次风险是另一物理模型 [4,5]。

## 6. 零速率处的网格误差与有限数值门

令 \(\delta=\|q-r\|_1\)。由 \((\sqrt x-\sqrt y)^2\le|x-y|\) 与 Cauchy–Schwarz，
\[
|F(q)-F(r)|\le\|h\|_\infty\delta+\|d\|_2\sqrt\delta,\qquad
\|\sigma_q-\sigma_r\|_F^2
 =\sum_i\|B_i\|_F^2(\sqrt{q_i}-\sqrt{r_i})^2
 \le\max_i\|B_i\|_F^2\,\delta. \tag{10}
\]
有非零平方根系数时，边界方向可产生 \(O(\sqrt\delta)\) 差，不能换成全域 Lipschitz 的 \(O(\delta)\) 声称。
限定 \(q_i\ge q_{\min}>0\) 可另得 Lipschitz 常数，但同时改变了可行类；(10) 的 loading 界只按独立分块坐标写。
固定整数 \(N\ge1\)，格点为 \(\mathcal G_N=\{Rk/N:k_i\in\mathbb N_0,\sum_i k_i=N\}\)。
对任意 \(q\)，先取 \(\lfloor Nq_i/R\rfloor\)，再把尚缺的整数单位给最大小数部分（固定并列规则）。
缺量是 \(0,\ldots,m-1\) 的整数，每坐标误差至多 \(R/N\)，故所得 \(r\in\mathcal G_N\) 满足 \(\|q-r\|_1\le mR/N\)。
**命题二。** 若每一格点都有同时有效的 \(|\widehat F-F|\le\epsilon_{\rm num}\)，且输出 \(\hat q\in\mathcal G_N\) 满足
\(\widehat F(\hat q)\ge\max_{\mathcal G_N}\widehat F-\delta_{\rm opt}\)，则
\[
0\le\max_{K_R}F-F(\hat q)\le
 \|h\|_\infty\,mR/N+\|d\|_2\sqrt{mR/N}
 +2\epsilon_{\rm num}+\delta_{\rm opt}. \tag{11}
\]
证明：对连续域真最大点取上述 \(r\)，先用 (10) 控制 \(F(q^*)-F(r)\)，再对 \(r,\hat q\) 各用一次数值误差并加求解余量。
格点数为 \(\binom{N+m-1}{m-1}\)，所以这是有限、但可能计算昂贵的门；\(\epsilon_{\rm num}\) 不能由点估计自报代替。
一般 driver 若对 \(z\) 和 \(q\) 分别有统一常数 \(L_z,L_q\)（\(q\) 用 \(\ell^1\)），(5) 同理有
\(|\mathcal H(q)-\mathcal H(r)|\le(\|\tilde h\|_\infty+L_q)\delta+
 L_z\max_i\|B_i^\top p\|\sqrt\delta\)，其中 \(\tilde h_i=b_i\cdot p+\tfrac12\operatorname{Tr}(A_iM)\)。
随机数值门必须同时覆盖所有参与选择的格点；把该界用于连续状态反馈时，还需相关状态域上统一的系数／数值界。

## 7. 内层残差怎样成为真实闭环价值差

**命题三。** 固定同一真实 forward／driver／滤过／终端目标和共同可行策略类。
假定真最优值 \(V\in C^{1,2}\) 已满足 (5) 与验证定理；选择一个合法可测反馈 \(\hat q\)，其闭环适定。
令 \(g\) 对标量 \(y\)、向量 \(z\) 全局 Lipschitz，常数 \(L_y,L_z\) 在相关域一致；滤过具有上述 Brownian 鞅表示性质。
假定下述沿闭环的 \((V,\sigma_{\hat q}^{\top}DV)\) 与策略解均在 \(\mathcal S^2\times\mathcal H^2\)，Itô 公式合法，且 \(V(T,S_T)=G(S_T)\)；
残差 \(D_s=\sup_q\mathcal H(s,S_s,V,DV,D^2V;q)-\mathcal H(s,S_s,V,DV,D^2V;\hat q_s)\) 满足 \(0\le D_s\le\epsilon_s\)，\(\epsilon_s\) 为确定的可积时间上界。
沿该**同一** \(S^{\hat q}\) 路径，记 \(\bar Y_s=V(s,S_s^{\hat q})\)，\(\bar Z_s=\sigma_{\hat q_s}^{\top}DV(s,S_s^{\hat q})\)。
由 (5) 与 Itô，
\[
d\bar Y_s=-[g(s,S_s,\bar Y_s,\bar Z_s,\hat q_s)+D_s]\,ds+\bar Z_s^\top dW_s. \tag{12}
\]
与真实策略 BSDE 相减，\(\Delta Y=\bar Y-Y^{\hat q}\)、\(\Delta Z=\bar Z-Z^{\hat q}\) 满足
\(d\Delta Y=-(a_s\Delta Y+b_s^\top\Delta Z+D_s)ds+\Delta Z^\top dW_s,\ \Delta Y_T=0\)。
具体取 \(a=[g(\bar Y,\bar Z)-g(Y,\bar Z)]/\Delta Y\)，
\(b=[g(Y,\bar Z)-g(Y,Z)]\Delta Z/|\Delta Z|^2\)，其余参数相同，零分母时取零；于是 \(|a|\le L_y,|b|\le L_z\)。
这是先分 \(y,z\) 两块的差商，不是逐个 \(z\) 坐标拼出同一范数界；无须假定 \(g\) 处处可微 [1,2]。
定义正权
\[
\Gamma_{t,s}=\exp\!\left(\int_t^s(a_u-\tfrac12|b_u|^2)\,du+\int_t^s b_u^\top dW_u\right). \tag{13}
\]
有界 \(b\) 给 Novikov 与随机指数真鞅／有限二阶最大矩；有界 \(a\)、\(\mathcal S^2,\mathcal H^2\) 和残差上界保证局部化后的乘积公式可取期望。
在 \(d(\Gamma\Delta Y)\) 中，二次协变项 \(+\Gamma b^\top\Delta Z\,ds\) 恰好抵消 driver 的该项，故
\[
0\le V(t,S_t)-Y_t^{\hat q}
 =E_t\!\int_t^T\Gamma_{t,s}D_s\,ds
 \le\int_t^T e^{L_y(s-t)}\epsilon_s\,ds. \tag{14}
\]
最后一步来自 \(E_t\Gamma_{t,s}\le e^{L_y(s-t)}\)：随机指数条件均值为一，\(\exp(\int a)\le e^{L_y(s-t)}\)。
不能把 \(\Gamma\) 删掉后直接用物理访问频率加权随机局部误差；若 \(\epsilon_s\) 随未来随机，就须保留 \(E_t[\Gamma_{t,s}\epsilon_s]\) 或另给有效界。
只有 \(|g_y|\le L_y\) 不足以推出 (14)；随机指数、可积性与比较性不能省略。
二次熵型 driver 的线性化 \(b\) 通常不全局有界；仅在额外有界有效域，或足以保证真鞅／乘积可积性的明确二次 BSDE 条件下另行推广。
因此本页不把 (6) 的代数式当作已证明满足命题三所有条件；affine-\(z\) 子类在各 \(\kappa_i\) 一致有界时可直接满足 \(z\)-Lipschitz 部分。

若在硬 STOP 时刻 \(\tau\) 停止，乘积表示一般多出 \(E_t[\Gamma_{t,\tau}(V(\tau,S_\tau)-G_{\rm stop}(\tau,S_\tau))]\)。
只有共同边界且该项为零，才可删去；最优停止区域还须用真实残差 \(-V_t-\mathcal H^{\hat q}\) 与变分不等式，不能把全域 (5) 当既成事实。
reset 有独立跳转／费用时须显式传递其 continuation 和误差；不得恢复真实已耗预算、重置墙钟或忽略 pending 成本 [4]。
这些边界义务不能由缩小步长或局部 grid 最优性代替。

## 8. 接入训练、推理与有界控制核的最低条件

同一真 \(V\) 下，若整个相关状态域均满足 (11)，可把其右侧作为 \(\epsilon_s\) 进入 (14)；仅有限样本点通过不够。
若实际使用 critic Hamiltonian \(\widehat{\mathcal H}\)，另证统一 \(|\widehat{\mathcal H}-\mathcal H[V]|\le e_H\)，则其 \(\varepsilon\)-内层解的真实残差至多 \(2e_H+\varepsilon\)。
这里 \(e_H\) 必须控制 \(V,DV,D^2V\) 及完整 driver 输入；仅 \(\|\widehat V-V\|_\infty\) 小通常不控制二阶项。
例如无额外导数约束时，\(\widehat V-V=\varepsilon\sin(x/\varepsilon^2)\) 的值误差至多 \(\varepsilon\)，但一阶、二阶导数的最大绝对值分别为 \(1/\varepsilon\)、\(1/\varepsilon^3\)。
真实／代理模型的同策略统一价值误差可按 [2] 另转成 \(2e_{\rm model}\) 的选择损失；encoder、创新配对、费用未知与边界误差须各有自己的覆盖条件 [3,4]。
策略表示差必须单列：\(V_{\rm full}^*-J(\hat\pi)=(V_{\rm full}^*-V_\Pi^*)+(V_\Pi^*-J(\hat\pi))\)，共享网络 \(\Pi\) 的首项不由局部凸优化消失。
点态 \(q^*(s)\) 也未必能由同一组共享参数在全部状态同时表达；一次参数更新还会改 forward／encoder／decoder／占用分布。
所以 inner 最优、固定 checkpoint 的策略改善、共享参数训练 stationarity、全参数全局最优是不同结论；adjoint 不等于免除反向传播。
一个可接受实现至少冻结：速率单位与真实联合创新、完整状态／合法域与边界、driver 及参数版本、grid／数值误差、实际调度和成本记录。
实数括根与 largest-remainder 的解析证明不自动证明 F32、Q24、定点开方或张量运算逐位正确；数值实现须另绑定原字、舍入与有限工作上限。
既有 HIA 验收范围是有界整数控制核及 native／VM 对照；本页 grid allocation、严格开方和区间计算各须另作实际接口与实现绑定，Python／Fraction 区间参考不等于 HIA 实现。本文未实现 HIA 浮点张量、SDE／BSDE 或一般 NDU 求解核。
若创新相关性、合法信息、已耗成本或 decoder 状态未绑定，应保留该执行／价值判断未成立，而不能以未知填零或放宽 actor 信息。

## 9. 来源与本页范围

[1] 仓内《一般递归 NDU：受控 forward、encoder 初值、HJB 与完整训练变分》，Git blob 36379dc312b6d3b3e73d632354f23522c8493995（309 行）；复用符号、控制扩散与一阶变分条件。
[2] 仓内 NDU_MODEL_ERROR_AND_PORTFOLIO_REGRET_ZH.md，blob 72ff1b2d2f92cf35dabba316bebf6d54072f4739（233 行）；复用共同策略类、线性化正权与统一模型误差边界。
[3] 仓内 ENCODER_OPERATOR_SUFFICIENCY_AND_INNOVATION_ZH.md，blob 563885ed02b1b663f536ea202e0e571e1c862a2c（321 行）；复用信息充分性／创新坐标的条件与反例。
[4] 仓内 UNKNOWN_EXECUTION_COST_RECURSIVE_NDU_BOUNDS_ZH.md，blob 1881ee4fe2cfd11dcfbd3442b0444767fe8b0273（210 行）；复用真实成本、共同可行性与不确定类限制。
[5] R. C. Merton, “Optimum consumption and portfolio rules in a continuous-time model,” JET 3(4), 373–413 (1971)，[DOI](https://doi.org/10.1016/0022-0531(71)90038-X)，[原论文 PDF 的大学镜像](https://www.sfu.ca/~kkasa/Merton_71.pdf)。
Merton 的连续控制／协方差框架用于说明物理模型差异；(1) 的 compute-clock 合同、(8)、(11) 及本页的条件拼接由上述显式推导给出，不冒称原论文已证明本任务实现。
本页只有数学证明与源码接口范围说明；没有新实验结果，也没有真实调度、自然生成收益、HIA 新能力或全局神经训练成功声明。
