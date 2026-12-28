# 同时输出资源组合：V1 全文与 V1R1 两点修订独立审阅

## 结论

**ADMIT_CONDITIONAL_THEORY_AND_INTERFACE_SOURCE_ONLY。** V1 中两处局部表述需要更正；V1R1 已分别补齐预算活动条件和运行费 gross/net 约定。所列新理论、旧 H2 到新接口的映射，在完整前提下未见剩余确定阻断。这不批准任何新的数值后端、目标读取、云分配或科学执行。

本轮全文读 V1 的 THEORY_ZH.md（25,694 B，SHA256 `258c0a9fa4e1d80b2eb46e3640ddd11bf2b7423ab8d3c29565a194e1ce1dbc72`）、IMPLEMENTATION_MAP_ZH.md（11,902 B，`1ebecf2c5d8b267c39976a3f4582ff1f84601eb1fd5feab9f4f36981afbc5ffd`）、四份 metadata，并完整读 V1R1 的两文件差分。R1 新理论为 26,998 B / `506aafa5807f95030ffd4016c98765212267cc6139274b59461fdaa964953f5e`，实现映射为 12,400 B / `68d16eafde9c77670d076d8daea2609e94360186535c4e6c46649a42b2c0d090`。

V1 MF 为 `462e324a913eadaba164c241ac6e63b1c085bfc2796f33c609130c0cf768f68e`；R1 MF 为 `673582ca747ffdf2584f2bbc98b9cbba6a8c6f2418bbabc988489fc5509146ec`。独立 metadata 报告给出两份完整源码 ZIP 的 namespace、SHA、CRC、EOF 和 AST 核验，不运行任何被审函数。原 V1 及两个问题保留，不追认旧文字原本已无缺口。

本次另完整重读保存的有限动作理论和 modal_error_contract.py。六份 H2 模块、portable 理论/协议此前已完整同行审阅，本次核 snapshot 字节及其接口映射；这部分属于明确继承的语义范围，不算重新运行或新的全图资格。旧 H2 缺字段与 supervisor 的历史 HOLD/修订也不因此消失。

## B01：共享噪声例的活动预算条件，R1 已关闭

V1 §6.3 的共同噪声幅度为 +1、−1，风险能量是 `(r1-r2)^2`。在总体可行集 `K={r>=0,r1+r2<=1}` 中，零风险集合是整段 `r1=r2∈[0,1/2]`，包括 idle。只说其他项在预算 face 上为常数，并不保证最优点处于这个 face。

R1 明确引入真实局部 Hamiltonian

\[
 H(r)=a(r_1+r_2)-A\phi((r_1-r_2)^2),\qquad a>0,\ A>0.
\]

全 K 上有 `H<=a(r1+r2)<=a`。half 达到 a；等号要求同时 `r1+r2=1` 和 `r1=r2`，故是全 K 唯一最优。若 a=0，整条对角线最优；若 a<0，唯一 idle。R1 还明确仅比较满预算 face 时才可省去激活推导，独立 clocks 的能量变为 `r1+r2`，其预算是否活动要重新核实。修订充分，不能把新增正收益假设回填成旧实验结果。

## B02：后置现金运行费的生成元，R1 已关闭

V1 §10 使用 `F_h^{-1}(E[V]+h ell-h A R)-h c_cash`，却称它的 leading generator 是未另列现金项的式 (7)。相同 ell 下，正确的一阶展开是

\[
 T_hV-V=h[V_t+L^rV+\ell-\beta V-\kappa V^3
                       -A R(\Gamma^TV_s)-c_{cash}]+o(h).
\]

R1 已定义 `ell_step` 为步内 gross 运行收益，`ell_cont=ell_step-c_cash`；式 (2)/(7)、critic 误差预算和 Continue residual 全使用同一 net ell_cont。离散 inverse 内仍用 gross，外扣该步现金费，禁止 net 后再重复外扣。这样 (7) 的一致性口径正确。

有限 h 的后置扣费与把费用移入 cubic inverse 一般不等价。score 误差乘一次 inverse Lipschitz，后置现金费误差系数 1，这两个结论仍成立。一次性 entry/emit/impulse 费用不自动摊成 running ell；资源消耗 `dB=-c_theta dt` 与机会成本 `-c_theta·V_B` 也不代替现金费用。

## 1. 同时资源控制不等于动作彩票

固定动作表的 CE 最大化在完整概率单纯形上退化到最大动作值；有界 logits 和共享 115 参数只限制可达策略，不能证明同时计算协同。新稿把资源向量真正送入 drift、covariance、budget 和后继 raw 状态，这属于另一个明示模型。

