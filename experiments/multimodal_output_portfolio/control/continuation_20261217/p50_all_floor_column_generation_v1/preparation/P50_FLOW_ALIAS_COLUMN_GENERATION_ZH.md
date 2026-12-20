# P50 完整 flow／alias lift 与四底线精确列生成

状态：方法与接口准备稿；没有运行新的 DP、LP、模型、exp/log、HIA 或科学任务，也没有修改 ref。本文证明固定保存数据所定义的新 P50 occupancy 松弛；不追认旧无 guard 的 F32 策略类，不声称共享 NN 已实现所得策略。

## 1. 固定对象与结论的精确范围

局部多面体来自 36fa2be2b71dcc5d85cbaa61dbf46ff6872917d5：

\[
P=\{n\in\mathbb R^5:\ \sum_i n_i=16,\quad n_i\ge1,\quad n_i\le10,\quad
2n_i+n_j\le22\ (i\ne j)\}.
\]

它的 50 个顶点是 A=(10,2,2,1,1) 的 30 个排列与 B=(9,4,1,1,1) 的 20 个排列。本文使用其已审凸包结论。这里的连续局部概率域为 P/16；每个顶点本身是可供新 count guard 接受的正 D16 表。

矩阵与拓扑固定到保存的原 operator 3b0171e0e2e7536327334c4da1776d69988c61f4 和 mapping 65a2eaf2c33de1966550cf7c0e3637001e1339d6。当前生成器 checkpoint 为 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8；四质量底线仍来自 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2。二者不得互换。

每个 context 有 9 个决策节点、45 个 occupancy 变量、73 条完整叶路径。根节点 h=0 的条件到达量为 1。四个非 STOP 根动作各有两个概率 1/2 的后继；h=1,…,8 的到达量为对应根动作 occupancy 的一半。动作编号 0,…,3 是四模态，4 是 STOP。所有合法动作、STOP、质量和费用保留，不能按收益或质量删叶。

public 域只把同一第一动作 0 的两个子节点 (1,2) 合并；feature 域合并 (1,2)、(3,4)、(5,6)、(7,8)。这是原 admit 实际核对过的同 context、同父动作、相等到达量的 alias。不能把这条结论扩展到任意相同 hash、跨 context 或祖先—后代 feature 相等。

两个域分别对 8 个 context 解题，共 16 个独立的五行 master。每个 context 保留自身四个 κ，合起来仍是原来的 32 条底线。只有最后的目标按八个根的 prior 1/8 汇总；用一个五行 master 只约束四个总体均值会改变原问题。

原 coefficients 用每叶 chance 形成条件 c⁻、c⁺，然后才将八个条件目标求和除 8。c⁻ 是已保存严格指数区间的有理下端点，固定中心 a=2662452046/2³²；叶 reward 已包含原完整费用并经过原 Q32 舍入。本文不重新计算指数，不增加一次费用扣除，不改变 κ、中心、prior 或 reward。

以下“精确最优”专指这些固定有理 c⁻ 下的 LP。它不是精确实数指数目标的最优值，也不是一般 recursive g、可训练 NN 或新生成器的最优值。若以后需要 CE 上界，仍须对正的全局 lower cost 使用独立严格 log 界；本稿不调用 log。

## 2. 必须加回完整矩阵的 225 条行

在一个 context 中记 u_hi 为到达 h 并选择 i 的条件 occupancy，r₀=1，r_h=u₀a/2，其中 a=floor((h−1)/2)。保留：

\[
\sum_i u_{0i}=1,\qquad \sum_i u_{hi}-u_{0a}/2=0,\qquad
u_{hi}-r_h/16\ge0.
\]

所有既有 alias 等式和四条质量行 Q_m u≥κ_m 也保留。每个节点新增：

\[
10r_h/16-u_{hi}\ge0\quad(i=0,\ldots,4),
\qquad
22r_h/16-2u_{hi}-u_{hj}\ge0\quad(i\ne j).
\]

根 cap 行为 −u₀i≥−10/16，根 pair 行为 −2u₀i−u₀j≥−22/16。子节点对应行分别为 10u₀a/32−uhi≥0 和 22u₀a/32−2uhi−uhj≥0。不能把子节点的 r 当作独立常数。

