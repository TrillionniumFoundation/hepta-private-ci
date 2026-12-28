# 不确定费用和完成时刻下的 Riccati-NDU 严格选优合同

## 1. 范围、原算子和信息时序

本件只补充 uncertain cost/time 的数学与 ledger 接口，不修改正在 gate 的 prepaid/point-clock Rust 源，不调用 owner、Reader、模型、native 或旧验证入口。已有 DAG 传播、费用位置保持和边界耦合结果作为前件，不重新计为新贡献。

原服务原子为
\[
F_E(y)=\frac{4Ey}{4-(E-1)y},\quad
a=\frac{4-P_L-P_R}{256}\in[1/128,3/128],\quad E=e^{4ad}.
\]
P 为归一化的 [-1,1]²，y∈[-4,0]。每个服务原子内持有 P；在该原子的实际信息结构下，固定服务时长且无新可见信息，完成边界才取 child 的完整条件均值，再施加 F。下文 d≤d_max 必须有真实合同；复用当前 d≤9 核时不能自动放宽。

完整状态至少包含 C、t、P、公开历史/条件信息、任务与计算预算、paid/held、pending、deadline、合法菜单、owner 版本、law/source identity。只取 latent 或 reward 边际通常不够。

动作行 Q_a(x) 指完整状态 x 下一个明确动作及其合法 continuation 的真实递归值。固定 tail 的行比较不等于所有未来策略下全局最优。共享静态 key 仍须跨分支一致；隐藏世界分别最优不形成可执行 lower。

完成 law 应保留 (K,D,O,S',P',failure/terminal) 的联合关系。费用、时长、质量与失败可以相关，不能只匹配各自边际。

若 D 在服务前已真实公开，可按该信息使用相应原子。若 D 到完成/存活过程中才揭示，不能擅自写 E_D[F_exp(4aD)(E[Y|D])] 当原值；这可能提前公开 D 或漏掉存活信息。须显式 pending/age 事件图，或已认可的同 filtration 数值模型。下面逐原子界只用于确有 F(mean) 语义的原子；多事件行动须按其真实图递归。

## 2. 共同域，而非事后挑选误差

本轮冻结非空集合 X，覆盖实际 evaluation 完成后的 C/t/P/完整公开状态、条件 law 的证据集、source identity，以及成本、deadline、资源、风险 continuation 的语义。

未来随机事件留在每个场景自身的 joint conditional law 内；模型不确定域 X 是另一层。上下界对 X 同时成立，不能看到实际 fee 或选定动作后只保留有利场景。

每一行记录完整 tail/program 或 value bound 身份、合法状态子域、risk/预算前件、费用所在 terminal payoff、数值误差阶段和未覆盖分支。未计算、取消、预算耗尽、输入不准入不能当作该行价值 0 或负无穷。

## 3. 原算子的精确微分界

记 D_y=4-(E-1)y。E≥1、y∈[-4,0] 给
\[
4\le D_y\le4E,\quad F_y=\frac{16E}{D_y^2}\in[1/E,E],
\]
\[
F_E=\frac{4y(4+y)}{D_y^2}\le0,\quad
\frac1E-|F_E|=\frac{(4+(E+1)y)^2}{E D_y^2}\ge0.
\]
令 β=log E，则 |F_β|≤1。因而固定 continuation mean 时，
\[
|F_{\exp\beta}(y)-F_{\exp\hat\beta}(y)|\le|\beta-\hat\beta|.
\]
固定 y 和持有系数时 |∂_dF|≤4a≤3/32。它仅控制算子本身，不控制随时长改变的 child state、conditional law、deadline 或菜单。

对合法 d,d_0≤d_max，
\[
|\beta-\beta_0|
\le\frac3{32}|d-d_0|+\frac{d_{\max}}{64}\|P-P_0\|_1.
\]
证明可先用恒等式 4ad−4a_0d_0=4a(d−d_0)+4d_0(a−a_0)，再用 a 的范围与 |a−a_0|≤||P−P_0||₁/256。直接对同域 β 求界通常更紧；矩形包围可以保守，但不能删掉不利相关组合。

## 4. 完整 continuation / law 误差

给定同一可复核 coupling Π，将两个 completion outcomes 配为 z,z_0。child state 必须含 C'=C+K、t'=t+d、后继 P、公开信息和合法菜单。

若好配对上有局部界
\[
|v(z)-v_0(z_0)|\le
L_C|C'-C'_0|+L_t|t'-t'_0|+
L_P\|P'-P'_0\|_1+L_s\,dist(S',S'_0),
\]
坏事件 B 的概率≤b_cross，其真实 value 跳幅≤J≤4，则
\[
|m-m_0|\le L_C\epsilon_C+L_t\epsilon_t+
L_P\epsilon_P+L_s\epsilon_s+Jb_{\rm cross}+\epsilon_{\rm model}.
\]
epsilon 为同 coupling 的距离期望上界；坏事件不要求局部 Lipschitz。epsilon_model 必须单独定义所覆盖的额外误差，不可当任意残差袋。

