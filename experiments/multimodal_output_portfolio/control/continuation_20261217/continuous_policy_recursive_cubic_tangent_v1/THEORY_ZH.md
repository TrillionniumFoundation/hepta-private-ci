# 固定 catalog 的两层 cubic 切线上界：严格证明与一次执行合同

本包是新研究和静态实现准备；尚无本包的新 LP 结果。原 Phase II v2、精确前缀 v3、global upper 和 gap_link 结果不修改。已正常执行并独立验证的主 NDU 下界约为 0.6269311477944751，Jensen 上界约为 0.6452427158919136，严格最优性 gap 属于 [0, 0.01831156809743848]。小数只便于阅读，程序承接原件中的精确分数。

建议并已静态实现的下一步只有一条：保留两层 cubic 逆函数，去掉两层非负 variance 罚项作为上界外松弛，以固定 17 条有理切线包围每个逆函数，再用一次 LP 和逐列有理对偶检查争取降低全局上界。

## 1. 固定对象与尚未解决的范围

原研究类仍为固定 catalog、固定叶 payoff、原公开历史分组、原 32 条质量约束下的 box4 精确实数连续共享头。115 个原参数在当前全 mask 特征上的准确参数像最多 90 维，仍非凸。本包不把 occupancy 的必要条件当成共享头表示的充分条件，不覆盖全部 Hamilton16 执行类，不声称闭合 F32 或部署。

8 个 context 权重均为 1/8。各有 73 个叶，根 STOP 记为 0，其他叶按原公开历史分成 7 组。必须用原 public groups，不能用 actor feature groups 替代。保留原 360 个 occupancy 变量、232 个等式和 2112 个大于等于不等式；原全部 32 quality 行、flow、alias、feature alias、minmass、ratio21、共享根 Lipschitz 必要条件都保留。

局部递归为

\[
h(y)=ay+by^3=m-\alpha\operatorname{Var}(X),\qquad
a=1+\beta\Delta t,\quad b=c\Delta t.
\]

原 mean profile 的 alpha、beta、c 均为 0；recursive mean variance 为 alpha=1/4、beta=c=0；主 implicit profile 为 alpha=1/4、beta=1、c=1/8；dt 均为 1/8。主目标因此有 a=9/8、b=1/64。全局目标是 8 个根 NDU 的算术平均，不是三个 profile 的平均。

delta64、gamma、P15 和 v3 整段可行证据仍属于既有下界候选协议，本件不改动这些阈值，也不把它们额外加入全局上界 LP。否则上界覆盖的类会被缩小。

## 2. 命题一：variance-free 递归是有效上界

所有原叶 payoff 属于 [0,1]。若 m=E[X]，则 Var(X)<=m(1-m)，故原 alpha 下 m-alpha Var(X)>=0。h 在非负轴严格递增，逆函数 g=h^{-1} 存在且

\[
0\le R(X)\le g(m)\le m/a\le1.
\]

这在两层递归都成立。对 context c，记叶概率为 mu_i，原第 G 个 continuation 组的质量和一阶矩为

\[
W_G=\sum_{i\in G}\mu_i,\qquad
S_G=\sum_{i\in G}\mu_i\phi_i.
\]

W_G、S_G 都是原 occupancy 的有理线性式，0<=S_G<=W_G。定义

\[
z_G^0=W_G g(S_G/W_G),\qquad
V_c^0=g\left(\mu_0\phi_0+\sum_G z_G^0\right).
\]

W=0 时使用 perspective 的闭包 z=0；原固定类实际各组 reach 为正。由 g 单调及 inner 原值不超过 g(inner mean)，真实根值 U_c<=V_c^0。因此对原 occupancy 外包 P，

\[
J_{\rm shared}^*
\le V_*^0:=\max_{u\in P}\frac18\sum_c V_c^0(u).
\]

g 凹且递增，其 perspective Wg(S/W) 凹，外层复合也凹，所以这个上界的 hypograph 是凸集合。它仍然放宽了 variance 和共享参数表示；解决它不能直接证明原共享头的 NDU 全局最优。

## 3. 命题二：完全有理的切线和 LP

对任意非负有理 t，g 在 h(t) 的切线为

\[
T_t(m)=\frac{m+2bt^3}{a+3bt^2}\ge g(m).
\]

无需数值微分即可证明。令 m=h(y)，直接因式分解：

\[
T_t(h(y))-y
=\frac{b(y-t)^2(y+2t)}{a+3bt^2}\ge0. \tag{1}
\]

令 D_t=a+3bt^2、C_t=2bt^3。给每个原 public continuation 组新增非负 z_cG，给每根新增非负 U_c。一个切点产生

\[
S_G+C_tW_G-D_t z_{cG}\ge0, \tag{2}
\]

\[
\mu_0\phi_0+\sum_G z_{cG}-D_t U_c\ge-C_t. \tag{3}
\]

