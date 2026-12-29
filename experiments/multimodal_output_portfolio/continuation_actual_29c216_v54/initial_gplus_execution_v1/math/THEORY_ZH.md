# 初始风险聚合的有限训练接口与源码证明

## 0. 这是一个新的目标

本包保留 c886 的全部后续条件 law、四状态、十个动作份额、硬质量、费用和 rank 递归，但把训练目标从外层期望 J 改为显式初始 G+ 的 U。原 J 及其三种端点接受门继续记录。新 U 的任何改善都不能回填为旧 J 的改善，更不能改写 c886 的实际记录。

权威前置证明全文原字保存在 `provenance/initial_gplus_proof/THEOREM_ZH.md`，c886 原活跃源码保存在 `provenance/c886/`。以下说明本次固定参数实例如何接入这套证明与独立读取器。所有新 actual 仍为 null。

## 1. 后续递归、初始边界和完整支持

令 V_k^pi(theta) 为原有限四状态固定策略的递归值。flow 用原 h=1/2、rho=1、lambda=0、beta=1/4，隐式值分母 alpha=3/2；reset 按原目的地减去 1/25，rank 严格下降；Stop 为固定终端质量。原闭盒是 [-M_k,0]，M_k=1+k/25，所以顶层 M_2=27/25。十个 portfolio 都实际进入 `sum_m a_m K_m(s,theta)`；这是 mixture law，不是同步持有四份输出增量。

固定输入下，合成初始分布 nu_theta(i)=1/4+sum_d theta_d feature_i,d/32。三列 N_i,d=feature_i,d/32 各自严格和为 0，nu_i>=5/32。共享 theta 同时进入 nu 和后续各状态/rank 的条件转移 law，不允许在反向图中把任一路径当成冻结常数。

旧、新目标分别是

\[
J(\theta)=\nu_\theta^T V_2^\pi(\theta),\qquad
U(\theta)=G^+_{\nu_\theta,1/2,1/4}(V_2^\pi(\theta)).
\]

初始 Phi0=id、c0=0；因此 D0=m0=1。h0 是初始风险算子的固定参数，不代表另付费的物理流时间。没有把原 flow 的 alpha=3/2 再乘到初始边界上。

完整支持条件对整个已声明参数和值盒成立：beta0 span(v)<=27/100<1。令 mu=nu^T v，sigma=sqrt(1+Var_nu(v)/h0)，则

\[
G^+=\mu+h_0\beta_0(1-\sigma),\quad
q_i=\nu_i\left(1-\frac{\beta_0(v_i-\mu)}{\sigma}\right),
\quad q_i\ge \frac5{32}\frac{73}{100}=\frac{73}{640}>0.
\]

q 总和为 1。G+ 对 v 单调且在 sup norm 下 1-Lipschitz，这既来自 q，也可来自完整概率约束变分定义。此域无需选择裁剪 mask；源中不会靠中心点 q>0 替代整盒资格。

## 2. 初始值区间的严格性

每个 continuation 求解已有同一固定策略的顶层 L<=V<=R。`initial_aggregate` 分别在 L 和 R 计算 mu、variance、sigma 的外向有理包围，得到 U(L) 的下界与 U(R) 的上界。由单调性，它们包围同一个 U(V)。所有 sqrt 用已保存的 72-bit 有理端点；独立 reader 只检查端点的平方不等式与完整 EOF，不求新根。

旧 J 同时由 nu dot L 与 nu dot R 精确有理聚合。两者共用 continuation 值盒，故新 U 记录不增加 Bellman 迭代。它不会把 J 的区间重新命名后当成 U。

对于逐状态 Bellman 最优 V* 和任一同域策略 pi，有 V^pi<=V*。初始 G+ 单调，故固定 theta/nu 时 U^pi<=U*。原全状态 residual 递推给出的 sup norm 界 B_2+P_2 也包围 U 的策略损失，因为初始算子 1-Lipschitz。这只是在原完整有限动作类内的控制结论；没有给共享 theta 或神经网络参数空间的全局最优结论。

## 3. 正确导数：q seed 与 N^T g 同时存在

完整支持域中，对规范化 law 切向 dnu，有

\[
dG^+=q^Tdv+g^Td\nu,
\qquad g_i=v_i-\frac{\beta_0(v_i-\mu)^2}{2\sigma}.
\]

