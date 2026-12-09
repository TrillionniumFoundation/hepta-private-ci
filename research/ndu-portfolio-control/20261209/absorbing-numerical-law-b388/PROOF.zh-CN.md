# 数值失败吸收输出律：新 profile 的定义、递归目标与接纳保证

这份证明定义一个独立的新生成语义。它没有修改已有 numerical-v5、旧四路径交付守卫、旧目标、旧训练或已封 RR 资格。随附程序只执行有限原子上的精确有理组件，神经路径和 optimizer 更新均为0。数学接口在下述有限 primitive 合同下闭合；真实 Hepta 的全部数值拒绝站点、工作上界和新 tagged-output 接线仍需另外实现并审查。

## 1. 先定义完整的随机程序

公共输入 x 包含原多模态输入及可公开信息。参数 θ、完整 encoder/core/decoder/emission/codec 源、后端数值语义、创新分布、固定三次 shared 后 STOP 的计划，以及下面的数值失败规则在评价之前共同冻结。全部 target Q 只属于评价端，不传入生成、数值拒绝判断或辅助 RR shape。

正常输出空间为原完整 joint 多模态空间 \(\mathcal Y\)。新增一个单独原子：

\[
\overline{\mathcal Y}=\mathcal Y\sqcup\{\bot\}.
\]

数值失败记录保留 code、具体源码站点、发生 primitive、逻辑时钟、已用工作额度、模型/输入/profile 身份。所有这些记录在科学输出空间中对应同一个 \(\bot\)，不会把不同错误字符串或不同模型 hash 当作不同语义输出。

### 1.1 明确的有限 primitive 假设

对预先验证的模型、输入、状态域，要求：

1. encoder、每次 core、最终 STOP/decoder/emission/canonical codec 分别具有冻结的有限整数工作上界。所有循环、求解迭代、随机采样内部迭代和影响终止的操作都在其合同中；进入一段工作前先扣除对应额度。只在函数外放一个计数器不满足本条件。
2. 每个 primitive 是可测的、在该工作上界内终止的映射，返回合法状态/真实完整正常 payload，或返回一个已审查站点的有类型数值拒绝。原支持域外数值、非有限值、已注册求解失败、算法工作额度耗尽可以属于拒绝。它们的判定只使用该 primitive 已有信息。
3. 未注册异常、结构/身份错误、程序错误、外部内存分配或执行平台故障不靠 `except Exception` 改名成数值输出。若它们在声称的有效域可达，primitive 的全定义性尚未证明，资格中止。
4. 状态、dtype、张量形状、随机流、编解码规范及 primitive 合同一起冻结。复制父状态、分枝创新独立性及外部熵合同仍需实际 adapter 保障。

**定理1（新生成律的存在）。** 在上述合同下，先执行 encoder，再执行最多三次 core 和一次 terminal primitive；第一次已注册数值拒绝后进入吸收状态，后续不调用生成 primitive。该程序在至多

\[
C_{enc}+3C_{core}+C_{term}
\]

个注册工作单位内得到 \(Y_\theta(x,\xi)\in\overline{\mathcal Y}\)，并是 x、θ、创新 ξ 的可测函数。因此其推前概率律 \(\overline P_{\theta,x}\) 是概率为1的完整输出律。

**证明。** 有限个可测 primitive 的复合和按可测拒绝事件的分段映射可测。每条路径只进入有限个 primitive，每个 primitive 有确定上界。拒绝分枝直接返回 \(\bot\)，其余分枝最后返回合法正常输出；没有遗漏正概率的随机世界。工作上界按最坏的全部成功路径相加。证毕。

该证明不把任意 Python/Torch callback 自动变成全定义函数。`Fuel.spend` 只提供可审查的接口；不计数的死循环、无合同的原生调用或进程被杀均不在它的保证内。墙钟超时依赖环境，不能默认视为确定算法额度；要将其纳入目标，必须另冻结环境随机性与超时语义。

