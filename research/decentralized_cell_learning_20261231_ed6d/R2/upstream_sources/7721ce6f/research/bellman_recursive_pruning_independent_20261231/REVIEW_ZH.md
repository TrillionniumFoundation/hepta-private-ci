# 递归 Bellman 备份、child 剪枝与原策略语义：独立审阅

## 结论与对象

对固定有限模型和一个给定 belief，根代理的整数质量 Bellman 递归在数学上等于完整、未量化 alpha 表的最优值，并能保持该完整表的最小原始 policy rank。给定的上界提前停止规则也成立。`core`、独立完整 alpha 参考与资格程序的静态审阅未发现本次固定范围内的语义缺陷。

备份前删除 child 也可以证明安全，但必须同时处理非负 pullback、原 rank、零概率分支与零折扣。精确 child 价值保持不等同于旧 F32 评分中心、区间和 winner 的逐项保持；已发布的同动作评分删行定理不能直接当成递归删 child 的证明。下文分别给出保证与最小反例。

本审阅没有执行新的模型、完整 alpha 点积、质量递归、原生调用或科学样本。仅读取冻结源及保留结果，对记录完整性、policy 描述和已记录计数做核对。

| 对象 | Git blob / commit |
|---|---|
| 已发布 compiler / 同动作删行基线 commit | 5dade4e06d460804e5950ed7ce8bd8ee76a7345a |
| mass core | dd4d87fe1532e3bc83ccc91ad73ac74625bf0bca |
| qualifier | a26d29714efb883c425252c12b0ddd45711cae56 |
| 独立 full-alpha reference | fcac2a6f93f6e4f35583cd4c9f0bfb6bee7dacb4 |
| 冻结 protocol | 99bd3786cef5dff3f417efebba010ec14429d355 |
| 完整保留 result | 422178198df9800b30bc7ebaa3360c66b05817af |

仓库为 `TrillionniumFoundation/hepta-private-ci`。源码事实依据该固定 commit 下 `tools/hcsn/ndu_alpha_20261231/compiler.py`、`model.py`、`research/ndu_exact_row_reduction_20261231/reduce.py` 与 `THEOREM_ZH.md`，以及上表新 blob，不依赖漂移中的 main。

## 1. 精确数学对象

设隐藏状态数 N，终端动作数 A。完整存储的转移、发射、utility、action cost、observation cost 和 discount 均解释为其精确有理数值。终端净效用向量记为 u_a=U_a−C_a·1，观察费用为 c，0≤γ≤1。

对观察 y∈{−,+}，令 G_y^g=O_y 表示 genesis 首观察，G_y^o=O_y T 表示 ordinary 观察。矩阵非负，且对每个旧状态 s，有 Σ_y Σ_t G_y[t,s]=1。下一级一律进入 ordinary；不能沿 genesis 继续递归。

完整未删表为：

- Γ_0={u_a : 0≤a<A}；
- Γ_h^phase 含全部终端 u_a，以及每对 ordinary child α_i,α_j 的向量 −c·1+γ(G_-^phase)^Tα_i+γ(G_+^phase)^Tα_j。

原完整行数 R_0=A，R_h=A+R_(h−1)^2。原枚举顺序是终端 a 先行，随后 minus 外循环、plus 内循环，因此观察策略的原 rank 为 A+i_-R_(h−1)+i_+。这里的乘数必须是原完整 R，不是压紧后的行数。

## 2. 质量 Bellman 等价定理

令非负整数质量 m 的总量为 M。对 Q16 模型 D=65536，整数 child 质量为 n_y=C·G_y m，其中首观察 C=D，ordinary 为 C=D²。逐列归一化给出 Σ_y sum(n_y)=C M。

定义 F_h^phase(m)=max_(α∈Γ_h^phase) α·m。则 h=0 时 F_0(m)=max_a u_a·m；h>0 时

F_h^phase(m)=max{ max_a u_a·m, −c M+(γ/C)[F_(h−1)^o(n_-)+F_(h−1)^o(n_+)] }。

证明：对任意固定 child pair，父向量与 m 的点积等于 −c M+(γ/C)(α_i·n_-+α_j·n_+)。当 γ>0，两个 child 可独立最大化；γ=0 时所有 child 的贡献同时为零，数值等式仍成立，但平局 rank 需另行处理。以 h 归纳即得与完整未量化表等价。

