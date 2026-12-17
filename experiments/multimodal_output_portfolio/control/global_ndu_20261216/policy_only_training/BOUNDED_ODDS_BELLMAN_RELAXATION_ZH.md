# 有界 odds 的 Bellman 放松与受限策略最优性距离

## 1. 本页关闭的接口与固定对象

固定原 teacher 的 encoder、Hepta count/gap transition、decoder、外部 one-hot 质量、资源费用和 gamma=1。这里只优化85个 categorical policy 参数；原62个其余参数保持冻结。目标是固定 eta>0 的一次完整轨迹 entropic CE，等价于最小化正 partition Z=E exp(-eta R)。这是已声明 NDU 子类，不是任意非线性递归 aggregator。

本页给出：逐状态 bounded-odds 线性分式最小化、其 Bellman 放松方向、有限误差区间如何给原 shared85 类的最优性距离，以及一个仅整数的候选 HIA 接口。没有运行新的 actor、RNG、积分、oracle、HIA 或训练；原首轮结果和接受条件不改变。

源锚：actor 39a098712a83959c9484a92588299a60b7d1aa37；policy-only 接线 e608fb62e6bfd9df7615c1b3eb3be48bbd24cae5 / ab1ab98344b197e59ffae591afb2c5a2ec3bfba3；原计划 d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c。固定候选构造3736c521fb499dacdf4317bab1a2a0044112aadb及其129项正聚合，只供候选值界。

## 2. 概率类与线性分式表示

在一个有 K>=1 个合法动作的 paid decision，令 ell_i=1.5*tanh(raw_i)。有限实数参数给 ell_i in (-1.5,1.5)，所以任意两个合法动作满足

\[
p_i/p_j=\exp(\ell_i-\ell_j)<e^3=:R_*.
\]

取闭的放松集合

\[
\mathcal P_R=\{p:\ p_i\ge0,\ \sum_i p_i=1,\ p_i\le R p_j\quad\forall i,j\},
\qquad 1\le R<\infty.                                      \tag{1}
\]

这是非空紧凸多面体；任一 p 都严格正，否则一个零坐标会迫使全部坐标为零。它精确等于

\[
p_i=w_i/\sum_jw_j,\qquad w\in[1,R]^K.                       \tag{2}
\]

反向证明取 w_i=p_i/min_j p_j；正向由两个 w 的比值不超过 R 得到。闭包允许达到 odds 边界，原有限 tanh 参数只产生其内部的一部分。

对有限 action-value q_i，定义

\[
T_R(q)=\min_{p\in\mathcal P_R}\sum_i p_iq_i.
\]

q 可以是任意有限实数向量；本页 Bellman 的实际 q 为正 partition 值。

## 3. 顶点与排序前缀公式

固定除 w_i 外的其余坐标，

\[
\frac{\partial}{\partial w_i}\frac{\sum_jw_jq_j}{\sum_jw_j}
=\frac{\sum_{j\ne i}w_j(q_i-q_j)}{(\sum_jw_j)^2}.
\]

其符号不依赖 w_i。逐坐标取不增目标的一端，得到至少一个 w_i in {1,R} 的全局最小值；导数为零时取任一端都不变。

将 q 排为 q_(1)<=...<=q_(K)。若恰有 k 个权重为 R，分母固定，最小分子必须把 R 分给最小的 k 个 q：交换一个错误排序的高/低权重，使分子减少 (R-1)(q_i-q_j)。因此

\[
\boxed{
T_R(q)=\min_{0\le k\le K}
\frac{R\sum_{i\le k}q_{(i)}+\sum_{i>k}q_{(i)}}{kR+K-k}.
}                                                           \tag{3}
\]

k=0 与 k=K 都是 uniform；保留这两个重复候选不影响正确性。R=1 时全部候选相同。K=1 时 T_R(q)=q_1。固定排序和最小 k 的 tie-break 可以给出可测 selector。

这只是小的精确 action-mixture 最小化，不是搜索 shared 神经参数的闭式解。p 表示一次 decision 中互斥动作的概率，单条轨迹实际只执行一项；它不等于同一时刻同时投入多个生成通道的算力配比。后者需要另行声明 joint dynamics 和 action 语义。

## 4. 保序、R 区间和误差方向

由 (1) 直接得到：

