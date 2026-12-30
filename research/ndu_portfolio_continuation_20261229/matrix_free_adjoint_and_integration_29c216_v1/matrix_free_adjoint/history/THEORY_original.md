# 有限 reset fuel 的矩阵无关 NDU 伴随

状态：新纸面定理与算法，待独立复核；未执行算法或数值实验。本文给出固定有限图上的完整证明。

## 1. 固定问题

有限节点分层为 S_0,...,S_K，固定策略、参数基点及精确值 V。线性化与目标为
\[
dV=A\,dV+b[d\theta],\qquad J=\nu^\top V,\quad \nu\ge0,\quad{\bf1}^\top\nu=1.
\]
每个节点恰为以下一种行：Flow非负、只连同层、行和≤共同bar-kappa<1；Reset恰有一条单位边到严格较低fuel；Stop为零行。重复child须合并系数。b含固定V时全部共享参数、奖励、law、费用和隐式系数导数。nu固定；额外初始风险层和参数化初始权重的导数另接。

概率NDU的适用实例为
\[
H_i(u)=(1+h_i\rho_i)u+h_i\eta_i\log\cosh u,\quad \rho_i>\eta_i\ge0,
\]
\[
A_{ij}=\frac1{H_i'(V_i)}\sum_{m:c(i,m)=j}q_{im},\quad q_i\ge0,\quad\sum_mq_{im}=1,
\quad \kappa_i=[1+h_i(\rho_i-\eta_i)]^{-1}.
\]
含负权的局部公式不满足本合同。

实现接口只需各层的 \(A_{kk}^{\top}x\)、Reset入流scatter，以及 \(\sum_i x_i b_i\) 的完整参数VJP。数值准确性另行核验。

## 2. 完整传播常数

按fuel升序，A是块下三角；对角块行和≤bar-kappa，故谱半径≤bar-kappa。A谱半径是各对角块谱半径的最大值，因而
\[
R=(I-A)^{-1}=\sum_{m\ge0}A^m\ge0.
\]

**引理1。**
\[
\|R\|_{\infty\to\infty}\le C_K,\qquad C_K=K+\frac1{1-\bar\kappa}.
\]

证明。把A视为带吸收的随机移动核，行的剩余概率进入墓地。Reset必定降低fuel，每条路径至多访问K个Reset。把Flow和Stop合称非Reset访问。当前只有Flow能继续，到达下一次非Reset访问的概率≤bar-kappa；期间至多经过K个Reset，Stop立即终止。期望非Reset访问数≤\(\sum_{m\ge0}\bar\kappa^m\)。R的行和就是完整期望访问数，得结论。

转置对偶给 \(\|(I-A^\top)^{-1}\|_{1\to1}\le C_K\)。所以唯一伴随满足
\[
\lambda=\nu+A^\top\lambda,\quad \lambda\ge0,\quad\|\lambda\|_1\le C_K,\qquad DJ=\lambda^\top b.
\]
任意候选 \(\widehat\lambda\) 的真实残差 \(r=\nu+A^\top\widehat\lambda-\widehat\lambda\) 给
\[
\|\lambda-\widehat\lambda\|_1\le C_K\|r\|_1.
\]
定义 \(B_b=\max_i\|b_i\|_*\)，则完整参数梯度误差≤\(C_KB_b\|r\|_1\)。此残差界允许任意候选，下面的尾界使用特定非负迭代。

## 3. 反fuel逐层算法

按k=K,...,0依次处理。已有较高层近似值时，令
\[
u_k=\nu_k+\sum_{\ell>k}A_{\ell k}^{\top}\widehat\lambda_\ell,\qquad B_k=A_{kk}^{\top}.
\]
跨层项只来自Reset。取整数n_k≥1，从零向量作
\[
x^{(j+1)}=u_k+B_kx^{(j)},\quad j=0,\ldots,n_k-1,\qquad
\widehat\lambda_k=x^{(n_k)}.
\]

**定理2。** 精确实数算法满足
\[
r_k=B_k^{n_k}u_k\ge0,\quad
\|r_k\|_1\le\bar\kappa^{n_k}\|u_k\|_1,\quad
0\le\widehat\lambda\le\lambda.
\]

证明。有限Neumann和 \(x^{(n_k)}=\sum_{j=0}^{n_k-1}B_k^ju_k\) 给残差恒等式；\(\|B_k\|_{1\to1}\le\bar\kappa\) 给范数界。高层算完后不再修改，所以全图残差使用的就是这个u_k。全部r_k非负，而
\(\lambda-\widehat\lambda=(I-A^\top)^{-1}r\ge0\)。

完整A含单位Reset行，不能把 \(\|A\|_\infty\) 直接写成bar-kappa。逐层收缩与完整传播常数是两个不同条件。

## 4. 统一迭代预算

**引理3。**
\[
\sum_{k=0}^K\|u_k\|_1\le K+1.
\]
证明。u_k非负，每个Reset只有一个单位跨层边，因此
\[
\sum_k\|u_k\|_1={\bf1}^\top\nu+\sum_{\text{Reset }i}\widehat\lambda_i
\le1+\sum_{\text{Reset }i}\lambda_i\le K+1.
\]
最后一步是引理1的路径解释：每条路径至多访问K个Reset。nu可以分布于多个层，其总质量仍为1。

**定理4。** 所有层使用同一n≥1，则
\[
\|r\|_1\le(K+1)\bar\kappa^n,\qquad
\|\lambda-\widehat\lambda\|_1\le C_K(K+1)\bar\kappa^n,
\]
\[
\|DJ-\widehat\lambda^\top b\|_*\le B_bC_K(K+1)\bar\kappa^n.
\]
不同n_k时有较紧的界
\[
\|DJ-\widehat\lambda^\top b\|_*\le C_KB_b\sum_k\bar\kappa^{n_k}\|u_k\|_1.
\]
证明是定理2、引理3和完整残差传播界的直接组合。

当0<bar-kappa<1、B_b>0，为使梯度误差≤epsilon_g，只需预选任意n≥1满足
\(B_bC_K(K+1)\bar\kappa^n\le\epsilon_g\)。
这是有限迭代预算；对数公式只是选整数的一种方式。bar-kappa=0时每块B_k=0，n=1即精确；B_b=0时梯度为零。实际机器参数和上界须用准确或向外的表示，不能从浮点显示值直接取得这些真值条件。

## 5. 计算量与内存

若合并后的Flow边数为E_F、Reset边数为E_R，统一n的代数工作为O(nE_F+E_R+N)，另加一次完整局部参数VJP。每层连续迭代，其Reset入流只散射一次。

额外向量内存可为O(N)，不需显式N×N矩阵或N×参数维度的b。这里以block-VJP/oracle成本另计；模型权重、前向激活、decoder缓存、图构造和重计算有自己的成本，不能归入这条额外向量内存声明。

固定V与近似lambda时，局部参数VJP可由
\[
\partial_\theta\left[\sum_i\widehat\lambda_i T_i(V,\theta)\right]
\]
取得，局部求导时V和lambda作常量。若改为对有限迭代器整体反传，得到的是该有限计算图的梯度，需要另作误差比较；前向值求解误差同样另计。

## 6. 数值实现与训练接线

非负尾界针对精确block action。浮点/HIA、近似VJP或压缩误差须通过真实残差另核。若独立取得
\(\|r_{\rm true}\|_1\le\epsilon_\lambda\)
及 \(\max_i\|b_i-\widehat b_i\|_*\le\epsilon_b\)，则
\[
\|DJ-\widehat\lambda^\top\widehat b\|_*
\le C_KB_b\epsilon_\lambda+\|\widehat\lambda\|_1\epsilon_b.
\]
证明：把误差拆成 \((\lambda-\widehat\lambda)^\top b+
\widehat\lambda^\top(b-\widehat b)\)，分别用对偶范数。该式不要求近似迭代仍逐坐标小于精确值。

实施流程为：冻结同一图/策略/参数/费用；取得足够准确的前向值；反fuel逐层block-VJP；保存真实伴随残差；计算完整参数VJP；在共同任务中评价更新后的真实效用。样本loss并不自动提供全状态残差包络。

encoder或decoder更新若改变真实forward law，应在共同任务中计入版本、更新与执行成本，或提供到共同原任务的约化误差。固定图的导数定理不自动给出状态充分性、law校准和全神经参数空间全局最优。

## 7. 本次范围

本稿给出无需稠密矩阵、具有显式迭代预算的条件算法及完整证明；未运行有理检查器、PyTorch/HIA核、模型、训练或计时实验。全局有限图伴随原稿已在研究分支的 continuation_actual_29c216_v61_pending/checkpoint53/global_adjoint/theory 中完整发布。本稿的存在性、传播界与算法尾界已经在上文独立证明，其他尚未上传文稿不构成阅读依赖。
