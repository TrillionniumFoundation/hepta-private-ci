# 从授权轨迹到有限 Cell Circuit 的置信改进证书

版本：trajectory_confidence_circuit_candidate001。作者：/root/chain_audit。状态：纯理论与接口合同，0 数值运行、0 求解、0 模型、0 原生执行、0 实际采用；不修改 occupancy candidate002 的任何冻结原件。

## 1. 本稿补上的缺口

已知有限 SMDP 列时，占用流可以在固定模型内直接优化物理时间平均率。真实轨迹只能提供未知列的样本，因此还需要一个统计层：样本怎样计数、哪些依赖允许、未知项怎样保留、事后选出的策略如何仍有有效误差界。

本稿给出一个保守且可逐项复核的合同。在事先冻结的有限状态／动作目录、固定联合条件律、完整有界观测和可预见采样的条件下，以至少 \(1-\delta\) 的概率，所有列、所有指定坐标、所有访问次数的真均值同时落在置信集合内。由此，在同一覆盖事件上，数据依赖的候选策略、baseline、偏置函数及返回势可以事后选择；只要后续确定性门逐项成立，就能证明真实长期 reward/time 改进和资源上界。结论针对实际编码后的策略。有限决策窗口、编辑开销和模型漂移另行计入。

“真实”指冻结联合条件律所定义的真实参数。有限日志、源码摘要、用户授权或 CI 通过本身不能证明条件律固定、状态充分或指标等于任务效用。证书必须将这些前提与可机械检查的数值条件分开。它不是一次真实用户收益实验，也没有赋予模型升级或结算权限。

有界集中与 confidence sequence 属于经典统计工具。本稿采用简单的逐访问次数界加可求和风险分配，完整证明其在本接口中的使用，没有声称发明这些工具。[1][2]

## 2. 冻结对象、观测次序与相关性

### 2.1 目录与联合条件律

冻结有限状态集 \(\mathcal S\)，大小 \(m\ge1\)；每个状态有非空有限合法动作集 \(\mathcal A_i\)。列集合为
\[
\mathcal E=\{(i,a):i\in\mathcal S,\ a\in\mathcal A_i\},\qquad
M=|\mathcal E|<\infty.
\]
冻结资源维度 \(K\ge0\)，及 model、encoder、objective、单位、状态定义、合法动作顺序和 epoch。目标是已定义好的每次动作累计标量奖励，不在看过数据后另选一个最漂亮的奖励函数。

一次完整动作给出联合结果
\[
W_k=(Y_k,T_k,R_k,C_{k,1},\ldots,C_{k,K}),
\]
其中 \(Y_k\) 是真实后继状态，\(T_k\) 是合同定义的完整 holding time，\(R_k\) 为完整累计奖励，\(C_{k,\ell}\) 为完整累计资源。保留它们在同一次动作内的对应，不把时间、奖励和后继拆成独立样本。

令 \(\mathcal F_{k-1}\) 是第 \(k\) 个合格观测揭示前的全部实际可用历史，包括策略所用随机种子、此前可见的其他用户／operator 信息和挂起任务的已知信息。列标签 \(Z_k=(S_k,A_k)\) 须对 \(\mathcal F_{k-1}\) 可测；随机动作的种子在揭示 \(W_k\) 前纳入历史。核心假设是
\[
\mathcal L(W_k\mid\mathcal F_{k-1})=\mathsf K_{Z_k},
\tag{1}
\]
其中每个 \(\mathsf K_e\) 在本 epoch 内固定。它须是收集策略和允许的后续采用路径都不改变的控制核，而非仅在旧行为策略下成立的经验条件分布。策略改变队列或上下文却未反映在状态中时，此假设可能失效。集中证明只需各坐标的固定条件均值；为接到后续 SMDP 运行，本稿采用固定联合核合同。

令
\[
P_{e,j}=\mathbb P(Y=j\mid e),\quad
t_e=\mathbb E(T\mid e),\quad r_e=\mathbb E(R\mid e),\quad
c_{e,\ell}=\mathbb E(C_\ell\mid e).
\]
不同坐标可任意相关；动作选择可根据过去结果自适应。不同观测也不必无条件独立，但必须满足相对于完整历史的 (1)。这一要求不能被“有很多用户”替代。

### 2.2 事先范围与充分状态

每列、每标量坐标有在看结果前确定的有限范围
\[
X_{k,e,z}\in[L^{0}_{e,z},U^{0}_{e,z}],\qquad
B_{e,z}=U^{0}_{e,z}-L^{0}_{e,z}<\infty.
\tag{2}
\]
这里 \(B\) 是区间宽度；若合同是 \(|X|\le b\)，则宽度为 \(2b\)。时间非负，消耗型资源非负，奖励可有符号。后继指示量范围为 \([0,1]\)。不能用已见样本最小／最大值冒充事先范围。

有限 encoder 标签不自动构成充分状态。队列、用户类型、上下文、缓存、并发或版本若影响条件核，须进入状态／epoch，或另给有效模型误差。把不同任务映射到同一 Cell ID 不会使条件分布相同。

### 2.3 完成、缺失和并发揭示

证明针对满足 (1) 的完整揭示序列，不接受“只记录成功”“只收集快完成请求”或删掉失败后的样本。可落实的保守方式是事先登记稳定动作序号，按合法信息次序接收完整记录；挂起记录保持 pending。按注册顺序使用已完成连续前缀，能避免直接把快完成子集当全部观测，但它自身仍不能证明 (1)：其他已提前可见结果若改变待揭示结果的条件均值，须纳入真实历史并重新核对假设。

