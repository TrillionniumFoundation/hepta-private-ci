# 协方差规范化的多噪声 NDU 离散算子

## 构造与范围

连续径向 Itô 模型对 Brownian 坐标的右正交变换不变，但有限轴向节点通常不保持这种不变性。本构造先从协方差选取唯一因子，再产生节点，使有限步长的离散值也只依赖协方差。

设状态维数为 (d)，原 Brownian 维数为 (m)，扩散矩阵为 (\Sigma\in\mathbb R^{d\times m})，(C=\Sigma\Sigma^\top\succ0\)，故 (m\ge d\)。(d) 是随机状态的几何维数，不是模态数、网格点数或嵌入宽度。固定状态坐标顺序，令 (L(C)) 为对角元为正的唯一 lower Cholesky 因子，(LL^\top=C\)。

对步长 (h>0)、漂移 (b)、延续值 (u) 及 (\beta,\kappa,\nu\ge0\)，定义

\[
x_i^\pm=x+hb\pm\sqrt{dh}Le_i,\quad Q={1\over2d}\sum_i\{u(x_i^+)+u(x_i^-)\},\quad
z_i={u(x_i^+)-u(x_i^-)\over2\sqrt{dh}}.
\]

令 (R(z)=\tanh(\|z\|_2)^2\)。算子输出为唯一实数根

\[
(1+\beta h)y+\kappa h y^3=Q+h\ell-\nu hR(z). \tag{1}
\]

左边严格递增且满射，故根存在且唯一。按原协议位于 C0 外的费用仍由调用方在约定位置扣一次。

## 命题 1：有限步长的右正交不变性

对任意 (m\times m) 正交矩阵 (O\)，将 \(\Sigma\) 换成 \(\Sigma O\)，保持其他数据相同，则所有节点、(Q,z,y\) 对每个 (h>0\) 完全相同。

证明：\((\Sigma O)(\Sigma O)^\top=C\)，因子唯一性给出相同 (L\)，逐节点相同，最后使用根唯一性。这是实数恒等式，浮点乘法产生的近似协方差不自动逐位相同。

有限时域 Bellman 递推若保持每个动作的漂移、协方差、费用、可行集、信息集和终值，则后向归纳给出相同的动作值与最优动作集合。固定顺序的并列选择器也相同。允许 (O(t,x,a)\) 点态变化，但比较须保持同一 Itô 生成元及 admissible control 条件。本命题不证明神经网络权重的全局优化，也不声称任意状态坐标左旋转的离散不变性。

## 命题 2：一致性与单调性

设节点邻域内 (u\) 有有界四阶导数，所考察集合上 (b,C\) 有界。中心 Taylor 展开给出

\[
Q=u+h(b\cdot\nabla u+\tfrac12\operatorname{Tr}(CD^2u))+O(h^2),\qquad z=L^\top\nabla u+O(h).
\]

又 \(\|L^\top\nabla u\|^2=\nabla u^\top C\nabla u=\|\Sigma^\top\nabla u\|^2\)，故与原径向 Hamiltonian 一致。逐分量惩罚 \(\sum_j\tanh(z_j)^2\) 一般不满足该等式，不能作为同一模型无声替换。

记 (D=1+\beta h+3\kappa hy^2>0\)。隐函数求导得到

\[
w_i^\pm=\frac{\partial y}{\partial u(x_i^\pm)}=\frac1D\left(\frac1{2d}\mp\frac{\nu h}{2\sqrt{dh}}R_{z_i}\right). \tag{2}
\]

在零点梯度为零；其他点其范数为 (2t(1-t^2)\)，其中 (t=\tanh\|z\|\)。其最大值为 (4/(3\sqrt3)\)，故

\[
16d\nu^2h\le27 \tag{3}
\]

是所有 (w_i^\pm\ge0\) 的充分条件，且 \(\sum_{i,\pm}w_i^\pm=1/D\le1/(1+\beta h)\)。由此得到节点值 sup 范数稳定性。全局收敛还需边界、插值、终端条件、解的适定性及数值根误差控制。

正定范围可把 (2m\) 个节点换为 (2d\) 个。常规稠密协方差乘法为 (O(d^2m)\)，Cholesky 为 (O(d^3)\) 工作及 (O(d^2)\) 存储，是否获得实际优势需测量。现有 native C0 的 1–8 维输入只直接覆盖本版 (d\le8\)。

