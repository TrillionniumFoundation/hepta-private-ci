# Encoder 状态近似到递归 NDU：有限时域误差与可执行准入
版本 v5；仅相邻 rank 准入的源码／数学修订。v4 原件 47bacc96428650654610249396819bfd7adc8766 保留。v3 原件 798be56f7cbf27034042ccd9c331375de3eaeb52 保留。v2 原件 368390d833cb5918bbdf28eee123d8d81a20203e 保留。v1 原件 1657141d74a7d9117b67b8d621a4db251dc86dc3 保留。固定父文为 f891f02d4422a70e89d24d646443078cf38844cf 中 CONTINUOUS_NDU_BRIDGE_ZH.md（e6d37b013e1ab35a06231101e5a2eb99ed0a485f）。本稿没有运行模型、候选、H、宿主命令或修改 ref，也不改变当前 PEN、fixed48、UJI、split、decoder、α、菜单或已发表结果。

## 1. 要闭合的接口
父文命题 A 要求压缩状态保持完整停止段条件 law；定理 E 已说明给定算子缺陷怎样传播。本稿把“encoder／belief 缺陷”具体化：什么字段不能近似、什么条件核可以用有限表直接比较、belief 更新何时放大误差，以及 representation、transition、critic、action 四种误差如何分别进入根值。结论是固定任务／生成器／合法程序目录内的控制保证，不是神经编码器自动充分或非凸权重全局最优。

父文绑定的 NF 基本 driver 为 f(c,u,y)，不含 z；仓内规范另外声明 z 接口。以下定理直接针对已定义的单调递归单步算子，不假定加性 reward，也不把一般 NDU 化成终端 entropic moment。第 4 节给出可逐原子检查的 y-only profile；z／jump 扩展必须验证自己的比较性与完整算子缺陷，不能只套该 profile 的系数。

### 1.1 权威执行状态与近似表征分开
真实历史 h_t 含当前公开输入、已执行动作、真实返回／失败、已付费取得的字段及合法内部随机记忆。标签不属于在线动作可读历史；离线 terminal assessment 可以依固定条件 law 使用标签。维护
\[
Z_t=E_t(h_t)=(D_t,z_t),\quad
D_t=(\mathrm{epoch},\mathrm{mode},\mathrm{cursor},\mathrm{paid/completion},
B^{limit},B^{used},B^{remain},B^{held},C_t,
\mathrm{clock/deadline},\mathrm{commitments}).                         \tag{E1}
\]
D_t 不可有损合并；z_t 才是可训练的 encoder／belief／critic 表征。

| 字段与来源 | 进入状态的内容 | 可压缩范围 | 训练／推理必须检查 |
|---|---|---|---|
| encoder 初值 | 实际 context、输入身份、E 的固定权重／数值 epoch | context 的任务相关表征可以近似；输入与 epoch 身份精确 | 初始条件 law／assessment 偏差有界；encoder 本身付费 |
| evolving latent／hidden | 真实 session 的当前隐藏态；critic 可另取 z_t | critic 的 feature 可压缩；不以 z_t 覆盖私有真实 state | 同一历史更新与子状态绑定；未计算字段不提前免费求值 |
| belief／必要历史 | 隐藏参数、目标与累计量的条件 law；必要的私有随机记忆 | 可用声明的有限近似 belief | 概率 simplex、更新误差、观测分母；隐藏风险需要的额外 tilted belief 不省略 |
| 剩余与已花预算 | 全向量 limit／used／remaining／held，新增 encoder／critic 等独立账 | 必须精确；不能只给一个 latent budget 坐标 | 逐分量守恒、每条真实正支合法、后续 paid Emit 储备 |
| paid mask 与已有输出 | 哪个输出已真正付费；已产出 words／身份 | mask、输出存在性与绑定身份精确；critic 可另压缩输出内容并承担价值误差 | 无免费 peek、无 post-Emit 恢复、同一 child／decoder |
| completion／失败／Busy | Ready、Busy、Emitted、Failed、Complete；未决预留、实际错误与成功分支 | 必须精确；未知不折成成功 | 分支互斥完备、失败已花成本不退款；产出不等于 durable delivery |
| 耗时与游标 | 每路 point/token index、全局 deadline、local/paused clock、进行中的动作 | 实际权限／deadline 比较字段精确；未来时延 law 可近似 | 同一联合 duration/output/failure/cost 核；不从 endpoint 推断时序 |
| 条件风险资本 | 原根同 μ 的每一指标／顶点承诺 C_t，必要累计支付统计 | 当前承诺精确；未来风险估计允许有界误差 | 同一 p 的分配及裕量，禁止各节点独立换 μ |
| continuation critic | 固定任务的 value／所需 Z、jump、各输出风险与误差界 | 可拟合近似；保留其任务／状态／decoder 身份 | 完整合法菜单上的 residual／argmax gap，训练 MSE 不当统一上界 |
| action history／调用上限 | 会改变权限、未来分布或成本的原步骤与计数 | 仅在已证冗余时删去 | 不能因压缩把不同 call cap／未决动作合并 |

“完整 x 已知”只给可测性，不禁止程序计算未来。因此 admissible program 还必须限定可调用的 feature／critic／decoder／transition，所有新增计算、查表、拷贝、采样、加载和 I/O 单列费用。仅用 σ-代数适应性不能阻止免费 decoder peek。预算、paid mask 和 completion 的当前字段精确，也不意味着其未来条件 law 已知。

### 1.2 固定 law、共同动作、共同任务
令 t=0,…,N 为有限决策 rank；实际 deadline 为 T，可与 N 不同。动作 a 是完整已声明程序段，包括内部信息揭示次序、停时、joint output／failure／费用及 continuation boundary。G、driver、J、单位、任务 law、可执行目录、数值 profile 与 root μ 合同固定。

