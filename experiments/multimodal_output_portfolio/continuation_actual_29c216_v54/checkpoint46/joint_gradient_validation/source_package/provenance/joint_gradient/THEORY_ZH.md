# 固定请求下 encoder、共享 W 与 actor 的联合 NDU 反向

本稿是有限、非预见生成图的实数语义推导与未执行参考源合同。它不修改任何已冻结 producer，也不把当前 DS 的只前向资格改成训练资格。所有新 actual 为 null。

既有 `provenance/10_previous_training_adjoint_THEORY.original.md` 已证明概率约束 G+ 的值/law 微分及同层固定点伴随；既有 `provenance/09_previous_joint_gradient_THEORY.original.md` 已给四原子 shared-W、reset-origin、初始风险及 hard-quality 条件梯度边界。本稿不将这些公式重新宣称为首次发现。新增工作是：对当前十六原子和真实份额接口给完整链；区分固定请求测度的两种外层目标；将 encoder、law 和 actor 的共享路径汇入同一个有限图；提供两条不同代数路径的可调用参考原型与有误差界的有限差分合同。

## 1. 固定目标、信息与求导对象

请求 x_r 及外部测度 μ_r 固定，不把两个不同请求当成一个输入的隐变量。当前 DS 的两个请求权重是 (1/2,1/2)，但其 `ds_value.aggregate` 实际目标为

\[
 U_{\rm DS}(\theta)=G_{h_0,\beta_0}(\mu,(V_r^\pi(\theta))_r),
 \qquad h_0=1/2,\quad\beta_0=1/4.                 \tag{1}
\]

这是显式的静态请求风险，不是外层均值。若另定义
\(J_{\rm mean}=\sum_r\mu_rV_r\)，两目标的根种子不同，不能在同一次比较中互换。固定 μ 只消除任务重权的直接导数，不消除 (1) 的风险。

节点信息含当前四模态 latent、400 维物理状态及 cache、全部 raw/output、剩余 cash、flow/fuel 秩、entry 已付标志、时钟、可见历史和已提交前缀。动作只能依赖当前可见信息；完整枚举未来原子并不授权 actor 看未来原子。共享噪声必须由联合条件律描述，不能将相同 seed 名字作为独立性或相关性证明。

以下先固定有限 DAG、节点/边身份、非预见符号策略 π、可行动作 mask、费用定义和效用参数。参数 θ 可分为 encoder 参数、共享 projection W、actor 参数；同一坐标可以跨节点、请求和路径共享。各实数原语在所述邻域 C1；量化、hard codec、离散分支另列。有限图冻结指拓扑冻结，不表示节点状态、概率或 actor 的连续数值被冻结。

## 2. 一个实际平方根风险行的全微分

令 h>0、β≥0、p_i≥0、Σp_i=1，

\[
 m=\sum_i p_i v_i,\quad d_i=v_i-m,\quad
 s^2=\sum_i p_i d_i^2,\quad S=\sqrt{1+s^2/h},\quad
 G=m-h\beta(S-1).                                \tag{2}
\]

对单纯形切向 Σdot p_i=0，直接微分得到

\[
 \dot m=\sum_i(p_i\dot v_i+v_i\dot p_i),\qquad
 \dot s^2=2\sum_i p_i d_i\dot v_i+\sum_i d_i^2\dot p_i.
\]

因 h、β 固定，

\[
 \boxed{\dot G=\sum_i q_i\dot v_i+\sum_i g_i\dot p_i},\quad
 q_i=p_i(1-\beta d_i/S),\quad
 g_i=v_i-\frac{\beta d_i^2}{2S}.                   \tag{3}
\]

**证明。** 代入 \(\dot G=\dot m-\beta\dot s^2/(2S)\)，按 dot v 与 dot p 分组即可。方差导数中含 dot m 的项为 −2 dot m Σp_i d_i=0。只有在 Σdot p=0 后，dot p 的二次项才能写成 d_i²；不能对未归一化的“概率”直接使用 (3)。证毕。

g 是切向梯度的一个代表，g+c1 给同一切向线性泛函。若以正 raw weights w_i 参数化 p_i=w_i/Z，

\[
 \frac{\partial G}{\partial w_i}=\frac{g_i-\bar g}{Z},
 \quad \bar g=\sum_jp_jg_j.                       \tag{4}
\]

若 p=softmax(z/T)、T>0 固定，

\[
 \boxed{\frac{\partial G}{\partial z_i}
 =\frac{p_i}{T}(g_i-\bar g)
 =\frac{p_i}{T}\left[d_i-\frac{\beta}{2S}(d_i^2-s^2)\right].} \tag{5}
\]

