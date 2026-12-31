# 实际 HCSN 仿射 cell 的不变域、收缩和 NDU 状态

SOURCE_ONLY：本文是对现有代码的证明，没有修改冻结数值核或执行新实验。对应 tools/hcsn/direct_stem_20261227/upstream/model.py，13012 字节，SHA-256 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3。当前核是 input-conditioned Erlang specialization。

## 1. 实际动力方程

HCSN 单事件内部时间为 \(\Delta>0\)，NDU 决策时间为另一个量 \(\delta>0\)。二者不能未经定义直接等同。对一个坐标固定当前事件的通道 \(c,p,h\in[0,1]\)；这是代码最终 clamp 的范围，不需要假定未截断通道已经满足该性质。定义
\[
\gamma=3/4,\quad\lambda=1/2+h,\quad a_\infty=(1/2)/\lambda,\quad
q=(3c+9p)/16,\quad\kappa=h/4.
\]
因此 \(\lambda\in[1/2,3/2]\)、\(a_\infty\in[1/3,1]\)、\(q\in[0,3/4]\)、\(\kappa\in[0,1/4]\)。\(b\) 是 boundary state，\(a\) 是 ready state，不是行动变量。冻结通道的方程为
\[
\dot a=1/2-\lambda a,\qquad
\dot b=-\gamma b+\gamma q+\gamma\kappa a. \tag{1}
\]
令
\[
d_b=e^{-\gamma\Delta},\quad d_a=e^{-\lambda\Delta},\quad
I=\int_0^\Delta e^{-\gamma(\Delta-s)}e^{-\lambda s}\,ds,
\]
\[
g=\gamma\kappa I,\quad
r_b=(1-d_b)(q+\kappa a_\infty)-g a_\infty,\quad
r_a=(1-d_a)a_\infty.
\]
精确流是
\[
b_1=d_b b_0+g a_0+r_b,\qquad a_1=d_a a_0+r_a. \tag{2}
\]
证明：把 \(a(s)=a_\infty+(a_0-a_\infty)e^{-\lambda s}\) 代入 \(b\) 方程的变常数公式。源码 steady 正是 \(q+\kappa a_\infty\)。通道名称不自行建立金融资产或真实 first-passage 的解释。

## 2. 不变域及相同驱动下的收缩

**命题 1。** 在实数运算、有限输入及初态 \((b_0,a_0)\in[0,1]^2\) 下，(1) 保持此方形。

证明：在 \(a=0,1\)，相应导数为 \(1/2,-h\)；在 \(b=0\)，导数非负；在 \(b=1\)，由 \(q+\kappa a\le1\) 得导数非正。线性常微分方程唯一解不能先穿出向内的边界。每个事件可使用不同合法通道，逐步应用结论仍成立。

**命题 2。** 两个初态在相同 \(c,p,h,\Delta\) 下满足
\[
\|s_1-\widetilde s_1\|_\infty
\le e^{-\Delta/2}\|s_0-\widetilde s_0\|_\infty. \tag{3}
\]
证明：齐次差矩阵
\[
A=\begin{pmatrix}-\gamma&\gamma\kappa\\0&-\lambda\end{pmatrix}
\]
为 Metzler，故 \(e^{tA}\) 非负。\(A{\bf1}\le(-9/16,-1/2)^T\le-{\bf1}/2\)。比较原理给出 \(e^{tA}{\bf1}\le e^{-t/2}{\bf1}\)，即非负矩阵的最大行和界 (3)。

同一层在相同外部驱动序列下，收缩因子为 \(\exp[-\frac12\sum_j\Delta_j]\)。若每步另有已知误差 \(\varepsilon_j\)，则
\[
E_n\le e^{-\frac12\sum_{j=1}^n\Delta_j}E_0+
\sum_{j=1}^n e^{-\frac12\sum_{\ell=j+1}^n\Delta_\ell}\varepsilon_j. \tag{4}
\]
这不自动给未测量的浮点误差一个数值上界。多层网络的前层状态改变后层驱动，所以 (3) 不能直接升级为整个网络对任意初态或参数的收缩；需要额外跨层 Lipschitz 界。命题 1 的不变域对任意合法驱动成立。

## 3. near 分支的真实近似及其保持的性质

源码在 \(x=(\lambda-\gamma)\Delta\)、\(|x|<10^{-4}\) 时，使用
\[
\widetilde I=\Delta e^{-\gamma\Delta}
(1-x/2+x^2/6-x^3/24). \tag{5}
\]
精确积分是 \(I=\Delta e^{-\gamma\Delta}\int_0^1e^{-xu}du\)。因此 near 分支是三次 Taylor 近似，不能在数学上逐字称为精确指数积分。非 near 分支按较慢衰减乘 \(-\operatorname{expm1}(-|x|)/|x|\)，在实数代数下与精确积分相同，且不先构造可能溢出的正指数。

