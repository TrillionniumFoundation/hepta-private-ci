# Main4 三份 NDU 理论的独立静态复核

## 1. 结论与身份

**在三份文件各自明确声明的前提下，未发现实质数学缺口。** NDU 的有界域单调性、负值闭区间、连续/离散收缩、setup 在内的层间误差，以及已知目标 copy 的条件支配推导均成立。不能省略这些前提，把结论推广到未验证的真实条件律、任意全网络策略或不同费用规则。

本次只审阅证明和有限公式，未读取样本或 checkpoint，未导入科学模块、求根、执行 ODE、模型、native、训练或资格。三份源仍为 SOURCE_ONLY；这份审阅不产生新实测，也没有修改冻结原稿。

父任务固定的主分支提交为 `cbb73c85bbee1fc699976cb714ede78dcd5d0a9b`。本审阅实际绑定其本地快照 `/tmp/hcsn_fbd3_main_advance4/research/ndu_portfolio_continuation_20261229/` 中以下字节：

| 相对路径 | 大小 | SHA256 |
| --- | ---: | --- |
| `conditional_calibration_v1/CONDITIONAL_CALIBRATION_THEOREM_V1_ZH.md` | 15857 B | `cbbaf32aaf5fb1a2e430a35cb7f00dcf4f96f81ba0cf1fa801ea0d333890090f` |
| `finite_state_jump_ndu_v1/FINITE_STATE_JUMP_NDU_THEOREM_V2_ZH.md` | 17769 B | `c7e4a7ba7e073af1f0f460e1cf3eafcf9d24cbb051e4a8e89928181193c0416e` |
| `known_target_copy_dominance_v1/KNOWN_TARGET_COPY_DOMINANCE_V3_ZH.md` | 6130 B | `a91f3bb6a9fd39205b39fd2035bc423161f2d593510fd1efec4eeb210b316897` |

下文的“成立”是对这些明确数学对象的判断，不是原历史 capture、报价或模型接口的重新执行证明。

## 2. 三稿共用的单调性、折扣与闭区间

对固定概率向量 p 和步长 delta，令

\[
F_{\delta,p}(y)=\mu-\beta\delta\left(\sqrt{1+v/\delta}-1\right),
\quad \mu=\sum_jp_jy_j,\quad v=\operatorname{Var}_p(y).
\]

在负值盒 `[-M,0]` 内，直接求导得到

\[
\partial_jF=p_j\left(1-\frac{\beta(y_j-\mu)}{\sqrt{1+v/\delta}}\right),
\qquad \sum_j\partial_jF=1.
\]

由于 `y_j-mu <= M`、根号至少为 1，`beta >= 0, beta M <= 1` 保证所有坐标导数非负，包括零概率原子。沿凸盒内线段积分，得到保序与 sup 范数 1-Lipschitz。常值输入给 `F(-M 1)=-M`、`F(0)=0`，所以 F 的输出也在该区间。这一证明允许零方差，不存在根号奇点。

**根唯一性不能替代该单调条件。** 例如纯符号取 `M=delta=1, beta=2`、`p=(15/16,1/16)`、`y=(-1,0)`，第二坐标导数为

\[
\frac1{16}\left(1-\frac{30}{\sqrt{271}}\right)<0.
\]

故超出 `beta M <= 1` 后，仍有唯一标量根并不保证 payoff 增加时 NDU 增加。这个例子仅说明所需域条件有实质内容，不是新的数值实验，也不主张 `beta M <= 1` 是每个特定 law 的必要条件。

令 `kappa=rho-lambda>0`，

\[
h_\delta(u)=u+\delta(\rho u+\lambda\log\cosh u).
\]

全实轴上 `h' >= 1+kappa delta`，并且 h 两端趋于相应无穷，所以全局逆存在且具有上 Lipschitz 常数

\[
\alpha_\delta=(1+\kappa\delta)^{-1}.
\]

这是非线性逆映射的收缩上界，不能把它当作没有条件的线性现金流折扣公式。若 `r in [-R,0]` 且

\[
R\le\rho M-\lambda\log\cosh M,
\]

则 `F(y)+delta r in [-M-delta R,0]`，而

\[
h_\delta(-M)=-M-\delta(\rho M-\lambda\log\cosh M)
\le-M-\delta R,\qquad h_\delta(0)=0.
\]

逆的严格递增性随即保证根位于 `[-M,0]`。原稿先定义全局逆、再证明闭区间，未循环假设输出合法。若费用放置或随机费用 law 改变，不能继续使用这个原闭区间论证而不重算。