- q<=q' 逐坐标成立时，T_R(q)<=T_R(q')。
- R 增大使可行集扩大，所以 T_R(q) 非增。
- |T_R(q)-T_R(q')|<=||q-q'||_infinity。
- 对 a>=0，T_R(aq)=aT_R(q)；加共同常数 c 给 T_R(q+c1)=T_R(q)+c。

因而若真实 q_i in [l_i,u_i]、R in [R_L,R_U] 且1<=R_L<=R_U，

\[
T_{R_U}(l)\le T_R(q)\le T_{R_L}(u).                        \tag{4}
\]

两端须分别排序各自输入，不假设未知真实 q 的排序固定。区间宽度或排序不确定不会改变 (4) 的方向。

这里的1-Lipschitz是局部混合算子对 action-value q 的性质。若 q=E[e^{-eta r}Z_next]，Bellman 对 Z_next 的 sup-norm 系数还包含 sup_a E[e^{-eta r}]；负费用可使该系数大于1，不能把局部结论当成整个动力学自动非扩张。

## 5. 完整可观测状态、预算和 STOP

本节假设状态包含原问题的信息充分量：prompt/context、各通道 gap、电压与最后 count、固定通道参数、剩余可用预算、已发生的访问数以及需要的控制历史。若更一般任务有不可观测偏好或中间奖励，必须先接已证明的信息态合同；本页不会用一个未经证明充分的 encoder 替代完整状态。

原 teacher 在初始化时扣 c_init 并保留 c_dec。记 r 为保留 decoder 后用于实际 policy/refinement 的剩余整数预算，k 为已完成 refinement 次数。资源扣费 c 与效用收费 f 分别记录。

若 k=H，或没有任何 j 满足 c_policy+c_j<=r，强制终止，不调用 policy、不生成 STOP 概率因子、不收 policy 费。否则先执行并支付一次 policy 调用，再以 {STOP} 加可负担 refinement 为合法动作集。显式选择 STOP 已付 policy 费。decoder 的 reserve 在真正终止时消费且只消费一次，其效用收费仍须进入终端回报。

令终端质量为 Q(s)，则从当前状态结束的 partition 为

\[
G(s)=\exp[-\eta(Q(s)-f_{\rm dec})].
\]

对于一个 paid decision，STOP 与 refinement 的 action-value 分别为

\[
q_{\rm STOP}(s)=e^{\eta f_{\rm policy}}G(s),
\]
\[
q_j(s)=e^{\eta(f_{\rm policy}+f_j)}
       \int Z(s')P_j(ds'\mid s).                          \tag{5}
\]

其中 s' 更新剩余预算、访问数、被选通道的 count/gap，并保留其余通道。若存在额外已声明的阶段奖励，则用相应联合因子 E[e^{-eta r_j}Z(s')]；不能把相关的 reward 与 next-state 期望拆开。

gamma=1 的所有金额在同一 root 单位。物理 duration 不自动成为折扣或资源时钟。初始化的共同效用收费在根乘 e^{eta f_init}，不在 (5) 重扣。

## 6. Bellman 放松与包含关系

令 Z_relax 在强制终止处等于 G，在 paid decision 处满足

\[
Z_{\rm relax}(s)=T_{R_*}\big(q[Z_{\rm relax}](s,\cdot)\big). \tag{6}
\]

固定有限 H 或严格正整数 decision/refinement cost 给出有限决策 rank；可按该 rank 递推。假设转移、终端及合法图可测、值有限，有限动作排序与固定 tie-break 给出可测 selector。该放松允许不同状态独立选择 p，因此可按观察历史拼接。

每个原 shared85 策略 pi_phi 在所有实际 paid state 都属于 P_(R*)。由正核与向后归纳，

\[
Z_{\rm relax}(s)\le Z_{\pi_\phi}(s)\quad\text{对所有 }\phi.
\]

令 Z_85^*=inf_phi Z_pi_phi 为同一 root 目标的最优 partition；固定候选在该参数类内。于是

\[
\boxed{Z_{\rm relax}\le Z_{85}^*\le Z_{\rm candidate}.}     \tag{7}
\]

允许更大 R>=e^3 只会进一步降低左端，仍是合法但可能较松的乐观界。

本节的 oracle 是一个数学放松，不声称逐状态最优 p 能由同一85参数同时表达。若在线计算 q 或排序需要额外真实工作，也须按部署账本收费；忽略这些额外 oracle 开销只会使乐观上界更乐观，不能由此宣称可部署同等成本的最优控制器。

## 7. 从数值区间到类内最优性距离

需要全合法状态及完整未来策略的覆盖。给定已证明

\[
0<L_{\rm relax}\le Z_{\rm relax},\qquad
Z_{\rm candidate}\le U_{\rm candidate}<\infty,
\]

就有