这不是普通 reward 的 REINFORCE 系数，也不是 q_i。令 T 或效用参数可训练会产生额外项并改变训练合同，本稿原型不允许这种静默改变。仅作代数核对，固定 p,v 时
\(\partial_\beta G=-h(S-1)\)、\(\partial_hG=-\beta(S-1)^2/(2S)\)；当前实际 h、β、计费率均固定。

### 2.1 现金平移与概率边界

v→v+c1 时 G→G+c，q 不变，g→g+c1；Σq_i=1，softmax/归一化权重余切不变。因此同一个子值常数平移的总导数必须恰为 1。固定障碍后的整张 Bellman 程序不因此现金平移。

式 (2) 的未截断 G 在闭单纯形上沿可行方向有同一微分：p_i=0 时 q_i=0，但 g_i dot p_i 不能删。零坐标只允许开启方向 dot p_i≥0；从零向负概率的方向非法。softmax 的实数支持严格为正；机器 underflow 到零不是该正支持定理的自动实例。

在同一现金盒 K=[L,U]、D=U−L 且 βD<1 内，
\(q_i\ge(1-\beta D)p_i\ge0\)，故 G 保序、现金可加、对子值 sup 范数 1-Lipschitz，并等于此前概率约束 G+。当前 flow K=[−1/16,1]、β=1/2，q_i/p_i≥15/32；initial β0=1/4 给≥47/64。盒外 (3) 仍是未截断 G 的微分，但 q 可以为负，不能继续冒用全域 G+ 或保序结论。若启用一般 G+，必须使用其截断/KKT 的 g、q；本原型拒绝这一未注册分支。

### 2.2 q 不能代替 law 梯度：带符号的精确反例

取 p=(1/2,1/2)、v=(0,1)、h=1/4、β=1/2。则 S=√2，

\[
 g=(-1/(16\sqrt2),\,1-1/(16\sqrt2)),\quad
 q=(1/2+1/(8\sqrt2),\,1/2-1/(8\sqrt2)).
\]

沿 dot p=(−ε,ε)，正确 dot G=ε；错误 q·dot p=−ε/(4√2)，符号相反。若只增加第二 logit，正确导数为 1/4，错误值为 −1/(16√2)。本例在实际正支持值盒内，没有支持切换可供解释。β=0 时错误 q·dot p 甚至为 0，而真值仍为 ε。

## 3. 十六原子、相关项和四模态顺序

当前 `jw_four_law` 的 law 顺序为 (T,A,I,V)，项目/头顺序为 (T,I,A,V)，置换为 (0,2,1,3)。四个 kernel 调用来自两种原模板，不是四个新训练模型。令 b∈{0,1}⁴、u_j∈(0,1)、z_j=b_j−u_j，

\[
 B_b=\prod_j u_j^{b_j}(1-u_j)^{1-b_j},\quad
 C_b=1+\sum_{a<b}c_{ab}z_a z_b,\quad P_b=B_bC_b.     \tag{6}
\]

冻结系数为 c_TA=−1/2，其余五项 −1/16。全部导数为

\[
 \partial_{u_j}P_b
 =P_b\frac{z_j}{u_j(1-u_j)}
  -B_b\sum_{k\ne j}c_{jk}z_k,\qquad
 \partial_{c_{ab}}P_b=B_bz_az_b.                    \tag{7}
\]

每一列对 b 求和为零。证明可由 (6) 求导；Σ_bB_b=1，独立 Bernoulli 下 E z_j=0，故 Σ_bP_b=1，亦可直接核切向恒等。冻结 c 仍须保留第二项：z 随 u 变动。若以后训练 c，新增 dc 项且必须在完整概率可行域内，不能继续套用固定系数的原界。

给定风险行余切 a，原 kernel 概率种子是
\(\bar u_j=a\gamma\sum_b g_b\partial_{u_j}P_b\)。先按 law 顺序生成，再按固定置换接回四个真实 kernel owner；不能将模态标签排序代替该置换。q_b 传给原子子值，g_b 传给条件联合律，这两组线路不可互换。

式 (5) 只适用于实际由 softmax logits 参数化的那一层。当前十六个 P_b 由四个 u 和相关多项式生成，不能把它们假装成十六个自由 logits；应先用 (7)，再走各真实 kernel 的概率 VJP。actor 的份额 softmax 则是另一条物理路径，不能混作事件概率。

## 4. 真正 exposure actor 的物理路径

当前 `ds_mix.mixed` 计算四个乘积和三次左折加法，包括零份额。实数语义为