主定理要求 A_t(h)=\widehat A_t(E_t h)。菜单包括 conditional-risk allocations、随机化允许方式和时间／输出权限；动作字符串相同但 head、费用或 timing 不同不满足前件。第 3.2 节单独处理只能单向覆盖的情况。随机性若使用，应作为显式已付费 action-program／内部 seed 状态；一般非线性 NDU 下不混合局部 CE 以代替完整策略抽签。


## 2. 可检查的单步合同
先固定有限历史 DAG。本稿 E4／E16 的每条 continuation 边必须从 rank t 到相邻 rank t+1；每条真实正概率边都在目录中。任意严格前进但跳级的图须先显式补 identity 节点，并重算各层值盒、目录和 Lipschitz／误差 maxima，不能沿用补齐前的 L_t。提前 failure／deadline 若作为由 e_N 控制的 terminal child，先补 identity 吸收链到 N；若直接 inline assessment，则差归本步 epsilon_term，不再重复作为 child 终值误差。补齐仅为证明 bookkeeping，不新增观察、物理时间、paid Emit、driver flow、资源成本或 policy 自由度，原精确执行状态与费用保持。若不同深度复制同一原状态，必须验证原受限 policy class 的跨副本一致性，不以新层标签放宽策略。失败显式保留，不删去失败后再归一化。终端 assessment 如需真实标签，增加一个无控制的评估层：标签只在该层用于 payoff，不回流到在线 action 或 encoder。也可使用已正确折叠的完整终端条件算子，但不能擅自把一般递归 assessment 换成条件均值。

