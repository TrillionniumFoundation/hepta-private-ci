# 矩风险通道的有限网格接触条件：独立理论复核

## 1. 结论与审阅身份

保留历史命中通量 F，同时使用终端存活入口斜率 A 归一化时，有限空间求积的风险通道
一般只有可量化的近似接触条件，不能直接称为离散精确 C1。若 C 与实际矩映射的
入口导数一致，则其右导数恰为质量缺陷的负入口导数：

\[
P_h'(0+)=F_h'(0+)+S_h'(0+)
=-\left.\partial_x[1-F_h(x)-S_h(x)]\right|_{0+}.
\tag{1}
\]

这是整个固定有限网格映射的恒等式。小质量残差不能单独保证小入口导数残差；
停止分支返回常数 1 的零梯度也不证明右侧导数为零。

本稿为纯数学及静态审阅，未运行新的科学计算。已读取的旧语义依据为：

| 文件 | SHA-256 |
|---|---|
| moving_boundary.py | 59581a0dde71039ef11cc944bc8cbd36c9051f6e53c6ceccd2aa351906c4f25f |
| smooth_risk.py | 9b304f36bad2e6b5f0324778616c0a51899bb81c1891136db65e1dd82e71237a |
| MOVING_BOUNDARY_C1_CHANNEL_THEORY.md | 93477f14fc6cf4ff0b13b1aacfba6eda6b897506ed50a8aa53290edd0c8c3f21 |

旧源均未修改。新的 moment 实现及协议在首轮推导时尚未落盘，本稿不充当其已冻结或
已运行的证明。

## 2. 连续定义与导数含义

对 q≥0，定义

\[
\psi_q(t)=\int_0^t e^{-qu}du,\quad
L_q(x)=\mathbb E[\psi_q(\tau_x)1_{\tau_x\le T}],
\quad A_T=\partial_xS_T(0+),\quad C_q=\partial_xL_q(0+).
\]

C 的导数是对初始距离 x 求导，不是对 q 求导；整条相对边界及 profile 保持固定。
连续模型有

\[
L_q=\int_0^T e^{-qt}(S_t-S_T)dt,\qquad
C_q=\int_0^T e^{-qt}(A_t-A_T)dt>0.
\]

q=0 直接取 psi_0(t)=t，不需要先求 F−G 再除 q。连续模型的 C1、值域和单调性还
依赖完整半轴核及存活比性质。截断后的未来存活函数不必随状态单调，不能仅凭正
求积权重把连续 TP2 证明原样用于有限网格输出。

## 3. 全部空间投影的质量与入口缺陷

取 N 个片段及固定正空间权重。第一段从 x 出发，后续第 j 段从网格质量 m_j(x)
出发。H_j、R_j 是局部解析命中与存活概率，H_j+R_j=1。旧历史通量语义为

\[
F_h(x)=H_0(x)+\sum_{j=1}^{N-1}m_j(x)\cdot H_j,
\quad S_h(x)=m_{N-1}(x)\cdot R_{N-1}.
\tag{2}
\]

N=1 时 S_h=R_0(x)。这里终端存活使用最后一段的局部解析存活积分，并非再做末端
空间截断后的密度权重和；这与当前 first_passage 源码一致。

内部折点投影前存活质量减去投影后质量为

\[
d_1=R_0(x)-m_1\cdot1,\quad
d_j=m_{j-1}\cdot R_{j-1}-m_j\cdot1\ (2\le j<N).
\]

逐段相消得到

\[
\varepsilon_M(x):=1-F_h(x)-S_h(x)=\sum_{j=1}^{N-1}d_j(x).
\tag{3}
\]

这是精确局部函数的实数算术等式。binary64 应另留局部 H+R−1 与累加舍入剩余差，
不能把它们都称为截断尾概率。精确截断积分给 d_j≥0；有限 Gauss 求积可能使小的
投影缺陷带正负号。

令 v_j=partial_x m_j(0+)。第一入口核为

\[
\partial_xk_{a_0}(h_0;0,y)=\frac{2y}{\sigma^2h_0}
\frac{e^{-(y-a_0h_0)^2/(2\sigma^2h_0)}}{\sqrt{2\pi\sigma^2h_0}},
\]

后续经同一核与空间权重传播。于是

\[
F_h'(0+)=-A_{h_0}^{affine}+\sum_{j=1}^{N-1}v_j\cdot H_j,
\quad A_h:=S_h'(0+)=v_{N-1}\cdot R_{N-1},
\]

\[
\varepsilon_E:=F_h'(0+)+A_h=-\sum_{j=1}^{N-1}d_j'(0+).
\tag{4}
\]

N=1 时以上入口公式简化为 F_h'=-A_h0_affine、A_h=A_h0_affine，内部跳差为空。

