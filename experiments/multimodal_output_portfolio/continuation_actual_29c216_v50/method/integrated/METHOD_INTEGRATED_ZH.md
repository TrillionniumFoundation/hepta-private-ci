# 三角归因之后：条件伴随、真实输出律与可验证局部更新

> 完整合并审阅版：在原 METHOD（23,761 B / 6e486ebf04a30f7bd3d78e917bec1837706294d7fc79d916099d04b464623755）上直接合入作者链式勘误（2,252 B / fb5a4fbc0c4a257cb2cdbb8539e17e937ab77ad438f7bd97240f637350a1ee5f）。原两件均在 provenance 中原字保留；本稿不修改任何实验、源码、数值定义或既有接受门，也没有运行新数学。C5a/C5b 明确初始化切口与局部参数边，读者无需拼接附注。其余命题及 CE/C0 公式保留原文。

本文在根线程尚未提供 A/B/C 实际数值时冻结。它给出可检验命题和后继方案的条件分支，不预填哪个通道占主导，不改当前三臂、B、FULL94、sampler 或已冻结 attribution outer。没有执行数学、模型、reader、target、H 或任何新候选。

## 1. 先固定需要改善的函数

令 W 为共享投影参数，x 为部署时可见输入，有限生成图保存的控制量记为 s(W,x)，实际硬输出评分原子记为 q(W,x)。s 包含实际 law/log words、状态依赖的偏好系数、节点拓扑、费用和预算；不能只用 soft-policy 概率代替这一整组量。

给定唯一冻结的数值定义 V，真实端点参照是 F(W)=V(s(W),q(W))。在 W0 的硬表 q0 上，条件函数是 f0(W)=V(s(W),q0)。已保存条件伴随 g 可以作为 f0 的导数提案；没有另行证明时，不能把它当作 F 的梯度，也不能把它与另一套 normalized/raw 或不同 a 系数定义下的导数混用。

原 attribution 核 ce498 固定：v0=V(s0,q0)，vh=V(s1,q0)，v1=V(s1,q1)，d 是原保存条件梯度与**实际 F32 位移**之精确点积，Δ64 是原 TRIAL 两个 binary64 词的精确实数差。于是

\[
A=v_1-v_h,\quad B=v_h-v_0-d,\quad C=\Delta_{64}-(v_1-v_0),
\qquad \Delta_{64}=d+A+B+C. \tag{1}
\]

vh 只是保存表上的归因量，不声称任何生成器真的产生 (s1,q0)。A 衡量在同一 trial 控制表上更换终端内容；B 还混合局部函数、伴随精度及有限步非线性；C 混合所选实数参照与实际算术差。三者不能分别自动改名为“codec 错误”“曲率”“IEEE 舍入”。

### 可判定与不可判定的结论

对包络 I=[l,u] 定义 minabs(I)=max(0,l,−u)，maxabs(I)=max(|l|,|u|)。若 minabs(A)>maxabs(B)+maxabs(C)，则 A 的绝对量严格超过另两项之和；这是一种充分的主导证书，而不是所有情况下必要的定义。要判断 A 足以把正提案翻成负实际变化，还需 d+A.upper+B.upper+C.upper<0。只看到 A<0 不够。

另一个更直接的端点结论是：若 vh−v0 的下界严格为正，而 v1−v0 的上界严格为负，则在该固定参照下，终端表变化逆转了本来改善的控制表变化。这个结论不需要把 d 当准确导数。区间重叠则保留“未辨别”，不能用中心值替代严格符号。

重复 v0/vh/v1 会使分别计算的 A+B+C 区间变宽；恒等式成立不证明各输入区间正确。共同数据来源、数学核和每个角点的完整实际准入仍是先决条件。

## 2. 条件伴随什么时候确实是硬目标的局部导数

**命题 1（同 codec cell 的局部等价）。** 假设 W0 的一个邻域 U 内：生成拓扑、active mask、文本长度/终止分支、所有硬 codec 的输出 payload、目标定义和费用定义均固定；s 在 U 可微；V 对 s 可微。则 q(W)=q0，F=f0 在 U 上相等，因此两者梯度相同。

