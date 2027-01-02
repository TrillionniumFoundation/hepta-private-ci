# M02 固定候选的新样本统计验收命题

## 结论与边界

先冻结候选预测函数、零头基线和完整评价协议，再用每来源独立新样本估计 S、A、B、Q 四个矩，可以获得对全部来源混合及允许的不变 image law 同时成立的有限 F 收益下界。四来源时只需检查 16 个矩形角点。

本稿只给条件证明和验收量。没有采集或读取新数据，没有运行 H、模型、求解器或数值实验，没有给未知样本量、误差或费用赋值。旧 64 行开发样本及原单候选 A/B 失败保留原分类，不改称 fresh holdout，也不改变原 gelsd、阈值、dtype 或候选。

最终严格验收条件是：

\[
\mathcal L_{\rm net}
=\mathcal L_{\rm stat}-K(\overline D_0+\overline D_1+\overline C)>0,
\qquad K=1+4\beta.
\]

统计项来自新样本；D0、D1 控制参考与部署的旧、新端差异；C 控制真实非负费用。所有预算都须覆盖声称的完整分布家族，缺项时不能记为通过。

## 1. 固定对象与数据条件

以开发信息的 sigma-field \(\mathscr D\) 表示训练、旧 OOF、旧验证及所有影响选择的信息。条件于它，须固定：候选函数 p(x)、零头 p0(x)=0、完整 checkpoint/前处理/特征提取/dtype/后处理/评价入口；有效坐标和归一化规则；有限来源族 \(\mathcal G=\{1,\ldots,G\}\) 及其总体 \(P_g\)；每来源样本数 \(n_g\ge1\)、置信预算、语音 mass \(m\in(0,1]\)、\(0\le\beta\le1/4\)。

只在旧 64 行 H 表上定义的输出表，还不是新输入上的 p(x)。新样本验收须先固定完整预测函数，不能从两个头张量和固定 H 回放自动取得该资格。m=0 时参考两端完全相同，本稿不将其包装为严格正收益情形。

每个样本的固定有效集合 J 非空，记 \(\overline f=|J|^{-1}\sum_{j\in J}f_j\)。要求 \(|t_j|\le1, |p_j|\le1\)。沿用项目冻结的质量：

\[
Y_s=-\frac14-\frac12\overline{(t-sp)^2},\quad 0\le s\le1.
\]

−1/4 是原质量偏移，与实际执行费用分开；可核已审 R1 worker 514–516 行及更早共同输出源码。定义：

\[
y_0=-\tfrac14-\tfrac12\overline{t^2},\quad
u=\overline{tp},\quad v=\overline{p^2},\quad z=y_0u,
\quad Y_s=y_0+su-s^2v/2.
\]

| 逐样本量 | 来源总体矩 | 确定范围 | 范围宽度 |
|---|---|---|---:|
| y0 | \(S_g=E_g y_0\) | \([-3/4,-1/4]\) | \(1/2\) |
| u | \(A_g=E_g u\) | \([-1,1]\) | 2 |
| y0·u | \(B_g=E_g(y_0u)\) | \([-3/4,3/4]\) | \(3/2\) |
| v | \(Q_g=E_g v\) | \([0,1]\) | 1 |

B 是每个样本先乘再平均，不是 Sg·Ag。坐标可以相关，坐标数不是独立样本数。改变质量或归一化定义须重新建立这些范围。

条件于 \(\mathscr D\)，每来源要求 \(X_{g1},\ldots,X_{gn_g}\overset{\rm iid}{\sim}P_g\)，且这批样本独立于候选选择信息。来源间独立不是 union bound 的必要条件；来源内条件 iid 是实质要求。n_g 计独立抽样单位，不能拿簇内片段、坐标数或重复推理次数替代说话者/会话等真正独立单位。总体、有效样本条件及排除规则须预先确定；不得事后删去或裁剪不利、越界、非有限观测。

对任意 \(\pi\in\Delta_G\)，语音质量有 mass m，按 pi 混合来源。image 有 mass 1−m，其 law \(\nu\) 可任意支持于 [-4,0]，但参考旧、新端必须使用同一 law。沿 s∈[0,1] 语音质量位于 \([-9/4,-1/4]\)，image 不变，故总体在 [-4,0]。目标是总体泛函：

