# 根层 variance：原 P21 上的有限精确下界与分段约束

状态：纯理论和后继菜单提案；没有计算新案例、LP、R、inverse 或模型，没有修改已冻结的 1920 包。该包 ROOT 实际正常完成后，64 个 inner ν 全正，但解析 D 约 0.0000116636，只解释了很小一部分现存差距。以下不预报根层一定能得到正下界，也不把局部风险削减当作共享表示松弛的闭合。

## 1. 必须约束真正的 child NDU

保留原 P 的 360 occupancies、232 E、2112 F、32κ、固定 catalog/public groups。真实共享策略是 P 的子集。对 context c，根值向量为 v_0=φ_STOP、v_G=Y_G（七个 public groups），权重 w_0=q_STOP、w_G=W_G=sum_{n∈G}r_n。

这里 Y_G 是原 public conditional mixture 的完整 NDU：

h(Y_G)=μ_G−α Var_G(φ)，h(y)=ay+by³，
a=9/8，b=1/64，α=1/4。

任意局部候选 variance、LP 的任意辅助 z、节点均值，都不能替代真正 Y_G 来推全 P 上的根风险下界。

原 ratio21 和 p=(16q−1)/11 已蕴含 p_i>=1/85、q_i>=6/85。证明是 1=sum_j p_j<=p_i+4×21p_i=85p_i。故每个 physical reach r_n>=3/85，所有根权重严格正。它是原 P 的推论，不是新增阈值；已冻结 1920 包仍按原 1/32 reach 常数保留。

## 2. 真正 Y_G 的统一有理区间

### 节点均值和完整 mixture

节点 mean 对 p 仿射，min/max 都在原 30 顶点取得。1920 包保存了每个顶点的 mean，因此可直接从原件归约出 μ_n^-、μ_n^+，无需重跑叶模型或重取 variance。

令 μ_G^-=min_{n∈G}μ_n^-、μ_G^+=max_{n∈G}μ_n^+、ν_G=min_{n∈G}ν_n。真实 group 是按 r_n/W_G 加权的节点 law，全方差公式给

μ_G∈[μ_G^-,μ_G^+]，Var_G>=sum_n(r_n/W_G)ν_n>=ν_G。

这明确允许组内不同物理节点的均值方差；没有把 merged group 当成一个节点。放宽未知 mixture 权重只使统一区间更宽，方向安全。

### 支持给完整 mixture 的 variance 上界

令 ℓ_G、u_G 为 group 原 Q32 payoff 的 min/max。由 E[(φ−ℓ_G)(u_G−φ)]>=0，得到

Var_G <= (u_G−μ_G)(μ_G−ℓ_G).

这包含节点内和节点间 variance。只把节点内 variance 加起来不能作为 group variance 上界。

设 f_G(m)=m−α(u_G−m)(m−ℓ_G)。在原 [0,1] 域，

f_G'(m)=1−α(u_G+ℓ_G)+2αm>=1−2α>0。

因此 X_G=h(Y_G) 有统一有理区间：

x_G^-=f_G(μ_G^-)，x_G^+=μ_G^+−αν_G，
0<=x_G^-<=X_G<=x_G^+<=1。

### 固定闭式 inverse 包围，不作迭代

对 x∈[0,1]，定义纯有理式

L(x)=x/(a+b(x/a)^2)，U(x)=x/(a+bL(x)^2)。

若 y=h^{-1}(x)，y<=x/a；从 x=y(a+by²) 得 y>=L(x)，再以 y>=L(x) 代入得 y<=U(x)。故

I_G^raw=[L(x_G^-),U(x_G^+)]

覆盖整个 P 上真实 Y_G。0 输入直接给0。为控制后继分段二次式的分母，固定以2^-64格点向外包围：I_G=[floor(2^64 L(x_G^-))/2^64, ceil(2^64 U(x_G^+))/2^64]。这是精确整数取整，各端点最多额外扩宽2^-64，不是binary64。后文的准确box minimum专指这个已固定向外包围的box。有限有理公式及112次端点取整都必须计入后继菜单，不能称为已经执行的新R验算。

## 3. 根 P21 × interval box 的准确最小 variance

