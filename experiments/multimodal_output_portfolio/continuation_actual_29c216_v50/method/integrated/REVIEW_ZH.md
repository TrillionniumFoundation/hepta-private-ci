# 三角归因后方法：独立数学与源码对应审阅

## 结论与版本

**结论：ADMIT_CONDITIONAL_THEORY_INTEGRATED。** 六个命题、CE/C0 局部微分、费用位置、有限自归一偏差及 94 类共享律抵消反例，在文稿声明的条件下成立。没有发现需要另改候选或旧科学定义的新错误。

原 METHOD V1 的 C5 不能单独作为完整参数链使用：若切口微分已经是含初态的全参数微分，再加完整初态项会重复计数。作者已用独立勘误修正这一点。本交付的 **METHOD_INTEGRATED_ZH.md** 已直接替换 C5 为 C5a/C5b，并更新相应引用；读者不必自行拼接两份正文。原 METHOD、勘误及各自来源原件完整保留，旧包没有改写。

| 审阅输入 | 精确身份 |
|---|---|
| METHOD V1 | 23,761 B / `6e486ebf04a30f7bd3d78e917bec1837706294d7fc79d916099d04b464623755` |
| 链式勘误 | 2,252 B / `fb5a4fbc0c4a257cb2cdbb8539e17e937ab77ad438f7bd97240f637350a1ee5f` |
| 完整合并方法稿 | 25,416 B / `f0e5eb3db5133376d8649e997166b9c25a75e772e1669f5e5c4c81505d465144` |

本次只做手工推导、全文源码阅读及 29 项字节/归档/身份检查。没有执行候选、区间核、归因函数、模型、reader、native、H 或新科学计算；没有读取实际 A/B/C 输出，不填写实际主因、改进或采纳结论。

## 1. A/B/C 与判定范围

全文核对固定 `interval_split.analyse`：A=v1−vh，B=vh−v0−d，C=Δ64−(v1−v0)，故 d+A+B+C=Δ64。d 由保存条件梯度与实际 F32 位移的精确词点积给出；Δ64 是实际 before/after 二进制词之差。两者都不能换成显示小数或请求的理想步长。

对真实有序区间 [l,u]，minabs=max(0,l,−u) 和 maxabs=max(|l|,|u|) 正确。某项 minabs 超过另两项 maxabs 之和，是明确的充分主导证书。d+A.upper+B.upper+C.upper<0 是保证实际负变化的充分包含判据；它与“只看到 A<0”不同，也不是区间不分离时的必要证据。控制表替换量 vh−v0 严格正、完整实际量 v1−v0 严格负时，固定参照中的内容通道反转结论成立。

分开计算再相加会丢失重复 v0/vh/v1 的相关性，因而可能更宽；恒等式被包含不反向认证三个输入包络。该限制与源码 `telescoping_identity_enclosed` 及独立来源义务一致。

## 2. 三个局部改进命题

**命题 1：同 codec cell。** 在完整邻域内固定 payload、拓扑、分支、目标、费用定义，并存在所声明的可微实数扩展，q(W)=q0，故 F=f0，梯度等价。只知道两端点分数相同不能证明中间 payload 或完整邻域固定。有限量化 cell 的严格内部证书、greedy 每个 prefix 的 2e<m 归纳均是充分条件；需要同时覆盖 EOS、长度、cache 和分支，文稿没有把这些证书当已取得。

**命题 2：带误差的下降引理反向使用。** 这里 L-Lipschitz 必须按同一范数对理解：\(\|\nabla f(x)-\nabla f(y)\|_*\le L\|x-y\|\)。沿 W0+tδ 积分，线性误差至少 −ε‖δ‖，梯度变化余项至少 −L‖δ‖²/2，因此式 (2) 正确。它使用实际 F32 落点 δ；端点实现/参照误差分别上界为 e0、e1 时，再减 e0+e1 正确。四质量需各自的同域参数与余量，不能借用 J 的常数。原 policy-only 50/90 不覆盖 shared-W、generator 或 support 改变。

**命题 3：任意 proposal 的端点接受。** 同一函数与来源上，J1.lo>J0.hi 直接证明这两个端点的严格改善；H1,m.lo≥Hinitial,m.hi 是不低于该实际初始质量的充分条件。该条件可以保守，但不依赖 proposal 梯度正确。它不证明未试点、收敛、泛化或全局最优；不能事后用新 real-word 标准替换旧 F64 臂的接受规则。

