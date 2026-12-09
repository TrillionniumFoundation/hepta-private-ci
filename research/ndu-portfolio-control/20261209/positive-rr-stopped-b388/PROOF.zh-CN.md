# 正 RR 与随机 STOP 的动态谐和 NDU：独立有限执行 profile

## 1. 本文对象与冻结边界

本包定义一个新 profile：至多三个活动信息时钟，每个活动节点在动作揭示前应用 `c=1/16, beta=1`，动作可能是原七动作中的 STOP；一旦真正 STOP，后续状态吸收、偏好为 identity、没有新增收入、动作、core 或虚构交付。包内只有标准库有理数程序，神经实例、随机抽样和优化更新均为零。实际 Hepta 随机 STOP 资格 `9d23f742…` 与固定三次 shared 的正 RR 资格 `d5b7d2eb…` 都不因本文而改变。

两者不能直接拼接。固定三次 shared 的子值上界依次收缩；在当前随机 STOP law 中，任何活动节点的下一个孩子都可能直接交付 `g=1`。因此每一层都必须容纳 child upper `1`。下文重新计算 RR 概率、样本包络、截断偏差和未来接纳门所需范围。

## 2. 完整状态、外部目标及动作时序

令 `X~nu` 为冻结的公共输入人口。确定性 encoder 产生初始完整状态 `h0=E_theta(X)`。活动历史 `h` 包含真实 encoder/core 状态、已经揭示的模态、完整动作顺序、VERIFY 结果、原整数预算、合法动作 mask，以及任何影响未来条件 law 的数据。只用终端媒体边际或部分 latent 不能替代这个状态。

在 `h` 处，原 actor 从仅依赖已揭示信息的 `pi_theta(.|h)` 抽取动作；环境执行原完整转移、预算和交付语义。记一次活动节点的 child kernel 为 `K_theta(dz|h)`：

* 抽到 STOP，或者真实非 STOP 动作后触发原强制 STOP 时，孩子为完整终端 `Y`；其值是 `g_X(Y)`。
* 其余实际动作产生下一活动历史 `h'`，孩子值是下一层 continuation。
* 第三个活动决策后，任何非 STOP 动作必须附带原强制 STOP 与真实终端交付，不能越过冻结 horizon。

STOP 是否为强制、是否抽过 categorical actor、是否实际执行 core，分别记录；概率恒为一的强制 STOP 不增加 actor score。VERIFY 可以有真实解码费用，但没有被伪记为一次 sampled core。

全模态输出 `Y=(text,audio,image,video)` 是完整 joint 原生交付。冻结外部目标 law `Q_X` 与输出核满足 `0<=k<=1`、PSD、`k(y,y)<=1`。使用

\[
g_x(y)=E_{T\sim Q_x}\left[\frac{1}{1+k(y,T)}\right]\in[1/2,1].
\]

这里先对每个 target atom 做逆值，再对完整 `Q` 积分；不是 `1/(1+E_Q k)`。实际 adapter 必须先完整交付整个实际树，再读取目标、构造核或选择 utility；actor 不接触 `Q`、未来噪声或别的分支的未揭示状态。纯程序通过分离 `grow_actual_tree` 与 `tree_value` 表达该接口，真实 callback 的信息隔离仍需实际资格验证。

定义 `f(z)=z/(1+z/16)`。给定冻结策略、生成器和输入，人口逆效用为

