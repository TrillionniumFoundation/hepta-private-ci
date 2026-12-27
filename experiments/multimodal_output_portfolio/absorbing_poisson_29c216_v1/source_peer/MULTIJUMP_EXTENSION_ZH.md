# 从单跳保存端点到多次模态生成：最小有限状态扩展

## 0. 本文新增什么

当前 c95a7fda adapter 只有每行一个活节点、八个吸收端点，在一个已保存 Stop
gross 值处形成 a/v。本文给出下一层必须增加的状态、事件收费、有限 Bellman
系统、可保留的比较结构和新的数值误差常数，不重述单跳证明。

这是独立模型及接口设计，未运行任何实例、risk、QP 或 ODE，也没有新的生成
端点。当前 B2 两行和一次生成表不能自动成为所需的完整转移图。

## 1. 最小状态不是单个 scalar u

有限状态模型至少要保留决定后续动作、law、输出、效用和资源的信息。只有在
证明充分商状态以后才可压缩；当前质量相同或 readout 维数小不构成充分性证明。

| 状态或绑定 | 保留原因 | 当前单跳包的后继闭包 |
|---|---|---|
| 实际物理状态、时钟、当前四模态 output carry | 下一次物理映射和未更新模态继承 | 只有 Frame/output 身份，未恢复多跳图 |
| 可见输入、embedding、missing mask、新信息或充分滤过 | 动作不能偷看未知目标 | 两行固定旧可见输入身份 |
| 18轴剩余整数工作量、已付 prefix/entry/closing 标志、生成层数 | 逐路径准入及只收费一次 | 只有原根一次分支 allowance |
| owner/kernel/driver/codec/目标 law 版本 | 不能拼接不同来源的状态和转移 | 根来源已绑定，后继全表未提供 |
| 每条边的目的状态、mark law、现金费、实际工作量 | 真实受控转移与 payoff | 仅根到八吸收节点 |
| 时间、时域、Stop 菜单与费用 | 等待、立即输出、生成是不同动作 | 无中途 Stop、无机会时间部署映射 |

固定 owner 可放在整体身份中。若获取信息改变可见信息，状态还需 posterior、
belief 或完整有限历史。目标侧质量仅可作已曝光开发 oracle；它不是线上可见
状态。相同 a/v 不保证之后的转移、预算、Stop 或滤过相同。

一个最小有限化选择是：每次实际生成扣除至少一个整数 generation token；
节点含剩余 token 和18轴预算。物理状态即使重复，展开图也有有限深度。连续
机会时间作为时间变量保留。若改用 `db_l/dt=-sum c_lm r_m` 累计资源，预算通常
连续，已不再是下文有限 ODE；必须另给预算网格误差。

## 2. 有限图准入合同

活状态 I、吸收状态 A 有限。状态 i 的模态 m 有有限 marks s，固定
`w_ims>=0`、`sum_s w_ims=1`，目的 `j(i,m,s)`，事件现金费 `c_ims>=0`，18轴
整数工作量 `k_ims`。控制集

\[
\mathcal C_i=\{0\le r_m\le\bar r_{im},\ K_i r\le B_i\}
\]

紧、含0；容量和 law 不依赖待求的 V。事件强度是 `lambda_ims=r_m w_ims`。
每条正概率 mark 必须满足 `k_ims<=remaining_i`，目的余额必须真实扣除。
若一个 mark 不可承受，应禁用整个模态，或另定义拒绝该 mark 的真实转移；
不能静默重归一化其他 marks。

固定吸收值 G_a、时域终点 Stop 值 G_i、状态上的有界非负 rho_i/kappa_i/A_i
和正 d_im。不同真实节点可有不同已冻结系数；不能让一次 Bellman 求值中的
系数随候选 V 或 r 改动。所有域门须覆盖全图，不能沿用一个根的系数。