\[
 d_{\rm held}=\sum_{m=1}^4\alpha_m d_m,
 \quad \dot d_{\rm held}=\sum_m\alpha_m\dot d_m+\sum_m d_m\dot\alpha_m.
                                                                  \tag{8}
\]

因此给 held 余切 ξ，drive 种子为 α_m ξ，份额种子为 ξ·d_m。若 α=softmax(a/T_a)，其 logit 种子为
\(\alpha_m\,\xi\cdot(d_m-d_{\rm held})/T_a\)。所有模态同一次物理轨迹的累计余切必须保留；这不是先随机抽一个 kernel。

当前 `ds_transition.signals` 在份额选择以前，从 current state/cache 求四个 law。因此固定当前状态下，它的本行 P 不直接依赖本行 α；α 通过 (8)、16 个真实 q.step、重 compose、ActiveStep 和后续 state 改变之后节点的 P。若新增实现让 law 直接读 α，必须另记录该直接项，不能按旧接口推测有或没有。

完整局部复合链可写
\(z_{ni}=T_i(z_n,E_\theta(x),\alpha_n,\theta)\)、
\(\alpha_n=A_\theta(o_n)\)、\(p_n=P(z_n,E_\theta(x),\theta)\)。
child 总导数是

\[
 \dot V_{ni}=\partial_\theta V_{ni}|_z\dot\theta+D_zV_{ni}\dot z_{ni}. \tag{9}
\]

有两种互斥实现模式：A）给反向器已经组合好的全部局部数据对 θ 的 Jacobian，此时不能再补一遍 state 链；B）给原语局部 Jacobian/VJP，沿真实 tape 累加 state/encoder/actor 余切。本包参考源采用 A 检验标量 NDU 反向；实际 400state 接线应采用 B。A 的通过不证明 B 的原语 Jacobian 正确。

当前 DS 只注册 U/TA/IV 三份固定份额，`JOINT_REVERSE_ALLOWED=False`、`WEIGHT_PROPOSALS_ALLOWED=False`。原继承 `jw_adjoint._physics` 还硬编码 quarter，它不能直接当新 DS actor 反向使用。新的连续 α 域属于独立 profile；有限三动作 argmax actor 则应用离散策略改进/监督，不能对 share_id 的整数标签求普通导数。

有限 logits 的 softmax 只产生严格正份额，不能逐字重现 TA/IV 的零坐标。若用直接 simplex 投影允许边界 α，(8) 沿合法切向仍成立，但投影/active-set 的导数要按相应单侧或固定面处理；不能把边界 α 当有限 softmax 的实际输出。

## 5. 固定 policy 的全图反向与费用

用 F_n 表示扣本节点费用后的值，原注册关系是

\[
 F_n=\begin{cases}
 H_n-e_n-c_n,&Stop,\\
 \gamma_n(G_n(p_n,(F_{ni})_i)-f_n)-a_n-c_n,&Flow,\\
 F_{R(n)}-r_n-c_n,&Reset.
 \end{cases}                                                       \tag{10}
\]

当前 γ=4/5；entry a_n、controller c_n 在折扣外，flow 费 f_n 在折扣内，reset 费 r_n 不折扣；根 common prefix 只扣一次。实际费用必须提升绑定 F64 词，不能用名义小数替换。以下所有这些参数固定时，其导数为零；式 (10) 保留位置是为了避免未来错误双扣或错折扣。

令输出 adjoint 为 λ_n。逆拓扑按每条实际边**相加**：

| 节点 | 子值种子 | 本地可训练数据种子 |
|---|---|---|
| Stop | 无 | λ_n 对 H；−λ_n 对各外费用 |
| Flow | λ_n γ_n q_ni | λ_n γ_n g_ni 对 p；−λ_n γ_n 对 f；−λ_n 对 a,c |
| Reset | λ_n 对真实 reset child | −λ_n 对 r,c |

若 γ 也可训练，另有 λ_n(G_n−f_n) dot γ_n；本轮禁止改变 γ。有限 DAG 无同层循环，故无需求固定点或无限级数。一个节点可由多个父到达，各余切要先累加再消耗该节点的唯一反向；仅访问一条路径或覆盖共享 seed 都错误。

**定理 1（有限共享图全导数）。** 在第 1 节条件下，以 (3)、(9)、(10) 和上述逆序累计，得到根标量对全部共享 θ 的完整导数。证明按拓扑对子值作链式法则；逆序将每条边的父种子转给其真实输入，同一 θ 的所有项相加。有限和可交换次序，不需要独立噪声假设。图中共享噪声已进入完整联合 p；若错误乘成独立边缘，该证明只适用于那个错误的模型。