应同时保存直接 F_h'+A_h、逐折点有符号入口跳差及其和。最大相对跳差不能替代
有符号总和。质量尾界或几个正 x 的质量测试不能不经证明就通过求导变为入口误差界。

## 4. 实际归一化与右导数

设使用的归一化为 A_*、C_*，实际矩映射入口导数为 C_h^act。令

\[
P_h=F_h+(A_*/C_*)L_h,\quad
\delta_A=A_*-A_h,\quad\delta_C=C_h^{act}-C_*.
\]

完整右侧接触残差为

\[
r_0=P_h'(0+)=\varepsilon_E+\delta_A+(A_*/C_*)\delta_C,
\tag{5}
\]

\[
|r_0|\le|\varepsilon_E|+|\delta_A|+(|A_*|/C_*)|\delta_C|\quad(C_*>0).
\]

若 A_*=A_h、C_*=C_h^act，r0=epsilon_E 通常非零且与 q 无关。小 q 稳定化本身不
消除空间入口缺陷；不同时间公式造成的 delta_C 也必须保留。入口值匹配应另记录
F_h(0+)−1+(A_*/C_*)L_h(0+)。局部解析式通常令该值为零，但 stopped 分支返回值
不能替代正侧公式的右极限。

## 5. 历史命中矩与存活积分矩的差别

先只离散空间，令每段时间积分精确。L_h^flux 使用历史命中分布，而
L_h^surv=integral exp(−qt)(S_h(t)−S_h(T))dt。S_h(t) 在内部空间投影处损失 d_j，
Stieltjes 分部给

\[
L_h^{surv}-L_h^{flux}=\sum_{j=1}^{N-1}\psi_q(t_j)d_j(x),
\tag{6}
\]

\[
(L_h^{surv})'(0+)-(L_h^{flux})'(0+)
=\sum_{j=1}^{N-1}\psi_q(t_j)d_j'(0+).
\tag{7}
\]

有限时间求积还会加入各自积分误差。因此不能把存活积分 C 无诊断地归一化历史
命中矩，并认为 C 必然是该离散矩的入口导数。q=0 时右侧权重为 t_j，差别依然存在。

历史矩可以逐段保留正权重语义。若局部 M_q(y;a,h)=E_y[psi_q(tau)1_(tau≤h)]，
第 j 段的全局时钟贡献是

\[
m_j\cdot\{\psi_q(t_j)H_j+e^{-qt_j}M_{q,j}\},
\tag{8}
\]

来自 psi_q(t+u)=psi_q(t)+exp(−qt)psi_q(u)。q=0 时即 t_jH_j+M_0。
把 F 改成 1−S 会将投影损失当作命中，已经改变旧 F 语义，应明示为另一数值映射。

## 6. hybrid 首段及整个映射的曲率

令 phi(z)=integral_0^1 exp(−zv)dv、b=a²/(2sigma²)。局部矩有分解

\[
M_q(x)=e^{-ax/\sigma^2}\left[M_{flat}(x)
+\frac{2x}{\sigma\sqrt{2\pi}}\int_0^{\sqrt h}
e^{-x^2/(2\sigma^2u^2)}
\{e^{-bu^2}\phi(qu^2)-1\}du\right].
\tag{9}
\]

Mflat 为零漂移、零贴现矩；Mflat=xh A_affine(−x/h) 的表达式正确。修正括号在
u=0 为 O(u²)，乘 x 的修正项在 x=0 的二阶导数为零，而 Mflat''(0+)=-2/sigma²。
固定正 u 节点求积保留

\[
M_{q,h}''(0+)=-2/\sigma^2-2aM_{q,h}'(0+)/\sigma^2.
\]

同一 u 节点的正入口积分为
2/(sigma sqrt(2pi)) sum w exp(−bu²)phi(qu²)。它与 hybrid 入口导数仅差常数求积
权重和的残差，实际 delta_C 仍应保留。后续对初始 x 的依赖均经第一段 killed 核，
而 K_xx(0,y)=−2a0 K_x(0,y)/sigma²，因此整个历史映射满足

\[
L_h''(0+)=-2/\sigma^2-2a_0L_h'(0+)/\sigma^2,
\quad F_h''(0+)=-2a_0F_h'(0+)/\sigma^2,
\]

\[
P_h''(0+)=-\frac{2A_*}{\sigma^2C_*}-\frac{2a_0}{\sigma^2}r_0.
\tag{10}
\]

这里要求边界、profile 和归一化在对 x 求导时固定，并保留解析 flat 首段。
直接把全部矩写成有限节点上的 x 乘平滑偶函数，会漏掉 flat 矩的二阶边界项；
hybrid 分解对此有明确作用。曲率等式不会把 r0 自动变为零。

## 7. hybrid 取消界的离散限定

