# 当前共享参数场目标的零噪声 FBSDE 对应

本篇把经典最小能量控制原理具体化到本轮完整 softmax 目标。上一轮共享核研究已包含确定性端点与路径能量的关系；这里明确实际代码中的 μ、保护 KL、伴随符号和残差对应，不作为新的一般理论提出。

## 1. 当前实际目标与给定初值

冻结父 logits、表示 φ、训练任务、前缀、标签和保护概率。记

\[
L(B)=\frac1n\sum_i\operatorname{mean}_{j\in i}
\mathrm{CE}(z_{0,ij}+B\phi_{ij},y_{ij})
+\gamma\operatorname{mean}_{\rm protection}
\mathrm{KL}(p_0\Vert p_B).
\]

L 是有限维、光滑、凸的终端成本。当前代码优化

\[
F(B)=\frac\mu2\|B\|_F^2+L(B),\qquad \mu>0.
\tag{1}
\]

令模型时间 T=1/μ，指定参数坐标积分器

\[
\dot B_t=u_t,\quad B_0=0,\qquad
J(u)=\frac12\int_0^T\|u_t\|_F^2dt+L(B_T),
\quad u\in L^2([0,T]).
\tag{2}
\]

T 是能量与终端成本权衡中的模型时间；μ=0.01对应T=100，不表示计算运行100秒。这个初值是相对已知父模型的参数增量初值，不是输入文本自身。

## 2. 为什么整个控制问题正好化为当前端点目标

固定终点 B_T=\bar B，将 u 的时间均值写成 \bar u=\bar B/T。由于 ∫(u−\bar u)dt=0，

\[
\frac12\int_0^T\|u_t\|_F^2dt
=\frac{\|\bar B\|_F^2}{2T}
+\frac12\int_0^T\|u_t-\bar B/T\|_F^2dt.
\tag{3}
\]

故该终点的唯一最小能量控制（按时间几乎处处等价）是常值 u_t=\bar B/T。再对终点优化，式(2)等价于式(1)。μ强凸性使端点 B_*唯一，最优路径为 B_t^*=(t/T)B_*。这里可以直接求端点并写出整个最优路径，无需额外离散该名义积分器的时间轨迹。

## 3. Hamiltonian、伴随与边界符号

采用最小化约定，Hamiltonian为

\[
\mathcal H(B,u,P)=\tfrac12\|u\|_F^2+\langle P,u\rangle_F.
\]

对 u 极小化给 u_*=-P；运行成本和积分器漂移不显含 B，因此 \dot P=-∂_B\mathcal H=0。终端变分给 P_T=∇L(B_T)。于是前后向最优性系统为

\[
\dot B_t=-P_t,\quad \dot P_t=0,\qquad
B_0=0,\quad P_T=\nabla L(B_T).
\tag{4}
\]

其唯一解满足

\[
B_t^*=(t/T)B_*,\qquad
P_t^*=-\mu B_*=\nabla L(B_*),\qquad
\mu B_*+\nabla L(B_*)=0.
\tag{5}
\]

这也是扩散项为0、Z=0的退化前后向系统。标签进入L的定义；终端伴随仍须由求得的概率和参数计算，不能直接用输出token替代。

若允许外加随机化并最小化期望成本，在同一确定L和已知初值下，Jensen与Cauchy–Schwarz给 E J(u)≥‖E B_T‖²/(2T)+L(E B_T)≥F(B_*)。因此随机化不会改善该零噪声凸问题，确定性解仍达到最优值；这一论证不覆盖随机终端任务、非凸backbone或外生扩散。

## 4. 实际优化残差对应哪个边界缺口

对实际候选 \widehat B，记向量残差 R=μ\widehat B+∇L(\widehat B)、r=‖R‖_F。选择线性候选路径 \widehat B_t=(t/T)\widehat B：

- 取 \widehat P_t=-μ\widehat B 时，前向和后向方程都精确成立，终端缺口为 \widehat P_T−∇L(\widehat B)=-R。
- 取 \widehat P_t=∇L(\widehat B) 时，终端与后向方程精确成立，前向缺口为 \dot{\widehat B}_t+\widehat P_t=R。

因此本轮读取的完整梯度残差有明确的名义 FBSDE 含义。强凸性给

\[
\|\widehat B-B_*\|_F\le r/\mu,
\qquad 0\le J(\widehat u)-J(u_*)
=F(\widehat B)-F(B_*)\le r^2/(2\mu),
\tag{6}
\]

其中 \widehat u=μ\widehat B 是常值候选控制。第一式来自梯度强单调性，第二式对强凸下界完成平方。若部署其他非恒定路径，还应按式(3)加入其额外能量。普通浮点算得的r需计入梯度计算误差，才可当严格数值上界；当前实现报告诊断残差和条件形式的界。

## 5. 已知非零初始参数的精确推广

给定 B₀，式(3)把 \bar B 替换为 \bar B−B₀，端点目标成为

\[
F_{B_0}(B)=\frac\mu2\|B-B_0\|_F^2+L(B).
\]

最优路径和伴随为 B_t=B₀+(t/T)(B_*−B₀)、P=-μ(B_*−B₀)=∇L(B_*)。残差变为 μ(\widehat B−B₀)+∇L(\widehat B)，式(6)保持成立。若改用增量 C=B−B₀，则将 B₀φ 吸收到已知父 logits，正则中心回到0。该坐标变化须保留 L 内原保护目标 p₀，不得自动换成新中心预测，否则改变了目标。若原保护目标不与 B₀ 对齐，仍有本篇残差界，但不能沿用另文依赖 ∇P(0)=0 的 ‖C_*‖≤√2R/μ；一般可用 ‖C_*‖≤‖∇L(B₀)‖/μ≤(1+γ)√2R/μ。这不提供未知历史B₀的辨识结果。

## 6. 与实际训练系统的对应范围

本轮 Pythia 实验验证固定 backbone 和表示下的终端场求解；它没有把真实 SGD/Adam、动量、replay或随机梯度噪声替换成式(2)的等价系统。要与真实优化器接通，须使用 [实际优化器残差关系](OPTIMIZER_RESIDUAL_TRANSFER_ZH.md)检查漂移、协方差、完整状态和实际成本。F32部署还需另核对舍入变化。终端正则化损失被优化，也不表示每个目标token已经成为确定性输出，或未见任务必然获益。
