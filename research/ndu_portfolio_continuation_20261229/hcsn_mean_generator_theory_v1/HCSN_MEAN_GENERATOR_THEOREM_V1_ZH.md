# 从当前 HCSN 更新代码到随机生成元：一阶矩闭合与风险不可识别

状态：SOURCE_ONLY。本稿是固定源码的数学推导；没有导入候选、执行 Torch、生成随机轨迹、训练、调用 native 或重跑已有实验。它为 NDU 输出组合提供可检验的动力学接口，不把一种潜在随机模型说成当前网络已经执行的过程。

## 1. 固定源码与问题

本稿核对以下原件的完整源码：

- pinned_upstream/model.py，13,012 B，SHA256 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3。关键函数为 channels、affine_coefficients、renewal_scan、HCSNBlock.flow_from_preact 和 HCSNStem.forward。
- pinned_upstream/config.py，4,854 B，SHA256 82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e。
- original_video_v2/patch_models.py，6,121 B，SHA256 41972e4cddc30cf28c394f92e5c223ae2365b1e1842b9bf00b91fd9a0f2a267b。

该 HCSN specialization 明确取消同层 channel rates 对本层 previous boundary 的反馈，以输入条件化的 frozen rates 获得仿射 scan。源码中的 boundary/ready 不是直接采样的离散神经元状态，events 也不是已观测的整数 spike count。需要分别回答：

1. 仿射更新对应什么连续动力学？
2. 能否构造随机神经元过程，使源码状态等于其一阶矩？
3. 这样的对应是否已经确定 NDU 所需的风险？
4. encoder 的确定性向量能否独自承担后续控制的全部初始信息？

以下先固定一个通道、一段输入、一个模型版本。令已经计算并裁剪后的 channel 值为 \(c,p,h\in[0,1]\)，不另假设金融闭式函数的未验证性质。固定
\[
r=\tfrac12,\quad k=\tfrac34,\quad
d=\frac{3c+9p}{16},\quad \nu=r+h,\quad
a_*=\frac r\nu,\quad b_*=d+\frac h4a_* .
\]
这里 \(a\) 表示 ready，\(b\) 表示 boundary 的内部状态；\(6(b-3/8)\) 才是源码向输出门传递的 boundary 特征。神经元参数 \(\nu\) 与 NDU 惩罚参数使用不同符号。

## 2. 定理一：理想仿射更新的连续流

考虑固定输入段内的常微分方程
\[
\dot a=r-\nu a,\qquad
\dot b=k\left(d+\frac h4a-b\right).
\tag{1}
\]
其时间 \(\Delta\ge0\) 的唯一解为
\[
a(\Delta)=d_a a_0+r_a,\qquad
b(\Delta)=d_b b_0+g a_0+r_b,
\tag{2}
\]
其中
\[
\begin{aligned}
d_a&=e^{-\nu\Delta},&r_a&=(1-d_a)a_*,\\
d_b&=e^{-k\Delta},&
I(\Delta)&=\int_0^\Delta e^{-k(\Delta-s)}e^{-\nu s}\,ds,\\
g&=\frac{kh}{4}I(\Delta),&
r_b&=(1-d_b)b_*-g a_* .
\end{aligned}
\tag{3}
\]
当 \(\nu\ne k\)，
\[
I(\Delta)=\frac{e^{-k\Delta}-e^{-\nu\Delta}}{\nu-k};
\]
当 \(\nu=k\)，取连续极限 \(I(\Delta)=\Delta e^{-k\Delta}\)。

**证明。** 第一式使用积分因子得到 \(a(s)=a_*+(a_0-a_*)e^{-\nu s}\)。代入第二式，以积分因子 \(e^{ks}\) 积分，常数部分给出 \((1-d_b)b_*\)，剩余部分给出 \((kh/4)I(\Delta)(a_0-a_*)\)。这正是 (2)–(3)。线性方程唯一性同时给出固定同一输入时的流半群关系。证毕。