因此每个 context 有 45 条原 minimum、45 条 cap、180 条有序 pair 和 4 条 quality，共 274 条 ≥ 行；新增 225 条。flow 有 9 条，public alias 有 5 条、feature alias 有 20 条，故两域的等式行数分别为 14、29。八个 context 新增 1800 条局部不等式。重复或线性相关的行可以保留，不能未经证据删掉原 quality。

矩阵统一写为：

\[
\min c^{-T}u,\qquad Eu=b,\qquad Fu\ge f,\qquad Qu\ge\kappa .
\]

F 包括 minimum、cap、pair 三类共 270 行。局部 minimum 和 flow 已推出 u≥0；证明中把 u 作为自由变量要求 dual 列相等即可。若实现另显式保留 u≥0，则 dual 列≤c⁻也是有效形式，本稿构造仍给出逐列相等。

## 3. 局部 P50 的两个 cost 及显式 dual

给定任意有理 cost w，按 (w_i,原动作编号) 稳定排序为 w₁≤…≤w₅。以下下标均指排序后的动作，最终必须映回原动作编号。

\[
t_A=(10w_1+2w_2+2w_3+w_4+w_5)/16,\qquad
t_B=(9w_1+4w_2+w_3+w_4+w_5)/16.
\]

局部最优值 t=min(t_A,t_B)。当 w₁−2w₂+w₃≤0 时选 A，包括相等；否则选 B。由交换论证，正的大计数放在小 cost 上，所以 50 个排列的最小值就是这两个值。

局部 dual 变量为自由 y、minimum μ_i≥0、cap ν_i≥0、pair τ_ij≥0，其列和与值分别为：

\[
y+\mu_i-\nu_i-2\sum_{j\ne i}\tau_{ij}-\sum_{j\ne i}\tau_{ji}=w_i,\qquad
t=y+\tfrac1{16}\sum_i\mu_i-\tfrac{10}{16}\sum_i\nu_i-\tfrac{22}{16}\sum_{i\ne j}\tau_{ij}.
\]

A 分支取 y=w₃，τ₁₂=w₃−w₂，ν₁=2w₂−w₃−w₁，μ₄=w₄−w₃，μ₅=w₅−w₃，其余为 0。B 分支取 y=2w₂−w₁，τ₁₂=w₂−w₁，μ_i=w_i−y（i=3,4,5），其余为 0。各自分支条件与排序保证所有要求非负的量非负。

直接代回五列得到 w；代回 RHS 得到 t_A 或 t_B。所选顶点达到该值，因此同时给出局部 primal 和 dual 证书。负的 cost、相等的 cost 和零乘子都无需特殊浮点容差。

## 4. 从局部 dual 到所有 45 列

固定 λ≥0，先令 d=c⁻−Qᵀλ。未 alias 的子节点以自身五个 d 值调用上节局部算子。一个相等 reach 的 sibling alias 对记为 h⁻、h⁺，原等式方向固定为 u_h⁺i−u_h⁻i=0。用平均 cost：

\[
\bar d_i=(d_{h^-i}+d_{h^+i})/2
\]

解一个 P50 局部问题；把同一份 y、μ、ν、τ 放到两个节点，并给 alias 行自由乘子 β_i=(d_h⁺i−d_h⁻i)/2。减号节点的列为 d̄_i−β_i=d_h⁻i，加号节点为 d̄_i+β_i=d_h⁺i；没有丢掉两份 latent cost 的差异。

任一子节点 h 对其父动作列的全部贡献为：

\[
-y_h/2-\sum_i\mu_{hi}/32+10\sum_i\nu_{hi}/32+22\sum_{i\ne j}\tau_{hij}/32=-t_h/2.
\]

所以根动作 a 的有效 cost 为 d₀a+(t_h⁻+t_h⁺)/2；STOP 的有效 cost 为 d₀4。当前固定矩阵中非 STOP 根动作 d₀a=0，但接口应明确验证或保留该项，不能暗中忽略任意新输入的即时项。alias 对的两个 t 相同，因此该根动作接入一个 t。

再对根五个有效 cost 解 P50 局部问题。根列中加入两个子节点的 −t/2 后，逐列恰好还原 d₀a；子节点列与 alias 列也已还原。最后加回 Qᵀλ，完整 45 列等于 c⁻。

子节点 F 行和 alias 行的 RHS 均为 0，故全 dual 目标只剩根局部值 t₀+λᵀκ。完整证书必须保存／重建 flow、alias、minimum、cap、pair、quality 全部乘子并检查每一列和 RHS。只改原 minimal 的 t，沿用旧 μ 或漏掉 cap／pair 的父列贡献，都不是本证明的 dual。

