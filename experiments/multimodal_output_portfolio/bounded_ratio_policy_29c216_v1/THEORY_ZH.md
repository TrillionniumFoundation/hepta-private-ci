# 有界 logits 与共享观测下的固定输出 NDU 控制

## 0. 这次补上的接口

本片在已审 `root_ndu_fixed_output_lp_v1` 的固定表 LP 上加入行内概率 ratio 门，保留四个全局质量约束，并给出可执行的完整有限求解器。另实现“相同可见特征必须用同一策略”的精确合并，缩小自由行策略与真实共享 actor 之间的一项差距。它没有修改生成器、旧 GC、费用、目标、raw-log 语义或已完成资格。

所有新函数仍 SOURCE_ONLY。以下算术例是未来固定资格的解析预声明，不是已经得到的候选结果。没有运行 exp/log、LP、模型、native、FD、H 或读取新目标。

实际来源为 `visible_modal_critic.py` 的 22×5+5=115 词共享 critic：features 为已有 readout16、missing4、预算2；权重和 bias 在 [-4,4]。预测 `m=L+S sigmoid(FΘ)`，源码 L=-.35、S=1.35；`soft_policy` 用 `0<alpha<=4` 对允许动作作 softmax。alpha 是 actor 的 inverse_temperature，不能与效用 eta 混为一个可随意改变的参数。原 GC NDU/费用与 event law 另由其源码固定。

此处定义理想实数/调用者已包围的策略问题。若 L、S、alpha 采用实际 F64 词的精确实数解释，以下公式也用同一解释；原 F64 sigmoid/乘加/exp/log 的舍入或饱和不自动继承这些实数等式。实际 adopted owner 仍要独立检查。

## 1. 有界 logits 的精确概率域

固定一行允许支持 k 个动作，k≤5，不允许在该子问题中增删支持。令

\[
K_k(R)=\{p\ge0:\ \sum_a p_a=1,\ p_a\le Rp_b\ (a\ne b)\},\qquad 1\le R<\infty.
\]

有限 R 强制所有 p_a>0。softmax 的 logit span≤B 当且仅当输出属于 K_k(e^B)：正向由 p_a/p_b=e^{ell_a-ell_b}，反向可取 ell_a=log p_a 再加任意共同行偏移。绝对区间 ell∈[l,u]、u−l=B 也等价于这一自由 logit 域，因为可把 min ell 平移到 l。

这只等价于独立自由 logits；不等价于有共享参数和 sigmoid 的原 critic。该 critic 的实数输出先给 `logit span < alpha*S`。若一行增广特征为 f，参数 box 还给 raw 值绝对上界 `M=4||f||_1`，进一步有 span≤alpha*S*(sigmoid(M)−sigmoid(−M))。有限 raw 的开区间、浮点饱和及参数共享都要另行处理。当前库不调用 sigmoid/exp 生成 R，也不凭最大包络声称每个内部策略可实现。

源码接收精确有理 R∈[1,65536]。若实际允许的 cap 为 R_real，采用已证明 R_L≤R_real 的内问题才能保证 ratio 可行；R_U≥R_real 可作松弛界。不能将一个浮点 exp 直接当严格 cap，或将 R_U 的解当作真实可行策略。

## 2. 保留原四质量门的 LP

沿固定输出定义 x_ia=w_i p_ia，w_i>0、Σw_i=1。保持原位置上的固定费用：动作净 continuation 含原终端/C0/current/dynamic 项，行外 c_i 留在输入行指数系数中。令 A_ia=e^{-eta(u_ia-c_i)}，B_iam=Σ_s r_ias e^{-eta q_iasm}，d_m=e^{-eta h_m}，eta>0。

精确问题为

\[
\min_x A\cdot x:\quad \sum_a x_{ia}=w_i,\quad x\ge0,\quad
x_{ia}\le R_i x_{ib},\quad B_m\cdot x\le d_m\ (m\le4).
\]

J=−log(A·x)/eta，四个 H_m=−log(B_m·x)/eta。J 使用净值，H 使用原声明的 gross quality；不从旧 scalar joint 分数反推四模态质量。全部 A/B/law/fees 在本次优化中固定，同温度条件与原 LP 完全相同。