根 weights w(q) 按原 physical parent/reach/public grouping 线性构造。定义

ρ_c=min_{q∈Q21, v_G∈I_G} Var_{w(q)}(φ_STOP,v_1,...,v_7)。

Q21 是原 latent P21 经 q=(1+11p)/16 的像。这个 interval box 是下界外松弛，绝不宣称其每个组合都能由共享头实现。真实 (q,Y) 被包含，因此真实 Var_root,c>=ρ_c。

### 命题 A：只需原 30 个根顶点

固定 v 时，Var_{w(q)}(v)=sum_i w_i(q)v_i²−(sum_i w_i(q)v_i)² 对 q 凹。以顶点凸组合展开，任意 q 的值不低于某一顶点值。因此

ρ_c=min_{H=1,...,30} min_{v_G∈I_G} Var_{w(q^H)}(v)。

交换的是两个完整 minimum；没有把不同 child 的最大值拼成可实现策略。原 alias/shared-root 等非矩形限制留在 P 中，额外 box 仅给一个更宽集合上的风险下界。

### 命题 B：每根顶点只需 15 个有理二次 cell

Var_w(v)=min_m sum_i w_i(v_i−m)²。交换两层 minimum 并逐坐标投影，得到

min_{v_G∈I_G} Var_w(v)
=min_{m∈[0,1]} F_w(m)，

F_w(m)=w_0(φ_STOP−m)²+sum_G w_G dist(m,I_G)²。

w_0>0 使 F_w 严格凸。它只在 14 个 child 区间端点改变二次式。加入0和1，将16端点排序且保留重复项，形成固定15个闭区间；零宽区间也计算。

以 cell 中点决定 active endpoints：STOP 始终 active；低于 I_G 用下端点，高于 I_G 用上端点，位于区间内该项为0。若 active 权重和 A>0、加权端点和 B，则 cell 的无约束极小点为 B/A，再裁剪到该闭区间。所有操作均为有理。连续性保证闭端点同样有效；零宽 cell 只评价一个点。

15 cells 完整覆盖 [0,1]，故全部精确 minimum 就是最优值。对每个根顶点获胜 cell 还可验证

v_G=projection_{I_G}(m)，m=sum_i w_i v_i，
F_w(m)=sum_{i<j}w_iw_j(v_i−v_j)²。

非获胜 cell 的裁剪点不必满足 m 为该 v 的均值，不能错误地要求15个点全满足这个恒等式。

### 严格正性条件及反例

所有 weights 严格正、可行集紧，所以

ρ_c>0 当且仅当 φ_STOP 不属于全部七个 I_G 的交集。

若七个 I_G 均含 φ_STOP，box 允许所有值恰相等，准确下界就是0，必须如实报告。0不证明真实共享策略可做到 variance=0，只说明这些区间不足以排除它。

满支持本身不能推出根方差正：一般反例是选 r 使 h(r)<=1，根 φ_STOP=r、各 child 恒定终端 payoff=h(r)，则各 child NDU 都是 r，根 variance=0。即使实际每个 inner ν>0，也不能由这一事实单独排除某个策略令全部 child NDU 等于根 STOP。单一候选 variance 更不构成全局下界。

## 4. 与 B0−D 的组合不重复扣风险

V^0 为原 variance-free 两层目标，V^ν 只在 inner 保留 floor、去掉 root variance。已冻结证明在同一整个 P 上给 V^0−V^ν>=D_inner。

令 M_true=w_0φ_STOP+sum W_GY_G，M_ν 使用 floor-relaxed y_G^ν。Y_G<=y_G^ν 给 M_true<=M_ν。原根值为 g(M_true−αVar_root)，V_c^ν=g(M_ν)。两个输入都在[0,1]，g'>=64/75，因此逐点

V_c^ν−U_c >= (64/75)αVar_root,c >= (64/75)αρ_c。

使用原 context 权重1/8：

D_root=(2/75)sum_{c=0}^7ρ_c，
J_original^*<=B0−D_inner−D_root。