独立 clocks 的噪声幅度是 `sqrt(r_m)*sigma_m`，协方差对率仿射；共享线性幅度 `Gamma(r)=sum r_m Gamma_m` 则产生交叉协方差。不能在同一论证中替换。当前 H2 的有限 sign、16 ticks、alpha=1/2 既不自动提供 Brownian covariance，也不意味着半份实际计算成本。实现映射正确保留了这些拒绝条件。

## 2. 风险曲率和内点机制

令 `x=sqrt(q), t=tanh(x), w=1-t^2`。原稿的

\[
 \phi'(q)=tw/x,\qquad
 -\phi''(q)=w(t-x+3xt^2)/(2x^3)
\]

正确。括号的导数为 `2t^2+6xtw`，位于 `[0,8x^2]`，从而 `0<=phi'<=1`、`0<=-phi''<=4/3`；零点用连续极限。`R(z)=tanh^2||z||` 的梯度范数最多 `4/(3sqrt(3))`，提供全局 z-Lipschitz 门。

固定 jets、仿射 drift/covariance/费用给 `H=alpha·r-A phi(v·r)`，是凸 Hamiltonian。在紧多面体上至少存在一个顶点最优，不能进一步断言所有最优点都是顶点或唯一。原稿已经保留平坦方向、一般约束顶点可能有多个正坐标的区别。

真实二次损失提供 `D-(4A/3)vv^T>=mI` 的强凹充分门。D 正定时秩一严格门 `4A v^T D^{-1}v/3<1` 给某个正余量。强凹加 KKT/变分门才把解提升成全局最优。两个具体二资源例在其正边际条件下预算活动；互补项必须来自实际 joint dynamics/payoff。

共享噪声风险 Hessian 是 `-2A phi'(s)Q-4A phi''(s)(Qr)(Qr)^T`，第二项正半定，故共享噪声不自动保证凹性。由 `(Qr)(Qr)^T<=sQ` 导出的充分矩阵曲率门方向正确。具体唯一 half 例应使用上面的 R1 条件。

## 3. BSDE、HJB 和可停止性

有界终值/net ell、非负有界 beta/kappa/A、Brownian martingale representation 和真实可行 controlled SDE 是使用前提。保号截断 y 后，driver 对 y/z 全局 Lipschitz；常 Z=0 的上下障碍 `±(M0+L(T-t))` 使截断失活。障碍处风险为零，不需再加 A*T。存在与比较使用平方可积解及合法局部化/积分条件，不能把它解释成硬 codec 可微性结论。

固定控制 BSDE 的 flow 由唯一性拼接得到。优化版还要求 admissible 类对条件拼接封闭，以及可测 epsilon-optimal 选择；紧 action set 本身不够。经典 HJB 验证沿实际可行控制使用 Ito，将 Hamiltonian deficit 作为附加 driver。可测 argmax 不自动保证闭环 SDE 有解，原稿将其列成独立前提。

Stop 障碍式还需障碍支配、真实停止时刻、停止前 residual 及比较正则性。本稿没有证明一般粘性解唯一性、一般 DPP 或原 hard-codec 的经典 HJB。400+raw 的程序闭包只说明操作状态，不证明目标后验充分性。给定全部可读取的 public input 后，内部计算不产生新的目标观测。

## 4. 策略误差式 (17)–(20)

沿实施控制，将经典最优 V 与同控制 BSDE 的差线性化：

\[
 a_y=-\beta-\kappa(V^2+VY+Y^2)\le-\beta_0.
\]

z 斜率全局有界，有限期限 Girsanov 合法；差是正积分因子乘 deficit 的条件期望。统一确定性 deficit 包络给 (17) 的指数折现界。比较仍固定 dynamics、偏好、费用、终端和可容许控制类。

同一近似 Hamiltonian 表在最优/实施点分别产生一次误差，因此 (18) 是 `2 epsilon_H+delta_solve`。若真实 H 在同一凸集 m 强凹，实施点满足近似变分门 zeta，梯度误差最多 eg，则

\[
\delta\le\zeta+e_g\|r^*-\widehat r\|
                  -m\|r^*-\widehat r\|^2/2
       \le\zeta+e_g^2/(2m).
\]

此门允许边界点；固定 16 次梯度更新不能代替 zeta 的证明。式 (20) 的 value/gradient/Hessian-contraction/budget-gradient 误差门方向正确：风险项由 `|p^T C p-phat^T C phat|<=2 Mp ||C|| e1` 得到，也可使用全局 z-Lipschitz 门。实际 dynamics、偏好、law、积分及费用近似误差必须另加。训练 MSE、两个 FD 方向或两条开发输入不提供整个可达域的统一误差。