证明直接代入。这里的前提是完整邻域的结构性不变，而不是 q(W0)=q(W1) 的两端点事实。端点硬评分相同甚至不能证明 payload 相同；评分本身也可能把不同输出映到相同分数。连续论证还必须明确 s 的实数扩展；实际 F32/RN/IEEE 程序不能直接假定为这个可微函数，若与扩展不同须另给端点差界。

一个无需新增目标读取的**充分证书**可以来自 precodec margin：

- 对有限数值量化器，保存当前码字所属的精确舍入 cell；用区间或已证明传播界证明整个 W 线段的 precodec 值严格落在 cell 内。若处在 tie 边界或界触边，证书失败；不能自行 clip 或假定 ties 无关。
- 对 greedy text，沿每个实际 prefix，若 winner 与所有其他 logit 的差至少 m>0，且整个步段上各 logit 变化绝对值不超过 e、满足 2e<m，则该位置 winner 保持。逐位置归纳还要覆盖 EOS/最大长度、所有条件分支与缓存状态，才可证明完整文本不变。
- 对离散 active mask、Stop 或事件分支，同样必须固定分支或给独立分层论证。跨 mask 边界的跳费不属于一个平滑 Jacobian。

当前两个实际端点本身不提供这些 uniform margin/传播证书。本文没有从它们推出任何正半径；也没有把 F32 casting 或量化当作可微。

## 3. 有保证的局部步长，与不需要先验导数证明的端点试探

两条路线都合法，但保证不同。

**命题 2（有误差余量的充分局部步长）。** 在包含 W0 与 W1=W0+δ 的凸域内，假设 q 恒定、f0 的梯度 L-Lipschitz，并且同点真实梯度与保存提案 g 满足对偶范数界 ||∇f0(W0)−g||*≤ε。则

\[
F(W_1)-F(W_0)\ge g^T\delta-\varepsilon\|\delta\|-
\tfrac12L\|\delta\|^2. \tag{2}
\]

证明：沿线段积分梯度，先界线性项的梯度误差，再以 L 积分差余项。δ 必须是实际落到 F32 后的词差，不是请求的理想 αd。若另有两个端点的实现/参照误差上界 e0,e1，则实际词目标差的下界再减 e0+e1。

对于可选质量下限 Hm≥hm，同样的证书需要每个 Hm 的完整同域条件，而不是借用 J 的 L、ε。一个充分条件是

\[
H_m(W_0)-h_m+g_m^T\delta-\varepsilon_m\|\delta\|
-\tfrac12L_m\|\delta\|^2\ge0. \tag{3}
\]

若当前没有 q 恒定、同函数误差或 uniform L 的证书，(2)(3) 就不能当已获得保证。旧固定-terminal policy-only 的 H50/J90 一类界不能移作 shared-W 或 generator 的 L。缩小步长不自动补齐这些前提，F32 下甚至可能使 δ=0。

**命题 3（任意提案的实际端点接受）。** 无论提案如何得到，只要两个**同目标、同来源定义、完整新图**端点有可靠包络 [J0−,J0+]、[J1−,J1+]，J1−>J0+ 就证明这两个端点在该定义下严格改善。若另有事前规定的 H 初始下限，则逐列要求 H1,m−≥Hinitial,m+。该命题不要求先证明 g 正确、曲率有界或策略类全局可解。

证明只用区间包含和序关系。它不证明任何未试点、收敛率、全局最优或泛化；成本、source/owner、全部输出、目标释放和完整资源原件必须一起绑定。真实 F64 词比较和选定 word-real 包络应分别标注，不以一种定义事后替换旧臂的验收。

### 最小有限信赖域后继（待 root 选择并另立协议）

若实际 A/B/C 仍不足以建立 (2)，可使用已有同点 gJ 作为纯 proposal。固定一个基准 W0、一个归一方向 p、至多三个预先写明的半径，例如 1/16、1/32、1/64；每个候选从同一 W0 生成，先 F32 落点，再以原词精确 gJ·δ>0 排除无信号点。半径值、顺序、停止规则及最多完整 N2 次数必须在新端点出现前冻结。