F 对质量正齐次；对 M>0，归一化值 F(m)/M 等于 belief b=m/M 上的完整精确最优值。M=0 时全部策略的未归一化值为 0，但 F/M 无定义，程序只返回约定的零值和最小 rank 0，不称其为归一化 belief。

该证明不需要先对每条分支做后验归一化，也不需要先生成 Γ_h 的全部向量。它仍假设输入的世界模型与目标已固定；不提供模型适配或真实任务收益的证明。

## 3. 最小原 rank 与固定策略

当 γ>0，分别选择每个 child 最大值中的最小原 rank；在 child 质量为零时所有 child 值都为零，应选择 rank 0。两者组合得到观察动作中最小最优 rank。若观察值与某个终端值相等，终端 rank<A，而所有观察 rank≥A，故应保留最小最优终端动作。源码只在严格更大时以观察替换终端，符合此规则。

γ=0 时不能先选 child 各自的最优动作，再拼其 rank。观察值与 child 完全无关；若观察优于全部终端，它的最小原 rank 必须为 A，即 child(0,0)。源码显式执行这一分支，不递归。

选中的原 rank 还可作为固定 contingent policy 的紧凑描述：rank<A 表示终端；否则对 rank−A 以原 R_(h−1) 作 divmod，解出原 minus/plus child。实际回合沿观察符号选择该 child，并将阶段设为 ordinary。这是解码已选策略，不是每次观察后重新规划。新代码尚未因此自动获得现有 owner 或 HIA 的执行资格。

### 最小反例一：γ=0 时，严格 dominated child 仍影响原 rank

取 A=2、u_0=(-1,-1)、u_1=(-1/2,-1/2)、c=0、γ=0、h=1。可选任意合法 interior sensor，例如 p=3/4。child 1 严格优于 child 0；但父观察策略的值一律为 0，均优于终端。完整表选 rank 2，即 child(0,0)。若备份前只保留“精确更优”的 child 1，得到的观察 rank 是 5。值不变，原策略和平局语义已变。所有这些目标参数都是现有 F32 profile 可表达的合法数值。

### 最小反例二：零概率分支

取同一 u_0、u_1，c=0、γ=1/2、h=1，形式边界 p=1、genesis m=(1,0)。minus 分支质量为零，plus 分支应选 child 1；观察值为 −1/4，优于最佳终端 −1/2。完整最小观察 rank 是 3，即 child(0,1)。若删去 child 0，则只能返回 rank 5。此例是零概率的数学边界；p=1 和零质量不是当前严格 interior-emission、positive-mass 原生状态域，不能拿来声称已覆盖其 ABI。

## 4. 备份前剪 child 的充分条件

### 4.1 全局精确价值保持

若 α_j≥α_i 逐坐标，则对任意非负质量 x，α_j·x≥α_i·x。仅为保留全局最优值，可以用 j 替代 i；child 根动作是否相同不是此数值不等式的前提，因为它们在父层都位于同一个“观察”动作的后继分支内。

但保留原 rank 需要更强条件。对一个具体待备份的 phase/y，先定义 pulled-back 行 v_i=γ(G_y^phase)^Tα_i。若 v_j≥v_i 逐坐标，且 j<i 或 min_s(v_j[s]−v_i[s])>0，则可安全删除此分支中的 i：任意父 belief 下，要么替代后严格更优，要么值相等但原 child index 更小，进而父原 rank 更小。保留行仍按原 index 排序，并保留所有原 descriptor。

这个条件在 pullback 后检查，自动拒绝“γ=0 仍用较高 index 严格 child 优势”以及“零概率分支上较高 index 替代”的错误。零权分支可以直接保留原 index 0 作为平局代表。

对同一个 depth/phase/observation 的固定 pulled-back 集合，该关系的覆盖图无环：含严格正最小间隔的环会要求所有坐标绕环严格增大，其余边则严格减少原 index。每条删除链最终必须指向实际保留的行，并可再次直接检查最终覆盖见证；不能同时删除互相声称覆盖的全部等值行。

在现有严格 interior 发射且 γ>0 的域，如果 α_j−α_i≥m·1、m>0，则每个分支的列质量至少为 e_min>0，故 pulled-back 差至少 γ e_min m·1。此时严格 child 优势可传递到父层。γ=0 不满足该推论的前提。