\[
0\le {\rm CE}_{85}^*-{\rm CE}_{\rm candidate}
\le \frac1\eta\log\frac{U_{\rm candidate}}{L_{\rm relax}}.  \tag{8}
\]

若左端数值包络为0，当前证据不给有限对数 gap；不能静默改成正 epsilon。若计算得 U_candidate<L_relax，须核区间或目标合同不一致，不能裁成零掩盖矛盾。

候选的模型误差、浮点误差、截尾遗漏及有限 lambda 转移须先进入其 U；relax 的状态/转移/primitive 误差须进入其 L。一个点的 q 误差或经验均值不能充当全策略覆盖。

多个 prompt 必须沿声明的同一个 joint-root partition 加权。若用 normalized partition，比值的共同基准须一致；本 teacher 的 static 回报对16点相同，所以共同正尺度会在 (8) 抵消。一般 prompt-dependent 基准不能各自无权归一后冒称同一目标。

## 8. 原129项候选聚合不能直接改成全类 oracle

固定 pi_infinity 构造的动作概率只依 quadrant 和最近 count 是否为零，不依 gap。因此其旧 count 可分组，未再访问通道的 gap 可边缘化，得到17个0D、10个1D、1个2D骨架及129个正因子图。

一般 shared85 策略使用 g/v 特征；逐状态放松又可依赖完整精确 count 与状态。即便某条最终动作路径不重访一个通道，之前关于是否重访的选择仍可能取决于该通道已观察 gap。正 count 之间的终端质量也不完全相同。

所以不能只把原129项中的固定 policy 系数换成 (3)，就声称得到 (6)。合法做法是对完整状态给统一 action-value 包络；或另行证明一个更乐观的状态/信息放松，并保留其上下方向。原固定候选的 U 仍可复用，不替代独立构造的 L_relax。

## 9. 最大值存在性与神经训练范围

原 phi in R^85 非紧；例如 tanh 饱和边界一般只能沿发散参数逼近。故 CE_85^* 应解释为 supremum，不自动存在一个 finite phi 实际取得它。

若另外限制非空紧参数集 Phi，并证明 phi->Z_pi_phi 连续，则极值存在。本固定有限决策、冻结动力学与有界回报情形下，给定共同历史的 policy 连续、合法 mask 不随 phi 改变，有限路径的支配收敛是一条充分证明路线。

紧性不等于凸性，不给 SGD 全局收敛；当前一次 update 及观测到的负于 static 结果都不被 (8) 改写。真正 static STOP 跳过 policy 调用，与付费随机策略类使用不同的调用账本，比较时须保留该差别。

## 10. 一个尚未执行的整数 HIA 接口

取一个独立、精确的演示 profile：1<=K<=5、R=20，合法动作 q_i 为 u16 非负整数。先提供经核验的升序动作值及原标签对应；不能用非法动作的零填充值参与最小化。

记 S_k 为最小 k 项之和、S为总和。每个候选分式为

\[
N_k/D_k=(S+19S_k)/(K+19k).
\]

比较两个候选可用 N_i D_j 与 N_j D_i 的非负整数交叉乘，并采用确定 tie-break。因为

\[
N_k\le20\cdot5\cdot65535=6553500,\quad D_k\le100,
\]
\[
N_iD_j\le655350000<2^{30},                            \tag{9}
\]

这一小 profile 不需要浮点、exp、log或整数除法来选择 k。它只是可送入现有 u64 ABI 的候选运算合同；本页没有实现或执行 native kernel，也未核当前 opcode/operation cap 是否能容纳完整排序、校验和标签处理。

**R=20 不是 R_*=e^3。** 由指数级数可证20<e^3<21。因此 T_21(q)<=T_(e^3)(q)<=T_20(q)。把R20结果直接当成原shared85的乐观 partition 下界会颠倒包含方向。若要一个整数 odds 的外放下界，可选择R=21；对应交叉乘上界为105²*65535=722523375，仍小于2^30，但这是另一个需独立冻结的接口。

若真实 q 用共同正尺度 Delta 转为整数区间 [l,u]，则 (4) 和正齐次性给
Delta*T_(R_U)(l)<=T_(R_*)(q)<=Delta*T_(R_L)(u)。量化必须向外，输入区间是否覆盖真实 action-value仍由外部 producer证明；整数最小化正确不会自动证明模型、评分或 q 边界真实。

本页组合了有限动作风险敏感动态规划与线性分式优化，在当前 Hepta 调用/预算合同中给出可审边界，不声称发明新的通用神经全局优化方法。