多路并发可以使用另行证明正确的 delayed-feedback filtration。本稿没有替任意异步完成队列给出该证明。没有明确揭示次序、缺失机制和固定条件律的聚合，应返回 unknown。

## 3. 按每列访问次数的全时间置信带

每列维护
\[
N_e(k)=\sum_{s\le k}\mathbf1\{Z_s=e\}.
\]
每列有 \(D=m+2+K\) 个指定坐标：全部 \(m\) 个后继指示量、奖励、时间和 \(K\) 项资源。固定全 epoch 风险 \(\delta\in(0,1)\)，对访问次数 \(n\ge1\) 分配
\[
\alpha_{e,z,n}=\frac{\delta}{MD\,n(n+1)}.
\tag{3}
\]
因为 \(\sum_{n\ge1}1/[n(n+1)]=1\)，所有列、坐标和次数的风险总和为 \(\delta\)。

所有 log 均为自然对数。记第 \(n\) 次访问后经验均值为 \(\bar X_{e,z,n}\)。当 \(B_{e,z}>0\)，定义
\[
\varepsilon_{e,z}(n)=
B_{e,z}\sqrt{\frac{\log(2MD\,n(n+1)/\delta)}{2n}}.
\tag{4}
\]
范围宽度为零时，范围合同本身给出常数，不做除零。对 \(n\ge1\)，
\[
L_{e,z}(n)=\max\{L^0_{e,z},\bar X_{e,z,n}-\varepsilon_{e,z}(n)\},
\quad
U_{e,z}(n)=\min\{U^0_{e,z},\bar X_{e,z,n}+\varepsilon_{e,z}(n)\}.
\tag{5}
\]

**零访问规则。** \(N_e=0\) 没有经验均值，不设置为零，不输出“训练后估计”。状态是 UNKNOWN_DATA，可保存事先范围作外部先验界。本稿最小采用合同拒绝候选或 baseline 在任何状态使用正概率的零访问列。若另有完整独立已知列，只能标为 EXTERNALLY_KNOWN，不能伪装成空样本统计结果。

### 定理 1：可预见访问下的同时覆盖

在 (1)–(2) 下，以概率至少 \(1-\delta\)，对所有列、坐标和所有实际达到的 \(n\ge1\)，真实均值同时满足
\[
\mu_{e,z}\in[L_{e,z}(n),U_{e,z}(n)].
\tag{6}
\]
查询时刻、停止时刻和下一动作可以依赖过去记录。