更一般的包络剪枝可要求：对每个允许的质量 x，被删 i 的值都由保留集合覆盖；等值时必须有更早原 rank 的保留赢家。该条件可以允许随 x 改变的覆盖行，通常强于单个坐标支配，但必须实际证明覆盖，而不能只在少量查询 belief 上验证。

### 4.2 必须保持的不变量

1. 每个保留向量仍是原固定模型、原目标和原 contingent policy 的精确有理值，不给另一策略换名字。
2. 保存原完整 rank、原 child rank 和阶段，绝不以紧索引替代原索引；后继一律 ordinary。
3. 对每个被删除 child 的相关质量域，证明值覆盖和等值时的原 rank 覆盖。
4. 最终保留集合的 max-envelope 与目标语义对应；域如果只覆盖可达 belief，必须单独证明可达域，不能未经论证扩展成整个 simplex。
5. 涉及量化时另外证明量化后的目标性质，不能由精确包络保持直接继承。

### 4.3 同 root-action 区间保持与跨 child 价值保持不同

已发布删行定理比较的是存储 F32 行及其 δ、span、投影误差范围，在同 root action 内保持评分中心、上下包络、最早原 index、regret 和 action-stability。备份前的精确 child 剪枝只需保持未来的全局最优值，因此可以涉及不同 child root action；它不自动保持每个 child action 的独立竞争区间。

最简单的差别是终端行 α_0=(0,0)、α_1=(1,1)。删除 action 0 不改变全局最优值 1，却删除了原 action 0 的值/区间 0，不能再声称原有逐动作比较对象相同。在质量 Bellman 查询中仍显式计算每个终端动作，观察动作的精确最优值由 child 递归给出；这可以保持精确每动作价值，但不是旧量化区间输出的逐字节等价。

## 5. F32 与投影误差：不能继承旧 winner

现有 `compile_head` 的 `normal` 保留的是精确 Fraction 表；各层 F32 数组是从完整精确行另行输出，并未把 child F32 再代入下一层。δ 是每行精确值与实际存储字之间的最大坐标误差。因此，如果新的编译器仍保留精确中间行，只在输出时量化，则保留策略的 F32 字和 δ 可以逐字节复现；被删策略的旧评分效果仍须另证。

存在三种不同查询：

1. 精确 α 对精确整数 belief m/M；
2. 存储 F32 α 对同一个精确 belief；
3. 存储 F32 α 对经 Q30 floor 后按实际质量归一的 q。

新 mass 递归针对第一种；现有原生 query 属于第三种。权重量化和 belief 投影是两个独立差别。

### 合法 F32 objective 产生的最小 winner 反例

h=0，两动作的 utility 均为 (1/2,1/2)，action cost 分别为 2^-26 与 0。所有输入基因都可精确表示为 F32。精确终端行分别为 (1/2−2^-26,1/2−2^-26) 与 (1/2,1/2)，精确最优为 action 1。

1/2 下方相邻 binary32 为 1/2−2^-25；前一行恰在中点，round-to-nearest-even 存成 1/2。两行存储后相同，旧最小 index 规则选择 action 0。取 m=(1,1) 时 Q30 投影无误差，所以该差别完全由 alpha 量化造成。它说明严格精确支配也可能被舍入成旧评分平局。根保留结果中的 Math.fround 边界与这一构造的数值一致；本审阅没有重新执行该边界。

### 若未来在 F32 child 上递归，误差需传播

令 child 的坐标误差分别不超过 δ_-、δ_+，父局部量化误差为 η。对每个旧状态 s，令 ρ_y(s)=Σ_t G_y[t,s]，则

δ_parent ≤ η + γ max_s[ρ_-(s)δ_-+ρ_+(s)δ_+] ≤ η+γ max(δ_-,δ_+)。

这里 Σ_yρ_y(s)=1，不能遗漏 discount 或把分支概率当成 1。若各层统一局部上界为 η、初层也有 η，则 e_h≤η Σ_(t=0)^h γ^t；γ=1 时为 (h+1)η。实际 η 应按实际输出字计算，不能无视系数幅度变化而固定假定一个绝对 ULP。旧实现还经过 Fraction→F64→F32，正确的包围对象是最终实际 F32 字。