DP 同时输出一个合法 whole-policy 顶点表：alias 对使用相同局部计数；其 occupancy 用根计数/16、后继 reach/2 和子计数/16 构造。它须满足 flow、alias 和全部 270 条局部行，且 c⁻ᵀu−λᵀQu=t₀。pricing 的单个 whole-policy 可以违反 κ；不能把四个 floor 当作 DP 局部剪枝。

## 5. occupancy 与有限 whole-policy 库的双向等价

此节的前提是上述固定 H2 拓扑：每个信息组沿任一轨迹至多访问一次；所有 alias 只连接同一父动作下概率相同的两个互斥 sibling；没有跨 context、不同父动作或祖先—后代 alias。

一条 whole-policy 选择每个信息组的一个 P50 顶点，并按该表随机选动作，chance law 仍为原 1/2。public 每 context 有 8 个信息组，feature 有 5 个，故顶点策略库分别至多 50⁸、50⁵ 条。相同数值列仍须有明确、稳定的 whole-policy 身份。

正向：每条顶点策略的 occupancy 满足所有线性 flow、alias 和局部 P 行；任意非负、和为 1 的 whole-policy 混合也满足这些行。质量与 cost 都是 occupancy 的线性函数。

反向：对任意满足这些行的 u，minimum 保证 r_h>0，因此 π_hi=u_hi/r_h 存在且属于 P/16。同一 alias 对的 r 相等，occupancy 相等恰好给出相同的 π。分别把每个信息组的 π 分解为 50 个顶点的凸组合，并在运行前独立抽取各组的顶点。因为同一路径不重复访问该组，且组的到达由其前驱决定，乘积分布的期望 occupancy 恰好等于 u。

这证明无 quality 行的 occupancy 域等于有限顶点策略 occupancy 的凸包；再与 Qu≥κ 相交，得到带全部 floor 的同一 LP。初始保存 baseline 可以是非极点的合法 P 策略，直接作为额外列加入仍不改变该凸包，无须先进行大规模分解。

从一个 whole-policy 混合回到条件行为策略时，按到达历史的后验权重混合各局部表，仍在 P/16。这里的 sibling reach 对每一条 whole-policy 都相等，因此两支上的混合权重也相同，保留 alias。一般 feature 合并不具备这个性质时，不能借本节证明宣称条件策略／occupancy 凸包等价。

该混合是新策略类：可以先抽取完整顶点策略，也可以在信息组用适当随机化实现局部表混合。混合后的连续概率不一定仍是单个整数 D16 表，更不保证存在一个共享 NN 权重张量。每次实际送入 count guard 的顶点表仍须独立合法；不可对混合均值四舍五入并称等价。

保存的原 677d baseline 已有独立数据检查 a5bbca42b92330e86d558c7f6ae5ea28cb3b8c08：72 个真实节点全在 P，71 个表为 (3,2,2,3,6)，另一个为 (3,2,3,2,6)。这只认证这些保存表；新实现仍须把 baseline occupancy、count、原 κ 与输入原件逐字／有理绑定，不能以理想 max/min<21 代替实际 baseline 准入。

## 6. 每个 context 的五行 master

对完整策略列 p，定义 a_p=(1,Q₀(p),…,Q₃(p))、C_p=c⁻ᵀu(p)。四个质量 slack 列为 a_sm=(0,−e_m)，cost 为 0。解：

\[
\min\sum_p C_pz_p,\quad
\sum_pz_p=1,\quad \sum_pQ_m(p)z_p-s_m=\kappa_m,\quad z_p,s_m\ge0.
\]

其 dual 是自由 v 与 λ_m≥0，要求 v+λᵀQ(p)≤C_p；目标 v+λᵀκ。slack 的 reduced cost 正是 λ_m，故不能先固定 λ 为某个单活跃模态，也不能沿用旧提案器 λ₀=0、λ≤65536 的搜索限制而仍称全部四底线 LP。

令 q⁰ 为已验证 baseline 的四质量。初始基：

\[
B_0=\begin{pmatrix}1&0\\q^0&-I_4\end{pmatrix},\qquad
B_0^{-1}=B_0,\qquad
x_{B_0}=(1,q^0-\kappa).
\]