随后按固定顺序进行完整 projection→真实输出重生→72 payload seal/readback→旧已曝光目标消费者→同 J/4H 根值。使用命题 3 的既定目标门，首个合格点可接受，未通过点全部保留；也可以事前规定全部三个都评估，但不能在运行后改变这两种规则。未获任何合格点时 HOLD，而非继续缩步直到偶然通过。

这不是当前已授权科学调用清单，也不是对三个旧实验的修改。它只是一个有上限、能区分“单步不合适”与“方向缺失信息”的后继设计。即使每次都失败，也只否定这个方向/有限半径集合；没有普遍不可能结论。

## 4. 真正训练输出 law：不用穿过硬 codec 的概率导数

对一个事前固定、目标无关的有限输出族 a∈S，令 ua 是该族各实际硬输出的评分。若族的强制输出构造使 ua 对待训练 bias b **结构性恒定**，而 b 只改变部署可用的 law，则可以对真实受限族目标求完整 law 导数，而不假装 argmax 或字节量化可微。

取 ℓa 为未归一 log weight，πa=exp(ℓa)/Σexp(ℓ)，η>0，

\[
T=-\eta^{-1}\log\sum_a\pi_a e^{-\eta u_a},\qquad
\rho_a=\frac{\pi_a e^{-\eta u_a}}{\sum_c\pi_c e^{-\eta u_c}}. \tag{4}
\]

完整微分是

\[
dT=\sum_a\rho_a\,du_a+
\eta^{-1}\sum_a(\pi_a-\rho_a)d\ell_a+
\eta^{-1}(\mathbb E_\rho[u]-T)d\eta. \tag{5}
\]

因此固定 η、ua、ℓa=basea+ba 时，∂T/∂ba=(πa−ρa)/η。这是风险倾斜后的概率导数。若实际状态或外部偏好 η 随参数变化，必须加回 dη 与状态路径；不能把“外部偏好不训练”等同于“状态依赖偏好没有导数”。

原 raw-log CE 另有 mass 项：Traw=T−η−1 logΣexpℓ。其微分比 (5) 多 −η−1Σπa dℓa+η−2 logΣexpℓ·dη。因此旧 runtime raw J 和 normalized sampler law 的数值不能不加说明地合并。mass 既不是概率，也不会因采样动作自动产生；若要解释为路径效用的一部分，必须按同一公式显式登记。

递归图上令 λl=∂J/∂Tl。共享 b 的贡献是

\[
\nabla_bJ=\sum_l\lambda_l\,\eta_l^{-1}
(\pi_l-\rho_l)+\text{已声明的其他 b 路径}. \tag{6}
\]

λ 来自完整递归反向，包含 C0、action/context CE、费用位置与状态偏好路径，不能换成普通线性回报的 REINFORCE 系数。仅当特定同温度、纯 normalized-CE 嵌套和费用条件允许时，才可另外证明展平成单层表达式。

当前父 profile 具有专门的 continuation/whole-box 正性门；不能把更一般 C0 扩展域的负 child bar 反例移植成该 profile 已存在的问题。在这些门生效、递归 payoff 偏导非负的范围，λl≥0；这仍不能排除共享参数上的抵消。

### 4.1 当前两原子 C0 的完整局部链

下面对应 `modal_native_adapter.forward/pullback` 和 strict `math_cells.c0` 的**局部实数解释**。令原 raw weights 为 w−,w+>0，S=w−+w+，πi=wi/S；原 increment 为 x−<x+，d=x+−x−。两个净 child 值为 ui=ti−P，其中 P 是共同 terminal fee。定义

\[
\mu=\pi_-u_-+\pi_+u_+,\quad z=(u_+-u_-)/d,\quad
a y+\kappa y^3=\mu-A R(z),\quad R(z)=\tanh^2z,
\quad D=a+3\kappa y^2>0. \tag{C1}
\]

