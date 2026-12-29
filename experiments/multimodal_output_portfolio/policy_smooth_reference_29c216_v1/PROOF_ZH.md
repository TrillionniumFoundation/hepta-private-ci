# 固定双步策略图的光滑参照界与共同上升步长

本证明针对 portable 策略实验所对应的有限实数参照问题。终端硬字节及路径费用固定，学习变量只有 115 个策略参数。NDU 中的逆算子取三次函数的**精确实数逆**；softmax、log、sigmoid 也按实数函数解释。实际程序的 F64 运算和 64 次二分并不是这个光滑函数；下列界不能单独充当实际程序的统一误差界。实际候选仍须通过完整保存指标的有限步门。

来源接口为已冻结 `ndu_portable_controlled_raw_state_v1r2/source/model.py` 的 features、forward、metrics、aggregate；SOURCE_MANIFEST 的 SHA256 为 `d1af10f8189fbb926662fc2531e655091a427411e1146154ff5cee508c80eaf2`。未执行或改写该模型。

## 1. 参数与状态域

每个决策节点的增广特征为 (u=(f,1)\in\mathbb R^{23})，五个动作各有一个 23 维参数块。原存储中的权重/偏置排列只是坐标置换。

假设四个输入坐标为 ±1，raw 坐标在 [−1,1]，remaining∈{1,2}，warmup 次数不超过 12。四个 residual 在 [0,1]，其余非零特征为 remaining/2 和 warmup/12，故

\[
\|u\|^2\le4+4+1+1+1=11. \tag{1}
\]

对 coarse 和 raw-aware 均成立，且不需要按观察结果收紧常数。离散动作路径给定后这些特征不依赖策略参数。

取 \(\eta=4\)，动作 logit 为

\[
\ell_a=\ell_0+d\,\sigma(\vartheta_a^Tu),\qquad 0<d\le271/50.
\]

原名义 d=4×1.35，且冻结常量的实数解释也处于此宽界内。逆算子为

\[
F(y)=ay+\kappa y^3,\quad a\ge209/200,\quad
0\le\kappa\le1/32,\quad a+\kappa\le11/10.
\]

要求每个逆算子输入和输出属于 [0,1]。对本生成图这可由状态域直接保证：各路径硬质量至少 49/100，费用 \(0\le P\le1/1000\)；(F^{-1}(v)\ge(10/11)v\)。双步最小节点值至少

\[
\frac{49}{100}(10/11)^2-
\frac{2}{1000}(1+10/11)>0,
\]

而节点值上界不超过 1。每行最后减去固定 warmup 费用不进入任何子节点逆算子，也不改变参数导数。新可达进度集合只要满足同一域即可使用这些参照界。

## 2. 基础导数界