因此 baseline 可行就给出一个精确可行、可退化的基，不需要 Phase I。初始 dual 为 (C_baseline,0,0,0,0)。原 text 底线即便恒等、造成零 slack，也应在本版本保留；退化由后文处理。

每个基先求 π=B⁻ᵀc_B 和 x_B=B⁻¹b。对已存的所有策略列与四个 slack 列算精确 reduced cost。只要其中有严格负值，先作一个保持可行的 pivot；全部非负之后才调用全库 pricing。这一步保证 λ≥0。

pricing 用第 3—4 节 DP 得到 t=min_p(C_p−λᵀQ(p)) 和全矩阵证书。若 t<v，加入其完整列并 pivot。若 t=v，则所有全库策略列与 slack 都 dual 可行；当前 master primal 可行，因而精确最优。

t>v 在本固定域中不能作为成功分支：一个可行最优 restricted master 至少有一条正权重策略列，该列 reduced cost 为 0，故真正全库最小值≤v。出现 t>v 表明定价、绑定或算术不一致，须返回 INVALID_CERTIFICATE。t<v 却返回已存在的同一列，或与已存列完全相同的 (a,C)，也与 restricted-master 最优性矛盾。

不能以接近零、浮点阈值或一个 sampled／截断 DP 值代替 t=v。资源到期时即使已有可行 incumbent，也不能标记 exact optimal。

## 7. primal／dual 的完整闭合证书

终态取 master 中最多 5 个正 basic 变量。策略部分给出至多 5 条 whole-policy 的混合；slack 占用基位时，正策略数更少。由实际 z 合成 45 维 u，逐条检查 Eu=b、Fu≥f、Qu−s=κ、z≥0、s≥0、Σz=1。

同时由 pricing 的 local dual lift 加上 master λ 构成原全部行的 dual，逐列核 Eᵀy+Fᵀμ+Qᵀλ=c⁻，核受限符号，再核：

\[
c^{-T}u=\sum_pC_pz_p=v+\lambda^T\kappa
=t+\lambda^T\kappa=b^Ty+f^T\mu+\lambda^T\kappa.
\]

这些是可独立用有理算术读取的原矩阵 primal／dual 等值证书，而不是对某个局部最小值的命名。pricing witness 无须满足 floor；最终 master 混合必须满足全部四条。乘子互补关系也可由上述非负 gap 总和为 0 导出，接收器可逐项核查。

对两个域的八个 context 分别完成证书后，各域的条件最优 lower cost 才能求和除 8。每个 κ 仍逐 context 核验，不改变为平均质量。若任一 context 为 UNKNOWN，该域不得发布八根 exact-closure；已完成 context 的单独证书可以保留并明确范围。

## 8. 固定初始基的 lex 防循环

形式上令 ε 为正的无穷小，ε_vec=(ε,ε²,…,ε⁵)，只用于 ratio 的有序比较：

\[
b(\varepsilon)=b+B_0\varepsilon_{\rm vec},\qquad
x_B(\varepsilon)=B^{-1}b+(B^{-1}B_0)\varepsilon_{\rm vec}.
\]

B₀ 一旦由原 baseline 固定，就绝不在加列、换基、换 active floor 时重置。初始 basic 值是 (1,q⁰−κ)+ε_vec，所以各分量 lex 严格为正。

对任一严格负 reduced-cost 的进入列，令 d=B⁻¹a。只对 d_i>0 的行比较：

\[
\left[x_{B,i}/d_i,\ (B^{-1}B_0)_{i1}/d_i,\ldots,
(B^{-1}B_0)_{i5}/d_i\right]
\]

的精确字典序，取最小者离开。若两个比值向量完全相同，B⁻¹B₀ 的两行除以正 d 后相同，与可逆性矛盾，故 leaving 唯一。其形式步长严格为正；新基仍形式可行，取常数项即保持原 b 下的实际非负可行性。

没有 d_i>0 会给出负 cost 的无界可行方向；而 Σ策略权重=1+ε、有限列 cost 有界，slack 也由四条质量等式确定为有界，故本固定域不允许这种情况。实现遇到它应保存反例并停止，而不能任意选 leaving。

每次 pivot 的形式目标变化为严格负 reduced cost 乘 lex 正步长，因此严格下降，不能重访同一基。全部列来自固定有限库，加 baseline 和四个 slack 后仍有限；在精确算术和正确 pricing 下，理想算法有限终止。