有限 bit 随机源与理想连续创新也须区分。若注册对象是有限 seed 经确定数值后端产生的程序，其输出律是这个有限程序的律。若注册对象是连续数学核，则需要另一组实现/近似合同。这里的 kernel 风险和 RR 值理论对任一已冻结的真实转移律成立，不自动证明二者相同。RR 的辅助几何 coin 仍需要其独立性和注册概率；生成程序全定义不等于辅助随机数算法也已资格。

### 1.2 输出与测量不是同一个事件

正常 outcome 保存真实 canonical payload，之后写入并读回全部四个正常媒体；\(\bot\) 只保存失败 manifest，不生成假的 PNG/WAV/video/text，也不拿祖先输出替代。`persist` 的两个 callback 分别服务这两种真实结果。

文件写入、读取、上传、hash 校验、target 守卫或 full-Q 数值积分失败属于测量中止。它们不能把本来正常的生成结果事后改成 \(\bot\)，尤其不能让生成律依赖 Q 是否容易被评价。测量失败保留原记录并停止，不换 seed 重抽、不跳过该世界继续只报告成功世界。

新 adapter 必须另写四个独立 **tagged outcomes** 的 guard：每个对象具有完整正常媒体回执或合法数值失败回执。已有四个真实正常交付路径的 guard 保持原义；本理论没有授权原地削弱它。

## 2. 核扩展与失败风险

设原 native joint kernel k 为可测 PSD 核，\(0\le k\le1\)、\(k(y,y)=1\)。定义

\[
\bar k(y,z)=k(y,z)\quad(y,z\in\mathcal Y),\qquad
\bar k(\bot,y)=\bar k(y,\bot)=0,\qquad \bar k(\bot,\bot)=1.
\]

**定理2（PSD、包络与失败项）。** \(\bar k\) 仍是 PSD、非负、单位对角且不超过1。若原核的 feature map 是 \(\phi:\mathcal Y\to\mathcal H\)，取

\[
\bar\phi(y)=(\phi(y),0),\qquad \bar\phi(\bot)=(0,1)
\]

作为 \(\mathcal H\oplus\mathbb R\) 的 feature map 即得证明。

固定外部目标 \(Q_x\) 没有失败质量。令 \(p_x=\overline P_{\theta,x}(\bot)\)，\(P^s_x\) 为成功条件律，\(\mu_s,\mu_Q\) 为其原核均值嵌入。若 p=1，则下面的 \((1-p)\mu_s\) 直接定义为0，不必定义零概率条件律。于是

\[
R_x=\operatorname{MMD}_{\bar k}^2(\overline P_{\theta,x},Q_x)
=\|(1-p_x)\mu_s-\mu_Q\|^2+p_x^2\ge p_x^2.
\]

所以对冻结输入律 ν，\(\mathcal R=E_\nu R_X\le\rho\) 蕴含

\[
E_\nu p_X^2\le\rho,\qquad E_\nu p_X\le\sqrt\rho.
\]

这是平均失败概率的约束，不是每个输入 \(p_x\le\sqrt\rho\)，也不是全部成功的证明。

**风险不单调反例。** 若 Q 为正常 atom a，成功总输出与 a 正交的错误 atom b，失败同样与 a、b 正交，则

\[
R(p)=(1-p)^2+1+p^2=2-2p+2p^2.
\]

全输出 b 的风险为2，一半 b、一半失败的风险为3/2。失败概率上升时 MMD 可以下降；因此不能把风险 cap 当作效用提升或成功率单调提升的替代。这个反例使用完整 PSD 核和完整 QQ，不是数值误差。

### 2.1 四输出无偏风险依然成立

给定 x，从新完整律独立取四个 tagged outcomes \(Y_1,\ldots,Y_4\)，定义