指数函数三次 Taylor 展开的四阶余项非负，积分后
\[
0\le I-\widetilde I
\le\Delta e^{-\gamma\Delta}e^{|x|}|x|^4/120. \tag{6}
\]
分母 \(120=4!\cdot5\) 来自积分 \(u^4\)。小区间的三次多项式为正，所以 \(0\le\widetilde I\le I\)。按源码同时重算 \(\widetilde g,\widetilde r_b\) 后，
\[
\widetilde b_1-b_1=(\widetilde g-g)(a_0-a_\infty),\qquad
\widetilde a_1=a_1.
\]
利用 \(|a_0-a_\infty|\le1\)、\(\kappa\le1/4\)、
\(\gamma\Delta e^{-\gamma\Delta}\le1/e\)，得到统一实数截断界
\[
|\widetilde b_1-b_1|
\le \frac{e^{10^{-4}}}{480e}(10^{-4})^4. \tag{7}
\]
这只界定 Taylor 截断，不包括 IEEE 舍入、矩阵乘法归约顺序、FTZ/DAZ 或非有限输入。

**命题 3。** near 多项式仿射映射在实数运算下仍保持 \([0,1]^2\)，并满足 (3)。

证明：\(0\le\widetilde g\le g\)。其齐次矩阵非负且逐元素不大于精确流矩阵，所以最大行和仍不超过 \(e^{-\Delta/2}\)。精确 \(r_b\ge0\)，而 \(\widetilde r_b=r_b+(g-\widetilde g)a_\infty\ge0\)。右上角满足
\[
\widetilde b_1(1,1)-b_1(1,1)
=(\widetilde g-g)(1-a_\infty)\le0.
\]
坐标单调的仿射映射在左下角非负、右上角不超过1，因此整个方形不变。ready 分量未变。混合使用两个分支同样保持这些性质。

这一观察修正“精确”的理论表述；不要求为这个截断项立即改变已冻结数值核。任何实现改变应形成新版本，不能静默污染原结果。

## 4. 实际读出、界与控制状态

由命题 1，boundary \(=6(b-3/8)\in[-9/4,15/4]\)。源码 event 积分为
\[
h\int_0^\Delta a(s)ds
=h\left(a_\infty\Delta+
(a_0-a_\infty)\frac{1-e^{-\lambda\Delta}}{\lambda}\right)
\in[0,h\Delta]\subseteq[0,\Delta].
\]
它是确定性积分值，不是一次实际随机事件计数采样。

RMS normalization 对 \(\epsilon>0\) 满足
\[
\|x/\sqrt{\|x\|_2^2/d+\epsilon}\|_2\le\sqrt d.
\]
因此有限权重的 drive/time/gate preactivation 有行范数上界。gate 在 \([0,1]\)，mix 的坐标绝对值不超过 \(15/4\)。一个 residual block 满足
\[
\|x_{\rm out}\|_2\le\|x\|_2+|r|
(\|W_{\rm out}\|_2(15/4)\sqrt d+\|b_{\rm out}\|_2).
\]
有限层数可逐层相加；这依赖实际权重范数，不是任意参数大小下的统一保证。

保留 embedding 的 structured context 使用
\[
s_t=(E_{0:T-1},C,(b_t^\ell,a_t^\ell)_\ell,t,\text{valid lengths},
\text{remaining resources},\text{owner identities}).
\]
模型与控制规则固定后，这描述当前实现下一生成行动所需的信息。各模态的聚合和有效长度规则应保持，owner 的 epoch/revision/待提交状态不能丢弃。只保留常数 \(C\) 是另一种信息约束，不能自动恢复原 embedding 序列。

## 5. 接入递归 NDU

当前 forward 不抽样 Brownian、Poisson 或随机 reset。固定编码、权重、状态和行动后，内部核为
\[
K^a(s,ds')=\delta_{f_a(s)}(ds').
\]
故确定后继价值的条件方差为0，内部 backup 是
\[
u=h_\delta^{-1}(v(f_a(s))+\delta r(s,a)).
\]
未知未来帧的终端质量 law 应在终端积分；不能对同一个未知 future 在每个确定内部步骤重复附加独立风险罚项。有限 cell 经验 law 对完整条件信息的近似误差需另外处理。

若引入真实随机 spiking/reset/noise，新的转移核和 quadratic variation/jump term 必须从实际机制推导，并重新绑定采样、成本和资源记录。本文对当前确定性 Erlang 核的证明不替代一般 Brownian first-passage/reset diffusion 证明。

本文支持紧状态域上的条件控制以及受控数值误差传播。正在准备的 structured-context 最小资格应绑定实际 checkpoint、dtype、scan、输入和初态，验证输出、梯度和继续生成。当前文稿本身新增模型调用、求根、原生运行、训练更新均为0。