源码 affine_coefficients 的五个系数与 (3) 对应，下一节单列近共振级数近似。输入段之间改变 \(c,p,h,\Delta\) 时，连续解是分段控制流的有序复合。源码 _compose 正是这些三角仿射映射的代数复合。平行 scan 的可组合性来自这个明确限制，不能自动移植给含本层 boundary 反馈的其他 HCSN 方程。

### 2.1 不变域与固定输入收缩

若 \((b_0,a_0)\in[0,1]^2\)，解始终位于该方块。ready 两边界的速度分别为 \(r\ge0\) 和 \(-h\le0\)；boundary 在 0 处非负，在 1 处有
\[
k(d+ha/4-1)\le k(3/4+1/4-1)=0.
\]
边界方向与唯一性给出不变性。

对接受相同外部输入系数的两条解，其差满足
\[
\dot z=
\begin{pmatrix}-k&kh/4\\0&-\nu\end{pmatrix}z .
\]
矩阵非对角元非负，两个带绝对值的行和分别不大于 \(-9/16\) 和 \(-1/2\)。最大绝对分量的上 Dini 导数于是满足
\[
D^+\|z(t)\|_\infty\le-\tfrac12\|z(t)\|_\infty,
\qquad
\|z(t)\|_\infty\le e^{-t/2}\|z(0)\|_\infty .
\tag{4}
\]
同一分段外部输入下，逐段相乘得 \(e^{-\sum_j\Delta_j/2}\) 的收缩因子。

(4) 是固定输入的单层通道结论。跨层输入会随上游状态变化，out 的稠密权重没有在此被施加收缩约束，decoder 又含 GELU/tanh。不能把 (4) 改写成整个多层网络、训练迭代或最终输出误差的同一收缩界。

### 2.2 源码近共振分支的明确余项

令 \(x=(\nu-k)\Delta\)，则
\[
I(\Delta)=\Delta e^{-k\Delta}\psi(x),\qquad
\psi(x)=\int_0^1e^{-xu}\,du .
\]
源码在 \(|x|<10^{-4}\) 时采用
\[
P_3(x)=1-x/2+x^2/6-x^3/24.
\]
逐点指数 Taylor 余项积分给出
\[
|\psi(x)-P_3(x)|\le e^{|x|}|x|^4/120.
\tag{5}
\]
因此在理想实数算术、相同 \(a_0,b_0,c,p,h,\Delta\) 下，这一分支产生的单步 boundary 误差不大于
\[
\frac{kh}{4}\Delta e^{-k\Delta}
 \frac{e^{|x|}|x|^4}{120}|a_0-a_*|.
\tag{6}
\]
ready 公式未使用该多项式。(5)–(6) 只界定截断余项，不包含浮点指数、消减、channel 裁剪、scan 重排或矩阵乘法的舍入误差。当前实际舍入上界仍需独立给出，不能因阈值小就写成代码精确等于连续流。

## 3. 定理二：与代码一阶矩相容的随机神经元族

给定任意正整数 \(K\)。令 \(A_K\) 为 \(K\) 个 ready 单元中处于 ready 状态的比例。单元从非 ready 恢复的速率为 \(r\)，从 ready 发放后离开的速率为 \(h\)。定义连续边界状态 \(B_K\) 在跳跃之间满足
\[
\dot B_K=k(d+hA_K/4-B_K).
\]
状态空间是 \([0,1]\times\{0,1/K,\ldots,1\}\)。对每个离散层上关于 \(b\) 连续可微的测试函数，其生成元为
\[
\begin{aligned}
L_Kf(b,a)={}&k(d+ha/4-b)\,\partial_bf(b,a)\\
&+Kr(1-a)[f(b,a+1/K)-f(b,a)]\\
&+Kha[f(b,a-1/K)-f(b,a)].
\end{aligned}
\tag{7}
\]
边界处为零的跳跃项不评价域外函数。总跳跃率不超过 \(K(r+h)\)，所以有限时间内非爆炸；漂移 Lipschitz 且保持方块，标准逐跳构造唯一确定这一固定模型。