Copy 稿还使用逆导数的**下界**。因根限制在 `u<=0`，`tanh(u)<=0`，故

\[
\frac1{1+\rho\delta}\le(h_\delta^{-1})'\le\alpha_\delta.
\]

因此其 `d=(1+rho delta)^(-1)` 正确；下界 d 与上界 alpha 的作用不同。若允许正根，不能继续原样使用 d，须换用适用域的导数上界再取倒数。

## 3. 条件标定稿：统一事件与 N+1 层传播

### 3.1 随机 cell 数与两种矩

模型、完整 K 计划和 C-cell 分区先冻结；给定独立训练信息及成员索引后，同 cell 的 capture 独立同分布。这足以在每个随机但已条件化的 `n_c>0` 上使用有界集中界，再解除条件。空 cell 不产生经验值，原稿保持 unsupported，处理正确。

对收益 G 和平方 G² 分别使用区间长度 D、D²，取

\[
e_c=\sqrt{\log(4CK/\zeta)/(2n_c)}.
\]

每种矩、每个 cell/计划的失败概率至多 `zeta/(2CK)`；对两种矩和至多 CK 项并集，恰得 zeta。不同计划之间可以相关，因为并集界不要求计划独立。所需独立性是 capture 的条件独立性。

经验方差采用 `1/n_c` 的经验 law 约定。分解

\[
|\widehat v-v|\le|\widehat m_2-m_2|+
|\widehat\mu-\mu|\,|\widehat\mu+\mu|
\le3D^2e_c
\]

正确；两个方差都在 `[0,D²/4]` 内，故再截断为 `D² min(1/4,3e_c)` 也正确。这不是 `n_c-1` 无偏样本方差的声明。

### 3.2 风险时间尺度、全部逆映射与费用误差

末层风险函数

\[
r_N(v)=\beta_N\Delta_N(\sqrt{1+v/\Delta_N}-1)
\]

对方差的导数是 `beta_N/(2 sqrt(1+v/Delta_N))`；外面的 Delta 与链式导数抵消，不应额外乘或除一次 Delta。令

\[
\alpha_j=[1+(\rho_j-\lambda_j)\Delta_j]^{-1},
\quad A_N=\prod_{j=0}^N\alpha_j.
\]

终端随机 law 在 `j=N` 接入；`j=N-1,...,1` 是此前 generation，`j=0` 是 setup。因此

\[
|\widehat V-V|\le A_N(b_\mu+\beta_Nb_v/2)
\]

确实包含 **N+1 次**反演。第 j 层费用误差进入本层之前，正确的传递系数是 `prod_{i=0}^j alpha_i`，所以原式(3)的加权费用误差和成立。费用已是该层实际扣减金额时，不再重复乘时间步。

统计 Lipschitz 推导本身不需要额外假设 `beta M<=1`；但它也不授予该条件所保证的策略单调性或闭域。原稿已把合法域、预算、保序等条件明确留给各自证明，这一边界正确。

### 3.3 选择、分布压缩与适用对象

统一事件覆盖冻结的全部计划，因此允许用同一 calibration 选择计划。以 `R_a=epsilon+eta_a`（再加有效费用误差）计，最优选择损失

\[
V_{a^*}-V_{\widehat a}\le R_{a^*}+R_{\widehat a}+\xi
\]

及基线净值差下界均由三角分解成立。样本充分条件中的系数 2 来自解不等式 `2B sqrt(log(4CK/zeta)/(2n_c))+2eta+xi<=tau`，原式(6)没有遗漏平方或 setup 的乘积。

总变差使用 `sup_B |P(B)-Q(B)|` 约定；长度 D 的收益期望差至多 `D t`，平方矩至多 `D² t`，所以方差界 `D² min(1/4,3t)` 和其 NDU 传递正确。共同向量 law 的要求保留了组合收益协方差，不能用分开记录的模态均值替代。

三类反例也成立：同 cell 压缩掉 X 的可用信息时无限样本仍有选择损失；相同边际 law 不决定组合方差；见过 calibration 后构造记忆收益函数破坏先冻结前提。当前开发 bank、事后新模型或数据驱动新增计划不能借此获得独立标定地位。

**本稿只覆盖终端随机、此前确定 continuation 的有限完整计划族。** 任意随机中间观察下的自适应策略类，不能只把 K 换为即时动作数后套用该界。原文已明确这一范围，未发现统计覆盖的偷换。

## 4. 有限状态 jump NDU 稿：连续与离散结论