根行 RHS 是 -C_t，组行 RHS 是 0，不可混淆。给定任何原共享头，取 z 为 W 乘该组真实 inner NDU、U 为真实根 NDU，就满足所有行，因此保留了原问题全部可行点的目标值。

本轮固定 t_j=j/16，j=0,...,16。零切点必须保留：它确保 z<=S/a<=W，因而根输入 mu0*phi0+sum(z)<=1。所有递推和网格估计都保持在 [0,1]。

变量严格按原 u[0:360]、56 个 z[360:416]、8 个 U[416:424] 排列，目标为 sum(U)/8。E 原 232 行补 64 个零列。F 顺序为原 2112 行、(56+8)*17=1088 条切线、424 条 -x_j>=-1，共 3624 行。所有 x_j 非负。

逐变量 x<=1 是有效条件。原 u 由 flow 与非负性界于 [0,1]；对真实或精确 variance-free lift，z<=W<=1、U<=1。这些行既不排除原类，也提供简单可靠的对偶修复。

## 4. 命题三：网格误差的准确含义

一般均匀网格 t=j/K 覆盖 [0,1]。对 y=g(m)，存在最近点 |y-t|<=1/(2K)，且 y+2t<=3、分母>=a。式 (1) 给出

\[
0\le\min_j T_{j/K}(m)-g(m)
\le\epsilon_K=\frac{3b}{4aK^2}.
\]

inner perspective 误差不超过 W_G epsilon_K。根 inverse 的 Lipschitz 常数不超过 1/a；sum(W_G)<=1。若 P_K^* 为这张精确有理 LP 的最优值，则

\[
0\le P_K^*-V_*^0\le(1+1/a)\epsilon_K. \tag{4}
\]

主 profile 中右端为 17/(864 K^2)。K=16 的单层误差为 1/24576，两层为 **17/221184 < 0.00008**。

这个数只描述“切线 LP 对 variance-free occupancy 外松弛”的离散误差；不是原 NDU gap、删除 variance 的误差、共享表示松弛误差或数值对偶误差。若使用嵌套 K=2^n，理想 LP 最优值单调不增并按式 (4) 收敛到 V_*^0。此即本路线可证明的全局收敛目标。本轮只有固定 K=16，不自动细化或续跑。

数值对偶修复给出 B_cert>=P_K^*。没有精确 primal/dual 相等证据，不能把式 (4) 改写成 B_cert-V_*^0<=17/221184，因为还有 B_cert-P_K^* 的对偶次优差。

理想 variance-free 外包也受旧 Jensen 上界约束：h(V_c^0)<=a L_c；再用 context Jensen，得到 V_*^0<=g(a B_old)。有限网格和实际对偶证书未必立即严格改善，因此新最终上界只能取 min(old Jensen upper,B_cert)，并如实报告是否严格降低。

## 5. 完整 quality 预条件和回原尺度

写原系统为 Ex=e、Fx>=f、x>=0，最大化 c^T x。对每 context，把原 9 个 flow 行相加得到 H_c x=1。程序必须逐系数核对 H_c 就是该 context 全部 73 叶概率之和。

原 quality 行 F_i x>=kappa_i，支撑跨度为 s_i。正跨度使用

\[
F_i'=(F_i-\kappa_i H_c)/s_i,\qquad f_i'=0.
\]

8 个恒定 text 行以 scale=1 保留，不能删掉。其他原行、切线和上界行均不预条件。送求解器为 A_ub=-F'、b_ub=-f'，最小化 -c^T x。

实际 finite binary64 marginal 逐字转精确 dyadic，设 y'=-equality_marginal、z'=max(0,-inequality_marginal)。每个 quality 行回原尺度 z_i=z_i'/scale_i，并给其 context 每一个 flow equality 的 y 乘子加 kappa_i*z_i。程序逐一有理检查全部 424 列：

\[
E^Ty-F^Tz=E^Ty'-(F')^Tz',
\]

也检查 e^T y-f^T z=e^T y'-(f')^T z'。这不能用 solver fun 或 tolerance 代替。

## 6. 逐列 unit-upper 精确对偶修复

令 d=E^T y-F^T z-c。对 j=0,...,423，epsilon_j=max(0,-d_j)，给第 3200+j 行 -x_j>=-1 的乘子增加 epsilon_j。于是

\[
d_j^{\rm repaired}=d_j+\epsilon_j\ge0,\qquad
B_{\rm repaired}-B_{\rm before}=\sum_j\epsilon_j.
\]

重新计算全部 424 列和完整对偶目标，z 全非负、所有列非负及修复恒等式同时成立，才接受上界。aux 变量没有遗漏；旧 360 列的 root-flow 修复公式没有照搬到新系统。