若 \(E A_K(0)=a_0\)、\(E B_K(0)=b_0\)，则
\[
E A_K(t)=a(t),\qquad E B_K(t)=b(t)
\tag{8}
\]
恰为 (1) 的解，与 \(K\) 无关。任意 \(a_0\in[0,1]\) 都可通过 \(KA_K(0)\sim\mathrm{Binomial}(K,a_0)\) 得到；这只是证明所选的一种初始分布，不是当前 encoder 已输出的分布。

**证明。** 在 (7) 中分别取 \(f=a\) 和 \(f=b\)，得到
\[
L_Ka=r-\nu a,\qquad L_Kb=k(d+ha/4-b).
\]
状态与漂移有界，Dynkin 公式可取期望并微分。所得一阶矩方程即 (1)，由唯一性得 (8)。证毕。

若 \(N_K^-(t)\) 计 ready 离开事件，补偿强度为 \(KhA_K(t)\)。因此
\[
\frac{E N_K^-(\Delta)}K
=h\left[a_*\Delta+
(a_0-a_*)\frac{1-e^{-\nu\Delta}}{\nu}\right].
\tag{9}
\]
这正对应 flow_from_preact 的 events 表达式。它是每单元期望计数；并非本次运行抽样获得的计数，也不能自动替换 owner 中另行定义的 event 预算。

## 4. 定理三：同一 HCSN 均值更新不能识别 NDU 风险

由 (7) 定义平方场
\[
\Gamma_K f=L_K(f^2)-2fL_Kf .
\]
连续的一阶漂移在此相消，故
\[
\Gamma_K f
=Kr(1-a)(f(b,a+1/K)-f(b,a))^2
 +Kha(f(b,a-1/K)-f(b,a))^2 .
\tag{10}
\]
特别地，对 \(f(b,a)=a-1\in[-1,0]\)，
\[
\Gamma_K f=\frac{r(1-a)+ha}{K}.
\tag{11}
\]
虽然所有 \(K\) 都具有相同的源码一阶矩映射，平方场与 \(K\) 成反比，不能由该均值映射独自识别。

**显式反例。** 固定 \(a=1/2\)、\(h=1/2\) 和相同 \(b,c,p\)，比较 \(K=2\) 与 \(K=4\)。两者都允许确定性的初态 \(a=1/2\)，且
\[
L_2 f=L_4 f=0,\quad
\Gamma_2 f=1/4,\quad \Gamma_4 f=1/8.
\]
原型 NDU 生成项中的风险部分因而分别为
\[
-\beta(\sqrt{5/4}-1),\qquad
-\beta(\sqrt{9/8}-1).
\tag{12}
\]
在 \(\beta>0\) 时严格不同；同一 running reward、discount 和其他 NDU 项并不会消除这个区别。其中 \(h=1/2\) 也可由原 channels 达到：对非负参数 \(y\)，hit 为 \((5/8+y/2)e^{-2y}\)，在 \(y=0\) 为 \(5/8\)，严格递减到 0；中值定理给出同一输入下的 \(h=1/2\)，并使用该输入实际对应的 \(c,p\)。不假定这些初态是当前视频实验实际抽取的状态。即使限定 \(M=1,\ 0<\beta\le1\)，差别仍在既有有限状态理论的风险参数范围内。

由此，不能从代码给出的 \((b,a)\) 和 events 的一阶矩就推出唯一的真实随机生成元、真实条件方差、最优风险厌恶权重或最优输出组合。选择 \(K\) 是新增机制假设；让 \(K\) 很大可以降低这种内部发放噪声，但不能降低未知世界/目标的不确定性。把它当作提高真实任务效用的证据会混淆两类风险。

### 4.1 二阶矩提供了怎样的识别接口

