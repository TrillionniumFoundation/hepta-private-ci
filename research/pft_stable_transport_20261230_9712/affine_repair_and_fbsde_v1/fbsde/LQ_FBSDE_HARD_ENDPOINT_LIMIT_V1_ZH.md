# 线性参数 FBSDE 的硬端点极限与实际代价

状态：新数学推导，待独立全文审阅；0 模型、0 数组、0 求解器、0 数值资格、0 云派发。对象是已知线性观察算子的参数状态控制，不把 prompt 当作参数初值，不改变既有科学请求。以下使用经典 LQ/Riccati 方法；完整专门化证明在本文给出，不主张该方法的基础新颖性。

## 1. 固定对象与有限惩罚解

令确定的初始参数为 \(\theta_0\in\mathbb R^d\)，已知算子 \(A\in\mathbb R^{m\times d}\)、目标 \(y\in\mathbb R^m\)，且 \(T,\nu,\kappa>0\)。先取固定各向同性噪声 \(\sigma>0\)，标准 d 维 Brownian motion，适应控制满足 \(E\int_0^T\|u_t\|^2dt<\infty\)。定义

\[
d\theta_t=u_tdt+\sigma dB_t,\qquad
J_\kappa(u)=E\left[\frac\kappa2\|A\theta_T-y\|^2+
                 \frac1{2\nu}\int_0^T\|u_t\|^2dt\right].
\]

记 \(Q=A^\top A\)、\(e=A\theta_0-y\)、\(F=I+\nu T\kappa Q\)、\(H=I+\nu T\kappa AA^\top\)。最优值是

\[
V_\kappa(0,\theta_0)=\frac\kappa2e^\top H^{-1}e
                   +\frac{\sigma^2}{2\nu}\log\det F.       \tag{1}
\]

上述逆始终存在；它不要求 A 满秩。最优反馈为

\[
u_t^*=-\nu\kappa[I+\nu\kappa(T-t)Q]^{-1}
                    (Q\theta_t-A^\top y).                 \tag{2}
\]

对应 FBSDE 为

\[
d\theta_t=-\nu Y_tdt+\sigma dB_t,\quad dY_t=Z_t dB_t,
\quad Y_T=\kappa A^\top(A\theta_T-y),
\]

其中 \(Y_t=\nabla_\theta V_\kappa(t,\theta_t)\)，
\(Z_t=\sigma\kappa Q[I+\nu\kappa(T-t)Q]^{-1}\)。有限 \(\kappa\) 给的是终端惩罚条件，不能把它写成 \(A\theta_T=y\) 已逐路径成立。

### 完整验证

取薄 SVD \(A=U_r\operatorname{diag}(s_j)V_r^\top\)，\(s_j>0\)、\(\lambda_j=s_j^2\)，令 \(y_\perp=(I-U_rU_r^\top)y\)。在受观察方向写 \(z_j=v_j^\top\theta\)、\(t_j=u_j^\top y/s_j\)。终端成本分解成
\(\kappa\sum_j\lambda_j(z_j-t_j)^2/2+\kappa\|y_\perp\|^2/2\)。

对剩余时长 \(s=T-t\)，取
\[
p_j(t)=\frac{\kappa\lambda_j}{1+\nu\kappa\lambda_j s},\qquad
V_\kappa(t,\theta)=\frac12\sum_jp_j(t)(z_j-t_j)^2
 +\frac{\sigma^2}{2\nu}\sum_j\log(1+\nu\kappa\lambda_js)
 +\frac\kappa2\|y_\perp\|^2.                              \tag{3}
\]