这里 z=Cov(x,u)/Var(x) 的两原子恒等式不要求实际 covariance 等于1。当前 native 明确计算实际 covariance，不得为了简化导数强行设为1。a=1+ρ 是 host 所用局部实数公式；strict 数字端点可选固定 `rn64_one_plus_rho` 或 exact 规则，二者分开。把某次得到的 RN a 词当固定实数，不授权对整个 RN 运算写 da=dρ。

记 gz=−A R′(z)=−2A tanh(z)sech²(z)，则

\[
dy=D^{-1}\{d\mu+g_z dz-y\,da-y^3d\kappa-R(z)dA\},
\quad dz=(du_+-du_-)/d-z(dx_+-dx_-)/d. \tag{C2}
\]

对来自父节点的 seed λ，原 raw-weight、increment、child 与系数 cotangent 为

\[
\bar u_-=\lambda(\pi_- -g_z/d)/D,\quad
\bar u_+=\lambda(\pi_+ +g_z/d)/D,\quad
\bar w_i=\lambda(u_i-\mu)/(DS), \tag{C3}
\]
\[
\bar x_-=\lambda g_z z/(Dd),\quad
\bar x_+=-\lambda g_z z/(Dd),\quad
(\bar a,\bar\kappa,\bar A)=-\lambda(y,y^3,R)/D. \tag{C4}
\]

这些式子是给定真实同点 primal 的局部代数，不是对原有限次 cubic 二分程序作 AD。实际 native 通过两个 seeds `mean_bar=λ/D`、`z_bar=λ gz/D` 取得 raw-weight/increment/utility bars，host 再合并，恰好保留 (C2) 的分工。

wire 内 p 是独立输入，q 的机器词是 `(1.0-p)`；原反向用 `weight_plus−weight_minus`，再加两个 increment bars 乘原 `increment_probability_derivatives`。因此必须同时保留 law mass 和 increment 随 p 的两条路径，不能仅用 `(u+−u−)/D`。在理想 q=1−p、x−=−√(p/q)、x+=√(q/p) 下，d=1/√(pq)，(C2) 恢复 `ndu_weighted_driver.implicit_bernoulli` 的概率导数；对保存 F64 词则仍按 raw S、实际 span 与原 native tape 解释，不能把理想恒等式冒充全 IEEE 逐字等价。

费用位点可精确读出：`action_m = y−current_m−dynamic_root`，所以其两个外费 bar 都为 −λ；共同 terminal fee 的 bar 为 −(bar u−+bar u+)=−λ/D。共同费在 z 中相消，却仍以1/D经过 cubic，不能把它移到 inverse 外并保留同一有限步函数。Stop 是 `t_stop−static_total[15]`；row J 的 critic fee 在 action CE 后再扣一次。四 H 是 event/action/context 的 normalized gross CE，不含这些现金费或 C0。

偏好 map 的训练参数固定不意味着它的状态输入固定。当前 ρ/κ/A 由前8个归一物理坐标经过固定 affine+sigmoid map 给出；(C4) 要通过该 map 返回 state，再与 generator/readout/actor 的 state bars 相加一次。`gc_reverse` 明确记录 `psi_already_in_native_full_state` 和 `no_second_psi_addition`，不能重复加入，也不能省略。

### 4.2 共享 actor、生成器、encoder 与预算路径

当前图的 root J 是 raw context CE；每 row 的 action J 也是 raw CE。反向先传 context 的 payoff posterior，再传 action 的 payoff/log-law 两路；J 的四个 paid action 各穿 (C1)，H 的事件节点穿 normalized CE。各叶的 terminal seed 由该列整条递归链产生，不能用普通 rollout 频率代替。

共享参数 θ 的链式表达必须分成以下两个层次，不能把两层全微分混加。

**第一层：NDU 标量子图的独立输入切口。** 每条跨切口输入只列一次，将 t、ℓ、w、x、ν、c 当作该标量子图的独立输入，则

\[
dJ=\sum_l\bar t_l\,dt_l+\sum_n\bar\ell_n\,d\ell_n+
\sum_n(\bar w_n\,dw_n+\bar x_n\,dx_n+
\bar\nu_n\,d\nu_n+\bar c_n\,dc_n).
\tag{C5a}
\]