总强度有限保证有限时间无事件爆炸；正 token 扣除还给逐路径次数上限。
Markov 充分性、信息边界、每个后继真实来源必须实际准入。缺节点时拒绝全图，
不能将未保存后继当吸收终点并继续宣称原时域闭合。

## 3. 统一费用和效用坐标

可明确采用同一坐标 V、事件支出 c 和 signed cash flow `-sum c`。定义

\[
\Delta_{ims}=V_{j(i,m,s)}-c_{ims}-V_i,\quad
a_{im}=\sum_s w_{ims}\Delta_{ims},\quad
v_{im}=\sum_s w_{ims}\Delta_{ims}^{2}.
\]

吸收 j 的 V_j=G_j。这个新定义中现金费进入净跳增量，因而同时进入均值和
风险；新 running rate cost 另列。它不是将旧 C0 外部费移进风险后仍称目标不变。

累计正支出 C_t、补偿事件鞅 M 给出递归关系

\[
Y_t=G(X_T)+\int_t^T f(X_s,r_s,Y_s,Z_s)ds-(C_T-C_t)
      -\sum_{ims}\int_t^T Z_{ims,s}\,dM_{ims,s},
\]
\[
f_i(r,y,z)=-\tfrac12\sum_m d_{im}r_m^2
 +g_i(\sum_{ms}r_mw_{ims}z_{ims}^2)-\rho_i y-\kappa_i y^3,
\qquad g_i(s)=-A_i\tanh^2\sqrt{s}.
\]

跳时 `Delta Y=c+Z`，Markov 表示给 `Z=V_j-c-V_i`。吸收后 driver 为0，不继续
耗散终端值。此关系规定新模型，不主张与原 B2 等价。

若保留 adapter 的一个固定根 common Croot，解其内部坐标后外扣一次即可。
不能到每个节点都减自己的 common_i 而不改方程。若 u_i=V_i+C_i，有效事件费
变成 `c_ij+C_j-C_i`，耗散变成
`-rho_i*(u_i-C_i)-kappa_i*(u_i-C_i)^3`，两者必须同时明确。

共同确定的最终外扣费在策略比较中抵消；未知外扣费误差最后以系数1加入。
事件费误差进入 Delta 和风险，其敏感度由下文 child 系数决定，不能套用
“所有费用误差系数都是1”。

## 4. Bellman 系统与比较结构

以剩余时间 s=T-t 表示，暂不含中途 Stop：

\[
V_i'(s)=H_i(V(s)),\quad V_i(0)=G_i,
\]
\[
H_i(V)=\max_{r\in\mathcal C_i}h_i^r(V),\quad
h_i^r=\sum_m r_m a_{im}-\tfrac12\sum_m d_{im}r_m^2
       +g_i(\sum_m r_m v_{im})-\rho_iV_i-\kappa_iV_i^3.
\]

有界矩形域上 h 连续且统一局部 Lipschitz，紧控制集保证最大值存在，可取可测
最大选择器。不要求 argmax 唯一或在 face/tie 处可微。Picard 局部解配合下述
不变域给有限系统唯一有限时域解。

在共同域上定义

\[
D_i^+=\max_{ms}(U_j-c_{ims}-L_i)_+,\qquad
D_i=\max_{ms}\sup|V_j-c_{ims}-V_i|.
\]

吸收边的 L_j=U_j=G_j。充分门 `2A_i D_i^+<=1` 给