\[
F(Y)=EY-\beta(\sqrt{1+\operatorname{Var}Y}-1).
\]

经验 F 正号本身不证明总体收益。

## 2. 四个矩的同时置信区间

由新样本计算精确样本均值 \(\widehat S_g,\widehat A_g,\widehat B_g,\widehat Q_g\)，其中 \(\widehat B_g=n_g^{-1}\sum_i y_{0,gi}u_{gi}\)。给定预先固定的 \(\delta_{\rm mom}\in(0,1)\)，令：

\[
h_g=\sqrt{\log(8G/\delta_{\rm mom})/(2n_g)}.
\]

四个区间分别以样本均值为中心，半径为：

\[
r_{S,g}=\tfrac12h_g,\quad r_{A,g}=2h_g,\quad
r_{B,g}=\tfrac32h_g,\quad r_{Q,g}=h_g,
\]

再与表中确定支持相交。端点记为 Sg−、Sg+，其余同理。

**覆盖证明。** Hoeffding 原论文 Theorem 2、式 (2.6)，分别用于 X、−X，给出 [a,b] 上独立变量均值的双侧界：[1]

\[
P(|\overline X-EX|>r)\le
2\exp[-2nr^2/(b-a)^2].
\]

取 r=(b−a)h_g，每项失败概率至多 \(\delta_{\rm mom}/(4G)\)。对 4G 项取 union bound：

\[
P(\mathcal E\mid\mathscr D)\ge1-\delta_{\rm mom},\quad
\mathcal E=\{\forall g:\ S_g\in I_{S,g},A_g\in I_{A,g},
B_g\in I_{B,g},Q_g\in I_{Q,g}\}.
\]

四矩共用样本、相互相关不影响此证明；对开发信息积分后也得到无条件覆盖。

若计算只得到 \(\widetilde M_g\)，并有可信误差界
\(|\widetilde M_g-\widehat M_g|\le\eta_{M,g}\)，使用半径 \(r_{M,g}+\eta_{M,g}\) 再与支持相交。未知 eta 不能填零。浮点 log、sqrt、角点运算也须保守向外取界，严格正号用下界的保守下端判定。支持相交是在收紧区间，不是修改原观测。

### 2.1 预先证明的小输出上界 rho

若看 fresh 样本前，已对全部允许输入证明并冻结 \(|p_j(x)|\le\rho\le1\)，则 A、B、Q 的支持可分别收紧为 \([-\rho,\rho]\)、\([-3\rho/4,3\rho/4]\)、\([0,\rho^2]\)。四项半径变为：

\[
\tfrac12h_g,\quad2\rho h_g,\quad\tfrac32\rho h_g,\quad\rho^2h_g.
\]

同一个 4G 项 union bound 成立，保留配对小步的浓缩尺度。rho=0 时后三矩确定为零，参考增益也为零。

例如，对实数 affine+tanh 头，若整个允许输入域有 \(\|H(x)\|_\infty\le1\)，则
\(\rho=\max_j\tanh(\|W_j\|_1+|b_j|)\) 是数学上界。实际浮点算子须另有保守算术/tanh 误差或平台界；理想公式不自动是机器证明。本稿没有读取权重或计算 rho。旧 64 行、fresh 样本的最大值都不能代替全允许域上界。没有较小有效上界时可保留 rho=1。后文继续使用有效的输出路径曲率 \(1+8\beta\)，不替换成 tanh 参数路径的常数。

## 3. 全部混合与 image law 的矩形外包

固定共同事件 \(\mathcal E\)。对任意 \((\pi,\nu)\)，令 \(\mu_0,\sigma_0^2\) 是零端点均值、方差，定义：

\[
\mu_-=m\min_g S_g^- -4(1-m),\qquad
\mu_+=m\max_g S_g^+.
\]

因为 image 均值在 [-4,0]，对全部 pi、nu 同时有
\(\mu_0\in[\mu_-,\mu_+]\subset[-4,0]\)。
又对 [-4,0] 上的变量，
\(\operatorname{Var}Y\le E(Y+2)^2\le4\)。令
\(\theta_0=\beta/\sqrt{1+\sigma_0^2}\)，则：