reset 的 physical 目的地是本 endpoint、同 row、当前 W 的 origin；raw/output 仍从 reset 前 carry。故其状态余切一部分回 origin encoder，另一部分回当前 carry；不能 detach origin，也不能重置 raw/output。未训练的 body/drive 参数余切仅可报告诊断，不可悄悄加入可训练 owner。

## 6. 初始层与共享参数总和

对于当前 DS 的 (1)，

\[
 \nabla_\theta U_{\rm DS}=\sum_r q_r^0\nabla_\theta V_r,
 \quad q_r^0=\mu_r[1-\beta_0(V_r-\bar V)/S_0].       \tag{11}
\]

因为 μ 固定，无 g0·dμ 项。对外部线性均值，才是 Σμ_r∇V_r。若某个确定请求的 encoder 另有条件隐变量 κ_θ(z|x)，其风险放在请求内部，则
\(\nabla U_x=\sum_zq_z\nabla V_{xz}+\sum_zg_z\nabla\kappa_z\)；外层固定请求 μ 不可学，之后按注册的均值或风险外层继续。三者必须分别编号保存。

encoder 初始确定状态 z0=E_θ(x) 的路径由 (9) 和真实初始 VJP 给出，不能拿一份跨请求 ν 替代。共享 W 最后收到所有 row、模态、物理、law、reset、actor 及初始路径的种子之和。原 `jw_projection_bridge` 已按 J/U 两组 F64 seed 先和再一次转 F32、做唯一共享 W VJP；其精确浮点顺序不等于分别 VJP 后求和。那条源明确 foundation tower VJP=0；新理论不改变这一事实。

## 7. max、离散 actor、mask 和硬质量

有限个 C1 动作值的精确 max 在唯一且有正 gap 时沿该分支可微；并列时方向导数为活跃分支方向导数的 max。任意 tie 策略的 VJP 只是该固定 policy 的导数，例如 max(θ,−θ) 在 0 处不能由一个固定分支代表全部方向。区间 max-lower 不是精确 max，其选中 policy 必须用自己的 child 重新计算。

共享 actor 可能不允许逐节点独立拼接。因此矩形 Bellman 最优是 oracle/上界；只有证明 actor 实现那份完整非预见 policy，才能称为该 actor 的可部署值。actor 学习预测 oracle 标签不等于 actor 在保存输入上真实推理，更不等于线上 target-free 部署。

mask、支持、节点合并、horizon 或 codec branch 变化必须作为新拓扑/单侧合同。固定支持概率变小与 hard action 被删除不是同一事件。零概率原子不能因目前没有采样到而删去其 potential law 导数。

写 H(θ) 为完整真实 hard 表，J(θ)=\mathcal J(θ,H(θ))。条件 VJP 只给 \(\partial_\theta\mathcal J\)，少了 \(\partial_H\mathcal J\,DH\)。只有完整 hard 表在邻域不变、或遗漏项在所述方向确实为零时，两者才等于局部真导数。连续反例 H=1/2−2θ、\(\mathcal J=θ+H\) 的条件梯度 +1 与真梯度 −1 相反。hard argmax 边界可不连续；机器 RNE 函数也不是实数 C1 图。

冻结 hard 表不表示冻结原 ordinary coupled-J 中仍依赖 state 的 ψ 等项；它们仍在 \(\partial_\theta\mathcal J\) 内，必须由原完整 J 链传递一次。删掉这些项或再加一次，都会改变原比较目标的梯度。

若固定有限输出集合的 hard 回报 H_i 不随 θ，而 θ 仅改变生成概率，则 g·dp 是对真实硬回报目标的合法质量学习路径，即使各 H_i 不可微。当前 actual codec 会随 W 改变输出，尚未被化约为这种固定支持条件，不能据此宣布 DH 已闭合。随机 score 估计还需正确的递归条件值和 adjoint；将有偏估计代入非线性 G 一般不无偏。完整枚举本稿原型不使用随机估计或 REINFORCE。

## 8. 参考原型、独立方向路径与有限差分误差

本包 source 提供有限 affine-data DAG：每个正归一化 p、leaf 值及标量 offset 可共享同一 θ；risk/reset/固定 expectation 结构固定。它对 K 内的实数目标给有理包含区间，支持 n≤16。它不调用原模型或替代真实 400state Jacobian。

反向路径使用 q/g；第二路径从 raw moments 独立构造