g 加共同常数不改变 law 导数，因为 sum_i dnu_i=0。源码对 N 的每列和逐项核验，并保存实际共同基线平移前后的相等关系。

后续原固定策略满足

\[
(I-A_k)W_k=B_k+R_kW_{k-1}.
\]

flow 行 A=gamma q、B=gamma sum_i g_i partial_theta p_i，gamma=2/3；Stop 行 A/B/R 都为零；固定 reset 行 A/B=0、R 是真实目的地的单位映射。reset 不乘 flow 折扣。

初始边界为 b0=q、a0=N^T g。令

\[
(I-A_2)^Tz_2=b_0,\qquad
(I-A_k)^Tz_k=R_{k+1}^Tz_{k+1}.
\]

逐 rank 代入 W 的方程并抵消 lower 项，得到

\[
\nabla U=a_0+W_2^Tb_0=a_0+\sum_{k=0}^2B_k^Tz_k.
\]

保存近似系统用 bhat0=q 区间中点的 72-bit 量化值，ahat0=N^T g 中点。它不要求 bhat0 严格归一化。通过真实 q 的总质量和显式误差界处理这一差异，避免偷偷重归一化后遗漏其导数。

原近似 Ahat/Bhat、W、R 结构不变；源码精确 Fraction 消元保存 W/z，reader 仅核矩阵乘积及每层 RHS/残差。前向与伴随的精确相等是同一个保存近似系统的代数身份；真实梯度还需要下一节的误差界，不能只用这个身份自称数值精确。

## 4. 真实梯度误差，含初始 rhs 的跨 rank 注入

局部区间从整个 continuation 值盒构造。variance 使用 sum_{i<j} nu_i nu_j (v_i-v_j)^2 的非负 pairwise 形式，避免独立减去两个大区间。sigma、q、g、a0 都由有理区间四则和外向 sqrt 包围。N 在本合成模型中精确，delta_nu=delta_N=0；这不是实际 encoder 的 Jacobian 误差资格。

定义

\[
\delta b_0=\sum_i\max_{x\in Iq_i}|x-\widehat b_{0i}|,
\qquad
\epsilon a_0=\sum_d\max_{x\in Ia_{0d}}|x-\widehat a_{0d}|.
\]

后一 1 范数界覆盖所需 2 范数。利用 N 切向，Ia0 可以由 sum_i N_i,d (Ig_i-Ig_0) 构造，而 ahat0 仍由 N^T midpoint(g) 定义；`radius_from` 同时覆盖这两个相关表示之间的有限区间宽度。

真实 A>=0、R>=0、||A||_infinity<=gamma、A1+R1<=1。于是

\[
\|(I-A)^{-T}\|_1\le(1-\gamma)^{-1}=3,
\qquad \|R^T(I-A)^{-T}\|_1\le1.
\]

第二个式子来自 (I-A)^(-1)R1<=1，而不是虚构 reset 折扣。每层真实伴随质量至多 3，三层总质量至多 9。

令 rhat_k 是保存转置残差，delta_A_k 为真实 A 与 Ahat 的行和误差界，delta_B_k 为真实 B 与 Bhat 的最大行 2 范数误差保守界，C_B_k 为真实 B 最大行 2 范数的保守界。源码统一用更大的行 1 范数，保持有理算术。定义

\[
\eta_k=\|\widehat r_k\|_1+\delta A_k\|\widehat z_k\|_1,
\quad E_{z,k}=3\left(\delta b_0+\sum_{j=k}^2\eta_j\right).
\]

把真实和保存伴随方程相减，每个矩阵/残差注入沿 lower-rank 链传播。各 rank 的 R^T(I-A)^(-T) 非扩张，最后只需一个系数 3，故 E_z,k 包围真实 z_k 与保存 zhat_k 的 1 范数差。delta_b0 必须出现在每一层，而不只在顶层。

最终

\[
\|\nabla U-\widehat g\|_2\le
\epsilon a_0+\sum_{k=0}^2\left(\delta B_k\|\widehat z_k\|_1+C B_k E_{z,k}\right).
\]

所有保存乘加是 Fraction，epsilon_sum=0。这个界包围真正固定策略梯度；旧 J 的保存近似梯度仅作为另外命名的诊断，不被冒用此 U 梯度误差界覆盖。

## 5. 两种初始错误及真实点负控制