\[
W_d(h)=f\left(E\left[1_{\mathrm{STOP}}g_X(Y)
 +1_{\mathrm{continue}}W_{d+1}(H')\mid h\right]\right).
\]

最后一层的孩子全部为真实终端。若要一个全人口标量，本 profile 在输入揭示前加 identity 层：`W_global=E_X W_0(h0(X))`，其效用为 `1/W_global`。它不同于 `E_X[1/W_0(X)]`。固定正收入仅是本资格的偏好选择，不能由公式声称多算一步有实际内容收益，更不是已经解决了计算奖励套利。

这个包评估/微分冻结 policy 的递归目标。它不把有全局条件输出 law 耦合的 MMD 约束变成单轨迹 Bellman，也不提供连续神经策略的全局最优证书。

## 3. 动作必须放在每个独立 RR 孩子内部

在每个活动节点，先独立抽取辅助计数

\[
r=\frac1{17},\quad A=\frac{16}{17},\quad
P(N=n)=(1-r)r^{n-1},\ n\ge1.
\]

之后的每一个孩子各自从同一个父 full-state clone 重新抽原 actor 动作、core、后续 STOP/子树和终端。对于其孩子值 `Z_j`，定义

\[
T=A\left[1-\prod_{j=1}^{N}(1-Z_j)\right].
\]

给定父历史，`Z_j` 必须条件 IID，且 `N` 独立于所有孩子创新。辅助概率、`c,beta` 和包络不依赖待求导参数。先抽一次动作，再在固定所选动作下生成所有 `N` 个孩子，会得到 `E_A f(E[Z|A])` 一类不同偏好；本 profile 要求的是 `f(E_A E[Z|A])`。纯组件保留这个不等式反例。

actor/model 也不得消费辅助 N、potential geometry、child/branch index 或研究整树剩余资源。`advance` 获得 address 只是为了独立 RNG 命名和审计；合法信息是原完整服务历史与该路径原预算。若 policy 因 N 改变，条件于 N 的孩子即使相互独立，其 law 也不再是同一个 `K(.|h)`，式 (1) 及原 first-path law 都可能失败；组件保留一个 N 泄漏的精确反例。

对 `z=E[Z|h]`，独立性给出

\[
E\prod_{j=1}^{N}(1-Z_j)
=\frac{(1-r)(1-z)}{1-r(1-z)}.
\]

于是

\[
E[T|h]=\frac{A z}{1-r(1-z)}
=\frac{z}{1+z/16}=f(z).
\]

由最后一层开始条件塔归纳，未封顶 RR 的根均值等于 `W_0`。非负且有界的乘积避免了该值恒等式的可积性困难。这个未封顶 law 的计算量仍没有固定硬上界，不能当作已满足硬 runtime 配额的程序。

## 4. L=4 封顶 law、样本范围和单侧偏差

可执行版本使用 `N_L=min(N,L+1)`。对 `n=1,...,L`，概率仍为 `(1-r)r^(n-1)`；最后 `L+1` 的质量是完整尾概率 `r^L`。丢掉尾概率或者失败后重新抽几何数都改变 law。

直接求有限几何和得到

\[
E[T_L|h]=f(z_L)\{1-[r(1-z_L)]^{L+1}\},
\tag{1}
\]

其中 `z_L` 是使用下一层封顶 RR 后的真实孩子均值。`capped_mean` 实现的正是式 (1)，不是把一个有限样本均值代入 `f`。

若孩子逐样本在 `[ell,1]`，则对任何 `N_L>=1`：

\[
A\ell\le T_L\le A.
\]

对于 H=3，本 profile 的精确统一包络如下。depth 从根的 0 开始。

| depth | child 样本下界 | child 上界 | 活动 RR 样本下界 | 活动 RR 上界 | 真 `W_d` 下界 |
|---|---:|---:|---:|---:|---:|
| 0 | `128/289` | `1` | `2048/4913` | `16/17` | `16/35` |
| 1 | `8/17` | `1` | `128/289` | `16/17` | `8/17` |
| 2 | `1/2` | `1` | `8/17` | `16/17` | `16/33` |

样本下界不是人口下界；封顶估计也并非逐样本等于人口值。根的真实样本宽度为

\[
w=\frac{16}{17}-\frac{2048}{4913}=\frac{2576}{4913}.
\]

旧固定三次 shared 的根区间 `[8/19,16/19]` 在这里无效：根的所有孩子立即 STOP 且 `g=1` 时，新根值恰为 `16/17>16/19`。

令 `J_{L,d}(h)=E[T_{L,d}|h]`，并记 `B_H=0`。对 depth d 的 child 样本下界 `ell_d`，取

\[
L_d=\frac1{(1+\ell_d/16)^2},\quad
b_d=A[r(1-\ell_d)]^{L+1},\quad
B_d=L_d B_{d+1}+b_d.
\tag{2}
\]

若下一层 `0<=W_{d+1}-J_{L,d+1}<=B_{d+1}`，STOP 项完全一致，continue 项的均值差在 `[0,B_{d+1}]`。由于 `f` 单调、在该共同孩子区间 Lipschitz 常数不超过 `L_d`，由式 (1) 得

\[
0\le W_d-J_{L,d}\le L_dB_{d+1}
 +A[r(1-\ell_d)]^{L+1}=B_d.
\]

这同时处理原 STOP law 的变化长度；不要求 STOP 与状态独立。只要求每个已冻结父历史下的正确条件 law 及外生 RR 计数。更精细的继续概率可能收紧第一项，本包不依赖它。

L=4 的有理数结论为

\[
B_0=
\frac{421595730384080672162}
{5258134965846856032254648025}
\approx8.018\times10^{-8}.
\]

这是理想 exact kernel/有理值目标的统一**值**偏差上界，不推出人口梯度的统一误差、训练下降或数值实现无偏。真实中点/Q64、浮点递归、codec、有限 PRNG 和被拒绝的 forward 必须分别处理。

## 5. 外生潜在树与内生实际树

`draw_potential_geometry` 在任何 encoder/model 调用前预抽有限潜在树的所有计数。潜在树至多五叉、深度三；它不读取 `X`、目标或模型状态。具体原 action/STOP 在后面的实际生成中决定哪些潜在节点被访问。未访问的潜在变量只积分为一，不产生 actor/core/emission factor，也不能记为实际神经运行。

这不意味着最终记录的实际 shape 独立于策略。恰恰相反，STOP 可由中态和 actor 参数决定，实际拓扑必须作为随机计算图的一部分对待。

在未封顶的完整潜在树中，令 `mu=17/16`。深度 k 的期望边数为 `mu^k`，完整潜在叶数的 PGF 为正几何 PGF 的 H 次复合，仍是 success `(16/17)^H` 的正几何。实际 STOP 树只由剪枝获得，叶数受它随机支配，但实际叶数一般不再几何。

对封顶版本

\[
\mu_L=E N_L=\frac{1-r^{L+1}}{1-r}.
\]

任何潜在 child 至少贡献一个实际终端；把后续潜在子树改成 STOP 不能增加叶数。因此

\[
\mu_L\le E[\#\mathrm{actual\ leaves}]\le\mu_L^H,\quad
E[\#\mathrm{actual\ actions}]\le\sum_{k=1}^{H}\mu_L^k.
\]

core 次数不超过实际活动动作数；随机 actor 次数同样不超过它。对 H=3,L=4：

| 量 | 统一上界或范围 |
|---|---:|
| 每根完整终端 | 硬上界 `125` |
| 每根活动决策、随机 actor 或 core | 各硬上界 `155` |
| 预抽辅助 coin | 硬上界 `124` |
| 期望完整终端 | `88741/83521` 至 `698832276253021/582622237229761`，约 1.062499–1.199460 |
| 期望实际动作/core 上界 | `1975592925855003/582622237229761`，约 3.390864 |
| 未封顶期望完整终端上界 | `4913/4096` |
| 未封顶期望实际动作/core 上界 | `13889/4096` |

这些是生成图的计数。VERIFY 解码、反向传播和 IO 的实际成本也必须记录，不能把 `155 core` 当作总神经操作次数。

原 `budget_v3.py` 的 FEES 为 encode10、shared40、其它内容动作25、verify30、stop5、delivery50，actor 没有另计 service fee。因此每根生成图的保守 tariff 上界为

`10+40*155+55*125=13085`，四根共享一次确定 encoder 为 `52310`。原单路径预算仍逐路径执行，例如 B190 与 STOP/delivery reserve；研究分支树总计算不是一条 B190 服务。Tariff 不包含真实 wall/CPU、文件 IO 或反向传播，也不是物理时间硬上界。

## 6. 全树 actor 首阶导数与合法 baseline

先考虑生成器固定、只改变 actor 参数 `psi` 的情形。设合法 categorical support 由离散历史/预算决定；所有可用 action 概率为正，可微；原共同空间上的导数与期望可以交换。令 `F(T)` 是整根 capped RR 的非线性值。辅助几何常数不依赖 `psi`。

完整已实现随机树的联合概率含每个**真实被抽过**的 actor 条件概率一次，因而

\[
\nabla_\psi J_L
=E\left[F(T)\sum_{e\in\mathcal A(T)}
\nabla_\psi\log\pi_\psi(A_e|H_e)\right].
\tag{3}
\]

随机 STOP 的因子在集合中；强制 STOP、未访问节点和辅助计数没有 actor score。不能按最终 leaf 数重复计入共享 prefix 的同一因子。`F` 是整个非线性 RR 根，不是某叶的 utility，也不是四粒子 terminal proper risk 的旧影响系数。

对动作 e 的 affected child，把这个完整 child 在其 status、后继偏好和全部后代被求值之前替换成预先固定 `a_d=(ell_d+1)/2`，重算整根得到 `B_e`。给定该动作前历史、外生潜在计数和独立的其余分支，`B_e` 不依赖本动作及它引起的任何后续创新。于是

\[
E[B_e\nabla\log\pi(A_e|H_e)]=0,
\]

式 (3) 可逐因子换成 `(F-B_e) score_e`。只把本 child 的末端 utility 替换为常数，却保留它究竟是 STOP 还是多层 continuation 的 preference/topology，会使 baseline 仍依赖当前 action；纯有理组件显示这种构造改变导数。

原生 `whole_tree_score_surrogate` 只做首阶 surrogate：保留正确 explicit/pathwise primal derivative，再对每个唯一因子加入 `detach(F-B_e)*(logfactor-detach(logfactor))`。adapter 必须传入完整、无重复的 actual factor population；API 的字段一致性本身不证明 score 来源或条件独立性。

对全神经参数需要原 Hepta 混合梯度合同：core H 使用已资格离散事件 score，条件存活 V 保留 implicit transport；真实 Gaussian media 的 score/transport 不能重复给独立 base Gaussian 加一个 density score；text categorical 及其显式参数项必须完整。父 state 的 clone 不能 detach，所有后续条件分布参数对父 state 的导数必须保留。当前纯包没有完成这个新的 actual STOP+RR 全网 adapter。

如果以后使用完整非线性 Gaussian proxy C，它必须复用实际 STOP 拓扑和同一套 RR 根递推。固定所有前媒体状态、动作、text 和几何后，只有终端 raw Gaussian 条件 law 可应用相应 transport/fixed correction。不能把 C 直接从 actor 系数中扣除而不补合法 actor correction；只训练 actor 且生成器固定时，旧 Gaussian media CV 的生成器方差收益不自动变成 actor 方差收益。

参数依赖数值拒绝、变化的连续 hard mask 或不受控的 codec 边界不由式 (3) 自动解决。新 failure-absorbing profile 也没有被本包暗中导入。未封顶梯度另需可交换无限随机工作与求导的可积支配条件；本包执行的 finite cap 不声称已经证明真实未封顶神经梯度。

## 7. 原输出 law 的两种合法读取与 proper risk

每根至少一个孩子。在每个活动节点沿固定 child0，直到该路径自己的真实 STOP，得到一个原完整输出。计数独立于原转移，child0 的动作/core/emission 使用原条件 law；由路径上的条件塔，它的 law 就是原 policy 输出 law。四个独立 RR 根、相同已固定公共输入、独立创新给出四条条件独立原路径。不能用同一根四个任意终端冒充这四根。

另一个合法读取是整根的递归归一化测度：每条终端 leaf 权重为它经过的所有活动父节点 `1/N_h` 的乘积。STOP 后不再分母扩张。权重总和逐样本为一，按活动节点条件归纳有 `E[hat P_x]=P_x`。实际叶数受 STOP/中态决定时，简单把全部终端均匀平均一般有长度偏差；组件分别验证正确权重与这个反例。

令四独立根的 RKHS feature mean 为 `v_i`，可以来自上述单路径，也可以来自整根正确归一化 measure。完整目标 feature 为 `mu_Q`。定义

\[
U_4=\frac16\sum_{i<j}\langle v_i,v_j\rangle
-\frac12\sum_i\langle v_i,\mu_Q\rangle+\|\mu_Q\|^2.
\tag{4}
\]

四根条件独立，故 `E[U4|X]=MMD_k^2(P_X,Q_X)`；QQ 不能在绝对风险 cap 中丢掉。即使每根含很多相关 leaf，只要 feature 是完整归一化测度，`||v_i||<=1`、互核非负，仍有同一有限样本范围 `[-1/4,2]`。证明：令 `bar v=(sum v_i)/4`，则

\[
U_4=\|\bar v-\mu_Q\|^2-
\frac{\frac14\sum_i\|v_i\|^2-\|\bar v\|^2}{3}.
\]

因互内积非负，括号不超过 `(3/16)sum ||v_i||²<=3/4`，给下界 `-1/4`；上界由 PP<=1、PQ>=0、QQ<=1 得 2。四个正交单位 atom、四个不同观察及其均匀目标恰达到 `-1/4`。

若只用四条固定首路径来训练 risk，risk 的 score/transport 因子只能来自这四条实际路径；其它 RR 子树仅服务 NDU，其 factor 不能混入原四路径影响系数。若改用四根完整 measures 训练 risk，则必须重新推导其完整随机图 score，不能直接拿旧四粒子系数套给所有叶。

## 8. 与未来联合接纳门的严谨接口

对冻结 old/new candidate，独立新输入块 `X_i~nu` 各采四个新根和四个旧根。块内根条件独立，全局输入块独立；不能把同一个 X 的多根当作多个全局 IID 输入块。定义四根平均差 `D_i=mean(T_new)-mean(T_old)`，则

\[
D_i\in[-2576/4913,2576/4913],\qquad
W_{new,global}-W_{old,global}\le E[D_i]+B_{new}.
\]

因此严格 improvement `W_new-W_old<-tau` 的保守 null 为 `E[D]+B_new+tau>=0`。只需要加新模型的单侧 cap 偏差；无须再加旧模型 B。对于上界 `u=2576/4913+B_new+tau`，固定或 predictable `0<=lambda<=1/u` 的乘积

`M_n=product_i(1-lambda_i*(D_i+B_new+tau))`

在该 null 下为非负 supermartingale。另用四独立原路径的式 (4) 检验新绝对风险 `E[U4]>=rho`；candidate/目标/输入law、一次性 alpha 支出、fresh seeds、外向值区间和资本向下舍入仍需要专门实现。两门均过才更新 incumbent；拒绝、证据不足或资源耗尽不更新。

已封存 `a7337a25…` 的旧 joint gate 硬绑定固定三 shared 区间，不能直接接受本包数据。本文只给新 gate 必需的常数和目标接口，不修改旧门，也不声称已经执行新神经接纳。任何偏的训练 proposer 仍可先冻结再独立认证；保证不误接纳并不保证会找到改善步骤，更不是全局最优。

## 9. 精确组件与范围

`finite_worlds.py` 定义两个活动层、L=1、root/low/high 三个 policy 坐标的完整有限模型。root 的 ADVANCE 揭示 low/high，后者使用独立 actor 行；真实 STOP 后不再继续。终端为两个完整 atom，核为 diagonal PSD，冻结 `Q=(3/5,2/5)` 同时定义 `g=(7/10,4/5)` 和全部 proper risk。因此这里没有用一套私有 utility 代替另一套目标 law。

每个策略点精确枚举 1806 个完整随机树；三个点共 5418 个 world。所有概率、目标和一阶导数都用 `Fraction`。枚举的树概率导数、唯一完整 actor score、整个 affected child baseline 和解析 capped conditional recurrence 完全相同。人口 `W` 导数与 finite capped J 导数明确分别保留；cap 偏差满足式 (2)。

组件还验证：原完整路径 law、递归权重 law、四独立根 U4 及其 actor 导数；遗漏 STOP、重复共享 prefix、保留自身拓扑的非法 baseline、扁平 leaf law、动作在 N 外只采一次、截尾质量丢失等反例；whole-child replacement 不读取被毒化的本子树 payoff。

最大潜在图的纯 callback control 实际走出 125 个终端、155 次抽象 core/actor，立即 STOP control 只有 5 个终端、5 个 actor、0 core。所有 124 个潜在辅助 coin 在 callback 前完成；错误 clone、错误 STOP 和坏 geometry 在相应科学 callback 前拒绝。这些是抽象状态与合成事件，绝不计作 Hepta 神经路径。

`state_identity` 逐值相等及只读 parent 检查不能证明 clone 的 autograd graph、原模型的全域 totality、PRNG 理想独立性或信息隔离。真实 adapter 需要另外封源，先做原单路径 parity、actor/core/media 完整因子、合法基线和数值目标资格；不能由本包组件通过而跳过那些门。

## 10. 文献位置

随机化级数估计非线性均值已有研究；例如 Moka、Kroese、Juneja 的 [WSC 2019 原文](https://www.informs-sim.org/wsc19papers/035.pdf) 讨论非负随机变量倒数均值的无偏随机化估计。本文的具体 stopped complement、cap、包络及成本由上面的有限几何和与条件塔独立推导，不提出方法优先权主张。

式 (3) 属于随机计算图的 likelihood-score / pathwise 框架；一般背景见 Schulman 等的 [NeurIPS 2015 原文入口](https://proceedings.neurips.cc/paper_files/paper/2015/hash/de03beffeed9da5f3639a621bcab5dd4-Abstract.html)。本文特别处理实际 STOP 拓扑、动作位于 RR child law 内部、唯一实际因子和完整子树 baseline；既有论文不能代替这些接口的实际审查。