\[
\widehat R=\frac16\sum_{i<j}\bar k(Y_i,Y_j)
-\frac12\sum_iE_Q\bar k(Y_i,T)+E_{Q\otimes Q}\bar k(T,T').
\]

逐项积分给出 \(E[\widehat R\mid x]=R_x\)。失败样本不丢弃，且多个独立失败 outcome 可以有相同数值 \(\bot\)；相同数值不破坏独立性。样本范围仍是

\[
-1/4\le\widehat R\le1+QQ(x)\le2.
\]

证明沿用 Hilbert 恒等式

\[
\widehat R=\|\bar\phi_n-\mu_Q\|^2-
\frac{\bar d-\|\bar\phi_n\|^2}{n-1},\quad n=4,
\]

及非负 off-diagonal 给出的 \(\|\bar\phi_n\|^2\ge\bar d/n\)、\(\bar d\le1\)。QQ 在绝对风险 cap 中仍必须保留。全部失败时风险样本为 \(1+QQ\)，而不是0。正交四个正常 atoms、均匀 Q 的一次各一 atom 样本达到−1/4；Q为一个正常 atom、四个输出都失败时达到2。

## 3. 保留三次固定信息时钟的 harmonic NDU

注册终端 inverse utility 为

\[
g_x(y)=E_{T\sim Q_x}\frac1{1+\bar k(y,T)}\in[1/2,1],
\qquad g_x(\bot)=1.
\]

这个积分顺序与已有 profile 相同；不是 \(1/(1+E_Qk)\)。失败的 inverse 是最大值，因此终端 utility 最低；正常输出也可能达到相同最差值，不能无条件声称严格分离。

时钟 t=0,1,2 的偏好固定为 \(c_t=1/16,\beta_t=1\)。令完整历史/状态包括是否已吸收，末值 \(W_3=g_x(Y)\)，递推

\[
W_t(h)=f_t\big(E[W_{t+1}\mid h]\big),\qquad
f_t(z)=\frac{z}{\beta_t+c_tz}.
\]

这与 \(U_t=c_t+\beta_t/E[1/U_{t+1}\mid h]\)、\(W_t=1/U_t\) 等价。所有条件期望都在新 total law 下。

吸收状态后物理生成转移为 identity，但**原偏好时钟继续存在**。因此已知失败时

\[
M_3=1,\quad M_t=f_t(M_{t+1}),\qquad
(M_0,M_1,M_2,M_3)=(16/19,8/9,16/17,1).
\]

发生失败后可以直接返回 M_t，无须为了评价再运行神经网络；不能把 M_t 改成1而仍声称是原三时钟目标。encoder 在 t=0 失败时整根 W 为16/19，utility为19/16。

这是一个固定信息时钟的资格目标。正收入 c 不是实际计算量奖励，也没有证明增加空算有益。若想令提前失败后所有未来偏好变为 identity，或对资源使用收费，必须另定义偏好/时钟；本版不加入随机 STOP actor，也不把吸收解释成已学到的停止偏好。

### 3.1 全有理、可复算的例子

在每次尚未失败的 core 上，分别以 \((1/4,1/3,1/5)\) 的概率失败。全部成功后以2/3概率交付好 atom、1/3概率交付另一 atom，Q集中在好 atom，核为单位 identity。完整输出概率为

\[
P(good)=4/15,\quad P(other)=2/15,\quad P(\bot)=3/5.
\]

沿正确条件结构递推得到

\[
W_2=176/251,\quad W_1=5000/6713,\quad W_0=94352/126731.
\]

若错误地在吸收后取消剩余偏好，根值变为221840/283753。完整 proper risk 为206/225；`components.py` 对81个四输出世界全枚举，U4期望精确等于该值。

即使完整末值律相同，提前揭示好/坏与最后时钟才揭示仍会给出不同根 NDU：该例相同 good 质量4/15下，两个值分别为3568/4813与208/279。最终边际样本不能一般恢复逐层 conditional continuation。把新失败律接入神经树也必须保留实际失败时刻和完整 prefix。

## 4. 正 complement RR 可复用的范围与不能复用的部分

已封 positive-RR 的值理论仅要求有限 horizon、固定正偏好、条件独立分枝和 \(g\in[1/2,1]\)。新 tagged law 满足相同条件，因此辅助 shape 仍与模型创新独立时，L4 root estimator T 仍满足

\[
8/19\le T\le16/19,\qquad
E T=J_L,\qquad 0\le W-J_L\le B,
\]

\[
B=14889869210549701/345873152871063405088200.
\]

其证明和封存源码位于独立 `ndu-positive-rr-b388`，本目录的 `positive_rr.py` 是逐字副本。当前接口没有调用旧 `evaluate_exact` 的“真实正常媒体 leaf”合同来假装失败为正常交付。

在已知吸收节点，所有后代值都等于对应 M。product 估计器中任何 child 为 \(M_{t+1}\) 时对应 complement 为0，故整个节点值为 \(M_t\)，与正整数 child count 无关。可直接折叠已知失败节点。折叠节省真实生成调用，但账本必须区分外生虚拟 shape、实际 core 尝试、实际数值失败、正常输出、失败 manifest 和正常媒体文件。不得把原125叶上界当作实际125个正常输出。

L4 的无吸收最大成本仍是每root125个 terminal outcomes、155次core。若发生吸收，真实生成调用更少。四个独立root的固定child-0完整路径各有新生成律；首条路径若吸收就返回真实失败 tag。其四输出风险可使用本版新 guard。一个root里的多个叶子仍不能替代四个独立root。

随附精确组件在三个不同cap下，枚举一个三期数值失败模型的完整压缩 root 值分布，并验证期望等于 capped-mean 递推、population−cap单侧误差不超过原界。L4一般界由同一代数证明继承，不将有限组件当作所有神经轨迹的证明。

## 5. 全定义输出律不自动产生无偏旧梯度

### 5.1 移动拒绝边界的反例

取 \(V\sim Uniform[0,1]\)，当 \(V<\theta\) 时输出失败，否则输出与目标一致的正常 atom，\(0<\theta<1\)。于是

\[
E g_\theta=(1-\theta)/2+\theta=1/2+\theta/2,
\qquad \partial_\theta E g_\theta=1/2.
\]

对几乎每个已抽 V，if 分枝附近的 pathwise 导数为0；正常条件输出是与θ无关的固定 atom，其旧条件 score也为0。仅保留这两部分得到0，遗漏真实导数1/2。不能以“边界概率为0”为理由交换微分与积分。

若能获得完整 Bernoulli failure/success 事件的 score，则失败 score为1/θ，成功 score为−1/(1−θ)，完整 score恒等式给出

\[
\theta\cdot1\cdot1/\theta+(1-\theta)\cdot(1/2)\cdot[-1/(1-\theta)]=1/2.
\]

这说明额外的完整事件项可以在具体模型中修复身份，而不是所有吸收目标都必然不可求导。现有 Hepta 的事件H score、条件存活V transport及输出Gaussian/text表示能否覆盖新数值拒绝边界，须逐站点证明；有一个旧成功域的公式或一次实际成功不足以证明。

一般的分段模型需要检查边界贡献，这与 Lee、Yu、Yang 的 NeurIPS 2018 原始论文 Theorem 1 和 Proposition 2 所指出的问题一致。那篇论文给出其特定正则性/边界条件下的修正，并不替本项目的浮点拒绝站点证明这些条件。[论文原文](https://proceedings.neurips.cc/paper/2018/file/b096577e264d1ebd6b41041f392eec23-Paper.pdf)

若失败在第一期揭示、正常路径的终值为1/2，其三时钟根为

\[
W_0(\theta)=f_0\big((1-\theta)8/17+\theta8/9\big),
\quad W_0'(\theta)=\frac{8/9-8/17}{[1+((1-\theta)8/17+\theta8/9)/16]^2}>0.
\]

所以这一遗漏确实影响递归 NDU，而不只影响一个独立终端评分。反复换 seed 直到成功又会得到不同的条件成功律，并抹去失败概率，不是修正梯度。

### 5.2 有限执行律的导数也不能偷换

若创新只在八个有限点 \((1,3,\ldots,15)/16\) 上均匀分布，同样的拒绝规则给出分段常数的真实程序目标。在θ=2/5附近其中心差分为0，在θ=7/16处跳跃1/16。连续理想模型的导数1/2不是这个有限程序的导数。随附组件分别计算两者。

因此本 profile 只承诺值/风险定义明确和可验证更新；它不声称旧 hybrid surrogate 是新有限执行律的无偏梯度，也不声称浮点目标处处存在普通梯度。

## 6. 任意候选提出者仍可受联合 gate 保护

全局目标继续明确为输入揭示前 identity 层

\[
\mathcal W(\theta)=E_{X\sim\nu}W_\theta(X),\qquad
\mathcal U(\theta)=1/\mathcal W(\theta),\qquad
\mathcal R(\theta)=E_{X\sim\nu}\operatorname{MMD}_{\bar k}^2(\overline P_{\theta,X},Q_X).
\]

不是 \(E_XU_\theta(X)\)。候选提出者可使用过去允许的 FIT/qualification 历史、带偏梯度、有限差分或启发式搜索；数学保证不要求其梯度无偏。正式 TEST 不作为挑步材料。每个候选在新评价输入/噪声抽取之前冻结，并重新绑定新生成合同、新核扩展、新 NDU/risk 目标、ν、Q和RR profile；不能复用旧 numerical-v5 的判决或资本。

固定一对 θold、θnew，每个新IID input block对各模型取四个条件独立 L4 roots；两模型对应root可以用合法共同随机数。令D为新旧各四root均值之差，则

\[
D\in[-8/19,8/19],\qquad
\Delta\mathcal W\le E D+B_{new}.
\]

新模型四个root的固定首路径给出上述 \(\widehat R\)。两个保守null为

\[
H_N:E D+B_{new}+\tau\ge0,
\qquad H_R:E\widehat R-\rho\ge0.
\]

固定或可预测下注 \(0\le\lambda_N\le1/(8/19+B+\tau)\)、\(0\le\lambda_R\le1/(1+\sup QQ-\rho)\)，在后者分母为正的已注册范围内，乘积

\[
M_{N,n}=\prod_{i\le n}[1-\lambda_{N,i}(D_i+B+\tau)],\quad
M_{R,n}=\prod_{i\le n}[1-\lambda_{R,i}(\widehat R_i-\rho)]
\]

分别在自己的null下是非负超鞅。其条件期望证明只用完整新law、fresh blocks、样本均值身份和确定包络；不包含 proposer 的梯度。故各以αN、αR拒绝null，并要求两者都越界，错误接纳概率至多αN+αR。未来候选按已封 joint gate 的有限或无限可求和α预算支出，得到整族错误概率控制。

原生核向外区间、D上端、资本Q64向下舍入与正权bet mixture保持逐路径资本下界，仍可沿用已封 joint gate 的代数。失败核条目恰为0或1，数值计算更简单；正常核项仍需原向外区间合同。

如果候选真实没有提高 \(\mathcal U\) 至少对应τ的程度，或其绝对风险不低于ρ，错误接纳受上述概率界约束。没有越界、资源耗尽、测量中止或身份过期均保留incumbent；不把“未接受坏步”说成“必然找到好步”。初始incumbent要保证风险可行，仍需独立合法证书。

若新完整生成律和潜在统计已定义，但某次写入或测量中止，则“中止前实际发出错误证书”仍是理想检验越界事件的子集，原无条件界成立。它不意味着条件于全部测量成功之后的错误率仍≤α；也不允许丢弃失败测量后重启同一candidate的α预算。

## 7. 实现边界与下一步真实接线

本目录已完成：tagged执行/持久化接口、核扩展与逆值向外积分、完整U4风险、已知有限人口风险、三时钟吸收值、精确失败世界与边界梯度反例、RR值界和gate的组合证明。

真实实现仍需具体补全：numeric-v5每个可达数值拒绝站点及工作/迭代界；encoder与最终codec的正常域/失败域；新tagged guard和失败manifest真实读回；RR adapter对吸收节点的值折叠、随机流和实际调用计数；正常核全Q向外积分的测量合同；new/old两冻结模型在同一新profile下的新评价；fresh候选顺序gate的实际driver。

这些是真实接线与资格工作，不是新增数学身份可凭hash自动证明的事实。当前0神经/0更新结果不关闭这部分实施阻断，也不产生任何新的模型改善声明。

实际源的首轮逐站点清单另见 `SOURCE_SITE_INVENTORY.zh-CN.md` 与其JSON。特别是原core的grad/no_grad选择不同数值拒绝域；将拒绝变成输出后，该差异必须进入生成合同，不能依赖参数hash相同而忽略。

## 8. 另一个新版本可增加直接失败概率cap

本节只给后续数学方案；不修改已封a733联合gate，不执行新的门控或神经采样。若希望直接约束全局平均失败率 \(p=E_\nu p_X\le\eta\)，其中 \(0<\eta<1\)，每个新IID input block可重用新模型四个独立RR roots的固定首路径：

\[
F_i=\frac14\sum_{r=1}^4\mathbf1\{Y_{i,r}^{first}=\bot\}\in[0,1],
\qquad E F_i=p.
\]

增加第三个null和资本

\[
H_F:p-\eta\ge0,\qquad
M_{F,n}=\prod_{i\le n}[1-\lambda_{F,i}(F_i-\eta)],
\quad0\le\lambda_{F,i}\le1/(1-\eta).
\]

与前两项相同，fresh blocks使条件均值在null下非负，factor非负，因此M_F是超鞅。三个资本可以共享相同生成结果；只需 \(\alpha_N+\alpha_R+\alpha_F\le\delta_j\)，并要求三者都越界。它们之间无需独立。直接失败cap通常比风险间接给出的 \(p\le\sqrt\rho\) 更清楚，也能独立设置更严格的η。

**四个root共享同一个input，不能当作四个global IID Bernoulli。** 每个input block只有一个上述global均值增量。反例：概率1/10的bad input必然失败，其余input必然成功；同一个input的四个root虽条件独立，却给完全相同的失败indicator。若把它们当四个global独立样本，η=1/10、α=1/100时11个全成功input blocks就被误当44个独立成功，以最大bet越界；这个事件的真实概率为 \((9/10)^{11}=31381059609/100000000000\)，大于α。正确block资本在该null下合法。

对于固定单个input的另行注册目标，四个独立root可以逐个按该条件律更新失败资本；这证明的是该input的失败率，不是一般输入人口的平均cap。要获得每个input的同时cap，需对明确有限输入族另分α，或证明其他uniform方法，不能从一个global均值结论直接推出。

若每个观察block恰好F_i=0，取最大bet得到 \(M_{F,n}=(1-\eta)^{-n}\)。故此特定观测路径所需block数为

\[
\min\{n:(1-\eta)^{-n}\ge1/\alpha_F\}.
\]

以总family预算1/20、最多32个candidate、每candidate三项等分，即 \(\alpha_F=1/1920\) 为例，η=1/10、1/100、1/1000分别需要72、753、7557个独立input blocks。这些首路径本来已用于risk，新增统计不需要额外NN路径；完整block仍需原八个旧/新RR roots。此表只描述全观察为零失败的情形，不是对任意合格模型的统一成功率或样本复杂度保证。有失败记录、测量中止、预算不足和stale identity仍按原规则处理。

所有失败indicator来自已验证的真实tag；I/O错误不记为成功或失败并跳过。若将失败率条件加入最终gate，必须建立新的family身份、α拆分、freeze和结果schema，旧双capital的证据保持原声明。