每套真实保存梯度同时保留四个错误版本：漏 reset lower ranks、漏 flow 风险 law 项、把 bhat0 换回 nu、完全遗漏 ahat0。用 max_d(|wrong_d-ghat_d|-epsilon_grad)>0 判断该特定错误向量是否已被有效区间排除。不满足时保留 false；不能为得到负控制通过而删掉该点。

另外有两个固定、可手核的初始边界反例。

第一例 nu=(1/2,1/2)，v=(-1,0)，h0=1/2，beta0=1/4，value tangent=(1,0)，law tangent=0。sigma=sqrt(3/2)，真实导数

\[
q_0=\frac12+\frac{1}{16\sqrt{3/2}}>\frac12,
\]

旧 nu seed 给出 1/2，严格错误。

第二例 nu=(3/4,1/4)，v=(-1,0)，value tangent=0，law tangent=(-3/16,3/16)。它直接复用已保存同 h0/beta0 的风险 law 点：

\[
\frac{3}{16}-\frac{3}{256\sqrt{11/8}}>0.
\]

遗漏初始 N^T g 则给出 0。该复用不额外求解模型、线性系统或 FD，也不把两状态反例说成实际训练点的输出。

原 beta=20 的 q_high=0 而 law-logit 梯度为正的裁剪反例保持不变。它揭示“q_i=0 就删除该 logit 全导数”的错误；本训练主域完整支持，不能把该反例的 mask 移入主域。

## 6. FD、候选与分别验收

两套固定策略各做三个坐标、两个固定步长的独立 value-only FD。该分支不评估 N、条件 law Jacobian、W 或 z；它重新生成概率和 continuation 值，再聚合 U。每个 FD 端点同时存旧 J，quotient 分别命名。用实际 U quotient 区间和真实梯度误差界给出点态差上界；不声称已有统一二阶 FD 截断定理。

正、负两个位移从共同 theta=0 的同一 U gradient_hat 生成：原有界缩放、投影到 [-1,1]^3、量化到 2^-20。每个候选分别求旧固定策略及重选控制的自己的值，不能以另一个策略 lower 代替。U 和 J 各保留三门：新固定策略对旧部署、新重选部署对旧部署、新重选部署对旧最优上界。

只有新值下界严格高于共同旧值上界才 ACCEPT；否则 HOLD。两个目标同时改善是另一个明确的布尔合取，任何单独门都不被它重写。零更新复用 baseline 原值，两目标均必然 HOLD。没有已核的全局 smooth 常数，source 保持 smooth_step_bound=None。

## 7. 非线性归因不伪装成线性分解

同一个 fixed-policy 新 continuation 值 Vnew 下，旧 J 的恒等式为

\[
J_{new}-J_{old}=(\nu_{old}^TV_{new}-J_{old})
 +(\nu_{new}-\nu_{old})^TV_{new}.
\]

第二项每个分量按 delta_nu 的真实符号作区间乘法。原 c886 的这条关系保留。

新 U 的对应恒等式必须写为

\[
U_{new}-U_{old}=
[G^+(\nu_{old},V_{new})-U_{old}]
 +[G^+(\nu_{new},V_{new})-G^+(\nu_{old},V_{new})].
\]

源码额外保存 held-nu 的完整初始聚合。两项区间之和因共享值的不独立可能更宽，但包含直接端点差。它不是 `(nu_new-nu_old) dot Vnew`，也不自动给出“真实语义 encoder 改善”。这两个 held-nu 对照不增加 continuation 或 FD 次数，且不要求其结果必须 ACCEPT。

## 8. 可执行范围与尚未完成的资格

本包是完整、有限、可单独运行的 producer 与 saved reader 源，不是本次实际结果。新增初始聚合将 sqrt 上界从原 276894 增加到 276969；35 个初始聚合共 70 个 sqrt，2 个初始导数组装共 4 个 sqrt，初始反例另 1 个。33 continuation solves、27 law tables、12 linear solves 不变。

所有机器声明仍以实际脚本成功、全产物读取、独立 reader、外围 source/normal/runtime 准入为前提。真实 encoder 状态充分性、真实世界 law、移动 latent 路径、硬 decoder 可微性、共享 theta 全局最优、同步联合输出分散化均没有由本有限实验解决。本包也没有声称原普通 paid J 的部署采用已获准入。
