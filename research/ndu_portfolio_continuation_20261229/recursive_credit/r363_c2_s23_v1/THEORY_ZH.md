# C2：从实际非零 critic 到完整 encoder 链的 S23 物理参数更新

状态：SOURCE_ONLY。本文是独立推导、固定候选与后继实验设计；没有运行该候选，没有新增训练、参数更新、求根或 provider 任务。R362 原候选与采纳版理论均保持原件。

## 0. 所复用的实际证据

R362 已实际完成 10 fits、402 critic steps、412 训练轨迹，完整数据由 Root 正常 Colab 收集。独立 saved-only 审计已完成 3262 项断言，完整报告包 blob 236491017f11c35e1aec88a93fce0f9b2fc75978。

本候选只复用其中 C2 的实际冻结 root/terminal 系数和原点误差证书，不重新拟合。完整 C2 原始行：
18183 B / SHA256 be8ac2cb36157900d65c4f80403546d1b44daff1c14a5efb96c358bedaf7c1a2。
其原完整 CERTIFICATES.jsonl 为 68832 B / f6c169e0d4987569f91fccc514dbb6cdef49ef7cdc836ec56a80628af57d01e0。

C2 已存完整 encoder 梯度估计约 0.42817168289843216，非零误差上界约 0.08783852682353581。它们是参数点 theta=0、完整输入分布集中于 x=0 的证书。此资格没有证明这些 critic 误差界在新参数点或新输入上继续成立。

## 1. 同一目标及完整 encoder 链

保持 R362 的单步 C2 目标、风险和 NDU driver。增加一般输入记号 x，原 C2 即 x=0：

\[
z=E_\theta(x)=x+2\theta,\qquad
Y_-=z-\tfrac14,\quad Y_+=2z+\theta+\tfrac14,
\]
\[
P(-)=P(+)=\tfrac12,\qquad
g_1(y,\theta)=-\tfrac12+\tfrac14y+\tfrac18\theta.
\]

唯一非终端节点的 STOP 值固定为 \(g_0=-1\)，唯一 continue action 的 cost=0。终端层是 \(g_1\) 边界，continuation 集为空；没有另一个终端行动最大值，也没有遗漏终端直接参数导数 \(g_{1,\theta}=1/8\)。

\[
U_-(x,\theta)=-\tfrac9{16}+\tfrac{x}{4}+\tfrac58\theta,\qquad
U_+(x,\theta)=-\tfrac7{16}+\tfrac{x}{2}+\tfrac{11}{8}\theta.
\]

条件 law 固定，score 为零。输入分布也预先固定且不依赖 theta。上述 theta 同时出现在实际 encoder、实际 transition 和 terminal boundary；不是 critic 权重 w。将所有 theta 依赖展开后：

\[
\mu=-\tfrac12+\tfrac{3x}{8}+\theta,\qquad
h=\tfrac{U_+-U_-}{2}=\tfrac1{16}+\tfrac{x}{8}+\tfrac38\theta,
\qquad \operatorname{Var}(U)=h^2.
\]

取 \(\delta=\rho=1,\ \beta=\lambda=1/4\)。因此：

\[
Q(x,\theta)=1+\mu-\tfrac14(\sqrt{1+h^2}-1),\qquad
H(A)=2A+\tfrac14\log\cosh A.
\]

strict continue 时 \(A=H^{-1}(Q)>0\)，同一原始价值为
\(J_x(\theta)=-1+A(x,\theta)\)，并非另外定义的代理损失。
对完整声明输入分布 \(\pi\)，\(J_\pi(\theta)=\sum_x\pi_xJ_x(\theta)\)。
下一菜单 A 为 \(\pi=\delta_0\)，菜单 B 为 \(\pi(-1/64)=\pi(1/64)=1/2\)。

## 2. 完整区域的合法性和所有分支裕量

使用确定性解析区域，不用端点抽查替代整段证明：

\[
\mathcal R=\{(x,\theta): |x|\le 1/64,\ |\theta|\le 1/16\}.
\]

由 affine 表达式逐项得到：

\[
z\in[-9/64,9/64],\qquad
Y_-,Y_+\in[-25/64,19/32],
\]
\[
U_-\in[-155/256,-133/256],\quad
U_+\in[-17/32,-11/32],\quad
h\in[19/512,45/512].
\]