同公共 branch 字母表、child 盒为 [-4,0] 时，也可用
|Δm|≤max child 误差+4 TV，TV=半 L1。
连续 law 与经验 law 的 TV=1 时这个界通常无用，不能用小 Wasserstein 擅自替代；应给 coupling 和真实边界跨越概率。

L_C 需固定信息/continuation/费用位置前件。C 或 t 的微小变化跨过资源、terminal 或合法菜单边界时，应列入 B。终值越出 [-4,0] 时 J≤4 和当前核的域也失效，不能暗加 clip。

故逐原子完整行误差满足
\[
|\Delta Q|\le e^{\beta_{\max}}\epsilon_m+\epsilon_\beta+
\epsilon_{\rm num,post}.
\]
backup 前的误差先进入 epsilon_m 并放大；backup 后的外向误差才直接相加。3/32·Δd 不能独自承担真实 latency 的全行变化。

## 5. Uniform interval 与完整图传播

若对全部合法 x∈X 同时有 m_a(x)∈[m^-_a,m^+_a]⊂[-4,0]、β_a(x)∈[β^-_a,β^+_a]，单原子由单调性给
\[
L_a=F_{\exp\beta^+_a}(m^-_a),\qquad
U_a=F_{\exp\beta^-_a}(m^+_a).
\]
exp、未舍入的条件均值和 Mobius 都须外向包围；中心浮点数不是证据。

多服务/随机完成行应按真实有限图倒推。完整 conditional mean 始终在 flow 前；共享 child 按所有 incoming 概率累加，不只数一条路径。choice upper 可以来自更宽合法 class 的放松；lower 要有完整可行程序，不能在共享 key 未证可拼接时逐节点随意 max。

复用已接受的 same-pair secant：g_s∈[exp(−β_s),exp(β_s)]，沿实际 policy 的边有 Ω_child += Ω_s g_s p_s,child。局部模型误差、rounding 或 regret 乘 Ω 后求和；用 exp(β_s^max) 代替 g_s 可得保守 envelope。整体宽度依累计 clock，不是“局部两 tick 因此整图两 tick”。

风险只沿物理 p 传播，不乘 utility secant。全局风险约束需要完整 budget/capital state 或完整程序约束；逐动作 marginal risk 过滤不能自动解决原全局约束问题。

## 6. 完整菜单的严格 winner

令 A(x) 为真实合法菜单，A_cap=交_x A(x)，A_union=并_x A(x)。提前承诺共同动作 a，至少要求 a∈A_cap。

若 L_a 对全域有效，且所有可能同时合法的竞争动作都有完整 upper，并满足
\[
L_a>\max_{b\in A_{\rm union},\,b\ne a}U_b,
\]
则 a 在每个准入 x 的完整合法菜单中严格胜出。只比较 intersection 会漏掉某个场景新出现的优动作，不能给完整菜单最优/后悔保证。

更紧的充分条件是对每个竞争动作给共同场景差界
inf_{x:b∈A(x)}(Q_a(x)−Q_b(x))>0，
但不能从两个边际中心值猜出该界。

实际 evaluation 完成后，真实核对 C/t/P/完整状态/版本，可把 X 缩为与观察一致的 X_obs，再按其完整菜单比较。它不是把旧时刻的合法性直接搬到新时刻。

接口支持一般有限 K，当前五菜单包括在内。缺任一必需 competitor upper、interval 重叠或只在端点相等，严格接口返回 Ambiguous/Incomplete；重叠不证明 equivalence 或 optimum。不存在严格 winner 不等于任务不可学，也不自动意味着 Emit。

## 7. Ledger 接合与返回语义

建议返回携带冻结域/source/state 身份和完整已完成前缀：

- StrictWinner：全部菜单界、winner、严格最小间隔，以及 risk/预算前件。
- Ambiguous：全部已完成行界、可能 winners、overlap 和可用 regret 上界。
- Incomplete：阶段/原因（工作帽、取消、算术、缺行）、已有界、真正可行 incumbent 若有。
- DomainMismatch：实际 C/t/P/state/menu/law 超出冻结域，明确失效字段。
- Blocked：已经真实付费或开始 pending 后无法按声明 law 完成；保留 paid/work/pending 和失败前缀。

实际 Plan fee 与计算/检查 work 不因未提交 owner clone、Ambiguous 或 Incomplete 退款/回滚。reservation 不自动算已支付 C。动作名义 MAC 仍按原执行/承诺规则记账，未执行动作不能先扣后把“退还”当求解免费。

所选 service 真实费用须与 terminal-cost 行同口径且只记一次。费用不等、完成 clock/state/source 不匹配时，保留实付和工作，阻止未经证明的提交；不得自动忽略差额或再次把相同 fee 扣进 payoff。

实际 commit 要在原 owner 串行边界核完整 snapshot，而不是只核时钟或版本之一；任何真实并发状态变化须重验本证据是否仍适用。P 更新规则仍由原 pending/Ready 协议管理。

