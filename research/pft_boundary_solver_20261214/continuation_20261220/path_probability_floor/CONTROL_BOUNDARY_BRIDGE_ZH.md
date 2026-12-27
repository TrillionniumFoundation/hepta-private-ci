# 从终端输出约束到参数场：可求解的控制边界桥接

2026-12-20（America/New_York）。本文把固定读出问题与明确的控制边值问题连接起来；结论是标准最小能量控制和凸对偶的应用，不宣称新的通用 FBSDE 解法。数学结论采用精确实数算术，运行资格由原矩阵、实际 F32 模型和完整成本分别检查。

## 1. 三种初值

网络输入 \(x\)、初始 checkpoint \(\theta_0\)、参数增量的初值 \(U_0=0\) 是不同对象。固定 backbone 根据 \(x\) 和正确目标前缀生成 \(H\)，父输出头给出完整词表 \(Z\)。文本 \(y\) 给出输出事件或损失约束，不直接给出伴随变量。

架构、父参数、可写域、特征生成过程、动力学和选择目标须明确。本文 \(U\in\mathbb R^{d\times k}\) 只修改未与输入 embedding 绑定的线性输出头；若权重同时改变 backbone，固定 \(H\) 的前提失效。

参数选择不等于历史参数识别。若 \(x\in\mathbb R^d,d>1,x\ne0\)，观察 \(Wx=y\) 允许
\[
W=\frac{yx^\top}{\|x\|^2}+A\left(I-\frac{xx^\top}{\|x\|^2}\right)
\]
中的任意 \(A\)。在此欠定情形，最小能量准则可选唯一代表，但不识别原权重。充分观测和可辨识结构可能排除自由度，不能将欠定例子误写成任何模型都不可能识别。

## 2. 动态问题与静态终点严格等价

控制时间为 \(\tau\in[0,\mathcal T]\)，与 token 位置区分。取 \(Q\succ0\)、\(\mathcal T>0\)：
\[
\dot U_\tau=v_\tau,\quad U_0=0,\qquad
J(v)=\frac12\int_0^{\mathcal T}\operatorname{tr}(v_\tau^\top Qv_\tau)d\tau .
\tag{1}
\]
控制平方可积，终点属于指定闭集 \(\mathcal C\)。对任一终点 \(U\)，Cauchy–Schwarz 给出
\[
\int_0^{\mathcal T}\|Q^{1/2}v_\tau\|_F^2d\tau
\ge\frac1{\mathcal T}
\left\|\int_0^{\mathcal T}Q^{1/2}v_\tau d\tau\right\|_F^2
=\frac{\|Q^{1/2}U\|_F^2}{\mathcal T}.
\tag{2}
\]
等号当且仅当 \(v_\tau=U/\mathcal T\) 几乎处处成立。因此
\[
\inf_{v:U_{\mathcal T}\in\mathcal C}J(v)
=\frac1{\mathcal T}\min_{U\in\mathcal C} E(U),\qquad
E(U)=\tfrac12\operatorname{tr}(U^\top Q U).
\tag{3}
\]
最优路径是 \(U_\tau=\tau U_\star/\mathcal T\)。若 \(\mathcal C\) 非空且凸，能量强凸且强制增长，终点唯一，路径按几乎处处等价唯一。

本轮静态求解器对应 \(\mathcal T=1\) 的此控制模型。动态目标、初值、终端集合与静态解的关系由式(2)严格给出；\(\dot U=v\) 则是所选模型，并非从一对输入输出识别出的真实训练动力学。

## 3. 线性终端边界的显式解

终端要求为
\[
HU=R,\qquad PU=0.
\tag{4}
\]
\(R\) 是已定义的 logit 增量边界，不是未编码文本。置
\[
M=PQ^{-1}P^\top,\quad
\Gamma=Q^{-1}-Q^{-1}P^\top M^\dagger P Q^{-1},\quad
K=H\Gamma H^\top.
\tag{5}
\]
若 \(R\) 每列属于 \(\operatorname{range}(K)\)，唯一最小能量终点为
\[
U_\star=\Gamma H^\top K^\dagger R,\qquad
E(U_\star)=\tfrac12\operatorname{tr}(R^\top K^\dagger R).
\tag{6}
\]
若有一列不属于该值域，所选线性边界不可达。这与有预算优化器未找到解不同；后者本身不证明一般不可行。

取 Hamiltonian
\[
\mathcal H(v,Y)=\tfrac12\operatorname{tr}(v^\top Qv)+\langle Y,v\rangle.
\]
伴随与控制最优性条件为
\[
\dot Y_\tau=0,\quad v_\tau=-Q^{-1}Y_\tau,\quad
Y_{\mathcal T}=H^\top\Lambda+P^\top\Xi.
\tag{7}
\]
可以选择
\[
\Lambda=-K^\dagger R/\mathcal T,\qquad
\Xi=M^\dagger P Q^{-1}H^\top K^\dagger R/\mathcal T.
\tag{8}
\]
代入得到 \(Y_\tau=-QU_\star/\mathcal T\)，从而恢复式(6)和最优直线路径。冗余线性约束可使乘子表示不唯一，但最优终点和 \(Y\) 唯一。

证明式(6)可先在全局保护零空间中白化，得到最小范数可达方程；也可直接检查式(4)、式(7)及凸目标的一阶充分条件。\(M\) 可秩亏；\(\operatorname{range}(M)=\operatorname{range}(P)\) 保证式(8)给出的保护乘子成立。

这就是肯定答案的一个严格范围：边界可达且几何已知时，可以先解约束乘子，再得到被最小能量准则选定的参数场和控制路径。

## 4. 完整输出概率对应非线性终端条件