仍固定输入段。记 \(V_a=\mathrm{Var}(A_K)\)、\(V_b=\mathrm{Var}(B_K)\)、\(C_{ba}=\mathrm{Cov}(B_K,A_K)\)，以及均值 \(a(t)\)。对 \(a^2,ba,b^2\) 使用 (7)，减去均值乘积的导数，得到精确闭合方程
\[
\begin{aligned}
\dot V_a&=-2\nu V_a+\frac{r+(h-r)a(t)}K,\\
\dot C_{ba}&=-(k+\nu)C_{ba}+\frac{kh}{4}V_a,\\
\dot V_b&=-2kV_b+\frac{kh}{2}C_{ba}.
\end{aligned}
\tag{13}
\]
证明中 \(B_K\) 的路径在跳跃时连续，故 \(\Gamma_K(b,a)=0\)；对 \(a^2\) 的额外跳跃项恰为 (11)。这些式子同时说明：(i) 一阶方程没有 \(K\)，二阶方程有 \(K\)；(ii) 初始协方差也是必需输入；(iii) 不读取或测量这些量就不能报告已经识别。

(13) 只对这里的固定系数与线性边界机制闭合。一般非线性 decoder 的输出分布、状态反馈 rates 和未知未来输入，不由这三个协方差自动确定。它们需要新的状态/分布建模与数据证据。

## 5. encoder 应输出状态还是初始分布

确定性内部网络仍可用于 NDU：风险可以来自未知目标、未来观察和工具结果，而不必人为加入神经元噪声。关键是用哪一个条件概率规律评估后续输出，而不是给内部状态加上随机记号。

若采用 (7) 这样的随机内部机制，encoder 至少需要输出可验证的初始信息接口，例如
\[
\mathcal E(x)
=(z_0,\ \mu_0,\ \text{known-input support},\
 \text{model/decoder version},\ \text{resource state}),
\tag{14}
\]
其中 \(\mu_0\) 是控制相关隐状态的条件分布或一个明确声明的近似；如果仅有均值/协方差，必须标出它们不足以确定的非线性条件值。此处不声称 \(\mu_0\) 已有已校准实现。

