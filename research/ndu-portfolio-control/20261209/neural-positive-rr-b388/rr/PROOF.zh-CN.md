# 正 continuation 的随机乘积：人口 harmonic NDU、硬截断目标与整树梯度

日期：2026-12-09。这里只处理固定有限期、固定时间系数 `c_t≥0, β_t>0`。执行 v1 固定三次 shared 后 STOP，cap L=4；没有随机 actor、负收入、线上预算优化或真实神经执行。旧 `8×4×4` 候选及结果完全不变。

## 1. 人口目标与信息集

固定公共输入 x，编码器给出完整状态 `h_0=Encoder_θ(x)`。转移 `K_{θ,t}(h,dh')` 作用于足以恢复条件律的完整可观测状态；末步 core 与完整多模态交付可作为一个创新包。固定外部目标 Q 不进入生成信息集。本 profile 的终端 inverse payoff 是

\[
g(h_T)=\mathbb E_{T\sim Q(\cdot\mid x)}[1/(1+k(Y(h_T),T))]\in[1/2,1].
\]

k 比较完整 joint output；先求 `1/(1+k)` 再 full-Q 积分。它不是 `1/(1+E_Qk)`。以下适用于参数邻域中统一有界的任意 `g∈[m_T,M_T]`。全域 total transition、完整输出、有界 payoff 仍为假设，不能由一批成功样本证明。

人口递归值为