连续修正积分中，r=(b+q)h≥0 给
exp(−r)≤exp(−bu²)phi(qu²)≤1，故解析 flat 项与负修正项的相减条件数至多
2exp(r)−1。r≤2 时约为 13.78，这是代数界而非测量。

但它不能直接覆盖“精确 Mflat 加有限 Gauss 修正”。令

\[
Q_{flat}=\frac{2x}{\sigma\sqrt{2\pi}}
\sum_iw_i e^{-x^2/(2\sigma^2u_i^2)},\quad D_h\le0.
\]

已知离散界仅为 |D_h|≤(1−exp(−r))Qflat，Qflat/Mflat 不必精确为 1，也不能不经
证明就假定小于等于 1。可保存

\[
\alpha_h=|D_h|/Mflat,\quad
\kappa_h=(1+\alpha_h)/(1-\alpha_h)\quad(\alpha_h<1),
\]

为分母留下舍入余量，或先证明 Qflat 相对积分误差再修正上界。只限制 r 与外部指数
不会单独证明有限求积仍有 13.78 上界。Mflat 下溢为零时相对比值未定义，需明确
数值域或另给绝对误差处理，不能将 0/0 判为通过。

## 8. 资格协议需要分别保留的证据

- 正距离处的 F_flux、S_terminal、L_flux、P、signed mass defect、尾界和逐折点
  质量缺陷；精炼节点/cutoff 后保留原值，不裁剪或重新归一化。
- 入口传播 F_h'、A_h、A_*、C_h^act、C_*，逐折点 signed entry jump、delta_A、
  delta_C，以及式(5)各项和 r0。分别给有单位绝对量及声明尺度下的相对量。
- 独立正侧距离序列的 (P(x)−1)/x 或正侧导数，对照预测 r0；不从 stopped 分支
  提取入口梯度。把有限差分的截断/消减误差与入口传播残差分开。
- hybrid flat 项、负修正、Qflat/Mflat、alpha_h、实际组合值及数值域拒绝；连续
  取消界与有限求积实际分量比值分开陈述。
- q=0 与极小正 q 保持同一 psi/moment 语义。F−G 仅在合适数值域作交叉诊断，
  不能依靠舍入后几乎相同的两项验证 q=0 矩。

尤其当 r0 非零时，原始曲率比值满足

\[
\frac{1-P_h(x)}{x^2}=-\frac{r_0}{x}-\frac12P_h''(0+)+o(1),
\qquad
-\frac{P_h'(x)}{2x}=-\frac{r_0}{2x}-\frac12P_h''(0+)+o(1).
\]

它们不能不带入口残差就直接比较同一曲率常数。应保存原始量和含 r0 的预测，或另报
(1−P_h+r0*x)/x² 与 −(P_h'−r0)/(2x)。这只是诊断校正，不改变算子。

保留 A 为终端存活入口斜率时，应报告 r0 及其精炼行为，使用近似接触的准确措辞。
若以后用 −F_h'(0+) 替代 A 强制离散接触，虽保留旧 F 输出，却改变归一化系数语义，
值域、单调性和数值域还需独立资格，不能悄悄替换后仍将系数称为原 A_T。
本稿未要求修改任何冻结源，也没有宣布新的 BP 或全网络训练资格。

## 9. 新理论正文的实际读回核对

推导后已完整读取 `moment_risk/THEORY_ZH.md`，本轮读取身份为
`f6c52b221421756de5530636a0fd3d4f47c40595b8033b9b8aafd44a5f99d3d9`。
同时重读其引用的严格生存导数证明 `c1_margin_edit/THEORY_ZH.md`，SHA-256 为
`0565b4af01a669eb9a43ef463c3912053df08bc8d9f05cce55006dc2c8a6c86d`。

连续 q=0 定义、严格负 margin 导数、q=0 单段矩闭式、hybrid 分解、整体 r0 和
二阶接触公式均通过独立代数核对。严格 S_T'>0 的引用证明保留了正反射项，避免
从“严格递减”错误推出导数处处非零。局部 M0 的 a≠0 闭式与 a=0 flat 式相容，
正入口 c0=erf(|a|sqrt(h)/(sigma sqrt(2)))/|a| 及其零漂移极限正确。

小 q 界也成立：epsilon=qT/2<1 时，psi_q(t)/t 与 C_q/C_0 都处于
[1−epsilon,1]，利用 0≤(A/C0)L0=P0−F≤1 得
|Pq−P0|≤epsilon/(1−epsilon)。它不要求 P 对 q 的单调方向。

正文已采纳第7节的有限 Gauss 限定，拟以实际 alpha_h≤0.9 给独立 κ_h≤19 门，
没有将连续 13.78 界当作离散保证。第8节的 r0/x 曲率诊断限定已交实现者用于
协议设计。此处核对的是所列数学正文；尚未读取最终冻结协议或实现，也没有新的
科学运行或数值资格结论。