\[
\theta_0\in[\beta/\sqrt5,\beta]\subset[4\beta/9,\beta].
\]

后一包含关系可由 \(80\le81\) 验证。记
\(\Theta=\{4\beta/9,\beta\}\)、\(M=\{\mu_-,\mu_+\}\)。
该矩形只是实际耦合 \((\mu_0,\theta_0)\) 的外包，不假定均值、方差、pi、image law 相互独立。

## 4. 有限 F 收益及 4G 角点

### 4.1 一阶项

定义 \(a_Y=1-\beta(Y-EY)/\sqrt{1+\operatorname{Var}Y}\)，则：

\[
DF_Y[h]=E[a_Yh].
\]

s=0 时语音端 \(Y'_0=u\)，image 导数为零，因此：

\[
F'(0)=m\sum_g\pi_g[(1+\theta_0\mu_0)A_g-\theta_0B_g].
\]

这解释了 B 不能由平均 MSE、A 或 S·A 代替。

### 4.2 整条输出路径的二阶下界

由总体值域和 beta 约束，\(0\le a_Y\le K=1+4\beta\)。Hessian 为：

\[
D^2F_Y[h,h]=-\beta\left[
\frac{\operatorname{Var}h}{\sqrt{1+\operatorname{Var}Y}}
-\frac{\operatorname{Cov}(Y,h)^2}{(1+\operatorname{Var}Y)^{3/2}}
\right].
\]

Cauchy 使方括号非负，且不超过 \(Eh^2\)，所以：

\[
-\beta Eh^2\le D^2F_Y[h,h]\le0.
\]

一个语音样本上，
\(Y'_s=u-sv=\overline{p(t-sp)}\)、\(Y''_s=-v\)。
因 \(|t-sp|\le2\)，Cauchy 给出
\((Y'_s)^2\le\overline{p^2}\overline{(t-sp)^2}\le4v\)。
链式法则得到：

\[
F''(s)=E[a_{Y_s}Y''_s]+D^2F_{Y_s}[Y'_s,Y'_s]
\ge-(K+4\beta)m\sum_g\pi_gQ_g
=-(1+8\beta)m\sum_g\pi_gQ_g.
\]

积分余项 \(\int_0^1(1-s)\,ds=1/2\)，遂有：

\[
\boxed{
F(Y_1)-F(Y_0)\ge
m\sum_g\pi_g\left[
(1+\theta_0\mu_0)A_g-\theta_0B_g
-\frac{1+8\beta}{2}Q_g
\right].
}
\]

这是用抽象输出路径 s·p 比较同一固定 p 的端点，不要求模型参数缩放能实现 s·p，也不宣称 tanh(sz)=s·tanh(z)。

### 4.3 区间代入与有限角点

矩形上 theta≥0，且 \(1+\theta\mu\ge1-4\beta\ge0\)。因此真实括号量至少是：

\[
(1+\theta\mu)A_g^--\theta B_g^+
-\frac{1+8\beta}{2}Q_g^+.
\]

A 取下端，B、Q 取上端；各方向来自系数符号。该表达式对 theta、mu 分别仿射，矩形内的值是四角点值的凸组合。即使 A 下端为负，四角点取 min 仍有效。

定义：

\[
\ell_g=\min_{\theta\in\Theta,\mu\in M}
\left[(1+\theta\mu)A_g^--\theta B_g^+
-\frac{1+8\beta}{2}Q_g^+\right],
\quad
\boxed{\mathcal L_{\rm stat}=m\min_g\ell_g.}
\]

对任意 pi，\(\sum_g\pi_g\ell_g\ge\min_g\ell_g\)。所以：

\[
\boxed{
P\!\left(
\forall\pi\in\Delta_G,\ \forall\nu\text{ supported in }[-4,0]:
F_{\pi,\nu}(Y_1)-F_{\pi,\nu}(Y_0)\ge\mathcal L_{\rm stat}
\mid\mathscr D
\right)\ge1-\delta_{\rm mom}.
}
\]

同一个随机下界覆盖无限混合族，不需要对无穷多个 pi、nu 再分配失败概率；共同事件已覆盖这个下界使用的每来源四个矩。G=4 时共有 16 个角点。

与旧分离写法一致、稍保守的替代下界为：

\[
m\min_{g,\theta,\mu}[(1+\theta\mu)A_g^--\theta B_g^+]
-\frac{1+8\beta}{2}m\max_gQ_g^+.
\]

它不超过逐来源联合界。非正下界只表示未获严格收益认证，不能单凭此证明真实收益非正。

## 5. 两端误差及真实费用

### 5.1 Lipschitz 转移

若 Y、Z 使用同一概率空间且在 [-4,0]，连接线段也在该范围。用 \(|a_Y|\le K\) 沿线段积分：

\[
|F(Y)-F(Z)|\le K E|Y-Z|.
\]

设参考质量为 \(Y_b^{\rm ref}\)，实际未扣费部署质量为 \(Y_b^{\rm dep}\)，b=0,1。它们须使用同一输入、目标、mask 和概率权重，并对全部 pi 与允许 image law 有：

\[
E|Y_0^{\rm dep}-Y_0^{\rm ref}|\le\overline D_0,\qquad
E|Y_1^{\rm dep}-Y_1^{\rm ref}|\le\overline D_1.
\]

D 可包括特征、量化、实际算术和损失求值差异。有限样本或一个 pi 上观察到相等，不证明整个总体家族上的 D 为零。若统计阶段以实际预测浮点字定义 p，质量求值误差仍须按实际口径处理。

### 5.2 真实非负费用

设 c≥0 已按预先固定的规则转为质量量纲，并有 \(Ec\le\overline C\) 对整个分布家族成立。所有参考、部署和扣费质量都须在 [-4,0]，则：

\[
\boxed{
F(Y_1^{\rm dep}-c)-F(Y_0^{\rm dep})
\ge\mathcal L_{\rm stat}
-K(\overline D_0+\overline D_1+\overline C).
}
\]

未知延迟、计算、I/O、传输、授权、结算费用及转换系数不能填零；一次运行的资源限额不是实际费用上界的测量证明。

若两端分别有 c0、c1≥0，\(a_Y\ge0\) 给出
\(F(Y_0^{\rm dep}-c_0)\le F(Y_0^{\rm dep})\)。
因此只用新端全部费用 c1 的上界仍得到上述保守比较。这里没有把未知 c0 赋零，只是放弃基线扣费的有利项。要使用“仅增量费用”或抵消随机共用费用，须另证其耦合和适用关系。

### 5.3 按来源组成统一预算

若每来源上界 \(d_{0g},d_{1g},c_g\) 控制旧端误差、新端误差、新端费用，且 \(r_I\) 统一控制全部允许 image law 上的对应总项，则：

\[
\overline R=
m\max_g(d_{0g}+d_{1g}+c_g)+(1-m)r_I
\]

是总预算的上界，故可取
\(\mathcal L_{\rm net}=\mathcal L_{\rm stat}-K\overline R\)。
还可在每个 ell_g 内先扣该来源的 K 倍预算，再取 min，另扣 image 项，得到更紧的有效界。

“参考 image law 不变”不自动使实际 image 误差与费用为零。任何零项都须来自完整相等或零费用证明。

若 D、C 也从样本估计，须另有有效同时覆盖事件，例如：

\[
\delta_{\rm mom}+\delta_{\rm transfer}+\delta_{\rm cost}
\le\delta_{\rm total}.
\]

这些事件无需独立。只有样本均值、没有有界性或有效尾部/置信设计，不能当作总体费用上界。本稿不给未知费用分布、样本量或预算赋值。

## 6. 自适应选择与资格边界

- 开发阶段可以自适应；最终候选必须独立于本次新样本。参与拟合、选阈值、挑候选、挑来源或挑 mask 的样本不能再当本命题的 fresh 样本。
- 看新验收结果后改候选，原事件不能原样转授。可另取独立新样本，或事先声明一个与该验收集独立的有限候选族，进行共同覆盖。
- 对事先固定的 J 个候选，简单有限族扩展将 log 中的 8G 改为 8GJ，保留全部候选/来源/矩；然后可在共同覆盖事件内选择。J 不能事后只计“最终保留一个”，也不能代表未预定的任意自适应模型族。
- 本稿采用固定 n。看到正号就停、追加直到通过、失败后无预算反复检验，均不在这个固定样本界内。序贯验收需要另有明确有效的覆盖设计，本稿未启用。
- 来源族须有限且预先定义。全 pi 只覆盖这些相同总体的任意混合，不覆盖未列来源、分布漂移或新类别。
- image law 可任意，是因为参考两端不变且有统一范围；这不授予 image 改动或新类别增益资格。
- 共同事件建立后选择 pi 仍在全 pi 结论内；改候选、改总体或改评价目标则属于不同问题。
- 来源内 iid 是实质假设。文件名、hash、常规 train/test 划分本身不能证明簇内独立。抽样层级不符时应改变设计，而不是增加名义 n。

这些条件不抹去旧开发结果的原有意义；它们明确区分开发证据与新总体验收。

## 7. 必须保存的验收量

| 类别 | 必须记录 |
|---|---|
| 冻结对象 | 完整候选与零头身份，前处理/特征/mask/质量口径，来源总体定义，开发信息与新抽样隔离证据 |
| 统计设计 | G，各 n_g，独立抽样单位，m、beta、delta 分配，固定时间及适应性变更 |
| 输出范围 | rho 及其全允许域证明；理想函数与实际浮点算子的覆盖边界 |
| 样本原件 | 来源、独立单位 ID、有效坐标、目标及实际预测身份；协议失败与拒绝样本的记录 |
| 四矩 | S_hat、A_hat、B_hat、Q_hat 及其 eta；B 的逐样本乘积口径 |
| 置信区间 | 各 h_g 的保守值、支持、各上下端，log/sqrt 的保守数值方法 |
| F 下界 | mu 两端、theta 两端、全部 4G 角点、每来源 ell_g、L_stat |
| 部署和费用 | 两端统一差异、真实费用定义/量纲/统一上界、image 项及相应置信预算 |
| 验收结果 | 总失败预算、保守 L_net 和严格正号；数学界、测量事实及生产资格分别列出 |

顺序是先冻结预测和抽样协议，获得独立样本，核来源和范围，计算四矩及同时区间，计算全部角点，最后扣除真实统一误差与费用预算。本稿没有产生其中任何新数值结果。

ACCEPTANCE_QUANTITIES.json 提供符号公式及空值字段；它是规范，不是通过回执或数据/模型执行任务。未知字段保留 null，不借用旧64样本数或开发误差代填。

## 8. 来源与证明口径

[1] Wassily Hoeffding (1963), “Probability Inequalities for Sums of Bounded Random Variables,” Journal of the American Statistical Association 58(301), 13–30。Theorem 2、式 (2.6)，印刷页16。[原始论文扫描](https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf)；[出版 DOI：10.1080/01621459.1963.10500830](https://doi.org/10.1080/01621459.1963.10500830)。本次直接查看原文印刷页15–16，不依赖二手摘要建立概率界。

项目质量定义来自已完整独审的 R1 worker，SHA256：
6871040103a46d75a5aeb941ad6db62f66167fd4ce34ed001b0f7af5fc37fac8。
该候选的实际执行及失败由根代理单独保留，本稿只引用源码定义，没有读取其特征或预测数组。

F 的导数、Hessian、有限余项、角点化、rho 推论和费用转移均在正文中证明。根代理共同参数方向文档最终版 SHA256：
9abecff7742b87be121ab56355327aabf153ed7e17695d271ab9e354720b03c1。
其同一输入/目标/mask/概率及统一双端误差条件继续保留；本稿 s·p 输出路径与该文 tanh 参数路径的作用不同，常数和资格互不替换。

## 9. 当前交付性质

本稿完成一个可据以注册未来验收的统计命题，未新增权重分析、参数构造、训练或新样本采集。当前没有给出 n_g、rho<1、总体误差、真实费用、置信预算或 L_net 的数值，因而没有宣称统计或部署验收通过。既有开发失败和所有此前资格边界原样保留。
