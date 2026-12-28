# Q48 Riccati 在有限事件 DAG 上的全局包围、策略损失与停止条件

状态：本文给出数学证明与待执行固定参考入口。它不声称 Rust 已增加精度后端，也不改变现有 owner、费用、时钟或策略。实际结果必须由独立结果文件给出。

## 1. 接续已有成果，限定本次新增内容

已接受的 ENCODER_CONTROL_SUFFICIENCY_ZH.md 第 7、8、10、12 节已经证明单调 Lipschitz backup、law-TV 误差、独立物理风险与同一值对的 secant regret。其全文 blob 为 414c4c19b306e82a68c22fbbbccac34177900951，33,606 B，SHA256 081bd72c15dcf0054290248fb9e11c43d23d39c138b7ee4325c433664f571b96。

已接受的 finite adjoint 第 3、4 节给出全部 incoming 相加的伴随；源包 0c724d78f287558f742b027cac38c5e8809eb310。有限 law 审计第 3 至 5 节区分 Bellman 上界、共享策略可行见证与严格优势；完整包 0fefdeba6e3f20284f29490483593b3becc2e95b。费用位置证明完整包 0d886d12e117c8c1127c1cf5963006c982d50a96。

本次只把上述结果接到已冻结的 Q38 输入、Q48 指数、Q32 向外取整核，明确全图缺陷账本、共享子节点、五菜单歧义和精度停止。Q48 原核和旧精确 Taylor/Q96 核均逐字复用；本次不再证明它们的全部整数算术。Q48 源及证明实际包为 898abbfd779af5b4d34a38006689528d0cb3c239，288,323 B，SHA256 e40b0eb11bfb2243bd1d367e86d90b3215d9eb853b5f8ef4bfee22b7faa6e442。

## 2. 原算子对应的 filtration 与状态

设有限无环图的节点是完整的条件状态。服务开始时，持有系数 P、时长 d 和可用动作已知；服务内没有新的公开信息，也不能中途改变已承诺的控制；完成时才揭示子节点。完成前的条件值为子值的完整条件均值。因此

\[
V_n=F_{E_n}(m_n),\qquad m_n=\sum_c p_{nc}V_c,\quad
F_E(y)=\frac{4Ey}{4+(1-E)y},\quad E_n=e^{4a_nd_n}.
\]

在一般 martingale/jump 递归效用中，服务内解确定性的 backward ODE，完成瞬间的 martingale 跳为子值减条件均值，得到这个事件时钟 backup。这里的条件均值先于 flow。

它不能无条件替代连续可观测 Brownian BSDE：若服务中能够学习新信息，未来条件均值随时间变化，单个 F_E(E[Y]) 通常不足。随机时长、系数或动作若在服务开始以后才揭示，也必须拆成正确的事件或 pending 状态，不能直接塞入共同 E。

已有 mean-before-flow 反例的 filtration 含义是：Y 等概率取 -4、0，E>1。末端才揭示给

\[
F_E(\mathbb EY)=-\frac{4E}{1+E}.
\]

若起点立即揭示，每个分支在固定点 -4 或 0，事前值为 \(\mathbb E F_E(Y)=-2\)。后者比前者大 \(2(E-1)/(E+1)\)。这是两个不同的信息时序，不是同一 Brownian 问题的两个解。

令 D=4+(1-E)y。对于 E≥1、y∈[-4,0]，

\[
F_y=\frac{16E}{D^2},\quad F_{yy}=\frac{32E(E-1)}{D^3},\quad
\frac1E\le F_y\le E,\quad |F_E|\le1.
\]

所以已有信息时序差满足

\[
\frac{E-1}{4E^2}\operatorname{Var}(Y)
\le \mathbb EF_E(Y)-F_E(\mathbb EY)
\le \frac{E(E-1)}4\operatorname{Var}(Y).
\]

这是本节的解析说明，本次固定数值入口不增加该反例的执行次数。

节点身份必须包含实际可见历史或其已证明充分统计、条件 law、模型/profile 版本、时钟与剩余期限、资源和 paid masks、held P，以及终值费用所需的累计成本 C。两个抽象任务节点只有这些值相关状态相同才可共用缓存。费用证明中的 W=U+C 变换依赖 C，不能将不同累计费用的状态合并后再加一个常数。图中的终值已经包含全部费用；本次 toy 图的边费用声明为零，不能据此推断生产 owner 免费。