设用户 \(i\) 的完整目标轨迹包括 EOS，定义
\[
L_i(U)=\sum_{t=1}^{n_i}
\left[\operatorname{LSE}\{Z_{it}+(H_iU)_tE_S^\top\}
-\{Z_{it}+(H_iU)_tE_S^\top\}_{y_{it}}\right].
\]
终端集合取
\[
\mathcal C=\{U:PU=0,\ L_i(U)\le a_i=-\log\rho_i\ \forall i\}.
\tag{9}
\]
固定特征及仿射 head 使各 \(L_i\) 凸。可行时终点仍唯一；在严格可行 Slater 条件或其他适当约束资格下，存在 \(\mu_i\ge0,\Xi\)，满足
\[
\frac1{\mathcal T}QU_\star+\sum_i\mu_i\nabla L_i(U_\star)+P^\top\Xi=0,
\quad \mu_i[L_i(U_\star)-a_i]=0.
\tag{10}
\]
因此真正的伴随边界是
\[
Y_{\mathcal T}=\sum_i\mu_i\nabla L_i(U_\star)+P^\top\Xi,
\tag{11}
\]
而不是 \(Y_{\mathcal T}=y\)。动态乘子与静态目标 \(E(U)\) 的乘子相差因子 \(\mathcal T\)。仅可行性保证终点存在唯一，不自动保证所有非线性约束的有限乘子存在；不能省略此区别。

线性边界的伪逆公式通常不能直接替代式(9)。本轮 whole-path solver 使用乘子搜索、L-BFGS 及有界 Newton-PCG 精修，仍有解析梯度与迭代，只是免去了这一步对固定 backbone 的网络反传。

## 5. 保护约束同时限定可学习方向

保护并非免费。如果 \(P\) 满列秩，则 \(\ker(P)=\{0\}\)，式(9)仅允许 \(U=0\)。若 \(H=BP\)，则任一 \(PU=0\) 的更新都满足 \(HU=0\)，不能改变这些目标 logits。近似保护也有下界：
\[
HU=R,\ H=BP \quad\Longrightarrow\quad
\|R\|_F\le\|B\|_2\|PU\|_F.
\tag{12}
\]
因此要求一个非零目标变化与任意精确的全域功能保持，可能在几何上冲突。16个保护提示通过，不代表其余输入的损失不变。真实 V1 两例的旧64行观察 NLL 上升，正是需要进一步研究质量目标和共同可达空间的实证信号。

有限全词表 softmax 的每项概率严格小于1，只要仍有其他有限 logit 的 token。有限权重一般不能让非空指定轨迹概率恰为1；\(\rho<1\)、可达性和有限能量是具体求解条件。greedy 的 argmax 条件与指定采样概率是不同要求。

## 6. 何时可以称为 FBSDE 研究

式(7)是噪声项为零的退化 FBSDE，即确定性前向—后向边值系统。对应的 martingale 项为零。它是一个已明确可解的特例，不等于已经求解含非零扩散、状态依赖漂移、一般神经参数化和适应性控制的随机问题。

若指定
\[
d\Theta_\tau=b(\Theta_\tau,u_\tau)d\tau+
\sigma(\Theta_\tau,u_\tau)dB_\tau
\]
与终端损失 \(\Phi(F_{\Theta_{\mathcal T}}(x),y)\)，在相应正则性和最优性条件下，终端伴随包含
\[
Y_{\mathcal T}
=J_\theta F_{\Theta_{\mathcal T}}(x)^\top
\nabla_1\Phi(F_{\Theta_{\mathcal T}}(x),y)
\]
及硬约束乘子项。未知终点、导数、控制和乘子须联立求解；观察一对 \(x,y\) 并不识别 \(b,\sigma\)、目标、滤过或整个参数场。一般非线性 \(H(\Theta)\) 变化还会破坏当前的凸性与共享充分统计。

仓库最新 [PFT Paper09 固定源码](https://github.com/TrillionniumFoundation/hepta-papers/blob/069256a6a7e427d0cf89558fee4b64d45abd376c/papers/LLM_theory/submissions_20261219/papers/09_variational_boundaries/main.tex) 已有目标导出的矩阵 FBSDE/Riccati 结构。本说明新增的是与当前完整输出概率、保护和实际权重写回问题的明确对应；不把已有矩阵理论重复计为新的完成项。控制训练的背景也见 [JMLR 2018 Maximum Principle Based Algorithms for Deep Learning](https://jmlr.org/papers/v18/17-653.html)。

## 7. 与 Hepta Neuron 和 HIA 的执行对应

- 固定 \(\Gamma/K\) 的边界问题可把列分片统计交给各 owner，再将同一全局解回拉；必须全局处理 \(P\)，并保留跨 owner 度量项。
- 多用户轨迹是行分片。每条 \(L_i\le a_i\) 的向量乘子需与同一参数版本协调；局部独立最优权重平均通常不解全局问题。
- HIA 可以实现被指定的算术、求解步骤、分片资源、完整写回和恢复。它能使执行合同明确，不能补出缺失的辨识信息或自动证明泛化与加速。
- 当前 NumPy/SciPy 结果不是 HIA 实现；固定特征数组求解、实际模型运行与端到端训练按不同层次验收。

本文件没有运行新模型，没有修改 \(\rho=.95\) 或既有验收门。对应的完整全局几何和分布式证明分别见 [分块 Gram 推导](BLOCK_METRIC_PATH_PROBABILITY_GRAM_ZH.md)、[分布式多轨迹推导](DISTRIBUTED_FIXED_FEATURE_CONVERGENCE_ZH.md)。普通浮点数值记录仍按原有精度范围解释。