在共同盒 I_t=[l_t,u_t] 上，真实动作给出
\[
{\cal B}_{t,h}^a:\prod_{h'\in child(h,a)}I_{t+1}\longrightarrow I_t.
\]
它是该完整程序段的条件递归评价；可以是有限已核 driver stencil，也可以是满足父文条件的 stopped operator。要求：

1. **比较性**：x≤y 逐坐标时 B(x)≤B(y)。
2. **统一 Lipschitz**：|B(x)−B(y)|≤L_t‖x−y‖∞，0≤L_t<∞；L_t 允许大于 1。
3. **不变共同盒**：真实／抽象合法 continuation、critic 值以及证明中使用的插值都在相应盒内。只在一个训练点验导数不够。
4. **可拼接合法目录**：每个动作已指定其各正支 child 的预算／clock／risk-capital；各 child 合法程序可以按实际已观察分支拼接。未增广的根全局硬约束不自动满足此项。
5. 抽象模型 \widehat B 也在相同盒上比较、稳定、闭合；E 的真实更新与其 model child 对应关系完整，不能用 teacher 的 post-Emit 快照替代一个可执行 Ready child。

这些是独立前件；Lipschitz 不推出比较性，比较性也不推出预算合法。有限动作集的 max 存在。若风险分配允许连续实数菜单，则需要额外紧性／上半连续与可测选择，或只对明确有限分配目录陈述结果；本稿不把有限枚举说成连续分配全最优。

对所有真实合法 h、被比较的 a，以及所有 abstract child 函数 v∈I_{t+1}，要求
\[
|{\cal B}_{t,h}^a(v\circ E_{t+1})
-\widehat{\cal B}_{t,E_t h}^a(v)|\le d_t.                     \tag{E2}
\]
终端 |G(h)−\widehat G(E_Nh)|≤e_N。该 uniform 门覆盖同一编码 fiber 中的每个真实历史，不是训练平均。

为分开来源，可预先选定一个代表 compressed operator \bar B，并逐项证
\[
\begin{aligned}
|B_h^a(v\circ E)-\bar B_{Eh}^a(v)|&\le d_t^{rep},\\
|\bar B_z^a(v)-\widehat B_z^a(v)|&\le d_t^{model},\\
d_t&=d_t^{rep}+d_t^{model}.                                  \tag{E3}
\end{aligned}
\]
rep 包含被遗漏的 history／belief／encoder 信息；model 包含条件转移、driver、boundary、时延等的拟合缺陷。没有定义 \bar B 时只能报直接的 d_t，不能凭名称拆出两个未经证明的数字。浮点 backup 的计算误差在第 6 节的区间门计入；如果已经放进 d_t，就不能再次当新增损失重复相加。

**Fiber 必要性。** 若 E(h)=E(\tilde h)，同一合法 a、同一 v 的两真实 backup 相差 c，则任何单值 abstract backup 对其中至少一个的误差≥c/2。证明由三角不等式直接得到。把网络训练得更精确并不能消除已丢弃的信息。

**相邻层条件的必要性反例。** N=2，rank0 的 identity 直接到 rank2，L_0=1、d_0=0；rank1 的另一节点为常量，L_1=d_1=0，e_2=1。若只要求严格增加，E4 给 Delta_2=1、Delta_1=Delta_0=0，实际 root 误差却为 1。补 identity rank1 后该层最大 Lipschitz 至少为 1。该反例只澄清准入；已固定相邻 rank 的有理例原字、原实际结果不变，不重跑。

## 3. 有限时域控制定理与完整证明
定义
\[
\Delta_N=e_N,\qquad \Delta_t=d_t+L_t\Delta_{t+1}.                           \tag{E4}
\]
在第 1、2 节所有条件下：

(a) 任意合法 abstract Markov policy σ 的固定可执行 lift π(h)=σ(Eh)，满足
|V_t^\pi(h)−\widehat V_t^\sigma(Eh)|≤\Delta_t。

(b) 同一完整动作／风险分配目录中，全历史合法最优值和 abstract 最优值满足
|V_t^*(h)−\widehat V_t^*(Eh)|≤\Delta_t。

(c) abstract 最优策略 σ* 的 lift 满足
\[
0\le V_t^*(h)-V_t^{lift(\sigma^*)}(h)\le2\Delta_t.                 \tag{E5}
\]
这里的“全历史最优”只对当前固定可执行目录；如果目录删掉了实际可用动作，必须另保留目录覆盖损失。

### 3.1 证明
先证 Bellman 的合法最优性。终端无动作。假设 rank t+1 的值已由合法子策略达到：对每个 action 的每条真实正支，选取该支最优子策略。条件 4 使这些子策略在同一预算／时钟／风险承诺下可拼接；比较性使任何其它子策略的 continuation 坐标不会给更大的 action 值。因此 V_t^*=max_a B_h^a(V_{t+1}^*)；有限菜单可以选取达到 max 的 action。归纳成立。这一步不能省略为“任何有 Bellman 公式的神经模型都最优”。

(a) 在 t=N 由终端门成立。对选中相同 action，加减 B_h^a(\widehat V^\sigma\circ E)，用真实算子的 Lipschitz 与 (E2)：
\[
|V_t^\pi-\widehat V_t^\sigma\circ E|
\le L_t\Delta_{t+1}+d_t=\Delta_t.
\]
这里真实下一状态可以有多个 history 映到同一 z；归纳界逐 history 成立，不要求真实 child 值本来就是 z 的函数。

(b) 同理，对每个对应 action，两 action 值相差≤\Delta_t。共同菜单给
|max_a x_a−max_a y_a|≤max_a|x_a−y_a|，
于是逆向归纳得到 (b)。不需要 B 是线性期望。

(c) σ* 在模型达到 \widehat V*，其真实 lift 合法；把 (a)、(b) 相加得 2\Delta_t，非负性由真实最优值定义。最后展开 (E4)：
\[
\Delta_t=e_N\prod_{j=t}^{N-1}L_j+
\sum_{k=t}^{N-1}d_k\prod_{j=t}^{k-1}L_j,                     \tag{E6}
\]
空积为 1。有限 N 不需要 contraction；L>1 的放大必须如实保留。


### 3.2 仅单向动作覆盖时的准确结论
动作对应不必同名或一一对应，但必须有事先固定、可执行、不可读隐藏标签的具体化映射；不能在证明里选择一个现实程序没有提供的最优实现。每条对应仍须满足 (E2)、共同盒与后继闭合。

**只有 abstract→true 的 sound lift。** 对每个 abstract action，至少有固定合法真实实现；真实菜单可以更多。任意 abstract 策略的 lift 仍满足 (a)，故
\[
V_t^*(h)\ge\widehat V_t^*(Eh)-\Delta_t,\qquad
V_t^{lift(\sigma^*)}(h)\ge\widehat V_t^*(Eh)-\Delta_t.              \tag{E7}
\]
不能由此给 V_t^* 的上界或完整菜单 regret 上界。例：模型只保留值 0 的合法动作，真实还可选值 1 的动作，d=e=0；模型计算完全正确，lift 仍损失 1。

**只有 true→abstract 的覆盖。** 对每个真实 action 有满足缺陷界的 abstract action；abstract 可以包含不可执行 action。在每个真实 action 的 child 上作归纳，并将对应 model action 上界为 model max，得到
\[
V_t^*(h)\le\widehat V_t^*(Eh)+\Delta_t.                            \tag{E8}
\]
此时 abstract 最优值可以只是上界；没有 sound lift，不能部署其 argmax 或保证其实际收益。

两向覆盖且 selected abstract action 有合法固定 lift 时，(b)、(c) 才恢复。若只在已核目录 C 中双向覆盖，则
\[
V_{full}^*-V^{lift(\sigma_C^*)}
\le (V_{full}^*-V_C^*)+2\Delta_t,                                 \tag{E9}
\]
第一项未经识别时保留未知，不能写成 0。“通过预算筛选后的菜单”若小于原真实可行菜单，通常只能声称这种相对目录结果。

## 4. 一个可逐原子检查的 y-only 递归 profile
下面给明确有限核，而不以抽象 Lipschitz 常数结束。完整 atom i 同时绑定 child、duration、费用、输出／失败类型、可见 observation 和必要 marks。先取 duration h_i 与 protected state 转移精确相同，真实概率 p_i 和 model 概率 q_i；即使 q_i=0，任何 p_i>0 的支也必须已定义并通过资源门。

在共同 continuation 盒内，定义
\[
\psi_i(y)=J_i(y)+h_i f_i(J_i(y)),\qquad
B(v)=\sum_i p_i\psi_i(v(z_i)).                               \tag{E10}
\]
成功支才使用相应 J_i；failure／deadline 支的 \psi_i 是合同规定的终端 assessment，不能套成功 J。此式是一个明确的有限递归 stencil，不是任意非线性连续 BSDE 的精确闭式。内部存在信息揭示时，须保留其 microstep 图或证明整个 stopped operator 的缺陷。

设 J_i 保序、Lip≤L_J；f_i 的绝对斜率≤L_f，负斜率下界为−L_f^-（可用所有分段／次导数区间），h_iL_f^-≤1。则 x≤y 时
\[
\psi_i(y)-\psi_i(x)
\ge(1-h_iL_f^-)(J_i(y)-J_i(x))\ge0,
\]
且 Lip(\psi_i)≤L_J(1+h_iL_f)。因此 B 比较，L_t可取 L_J(1+\bar h L_f)。另需逐域核 \psi_i(I_{t+1})⊆I_t；斜率条件不自动保证盒不变。

若统一有
\[
|J_i-\widehat J_i|\le\epsilon_J,\quad
|f_i-\widehat f_i|\le\epsilon_f,\quad
TV(p,q)=\tfrac12\sum_i|p_i-q_i|\le\epsilon_p,
\]
两 driver 的比较点均在声明域；对算子内部直接使用的 failure／deadline terminal assessment 另有 |G_i-\widehat G_i|≤\epsilon_{term}。model \widehat\psi_i(v(z_i)) 全落在 [m,M]，则
\[
d_t\le (1+\bar h L_f)\epsilon_J+\bar h\epsilon_f
 +(M-m)\epsilon_p+\epsilon_{term}.                                          \tag{E11}
\]
证明：先在同一 p 下，成功支换 J、f，第一项用真实 f 的 Lipschitz；算子内 failure／deadline 支的差再以 \epsilon_{term} 保守控制；最后换 p 为 q。因为 \sum(p_i-q_i)=0，减去区间中点后有
|\sum(p_i-q_i)\widehat\psi_i|\le(M-m)TV(p,q)。
没有额外的 2，也不能把未界定的模型输出范围藏进概率误差。\epsilon_{term}=0 需要两核失败终值完全相同的依据。若改用外置 terminal-child 约定，失败分支应读取该 child 值、把相应终值误差放入 e_N，而非在算子中再次内置 G；同一误差不同时计入 \epsilon_{term} 和 e_N。

一个可检查的 encoder 接点是：对同一 exact D、每个 action，已在所声明输入域证明
\[
\begin{aligned}
\epsilon_p&\le\min(1,K_p\epsilon_E+\beta+\epsilon_K),\\
\epsilon_J&\le K_J\epsilon_E+\epsilon_{J,model},\\
\epsilon_f&\le K_f\epsilon_E+\epsilon_{f,model},\\
\epsilon_{term}&\le K_{term}\epsilon_E+\epsilon_{term,model}.               \tag{E12}
\end{aligned}
\]
其中 \epsilon_E 是 encoder／latent 对所选 reference state 的误差，\beta 是 belief TV 误差，\epsilon_K 是 joint kernel 的 model 误差。将 (E12) 代入 (E11)、再代入 (E6)，才得到表示误差到根递归 NDU 的完整界。有限表上可逐 fiber、逐 action、逐 atom 给这些上界；神经训练 loss 或样本 ULP 不等于上述全域上界。

**此处没有默认的 TV 连续性。** 两个不同的确定性点质量即使状态距离很小，TV 仍为 1。PEN 的确定性 forward 不能仅因 hidden words 接近而声称 \epsilon_p 很小。可以保留真实转移／私有状态，只压缩 critic 特征；或采用明确有限 partition 并检查全部 fiber。若改用 Wasserstein／耦合误差，必须另外证明所比较的完整 continuation 函数族具有统一 Lipschitz 常数 K_v，才能用 K_v W_1 取代相应 expectation 缺陷。这一函数族必须包含本次每个 backward step 的最优值、被评估策略值或 critic；只覆盖一个 smooth critic 时不能宣称完整最优值定理。

z／jump profile 还涉及 Z／Q 构造、噪声基底、协方差、补偿漂移及 J。单独给 p 的 TV 或 y-only (E11) 不覆盖这些误差；应直接验证 (E2)，或按父文完整变换 driver 的条件展开。


## 5. Belief 必须更新；罕见观测不能免费忽略
设隐藏变量 x 取有限值，真实 belief b、近似 belief \hat b 的 TV≤\beta。对同一合法 action，完整 joint kernel K_a(x;x',o) 同时给下一隐藏状态和实际可观察返回；假定 sup_x TV(K_a(x,\cdot),\widehat K_a(x,\cdot))≤\epsilon_K。由 Markov 核的 TV contraction 与混合的三角不等式，预测联合分布 P、Q 满足
\[
TV(P,Q)\le\delta:=\min(1,\beta+\epsilon_K).                    \tag{E13}
\]
这里观察 o 可以是已付费算出的中间字段；不必是新的外部随机噪声。

若实际出现 o，且 P(o),Q(o)≥\kappa_o>0，对任意下一隐藏状态事件 A，
\[
\begin{aligned}
|P(A|o)-Q(A|o)|
&\le {|P(A,o)-Q(A,o)|\over P(o)}
   +{Q(A,o)|P(o)-Q(o)|\over P(o)Q(o)}\\
&\le2\delta/\kappa_o .
\end{aligned}
\]
若 approximate posterior 再投影到 encoder 的 belief family，投影 TV≤\epsilon_{proj}，则
\[
\beta_{next}\le\min(1,2\delta/\kappa_o+\epsilon_{proj}).         \tag{E14}
\]
这是有效保守界，不声称 tight。有限 joint table、posterior 分母、投影结果都可用有理数直接核；若 Q(o)=0 而 P(o)>0，不能继续用不存在的 Bayes 更新。必须保留真实分支并扩大状态／使用完整历史，或把该比较的 belief 误差界退至 1；不能通过丢弃该分支得到“成功条件下”保证。

**精确罕见观测反例。** 取 \varepsilon=1/64，隐藏 x∈{0,1}，观察 o∈{rare,common}。按 (0,rare),(1,rare),(0,common),(1,common) 的顺序，
\[
P=(1/64,0,0,63/64),\qquad Q=(0,1/64,1/64,62/64).
\]
两 hidden prior 都为 (1/64,63/64)，rare 的边缘概率也都为 1/64；joint TV=1/32。但观察 rare 后，P(x|rare)=(1,0)，Q(x|rare)=(0,1)，posterior TV=1。故一个很小的无条件 kernel 误差不能自动保证每条条件 continuation 都准确。

物理 belief 足够也必须另证。一般递归 driver 若依赖未观察量，不能先把 driver 对 belief 取均值再宣称与原非线性过滤 BSDE 相同。entropic 的隐藏累计支付可能需要相应 tilted belief／联合累计量。最小状态必须足以确定整个条件 operator；(E13)–(E14) 只负责所声明 joint kernel 的过滤误差，不自动解决非线性分离原理。


## 6. Critic 残差与动作选择误差各自入账
令 u_t(z) 是位于共同盒内的固定 critic。模型层定义
\[
\begin{aligned}
\rho_t&\ge\sup_z|u_t(z)-\max_{a\in\widehat A(z)}
                     \widehat B_z^a(u_{t+1})|,\\
\alpha_t&\ge\sup_z\{\max_{a\in\widehat A(z)}
                     \widehat B_z^a(u_{t+1})
                     -\widehat B_z^{\sigma(z)}(u_{t+1})\}\ge0 .
\end{aligned}                                                \tag{E15}
\]
这里的 actor gap 必须对同一完整可行菜单；不能把被预算筛掉的 action 当作可实现 max，也不能在认证后新增 action。

终端设 |u_N(z)-\widehat G(z)|≤\rho_N，并保留真实 terminal representation 门 e_N。定义
\[
\begin{array}{ll}
E_N^*=E_N^\sigma=e_N+\rho_N,&\\
E_t^*=\rho_t+d_t+L_t E_{t+1}^*,&
E_t^\sigma=\rho_t+\alpha_t+d_t+L_t E_{t+1}^\sigma.
\end{array}                                                  \tag{E16}
\]
双向覆盖／共同菜单时，
\[
|V_t^*-u_t\circ E|\le E_t^*,\quad
|V_t^{lift(\sigma)}-u_t\circ E|\le E_t^\sigma,\quad
0\le V_t^*-V_t^{lift(\sigma)}\le E_t^*+E_t^\sigma.              \tag{E17}
\]

证明：终端由三角不等式。对最优值，加减 max_a B_h^a(u_{t+1}\circ E)，以及 max_a \widehat B_z^a(u_{t+1})。三个差分别由 L_tE_{t+1}^*、d_t、\rho_t 控制。对 selected action，同样加减真实与 model selected backup；最后 |u_t-\widehat B_z^\sigma u_{t+1}|≤\rho_t+\alpha_t。逆向归纳得到 (E16)–(E17)。若仅有 sound lift，selected-policy 的绝对误差界仍成立；真实完整最优值的两侧界与 regret 结论不随之成立，只能在双向覆盖的目录内使用。若已经直接核 selected-policy residual \rho_t^\sigma，就用它取代 \rho_t+\alpha_t，不能把同一个 argmax 缺陷重复计算。

### 6.1 如何实际算 residual，而不把 F64 点值当界
记点态真实 Bellman residual 为 r_B(z)=|u(z)-max_a \widehat B_z^a u_{t+1}|，真实 selected gap 为 g_A(z)=max_a \widehat B_z^a u_{t+1}-\widehat B_z^{\sigma(z)}u_{t+1}。这两个是确定值；E15 的 \rho_t、\alpha_t 是可选统一上界。对完整菜单每个 action，构造包含数学 backup 的有限区间 [\ell_a,r_a]。区间必须涵盖该数值 profile 的算术／exp／driver 误差；未知库函数误差不能填 0。则
\[
r_B(z)\le\max\{|u-\max_a\ell_a|,\ |u-\max_a r_a|\},\qquad
g_A(z)\le\max_a r_a-\ell_{\sigma(z)}.                      \tag{E18}
\]
因为 max backup 位于 [max\ell,max r]，此式直接成立。可将右侧各式在声明的有限状态目录取 max，选作 E15 的 \rho_t、\alpha_t，或使用已证明的域包络。只有测试样本上的残差时，结论也只覆盖该目录／那些状态，不能自动扩为任意 encoder 输出。

比较两个都已合法 lift 的策略时，可分别评价其 critic；若
\[
u^{new}_t(Eh)-u^{old}_t(Eh)
-E_t^{new}-E_t^{old}>0,                                      \tag{E19}
\]
则同一任务／law 下真实 recursive NDU 严格改善。资源／风险门须先成立；critic 自报上升或训练 loss 下降都不能代替 (E19)。终端 utility 或 driver 参数改变时是新任务 epoch，不能把常数平移当质量提升。

根部如还有 input reveal／初始资本分配，用真实 prereveal operator 作为另一个节点，并加入其 Lipschitz 与缺陷。只有该 root 合同确实为线性期望时才平均各 context 值。一般情形不能用平均 conditional CE 代替 root NDU，更不能把每节点独立 worst-μ 当同一原问题。


## 7. 同一根 law 下的风险预算不能由 value 误差替代
令参考输入 law 为 \rho(I)>0，原根不确定权重族为固定有限顶点 w^\nu 的凸包。定义 W_\nu(I)=w^\nu(I)/\rho(I)。对每个硬指标 \ell，保持其原单位与固定 baseline 条件值 b_\ell(I)，以
\[
Z_{\nu\ell}=W_\nu(I)\{L_\ell^\pi-b_\ell(I)\}                  \tag{E20}
\]
为最终 assessment。L 可分别是 exact moment、负 quality、pixel、每输出 error 或有明确单位的资源成本；不能因为 NDU scalar 已改善就省略其它坐标。baseline 值若也近似，需把它的误差加入对应门。

在同一参考 joint law 下，条件风险资本 C_t^{\nu\ell} 采用真实合法历史可知的承诺；终端 C_N≥E[Z_{\nu\ell}|当前终端控制信息]。如果增加无动作评估层使 Z 可见，则该层可以直接要求 C_N≥Z。这两个合同不能在实现中混用。

对 action 的所有真实正支 i，指定 child capital c_i。若真实 p 与 model q 的 TV≤\epsilon_p，则可用
\[
\sum_i q_i c_i+\operatorname{span}_i(c_i)\epsilon_p
\le C_t,\qquad \operatorname{span}(c)=\max c-\min c,           \tag{E21}
\]
保证 \sum_i p_i c_i≤C_t。若 child 风险评价本身是近似上界 \widehat R_i+\zeta_i，必须先令 c_i≥\widehat R_i+\zeta_i；未知 \zeta_i 不得置零。所有 c_i 都是当前动作的真实承诺，不能只分配给 q_i>0 的支。

**有限风险归纳。** 终端由 assessment 门成立。假设每个 child 合法 continuation 的条件最终风险≤c_i，则同一 p 下当前风险≤\sum p_i c_i≤C_t；逆向归纳与 tower 给 E_\rho Z_{\nu\ell}≤E_\rho C_0^{\nu\ell}。外层明确要求 E_\rho C_0^{\nu\ell}≤0，故每个原顶点以及其整个凸包的同-μ 门成立。若 C_0 随可见输入而变化，它是单独的初始分配问题，不自动等于每输入 C_0≤0，也不自动把 root NDU 写成 E v。没有中途重新选择 worst μ；独立条件最坏值通常定义了另一个矩形化问题。

若目标本身也是 worst-μ，则令 U=conv{w^\nu} 为完整根权重族，先对同一个固定 policy 在每个 μ∈U 的完整根 law 下评价，再在根取 inf。若对所有 μ∈U 都有 |V^\pi_\mu-\widehat V^\pi_\mu|≤\Delta_\mu，则
\[
|\inf_{\mu\in U}V^\pi_\mu-\inf_{\mu\in U}\widehat V^\pi_\mu|
\le\sup_{\mu\in U}\Delta_\mu .
\]
这是逐 μ 的统一误差结论。上文硬风险因对根权重线性而可只核有限顶点；一般 recursive NDU value 对 μ 未必具有所需性质，除非另证，不得把本目标的 inf 或误差验证缩减到顶点。优化时仍需共享同一 policy 及正确可拼接增广目录；不能拿各节点独立 inf 的普通 Bellman 代替原 sup_policy inf_root-law 问题。

若只是评价一个已固定 policy 的风险而不搜索 capital，可另用线性条件期望归纳 \zeta_t≤\epsilon_t^{risk}+\sup_{child}\zeta_{t+1}，或有依据的逐支加权版本。\epsilon_t^{risk} 来自该风险的幅度×TV、终端 metric 与 baseline 缺陷。此处 Lipschitz 常数为条件 expectation 的 1，不应偷换为 NDU 的 L_t。风险增量只有在实际 metric 可加时才能逐步加；完整 moment／交互 payoff 应保留必要累计状态并在原 terminal metric 上评估。

### 7.1 硬资源和权限是不同层
当前 B^{limit,used,remaining,held}、paid mask、completion、clock 权限必须原字精确。每个被 lift 的程序先以真实最坏动作上界保留后续一次合法 Emit，再逐操作扣实际账，所有真实正支的失败前缀也保留。小 TV 不是违反硬帽的许可证：

真实 action 以概率 \varepsilon>0 花费 2、其余花费 1；model 永远花费 1，TV=\varepsilon。余额为 1 时，即使 \varepsilon 任意小，该真实 action 仍不属于逐路径帽为 1 的可行集。value 的 d_t 很小不能修复这种非法 lift。

同样，把 Emitted／Failed 误编码为 Ready，或把 paid mask 1 误编码为 0，不存在可用“小 value 误差”抵消的执行权限。若未来时延可能触 deadline，必须保留该失败支和费用；不能用平均时延证明每条路径可完成。原 PEN 的 15 坐标是其指定操作账；encoder、critic、belief、查表／存储及外部实际价格是额外合同，未计价项保留未知。

## 8. 相同 z0 而最优分配不同：最小非线性反例
固定两路输出、相同 Ready／cursor／余额与两次 paid Emit 储备，只余一次 refinement，可选 a=L 或 R。在决策前，以两支等概率出现一个合法公开偏好信号 X∈{L,R}；它不是分类标签，两支观察／费用相同。真实历史知道 X。错误训练接口保留初始 z0 却不把这个观察更新进去，因此两个决策 history 的可用控制表征相同。若实系统保留额外 provenance 字段，这些仅作身份接合；允许策略据此恢复 X 的查表旁路必须另声明、付费，不能在本反例的受限接口中暗加。

固定外部 terminal G=1{a=X}，然后 paid Emit。使用非线性递归单步
\[
\psi(y)=\tfrac12(y+y^2)=y+f(y),\quad
f(y)=\tfrac12(y^2-y),\quad 0\le y\le1.                       \tag{E22}
\]
它保序、Lip=3/2、盒不变，且 \psi(0)=0、\psi(1)=1；不是一般加性 reward 假设。root 的输入揭示层在本例明确取线性 expectation；终端无控制 assessment 层保留 G 本身，终端表示误差 e_N=0。

完整合法 history policy 选 a=X，各支值 1，root 值 1。仅用相同 z0 的 policy 以固定概率 q 选 L，其 root 值为 q/2+(1−q)/2=1/2；固定随机化也无法补回缺失信息。regret=1/2。对同一 action，两个编码合并 history 的 backup 值相差 1，因此任何单值 model 至少在一支有 d^{rep}≥1/2，不能声称 d=0。

若 signal 是关于隐藏 X 的有噪声合法观测，P(signal=X)=3/4，initial belief 为 (1/2,1/2)，准确更新后选更可能的输出得到 3/4；冻结 initial belief 的固定 action 仍为 1/2。区别在 belief／信息更新，而不是 encoder 初值训练得是否精确。此例是接口反例，不声称 PEN 已实现外部信号或 Brownian；PEN 的中间计算字段也必须由实际付费步骤产生。

一次 encoder 初值足够的充分条件是：它连同 exact D 已识别所有必要条件 operator，后续有封闭且合法的状态／belief 更新，所有可能观察都能经该更新保留必要信息，或固定程序在预算内从初值重构所需信息。冻结一个 z0、只递减余额而不更新 hidden／belief，一般不满足这些条件。


## 9. 对现有 PEN 的直接字段／调用接点
本节绑定两件固定源码 [S4][S5]，不修改它们。真实权威状态来自 HcsnPenPortfolioV1／HcsnPenPointSessionV1；训练用压缩对象不得重建、复活或覆写 session。

| 接口层 | 已有真实字段／操作 | 本后继需要的约束 |
|---|---|---|
| 两路进度 | children 的 completed_points、mode、stage、active_cell | 精确保留；正常控制边界须确实 Ready，不能把 partial cell 当完整 point |
| 真实神经态 | voltage／filtered／sum／last 的各24个 F32 words，decay_word、model_delta_word、spike_count、events | 原 session 保留全部；critic 可以取压缩投影，但按 fiber 缺陷付出 d_rep |
| 输入／初值 | 每路 raw_points:[u8;16]，固定模型 | 全输入原已知，确定性计算；不是流式外生观测，也没有已实现 Brownian |
| 已付输出 | paid_mask、output_words、output_spikes；child 的 attempted_logits | 真正成功 Emit 才更新 paid/output；attempted 不是成功 output |
| 全局操作账 | limit、used、remaining、held，control／admitted_actions、last_error | 15坐标与控制次数精确；失败保留已花／未决预留，不能从 latent 估计 |
| 原 action | Refine(u8)、Emit(u8)，step | 只 lift 到原程序；其权限、reservation 与失败语义不可替换成 model 的乐观判断 |
| 原 decoder | Emit 的 sum/8 + last、48→10，480 readout FMA＋24 feature divisions | 早停仍分母8；重算或新 head 必须独立计费；不能免费读 logits 决策 |
| 尚需增广 | task／encoder／critic epoch、belief、同μ条件资本、实际 clock/deadline／delivery | 原数值 kernel 没有自动提供完整这些条件；新 caller 合同必须真实接入 |
| 提案与评估 | critic value、各风险、backup interval、rho／alpha／E、coverage direction | 在线只有已付费 features；离线标签只造固定 assessment／训练目标 |

[S4] 的 step 先 reserve，再调用原 child，核原15维 used 增量后 settle；delta 向量核验失败发生于 settle 前，保留 held 并失败；settle 后的 mode／result 合同失败则保留已结算 used／remaining 前缀，不声称 held 仍保留。Emit 成功关闭 child；两个输出都 paid 才 Complete。[S5] 的 refine 在下一 point 前预留最坏24-hit操作和一次 Emit，操作发生处逐次 debit，失败 prefix 留存。view 返回可观察复制，不是 restore API；其拷贝／记录费用也不因此成为零。position 的计数状态是原有限合成控制目录所用接口，不证明真实任务 quality 仅依赖 point counts。

### 9.1 最小训练步骤
固定 task／G／f／J／decoder／generator 和数据角色后：

1. 定义 exact D 与实际可读 feature 投影 P(view)；把其计算、拷贝和所需 model/belief lookup 入账。固定 reference conditional law、初始 belief、更新 kernel 和合法 action templates。
2. 仅在声明 fit 数据拟合 encoder／belief updater／joint transition。joint target 同时含两输出、时延、失败、费用、完成类型；逐输出风险不是 joint scalar 的替代品。保存每个表示 fiber 以及 (E2) 或其可证域界；数据不足就只报 empirical proposal。
3. decoder 固定后，从同一 paid state、同一联合 law 反向生成 recursive backup target；拟合 rank-dependent continuation critic。单次 terminal moment head 只对应它声明的 terminal operator，不自动是每个中间状态的一般递归 critic。
4. 完整合法菜单上求 backup 区间、rho／alpha，以及单独风险／预算门。若只训练了部分菜单，报告 (E7) 的 sound-directory 范围，不把未覆盖动作当不存在。
5. 只在 (E19) 与全部风险／可执行资源门成立时接受；否则保留 incumbent。cal／test 的角色、菜单、阈值冻结；未通过不能回看 test 后换目标或宣称训练胜出。

生成器／decoder 权重更新会改变转移、终值和算子，必须重新建立 d_model、boxes、可行 lift 与实际费用。encoder 参数变化也至少更新 representation epoch／fiber 关系。utility 参数改变则是新的外部任务，不能与同一目标的 critic 拟合混称。

### 9.2 一次推理调用的最小顺序
此为现有 session 周边的接口顺序，不是新增 Owner／runner：

- 从真实 view 读取 exact D，按实际 observation 更新 belief；未声明观察、Q(o)=0 或盒外状态都不能沿用旧误差保证。
- 构造当前可执行菜单及固定 lift。逐正支资源预留和原 root-weight 资本分配先过门；预算筛选后的目录身份固定。
- 对这个菜单付费计算 feature／critic／interval backup；输出 selected action、rho／alpha／E 和当前范围。任何预计算／未来 feature 估计都有独立费用，不借可测性免费执行 future decoder。
- 只调用一次原 step。新 D 取实际返回；mode／used／held／paid 不取 model 预测。核真实 branch 与该 action 的共同 joint table／capital 承诺，更新可见 z／belief。
- failure、deadline 或未决提交按原合同停下，保留前缀与费用。输出只来自实际 paid Emit；produced／durable delivery 分开记录。

若 uniform operator／risk bound 未取得，接口可以输出一个受原资源 guard 限制的提案，但应明确“未证明 NDU 改善”。若没有合法 lift，则连执行提案都不成立。未知物理价格不妨碍原操作帽检查，却禁止宣称全物理成本优于 baseline。


### 9.3 初值误差怎样单独进入接口
若真实接口应取 z_0，数值 encoder 给 \tilde z_0，exact D 相同，且已证明 abstract continuation value 在此域 Lip≤K_V，则
\[
|V_0^*(h)-\widehat V_0^*(D,\tilde z_0)|
\le \Delta_0+K_V\,d(z_0,\tilde z_0).                              \tag{E23}
\]
但 value 的连续性单独不保证在 \tilde z_0 所选 action 的实际 regret。可改为对同一菜单每个完整 backup Q_a(z) 证明 Lip≤K_Q。若 actor 在 \tilde z 的 gap≤\alpha，则
\[
\max_a Q_a(z)-Q_{\sigma(\tilde z)}(z)
\le\alpha+2K_Q\,d(z,\tilde z).                               \tag{E24}
\]
证明依次把 max Q(z) 移到 max Q(\tilde z)，应用该点 actor gap，再把 selected Q(\tilde z) 移回 Q(z)；每次移动≤K_Qd。将 (E24) 作为 (E16) 的 alpha 上界，才能给所选实际程序的保证。该邻域的菜单、预算／completion 权限必须完全相同。此项若已纳入 d_rep 或实际 interval backup，不再重复收费。

初始 belief 的误差走 (E13)–(E14)；初始 input law／prereveal operator 的误差则作为额外根节点 d_root，得到 |V_root-\hat V_root|≤d_root+L_root \Delta_0。三者不同：encoder 数值距离、遗漏 history 的表示缺陷和输入 law 偏差不能混为一个未经定义的“ε”。

## 10. 连续时间版本尚需哪些条件
本稿完成的是有限 N 的递归控制结论；它可直接覆盖由真实完整 stopped operators 构成的有限 option DAG，不需要把 driver 简化成加性 reward。要把它用于连续 latent／reset／paid Emit，至少还需下列可核前件：

1. 父文 [S1] 的 BSDE／jump 比较、唯一性、拼接、可积性成立，预算过程采用相应 regular version；共享噪声、跳跃 marks 与 filtration 正确。NF 的 y-only 原定义不自动提供 z／jump 扩展。
2. 表示／belief 近似针对完整 filtered segment，包括信息揭示与 paid-head 成功／failure／deadline 的互斥终端。endpoint／duration joint law 相近不足以证明一般 nonlinear stopped operator 相近。
3. 真实与近似控制保持同一可执行权限和逐正支资源安全。near-deadline 或 first-passage 分类改变、paid mask 改变时，必须另证明 boundary／可行域误差；不能用 latent 的小欧氏误差直接略过。
4. 若采用时间离散 family，需给该 family 的一致性、单调性、稳定性与 terminal/boundary 收敛，不只拿固定八点 PEN 当 h→0。每步误差的总传播必须收敛。
5. z-dependent 比较需相同噪声约定／协方差或已证明的 transformed-driver 误差；quadratic entropic driver 不因 Y 有界就自动落入全局 Lipschitz profile。

例如取明确的 L≥0、确定分段 h_t≥0、\sum h_t≤T，全部显式 boundary 应用次数≤K，且
L_t≤e^{Lh_t}\Lambda^{k_t}，\Lambda≥1，\sum k_t≤K，
则由 (E6) 直接有
\[
\Delta_0\le e^{LT}\Lambda^K\left(e_N+\sum_t d_t\right).             \tag{E25}
\]
若 d_t≤h_t\epsilon_t+\beta_t，右端才可写为
e^{LT}\Lambda^K(e_N+T\sup\epsilon_t+\sum\beta_t)。
没有 h_t 缩放的每步表示误差、critic residual 或 actor gap，一般会随决策次数累积，不能直接改写成 Tε。

随机正时长 option 不允许把 running defect 的一个 sup_Γ 和 child error 的另一个 sup_Γ 分别相加，再默认总时长≤T。必须有父文已修订的**同一个完整正运输 Γ**的联合界，Γ 也包含显式 boundary 的非负沿线段乘子；并满足真鞅／时钟条件。否则保留有限 (E4)/(E16) 的逐层界，不声称连续 (E25)。这不是通过一个有限测试就能补上的前件。

因此当前可实施的第一步是：保持真实 PEN session 权威状态，固定有限合法菜单／完整评估 law，对新的 encoder 或 continuation critic 证明有限目录的 (E2)、风险裕量和 (E18)。真实多模态的 Markov／belief 充分性、未测物理 completion law、完整资源价格与域外泛化都仍是独立待识别条件。

## 11. 来源、检查范围与交付状态
[S1] 本仓已发表连续桥接正文：commit f891f02d4422a70e89d24d646443078cf38844cf，
research/ndu_completion_20261219/continuous_ndu_bridge_20261222/v2/CONTINUOUS_NDU_BRIDGE_ZH.md；
blob e6d37b013e1ab35a06231101e5a2eb99ed0a485f，48979 B，SHA256 9a1acdbbacfb5fba5c38d1d2ae54743e7bce78dba7b20427b34f778c00af28b9。尤其原 driver 与扩展、充分状态、根预算、完整停止段、正运输与数值／actor 误差合同。

[S2] 同目录 SOURCE_BINDINGS.json：blob 8c9b51bd623eb26ff849ee6ddd132ade018befed，13119 B，SHA256 b8a83532beb05ebd930f7cff31bb97fef106dabe818ccb524fe9fccd16d32567。本稿沿用其来源范围；没有新增声称重读原论文全文。

[S3] 同目录 ROOT_REVIEW.json：blob a6f23036a31fca876314e40d7769caed8f8297f7，3123 B，SHA256 e20cddf57bea79fb9182e73c7bd4b6d64df280d804e7343fb8491e5838f67e92。它的接受是条件化数学／实现接口范围，不是连续模型或全局神经训练实际证明。

[S4] codex-rs/hepta-neuron/src/hcsn_pen_portfolio.rs：blob ac26a4f90343f55a19e6464cd8050efc78c16121，11860 B，SHA256 fa3a3f8c59795a2fff108af50872c39bccee7de77033a6208ed0d4f2497ac56b。本文接口核对范围为该固定原文，不把它假称所有未来 HEAD。

[S5] codex-rs/hepta-neuron/src/hcsn_pen_point.rs：blob b421c3b84f95dacabecfe573ca8bff83eb82b56d，12984 B，SHA256 b1c35601c01eb891b5c7f8c92aff9681a73ff6498086d9c960d126b43dffc17b。已核实际逐操作 debit、Ready／Emitted／Failed 与 sum/8 的付费 decoder。

(E1)–(E25) 的有限命题、归纳与有理反例在本稿内给出；本轮没有候选执行、模型运行、新数据读取或实际残差测量。机器接口将“已实现的 exact session 字段”和“还需证明的统一 operator／risk bounds”分开，不用未知槽伪造完成。