若这里的微分已包含参数通过初态传到这些切口的变化，就不能再加一个完整初态 bar 项。每个 bar 必须来自同一次实际图、同一 owner、同一列和完整终端定义。

**第二层：实际生成 DAG 的局部参数偏导。** 把 z_init 作为该 DAG 的根输入；其余每条运算为 z_v=f_v(z_parents,θ)。以上述切口 bars 作 seeds，沿每条真实边反传 λ_v，得到

\[
\nabla_\theta J=(\partial_\theta z_{\rm init})^T\lambda_{\rm init}
+\sum_{v\ne {\rm init}}
\left(\left.\partial_\theta f_v\right|_{z_{\rm parents}\;\rm fixed}\right)^T\lambda_v.
\tag{C5b}
\]

这里每个局部参数偏导都固定该运算的父输入。父状态、carry、readout 路径仅通过逐边 adjoint 返回一次；物理 transition、费用函数和输出 law 的显式参数路径在各自 f_v 中保留。共享 θ 在 encoder、actor、generator 或多条边出现时，求和的是不同局部参数边的贡献。若进一步把 z_init 的 encoder 内部展开为 DAG 节点，就只累加这些局部节点，不能又对整个 z_init 加一次已含相同节点的全参数导数。

若 critic 输出 m 同时进入 logits αm 和某个 value，必须加上这两条不同直接边；当前 critic 路由与真正 terminal/action payoff 并非无条件同一 m，不能套用一个不满足共享输入前提的公式。

对 current held-hard provider，`terminal.derivatives` 为 None，故它把 (C5a) 的硬内容 dtl 路径设为0；其他 policy/event/ψ/state 路仍存在。这解释了非零 gW 如何出现，也指出它缺了什么，不能据此说共享 W 完全无法改变真实生成。

生成反向必须分别携带 raw/output 两类 cotangent；numeric output 的 tanh 只在实际 raw→output 边上转换一次。物理 successor 的 state bar 与 candidate feature→readout 的 state bar 汇总后，再到 initial/input。`common_pullback` 的 embedding 是 `input.embedding + initial.embedding`；现有同点 F/R 投影桥再把两行同列的 shared W bars 相加，context 权重已在上游，不能额外除2。固定 tower 的局部投影训练不是全 foundation encoder 训练。

若未来真实连续预算状态 b′=b−k(s,a,θ)，其子预算 bar 同时给父 b 和 −dk 路径；若预算是整数 tick、active mask/Stop 可行性在边界变化，则只能先固定离散分支或枚举，不能把现有 `budget_ambient`/`clock_ambient` 诊断冒充实际预算控制梯度。当前 native duration storage bar 为0，只声明 h=1 reference clock，不是物理耗时或硬件费用的导数。

### 4.3 何时 rollout 可估计，何时完整有限支持可精确求和

对于支持固定、可交换微分与积分的条件 law pθ(a|s)，score 恒等式为

\[
d\mathbb E_{p_\theta}[h_\theta]
=\mathbb E_{p_\theta}[dh_\theta+h_\theta\,d\log p_\theta]. \tag{C6}
\]

在 (4) 中取 h=e−ηu 可得到 (5)。如果 h 还包含随 W 改变的硬字节，写出 (C6) 并不会补出不可用的 dh：必须证明结构性固定回报族、合适的可微/可交换条件，或另立正确的输出概率模型。从 π rollout 估计时，每项还带 `exp(-ηu)/M` 的风险比，其中 M=Eπ exp(-ηu)。若 M 与必要父 adjoint 已由完整枚举精确确定，独立 rollout 的相应均值可对这个固定被积函数无偏；若用同批有限样本替代 M、再除以它、再穿 log/cubic 或学习出的父 seed，则一般不是无偏。逐个 moment 的无偏估计也不推出非线性递归值或梯度无偏。

真实 rollout 可提供被实际访问的输出、观察、物理 transition 和费用，从而估计条件 law/moment 或训练 critic；它不会自动给出未知未访问分支的 C0 或 exact risk posterior。若下一步估计了条件 law，就必须单列条件信息、估计误差及 value 传播界，不能把模型拟合 law 当观测事实。