\(\sup\sigma'=1/4\)，\(\sup|\sigma''|=1/(6\sqrt3)\)。由(1)，每个 logit 梯度及 Hessian 的算子范数满足

\[
\|\nabla\ell_a\|<D_1:=9/2,\qquad
\|\nabla^2\ell_a\|<D_2:=6. \tag{2}
\]

五个 logit 分属不重叠参数块，因此完整 logit Jacobian 的算子范数也不超过 (D_1)，并非额外乘以 \(\sqrt5\)。这些界对所有有限参数成立。

对任意概率向量 p，\(\|\operatorname{diag}(p)-pp^T\|\le1/2\)；例如用第 i 行 Gershgorin 半径得到上界 \(2p_i(1-p_i)\le1/2\)。两个概率向量之差的欧氏范数不超过 \(\sqrt2\)。

令 \(R=F^{-1}\)。在规定域内

\[
|R'|\le A:=1/a\le1,\qquad
|R''|=\frac{6\kappa R}{(a+3\kappa R^2)^3}
\le B:=\frac{6\kappa}{a^3}<1/6. \tag{3}
\]

这些是绝对常数界，不由任何梯度有限差分拟合。

## 3. 外部硬输出 CE：可取 \(L_H=50\)

记单节点动作 log probability 为 \(q_a=\ell_a-\operatorname{LSE}(\ell)\)。它的梯度范数不超过 \(\sqrt2D_1\)。Hessian 中加权的 logit Hessian 仍按动作块分离，故

\[
\|\nabla^2q_a\|\le D_2+\tfrac12D_1^2.
\]

每条终止路径最多经过两个决策节点。其 log probability \(L_{ip}\) 因而满足

\[
\|\nabla L_{ip}\|\le2\sqrt2D_1,\qquad
\|\nabla^2L_{ip}\|\le2D_2+D_1^2. \tag{4}
\]

在本实数参照中，每行 21 条路径的总概率严格为 1。令 \(\mu_i\) 为固定归一上下文概率，\(h_{ip}\) 为固定的完整硬输出净值。路径 CE 再经过同一 eta 的上下文 CE，可精确写成

\[
H(\theta)=-\eta^{-1}\log\sum_{i,p}
\mu_i\exp\{L_{ip}(\theta)-\eta h_{ip}\}.
\]

因此

\[
\nabla^2H=-\eta^{-1}\left[
\mathbb E_\beta\nabla^2L+
\operatorname{Cov}_\beta(\nabla L)\right].
\]

利用 \(\|\operatorname{Cov}(X)\|\le\mathbb E\|X\|^2\) 与(4)，

\[
\|\nabla^2H\|\le\frac{2D_2+9D_1^2}{4}
=\frac{777}{16}<50. \tag{5}
\]

这里合并路径/上下文 CE 使用了精确归一概率。实际 F64 代码继续保存原 normalized CE 的两个分支，不能依据本证明删除分母项或省略实际原词记录。

## 4. 递归 NDU：可取 \(L_J=90\)

令 \(G_k,K_k\) 分别为剩余 k 步节点值的梯度范数与 Hessian 范数上界。叶端 payoff 不依赖参数，故 \(G_0=K_0=0\)。动作值包括固定 Stop 和四个 \(R(V_{k-1})-P\)；节点值为

\[
V_k=-\eta^{-1}\left[
\operatorname{LSE}(\ell-\eta Q)-\operatorname{LSE}(\ell)\right]-P.
\]

参数依赖同时经过当前策略与所有子节点。若 \(\pi=\operatorname{softmax}(\ell)\)、\(w=\operatorname{softmax}(\ell-\eta Q)\)，则

\[
\nabla V_k=\eta^{-1}D\ell^T(\pi-w)+\sum_aw_a\nabla Q_a.
\]

由(2)(3)，

\[
G_k\le\frac{\sqrt2D_1}{4}+A G_{k-1},\qquad
G_1<8/5,\quad G_2<16/5. \tag{6}
\]

Hessian 的各部分分别是动作值 Hessian、logit Hessian 差、两个协方差项。当前节点的 logit Hessian 差仍按动作块分离，故一个充分上界是

\[
K_k\le A K_{k-1}+B G_{k-1}^2+
\frac{D_2+(D_1+4A G_{k-1})^2+D_1^2/2}{4}. \tag{7}
\]

这里未冻结子节点动作值，也没有丢掉跨层参数的共享。代入保守常数得到

\[
K_1\le291/32<10,
\]

\[
K_2\le10+\frac16(8/5)^2+
\frac{6+(9/2+32/5)^2+81/8}{4}
=21197/480<45.
\]

全局 J 为固定上下文上的同 eta CE，其 Hessian 为各行 Hessian 的加权均值减去梯度协方差乘 eta。于是

\[
\|\nabla^2J\|\le K_2+4G_2^2
<45+4(16/5)^2=2149/25<90. \tag{8}
\]

固定行费用仅改变上下文权重，不破坏上述概率加权范数界。

## 5. 共同严格上升方向与有限步存在性

令 \(g=\nabla J\)、\(h=\nabla H\)。当两者非零且不反向共线时，取

\[
d_0=g/\|g\|+h/\|h\|.
\]

设夹角余弦为 c，则

\[
g^Td_0=\|g\|(1+c)>0,\qquad
h^Td_0=\|h\|(1+c)>0.
\]

对整个方向施加同一个正比例缩放仍保持两式严格为正。分别缩放权重和偏置不具有此保证。原正交投影方法可能只有 \(h^Td=0\)，共同严格方向因此更适合初始 hard floor 的有限步约束。

令 Armijo 系数 \(\sigma=1/4\)，并保持线段位于参数盒内。由(5)(8)的下降引理，当

\[
0<\alpha\le\min\left\{
\alpha_{\rm box},
\frac{2(1-\sigma)g^Td}{90\|d\|^2},
\frac{2h^Td}{50\|d\|^2}\right\}, \tag{9}
\]

有

\[
J(\theta+\alpha d)\ge J(\theta)+\sigma\alpha g^Td>J(\theta),
\quad H(\theta+\alpha d)\ge H(\theta).
\]

若还取各充分上界的一半，H 的实数增益也严格为正。由可行初始点归纳得到每个被采用点满足初始 hard floor；这只证明规定光滑参照中的局部可行进步，不证明共享网络的全局最优，不保证任何特定的两个候选步长必被接纳。

若 h=0、g=0、反向共线、参数盒没有正步长，或实际 F64 内积无法确认严格正号，应区分记录各原因。它们不构成“所有算法均无改善”的结论。真实 generator 参数改变硬输出、路径状态或费用时，本证明必须重做。

## 6. 与实际实现的连接

此包只给出固定光滑参照的显式常数和条件性步长定理。有限 F64 实验可将(9)用作预注册 proposal 规则，但其实际保证仍来自完整保存的 trial 指标与独立 gate；未经误差桥接，不把保存梯度当作精确 g、h。实际 NDU 必须严格大于 current 返回词；当 Armijo 增量舍入消失时记录 rounding-limited HOLD。

特别是原 64 次二分返回与精确逆之间的全域误差、exp/log 的误差及梯度误差尚未由此文证明。源码/归档读取器验证身份与完整性，固定方向 FD 验证有限点经验一致性，二者也不能代替这个误差问题。上述 50/90 是参照 Hessian 界，没有宣称其为原机器程序的光滑常数。