## 3. 从具体整数核得到局部宽度缺陷

记 Q=2^32、S=2^48。原注册域为 P_L,P_R∈[-Q,Q]，整数 d∈[0,9]，

\[
a=\frac{4Q-P_L-P_R}{256Q},\qquad
u=4ad=\frac{(4Q-P_L-P_R)d}{2^{38}}\le\frac{27}{32}.
\]

原 40 项向外 Taylor 核返回整数 e^-≤S exp(u)≤e^+，且 e^+-e^-≤54。令

\[
\kappa_n=e_n^+/S,\qquad \delta E_n=(e_n^+-e_n^-)/S.
\]

条件整数质量 M≤64。核直接对 \(Z=-\sum_c count_c\,child_{raw,c}\) 运算，不先将 mean 舍入。对每个端点用

\[
-F_E(m)\,Q=\frac{4eZQ}{4SMQ+(e-S)Z}.
\]

下端是负的正幅值 ceil，上端是负的正幅值 floor；不能使用负数截零冒充 floor。原 Q48 证明已覆盖分母正与全部 i128/u128 中间量。

给定 child 区间 \([L_c,U_c]\)，宽度 \(W_c=U_c-L_c\)，当前 service 输出区间宽度满足

\[
W_n\le \kappa_n\sum_c p_{nc}W_c+\beta_n^{num},\qquad
\beta_n^{num}=\delta E_n+2/Q. \tag{1}
\]

证明：依次改变条件 mean、指数 E，再计两个端点各不足一 tick 的外取整。使用 \(F_y≤\kappa_n\)、\(|F_E|≤1\)。式 (1) 是保守、可相加的宽度界，不是宣称每一步实际恰损失两 tick。

对没有 child 不确定性的单个点输入，原证明另给整数输出宽度至多 2 tick。这个结论不能跳过式 (1) 直接套到整个 DAG。

本次数学 refinement 对照复用原 48 项精确 Taylor/Q96 核。其指数包围宽度小于 2^-192；非零 Q38 参数的 Q48 包围至少一 Q48 tick，因此这里仍可用较松的 \(\delta E_n+2/2^{96}\)。u=0 时两核指数都严格为 1。Q96 只是参考后端，不是已准入的生产 Rust 能力。

## 4. law 缺陷与数值缺陷分别记录

若已声明的 nominal law 为 \(\hat p\)，真实 law p 与它在同一已覆盖条件支持上的 TV 距离不超过 \(\varepsilon_n\)，其中 TV 是半 L1，则对 [-4,0] 上的子值，

\[
\left|\sum p_c V_c-\sum\hat p_c V_c\right|\le4\varepsilon_n.
\]

故单端值偏差至多 \(4\kappa_n\varepsilon_n\)。当 \(\varepsilon_n≤tv_{raw}/Q\)，参考模块取

\[
R_{raw}=\left\lceil4e^+tv_{raw}/S\right\rceil,\quad r_n=R_{raw}/Q,
\]

将数值区间两侧各扩张 r_n，再与已知不变量 [-4,0] 相交。宽度缺陷变为

\[
\beta_n=\delta E_n+2/Q+2r_n. \tag{2}
\]

概率误差只有在支持、合法动作、条件状态和 payoff 范围都已覆盖时才可这样处理。未知新事件或改变 filtration 不是一个可以无依据填写的 TV 数字。若原 counts 是固定 law 的精确值，应设 \(\varepsilon_n=0\)。

对于任一标量近似值，若单步 operator/rounding 误差为 \(\xi_n\)，则同样得到已知的值误差递推

\[
e_n\le \xi_n+\kappa_n\bigl(\sum_c\hat p_{nc}e_c+4\varepsilon_n\bigr).
\]

这是 §1 所列已有理论的具体接线。风险概率使用物理条件 law，不乘 \(\kappa_n\) 或 utility secant。

## 5. 完整 DAG 宽度与共享 child

终端取 \(B_n=U_n-L_n\)、\(\beta_n=B_n\)。服务按