LP_SYSTEM 记录原矩阵针、所有 1088 新切线的完整稀疏有理行、424 个 unit-upper 行的准确生成规则、所有 quality 变换、变量及行顺序和完整矩阵摘要。审阅者可从固定原件独立重建全部系数。

## 7. 固定一次工作、成本与失败语义

原 ZIP/JSON reader 从已经正常运行、独立审过的 gap_link 源静态复制；本程序不动态 import 项目源。重新检查原 ZIP 成员针、checkpoint、全部叶 physical paths/chance/occupancy 列/Q32 payoff、public aliases 和 32 quality 行。旧 gap_link 的源码、INPUT、ROOT_NORMAL 和 8 件实际产物按原字节针接收；正常终态、manifest、source/input 和三 profile 下界一致才允许沿用。

唯一新 solver 调用为 HiGHS-ds，K=16，最长 4 秒，maxiter=10000，presolve=true，threads=1、parallel=false，primal/dual tolerance=1e-9。tolerance 只用于产生提案；接受依据是精确有理证书。没有 SLSQP、模型、encoder、反向传播、采样、新 R 聚合、新 cubic inverse 或项目 import。

预算仍为 25 CPU 秒/40 wall 秒，封装 28/43 秒；RLIMIT_CPU=30/31，AS=512MiB，FSIZE=1MiB，NOFILE=64，CORE=0，alarm=45 秒，单核，nice>=15，相关库线程环境变量为 1。原单输入 2MiB、总输入 6MiB、stdin 32KiB、单输出 1MiB、总输出 4MiB、分数分子分母 8192bit 限额不变。15 个固定输入共 1342799 B。无自动重跑、增大预算或调整网格。

完整新执行包含 32 个原 quality 重建、1088 切线、424 上界行、424 列尺度等式、424 列修复前及424列修复后检查、1 次 LP、1 个对偶证书；源码 explicit counters 不冒充统计了所有底层 Fraction/native 运算。

输出仍为 8 件：ADMISSION、LP_SYSTEM、NUMERICAL、LOWER、CERTIFICATES、RESULT、RECEIPT、MANIFEST。mean/MV 的 b=0 切线精确退化成既有线性上界，因此沿用原证书，不重复求解；全部三个 profile 和三个实数下界候选分别报告，Hamilton reference 不作为该类下界。

每个 profile 的 gap 只报告 [0,new_upper-candidate_interval.lower]。upper-candidate_interval.upper 可以出现在“上界减候选值”的区间中，不能当作最优性差距的正下界。

solver 失败、非成功状态或缺失有限 marginal 时不生成新的接受证书。若旧完整证据已经接收，失败产物只明确沿用旧已证上界，主 exit 非零、complete=false；不能冒充新 LP 成功。成功但新证书较大时也只保留旧上界，明确 strict_upper_improvement=false。

## 8. 为什么先做这一条

变量只从 360 增至 424，原等式不增，新增不等式随切点数量线性增长；精确对偶验证的成本与稀疏非零项数量线性相关。要达到切线误差 epsilon，需要 K=O(epsilon^{-1/2})。这不是 HiGHS 用时保证，是否在 4 秒内完成须看真实 receipt。

相比直接对 90/115 个共享参数做全局 branch-and-bound，本轮不需要高维指数网格或新 exp/tanh interval oracle。它提供可核验上界改进与明确的外松弛全局收敛定理；原 variance 和共享表示松弛仍可能让 gap 非零。不能借 LP 成功宣称 SLSQP 局部候选已经全局最优，也不能改变阈值或删 profile 来宣称闭合。

## 9. 环境恢复与证据身份

环境重建导致第一次未冻结的新源及文档丢失。那份 c19bad... 源从未执行。本包重建源的 bytes/SHA/Git blob 使用新的准确身份，并在不可变 Git 正常全文回读后交付；不声称逐字恢复旧未冻结新源。

所有旧科学原件则从已保存正文或不可变 Git 原件恢复并保持原 SHA。ROOT 负责 gap_link 证据恢复；本 agent 恢复原 ZIP、coupled matrix、REPORT、FINAL，四件均核对原 bytes、SHA256 和 Git OID。没有重跑任何旧科学工作、重新生成正常终态或改变历史结果。

同伴 promise_finalize_v3 已只读检查式 (1)、17/221184 两层传播、零切点域和 unit-upper 修复；这不是新源码运行证据。新源/输入/PROCESS/预算以 DELIVERY 的完整针为准。

## 10. 证据来源

原矩阵及预条件来自 continuous_policy_ndu_global_upper_v1 的已审源与实际结果。public groups、物理叶和 payoff 来自原 ZIP，并用 continuous_policy_ndu_gap_link_v1 中已经审过的只读 catalogue helper 逐项重验。下界、Jensen 上界和历史正常终态来自 gap_link 的 ROOT_NORMAL 与 8 个原字节产物。本包不使用未经执行的 PREPARED 字段推断历史成功。
