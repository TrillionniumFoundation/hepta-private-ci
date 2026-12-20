# 递归 NDU 的精确策略差分与共享参数梯度

## 1. 对象与边界

本稿解决一个训练缺口：冻结反馈图的可微代理提升，何时能够支持重新生成后的真实全局 NDU 提升。下面先给有限树上的精确候选—基线差分恒等式，再给同一参数的梯度与局部改进条件。这是 ROOT 独立推导的初稿，首次写入时尚未通过独立数学审阅；没有新增科学执行，也不修改已有实验和失败原件。

时间为 \(k=0,\ldots,K\)。候选与基线在共同有限规范历史树上分别有价值 \(V_k(h)\)、\(W_k(h)\)。二者策略都必须非预见，并且分别满足实际动作和资源约束。分析历史可以细于可观察状态，但不能把该额外信息提供给策略。

模型更新若改变 latent、反馈桶或 codec 输出，旧保存树的节点标识通常不是共同历史。可用原始动作／噪声前缀的共同细分表示两种生成过程，但必须实际定义交叉 continuation；不能给未计算的 off-policy 节点虚构旧值。一般可测状态空间还需要额外的条件期望、可测性和可积性，本稿逐项证明限于有限树。

固定共同区间 \(I=[L,U]\)、宽度 \(D=U-L\)，以及本次比较的共同 profile：

\[
C_k(P,x)=E_Px-\alpha_k\operatorname{Var}_P(x),\qquad
F_k(u)=u+h_k(\beta_ku+\eta_ku^3).
\]

要求 \(h_k>0\)，\(\alpha_k,\beta_k,\eta_k\ge0\)，\(2\alpha_kD\le1\)，两种价值和全部交叉逆像都在共同定义域内。候选算子为