若另有归一化 belief 的 L1 误差 ε，则每行值的误差可用 δ_i+span(αhat_i) ε/2 包围。若要维持旧 F32 评分视图的全部中心/区间/原 winner，应在最终存储行上再次满足已发布的同动作删行条件，或给出等强的组合证明。单独的精确 child 支配不够。

## 6. 质量递归的上界提前停止

令 B_0=max_(a,s)u_a[s]，B_h=max{B_0,−c+γB_(h−1)}。归纳得到对所有非负 m：F_h(m)≤M B_h。证明中的观察分支使用 Σ_y sum(n_y)=C M，因此即便 B_0 为负，乘以各分支非负质量后求和仍成立。

在具体查询节点，若当前最佳终端值 T(m)≥M(−c+γB_(h−1))，则任何观察策略都不能超过该终端。等号时终端原 rank 更小，因此可以立即返回而不展开 child。此剪枝与固定输入的精确完整 alpha 语义一致，不需要改变模型参数或搜索任务样本。

## 7. 复杂度与没有证明的部分

二观察、深度 h 的未剪查询树最多 2^(h+1)−1 个 visit 节点和 2^(h+1)−2 次 child 质量更新。状态为 N=2K 的分块二状态模型时，一次质量更新为 O(N) 个整数乘加；一般稠密转移是 O(N²)。每节点终端比较需 O(AN) 个算术操作。DFS 可避免同时保留整棵质量树。

这是节点/算术操作计数，不是完整 bit-complexity。Q16 质量位宽随深度每步最多增加约 32 bits；有理分子/分母和 gcd 亦有成本。原 R_h 的 log2 为 Θ(2^h log A)，所以一个原 rank 本身可能需要 Θ(2^h log A) bits，不能把 rank 乘法当常数操作。当前 V8 实现严格限制 K=1、A=2、h≤3，并未实证或准入任意长 h。

对一个查询 belief，质量递归消除了必须先存全部 R_h 条 policy alpha 的要求，但观察树仍有指数上界。对子树做精确支配、包络或上界剪枝可以减少实际工作；没有证明它们对所有任务保证多项式大小。

一般 alpha 几何本身也不给出统一行数上界：取任意有限不同有理 t_j∈[0,1]，α_j=(t_j,1−t_j²)。在 belief b_j=(2t_j,1)/(1+2t_j) 上，α_j 相比任意 α_i 的优势为 (t_i−t_j)²/(1+2t_j)>0。故每行都可暴露为唯一赢家，不能普遍只保留固定数量的行。这是一般有理 alpha 集的反例，不声称该任意集合已由本仓库某个冻结 HCSN 参数实际生成。

新路线仍需单独处理查询预算、最大位宽、持久化 policy/rank、真实执行费用及生产 outcome。现有 2,047-row / 128-column / Q24 / 有界系数 HIA ABI、旧 NDUHead 全表语义准入和旧 owner 不会因本证明自动支持新递归 runtime。

## 8. 静态代码与保留记录复核

core 的 Q16 两状态转移/发射、首观察 clock、cost 缩放、γ=0 分支、零质量 rank、严格大于更新、原 R 组合 rank 和上界停止均与上述证明一致。独立 reference 直接展开完整 alpha pullback 与 minus-outer/plus-inner descriptor，没有调用 mass recursion；共享的是基础有理算术 helpers，因此这一有限资格不是两个完全独立算术库的交叉验证。

保留协议固定六模型、五质量、两个 phase、h=0..3。只读核对确认：240 个 query 键恰好完整且无重复，48 张表共 17,904 行，全部原 rank→policy/child 描述正确；每条普通与上界剪枝记录的 value/rank/action/children 都等于保留 reference。逐记录 counters 求和复现普通 1,276 nodes / 1,036 mass kernels，剪枝 656 / 416，upper stops 112、普通零质量返回 60、零折扣 shortcut 30。

原 run 记录了每变体 240 次查询、89,520 次 reference 点积、7 项手算及 8 项拒绝；评价 wall 263 ms 只属于该 V8 有限 run，不是端到端或 HIA 性能基准。formal deterministic sensor、零质量状态的记录与实际严格 ABI 域分别标记。保留结果的 native/GPU/natural samples 均为 0。

本轮独立核对没有重跑 89,520 个点积、没有调用任一求解器，也没有重新执行手算 fixtures。结果保存在配套 `RETAINED_CHECKS.json`；本报告的解析证明与反例是固定对象上的数学论证，不是新科学样本。