有限半径后继被明确列为尚待另立协议的方案。固定基准、固定最多候选数、完整新端点、失败全部保留和无合格点 HOLD 的表述成立；当前文稿本身不授权执行这些候选。

## 3. CE 的完整微分与 raw mass

令 \(L_0=\log\sum e^{\ell_a}\)，\(L_1=\log\sum e^{\ell_a-\eta u_a}\)，则 \(T=(L_0-L_1)/\eta\)。两项 LSE 的全微分给出

\[
dT=\rho^Tdu+(\pi-\rho)^Td\ell/\eta
 +(\mathbb E_\rho u-T)d\eta/\eta.
\]

式 (5) 三项的符号和 η 分母正确。固定 η 与硬表、独立可动的完整 logits 下，bias 梯度是 (π−ρ)/η。若 ℓ=αm 或 η、m 同参，必须把实际 dℓ 代入并累加直接 payoff 路径；公式不允许把共享输入漏掉。`gc_cells.shared_value_pullback` 只在真实同 q 同时作 value/logit 输入时采用该特例，与文稿限制一致。

\(T_{raw}=T-L_0/\eta\) 追加的项为
\(-\pi^Td\ell/\eta+L_0d\eta/\eta^2\)。因此 raw 的 log cotangent 为 −ρ/η，normalized 为 (π−ρ)/η；raw η 项仍等于 (Eρu−Traw)/η。逐字对应 `gc_cells.pullback` 的 raw/normalized 两路和 eta_diagnostic；代码冻结 η=4，不自动训练该诊断量。

以保存的 log-policy 字解释为精确实数，Σexpℓ 未必严格为 1。strict `ce_pair` 同时保存 raw、normalized 与 −L0/4，文稿没有消掉这个质量项，也没有把它说成机器 sampler 自动支付的效用。

## 4. 两原子 C0、费用与状态偏好

归一 raw weights π=w/S 时，\(d\mu=\sum\pi_i du_i+\sum(u_i-\mu)dw_i/S\)。两点的加权协方差与方差分别为 π−π+ΔxΔu 和 π−π+Δx²，所以 z=Δu/Δx；这不要求实际方差等于 1。

对 F=ay+κy³−μ+A R(z)=0，全微分的分母 D=a+3κy²，得到式 C2；\(dz=(du_+-du_-)/d-z(dx_+-dx_-)/d\)。由此 C3/C4 的全部符号成立：minus utility 为 (π−−gz/d)/D，plus 为 (π++gz/d)/D；minus increment 为 gz z/(Dd)，plus 为其负；raw weight 为 (ui−μ)/(DS)；系数 bars 为 −(y,y³,R)/D，均乘父 seed λ。

`modal_native_adapter` 确实以 mean_bar=λ/D、z_bar=λgz/D 取得原 native VJP，并用 weight_plus−weight_minus 加两条 increment_probability_derivatives 合成 p bar。理想 q=1−p、d=1/√(pq) 时，代入 z=√(pq)Δu 得到 `implicit_bernoulli` 的同一概率式。对实际 raw words，S、span、native primal 都有自己的保存身份；文稿没有把理想式写成全 IEEE 逐字证明。RN(1+ρ) 的保存词与 exact(1+ρ) 分开，未授权对 RN 运算本身套 da=dρ。

| 位点 | J 的实际表达/局部 fee bar | 对照源码 |
|---|---|---|
| 共同 terminal P | 两 child 都先减 P；bar=−λ/D | `gc_objective._native_forward`、native inverse |
| current 与 dynamic_root | inverse 后各减一次；每个局部 bar=−λ | `modal_native_adapter.forward`、`gc_objective.evaluate` |
| Stop | terminal−static_total[15] | `gc_objective.evaluate` |
| critic | row action CE 后减一次；bar=−row_seed | `gc_reverse._row_scalar` |
| 四 H | event/action/context normalized gross CE，无现金费、无 C0 | `gc_objective.evaluate`、strict `evaluate._row` |

terminal P 在 Δu 中相消，但不在 μ 中相消；因此它仍以 1/D 穿过 inverse。把该费移到 inverse 外会改变有限步目标。其他费用若未来依赖状态/参数，须按真实局部路径导数；当前 frozen price 不训练。

固定 ψ 参数仍通过前八个归一物理坐标产生 ρ/κ/A；native full_state 已含这一链。`gc_reverse` 再汇总 state/carry/readout 时显式 `no_second_psi_addition`，不能重复加 ψ。当前 ContinuationBox 和 native child-bar 门有具体有限域；更大域的负偏导反例不是现有域的实际 bug。`modal_error_contract.whole_box` 是独立充分共同域证书，不能冒充每条新 GC 路径无条件都执行过的门。