**证明。** 固定一列、一坐标，记范围宽度 \(B>0\)、条件均值 \(\mu\)、可预见访问指示 \(I_k\)。有界变量的条件指数矩满足
\[
\mathbb E[\exp\{\lambda(X_k-\mu)\}\mid\mathcal F_{k-1},I_k=1]
\le \exp(\lambda^2B^2/8).
\]
为使常数自足，可令 \(g(\lambda)=\log\mathbb E e^{\lambda(X-\mu)}\)。在指数倾斜分布下 \(g''(\lambda)\) 是同一区间内变量的方差，至多 \(B^2/4\)；后者由 \((X-L)(U-X)\ge0\) 与均值在区间内直接得出。结合 \(g(0)=g'(0)=0\)，积分两次得 \(g(\lambda)\le\lambda^2B^2/8\)，条件版本逐历史同理。无需独立复制假设。[1]

因此，对固定实数 \(\lambda\)，
\[
L_k(\lambda)=
\exp\left\{\lambda\sum_{s\le k}I_s(X_s-\mu)
-\lambda^2B^2N_e(k)/8\right\}
\]
为初值 1 的非负超鞅。坐标间独立或用户间独立没有进入证明。

令 \(\sigma_n\) 为第 \(n\) 次访问时间，允许为无穷。对有界停时 \(\sigma_n\wedge t\) 使用超鞅期望界，只保留 \(\{\sigma_n\le t\}\) 上非负项，再令 \(t\) 增大，得
\[
\mathbb E[L_{\sigma_n}(\lambda)\mathbf1\{\sigma_n<\infty\}]\le1.
\]
对 \(x>0,\lambda>0\)，Markov 不等式给出
\[
\mathbb P(\sigma_n<\infty,\bar X_n-\mu\ge x)
\le \exp\{-\lambda nx+\lambda^2B^2n/8\}.
\]
取 \(\lambda=4x/B^2\)，再对负偏差同理，
\[
\mathbb P(\sigma_n<\infty,|\bar X_n-\mu|\ge x)
\le2\exp(-2nx^2/B^2).
\tag{7}
\]
代入 (4)，右侧为 (3)。对有限 \(M,D\) 和全部正整数 \(n\) 并集即得 (6)。真实均值本在 (2) 内，区间相交不损失覆盖。宽度零的坐标直接成立。证毕。

此简单 confidence sequence 的宽度为 \(\sqrt{\log n/n}\) 量级，不声称最优。更紧的全时间方法已有文献；本稿不借未实现方法的常数。[2]

## 4. 量测区间、完整转移行与事后偏置

### 4.1 有界量测区间

若真实坐标 \(X_s\) 未精确读出，但每次保存的 \([\ell_s,u_s]\) 确定覆盖该次完整真实值，则 \(\bar\ell_n\le\bar X_n\le\bar u_n\)。用
\[
[L^0,U^0]\cap[\bar\ell_n-\varepsilon(n),\bar u_n+\varepsilon(n)]
\tag{8}
\]
仍在同一事件上覆盖真均值。使用的是潜在真实 \(X_s\) 的有界鞅条件；量测区间宽度不会因样本增多自动消失。若量测覆盖本身只有概率保证，必须另分风险并合并覆盖事件。

这一接口可容纳已证明覆盖完整同步同进程工作的保守资源上界，但不能把仅覆盖采样区间的 counter 差、遗漏 tail、子进程或延后工作，重标成完整请求资源。缺失部分保持 unknown，或另给真实有效的整体上界；本文不为 C32 尚未证明的成本归属补造证据。

### 4.2 转移单纯形与统一 TV 外界

后继须在冻结目录内，每次完整记录恰贡献一个 one-hot。若有终止或离开区域，须显式纳入状态／新模型；不能丢掉概率质量。经验行 \(\widehat P_e\) 是完整频数行，定义
\[
\mathcal P_e=
\{p:p_j\ge0,\ \sum_jp_j=1,\ L_{e,P_j}\le p_j\le U_{e,P_j}\}.
\tag{9}
\]
覆盖事件上 \(P_e\in\mathcal P_e\)。奖励、时间、资源分别保留区间。这个外包矩形可能包含不可能的联合参数，故可能保守；它不假设各坐标独立，也不是乘积分布。

选择区间内名义标量及属于 (9) 的完整名义概率行；普通精确观测可用经验均值。定义
\[
e_{r,e}=\max(\widehat r_e-L_{r,e},U_{r,e}-\widehat r_e),
\]
时间与资源同形。可计算的 TV 外界是
\[
e_{P,e}=\min\left\{1,\frac12\sum_{j=1}^m
\max(\widehat P_{e,j}-L_{e,P_j},U_{e,P_j}-\widehat P_{e,j})\right\}.
\tag{10}
\]

### 引理 2：数据依赖的函数也同时受界

对两完整概率行 \(p,\widehat p\) 和任意有限向量 \(h\)，
\[
|(p-\widehat p)h|
\le {\rm TV}(p,\widehat p)\,{\rm span}(h),
\qquad {\rm span}(h)=\max h-\min h.
\tag{11}
\]
证明：行差的总和为零，减去 \((\max h+\min h)/2\) 不改变左侧，再用 \(L^1\)–\(L^\infty\) 界。证毕。若遗漏 terminal 质量、两行不是同一归一化概率空间，不能直接使用只有 span 的界。

(10)–(11) 在覆盖事件上对每个 \(h\) 都是确定性不等式。因此偏置 \(h\)、返回势 \(V\)、策略及优化器内部选择可以依赖已见数据。不必把事后算出的 \(h\) 错当成预先固定函数再套标量集中界。允许事后选择的是策略和证书函数，不是重写 objective、encoder、范围或联合条件律。

## 5. 正时间与鲁棒返回门

从原目录中明确选择一个可用动作子目录 \(\mathcal A_i^{\rm cert}\)，每个状态非空；其列必须已观测，或有单独完整外部已知来源。没有被采用的未知列可以继续保留 unknown；不能把它们偷偷放进 zero-flow fallback。

要求所有证书内列的时间下界
\[
\underline t_e=L_{t,e}>0.
\tag{12}
\]
再给出一个有限非负向量 \(V\)、再生状态 \(\rho\) 和 \(\eta>0\)，使 \(V_\rho=0\)，且对每个 \(i\ne\rho\) 及所有可用动作，
\[
V_i-\sup_{p\in\mathcal P_{ia}}pV\ge\eta.
\tag{13}
\]
一个较易检查的充分门是
\[
V_i-\widehat P_{ia}V-e_{P,ia}{\rm span}(V)\ge\eta.
\tag{14}
\]
它可保守于精确的单纯形区间优化。\(V,\rho,\eta\) 可根据数据选择，但最终必须逐列检查；同一覆盖事件和 (11) 已对这些选择同时有效。

### 引理 3：共同返回与长期率的对应

在覆盖事件上，(13) 对真实列及任意使用该子目录的策略成立。对到达 \(\rho\) 的步数 \(\tau_\rho\)，停住后的势差给出
\[
\eta\,\mathbb E[\tau_\rho\wedge n]\le V_i,
\quad
\mathbb E_i\tau_\rho\le V_i/\eta.
\tag{15}
\]
**证明。** 在命中前每步的条件期望势下降至少 \(\eta\)，逐步求和并使用停后势非负，再令 \(n\to\infty\)。证毕。

有限状态链若存在不含 \(\rho\) 的闭常返类，从该类出发不可能命中 \(\rho\)，与 (15) 矛盾。因此每个固定平稳策略有唯一常返类，实际初态只影响暂态；允许周期性，不要求 Doeblin 混合。名义行属于同一集合，也满足返回门。没有从此自动推出很快的混合或很小的偏置 span。

固定一个证书内平稳策略后，令真实嵌入链平稳分布为 \(\nu_\pi\)。有界奖励／时间与固定条件均值使
\[
\frac1n\sum_{s<n}(R_s-r_{\pi,S_s})\to0,\quad
\frac1n\sum_{s<n}(T_s-t_{\pi,S_s})\to0
\quad\text{几乎必然}.
\]
可直接用有界鞅差尾界及可求和的指数尾作 Borel–Cantelli。有限 unichain 的状态频率收敛到 \(\nu_\pi\)，于是
\[
\frac{\sum_{s<n}R_s}{\sum_{s<n}T_s}
\longrightarrow
\lambda_\pi=\frac{\nu_\pi r_\pi}{\nu_\pi t_\pi}.
\tag{16}
\]
由 (12)，分母的每步平均下界为正，累计时间发散，不会把无限零时间跳转当作合法物理收益。资源同理。这给出完整决策端点的长期 physical-time 率；任意周期内部 wall-clock 截止仍须另控未完成边界。

策略可以由训练历史选出，但采用后本命题将它固定；条件于采用历史再使用同一核。持续变化的在线策略不是一个固定平稳策略，不能直接套其某个平稳分布。不断编辑需分 epoch／固定驻留段或另证时变过程界。

## 6. 实际编码策略的 Poisson 误差界

令 \(\pi(a|i)\) 是实际编码并读回的概率表；每行非负、和精确为 1，且只使用证书子目录中的合法动作。定义名义策略列
\[
\widehat P_{\pi,i}=\sum_a\pi(a|i)\widehat P_{ia},\quad
\widehat r_{\pi,i}=\sum_a\pi(a|i)\widehat r_{ia},\quad
\widehat t_{\pi,i}=\sum_a\pi(a|i)\widehat t_{ia},
\]
资源同形。相应误差半径可取
\[
e_{r,\pi,i}=\sum_a\pi(a|i)e_{r,ia},\quad
e_{t,\pi,i}=\sum_a\pi(a|i)e_{t,ia},\quad
e_{P,\pi,i}=\sum_a\pi(a|i)e_{P,ia}.
\tag{17}
\]
TV 的凸性保证最后一式有效。可以再与 1 取小，但不是必要条件。真实策略时间满足
\[
t_{\pi,i}\ge \underline t_{\pi,i}:=\sum_a\pi(a|i)\underline t_{ia},
\qquad \underline t_\pi=\min_i\underline t_{\pi,i}>0.
\tag{18}
\]

在名义模型上计算一个率 \(\widehat\lambda_\pi\) 和偏置 \(h_\pi\)，完整记录残差
\[
\rho_{\pi,i}
=
\widehat r_{\pi,i}-\widehat\lambda_\pi\widehat t_{\pi,i}
+\widehat P_{\pi,i}h_\pi-h_{\pi,i}.
\tag{19}
\]
精确 Poisson 解使 \(\rho=0\)。若使用近似计算，须取得真实残差的认证上界；不能把计算出来的小浮点数当作无误差证明。名义率、偏置、残差和下面的上界必须绑定同一实际策略字节。

### 定理 4：真实 reward/time 与名义率的差

在此前覆盖和结构门上，记真实策略的平稳分布为 \(\nu_\pi\)，并令
\(\Delta P=P_\pi-\widehat P_\pi\)、\(\Delta r=r_\pi-\widehat r_\pi\)、\(\Delta t=t_\pi-\widehat t_\pi\)。有精确恒等式
\[
\lambda_\pi-\widehat\lambda_\pi
=
\frac{\nu_\pi[
\Delta r-\widehat\lambda_\pi\Delta t+
\Delta P\,h_\pi+\rho_\pi]}{\nu_\pi t_\pi}.
\tag{20}
\]
从而
\[
|\lambda_\pi-\widehat\lambda_\pi|
\le
B^R_\pi:=
\frac{\max_i\{
|\rho_{\pi,i}|+e_{r,\pi,i}
+|\widehat\lambda_\pi|e_{t,\pi,i}
+e_{P,\pi,i}{\rm span}(h_\pi)\}}
{\underline t_\pi}.
\tag{21}
\]

**证明。** 由 (19) 重排
\[
r_\pi-\widehat\lambda_\pi t_\pi
=
h_\pi-P_\pi h_\pi+
[\Delta r-\widehat\lambda_\pi\Delta t+\Delta P h_\pi+\rho_\pi].
\]
左乘真实 \(\nu_\pi\)，用 \(\nu_\pi P_\pi=\nu_\pi\) 消掉第一项，再除以正的 \(\nu_\pi t_\pi\)，即 (20)。逐坐标用 (10)–(11)、(17) 和 (18)，得 (21)。证毕。

该恒等式保留真实平稳分布，没有把名义占用流假装成真实流；没有要求 holding time、奖励或后继独立。近似残差在本符号定义下以加号出现。

### 每项资源须独立处理

对资源 \(\ell\)，把奖励换成 \(c_\ell\)，计算对应名义资源率 \(\widehat C_{\pi,\ell}\)、偏置 \(h^C_{\pi,\ell}\) 和残差
\[
\rho^C_i=\widehat c_{\pi,i,\ell}
-\widehat C_{\pi,\ell}\widehat t_{\pi,i}
+\widehat P_{\pi,i}h^C-h^C_i.
\]
则
\[
|C_{\pi,\ell}-\widehat C_{\pi,\ell}|
\le B^C_{\pi,\ell}
=
\frac{\max_i\{
|\rho^C_i|+e_{c_\ell,\pi,i}
+|\widehat C_{\pi,\ell}|e_{t,\pi,i}
+e_{P,\pi,i}{\rm span}(h^C)\}}
{\underline t_\pi}.
\tag{22}
\]
不能把 reward 的偏置或误差界直接拿来替代资源偏置，也不能把奖励单位和 CPU、字节或费用混在同一未定义标量中。

## 7. 候选和 baseline 的同时有效采用条件

设实际编码候选为 \(\pi_c\)，实际编码 baseline 为 \(\pi_b\)。两者使用相同的冻结状态／核／objective／epoch，且都通过完整合法动作、覆盖、返回和正时间门。分别计算 (19)–(22)。定义
\[
\Delta_{\rm low}
=
\widehat\lambda_c-\widehat\lambda_b-B^R_c-B^R_b,
\qquad
U^C_{c,\ell}=\widehat C_{c,\ell}+B^C_{c,\ell}.
\tag{23}
\]
给定事先明确的最小改进 \(\gamma>0\) 和原资源上限 \(b_\ell\)，仅当
\[
\Delta_{\rm low}\ge\gamma,\qquad
U^C_{c,\ell}\le b_\ell\quad\text{对全部 }\ell
\tag{24}
\]
时输出条件统计证书。

### 定理 5：后选择与反复查询不破坏该合同

以概率至少 \(1-\delta\)，在本固定 epoch 内，所有使用当前或此前冻结快照而通过这些门的候选／baseline 对，都满足
\[
\lambda_c-\lambda_b\ge\gamma>0,\qquad C_{c,\ell}\le b_\ell.
\tag{25}
\]

**证明。** 定理 1 给出单一事件，统一覆盖所有列、坐标、次数。该事件上，所有策略混合、所有 \(h,V\) 的不等式均为确定性关系，且 (20)–(22) 对任何通过结构门的策略成立。故无论策略、偏置、快照或停止时刻如何依赖数据，三角不等式都给 (23)–(25)。不需要候选和 baseline 使用独立数据，也不需要为同一完整置信集合上的每次确定性查询再分一份风险。证毕。

这不是把后选择当作免费获得信息：未观测列、宽区间、近临界大 span 或错误模型假设依然可能使 (24) 无法成立。baseline 若没有本轮有效误差界，就不能只减候选一边的 \(B\)。若另要证明 baseline 本身满足当前资源上限，也必须单独检查其上界；失败不授权系统自动切换任何版本。

更换目录、objective、encoder、epoch 或置信程序不能继续借用这份风险。对多个事先编号的 epoch，可分配 \(\delta_e=\delta_{\rm total}/[e(e+1)]\)，或其他可求和、使用前登记的预算。不能每次看见失败后重置一个新的 \(\delta\) 而声称全系统仍是原风险。本数学风险合同不替代现有 owner 的选择、当前性、曝光、统计账本或结算事务。

## 8. 编码、当前性与模型漂移

### 8.1 物化后重算

一个名义最优占用流可以提议有理策略，但执行表可能使用 Q 格式、阈值、动作排序或 tie 规则。正确流程是先冻结实际编码表，验证完整动作集、非负性和逐行和，再重新组合 \(\widehat P_\pi,\widehat r_\pi,\widehat t_\pi,\widehat c_\pi\)，重算真实残差上界及 (21)–(24)。若编码增加了某个原零概率动作，该动作也必须有合格观测／独立已知列并通过返回门。

同一统一集合覆盖所有策略，所以确定性编码本身不再花统计风险；但不能借此忽略其实际资源超限。原 occupancy 例题中极细的概率舍入仍可越过紧约束。没有足够 margin 时，正确输出是拒绝，而不是给成本上限添加未经授权的容差。

若采用舍入误差解析界，也必须同时纳入统计误差和数值残差；重算实际策略通常更易审计。取整不等于原编码类型的生产资格，策略字节也不产生选择权。

### 8.2 变化的是策略，还是列本身

固定列下改变路由概率，可以复用本 epoch 的列置信集合。改变 Cell 权重、encoder、提示模板、工具行为、objective、状态聚合或资源定义，可能改变 \(\mathsf K_e\)。即使动作名字相同，也不能沿用旧列的窄区间。

若有独立成立的漂移界，例如
\[
|r'_e-r_e|\le d_{r,e},\quad |t'_e-t_e|\le d_{t,e},\quad
{\rm TV}(P'_e,P_e)\le d_{P,e},
\]
可把它们与原统计半径相加，对新时间下界、返回门、偏置界和资源条件重新验证。该漂移界须有自己的来源与适用窗口；本稿不从训练残差或版本摘要推导它。无此界则开启新 epoch，旧样本只保留历史来源，不给新列统计资格。

漂移检测通过不等于已证明未来不漂移，也不能保证变化发生瞬间的零延迟发现。全时间覆盖是对同一固定核的全部访问次数有效，不是对任意时变核都有效。

### 8.3 覆盖概率的含义

\(1-\delta\) 是全程序同时覆盖的频率保证：错误接受的集合包含于置信事件失败。它不是“条件于某个罕见通过事件，成功概率必为 \(1-\delta\)”的后验声明。有限日志也无法逐字节验证固定条件律这一统计前提。证书应分别记录前提来源、机械门结果、风险预算和未验证的生产边界。

## 9. 固定决策窗口与一次编辑开销

长期率不等于任意短期用户收益。固定一个实际编码策略 \(\pi\)、采用前已确定的正整数 \(N\)，以及已知或已冻结的初始分布 \(\alpha\)。令
\[
\epsilon_i=
\Delta r_i-\widehat\lambda\Delta t_i+\Delta P_i h+\rho_i.
\]
在同一未来真实核下，条件期望逐步望远镜求和：
\[
\mathbb E_\alpha\sum_{s<N}R_s
-\widehat\lambda\,\mathbb E_\alpha\sum_{s<N}T_s
=
\alpha h-\mathbb E_\alpha h(S_N)
+\mathbb E_\alpha\sum_{s<N}\epsilon_{S_s}.
\tag{26}
\]
这里 \(\alpha h\) 是随机初态偏置的期望，不把随机初态写成一个无条件固定值。证明只使用每步联合结果的条件均值，不需要时间与奖励独立。

设 (21) 分子为 \(E_\pi\)，即 \(B^R_\pi=E_\pi/\underline t_\pi\)。由 (26) 和正时间，
\[
\left|
\frac{\mathbb E\sum_{s<N}R_s}{\mathbb E\sum_{s<N}T_s}
-\widehat\lambda_\pi
\right|
\le
B^R_\pi+\frac{{\rm span}(h_\pi)}{N\underline t_\pi}.
\tag{27}
\]
资源用自己的偏置同理。候选与 baseline 比较还须分别减掉各自的端点项；若使用不同 \(N_c,N_b\)，使用相应两个分母，不能只补一边。

(27) 是“期望总奖励／期望总时间”，不是 \(\mathbb E[(\sum R)/(\sum T)]\)，不是随机停止次数，也不是固定 wall-clock 截止的已完成子集。\(N\) 可由采用前数据选定，但不能依据未来奖励作任意停止后仍套此固定 N 公式。后一类停止需另行证明。

对物理时间截止，未完成周期还可能有时间、奖励和成本。完整周期累计奖励有界，不一定意味着每个周期片段的累计奖励有界：正负奖励可先大幅增加再相抵。要给 wall-clock 窗口保证，必须声明奖励入账时点，并提供真实的未完成片段界或另一个正确模型；不能直接丢弃末尾。

### 编辑与评价不是免费动作

设本次编辑、收集、评价、物化、持久化、通信的额外时间为 \(T_{\rm edit}\)，在同一奖励单位下可定义的额外损失为 \(L_{\rm edit}\)。对完成 N 次使用的一个明确比率对象，
\[
J^{\rm net}_{\pi,N}
=
\frac{\mathbb E\sum_{s<N}R_s-L_{\rm edit}}
{T_{\rm edit}+\mathbb E\sum_{s<N}T_s}.
\tag{28}
\]
没有单位换算合同，CPU、字节或货币不能直接放进奖励分子。一次费用也不能未经摊销从一个 rate 中减去。

若 \(T_{\rm edit}\ge0,L_{\rm edit}\ge0\) 是固定已知量，(27) 给 \(F_L\) 作为使用阶段比率下界，且预期总时间 \(D\in[D_L,D_U]\)，则可取 \(D_L=N\underline t_\pi\)、\(D_U=N\max_i\sum_a\pi(a|i)U_{t,ia}\)，并有
\[
J^{\rm net}_{\pi,N}\ge
\min_{D\in\{D_L,D_U\}}
\frac{F_LD-L_{\rm edit}}{D+T_{\rm edit}}.
\tag{29}
\]
因为右侧函数关于 D 的导数符号由 \(F_LT_{\rm edit}+L_{\rm edit}\) 决定，在区间上单调或恒定，所以端点足够；奖励下界可以有符号。若编辑时间也只有一个有效区间，对 D 与编辑时间两个区间的四个角点取最小；对损失使用有效上界。分母须处处严格为正。

额外资源按同样声明的总量和时间计算上界。baseline 若也承担评价或切换开销，要对应计入。即使 (29) 比另一固定 N 对象更好，也不是一个已证明的“相同 wall-clock 预算真实用户任务收益”比较；相同窗口、初始化、未完成动作和成本归属必须另行对齐。

## 10. 明确反例与拒绝原因

### 10.1 多用户复制同一随机观测

令 \(Z\sim{\rm Bernoulli}(1/2)\)，把同一个 Z 复制到 n 个账号。经验均值始终是 0 或 1，离真实边际均值 \(1/2\) 的误差始终为 \(1/2\)。把 n 当独立样本会给出趋零区间且必错。第一次之后，后续值相对于实际历史的条件均值已经是 Z，不再是 \(1/2\)，所以违反 (1)。不同用户 ID、同运营商多个 Cell 或多个存储副本不能修复这一点。

### 10.2 只记成功或快完成

真实奖励为等概率 0/1，只保留 R=1 的日志，经验均值恒为 1。或只在固定截止前收取快完成动作，holding time 被结果依赖地筛选。授权可见性不等于采样无偏。已知且可预见的预先抽样，在条件律保持时可进入本定理；按结果选择性保留不行。

### 10.3 事后 h 的虚假标量置信界

后继状态在 d 个值上均匀，观察 n 次后令 \(h_j=1\) 当且仅当 j 曾出现。经验平均为 1，真实 \(P h\le n/d\)。取 \(d=100n\)，差至少 \(99/100\)，对每份数据成立。若把这个事后 h 当预先固定函数套 \(O(n^{-1/2})\) 标量界，就会错误地宣称误差很小。完整 P 坐标或另一个真正对函数类统一的界不可省。

### 10.4 未访问动作

一个动作从未被执行。两套模型在所有已见列上完全相同，但该未见动作的奖励、时间或资源分别取其允许范围的不同值。观测日志无法区分它们。把 N=0 的均值设为零、沿用邻居的均值或复制 teacher 的另一条轨迹，没有统计根据。额外结构假设若要共享信息，须另行声明和证明。

### 10.5 奖励／时间相关时的错误平均

联合结果以相同概率为 \((R,T)=(1,1)\) 或 \((0,3)\)。真正的周期长期率是
\[
\mathbb ER/\mathbb ET=(1/2)/2=1/4,
\]
而逐次比率的平均是 \(\mathbb E(R/T)=1/2\)。两者不是同一目标。打散配对、把每次调用当相同持续时间，或把平均单次效率当长期物理率都会改变结论。

### 10.6 很小的 P 误差也可能有常数量级率误差

名义链
\[
\widehat P=\begin{pmatrix}1-\epsilon&\epsilon\\
\epsilon&1-\epsilon\end{pmatrix},\quad
r=(0,1),\quad t=(1,1),\quad0<\epsilon<1/2
\]
的率为 \(1/2\)，取 \(h=(0,1/(2\epsilon))\)。把真实第二行的返回概率改为 \(\epsilon/2\)，真实率为 \(2/3\)，差为 \(1/6\)。行 TV 仅为 \(\epsilon/2\)，但乘以 span 后为 \(1/4\)。忽略偏置 span 或近临界放大，会把微小转移误差误写成微小收益误差。

### 10.7 用旧 epoch 的窄区间覆盖新模型

过去的动作总给奖励 1，后来版本全部改成 0。旧样本越多，只会使旧均值区间越窄；没有有效漂移界时，它不覆盖新版本。时间一致性不能证明分布不变。

### 10.8 终止、复位和概率质量

不能把终止概率从 P 中删去后继续使用 (11)；行差总和不为零时 span 界不成立。把 terminal 加入状态也不自动得到可用的长期任务收益：吸收后长期奖励可能为零，零时间吸收循环还会触犯正时间门。要把多次任务作为再生周期，必须存在真实、授权、计时计费的任务启动／复位；否则使用终止型累计占用模型，不能为了提高 useful work 自造免费循环。

## 11. 可以落实的最小数据合同与伪代码

本稿不新建平行全局 ledger、并行 runtime 或授权系统。由现有 owner 的可验证记录与持久化快照导出只读统计输入；去重和撤销沿用原权威 namespace，研究脚本不重新签发资格。

| 对象 | 最少绑定 | 缺失时 |
|---|---|---|
| 目录 | 状态、完整动作顺序、legal set、model/encoder/objective/epoch、单位和范围 | 拒绝跨目录合并 |
| 单次动作 | 原 owner/event/attempt 身份、预动作状态与动作、揭示序号、可见权限、父调用与重试语义 | unknown；文件行数不是样本数 |
| 完整结果 | 后继 one-hot、完整 reward/time/resource 或有效量测区间、尾部／子进程范围 | pending 或 unknown |
| 采样合同 | 可预见选择、完整实际历史、固定核假设、缺失机制和并发揭示规则 | 不给统计资格 |
| 摘要 | 每列 N、全部后继计数、标量端点总和、原始来源索引与唯一 snapshot | 不补造缺失数 |
| 风险 | 原目录 M、坐标 D、epoch 风险、次数分配与旧预算 | 不重置风险 |
| 候选 | 实际概率字节、动作含义和顺序、baseline、返回势、残差、所有上界 | 不用名义候选替代 |
| 当前使用 | 原选择、CURRENT、授权、撤销、回滚与结算门 | 数学证书不给权限 |

不同 run 的同一真实动作副本不能计两次。retry 是否为新样本，取决于是否确实产生新的完整随机观测并满足条件律，不能仅由 request ID 变化决定。失败按原 objective 的既定语义记录，不能临时把缺失奖励填成零。

收集者可在预动作、结果未知时基于授权和已知历史决定采集，只要固定条件均值仍成立。结果后的授权撤回或保留策略若改变样本集合，不能把任意删行当原访问前缀；须保留合法可用的统计合同或重新论证。不能为统计完整性绕过数据权限。

以下是接口伪代码，不是本轮已运行实现：

~~~text
freeze_catalog_and_risk(original_owner_descriptor, delta_epoch)
  verify complete finite catalog, fixed semantic pins, ranges and units
  register risk-allocation version before observing included outcomes

append_authorized_complete_record(record)
  verify original authority, epoch, pre-outcome action and reveal order
  require full result or proven measurement enclosure; else pending/unknown
  do not advance a protected reveal prefix past unresolved eligible records
  never skip unresolved records because of their outcome or completion speed
  invalidate the statistical epoch on an observed range violation; do not
         drop that row or clip its raw value to make the old contract look valid
  retain full successor mass, including declared escape/terminal states
  use existing owner to reject duplicate underlying observation identities
  update exact counts, one-hot counts and scalar endpoint sums
  persist through original owner's normal transaction

build_confidence_snapshot(summary)
  freeze one immutable summary and all counts
  N == 0 -> UNKNOWN_DATA
  construct outward intervals and complete probability sets
  preserve full risk definition, not a rounded confidence percentage

propose_and_materialize(snapshot, baseline)
  proposal may depend on all snapshot data
  freeze actual encoded candidate and baseline tables
  verify full action meaning/order and exact normalized rows

verify_conditional_improvement(snapshot, tables, certificate)
  require every used action, including zero-flow-state fallback,
          to have observed or independently known-column evidence
  verify positive time and robust common-return inequalities
  recompute mixtures for actual tables
  verify every reward/resource Poisson residual with outward arithmetic
  subtract BOTH candidate and baseline reward error bounds
  compute every resource upper bound
  reject unless required positive improvement and unchanged caps hold
  output CONDITIONAL_STATISTICAL_CANDIDATE with assumptions and origins
  do not select, activate, authorize effects or settle payment
~~~

### 数值可验证性也须落地

计数、概率、单位和范围采用明确格式。把实际浮点值作为其精确二进制有理数检查，和声称浮点运算没有误差是两回事。残差、绝对值、span、乘积、正分母和最终比较均须向外舍入或精确计算。无法确定符号、精度或完整行和时返回 unknown。

(4) 的 log 和平方根可用较保守的纯有理上界：令
\[
x=2MD\,n(n+1)/\delta>1,
\]
取整数 \(b\ge0\) 满足 \(2^b\ge x\)。因为 \(\log2<1\)，\(\log x\le b\)。固定正整数网格 q，用整数比较找到非负整数 j 满足
\[
2n\,j^2\ge q^2b.
\]
则
\[
\varepsilon_{\rm rational}=B\,j/q
\ge B\sqrt{\log x/(2n)}.
\tag{30}
\]
替换 (4) 只会变宽，不损失覆盖。保存 b 的幂比较、j 的平方比较及端点计算原件；计数、位宽或资源不足仍拒绝，不截断。本轮没有运行该构造，也没有将其称为 HIA 原生资格。

## 12. 实际成本、样本覆盖与参与者增长

统计层不是免费动作。完整转移摘要需要 \(O(M(m+K))\) 个计数／端点总和；原始来源去重与审计索引另计，摘要不能自动证明没有重复。单次 one-hot 可只更新一个后继计数，标量更新为 \(O(K+1)\)；授权、完整性、落盘和消息成本不包含在此算术阶数内。

全目录置信集合和鲁棒返回检查通常需 \(O(M(m+K))\) 标量工作。每个策略先组合行；密集实现可能以 \(O(m^3)\) 算术量解线性系统，再为奖励及 K 项资源计算偏置／残差。分解复用或稀疏结构可节省工作，但实际时间、内存、位宽、病态条件和通信都须另测，不能从阶数直接推断训练优势。

简单全坐标界的转移半径可能接近
\[
\frac m2\sqrt{\log(2MD\,n(n+1)/\delta)/(2n)}
\]
再与 1 取小。维度大或访问不均匀时会很保守。更紧的向量／方差自适应方法需要新的已实现、已审合同，不能把未来改进写进本证书。

有效增长要求新记录属于当前目标核，有合法来源、正确揭示和新的有效信息，并覆盖候选所需列。用户复制旧记录、新 Cell 只覆盖无关动作，或并发改变原时间／资源核，都不会自动带来可用改进。

近临界 circuit 的偏置 span 可能很大，同样的 P 误差被放大；样本、通信精度和返回 margin 的要求相互关联。即使置信半径变小，区间中心仍会移动，具体候选下界不必逐次单调。本定理保证通过完整门的候选受界，不保证每次编辑、每次分类 utility 或成本净收益更好。

其他 Agent/MCP 的授权轨迹可以提供动作和上下文，却未必提供真实有用性奖励。若记录的是模仿教师选择的分数，统计保证只针对这个指标。要称任务收益，仍需固定、有效、完整的任务评价合同。本层补上“未知有限列到可验证控制修改”的条件桥梁，不能独自推出新 foundation model。

## 13. 适用边界、来源与交付状态

本稿只覆盖有限、冻结且充分的状态／动作目录和固定有界联合条件律。未知 reward 定义、未访问动作、任意删选、任意异步采样、跨版本混池、未量测尾部、一般时变策略及未完成周期收益都不自动受保证。正式系统仍使用原 owner 的授权和采用入口；本稿没有部署 ledger、运行科学测试或写入生产参数。

基础方法和来源：

1. W. Hoeffding, “Probability Inequalities for Sums of Bounded Random Variables”, Journal of the American Statistical Association 58(301), 13–30 (1963), DOI https://doi.org/10.1080/01621459.1963.10500830 。本轮核对原论文题页和指数矩引理页；原件镜像：https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf 。条件化、可预见访问、停时和全次数并集已在 §3 自足证明，不把原独立样本定理无条件套到相关日志。
2. S. R. Howard, A. Ramdas, J. McAuliffe, J. Sekhon, “Time-uniform, nonparametric, nonasymptotic confidence sequences”, Annals of Statistics 49(2), 1055–1080 (2021), DOI https://doi.org/10.1214/20-AOS1991 ，作者稿 https://arxiv.org/abs/1810.08240 。本轮核对作者页、摘要、期刊信息和 DOI；全时间置信序列是方法背景，不声称使用其中未经实现的最紧界。当前作者稿页面另列 2026 年修订，不将本稿简单并集界写成该修订的特定结果。
3. 本线程 occupancy candidate002 理论 SHA256 为 7e48f67ea95033ee89835c80281793615ddacbe785c29a2f94ea38c17cbee05d，完整 source-only 包 Hepta Git blob 为 46cb1a40e43589b658ecafcd44261076fe0dc7d9。本稿复用其自足证明的有限物理时间模型，新增访问置信、后选择、量测区间和未知列门；未改变该包，不借其后续运行计数。

交付是中文证明、最小数据合同、伪代码和反例。独立代理对访问半径、TV/span 归一化、近似 Poisson 符号和双边 baseline 误差作了窄公式复核，范围在 AUTHORING_RECEIPT 中登记；目前没有本稿全篇独立审阅原件。本稿没有产生实际样本数、通过案例数、CPU/RSS、用户收益或采用资格。