## 5. 不预设 classical 真最优 V 的残差式 (23)

该式是本稿直接连接实施策略的实质部分。给定光滑有界 Vhat，同一近似表的 PDE residual 包络 r、Hamiltonian 误差 epsilon、实施策略同表 gap delta 和终值误差 eT。对任意实际可行控制定义 `k_r=-(Vhat_t+H(r;Vhat))`。

同表 supremum 给 `k_r>=-r-epsilon`，所以对每个控制的差分 BSDE，`V*<=Vhat+discount(eT)+integral discount(r+epsilon)`。对选定控制又有 `k_hat<=r+epsilon+delta`，给出 `Vhat-Yhat` 的相应上界。两式相加即

\[
0\le V^*-Y^{\widehat r}
\le2e_Te^{-\beta_0(T-t)}+
\int_t^T e^{-\beta_0(s-t)}(2r_s+2\varepsilon_H(s)+\delta_s)ds.
\]

符号、非零终值项、discount 均正确，不额外要求 classical 真 V。两段可使用不同合法 Girsanov measure，因为最终采用确定性的全可达域包络。不能重复加成 4 epsilon，也不能把统一 r/epsilon 换成训练均方残差。V* 是实际 admissible 控制类的 essential supremum，不是共享 NN 全权重的全局训练最优值。该式不自动覆盖任意阈值 Stop；Stop 需额外障碍/停止 gap。

固定输入 law、同一规范化 context CE 对 sup norm 为 1-Lipschitz，因此统一逐输入误差只传播一次。非统一误差需原 law 的 CE 包络；raw log-mass、输入重加权、目标改动不能免费消去。

## 6. Continue 判据和完整训练接口

对同一 smooth Stop payoff G0，若整个真实受控段 residual 至少 g>0，且 Y/G0 都在共同有界域，y 线性化系数至少 `-Ky`。正积分因子给 `Y-G0>=g(1-exp(-Ky*h))/Ky`，Ky=0 时为 gh。额外根外 entry/critic 费必须由此增益严格覆盖；已经进入 residual 的路径费用不可再扣。只有 lower payoff 的 residual 为正时，结论也仅属于 lower payoff。

raw-flow `R(h)=U+(R(0)-U)exp(-lambda*r*h)` 的 parent、candidate、rate 三条显式 bar 正确。U 若依赖 rate、parent state 或共享参数，U 的相关路径也必须回传；所有模态的共享 readout bar 先累计再反向一次。future raw bar 不再次乘 tanh，fresh output bar 才经过一次 output→raw。rate=0 处值不消费 candidate，但完整导数仍可能需要它，训练工作须如实收费。先计算所有完整 candidate 再缩小费账不是物理 clock 控制。

方向 Hessian contractions 不等于 dense Hessian；继续对 jets 反传需 mixed higher derivatives。detach 是新的 block-coordinate 近似，不能冒称完整共享参数梯度。固定 psi 权重仍可有 psi(state) 值和导数变化；这不同于所有状态共用固定数值偏好。整数 tick、codec round/argmax、Stop 和 active-face 切换时，普通路径导数限于固定分支。

当前映射明确：encoder/init/原23块未因此获得训练；现有115词 head 是 action lottery，不提供价值 jets；现有有限 sign 也不是新的 continuous covariance 证据。JointStepPrimitive 及 raw-flow 仍是待实现、待资格的接口设计。本收据不把解析 bar 当实际后端已通过。

## 范围与保全

V1R1 的共同旧 17 payload 中，15 件原字、两篇正文修订；新增四件为 revision、精确 patch 和 V1 handoff/MF 来源。10 份来源 snapshot 与 ledger 原件不变。独立完整 ZIP/metadata 核验不调用这些来源中的函数。此前 H2/portable 的原同行收据只在相同字节范围继承，不扩展到它们的实际结果。

本轮零 candidate import/function、零新数值例、零模型/encoder/codec/目标，零 H 调用或 Git 变更。新稿不能覆盖既有 N7/paired 的负比较，也不能把 H2 运行状态或 Colab readiness 改写成科学成功。没有真实 uniform jets、可行联合转移与完整 hard 输出验收时，真实 regret 字段必须为 null 或条件式。

V1 原件、两项问题及 R1 修正完整并存。最终接受只覆盖所列条件数学与源码接口，不新增中央文档类 blocker，不修改任何旧源、结果或全局账本。