### 4.1 连续闭域、保序和收缩

有限动作向量场全局 Lipschitz 的论证有效：`sqrt(1+Gamma)` 是向量 `(1,{sqrt(q_ij)(v_j-v_i)})` 的 Euclidean 范数，sup 范数 Lipschitz 常数至多 `2 sqrt(q_i)`；有限 max 保留常数，故不依赖先假设轨道在盒内来取得全局解。

上盒面 `v_i=0` 的导数非正。下盒面 `v_i=-M` 有 `Gamma_i<=M b_i`，由 `beta M<=1` 和 `sqrt(1+x)-1<=x/2`，风险项不超过 `b_i/2`；再用费用上界取得向内条件。原文补充了投影距离的 Dini/Gronwall 论证，所以不是仅凭“边界导数为零”声称不越界。

在盒内动作 Jacobian 的非对角项非负，行和为 `-rho-lambda tanh(v_i)<=-kappa`。在最大坐标差处选取 u 的最大化动作，可比较 `H_i(v)` 与同一个动作值，故连续流收缩率 `exp(-kappa tau)` 成立。无需对 max 的切换面求不存在的经典导数，也无需假设两条轨道采用相同最优动作。

### 4.2 一步矩、离散备份与一阶误差

`delta q_i<=1` 使 Euler 核 `I+delta Q` 合法。精确一步恒等式

\[
\mu=v_i+\delta b_i,
\qquad\operatorname{Var}(Y)/\delta=\Gamma_i-\delta b_i^2
\]

成立；`b_i²<=q_i Gamma_i` 保证右端非负。它不是有限时间 CTMC 的精确转移 law，原稿未这样声称。

第2节的闭域和 1-Lipschitz 性与逆映射组合，得到 `T_delta` 的 alpha 收缩，有限动作 max 保留该性质。局部误差推导中的风险修正为

\[
e_i^a=\frac{\beta\delta(b_i^a)^2}
{\sqrt{1+\Gamma_i^a}+\sqrt{1+\Gamma_i^a-\delta(b_i^a)^2}}
\in[0,E\delta],
\quad E=\tfrac12\beta\bar q^2M^2.
\]

分母至少为 2，所以 E 的 `1/2` 正确。令 xi 为两个最大值之差，有 `0<=xi<=E delta`；再以共同严格递增逆写出

\[
t_i-v_i+\delta[f(t_i)-f(v_i)]
=\delta H_i(v)+\delta\xi_i.
\]

这一步没有错误地固定连续和离散的最大化动作。原文 B、L、`C_T=E+(rho+lambda)(B+E delta_max)`、`C=C_T+LB/2` 的逐项上界均有效，虽保守但不空缺。

由一步误差 `C delta²` 和 alpha 收缩，得到

\[
\|T_\delta^Ng-\Phi_{N\delta}g\|_\infty
\le C\delta^2\sum_{k=0}^{N-1}\alpha_\delta^k
\le CN\delta^2.
\]

几何和的另一写法为 `C delta(1+kappa delta)(1-alpha^N)/kappa`，亦正确。若只走 `floor(T/delta)` 步，末段 `B delta` 不能丢弃；原稿已保留。它是相同时钟的精确实数离散/连续模型比较，不是现有固定槽任务已经完成 CTMC 极限实验。

### 4.3 策略取得、混合和数值误差

有限、非空动作集保证最大值取得。只在状态已包含条件核、费用、预算和可行集所需信息的前提下，利用单调备份逐层归纳，才能由历史策略比较得到时间非齐次 Markov 最优策略；原稿已明确这项充分状态假设。

关于同 profile、线性平均运行费用的特殊 mixture，关键不等式方向正确：

\[
\sqrt{1+\operatorname{Var}(Y_{\rm mix})/\delta}
\ge\sqrt{1+\sum_a\theta_av_a/\delta}
\ge\sum_a\theta_a\sqrt{1+v_a/\delta}.
\]

第一步用总方差，第二步用根号凹性。因此 mixture 的风险调整自变量不超过纯动作自变量的加权平均，再由单调逆得不超过最大纯动作；无需交换非线性反演与平均。改变信息可见时点或加入随机费用时，该特殊论证不自动适用。

近似备份误差递推的权重 `alpha^(N-j)`、初始误差 `alpha^N` 均正确，实际递推须在盒内或按所述方式投影。为统一最坏情形保证恢复原 ODE，`eta(delta)=o(delta)` 是所给误差界需要的尺度；`O(delta²)` 保留全局一阶。单状态正偏差反例证明仅有 `eta->0` 不够。原文已说明这不是对特殊抵消序列的必要性断言。