B0 必须仍是覆盖同一 P 上 sup V^0 的 raw tangent upper。如果换另一个 bound，必须先证明它覆盖 sup V^ν，才可扣 D_root；不能从已经含 root variance 的任意上界再扣一次。没有新增 inverse 网格误差项。ρ=0 时不虚报改善。

范围仍是 fixed catalog、box4 exact-real shared class；不覆盖 Hamilton16 执行类，不闭合 F32 部署，不证明 global optimum。implicit 的 Y_G 区间不能套给另外两个 profile。

## 5. box floor 为零时仍有效的分段 root 约束

本节只给必要约束，不在本件启动 LP 或 branch。

原 z_G 是 weighted child value，M=w_0φ_STOP+sum z_G；真实二阶矩为 Q2=w_0φ_STOP²+sum z_G²/W_G。任意有理 t 的 perspective 切线给

z_G²/W_G >= 2t z_G−t²W_G。

引入 e_G 并加 e_G>=2t z_G−t²W_G，真实点取 e_G=W_GY_G² 总可行。若当前 branch 确实限定 M∈[L_M,U_M]，则

M²<=(L_M+U_M)M−L_MU_M。

因此真实 variance 下界为
V_lower=w_0φ_STOP²+sum e_G−(L_M+U_M)M+L_MU_M。

与根 inverse 的 s 切线组合，得到

(a+3bs²)U_c
<= (1+α(L_M+U_M))M
   −α(w_0φ_STOP²+sum e_G)
   −αL_MU_M+2bs³。

常数是 −αL_MU_M，不能写反号。还须保留非负或已证ρ对应的 root cut，避免负 V_lower 让这族约束变弱。真实 z、e、U 的可行嵌入需逐项证明，不能由任意 LP z 推断真实 continuation。

全域 [L_M,U_M] 可由 I_G 和原根 P21 的30顶点，对 root mean 线性上下界作min/max得到。若进一步细分，所有子区间须覆盖原区间；不同 context 必须联合 branch，并在每个 branch 保留原E/F/alias/shared-root。不能把所有局部 chord 同时加入一个LP：它在对应区间外失效。也不能只选有利cell，或拼接独立child/context最优而忽略共享参数。

value grid K 的 perspective 下切线误差逐group<=W_G/(4K²)。mean cell宽h的square chord误差<=h²/4，合计root variance下包围误差<=1/(4K²)+h²/4。这只针对固定(u,z)这一层近似，不是原global gap，不包含共享表示、inner floor或dual次优。K^8最坏联合cell数说明直接全枚举成本高；branch-and-bound若限时，必须保留全部尚未闭合branch的upper。

## 6. 固定后继数值菜单提案

暂不启动。若 ROOT 选择实施根floor，建议唯一下一次菜单为命题A/B的finite exact root minimum。固定context0..7、mask1..30、cell0..14，不按结果筛掉zero floor context。

| 工作 | 固定数量 |
|---|---:|
| 原1920保存means的节点min/max归约 | 64×2 |
| 真实public mixture的cubic输入区间 | 56 |
| 输出child NDU区间端点 | 112 |
| L公式调用，含U内部L | 112 |
| U公式调用 | 56 |
| 向外2^-64端点整数取整 | 112 |
| 原P21根顶点law | 240 |
| 完整15cell有理二次最小化 | 3600 |
| 每顶点最终均值/两两variance恒等式 | 240 |
| context root floors | 8 |
| 三profile×三real lower gap联接 | 9 |
| 新LP、R evaluator、inverse bisection、模型、训练 | 0 |

保存全部3600cell、全部240顶点结果和全部argmin ties；不能只保存有利数值。可固定按8个context拆分cell文件，每份450cases，以守住原单文件1MiB；总产物4MiB、25CPU/40wall、512MiB仍需在代码冻结时给出实际有限序列化设计。共同dyadic端点使根顶点权重/投影方程的分母受控，避免把多个复杂有理inverse包围的分母盲目相乘。

该菜单得到的是interval-box外松弛的准确minimum，作为原P/共享类的必要风险下界。若它为零，不能报告root variance闭合，也不应继续只细化极小的局部风险或切线误差。现有差距的主因仍需检视全72节点共享头耦合与表示外松弛；本件不将这一结构性工作替换为局部风险枚举。