有 \(p'_j=\nu p_j^2\)，常数项的时间导数为
\(-\sigma^2\sum_jp_j/2\)。故 (3) 逐项满足
\(V_t+\sigma^2\Delta V/2-\nu\|\nabla V\|^2/2=0\)
及准确的终端成本。对有限能量控制用 Ito 公式并配方，得到
\[
J_\kappa(u)=V_\kappa(0,\theta_0)+
 \frac1{2\nu}E\int_0^T\|u_t+\nu\nabla V_\kappa(t,\theta_t)\|^2dt. \tag{4}
\]
有限 \(\kappa\) 下梯度线性且系数有界；有限能量控制保证所需二阶矩与随机积分的零均值，可先局部化再取极限。反馈 (2) 是有限能量线性反馈并使最后一项为零。因此 (1) 是实际最优值，不只是形式 Riccati 候选。

## 2. 终端分布和残差

解反馈线性 SDE 得
\[
E\theta_T=F^{-1}(\theta_0+\nu T\kappa A^\top y),\qquad
\operatorname{Cov}(\theta_T)=\sigma^2T F^{-1},              \tag{5}
\]
\[
E(A\theta_T-y)=H^{-1}e.                                  \tag{6}
\]

例如每个观察特征方向的传播因子，从时刻 t 到 T 为
\([1+\nu\kappa\lambda_j(T-t)]^{-1}\)。其噪声方差是
\(\sigma^2\int_0^T[1+\nu\kappa\lambda_j(T-t)]^{-2}dt
=\sigma^2T/(1+\nu\kappa T\lambda_j)\)，零空间方向则保持 \(\sigma^2T\)。这直接验证 (5)，不把均值解当成每条样本路径。

在有限惩罚下，精确均值 residual 与输出方差通常都非零。只输出一个 mean 权重与抽取一个随机 terminal 权重属于不同算法，其成本和验收条件也不同。

## 3. 硬端点极限选择先验解，但其固定正噪声代价发散

设 \(r=\operatorname{rank}A>0\)，且 \(y\in\operatorname{range}A\)。当 \(\kappa\to\infty\)，
\[
E\theta_T\longrightarrow\theta_*=
 \theta_0+A^\dagger(y-A\theta_0),\qquad
\operatorname{Cov}(\theta_T)\longrightarrow
 \sigma^2T P_{\ker A}.                                    \tag{7}
\]

因此终端 Gaussian 分布的极限支持于 \(A\theta=y\)。当 \(\ker A\ne\{0\}\)，该极限仍有不可观察方向的随机性；均值的零空间部分保留原先验。它没有恢复一个未被观察识别的历史权重。

同一个极限的最优值为
\[
V_\kappa=\frac{\|A^\dagger e\|^2}{2\nu T}
 +\frac{\sigma^2}{2\nu}
   \left[r\log\kappa+\sum_{j=1}^r\log(\nu T\lambda_j)\right]+o(1).
                                                               \tag{8}
\]
这是逐个正特征值的标量极限。对任何固定 \(\sigma>0\)，最优值按
\(\sigma^2r\log\kappa/(2\nu)\) 发散。

**固定正噪声下，不存在满足该精确硬端点的有限期望二次能量控制。**
证明不依赖把一个形式奇异反馈当作已准入的控制：若某 u 有有限
\(E\int\|u\|^2\) 且 \(A\theta_T=y\) a.s.，则对所有有限 \(\kappa\)，
\(J_\kappa(u)=E\int\|u\|^2/(2\nu)<\infty\)，从而由 (4)
\(V_\kappa\le J_\kappa(u)\) 有同一有限上界，与 (8) 矛盾。

分布收敛到硬端点与存在有限能量硬端点控制是两个命题。令终端罚系数增大可以使 residual 很小，但不能省略越来越大的噪声控制代价。即使初始点已经满足 \(A\theta_0=y\)，这个正噪声代价也存在。

### 将终端罚与控制能量分别记账

令 \(a_j=\nu T\kappa\lambda_j\)。可达情况下，最优控制的噪声能量部分精确为
\[
\frac{\sigma^2}{2\nu}\sum_{j=1}^r
  \left[\log(1+a_j)-\frac{a_j}{1+a_j}\right],              \tag{9}
\]
因为由 (5) 计算的期望终端罚噪声部分是
\(\kappa\sigma^2T\operatorname{tr}(QF^{-1})/2
=\sigma^2\sum_j a_j/(1+a_j)/(2\nu)\)。后者趋于
\(\sigma^2r/(2\nu)\)，而控制能量仍发散。

完整控制能量还包含确定性的均值移动部分
\[
\frac\kappa2 e^\top(H^{-1}-H^{-2})e,
\]
其极限为 \(\|A^\dagger e\|^2/(2\nu T)\)。这里 (9) 加均值部分才是
\(E\int\|u_t^*\|^2/(2\nu)dt\)，不能把整个 V 当作只含运行控制的成本。

## 4. 必须分别处理的边界

- **不可达目标。** 若 \(y_\perp\ne0\)，任何参数都无法满足硬等式；(1) 另有
  \(\kappa\|y_\perp\|^2/2\) 的线性发散。反馈不会修正 A 的输出值域以外部分。
- **rank 0。** A=0 时，y=0 的硬条件是恒真，u=0 给零控制能量；y≠0 则不可达。不能把 r>0 的结论不加条件地套在此处。
- **确定性参数路径。** \(\sigma=0\) 且目标可达时，取常数
  \(u_t=(\theta_*-\theta_0)/T\)，硬等式精确成立，能量为
  \(\|\theta_*-\theta_0\|^2/(2\nu T)\)。Cauchy–Schwarz 与最近先验投影证明其最优。这与固定 D 的 min-norm lift 相连，但仍是额外的选择准则。
- **改变噪声模型。** 若研究另一组问题，令 \(\sigma=\sigma_\kappa\to0\)，则噪声值项的主要尺度是 \(\sigma_\kappa^2\log\kappa\)。它可有有限极限或趋零；这不违反固定正噪声命题，因为目标族及动力学已变。不能将两种次序的极限互换而省去这一变化。
- **其他观察。** 本文不分析离散 token 不等式、退化/状态依赖扩散、其他控制代价或一般非线性 backbone；它们不能仅凭本线性例子的公式判为可解或不可解。

## 5. 对 PFT 反推与 Hepta 实现的作用

这组公式精确区分四件事：已知参数先验、已知观察算子、选定的终端代价、实际终端随机状态。自然语言输入和最终 token 并未提供这些完整对象。将有限惩罚 FBSDE 的终端协态公式改写，不会增加缺失的参数观察信息。

可执行的固定特征路线是：先固定可达的输出目标和父参数，再选择确定性的最近先验提升或明确的随机控制目标；真实 F32 写入、保护门和 native 误差继续单独核验。这里的解析反馈仍含目标梯度/协态，它可以避免通用神经网络 BP，但不能被描述成没有任何梯度信息。

若目标只是输出一个确定性候选权重，直接求解最近先验线性系统可以避免为了模拟整个随机参数轨迹而增加工作。若保留随机训练、探索或多 cell 采样，就必须记录其分布、有限惩罚 residual、控制代价与零空间行为；不能把终端均值当作每个 cell 的精确解。

本文未执行 κ 扫描、采样或模型编辑，也未调整现有实验门限。下一项数值工作应另固定输入和有限 κ，比较精确参考的均值、协方差、HJB/FBSDE 恒等式及终端罚/控制能量分解，不需要为验证此极限启动一个长时间模型训练。

## 6. 文献与来源

经典方法归属：Jean-Michel Bismut (1976), *Linear Quadratic Optimal Stochastic Control with Random Coefficients*, SIAM Journal on Control and Optimization 14(3), 419–444，正式 DOI [10.1137/0314028](https://epubs.siam.org/doi/10.1137/0314028)。本次已核出版方的书目信息和 LQ/adjoint/Riccati 方法说明。

相关路径积分控制背景：Hilbert J. Kappen (2005), *Linear Theory for Control of Nonlinear Stochastic Systems*, Physical Review Letters 95, 200201，[10.1103/PhysRevLett.95.200201](https://journals.aps.org/prl/abstract/10.1103/PhysRevLett.95.200201)。本次检索确认出版记录；出版方全文入口未成功打开，不将本稿的全部公式归为已从该全文逐项核对。

项目上下文为固定 main `a45025343c6953b93ce20f19bab233e91810f819` 的 `tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md`，其中已有 κ=1 的带噪声 LQ 特例。本稿给出可核的有限 κ 分解、硬端点极限及有限能量反证。固定 D 的异步最小范数稿 SHA 为 `0b98d260018cbae60b2a870bce568dd8f75796091377a224d908cc9a729c1c51`；它是不同的确定性提交对象。