## 命题 3：完整因子拉回

对对称扰动 (E=dC\)，令 (M=L^{-1}EL^{-\top}\)，\(\Phi(M)=\operatorname{strictlower}(M)+\tfrac12\operatorname{diag}(M)\)。微分 (LL^\top=C\)，利用 (L^{-1}dL\) 为下三角，得到

\[
dL=L\Phi(M). \tag{4}
\]

对上游伴随 (G_L\)，取 (A=L^\top G_L\)、\(B=\operatorname{strictlower}(A)+\tfrac12\operatorname{diag}(A)\)、(S=(B+B^\top)/2\)。则

\[
G_C=L^{-\top}SL^{-1},\qquad G_\Sigma=2G_C\Sigma. \tag{5}
\]

证明：Frobenius 内积满足 \(\langle G_L,dL\rangle=\langle A,\Phi(M)\rangle=\langle S,M\rangle=\langle G_C,E\rangle\)。再用 (dC=d\Sigma\Sigma^\top+\Sigma d\Sigma^\top\) 和 (G_C\) 对称得到第二式。这是标准矩阵因子微分的直接推导。

输出伴随 (s\) 通过节点位置给出的贡献为

\[
(G_L)_{:,i}=s\sqrt{dh}\{w_i^+\nabla u(x_i^+)-w_i^-\nabla u(x_i^-)\}. \tag{6}
\]

若 (u\)、漂移、运行效用或其他系数共享参数，还须累加其余参数路径；这里不产生硬量化、序列化或外部质量的导数。对反对称 (K\)，扰动 (d\Sigma=\Sigma K\) 使 (dC=0\)，故 \(\langle G_\Sigma,\Sigma K\rangle=0\)。同一协方差和节点目标在右旋转后有 \(G_{\Sigma O}=G_\Sigma O\)。

## 命题 4：扰动界与退化边界

若 (C\) 与 \(\widetilde C\) 间的正定线段上有 \(\lambda_{\min}\ge\lambda_0>0\)、\(\lambda_{\max}\le\Lambda\)，由式 (4) 和 \(\|\Phi(M)\|_F\le\|M\|_F\)，

\[
\|DL(C)[E]\|_F\le\frac{\sqrt\Lambda}{\lambda_0}\|E\|_F,\qquad
\|L(C)-L(\widetilde C)\|_F\le\frac{\sqrt\Lambda}{\lambda_0}\|C-\widetilde C\|_F.
\]

若 (u\) 为 (K_u\)-Lipschitz，其余输入相同且满足 (3)，节点值稳定性给出

\[
|y(C)-y(\widetilde C)|\le\frac{K_u\sqrt{dh\Lambda}}{(1+\beta h)\lambda_0}\|C-\widetilde C\|_F. \tag{7}
\]

这是实数扰动界；浮点协方差、因子、插值与根误差还需另计。退化边界的标量因子 (L(\sigma^2)=|\sigma|\) 在零点不可微，虽复合目标可能可微，(4)–(5) 的逆矩阵形式不再适用。本版拒绝非正定输入。隐式添加 \(\varepsilon I\) 改变模型，应由另一个明确协议处理。

## 命题 5：有限节点本身不能完全各向同性

在 (m\ge2\) 时，有限支持正概率测度若对全部正交变换不变，只能支持于原点。否则非零原子 (v\) 的无限正交轨道上每个点都须有同样正质量，与总质量有限矛盾。原点支持的协方差为零。

所以有限非平凡节点测度无法同时具有非零各向同性协方差和对所有测试函数的完全旋转不变性。本构造固定的是扩散因子的表示：先从 (C\) 选同一 (L\)，然后用同一节点。没有将有限轴向测度本身证明为旋转不变。

## 实现接口与实验边界

后续协议需记录 `covariance_factor_kind`、(d,m\)、完整 (C/L\) 参数身份、正定检查与节点输入。现有径向 C0 根可消费规范节点值；新上游采样器及式 (4)–(6) 的拉回仍需实现和独立验收。已冻结的 A、失败 B、恢复 B2、七视频模式和费用均不修改。

随附有理数检查验证多项式节点、因子恒等式及拉回对偶关系，不能代替模型训练、GPU 执行或 HIA 浮点后端验收。