\[
W_T=g,\quad W_t(h)=f_t(m_t(h)),\quad m_t(h)=E[W_{t+1}(H')\mid h],\quad f_t(z)=z/(\beta_t+c_tz).
\]

最终 utility 是 `U=1/W_0`；固定输入下最大化 U 等价于最小化 W。固定样本均值经过 f 的嵌套 plug-in 一般带偏。这里改用额外独立随机树。

## 2. 冻结常数与样本包络

递推

\[
M_t=f_t(M_{t+1}),\quad r_t=c_tM_{t+1}/(\beta_t+c_tM_{t+1})\in[0,1),\quad a=m_T/M_T>0.
\]

所有 `M_t,r_t,a,c_t,β_t,L` 必须在研究前冻结，并在求 θ 导数的邻域保持常数。不得观察当前输出后改变 M、r 或 cap，仍沿用无额外分数身份。人口 W 满足 `aM_t≤W_t≤M_t`；更紧人口下界为 `m_t=f_t(m_{t+1})`。随机估计器只有 `aM_t` 的通用样本下界，不能拿人口下界替换样本范围。

## 3. 单节点无截断身份

给定父状态 h，令 `Z_j` 条件 IID、`aM≤Z_j≤M`、`z=E[Z_j|h]`，其中 `M=M_{t+1}`。取独立正几何 N：

\[
P(N=n)=(1-r)r^{n-1},\ n\ge1,\qquad
T_t=M_t\left[1-\prod_{j=1}^{N}(1-Z_j/M)\right],\quad r=r_t.
\]

令 `q=1-z/M∈[0,1-a]`。条件独立、有界性及几何级数给出

\[
E\!\left[\prod_{j=1}^{N}(1-Z_j/M)\middle|h\right]
=E[q^N]=\frac{(1-r)q}{1-rq}.
\]

所以

\[
E[T_t|h]=M_t\frac{1-q}{1-rq}=\frac{z}{\beta_t+c_tz}=f_t(z).
\]

每个因子在 `[0,1-a]` 且 N≥1，因此逐样本 `aM_t≤T_t≤M_t`。每个 child 先执行真实条件转移，再独立递归抽取子估计器，有限深度归纳得到 `E[T_t|h]=W_t(h)`。这是无截断随机树的人口无偏性解析定理，有限模拟不能证明它。

相关另一身份：若 `K=N-1`，则 `Z_0/β_t × ∏_{j=1}^K(1-Z_j/M)` 的期望也是 f(z)，但其通用包络仅为 `[0,M/β_t]`。v1 使用 complement 形式，以保留严格正下界和较小上界。

## 4. 硬截断的精确目标

执行版本使用 `N_L=min(N,L+1)`。概率为

\[
P(N_L=n)=(1-r)r^{n-1}\ (1\le n\le L),\qquad P(N_L=L+1)=r^L.
\]

尾质量完整保留。达到 cap 是估计器定义，不是失败，不重抽、不改成零。仍有同一正样本包络。直接有限求和给出

\[
E[T_{t,L}|h]=f_t(z)\left[1-\{r_t(1-z/M_{t+1})\}^{L+1}\right]=:f_{t,L}(z).
\]

右式虽写成有理式，实际与次数 L+1 的有限多项式完全相同。递归 capped 估计器精确对应

\[
J^L_T=g,\qquad J^L_t(h)=f_{t,L}(E[J^L_{t+1}(H')|h]).
\]

它对 `J^L` 无偏，一般不对 W 无偏。`f_{t,L}` 是有限个单调乘积期望的正加权和，故单调；且 `f_{t,L}≤f_t`。

### 4.1 统一单侧偏差

令

\[
\ell_t=\frac{\beta_t}{(\beta_t+c_taM_{t+1})^2},\quad
e_t=M_t[r_t(1-a)]^{L+1},\quad B_T=0,\quad B_t=\ell_tB_{t+1}+e_t.
\]

则对所有允许完整状态及满足同一假设的转移核，`0≤W_t-J^L_t≤B_t`。证明：真实和 capped child means 均在 `[aM_{t+1},M_{t+1}]`，均值差在 `[0,B_{t+1}]`。该区间内 `f'_t≤ℓ_t`，且 `0≤f_t(z)-f_{t,L}(z)≤e_t`。分解

\[
f_t(m)-f_{t,L}(j)=[f_t(m)-f_t(j)]+[f_t(j)-f_{t,L}(j)]
\]

并归纳即可。该界没有假设神经梯度平滑常数。

### 4.2 三期确切常数

`c=1/16,β=1,g∈[1/2,1]` 给出

\[
(M_0,M_1,M_2,M_3)=(16/19,8/9,16/17,1),\quad (r_0,r_1,r_2)=(1/19,1/18,1/17).
\]

根样本包络是 `[8/19,16/19]`，人口 W 的更紧先验是 `[16/35,16/19]`。L=4 时

\[
B_0=14889869210549701/345873152871063405088200
\approx4.3050086677587354\times10^{-8}.
\]

B 不是估计标准误，有限根样本仍有统计不确定性。

## 5. 成本分布与硬上界

无截断节点期望子数为 `1/(1-r_t)`；截断期望子数为 `b_{t,L}=(1-r_t^{L+1})/(1-r_t)`。深度 d 的期望节点数是前 d 个期望子数之积；输出数是末层节点数；core 数为各非根层节点数之和。

本无截断三期 profile 的叶数 PGF 是正几何 PGF 的复合，仍为正几何，成功率 `p=∏(1-r_t)=16/19`。因此

\[
E[leaves]=19/16,\quad P(leaves>k)=(3/19)^k,\quad
E[core]=19/18+19/17+19/16=8227/2448.
\]

每条边有至少一个后代叶子，所以每层边数≤总叶数，`core≤3·leaves`。无截断成本 a.s. 有限、均值有限，但没有固定硬上界。未登记的 timeout/cost rejection 后只保留完成树会改变分布。

L=4 时每节点最多5个 child，单根最多125个输出、155次core。期望精确为

\[
E[leaves]=1356853680216851/1142615496339216\approx1.1874980556,
\]

\[
E[core]=1919993492706269/571307748169608\approx3.3606992008.
\]

4个独立 roots 组成一 case 时，硬上界为500输出/620core，期望约4.74999输出/13.4428core。同一固定输入的确定 encoder 图可共享；若 encoder 本身随机，必须另外冻结其条件信息集。这些都是解析操作计数，不是云端 wall time、IO、显存或训练效率测量。

一般成本 PGF：令 `A_t(s)=E[s^{N_{t,L}}]`，则叶数 `G_T(s)=s,G_t(s)=A_t(G_{t+1}(s))`；core 数 `H_T(s)=1,H_t(s)=A_t(sH_{t+1}(s))`。组件用 Fraction 复算 L=0,1,2,4 的完整整数成本分布。

## 6. 展开乘积不等于消除前缀依赖

固定已生成树形，逐层归一化 complement 相消得到

\[
T_0=M_0\left[1-\prod_{\ell\in leaves}(1-g_\ell/M_T)\right].
\]

这只是代数恒等式。叶子通过真实前缀共享而相关，树形依注册独立辅助变量分布；不能改用 IID 终端边际叶子，宣称人口递归目标不变。也不能把旧固定树的已观测终端样本冒充新条件创新。

每棵树固定 child-0 链的首叶具有原完整轨迹律。挑 utility 最大的叶子会改变输出律，必须另定义推理策略。在本固定深度、完整 shape 与模型创新独立的特殊 profile 中，条件于 shape 均匀选一叶也保持原路径律；全部叶子的平权经验测度同样具有正确期望，但叶子依然不是 IID。若将来随机 STOP 或状态相关行动改变拓扑，不能沿用这项特殊结论，需要逐层路径权重及独立 cluster 的另一个证明。

## 7. 全随机树梯度

有限 cap 下先抽完整辅助 shape A，其分布由固定 r、L 决定，与 θ、模型创新独立。条件于 A 是有限随机计算图。令 S_e 为每个实际唯一因子的正确分数、D 为其余允许 transport/显式导数。在支配、可微和正确混合表示的前提下，

\[
\nabla J^L_0=E[D_\theta T_0+T_0\sum_{e\in unique\ actual\ factors}S_e].
\]

辅助 coin 不带 θ 分数，独立 base Gaussian 不额外评分。祖先事件影响全部后代通过完整 T 系数处理；不得按后代叶数重复祖先 score。

Hepta adapter 必须保持原表示：core 事件 H 分数加存活 V implicit transport、终端 sampled-text/raw-Gaussian 分数。完整父状态 live clone 不得 detach；旧值测量 clone 不可直接替代。量化完整输出的固定 payoff 直接参数偏导不等于分布导数，不能穿过 codec 假造导数。

### 7.1 subtree baseline

条件于独立完整 shape、该边前的祖先信息和受影响 subtree 之外的创新，S_e 条件均值为零。把整个受影响 subtree 换成固定包络值并重算完整根，可得到合法 B_e，满足 `E[B_eS_e]=0`。baseline 可用独立 shape，不可用本次 H 的 Gaussian endpoint、子树后代或 target 依赖的生成选择。纯 API 能核地址和完整人口，不能独立证明 callback 真实信息来源。

### 7.2 将来 whole Gaussian proxy

同一 shape、同全部 raw 媒体、实际 sampled text 和 full-Q，可构造光滑 whole product proxy C，用

\[
(T_0-C)\sum S_G+D_{transport}C-D_{fixed}C
\]

替代媒体 Gaussian 部分，core-H/text 仍用真实 T 和合法 baseline。两种 C 的前向值必须相同。这是条件身份，当前 v1 尚无真实神经结果或方差收益证据。

### 7.3 无截断梯度需额外条件

有限均值成本本身不足以交换 θ 导数和无穷 shape 求和；还需局部一致支配或一致可积性。全域局部条件分数矩、正确可微转移和有界 payoff 可参与证明，但当前 Hepta 全域 totality/score moment 未由执行证书解决。v1 只封有限 cap 的目标与身份。

## 8. 值证书、优化与梯度差不能混用

统计单位是新独立完整 root，不是同根所有叶。`E[1/T]` 不能代替 `1/E[T]`。若 `J^L_0` 的置信区间为 `[l,u]`，则 W 的区间为 `[l,u+B_0]∩[m_0,M_0]`，utility 区间反向取倒数。不同输入、重复观察及候选选择的 alpha 必须单独注册；此包没有启动 NN 测量。

同一允许策略族中，若候选的 capped J 最优差≤ε，则人口 W 最优差≤ε+B：候选 W≤J+B，比较对象 J≤W。这不是神经全局优化算法。fresh paired D=`J_new-J_old` 满足 `W_new-W_old≤D+B_new`；合法差值上界若低于 `-τ-B_new` 可认证人口改善。原 step-admission 的独立样本、冻结身份和 alpha 支出仍必要。

小值偏差不推出小梯度偏差；小振幅高频反例仍适用。组件精确给出的有限两态 `∂J^L` 与 `∂W` 不构成神经 gradient-gap 证书。执行训练前仍需要单独的候选登记、真实梯度资格、失败分母和新鲜更新确认。

## 9. 精确组件与文献范围

`components.py` 用 Fraction/一阶 dual 检查三期两态自适应核的8个参数/cap profile、确切期望、唯一因子导数、单侧偏差与成本分布。另将两期L1的6个shape、156个joint world完全展开，raw和合法subtree baseline均得正确导数，逐叶重复祖先score被负对照检出。极端L4 shape实际调用125次数学leaf callback和155次数学transition callback。神经路径0、optimizer更新0。

随机 Taylor/geometric product 与随机化去偏已有文献，本工作不声称一般思想首创。这里只为当前已冻结 harmonic profile 推导可接完整条件树的正估计器、截断目标、单侧界和原 Hepta 唯一因子接口：

- Moka, Kroese, Juneja, *Unbiased Estimation of the Reciprocal Mean for Non-negative Random Variables*, WSC2019：<https://www.informs-sim.org/wsc19papers/035.pdf>。
- Blanchet and Glynn, *Unbiased Monte Carlo for Optimization and Functions of Expectations via Multi-level Randomization*, WSC2015：<https://web.stanford.edu/~glynn/papers/2015/BlanchetG15.html>。
- Rhee and Glynn, *Unbiased Estimation with Square Root Convergence for SDE Models*, Operations Research2015：<https://web.stanford.edu/~glynn/papers/2015/RheeG15.html>。
- Rainforth et al., *On Nesting Monte Carlo Estimators*, ICML2018：<https://proceedings.mlr.press/v80/rainforth18a.html>。

本稿不由这些论文反向推断 Hepta 有尚未验证的全域可微性。特定身份和常数在本文自包含推导，并由精确组件复算。