最多两行五动作时，显式 ratio 不等式增至 40 个，另有四质量、十非负和两个行等式。不能继续使用旧 `C(14,8)=3003` 的求解预算。下面的面枚举利用特殊结构；没有删 ratio 或质量门。

## 3. 行内多面体的全部面

R=1 或 k=1 时唯一点为 uniform，先消去这一固定行。以下设 R>1、k≥2。任何 active ratio `p_a=Rp_b` 都迫使 a 取全行最大值、b 取全行最小值。否则其他 pair inequality 会被违反。因此每个 proper face 由非空且不交的 high 集 U、low 集 L、其余 middle 集 M 表示：

\[
p_U=Rt,\quad p_L=t,\quad t=(1-\sum_{j\in M}p_j)/(R|U|+|L|).
\]

middle 处于 [t,Rt]，relative interior 取严格不等式；面维数就是 |M|。反之，任意这样的 U/L/M 都有非空 relative interior，例如令所有 middle 为 `(R+1)t/2` 后归一。full polytope 的维数为 k−1，另列一面。

源码 `row_faces` 只参数化这些面的仿射包；初始 affine base 不必在面内。解出交点后，`feasible` 再检查全部原 ratio、非负、行和和质量约束，因此没有把 middle 的界漏掉。

k=5 的维数 0/1/2/3/4 面数分别是 30/70/60/20/1。一般 proper d 面数为 `C(k,d)*(2^(k-d)-2)`；full 面单列。各面由 high/low/middle 只生成一次。

## 4. 四个全局切面的完整有限求解

令 P 为最多两行 K_k(R_i) 的积，外加 g≤4 个质量半空间。交后任一顶点 v 在 P 中有唯一最小面 F，v 位于其 relative interior。若 dim F=D>g，或 active 质量法向在 F 上的 rank<D，就存在非零切向量在所有 active 质量行上为零；足够小的正反扰动仍在 F 且满足其余严格约束，与顶点矛盾。因此 D≤g 且可选 D 个独立 active 质量行唯一解出 v。

算法枚举所有乘积面，跳过 D>g，再枚举 D 个质量行，只解 D×D 系统。完整性来自上述顶点论证。每个解仍核原始可行性；奇异组跳过，退化重复点允许。可行域是 compact，非空必有顶点，所以完整枚举无可行点时可报告 INFEASIBLE。

最坏两行 k=5、g=4 的 D=0..4 乘积面数为 900、4200、8500、9600、6460。加权 `Σ_D count_D*C(4,D)=113560`，每个系统维数≤4。这是新的明确上界，不是预报实际时间。

这里只保留当前最优点和有限计数，不保存所有临时内部候选。公共 API 的输入、完整返回和组结果全部由资格 journal 保存；Fraction 消元和面循环是内部算术，不伪称每一步都有单独 durable 回执。

## 5. 最优点的可独立核对偶

最优点上 R>1 的 active ratio 仅在 high/low 之间，最多 `floor(k^2/4)`，五动作每行≤6。两行最多 12 个，再加四质量 active 行，至多16。R=1/单动作行是固定 uniform，不作为带退化 ratio 的变量行；它们的目标和质量贡献先精确扣入常数。

在剩余 n 个变量、r 个行等式上，从 active 原不等式选 n−r 行，最多 `C(16,8)=12870` 个完整基。用继承的 exact `linear_solve` 解 `M^T mu=-A`；等式乘子自由，不等式乘子非负。下界为 `fixed_cost−mu·rhs`。与 primal 相等才返回 OPTIMAL；无这种对偶则 ArithmeticError，不凭“目前最小”发布最优。

存在性由最优点法向锥和有限维锥的独立支撑表示给出：可把 objective 的负方向写成 active 不等式非负组合加等式法向，选独立支撑并以零乘子扩展到满秩活动基。源码搜索全集包含它。

`verify_solution` 不再优化：从原问题重建 active 行、核 x/ratio/quality、恢复 π、核符号与 stationarity，再核原始/对偶值相等。返回树拒绝 float 和超界对象，故不会把证据里的浮点近似暗中作 exact Fraction。该 reader 证明 supplied LP 的最优，不证明用户提供的 A/B 区间来自真实模型。

## 6. 带 ratio 不确定性的包含界