浮点 residual、一次 Decimal 对照或 schema 通过都不能自动成为严格 eta；转移概率、矩、平方根、逆、动作比较和存储误差均须纳入。原稿明确了这一未完成接口。

## 5. 已知目标 copy 稿：条件支配与完整净值

### 5.1 路径耦合与层数

Copy 的可行性来自已可见目标的无损重建任务，不自动适用于未来帧、条件生成或受限压缩。支配命题要求两策略同随机源耦合、同观察信息、同递归时域和偏好，而且替换不能改变其他支路状态和未来可行动作；这些是必要范围，不能由图像 MSE 为零单独推出。

令终端逐路径改善至少 epsilon、每层自变量费用改善至少 kappa_k。若下一层差至少 e，`Y+e<=Y'<=0` 保证用于常数平移的中间 payoff 仍在盒内。F 的单调性及平移等变给 `F(Y')-F(Y)>=e`，负根上的逆导数下界给

\[
e_k\ge d(e_{k+1}+\kappa_k),\qquad e_N\ge\epsilon.
\]

故原下界

\[
d^N\epsilon+\sum_{k=0}^{N-1}d^{k+1}\kappa_k
\]

成立。任一严格正的统一项才由这个具体下界保证严格改善；不能把缺少统一 epsilon 的平均损失差直接放入同一公式。

Copy 稿的 N 是从终端原 payoff 到 generation 值的全部逆层数，与 calibration 稿“再加 setup”的约定相容。当前描述中最后一槽已把终端 law 与费用合在同一次备份；generation 8 次加 setup 1 次，共 9 次，不能因为终端 law 随机再多算一次。

### 5.2 费用、外层比较与动作扩充

对于共同 outer h，

\[
h^{-1}(V_p-c_p)>h^{-1}(V_b-c_b)
\iff V_p-V_b>c_p-c_b
\]

仅用严格单调即成立。可信 generation 下界减基线上界超过 setup 差，是完整净改进的充分条件；负根合法时，其正余量 m 还给至少 dm 的完整值差。不同 outer profile、费用放置或时钟不能未经变换沿用该式。

费用改善 kappa_k 已是进入自变量的金额；若原对象是费用率，需先乘相应 delta。正文给出的三项整数费用差与两列表逐项算术一致，但本次没有重新读原执行轨迹，不把该记录复述提升为新实付成本证据。

嵌套动作集合可保证相同目标、信息和费用下的 generation 最大值不降，不能保证收取更多 setup 后的 planner 完整净值更高。Copy 与 learned 路径共享 backbone、主动观测或资源时，必须重新验证支路替换假设；正文明确保留这些例外。原四请求的比较也没有被宣称为所有真实输入的已证明支配。

## 6. 已闭合与仍开放

| 项目 | 本次判断 | 未被该结论补授的内容 |
| --- | --- | --- |
| 有界域 `beta M<=1` 的 NDU 单调与 sup 非扩张 | 推导成立 | 盒外、偏好换代、随机费用改变后的自动适用 |
| h 逆收缩、费用上界与负根闭区间 | 推导成立 | 真实执行是否始终满足相应域和费用单位 |
| 独立 capture 的 cell 标定与 N+1 层误差 | 条件定理成立 | 当前开发 bank 的独立性、真实条件误差与数值 eta |
| 固定有限状态 ODE、离散收缩和一阶极限 | 条件定理成立 | 从 HCSN 得到该有限状态、真实 rates/核识别及充分性 |
| 已知目标 copy 的路径替换支配 | 条件命题成立 | 所有任务均可 copy、共享支路无影响、任意请求的实付成本 |
| 完整净值中的 setup 成本比较 | 代数成立 | 规划器实际费用更低或全模型训练优势 |
| 独立 calibration、真实费用、全链数值误差 | 仍需外部证据 | SOURCE_ONLY 和本次静态审阅均不能替代 |
| 新科学执行或模型效果 | 本次没有产生 | 不增加 qualification、训练或 native 次数 |

一个非数学的版本标记事项：`FINITE_STATE_JUMP_NDU_THEOREM_V2_ZH.md` 的正文标题仍写 V1。审阅按文件名和上述 SHA 绑定，不因此否定正文证明，也未修改冻结标题；后续版本登记可单独澄清。

本次没有必须修正的数学文句。以上结论仅对列出的冻结字节及其明示假设负责，不能把条件定理中的未知前提填写成已满足。