\[
T'_kx(h)=F_k^{-1}\{h_kr'_k(h)+C_k(P'_k(\cdot|h),x)\}.
\]

给定当前历史及控制后，rate \(r'_k(h)\) 是确定量。随机阶段支付见第6节。候选满足 \(V_k=T'_kV_{k+1}\)，基线使用自己的合法算子得到 \(W_k\)。这里比较两个实际策略／模型，不逐节点自由最大化。

不同停止深度不能靠增加非平凡 NDU 步数填充。需要共同固定时域时，终止后只能按已声明的恒等延续填充，才保留原停止效用。

## 2. 一步精确恒等式

定义

\[
Z_k=T'_kW_{k+1},\quad R_k=Z_k-W_k,\quad
\Delta_k=V_k-W_k.
\]

\(R_k\) 已经过逆函数，不是原始 RHS/Hamiltonian 残差。以下两个均值都按候选概率 \(P'_k\) 计算：

\[
\mu_V=E_{P'_k}V_{k+1},\qquad \mu_W=E_{P'_k}W_{k+1}.
\]

定义风险调整概率核

\[
\frac{dQ_k}{dP'_k}(h')
 =1-\alpha_k\{V_{k+1}(h')-\mu_V+
                        W_{k+1}(h')-\mu_W\}.                 \tag{1}
\]

每个中心化项在 \([-D,D]\)，因此密度至少 \(1-2\alpha_kD\ge0\)；它的 \(P'_k\) 积分为1，所以 \(Q_k\) 是概率核。它一般不等于基线或候选的原转移核。

再令

\[
c_k(h)=
 [1+h_k\beta_k+h_k\eta_k(V_k^2+V_kZ_k+Z_k^2)]^{-1}.           \tag{2}
\]

因为 \(v^2+vz+z^2\ge0\)，有 \(0<c_k\le\rho_k=(1+h_k\beta_k)^{-1}\)。

**命题：**

\[
\Delta_k(h)=R_k(h)+c_k(h)E_{Q_k(\cdot|h)}\Delta_{k+1}.        \tag{3}
\]

**证明。** 对同一 \(P=P'_k\)，平方差给出

\[
\operatorname{Var}_P(V)-\operatorname{Var}_P(W)
 =E_P[(V-W)(V-\mu_V+W-\mu_W)].
\]

故

\[
C_k(P,V)-C_k(P,W)=E_{Q_k}(V-W).                             \tag{4}
\]

交叉计算中的阶段 rate 相同，因此
\(F_k(V_k)-F_k(Z_k)=C_k(P'_k,V_{k+1})-C_k(P'_k,W_{k+1})\)。
立方差的精确分解为

\[
F_k(v)-F_k(z)
 =(v-z)[1+h_k\beta_k+h_k\eta_k(v^2+vz+z^2)].
\]

结合(2)、(4)得到 \(V_k-Z_k=c_kE_{Q_k}\Delta_{k+1}\)，再加 \(Z_k-W_k=R_k\) 即得(3)。没有除以价值差或 CE 差，差为零时等式仍成立。

## 3. 全局差分和改进条件

按 \(Q_k\) 定义辅助轨迹 \(H_k\)，令
\(A_0=1,\ A_k=\prod_{j<k}c_j(H_j)\)。这是分析概率律，不要求实际生成器改用此律采样。反复代入(3)，得到精确等式

\[
V_0(h_0)-W_0(h_0)
 =E_Q\!\left[
 \sum_{k=0}^{K-1}A_kR_k(H_k)+A_K(g'(H_K)-g(H_K))
 \mid H_0=h_0\right].                                    \tag{5}
\]

该等式没有“小更新”近似。所有相关节点 \(R_k\ge0\) 且终端差非负时，根值不降。若 \(R_k\ge-\varepsilon_k\)、终端差至少 \(-\varepsilon_g\)，则

\[
V_0-W_0\ge
 -\sum_{k<K}\left(\prod_{j<k}\rho_j\right)\varepsilon_k
 -\left(\prod_{j<K}\rho_j\right)\varepsilon_g.               \tag{6}
\]

第0层残差不额外乘 \(\rho_0\)，因为它已经经过逆函数。若改用原始 RHS 残差

\[
B_k=h_kr'_k+C_k(P'_k,W_{k+1})-F_k(W_k),
\]

则

\[
R_k=
 B_k/[1+h_k\beta_k+h_k\eta_k(Z_k^2+Z_kW_k+W_k^2)].           \tag{7}
\]

因此 \(B_k\ge0\Rightarrow R_k\ge0\)，而 \(B_k\ge-\epsilon\Rightarrow R_k\ge-\rho_k\epsilon\)。RHS 误差与价值误差不能混用。

可以对固定输入分布再取外层平均；若“全局”目标在不同输入间另有风险聚合，应把该风险节点写入原图。平均与递归风险聚合不是同一个目标。

节点独立求最优不能保证存在一个共享神经参数同时实现这些选择。(5)用于分析一个实际候选；将其用于构造全局最优策略还需要策略类可实现性和优化证明。

## 4. 共同参数的零步极限

假设一个开放参数邻域内，规范历史、分支支持、反馈路径固定，\(p_\theta,r_\theta,g_\theta\) 连续可微，共同定义域条件一致成立。先固定 profile。基线参数为 \(\theta_0\)、价值为 \(W\)。定义

\[
c^0_k=1/F'_k(W_k),\qquad
Q^0_k(h'|h)
 =p_{\theta_0}(h'|h)
 [1-2\alpha_k(W_{k+1}(h')-\mu_k)].                          \tag{8}
\]

这是(1)、(2)在候选趋于基线时的极限。对参数方向 \(d\theta\)，冻结下一层 \(W_{k+1}\) 时的局部残差微分为

\[
b_k=c^0_k\!\left[
 h_k\,dr_k+\sum_i dp_{k,i}\psi_k(W_{k+1,i})\right],
\quad \psi_k(x)=x-\alpha_kx^2+2\alpha_k\mu_kx.               \tag{9}
\]

基线处 \(R=0\)、终端差为0；对(5)微分，辅助概率律和折扣的变化乘的是零残差。有限项求导得

\[
dV_0=E_{Q^0}\!\left[
 \sum_{k<K}\left(\prod_{j<k}c^0_j\right)b_k+
 \left(\prod_{j<K}c^0_j\right)dg\right].                    \tag{10}
\]

这与原计算图反向累计伴随一致。rate、分支权重、终端输出的导数都作用于同一个参数向量；DAG 合并时必须累加所有父路径贡献。生成动力学的参数依赖必须进入对应转移、rate 或终端的实际导数，不能在求导时把改变的 latent 坐标当成固定规范历史。

若 \(p_i=w_i/Z,\ Z=\sum_iw_i>0\)，则

\[
\sum_i dp_i\psi_i
 =\sum_i\frac{dw_i}{Z}
 [(x_i-\mu)-\alpha_k\{(x_i-\mu)^2-\operatorname{Var}(x)\}].   \tag{11}
\]

这里保留了归一化分母的导数。softmax logits 的特例是
\(dC/d\ell_i=p_i(\psi_i-E_p\psi)\)，而不是 \(p_ix_i\)。

现有五动作实现若先给 softmax \(p\)，再使用实际动作律
\(\bar p_i=(1+11p_i)/16\)，则 CE 均值按 \(\bar p\) 计算，局部 logits 导数为

\[
\frac{\partial T}{\partial\ell_i}
 =c^0_k\frac{11}{16}
 p_i\{\psi_{\bar p}(x_i)-E_p[\psi_{\bar p}(x)]\}.            \tag{12}
\]

外层中心化按 \(p\)，\(\psi\) 内均值按真实 \(\bar p\)。自动微分经过实际 affine mixture 可以得到该链；把 \(\bar p\) 直接当作原 softmax 不等价。改变合法动作数或 mask 后必须重新定义并归一化实际概率律，不能照抄五动作系数。

## 5. Profile 导数与参数步长

若另一个研究目标允许 profile 随 \(\theta\) 变化，(9)分子须额外包含

\[
-\operatorname{Var}(W_{k+1})\,d\alpha_k
-h_kW_k\,d\beta_k-h_kW_k^3\,d\eta_k.
\]

学习 \(h_k\) 时还要保留它在 rate 与 \(F_k\) 两侧的导数。改变风险偏好本身可能改变所比较的研究目标；当前固定 profile 实验不因此获得更广的改进结论。

若真实目标在整条参数更新线段的邻域内平滑，且有已证明的梯度 Lipschitz 常数 \(L_J\)，则

\[
J(\theta+\delta)\ge J(\theta)
 +\nabla J(\theta)^\top\delta-\tfrac12L_J\|\delta\|^2.        \tag{13}
\]

对闭凸参数集合 \(C\)、\(\theta\in C\)，若
\(\theta^+=\Pi_C(\theta+\gamma\nabla J(\theta))\)，投影不等式给出
\(\nabla J^\top(\theta^+-\theta)\ge\|\theta^+-\theta\|^2/\gamma\)。
因此在上述平滑条件覆盖整条线段时，
\(\gamma<2/L_J\) 保证增益至少
\((1/\gamma-L_J/2)\|\theta^+-\theta\|^2\)。

固定归一化步长、范数球投影或梯度检查不会自动给出实际 \(L_J\)。媒体硬质量可行域通常也不凸，不能直接用该投影结论证明真实质量约束或全局最优。

## 6. 随机成本、硬反馈与训练验收

若分支上的 continuation 为 \(X\)、随机 rate 为 \(R\)，原支付定义为 \(X+hR\)，则

\[
C_\alpha(X+hR)=E[X]+hE[R]-\alpha\operatorname{Var}(X)
 -2\alpha h\operatorname{Cov}(X,R)-\alpha h^2\operatorname{Var}(R). \tag{14}
\]

一般不能替换成 \(hE[R]+C_\alpha(X)\)。终端已扣除的生成费用也不能再次计入阶段成本。

硬 codec、argmax、质量桶、动作 mask、公开反馈／root 节点合并会改变真实图。若证明存在严格分离余量且更新留在同一分支区域，局部平滑公式可以用于该区域；否则冻结旧分组的导数仅是冻结代理的导数，不能自动外推到重新分组后的真实目标。零概率、定义域失败与硬质量失败必须保留，不能靠删叶或夹值改变问题。

当前真实模型实验因此需要两条明确链：

1. 同一起点、同预算和同参数连接下，计算预先规定的 mean 与 recursive-NDU 更新，并固定两份候选 checkpoint。
2. 对固定候选重新运行生成、原 codec、公开反馈分组、停止规则和实际分配律，再检查真实 NDU、模态质量、资源、定义域及冷加载一致性。留出结果只用于报告，不能反过来选本轮步长或修补候选。

第一条验证训练链，第二条检验训练后真实行为。(5)是精确比较结构，(10)是全局梯度，(13)是带明确假设的局部改进条件；它们不把单个 soft loss 的提升当作全模态 portfolio 全局最优。