若 A_L≤A≤A_U、B_L≤B≤B_U、d_L≤d≤d_U、1≤R_L≤R_real≤R_U，则用 `(A_L,B_L,d_U,R_U)` 得 P−，用 `(A_U,B_U,d_L,R_L)` 得 P+，仍有 `P+ ⊆ P_real ⊆ P−`。

若二者可行，L=opt(P−)，x+=argmin P+，U=A_U·x+，则 `0<L≤opt_real≤A·x+≤U`，效用差距≤log(U/L)/eta。源码只返回有理 L/U/ratio，不执行 log，不生成上游区间。P+ 不可行仍是 unresolved；P− 不可行才排除真实可行性。若实际 actor 的共享结构进一步缩小域，该界首先是 ratio 域中的界，不能自动当共享 θ 的可实现改进。

原 LP 正文第5节的不可行例必须由质量系数 B 的不确定造成；仅 A 的区间不确定不改变可行性。本次读取的当前正文已明确这一点。没有改动原 solver 或重跑旧14案。

## 7. 共享 actor：一项已实现的必要限制

实际确定性 critic 在相同 owner、相同允许支持和相同全部可见 features 上只能输出相同 π。`collapse_identical_features` 把 exact 相同的行合并：组权重 w_G=Σ_i w_i，A_Ga=Σ_i w_i A_ia/w_G，B_Gam 同样加权，R_G=min_i R_i；质量阈值不变。按同一组策略还原原行后，全部指数目标和全局质量门严格相等。

合并只证明 supplied features 的必要约束，不能证明这些特征是 Hepta 完整状态或任务充分统计，也不证明不相等的行可由115词实现。真实 binding 仍须固定 feature 原字、frame、budget、mask 与 owner。

**严格反例。** 两行权重各1/2，完全相同可见特征，两动作成本分别 `(1,2)` 与 `(2,1)`，R=2，四质量门均为不限制的 B=1、d=1。自由行 oracle 分别取 `(2/3,1/3)` 与 `(1/3,2/3)`，成本4/3。共享观测强制同一个 π，此时成本恒为3/2。因此 oracle 与任何该观测 actor 的效用差严格为 `log(9/8)/eta>0`。这不是实际 B2 已测 alias；它是固定有理资格中可核的必要性反例。

## 8. 更强的共享参数实现条件

设增广特征矩阵 F 有 n 行、23 列。给定严格正策略 π，原 sigmoid actor 可实现它，当且仅当存在行偏移 t_i 和 box 内 Θ，使

\[
m_{ia}=(\log\pi_{ia}+t_i)/\alpha\in(L,L+S),\quad
Z_{ia}=\operatorname{logit}((m_{ia}-L)/S),\quad F\Theta=Z,\quad |\Theta|\le4.
\]

这是同一点的实数等价式，不是已经实现的求解器。若 F 满行秩、每行 logit span<alpha*S，可先选择内部 m。再取一个右逆 K，若特定构造 Θ=KZ 实际满足 box，则给出充分实现性证明。满行秩本身不保证 box；一个右逆失败也不排除别的 nullspace 解。

这给下一实际实现一个具体出口：严格包围 log/logit 后，对每个动作核共享线性系统和 box，或用预声明拟合生成一个真实 owner，再读回其实际策略并做端点验收。当前源码仅实现第7节 exact alias 合并，没有冒称已实现这一 nonlinear 行偏移可行性问题。

## 9. 从节点改进到递归全局改进

固定有限预算 DAG 的真实状态、允许支持、事件 law、偏好系数与费用位置。每节点固定策略算子 T_s^π 是对 child continuation 的单调映射，且两策略全部可达值位于同一个已经证明的域；每条 continuation 严格减少剩余预算。terminal 和 Stop 定义固定。若实际采用 π′ 在**每个**决策状态满足