完整有限支持可去掉这一抽样比值误差：对于当前 N2 的两事件分支、五 action、每叶固定94输出，在保存全部硬评分与概率参数后，可逐节点精确求和其**声明实数语义**并完整反向；exp/log/native 的实际数值误差仍需自己的包含或限定，不能称整个 generator IEEE 图求导。离线枚举和真实一条在线路径的工作量也分别计。

固定支持条件不能省：若概率为零的类别在扰动后重新出现，或支持随 argmax/length/mask 改变，则 (C6) 的既有支持 score 可能漏掉边界项。当前 native 强制 interior p，因此没有合法的除零概率梯度；full94 positive law 仍只覆盖其预定单 slot/强制序列族，不覆盖所有自由文本序列。若一个节点已通过完整概率反向计入 score，不得又对同一 law 加一遍 REINFORCE。

### 4.4 当前源码对应关系

| 实际源码入口 | 对应项 | 尚不能自动获得的保证 |
|---|---|---|
| `gc_cells.evaluate/pullback` | (5) 的 payoff/log-law/eta diagnostic；raw 与 normalized 两路 | 全 IEEE 导数、自动训练 η |
| `modal_native_adapter.forward/pullback` | (C1)–(C4)，raw-weight+increment p 链、固定 ψ state 链 | 独立改变任意 wire 字、物理 clock 梯度 |
| `gc_objective.evaluate` | Stop / terminal / current / dynamic / critic 原费用位置；五列同图 | 免费在线全枚举、部署 sampler 已闭合 |
| `gc_reverse._row_scalar/common_pullback/consume` | (C5a)(C5b)，同图五列、shared 参数求和、raw/output/state/embedding 边界 | held-hard 的 dt 路、全 tower 反传 |
| strict `math_cells.c0/ce_pair` 与 `evaluate._row` | word-real 端点和原费用/拓扑的区间解释 | 该核本身证明 g 是同函数完整梯度 |
| `modal_finite_objective.aggregate` | 原 frozen-table policy seeds | generator/event law 的完整导数；源码本身也明确不包含 |

这些源本片只读，完整 pins 记录在 SOURCE_SCOPE；没有调用其中任何函数，也没有将此推导当新的实际梯度资格。

## 5. FULL94 避免支持截断，但不保证共同参数有信号

**命题 4（单叶零信号的充要条件）。** 在固定有限支持、η>0、所有 πa>0 且 ua 恒定的条件下，完整 logits 梯度 (π−ρ)/η 为零，当且仅当所有 ua 相等。

证明：梯度零意味着 ρa=πa，由 πa>0 可除得 e−ηua 为同一常数，故 ua 相等；反向显然。若只有某个参数子空间可动，零投影梯度不再推出所有 ua 相等。

所以 top2 两个评分相等只说明该两点族无 law 信号，不说明 FULL94 无信号；FULL94 所有94个评分都相等则该叶的完整 law 梯度确实为零，任何更改步长都不能恢复这一叶的概率信号。即使硬 payload 不同，评分可能仍相等。

**命题 5（正祖先权重下也可完全抵消）。** 取两个叶、相同温度 η、共同 categorical law π，根为等权 normalized CE。将94类别事前分为两个47类集合 A、B；叶1评分在 A 为1、B为0，叶2评分相反。设 p=Σa∈Aπa、t=e−η，则两个叶的指数值为

\[
M_1=pt+(1-p),\qquad M_2=p+(1-p)t,
\quad \tfrac12(M_1+M_2)=\tfrac12(1+t). \tag{7}
\]

根值与 p 无关。两个叶各自都有非零 law 梯度，祖先 payoff 偏导严格为正，但对共享 bias 的根梯度完全抵消。这个精确反例没有负 C0 bar，也没有浮点噪声。它是纯解析合成反例，不是对现有两条真实开发输入评分表的描述；本片没有运行该例。

要解除此种共享约束，只能改变**已允许的信息/参数类**：例如事前固定可见输入特征 φ(x) 上的条件 logits ba(x)=ba+Vaφ(x)。若部署输入不能区分两叶，不能偷用目标、row index 或未来回报决定分支。即使可区分，某一次新参数类提升也只证明有限族中的改进，不证明 encoder 状态充分或无限状态控制最优。