\[
 \dot m=\sum_i(\dot p_i v_i+p_i\dot v_i),\quad
 \dot M_2=\sum_i(\dot p_i v_i^2+2p_iv_i\dot v_i),\quad
 \dot G=\dot m-\frac{\beta}{2S}(\dot M_2-2m\dot m).  \tag{12}
\]

第二实现不导入第一风险/反向/interval 模块。两条包含区间相交是必要一致性检查，不单独证明真实模型原语正确；独立源读审及输入 Jacobian 准入仍必需。负例必须保存失败原因，不把应拒绝例改成候选通过。

有限差分可给有误差控制的第三对照。沿 θ+td，设所有 child 值在同一宽 D 盒内，\(|v'_i|≤B_1,|v''_i|≤B_2\)，p 为 affine-data，P1=Σ|p'_i|。减去固定 L 后 x_i∈[0,D]。由 raw moments，

\[
 |m''|\le2P_1B_1+B_2=:M_2,
 \quad |(s^2)'|\le3P_1D^2+4DB_1=:R_1,
\]
\[
 |(s^2)''|\le8P_1DB_1+4DB_2+2B_1^2+2(P_1D+B_1)^2=:R_2.
\]

因此

\[
 |G''|\le M_2+\frac\beta2R_2+\frac\beta{4h}R_1^2.    \tag{13}
\]

一阶可用 \(|G'|≤B_1+(D+\beta D^2/2)P_1/2\)，因 q 是概率且 Σp′=0。乘真实 γ，加 affine offset 的一阶导数；reset 复制 child 的 B1/B2，固定 expectation 取加权和。逆拓扑得到根统一 M2root。每个 bound 在整个 [−δ,δ] 上成立，不能以单点二阶值替代。

\[
 \left|\frac{U(\theta+\delta d)-U(\theta-\delta d)}{2\delta}
             -D U(\theta)[d]\right|
 \le\frac{M_{2,\rm root}\delta}{2}.                \tag{14}
\]

证明将中央差商写为 \((2δ)^{-1}\int_{-δ}^{δ}U'(t)dt\)，用 \(|U'(t)-U'(0)|≤M_2|t|\)。值区间的宽度也必须进入差商区间。不存在已验证盒或 M2 时只能报告诊断/HOLD。一般 nonlinear 物理 Jacobian 的 P2、值二阶、费用二阶还需额外界，本包 affine-data 式 (13) 不能外推给它们。

## 9. 最小真实训练接线与接受门

第一阶段固定 W、已准入 encoder、节点/mask/质量/policy，只新增能够计算 (8) 份额 VJP 的 target-free actor。若继续用三离散动作，改走独立策略改进合同；若用连续 α，则新 profile 明示 simplex 域、可见输入与全部实际 physical edges，不能复用旧三个动作的 source identity。第二阶段联合 W/actor：真实当前图中累加 law 与物理两链，再一次接回共享 projection；新 tower 参数训练仍需另有真实 VJP。

必须保留：同一当前 owner、输入、目标、费用、风险 h/β、固定请求 μ；全部同点原始 seed 和所有真实 trial endpoint；完整 hard codec 及 own-policy 区间。候选接受至少要求

\[
 J_{\rm ordinary}^{\rm machine}(new)>J_{\rm ordinary}^{\rm machine}(old),
 \qquad L_{U,\pi_{new}}(new)>U_{U,\pi_{old}}(old).    \tag{15}
\]

若研究仅单目标 U，须另注册该合同而不是偷偷删除普通 J 门。没有满足门的有限候选则 HOLD；缺档/运行失败则 FAILED。policy 最优值改善还需旧 optimal upper，旧 own upper 不足。已知真实梯度误差 ε 与梯度 Lipschitz L 时，可另核 \(\hat g·\Deltaθ-ε\|\Deltaθ\|-L\|\Deltaθ\|^2/2>0\)，但未资格的 hard/primitive误差不能填零。

特别是若旧 ordinary evaluator 不读取这个新 actor，则固定 W、只改 actor 的资格阶段保持 J_ordinary 完全相同，不能通过 (15) 的严格第一门。它可以检验接口/策略 U，但不能报告为旧双门接受。要沿原双门推进需要同点联合 W/actor 候选并重新评估两目标，或在另注册的策略研究合同中明确不同门，绝不事后把“严格”改成“不降”。

下一实验的有限输入、共享数据 Jacobian、八类负控制、全节点原件和独立路径范围在 `FUTURE_EXPERIMENT_CONTRACT.json` 与 `IMPLEMENTATION_CONTRACT_ZH.md` 中固定。当前没有执行原型、FD、模型或新训练；没有全模态 foundation 全局最优、真实世界 law 识别或 encoder 信息充分性结论。