\[
T_s^{\pi'_s}(V^\pi_{children})\ge V_s^\pi,
\]

则按预算反向归纳，`V^{π′}≥V^π`。证：子节点已不降，经 T_s^{π′} 的单调性后不小于其作用于旧 children 的值，再用本地门即可。若某处严格增加，而且根到它的采用策略/事件 law 及各 C0 child 敏感度均严格正，则严格性传到根；仅正路由概率而 C0 某敏感度为零不足以推出严格根增益。

四质量过程也可各自使用同一实际路径 law 的单调 normalized CE。若每节点另外满足四个相应旧 continuation 的 H 门，则同样得到根四质量不降。这里只对目标确实要求的质量约束作保证，不说质量下限是 NDU 普遍公理。

如果 `|Qhat−Q|≤epsilon`，固定 law 的 normalized CE 对 payoff 是1-Lipschitz，故相同本地表上的预测改进 g 至少给真实改进 `g−2epsilon`；实现策略的另一个值误差 delta 再扣一次。该门必须覆盖真实采用策略与全部必要状态，policy 不能在比较时随 V 再变化而仍套用固定 π 的单调性。全局 quality-only aggregate 门不自动提供这些逐节点条件。

即使没有统一 Jacobian/curvature 证明，仍可先提出任意策略/owner，再以独立严格端点包围检查 J_trial.lo>J_current.hi、需要时 H_trial.lo≥H_initial.hi，并核全部资源路径。这个路线不依赖本节先验误差门；也不因此获得全局训练收敛。

## 10. 只检查根旧表不足：严格反例

取 eta=4，child 两个 terminal 指数矩为1、1/16，旧/新 child 策略为 `(1/3,2/3)`、`(2/3,1/3)`，故矩分别3/8、11/16。根 continuation 用固定 `rho=1/20,kappa=A=0`、两个相同 child 值的 C0，即 value 乘 beta=20/21；费用均0。根 Stop 指数矩9/16，旧/新 root 策略为 `(2/3,1/3)`、`(1/3,2/3)`。所有非单点策略 ratio 为2。

旧 continuation 矩 `(3/8)^beta<1/2`：等价于 `(3/8)^20<(1/2)^21`，由 `(3/4)^20<1/2` 即得。新 continuation 矩 `(11/16)^beta>11/16`。因此根在旧表上偏向 continuation 的预测指数成本下降严格大于1/48；但真实新根矩大于31/48，旧根矩小于13/24，两者差严格大于5/48，真实 J 反而下降。

本例没有破坏 C0 单调性；失败是 child 同时采用了更坏策略，根单独检查的旧表不是全图准入。这是新的解析反例，不是旧 GC 数值结论。B08 只核其有理幂和界，不计算任何超越函数或 native C0。

## 11. 实现与剩余范围

返回的 ratio/quality 对偶也给出一个有条件的下一生成器接口。在唯一、稳定的满秩最优基、严格互补和系数可微的点，保持支持不变、变量行 R_i>1，已消去的 R=1 行不改变其 ratio，设 gamma_iab 是 ratio 行的非负乘子、lambda_m 是质量乘子、nu_i 是行和对偶，则最优指数成本 C* 的微分为

\[
dC^*=\sum_{ia}x_{ia}dA_{ia}+\sum_m\lambda_m(\sum_{ia}x_{ia}dB_{iam}-dd_m)
-\sum_{i,a,b}\gamma_{iab}x_{ib}dR_i+\sum_i\nu_i dw_i.
\]

固定 eta 时 `dJ*=−dC*/(eta*C*)`。权重、ratio与质量阈值固定时相应项为0。这里等式乘子代码存的是 alpha=−nu；不能把符号再翻错。退化或活动面切换不使用这个普通微分式，需方向导数；本片没有实现该敏感度函数。A/B 若来自真实 hard codec 的 changing-generator 输出也未满足可微前提，不能用 LP envelope 代替缺失的 hard 梯度。外部 eta/效用标定仍固定，不通过可学习偏好自增来冒作生成收益。

已实现：完整 ratio-face LP、原不等式对偶及独立 witness 验证、ratio/质量/成本区间的包含组合、exact 同观测合并和还原、固定九组有界纯代数入口。未实现：真实 A/B 的区间生成、共享 sigmoid 行偏移拟合、在线未知质量估计、实际 sampler、生成器/encoder 更新、硬 codec 的 changing-generator 梯度或全图首次准入。

实际下一步可以先用已保存且准入的 GC 端点定义得到严格 A/B，比较自由表、ratio 表、同观测表与真实共享 actor；若提出新 owner，重新读实际策略和端点。所有目标曝光与来源必须明示。固定支持的概率优化是动作彩票控制；同时计算四模态的 gain/rate/动力学控制是另一个 profile，不能借本 LP 宣称已实现。