**信息压缩的必要条件。** 若两个原输入 \(x,x'\) 被压成相同 \(z\)，但某个合法未来动作序列下，其未来回报条件分布不同，那么仅依赖 \(z\) 的一个条件-law 接口不能同时精确代表二者。证明直接来自同一接口在同一参数 \(z\) 只能返回一个概率分布。若需精确 Markov 控制，encoder 的每个纤维必须保留所有决策相关的受控转移与回报规律；已有 controlled-lumping 定理处理有限状态下更强、可核对的条件。

当前视频 decoder 的完整推进状态包含各层两组 HCSN 状态以及 last frame；readout 后尚未 advance 时还包含 pending prediction。owner 的 epoch/revision、四轴余额、已发放/未确认输出及模型/费用版本影响合法动作，不能因为两条轨迹的神经均值相同就删掉。旧 E+C 与联合 owner 工作可复用，但“七种 cell 角色”不自动等于七个充分 Markov 状态。

## 6. 与 NDU 输出组合的实现关系

可以把受控过程写成由输入、生成状态、尚未交付输出和资源共同决定的状态 \(s\)，把输出模态、继续生成、停止以及付费求解作为动作。若选择这里明确声明的随机机制，则相应的连续时间候选方程应使用其真实生成元及平方场，例如形式上
\[
\partial_\tau V
=\sup_{u\in\mathcal A(s)}
 \left\{L_K^uV+r^u-\beta\big(\sqrt{1+\Gamma_K^uV}-1\big)\right\}
-\rho V-\ell\log\cosh V .
\tag{15}
\]
(15) 是待闭合的模型接口，不是本稿对一般部分观测 HJB 已完成的存在性、唯一性或策略取得证明。状态相关系数、边界处理、观察过滤、可测控制、真实成本和数值误差都必须进入后续完整问题。已完成的 finite-state jump 理论只能用于满足其明确假设的有限离散系统；不能把本稿的连续 boundary 状态偷偷当成已经离散闭合。

对当前确定性 HCSN，更直接的实现路线是保留实际 decoder 的确定性推进，把未来目标与观察的不确定性放在外部条件 law 中。已有同 capture 的 image/video 候选和原始 owner 能承载这一接口。必须分别报告：

| 层 | 可由本稿得到 | 仍需独立实证或实现 |
|---|---|---|
| 单通道 frozen 输入 | 理想连续流、方块不变性、固定输入收缩 | 当前浮点实现的整体舍入界 |
| 潜在神经元机制 | 生成元族 \(L_K\)、期望 events、二阶矩方程 | 选择/识别 \(K\) 与实际随机采样机制 |
| 多层 HCSN | 当前状态组成与仿射 scan 的适用理由 | 跨层反馈、decoder 与全模型误差 |
| 外部条件风险 | encoder 充分性所需的信息条件 | full-input 条件 law 的校准和分布变化 |
| 输出/计算控制 | 可以显式纳入停止与付费计算动作 | 真实可行状态、完整费用下的收益 |
| HIA | 可实现仿射状态核、受控跳跃/风险核和有类型的状态接口 | 整图编译、owner 原子预算与真实性能比较 |

神经元内部 \(\Delta\) 来自输入条件化的 time 层，源码配置允许每通道不同的内部持续时间。这并非已测的 host 墙钟，也不是当前输出组合协议固定八槽的任务时间。把内部 \(\Delta\) 直接作为全局效用折现钟，会改变原目标；如果还能由策略廉价调节该钟，必须另外证明不存在计费/时钟利用。既有隐式 NDU 步的非半群反例也表明，改变分步数量不能视为不改变目标的无害实现细节。

### 6.1 最小下一步接口

1. 保留当前已执行的确定性模型与所有负净收益原件；新增机制使用独立 model/law/profile identity。
2. 若研究随机内部机制，显式记录 \(K,r,k,c,p,h\)、初始 law、实际 observed state、真实 spike/recovery 计数和时间；仅记录 \(E A,E B\) 不足以识别风险。
3. 若继续确定性模型，先完成固定新数据上的完整 paired census，并把它与部署 proxy law 分开。有限索引总体的精确矩不等于 full-input 条件校准。
4. 在线控制先比较实际低费用直接执行与付费求解，持久化其真正使用的值/界/证明以及费用。原先已经完成的离线参考结果不能作为免费在线信息。
5. 再把经过识别的生成元或外部条件 law 接入 NDU 训练目标。对参数更新而言，可微仿射核、隐式 NDU 导数或权重编辑都只是优化器接口；最终判据仍是同任务、同资源、完整成本下的 held-out 全局效用。

## 7. 证明结论与来源

本稿新增的证明是：源码理想流对应、单通道不变域与条件收缩、近共振截断余项、随机生成元族的一阶矩映射、二阶矩闭合及 NDU 风险不可识别反例。没有用这些证明代替原 HCSN 的随机机制识别、全模态数据、一般策略取得或端到端实验。

原始代码身份和本次只读结果由 SOURCE_PINS_V1.json 逐件绑定。已有有限状态 NDU 与 controlled-lumping 稿作为比较范围，在该索引中另列；本稿不修改它们。

理论语境可参照 Duffie 与 Epstein 的 stochastic differential utility，以及 Merton 的连续时间组合选择。这里的神经生成对象、资源和风险机制需要自己的模型及验证，不能由金融名称直接移植出最优性：

- Duffie and Epstein (1992), Stochastic Differential Utility, Econometrica. 作者公开稿：https://people.bu.edu/lepstein/files-research/SDU1992.pdf
- Merton (1971), Optimum Consumption and Portfolio Rules in a Continuous-Time Model, Journal of Economic Theory. 出版页：https://www.sciencedirect.com/science/article/abs/pii/002205317190038X
- Bandini (2019), Constrained BSDEs Driven by a Non-Quasi-Left-Continuous Random Measure and Optimal Control of PDMPs on Bounded Domains, SIAM Journal on Control and Optimization. 出版页：https://epubs.siam.org/doi/abs/10.1137/18M1171205

这些文献支持相应的理论背景；本稿 (1)–(13) 的特定参数和风险反例来自上述固定源码与这里给出的推导，未声称文献已经证明本项目。