## 5. C5 的唯一实质更正及完整共享参数口径

原 C5 若把 dt 等理解为完整参数微分则会重复初态。例如 s_init=θ、t=s_init、J=t，正确 dJ=dθ；全 dt 再加完整初态 bar 会错误得到 2dθ。勘误确实修正这一表述问题，不能只用“真实路径相加”替代切口定义。

合并稿 C5a 先给 NDU 子图的独立输入全微分，不额外加已通过这些输入进入的初态项。C5b 再以这些 bars 作 seeds，在实际生成 DAG 内固定每个运算的父输入求局部参数偏导；初态作为该 DAG 根输入，贡献一次。若 encoder 内部也展开为节点，其局部贡献不能和整块 encoder 的全参数导数重复相加。

同一 θ 可以在多个真实运算中使用；求和的是这些不同局部参数边，不是同一路径的两种写法。实源码 `gh_terminal.hard_provider` 给五列 derivatives=None，`gc_terminal` 拒绝为 retained_hard_constant 填 straight-through；这是条件硬表定义，不是证明硬 codec 对 θ 的导数为零。其他 actor/event/ψ/state 路径仍可产生非零共享 W proposal。

`gc_reverse` 的 raw/output 两条持久 cotangent、真实 tanh 边一次、state 汇合、initial/input embedding 两条不同边求和，与修正口径吻合。两行同列上游已带 context seed，末端 shared 参数求和不能再除 2。本文不把局部投影桥升级为全 foundation tower 训练，也不把离散预算/Stop 边界当普通微分。

## 6. score 估计、全支持与命题 4—6

固定支持、可交换微分/积分时，C6 是正确 score 恒等式。它本身不能制造不可用的硬回报 dh。若风险分母 M 和父 adjoint 是固定已知量，对相应固定被积函数的独立均值可无偏；同批估计 M 后取比、log/cubic 或代入学习的 seed 一般有偏。逐 moment 无偏不等于递归值或梯度无偏；对已完整概率反向的 law 再加 score 会重复计算。

**命题 4。** 所有 πa>0、η>0、硬表对参数固定时，π=ρ 等价于所有 exp(−ηua) 相同，等价于所有 ua 相同。结论针对完整 logits 梯度；受限参数子空间零投影不能逆推硬表常量。top2 评分相等不能排除 FULL94 信号，反向也不保证 FULL94 在共享参数上有改进方向。

**命题 5。** 两个叶同温度、同 π、两组 47 类互换 0/1 评分，M1+M2=1+exp(−η)。根 normalized CE 的 exp 值为该和的一半，因此根值对整个共享 π 恒定。祖先偏导分别为 M1/(M1+M2)、M2/(M1+M2)，严格为正；每个叶自身完整 logit 梯度仍非零。故抵消不依赖负 child bar 或浮点误差。它只是合成存在反例，不描述两个实际开发输入。条件 logits 的新参数类需要部署可见信息，不能用目标、未来输出或隐含 row 标记作弊。

**命题 6。** 总变差按标准定义 \(\sup_E|\hat\pi(E)-\pi(E)|=\frac12\|\hat\pi-\pi\|_1\)。将固定 payoff 平移到 [0,D] 后，两个指数期望差至多 τ(1−exp(−ηD))，各自至少 exp(−ηD)，所以较大/较小之比至多 1+τ(exp(ηD)−1)，取 log/η 得式 (8)。D=0 时误差为零。该式只覆盖固定硬表与归一 law 的误差；η/硬表/费用或 raw mass 改变须另计。固定有限图传播需要实际共同域 Lip 条件，不能用某次单点 Jacobian 代替。

## 7. 保留的实施边界

完整有限支持消除的是指定有限表上的抽样比值误差；它不免除生成/评分/保全成本，也不提供无限自由文本的支持或全 IEEE 可微图。固定 random words 是功能重放，不证明熵、均匀或独立。规范 tariff、离线枚举实际成本、部署单条路径实际成本仍须分开。

J 是固定外部偏好的 NDU 目标，四 H 下限只有规范另行要求时才是约束。J-only 真实接受不能被事后改名为四质量全不降，HOLD 也不能据此改写为全局无可行改善。新半径、参数类、支持、预算与接受标准均需在新端点出现前独立冻结。

最终准入对象是完整合并方法的条件性数学说明，非新实验/源码 runtime 的资格。原三臂、B、FULL94、sampler、归因核和严格端点标准均未改变。