\[
B_n=\beta_n+\kappa_n\sum_c p_{nc}B_c.
\]

固定完整共享表策略在 choice 只沿选定 action；其 choice \(\beta=0\)、系数 1。Bellman relaxation 则取 \(B_n=\max_a B_{child(a)}\)，因为 \(\max U_a-\max L_a≤\max_a(U_a-L_a)\)。倒向归纳得到 \(U_n-L_n≤B_n\)。

固定策略下令根权重 \(\omega_{root}=1\)。按拓扑顺序正向传播：服务每条边增量为 \(\omega_n\kappa_np_{nc}\)，choice 沿选定边增量为 \(\omega_n\)。同一 child 的全部 incoming 必须相加。因此精确恒等式为

\[
B_{root}=\sum_n\omega_n\beta_n. \tag{3}
\]

它是把每条路径展开后再按节点合并，既不能覆盖旧 incoming，也不能对所有不同节点不带概率地求和。某 child 虽只缓存求值一次，可以由多个历史以不同质量到达。

固定示例 diamond 的根以 1/3、2/3 到达两个父节点，两个父节点都到达同一个 leaf，所有 flow 为 d=0。leaf 的正确权重是 1；若最后一条 incoming 覆盖前一条，只得 2/3，会低估该 leaf 的实际区间变化。缓存共享和概率累计是两个独立问题。

Bellman 全菜单上界不能只沿 incumbent 的占据权重传播。对所有可能选择保持上界，需反向 max，或给覆盖全部策略路径的合法 envelope。式 (3) 的精确固定策略版本不能偷换成全策略最优值的同一个权重。

原 EP11 的两个 prefix 与后续公共时钟给每条完整路径 \(\sum4ad≤31/32\)，于是 exact flow 乘积小于 3。最多 11 个正整数时长服务的 Q48 安全因子仍满足

\[
\prod\kappa_n\le e^{31/32}(1+54/S)^{11}<e<3,
\]

因为 \(594/S<1/32\)。这只属于该完整 profile；不是任意新 DAG 的常数。即使乘积小于 3，局部缺陷仍须逐节点累加，不能得出全图 2 tick。

## 6. 真策略 regret 与 interval width 不混淆

先固定同一 exact law、合法菜单、完整费用和时钟。令 \(V^*\) 是可逐节点拼接的 Bellman relaxation，\(\pi\) 是一个实际兼容的共享 public-key 表。服务处

\[
D_n=V_n^*-V_n^\pi
=k_n\sum_c p_{nc}D_c,\quad
k_n=\frac{16E_n}{D(m_n^*)D(m_n^\pi)}\in[1/E_n,E_n].
\]

这里的 secant 必须取同一对条件均值；不能把终值均值、candidate/cheap 值或其它参考的 slope 混入。

choice 处定义 \(\delta_n=V_n^*-Q_n^*(\pi(n))≥0\)，则

\[
D_n=\delta_n+D_{child(\pi(n))}.
\]

因此 exact regret 是沿 \(\pi\) 的全部 incoming 权重对局部 \(\delta_n\) 求和。用 \(\kappa_n≥k_n\) 和

\[
\bar\delta_n=\max(0,\max_a U_a-L_{\pi(n)})
\]

给可计算上界。如果 \(L_{\pi(n)}>\max_{a\ne\pi(n)}U_a\)，则该节点的 exact \(\delta_n=0\)，不能仍把非零区间宽度称作正 regret。

另一个直接有效上界为

\[
0\le V_{\mathcal C}^*-V^\pi
\le U_{\rm relaxed}-L_\pi, \tag{4}
\]

其中 \(\mathcal C\) 必须包含这个可行 \(\pi\)。共享参数或 shared-key 约束会破坏逐节点 pasting；它们不破坏 relaxation 上界，但 relaxation 的 lower 本身不是该受限类的可执行下界。下界必须来自完整兼容策略的同图递归。

严格当前动作的 interval 优势只说明 local relaxed choice；若要宣称整策略最优，仍需其后续 closure 和全局 bindings 兼容、value law 一致。已完成 finite-law 审计之所以能得 true regret=0，是这些条件全部另有实际见证；不是仅因根区间很窄。

