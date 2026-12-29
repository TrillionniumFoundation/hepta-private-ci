# 深度一 T：动态优势的可检验条件

## 1. 固定接口与真实目标

使用当前每 context 的五个状态：root、A−/A+/B−/B+。原 23 块、输入、actor、kernel、ψ 和费用固定；T 只改变各状态的实际 text head/codec 输出。不能以 LP 可分性或预测字符串替代 actual hard payload/quality。

须事先选定一致的实数对象：（一）exact hard quality、有理声明费用及归一化 law 的规范对象；或（二）把本次保存 terminal、系数、raw law/increment、action log-policy 和 root fee 的 F64 字作为精确实数输入的递归对象。后一对象的 log-policy 质量不强制为一，ordinary exp 不是精确权重。它的区间证书不包围整个生成图的 IEEE 误差。

下述代数对一致定义的对象成立，不能混用 terminal、费用或 law。尤其 PRICE 字乘 9/18、terminal 减法和 root 固定费的实际词，不未经逐字解释就等于名义 9/2000、18/2000 或 1/2000。

## 2. 单个 continuation 的可核下界

两事件质量 w−、w+ 都正，W=w−+w+，q=w−/W，p=w+/W；increment 差 d_x=x+−x−非零，不能强设 Σ=1。terminal c± 已含 Emit 与 T 本地费，不含当前 refinement 或 root 入口费。设

\[
\nu=qc_-+pc_+,\quad Z=(c_+-c_-)/d_x,
\quad F_s(y)=(1+\rho_s)y+\kappa_s y^3,
\]
\[
F_s(y)=\nu-A_s\tanh^2Z,\qquad Q_j=y-c_{R,j}.
\]

ρ、κ、A 来自当前 state 与冻结 ψ。ρ≥0、κ≥0 给 F′≥1，根唯一；实际共同 domain／rank／正质量门仍须通过。

对任意比较值 t，若

\[
\nu-A_s\tanh^2 Z>F_s(t+c_{R,j}),\tag{1}
\]

则 Q_j>t，直接由 F 严格递增可证。实际证书可从保存词精确 Fraction 算 ν、Z、F，用已资格有理 exp/tanh 给 tanh² 上界；左侧下界减右侧精确值为正即可。比较点和真实根必须落在声明域。失败表示未证明，不是调宽区间或追加实验的许可。

此门同时计真实输出收益、事件 dispersion 风险、cubic 衰减和 refinement 费。即使 c+=c−=c、风险为零，仍需 c>F_s(t+c_R)。

反向地，规范实数对象 quality≤1 给 c_max=1−c_Emit−c_T。保存词对象须另给已核的 terminal 共同上界，或向外加入 terminal 舍入误差，不能用名义式替代浮点减法边界。只要 c±≤c_max，ν≤c_max、A≥0 就推出

\[
Q_j\le F_s^{-1}(c_{max})-c_{R,j}.\tag{2}
\]

若这一上界已不足以越过静态比较值，即使完美生成也不能使该 action 有利。应保留 Stop，不改 ψ 或费用追求正结果；此门逐 context 核，不以聚合 CE 高替代。

## 3. 从 action 到 root NDU

本次 shared T root terminal 为 E，Q=(E,Q_A,Q_B)，保存 log-policy 为 ℓ_j，动态 root 固定费 f_D 在 action CE 后只扣一次：

\[
V_D=-\tfrac14\log\sum_j\exp(\ell_j-4Q_j)-f_D.
\]

给任意实际静态净值 S（同 T 静态或 strong Direct），严格优势等价于

\[
\sum_j\exp\{\ell_j-4Q_j+4(S+f_D)\}<1.\tag{3}
\]

它不假设 exp(ℓ) 和为一，适用于完整原 log-policy。用 Q 下界、S+f_D 上界形成各指数上界，和严格小于一即成证书。ordinary F64 判定另列。

对真正归一化 π 的规范对象，同 T 静态 S=E−f_S，d=f_D−f_S，则

\[
\pi_E+\pi_Ae^{-4(Q_A-E)}+\pi_Be^{-4(Q_B-E)}<e^{-4d}.\tag{4}
\]

若两个 refine 的 Q_j−E≥a>0，t=π_A+π_B，则充分条件

\[
t(1-e^{-4a})>1-e^{-4d}.\tag{5}
\]

因此需 t>1−exp(−4d)，且 a>−log[1−(1−exp(−4d))/t]/4。名义同 packet 费用 d=1/2000；保存词对象用实际 f_D−f_S。一个好 action、另一个变差时必须使用式(4)，不能略去坏 action。当前 actor 有 floor 且冻结，不能为证明重选 π。

strong Direct 用另一同容量、同监督、同预算上限的 T，其 S 可能更高，须重新用式(3)。胜同 T 静态不能简写为胜所有同信息直接策略；本次强 Direct 也是有限实现，不是所有网络的全局最优。

## 4. 两 context 的倾斜聚合

参照每行 S_i，动态 V_i，g_i=V_i−S_i，固定正 context 权重 b_i，令

\[
\omega_i=\frac{b_i e^{-4S_i}}{\sum_k b_ke^{-4S_k}}.
\]

双方使用同一 b_i，包括相同保存 log-context 常数时，

\[
J_D-J_S=-\tfrac14\log\sum_i\omega_i e^{-4g_i}.\tag{6}
\]

逐行不降且至少一行严格上升推出严格全局改善；有正有负须用式(6)或完整区间 root 比较，不能取算术平均。公共 context log 常数引入的平移在差值消掉。

## 5. 外部 hard-risk 门独立

NDU 改善不自动给 external CE 改善。对每条保留路径 h，用完整保存 log reach+emit L_h 和完整 hard net payoff Y_h（所有费且 root 费一次），

\[
M=\sum_h\exp(L_h-4Y_h).
\]

保留完整 L_h，不把浮点相加后的词擅自分解成理想 πp；native 两点正规化律也不能等同 saved logmass。用本次 hard score 重算 M，不沿用训练、旧 head 或其它输入的 M。

固定 context 权重聚合后，候选矩不大于同 cohort fresh baseline 才过独立 risk 门。严格实数安全须候选矩区间上界≤基线下界；相交即未证明。F64 接受门可独立保留为观察，不冒充此严格门。

## 6. 下一实现的固定顺序

1. 冻结参数生成全部 paid/root/Direct 输出，完整封口后读监督；不按式(2)结果换 cohort。
2. 实际 score/费/law 构造 E、c±、f_D、S。同一保留表一次分别评估原 NDU、external CE 与 Direct；不补造反事实输出。
3. 核正质量、d_x≠0、合法系数、共同域、收费位置。T 局部 PB／LP margin 不能替代 endpoint。
4. 在同一表检查式(1)/(3)/(6)和独立 risk 门；使用已有资格的区间算法，保留未证明／拒绝。此为保存值诊断，不是依测试结果训练或改策略。
5. 测试只评价训练前约定的模式选择规则。不能在 heldout 表择优后追认为事前部署决策。

T 必须在实际 paid state 产生足够有用的硬输出变化，覆盖原风险、cubic 和费用，并通过强 Direct 与外部 risk 对照。这些门可以失败；Stop 是正确可行选择，而不是实验失败。