所有终端值严格在 \((-1,0)\)。两份冻结 critic 的当前点值域另外由逐点资格检查；这里的区域值域是实际目标的值域，二者不混用。

因为 \(0\le\sqrt{1+h^2}-1\le h^2/2\)：

\[
Q\ge \frac{221}{512}-\frac{2025}{2097152}
     =\frac{903191}{2097152}>0,
\qquad
Q\le\frac{291}{512}<1.
\]

\(H'(A)=2+\tfrac14\tanh A\in[2,9/4]\)。因此整块区域的 continue 与 STOP 的价值间距有明确下界：

\[
J_x-g_0=A\ge \tfrac49 Q
   \ge \frac{903191}{4718592}>0.
\]

这同时建立唯一 continue action 相对固定 STOP 的严格裕量。没有其他 continue action，故不存在遗漏的行动间比较。终端层无 continuation，仅使用光滑 \(g_1\) 边界。

在该区域内 \(A\le Q/2\le291/1024<1\)，数值核心的固定 inverse domain 也成立。物理参数可行集合明确取 \([-1/16,1/16]\)，两场景的实际线段均为 \([0,1/16]\)，整个线段落入上述区域。

## 3. 真目标的整个更新线段二阶界

对固定 x，\(h_\theta=3/8\)，完整 encoder 链展开后：

\[
Q_\theta=1-\frac{3h}{32\sqrt{1+h^2}},
\qquad
Q_{\theta\theta}=-\frac9{256(1+h^2)^{3/2}}.
\]

所以整块区域有

\[
0<1-\frac{135}{16384}\le Q_\theta\le1,\qquad
|Q_{\theta\theta}|\le9/256.
\]

令 \(d=1/H'(A)\)。隐函数求导给出：

\[
J_{x,\theta}=dQ_\theta,
\qquad
J_{x,\theta\theta}
=\frac{Q_{\theta\theta}}{H'(A)}
-\frac{H''(A)}{H'(A)^3}Q_\theta^2,
\qquad
H''(A)=\tfrac14\operatorname{sech}^2 A.
\]

使用 \(H'\ge2,\ 0\le H''\le1/4\)，可直接取

\[
|J_{x,\theta\theta}|
\le \frac{9}{512}+\frac{1}{32}
=\boxed{\frac{25}{512}}.
\]

对于任何固定、非负且总和为 1 的完整输入权重，求和不增加这个界，故 \(L_{J_\pi}=25/512\) 适用于 A、B 的整个更新线段。此证明还给出当前区域内真实目标凹性，但后续门仍使用实际 critic 的误差球；没有用解析真梯度替代它。

这个 Hessian 是实际完整目标 \(J_\pi\) 的 Hessian，不是训练 ridge 目标、critic w 的 Hessian，也不是只在 theta=0 测得的局部数。一般 encoder 的二阶项、参数依赖 law 的 score/score 导数或额外行动边界不能从本固定模型省略到一般模型。


## 4. 当前点非零 critic 误差球：A 沿用，B 完整重资格

冻结 R362 实际训练系数
\(\bar V_0(z,\theta)=b_0+k_0z+g_0^{\rm c}\theta\)、
\(\bar V_1(y,\theta)=b_1+k_1y+g_1^{\rm c}\theta\)。
上标 c 只区分 critic 的参数系数与实际 STOP/boundary 函数，不改变原件。

### A：原完整输入分布

A 的 basepoint 为 theta=0、输入支持 \(\{0\}\)、权重 1。
\[
\widehat g_A=g_0^{\rm c}+2k_0,\qquad
E_A=E^G_0+2E^K_0
\]
直接使用已实际资格的 R362 完整误差证书。输入行、两个 critic 系数对象和冻结训练对象分别校验完整 SHA256。不能只取 critic 参数导数 \(g_0^{\rm c}\)，因为它未包含 encoder 的 \(2k_0\) 项。

### B：新的完整两输入目标分布，逐输入重资格

B 预先固定 \(\pi_B(-1/64)=\pi_B(1/64)=1/2\)。这是下一有限实验的完整目标分布，不能改称 R362 原来已经训练或资格过这两个初值。B 的局部目标函数仍是第 1 节同一原始 encoder/transition/boundary/NDU 链；整步前后始终使用同一个 \(\pi_B\)。

theta=0 时每个输入 x 有两项完整 successor：
\(y_-=x-1/4,\ y_+=2x+1/4\)。逐输入计算：

\[
e_V(x)=\max_{\sigma\in\{-,+\}}
|\bar V_1(y_\sigma,0)-g_1(y_\sigma,0)|,\quad
e_K=|k_1-1/4|,\quad e_G=|g_1^{\rm c}-1/8|.
\]

这里用的是已知 terminal boundary；没有使用 root 真值 oracle 生成训练标签，且没有任何新训练。

对冻结 terminal critic 的两项完整总体，计算 \(\widetilde B_x^V,\widetilde B_x^K,\widetilde B_x^G\) 的可靠数值区间，完整参数方向为 \(G_{\rm next}+F_\theta K_{\rm next}\)，空间方向为 \(F_zK_{\rm next}\)。其总体 law 仍精确为两项各 1/2，统计误差 \(\xi=0\)。

根部 residual 为：
\[
r_V(x)\ge|\bar V_0(x,0)-\widetilde B_x^V|,\quad
r_K(x)\ge|k_0-\widetilde B_x^K|,\quad
r_G(x)\ge|g_0^{\rm c}-\widetilde B_x^G|.
\]
完整数值区间半径保留在 residual 中，不能把中点当作无限精确值。

要求冻结 raw lower \(>e_V(x)\)，这证明当前冻结和真实目标同为 strict continue。若未满足，B 不产生梯度证书。

从已采纳的非循环公式，在本固定参数下：
\[
Z_K=2|k_1|,\qquad Z_G=|g_1^{\rm c}|+|k_1|,
\qquad
\zeta_K=\frac{17}{32}e_V Z_K,\quad
\zeta_G=\frac{17}{32}e_V Z_G.
\]
因为 \(e_\omega=e_V,\ e_d=e_V/32\)，且 score、直接根部 g/c 梯度均为 0，所以该 \(17/32\) 包含 d 和 omega 两项 coefficient perturbation，不能只保留其中一项。

\[
E_V(x)=r_V(x)+\tfrac12e_V(x),
\]
\[
E_K(x)=r_K(x)+\zeta_K(x)+e_K,\qquad
E_G(x)=r_G(x)+\zeta_G(x)+\tfrac12(e_K+e_G).
\]

encoder 的 \(J_E=2\) 是该已定义 affine 映射的精确导数，误差为零。因此：

\[
\widehat g_B=\sum_x\pi_B(x)(g_0^{\rm c}+2k_0)=g_0^{\rm c}+2k_0,
\]
\[
E_B=\sum_x\pi_B(x)\,[E_G(x)+2E_K(x)].
\]

这里的权重就是候选实际目标的全部权重，不以 visited 频数、节点数量或另一个分布替换。候选逐输入保留全部 terminal 值、frozen backup 区间、local residual、coefficient perturbation 和 encoder bound，再写加权证书。

A 与 B 的梯度估计数值相同源于当前 affine critic 的常系数；它们的资格范围、误差界和真实目标分布不同，不因此合并证书。

## 5. S23 门与实际物理参数更新

各场景独立从 theta=0 开始，只计划一次固定实际位移
\(\Delta=+1/16\)。两个场景不是连续两步，也不将不同输入分布串成一个未声明的目标。

对各自 basepoint 的已证
\(|J_\pi'(0)-\widehat g_\pi|\le E_\pi\)，以及第 3 节整段真实 \(L_J\)，Taylor 积分式给出：

\[
J_\pi(\Delta)-J_\pi(0)
\ge
\ell_\pi(\Delta)
:=\widehat g_\pi\Delta-E_\pi|\Delta|
-\frac{25}{1024}\Delta^2.
\]

basepoint 的 critic 误差球只用于第一项；没有假设它覆盖整段。整段余项来自实际 \(J_\pi''\) 的解析界，不来自 critic AD 或训练 normal residual。

资格顺序固定：
1. 输入/权重、law、physical theta、encoder 定义和冻结 critic 身份吻合。
2. 两输入 B 完成所有当前点总体 residual 资格。
3. 完整 actual-displacement 线段位于已证区域，同分支及真实 Hessian 界可用。
4. 形成 \(\ell_\pi\)，只有严格大于零才准许该场景的物理参数更新。
5. 门形成后才求实际目标的前后数值区间；它们只作独立比较，不回流到 proposal、critic 拟合或误差界。
6. 将物理 theta 确实改为 1/16，并用新 theta 重算 encoder、transition 和 terminal boundary；检验真实差值区间下端不小于门下界。
7. 更新后旧证书标为过期；同一 critic 系数没有变化，也不能让 theta=0 的误差球自动变为 theta=1/16 的证书。

A 的已保存数据约为 \(\widehat g_A=0.42817,\ E_A=0.08784\)，留下正方向余量。比如可核验的充分数值条件 \(\widehat g_A\ge2/5,\ E_A\le1/10\) 会给出：
\[
\ell_A(1/16)\ge3/160-25/262144>0.
\]
这是静态充分关系。完整新门及 B 的数值资格尚未执行，不能预填成功回执。

本候选没有 clipping、projection 或另一个优化器改变请求位移；实际 theta 差值必须与固定位移相同，否则拒绝。将 critic 权重改变伪报为 theta 改变的负对照也被单列。

## 6. 下一固定菜单与失败保留

完整成功路径为：8 sqrt、8 inverse、768 固定 inverse steps；其中 B 两项 frozen-population qualification 占 2 对，A 的前后真实目标占 2 对，B 两个输入的前后真实目标占 4 对。两场景共 2 次物理参数更新。

显式 finite encoder 计算 8 次、transition outcome 16 项、真实 terminal boundary 16 次、frozen terminal 值 4 次、frozen root 值 2 次。这些确实是有限模型的前向映射计算，不应再简称为“0F”。新 critic training、critic coefficient update、AD、采样、provider 调用和 ref 写入均计划为 0。

四份 stream 的完整菜单为 4 条证书、4 条参数更新前后轨迹、2 条前后目标比较和 14 条固定反例。失败保留已经完成的 prefix，不换 teacher、补训、重采样、重试 solver 或更换步长来追求全绿。所有计数是 SOURCE_ONLY 固定计划，只有真实运行回执才能将其升级为实际计数。

14 类反例覆盖：
漏 encoder 项；更新后沿用旧 basepoint；固定错误方向；离开已证线段；未知整段曲率；冻结后改 critic；漏初值；端点同正而内部跨 STOP；单点 Hessian=0 而整段不为 0；只改 critic 却宣称参数更新；未知 encoder 误差；训练驻点误作真实 credit；改变 cost 导致 STOP 分支穿越；改变条件 law。

端点反例与三次多项式 Hessian 反例明确是独立一般反例，不冒称它们是实际 C2 的收益或其分支行为。cost-change 反例只用已有 risk 值说明无资格，不能复用旧 inverse advantage 作为新 cost 的 NDU 解。

## 7. ridge 地板与后续方法改进边界

本轮没有继续增加拟合步数。R362 C2 的 normal L1 已约 8.92e-22，但真实完整梯度比较误差约 0.05436，误差上界约 0.08784；二者相差并不由优化残差解释。当前固定 ridge 的偏差和冻结下层误差传播必须分别处理。

在这个对角固定特征问题中，ridge optimum 的分量是
\(w_j^\star=d_j t_j/(d_j+\kappa)\)。继续优化同一 \(\kappa\) 不能消除该收缩偏差。将来可以单独研究降低 \(\kappa\)、改变特征或直接收紧完整 residual，并重新资格；当前设计的 Hessian 在 \(\kappa=0\) 时仍有已知正对角下界，这个事实不自动适用于一般神经特征或 rank-deficient 设计。

一个有意义的停止准则应让优化误差界小于当前可证总体 residual 预算，而不是把额外步数当成总体精度提升。任何新的 ridge/特征实验都是另一份需审阅的菜单，不加入当前 8-inverse 的固定方案。

当前仍未闭合：此固定候选的实际正常执行及独立 saved-data 审计、非 affine 真实 encoder 的一/二阶资格、多行动切换/更深图、真实多模态分布与连续全初值误差覆盖、迭代更新时的重资格和概率预算，以及一般非凸参数全局最优。本文证明的是声明模型/分布/区域内可审阅的有限更新门，不扩大为原整体目标已经解决。