本次声明 law-TV 不确定的 fixture 不调用 exact same-law secant 身份，而保留 robust upper 减兼容策略 lower。风险约束也必须另外按普通概率核实。

## 7. 五菜单歧义、refinement 与有限停止

对任意有限 K 个 action，只有存在 a 使

\[
L_a>\max_{b\ne a}U_b
\]

才返回 StrictLocalChoice。候选集合可以取 \(\{a:U_a≥\max_bL_b\}\)。两个区间重叠不能写成等价，区间相同也可能掩盖真实排序。严格相等的 singleton 仍不满足这个 strict gate；若生产另有 tie policy，必须独立显式注册，不能在本接口偷偷回退。

本次包含 Emit 加四个 Refine 的五菜单形状。旧 Q48 数学 helper 的四槽限制仅属于旧 fixture，未调用它；新原型固定 K≤8，理论对一般有限 K 成立。toy 的菜单名不表示使用了生产 MP1 的真实费用或状态。

同一输入的有效 refinement 必须保持 graph/law/profile/P/clock/cost/完整上下文身份。新旧均为有效包围时可取交集；独立有效但不嵌套的包围不可因更窄就擅自替换语义。变更输入必须失效相关 ancestor cache。

若真实最优与次优 gap 为 \(\gamma>0\)，且所有相关区间宽度趋零，则当赢家和竞争者的总宽度小于 \(\gamma\) 时 strict gate 必通过。反之，exact tie、不可消除的 law/terminal 不确定性，或当前后端固定精度，都可能永远不通过。有限工作帽必须返回 Ambiguous 或带完整前缀的 BudgetExhausted，不能捏造 argmax。

实际停止只看严格 interval inequality，不需要知道未知 \(\gamma\)。一次重复相同 Q48 调用不会增加精度；cache hit 不算新的数值返回。Q96 reference 证明某个 coarse overlap 可由更细的合法数学运算拆开，但不能据此宣称当前 Rust 已支持 Q96。直接把原 u128 公式的 S 改为 2^96 会改变位宽证明，禁止这样自动升级。

## 8. 可核精度分配

对固定兼容 \(\pi\) 和冻结的安全 \(\kappa\)，式 (3) 直接给预算 \(\sum\omega_n\beta_n≤\epsilon\)。若其它输入与权重保持不变，把某局部 \(\beta_j\) 减少 \(\Delta\)，根账本减少恰 \(\omega_j\Delta\)。这解释为何共享高 incoming 的 child 值得优先细化。

它是一个充分误差预算，不是已证明的最省计算调度。更改 \(\kappa\)、law 或策略时须重新计算；选择未确定时必须覆盖各竞争分支。局部数值、输入 terminal 宽度与 law 半径要分项保存，避免把无法靠精度消除的缺陷当作 rounding。

## 9. 固定可执行验证与失败边界

固定五图：六服务链、共享 child diamond、五动作可细化重叠、五动作 exact tie、五动作 intrinsic law overlap。每图各计算 Bellman/fixed-policy 的 Q48 与原 Q96 四个视图，共 20 个图视图；不会调旧48向量入口。

预定数值工作是 Q48 指数 2 次（一个 d=0）、40 Taylor term、12 conditional flow；原 Q96 flow 13 次，其中 12 个图服务和一个独立六时长 semigroup 对照。固定策略视图只复用完全相同的真实缓存返回。独立 checker 重新建立均值分子、Mobius outward、所有 incoming、局部缺陷、根界和解析 small examples，不使用本模块的后向答案当期望值。

可细化例两个 true action 分别为 \(-1-1/(64Q)\)、\(-1-2/(64Q)\)，coarse 区间相同但 gap 为 \(1/(64Q)\)。law 例均值为 -2，TV≤1/64；允许的两端 law 分别给 -33/16 和 -31/16，安全 action 为 -2，所以合法 law 的最优动作确实不同。

全部输入、源、预算在入口前冻结。第一次失败、已返回数值和已完成图前缀保留；不以修改帽或期望覆盖失败。无 H、Reader、模型、Rust、owner、参数或原生产图的新执行。有限检查验证这些固定实现接合，通用结论依赖以上证明而不是枚举代替证明。