本合同首先证明 evaluation 完成点的条件选优。若比较“付本次 Plan fee 并等待”与“不计划”的原根 NDU，必须将计划阶段的随机费用、延迟和可见信息纳入前置递归；不能比较两个不同完成状态后就声称原根增益。

## 8. 后悔界与 refinement 停止

对同一个真实完成状态、同一行/tail 定义和全部合法行包围，任何合法 a 满足
\[
0\le \max_b Q_b-Q_a\le\max(0,\max_bU_b-L_a).
\]
若 a=argmax L，则右侧为 max U−max L。若统一中心误差≤epsilon，则中心贪心的局部 regret≤2epsilon。严格 winner 的真实行 regret 为零；数值 upper 尚正不等于真实损失为正。

多层策略损失再按第5节真实 occupancy/secant 传播。只有同一个完整 Bellman 目标、可执行 lower 和全部约束一致，局部零 regret 才能升级为该注册有限 class 的根最优。

refinement 只能收紧同一 law/source/域的数值界，或使用另外准入且保持同时性的模型证据。停止条件为严格 winner、显式根 regret 容忍值、model/domain 宽度无法再缩或原工作帽。提高浮点精度不能消除跨 deadline 的合法性问题。

若允许 epsilon-optimal 提交，必须另有显式 API/风险/成本前件，不能悄悄把严格接口降格。

## 9. 五菜单正例：共同费用、clock/P 和 law 域

以下是声明的合成数学合同，不是实际硬件/decoder 估计。五动作在整个域始终合法，完整 terminal gross 为
(-1,-11/8,-7/4,-9/4,-11/4)，完整额外终值费用 K∈[0,1/8]。K 可以与观察相关，故每行动的条件 mean 位于 [gross−1/8,gross]，无需假定独立。

每场景的服务原子均满足第1节信息时序，d∈[1,2] 且 a 属原域。β≤3/16；正 Taylor 几何界给 exp(β)≤1/(1−β)≤16/13<4/3。取松包围 E∈[1,4/3]，不需要数值近似 exp。

五个 lower 分别为
(-48/35,-16/9,-80/37,-304/115,-368/119)，
upper 为原 gross。第一行动 lower −48/35 严格高于最大竞争 upper −11/8，差为 1/280。因此整个声明域同一动作严格最优。这里同时允许完整费用和观察联合 law、P/固定服务时长的模型不确定性，不把一个未建模的随机 D 偷换为提前公开的场景。

若只将第二行 upper 放宽到 −48/35，严格接口必须 Ambiguous；端点相等不能静默接受。原 source 没有模型估计误差的统计保证，本例也不提供它。

## 10. 连续 deadline / eligibility 反例

取数学上的连续 clock，原 a=1/64，Refine duration=1/2，deadline T=1。Emit 立即终止，值 −2；准时 Refine 的 child gross 为 −1、费用为 0。当前时刻取 t_-=1/2−epsilon、t_+=1/2+epsilon，epsilon>0 任意小。

早状态的服务完成在 T 前，E=exp(1/32)<32/31。F 对 E 递减，因此
\[
Q_{\rm refine}=F_{\exp(1/32)}(-1)>-128/125,\qquad
Q_{\rm refine}-Q_{\rm emit}>122/125.
\]
晚状态完成越过 T。若协议禁止注定逾期动作，则合法菜单从 {Emit,Refine} 变为 {Emit}。状态距离 2epsilon 趋于 0，最优值仍出现大于 122/125 的跳变；跨两状态提前承诺 Refine 不合法。

在这个配对中 d 与 P 根本没有变化，算子参数项为 0；不连续来自 feasibility。完整 time/deadline 不能从 state key 删除，也不能拿固定 continuation 的 duration 导数来约束它。

另一种协议可以保持 Refine 可执行、但逾期 child=-4。此时 F_E(-4)=-4，排名从胜过 Emit 变为败于 Emit，jump 同样不受任意小的 state/time 距离控制。这是声明失败 law 的另一个反例，不与“非法动作”语义混为同一实验。

本连续时钟例用于说明任何一般 latency 正则性命题需要前件；它不是当前 u8 整数时钟 Rust 接口的实际输入或执行。固定有理检查只验证 epsilon=1/16、1/256、1/65536 的边界代数、32/31 的外向解析比较，以及固定点恒等式。一般结论来自证明，不来自有限枚举。

## 11. 实现者必须另给的证据

已证明的是：原 F 的微分/单调界、完整均值误差传递、全菜单 uniform strict winner、局部 regret、deadline 不连续及其 ledger 后果。

真实系统仍需提供：共同域覆盖；L 常数、边界跨越概率和真实跳幅；正确联合 conditional law；runtime fee/time 量测与其上界；risk continuation；原状态编码的充分性。若这些未给，本合同只能返回未决或域外，不能用数学公式制造 runtime 保证。

本件未实现新的随机时钟生产模型，未改费用位置，未放宽 Q48/profile、Rust gate、预算或原预测值域，也未声称真实 CPU/延迟被建模闭合。