这个结论允许任何严格负 entering，包括最负定价列。它不是 Bland 最小编号规则。确定性的 tie／列身份规范是复现要求，不能把“最负”改称 Bland。加列后不重置 ε，不添加零 reduced-cost 列作为必需进度，且不得自适应改变列 cost、κ、生成器或 chance law。

该有限性证明不承诺可在旧 264 次 DP、旧单活跃 497 位界或任何现有 wall 预算内完成。最坏有限库及基数巨大；预算版必须允许 UNKNOWN。

## 9. 独立位长界与资源口径

给定一个 context 的固定 45 个 c⁻ 系数、4×45 个 Q 系数和 κ，令其所有规范有理数分子绝对值、正分母均小于 2ᴷ。顶点和实际 D16 baseline 的 occupancy 分母均整除 512，且每项≤1。因此每个 whole-policy 的 C、Q 可用共同分母 512×各相关 45 个原分母之积表示；L=46K+20 足以界住其规范分子／分母位长，也覆盖 b、B₀。

这是保守符号界，可以通过原固定分母的 LCM 大幅收紧，但不能直接继承 v2 单活跃两极点的 497 位结论。求 LCM／位长属于未来纯有理准入，不需要运行 DP。

对任一基 B、b、c_B、B₀ 和进入列 a，共 65 个有理条目。取其分母之积 D<2^(65L)，所有乘 D 后的整数绝对值<2^(66L)。5×5 行列式的绝对值<120×2^(330L)；非零整数行列式绝对值至少 1。Cramer 公式遂给 x_B、d、B⁻¹B₀、π 的规范分子／分母各不超过 H=330L+8 位。

ratio 分子／分母至多 2H 位，两 ratio 交叉比较的整数至多 4H 位。六项 reduced-cost 求和的一个保守规范界为 6(H+L)+4 位。实际求解器可采用约分分数或 fraction-free 消元；中间未约分乘积仍须另设 scratch-bit 检查，不能只核结果位长。

这些界说明固定问题的精确算术有限，不说明某个较小硬位长阈值一定足够。未来必须在 INPUT 明列 normalized-bit、scratch-bit、columns、pivots、pricing、wall、CPU、内存、文件数和字节界；任一上限触发均保存 prefix 并返回 UNKNOWN。不能把资源拒绝写成不可行、无改善或精确最优。

最小终态证书每个 (domain,context) 至多 445 个有理字段：5 个 basis 列的 C/Q 共 25、5 权重、45 primal occupancy、4 quality、4 κ、4 slack、至多 29 equality dual、270 局部 dual、4 λ、v/t/两目标共 4、45 pricing occupancy、5 pricing C/Q 和 1 prior。计数表、固定键和身份另限制为 16 KiB。

若输出分子／分母的实际允许位长为 B，以两十进制字符串存一个规范分数，则每个分数保守≤2B+8 字节。16 份终态证书加 64 KiB 总索引和两项汇总 cost 的上界为：

\[
16[16384+445(2B+8)]+65536+2(2B+8).
\]

完整 pivot／pricing 历史与列目录另计，不能藏进终态界。接口给出独立事件数与字节 cap；所报界适用于规定的紧凑 JSON schema 和受检 publication，不是未实现程序在异常时的全进程硬磁盘保证。

## 10. 最小落地改动与未实现部分

保留原保存数据 admit、chance/quality/cost 角色、原 45 变量次序和八根 prior。新增 P 行、局部显式 dual、对应的完整矩阵 verifier，再以五行 exact master 替代预选单活跃 floor 搜索。原 DP 的 H2 拓扑和 alias 结构可复用，原 minimum-only 局部算子、12/1 极点断言、有限 λ 网格与单活跃证书不可原字复用。

只需一个独立实验求解入口和一个纯数据证书 reader；默认 owner、生产权限、HIA count guard 和现有实验结果不改。源码实施前还须冻结完整接口所列的数值／输出预算并独审。本文没有声称这些新函数已存在或运行。

最有价值的验收是：一份含全部 274 行的 primal／dual 等值证书；含相等 reach sibling 的平均/差分 alias 检查；baseline 非极点与退化 slack 的 lex 首步；一个至少两个非零 λ 的有理小例；以及每种限额均只能得到 UNKNOWN。这里只列将来的验证边界，不运行新优化实例。