FULL94 的支持应由固定 ASCII 集合与可见输入构造给出，不能看到目标后挑字符；完整94硬表的枚举和保全费用照实际调用计。用覆盖抽样替代全枚举时，有限样本自归一指数比值一般有偏，不能继续沿用完整枚举梯度或 exact CE 的无条件保证。

## 6. 从理想 law 到有限机器采样的桥

即使理想 softmax law 正确，实际 categorical sampler 仍消费有限随机整数。两层必须分别声明：参数/常量 F64 词按何种实数语义解释；如何对 exp/归一化作严格界；如何分配整数格；调用方随机整数究竟均匀独立、受控重放，还是未知来源。

**命题 6（固定硬表上的 law 误差界）。** 对 payoff 区间长度 D、η>0，若实际归一机器律 πhat 与理想律 π 的总变差至多 τ，则

\[
|T(\widehat\pi,u)-T(\pi,u)|
\le \eta^{-1}\log\{1+(e^{\eta D}-1)\tau\}. \tag{8}
\]

证明：平移使 payoff 位于 [0,D]。指数函数值在 [e−ηD,1]；两个期望差至多 τ(1−e−ηD)，每个期望至少 e−ηD。较大/较小期望之比至多 1+τ(eηD−1)，取 log/η 即得。D=0 时误差严格为0。

固定有限递归图可将每叶 (8) 作为误差输入，通过已有共同域的 CE/C0 Lipschitz 界传播；C0 系数必须取共同域上界，不能用单点 Jacobian 或默认常数1。raw-log mass 差还需另界。本文没有执行这些界或填入“小误差”。

调用方固定 random words 只能证明确定路径功能，不证明整数来源均匀、独立或具有熵。真实部署轨迹还需要 action、event、Stop、预算扣减、时间/exit/noise law 与训练图一致；仅 sample soft-policy 或叶字节 law 不闭合整套推理。冻结规范 tariff 与离线完整枚举的实际 CPU/墙时/I/O 必须分账，不能把未走路径的离线计算虚构成节省。

## 7. A/B/C 到下一版实现的条件决策

| 实际严格结果允许的结论 | 下一最小实现选择 | 仍不得推断 |
|---|---|---|
| A 清晰解释内容通道，且受限固定族内有非零 law 信号 | 原 FULL94 反向/采样桥，或另行冻结的 input-only 条件 law 参数；完整端点验收 | 全生成器梯度、支持自动有信号、全局最优 |
| B 清晰且可建立整个步段 codec cell 证书 | 使用 (2)(3) 的有限步余量，验证真实 δ | 用两端点相等证明邻域不变、把全部 B 叫曲率 |
| B 仍大但证书缺失，g 只适合作 proposal | 最多固定 K 次的完整实际端点信赖域，按命题3接受 | 一直缩步必成功、统一导数证明已完成 |
| C 限制符号或主导余量 | 固定语义下收紧 endpoint 包络，单列 raw/normalized 与 coefficient a 定义 | 换定义重判旧结果、把全部 C 叫 IEEE 错误 |
| 各项区间重叠，或共享梯度精确为零 | 保留未定位/HOLD；只增加能区分具体通道的下一固定检查 | 归咎优化器、codec 或 NDU 框架的普遍错误 |

原始目标是最大化用户选定的全局 NDU。四 H 下限仅在另有规范要求时加入；J↑、某 H↓可是真实风险/质量取舍，并不单独反证 NDU。外部偏好校准、约束可行性、优化器正确性应分别审查。trainable critic 不能与 actor 一起无约束抬高外部评分；共享 W/94bias 的两个开发样本改善也不意味着 critic 充分、动态 Bellman 最优或 Merton 连续算力配置已解决。

本文只冻结推导及条件解释。新的科学 profile、半径/信息特征/采样预算和 owner 归属需要根在对应新端点出现前定稿；旧三臂 HOLD/HOLD/ACCEPT、B/FULL94 既定结果和失败全部保留。