\[
b_{ims}=r_mw_{ims}[1+2\Delta_{ims}g_i'(S_i)]\ge0.
\]

正现金费减小正跳差；负跳差使括号更大。所以单调门可用 D+，但敏感度上界
仍需绝对 D。对 j≠i，`partial h_i/partial V_j=sum_{dest=j}b>=0`。
若事件目的仍是同一完整状态 i，其 Delta=-c 不随 V 变，不贡献此项导数，
不能把自环算两次。固定控制下

\[
\partial_i h_i^r=-\sum_{j\ne i,\,\text{含吸收边}}b_{ij}
                 -\rho_i-3\kappa_iV_i^2.
\]

对活节点求 Jacobian 行和，是 `-rho_i-3kappa_i V_i^2` 再减吸收边的非负系数。
共同域上因此有合作型比较及 sup-norm 收缩率 rho_min=min rho_i。对最大 H，
在较高值点取同一个最大控制作上界即可，不需要对 argmax 求导。固定可测
Markov 策略也保留这个结构。

同源 law/driver/现金流/共同域下，Markov 跳公式代入第3节递归关系，得到固定
策略系统；Bellman 最大选择器逐状态令不等式取等号，合作型比较给其他准入
策略不大于 Bellman 值。若扩到任意历史依赖控制，须保持自然滤过、现金流、
强度与有界递归解类；jump driver 的比较条件是 `1+2Zg'>=0`，零强度坐标只
在强度测度下识别。状态不充分或偷看目标的策略不属于该验证范围。

## 5. 最优盒与共同策略盒

所有终点/吸收值在 [L0,U0]，L0<=0<=U0，事件费非负。最优系统在下脸可用
idle，使 H_i>=0；在上脸所有净跳差非正，使 H_i<=0。因此最优矩形
`[L0,U0]^I` 不变，但不代表任意固定策略也留在盒内。

为覆盖非优策略，可取

\[
C_* =\max_i\{A_i+\tfrac12\sum_m d_{im}\bar r_{im}^2
                 +\sum_{ms}\bar r_{im}w_{ims}c_{ims}\}.
\]

在下脸 `V_i=L0-C_*s`、其他值不低于该下界时，平均跳损失不小于负事件费用
率，g>=-A，负值处耗散向上。因此移动下界导数 -C* 是所有策略的次解；U0是
上解。固定时域共同策略盒可用 `J_T=[L0-C_*T,U0]^I`。

反馈 regret 要在 J_T（或独立更紧域）重新核 child gate。原最优盒通过不保证
该门通过。门失败时，存在性/有界性仍可能成立，但不能继续使用这里的合作型
收缩和反馈误差界；须另立增长模式或更紧可证明域。

## 6. 固定步长与反馈误差接口

此接口尚未由当前 adapter 实现。令 R_i=sum upper_im，M_i=max(|L_i|,|U_i|)。
共同域上的安全常数为

\[
K_{diag}=\max_i\{R_i(1+2A_iD_i)+\rho_i+3\kappa_iM_i^2\},
\]
\[
K_{inf}=\max_i\{2R_i(1+2A_iD_i)+\rho_i+3\kappa_iM_i^2\}.
\]

Kdiag 控制 Euler 的对角非负门；Kinf 控制完整向量场的 sup-norm Lipschitz。
后继 V_j 也变化，不能沿用单跳“只对当前 u”的 K 作为 Kinf。再用各节点
`R_i D_i+sum(d upper^2)/2+A_i+rho_i M_i+kappa_i M_i^3` 的最大值作速度界 M_H。

若 h Kdiag<=1，精确 Euler 映射 V+hH(V) 单调，sup-norm 灵敏度最多
1-rho_min*h；自治真流的一步截断误差最多

\[
R_h=\tfrac12 K_{inf}M_H h^2.
\]

取得每节点严格 H 包围后可递推

\[
l_{n+1}=l_n+h\underline H(l_n)-R_h\mathbf1,\qquad
b_{n+1}=b_n+h\overline H(b_n)+R_h\mathbf1,
\]

再与已证明共同盒相交；相交前的完整区间必须保留，空集拒绝。若点值的
Hamiltonian 误差<=epsilon_n，

\[
e_{n+1}\le(1-\rho_{min}h)e_n+h\epsilon_n+R_h.
\]

epsilon_n 是同一状态值输入处的 risk/QP 区间与代表误差；后继误差由传播项
处理，不重复加入。每个新 V 必须重建 a(V)/v(V)，旧锚点33节点/594调用上限
不能覆盖轨迹。全图覆盖、risk域、QP位数、witness、步数和完整调用预算另冻结。

若固定真实反馈在 Vhat(s) 上有可行局部 gap 上界 delta(s)，且
`||Vhat-V*||<=E(s)`，可用安全的有限时域界

\[
\|V^*(T)-V^\pi(T)\|_\infty
\le e^{-\rho_{min}T}e_{terminal}
 +\int_0^T e^{-\rho_{min}(T-s)}[\delta(s)+2K_{inf}E(s)]ds.
\]

这里两个 Hamiltonian 的差至多是2Kinf-Lipschitz；固定 policy 系统在共同
策略盒上比较。delta 必须绑定实际 chosen rate 的 lower，不能拿其他候选的
lower。整格持有 rate 时 E(s) 还须加入格内最优值移动量，可用 M_H h；不能
将节点误差冒充整段误差。共同最终外扣费抵消；不确定度另以系数1加入。

本节没有旧 C0 的外 inverse：这是新连续机会时间模型。若未来采用离散
inverse 更新，必须重证那份算子，不可无理由再乘旧 inverse 灵敏度。

## 7. 立即 Stop 与真实多模态动作

立即输出值为 S_i 时，剩余时间障碍问题为

\[
\min\{V_i-S_i,\ \partial_sV_i-H_i(V)\}=0,\qquad V_i(0)=S_i.
\]

idle 等待不能代替 Stop。若有16种静态输出菜单，应将各自可行性和一次费用
纳入显式停止动作；不能把目标侧最佳菜单作为免费部署值。入口费以前的 bypass
必须有入口前状态，不能先收费后再声称免付。

离散映射 `max(S,V+hH(V))` 在原单调/CFL门下仍单调且非扩张。但障碍接触会
改变时间正则性；第6节无障碍真流的 Taylor 余项不能未经证明移给反射流。
最小实现可以先固定有限决策时刻的 Stop，明确相对连续停止的误差另列；连续
停止则需要独立障碍误差证明。

## 8. 下一层必须显式拒绝的输入和结论

1. 缺真实后继帧、输出 carry、kernel conditioning、owner 或全图节点，拒绝
   该时域闭包；不把根八个保存端点复制为二次生成。
2. 正概率 mark 超预算、目的余额不符、重复 prefix/common 费用，拒绝动作；
   不能以低强度掩盖路径不可行。
3. 效用坐标未定义或净/毛费用转换不一致，拒绝把两方程的值当同一目标比较。
4. 声称反馈界却只有最优盒，或共同域 child gate 失败，拒绝该收缩/regret
   结论；不自动放宽盒或改模型。
5. 用已保存目标真值构造“线上可见”critic，拒绝部署解释，只能标 development
   oracle。真实可见估计器需要独立误差和信息边界。
6. 仅有局部 rate 最大值，没有全状态、全时间 witness 与积分误差，拒绝全时域
   最优或真实策略损失数值。
7. 将原根参数、raw law、a/v 原样套到未来实际状态，拒绝；每节点有实际来源，
   或另明确并验证一个新 surrogate。

可以保留的已审部件是严格 risk primitive、局部一维能量包络、原对角预算 QP、
同一输入状态上的代表误差转移，以及固定 law/偏好下的单调导数结构。不能免费
继承的是多跳真实数据闭包、费用生命周期、全策略域、时间/停止执行器或共享 NN
全局最优。优化一个固定有限 Bellman 表不证明训练出的共同参数在所有真实输入
上达该值；policy 直接依赖待求价值时的全参数 Jacobian 也不能冒充固定控制的
合作型 Jacobian。

最小下一实现应先冻结完整有限图和一次收费坐标，再实现逐状态严格局部求解与
固定时间组合，最后绑定真正可见的部署选择。当前两个开发锚点的更多计算不能
替代这些输入。
