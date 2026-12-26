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
