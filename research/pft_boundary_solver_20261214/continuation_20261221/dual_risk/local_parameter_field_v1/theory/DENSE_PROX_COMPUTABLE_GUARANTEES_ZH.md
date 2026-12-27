# Dense prox：可计算误差界、有限求解条件与固定支撑风险

本文接续 [DENSE_OUTPUT_PROX_AND_OWNER_SCOPE_ZH.md](DENSE_OUTPUT_PROX_AND_OWNER_SCOPE_ZH.md)，增加可直接用于实现的边界，不重复已有归一化标量表示。没有求解新真实 dense 候选、运行模型或修改已归档 FIELD。

固定 n 个 cell，声明有限正能量权重 \(0<q_i<\infty\)、可写 logits z_i、目标 y_i、冻结词表 logmass f_i。损失为完整分母的 \(\ell_i(v_i)\)，目标是 \(\sum_i\|v_i\|^2/(2q_i)\)，边界 \(L=\sum_i\ell_i\le\alpha\)。全篇乘子 \(\lambda\ge0\)；除以 lambda 的推理仅在 \(\lambda>0\) 使用。这里 q 是所声明问题的固定实数；只有 q 等于精确中心平方范数时，前文的特定 Frobenius 能量解释才原样成立。

## 1. 线性规模的 Hessian 逆乘

一 cell 的可写概率向量 p 满足 \(\sum_jp_j+p_0=1,\ p_0>0\)。记
\[
g=p-e_y,\quad\tau=\lambda q,\quad t_j=1+\tau p_j,\quad
H=q^{-1}I+\lambda(\operatorname{diag}p-pp^\top).
\]
Sherman–Morrison 分母可写为正数和
\[
\delta=1-\tau\sum_jp_j^2/t_j
=p_0+\sum_jp_j/t_j>0.
\]
于是对任意 x，
\[
H^{-1}x=q\left[
(x_j/t_j)_j+\frac{\tau}{\delta}(p_j/t_j)_j
\sum_kp_kx_k/t_k\right]. \tag{1}
\]
证明只需把 \(qH=\operatorname{diag}(t)-\tau pp^\top\) 代回，且
\(\tau p_j^2/t_j=p_j-p_j/t_j\)。分母还有
\[
\delta\ge p_0+\frac{1-p_0}{1+\tau p_{\max}}\ge\frac1{1+\tau}.
\]
每次逆乘只需 O(K) 个实数运算与存储，不需要 K×K 矩阵；这没有消除 softmax、局部 prox 和通信成本。

共同乘子的精确边界导数可计算为
\[
-\mathcal F'(\lambda)=
\sum_iq_i\left[
\sum_jg_{ij}^2/t_{ij}
+\frac{\tau_i}{\delta_i}
  \left(\sum_jp_{ij}g_{ij}/t_{ij}\right)^2
\right]>0. \tag{2}
\]
owner 局部算式(2)后只需归约标量，前提仍是同一冻结问题与乘子。

softmax 协方差每行 Gershgorin 上界不超过
\(2p_j(1-p_j)\le1/2\)，且下界非负。因此
\[
q^{-1}I\preceq H\preceq(q^{-1}+\lambda/2)I,\qquad
\frac{q\|g\|^2}{1+\tau/2}\le g^\top H^{-1}g\le q\|g\|^2. \tag{3}
\]
式(1)是实数恒等式：若浮点 p 与 p0 只近似归一，正和分母与减法分母也只近似相同，必须计入误差，不能将其当任意数组的精确恒等式。

## 2. 可构造的有限乘子上界

取 \(\beta=\alpha/(2n)>0\)，令完整 rival 间距为
\[
s_i=\log(e^{f_i}+\sum_{j\ne y_i}e^{z_{ij}})-z_{iy_i},
\quad
\bar a_i=\max(0,s_i-\log(\operatorname{expm1}\beta)),
\quad\bar v_i=\bar a_i e_{y_i}.
\]
于是 \(\bar L\le n\beta=\alpha/2\)，\(\bar E<\infty\)。非平凡
\(L(0)>\alpha\) 时 \(\bar E>0\)。

给定 lambda 的精确 prox 满足
\(E(v_\lambda)+\lambda L(v_\lambda)\le\bar E+\lambda\bar L\)，故
\(L(v_\lambda)\le\bar L+\bar E/\lambda\)。选择
\[
\lambda_{\rm hi}=4\bar E/\alpha
\]
就有 \(L(v_{\lambda_{\rm hi}})\le3\alpha/4<\alpha\)。这提供显式高端，不依赖“无限倍增会在某个预设次数内成功”的说法。强对偶另给
\[
\lambda_*\le\bar E/(\alpha-\bar L)\le2\bar E/\alpha,
\]
因为 \(0\le E_*=d(\lambda_*)\le\bar E-\lambda_*(\alpha-\bar L)\)。

机器实现不能直接把舍入后的上述公式当 Slater 点；必须先验证所保存 \(\bar v\) 的损失上界不超过 \(\alpha/2\)，再使用其精确有理能量形成高端。若高端保存为有限精度数，必须向上包围精确的 \(4\bar E/\alpha\)，不能向下舍入后仍引用该保证。

## 3. 内层残差到可靠外层区间

任意近似局部点 \(\tilde v_i\) 的残差为
\(r_i=\tilde v_i/q_i+\lambda\nabla\ell_i(\tilde v_i)\)。
强凸梯度单调性与 Cauchy–Schwarz 给
\[
\|\tilde v_i-v_i(\lambda)\|\le q_i\|r_i\|=:e_i,\qquad
|\ell_i(\tilde v_i)-\ell_i(v_i(\lambda))|\le\sqrt2 e_i. \tag{4}
\]
后一式来自完整 softmax 可写梯度范数不超过 \(\sqrt2\)，不要求已求准归一化标量根。

若已有真实 loss 区间 \([\ell_i^-,\ell_i^+]\) 与真实残差分量区间
\([r_{ij}^-,r_{ij}^+]\)，精确计算
\[
R_i^2=\sum_j\max(|r_{ij}^-|,|r_{ij}^+|)^2,\quad
e_i^+\ge q_i\sqrt{R_i^2}
\]
并向上包围平方根，则
\[
\mathcal F(\lambda)\in
\left[\sum_i\max(0,\ell_i^--\sqrt2 e_i^+),\;
      \sum_i(\ell_i^++\sqrt2 e_i^+)\right]. \tag{5}
\]
所有扣减项用向上误差界，所有下/上端点分别向外舍入。只有整段位于 alpha 一侧才更新 lambda 区间。跨过 alpha 时可提高内层与函数精度、采用下一节的可行构造，或在预算后保留未决，不能添加猜测容差判符号。

### 区间构造的实现合同

保存的有限二进制 q、lambda、z、v 先解释为精确有理数。选精确移位
\(m\ge\max(f^+,\max_j(z_j+\tilde v_j))\)，用有保证的 exp/log 向外包围得到
\(w_j=e^{z_j+\tilde v_j-m}\)、\(w_0=e^{f-m}\) 的区间。
正数精确求和形成 \(T^-\le\sum_jw_j+w_0\le T^+\)，并检查 \(T^->0\)。随后
\[
p_j\in[w_j^-/T^+,w_j^+/T^-]\cap[0,1],
\]
\[
\ell_i\in[m+\log^-T^--z_y-\tilde v_y,\;
          m+\log^+T^+-z_y-\tilde v_y].
\]
代入残差形成分量包围。这要求覆盖输入转换、函数求值、端点运算及舍入，不能是普通 F64 值加一个猜测 epsilon。任意精度库的精度、指数范围、最大工作量也须预设上限。

保存的 F64 frozen_logmass 本身不证明真实完整词表质量的误差范围。可把它作为精确常数定义缓存 surrogate；若要真实完整词表保证，必须另有真实 f 或冻结质量的有效区间。本节不凭四舍五入 logmass 虚构这个条件。

### 原问题下界与外层导数区间

在同一有理常数目标下，
\[
D^-=E(\tilde v)+\lambda(\sum_i\ell_i^--\alpha)
-\frac12\sum_iq_iR_i^2\le E_* . \tag{6}
\]
此式不要求近似点可行；罚项取上界、loss 取下界，方向不可颠倒。只有另有可行上界 E^+，\(E^+-D^-\) 才给最优性差距。

令 \(G_i^-,G_i^+\) 包围 \(\|\nabla\ell_i(\tilde v_i)\|\)：由概率分量区间逐项取最小/最大绝对值及向外平方根即可。梯度的 Lipschitz 常数不超过 1/2，真 prox 处梯度范数被
\[
l_i=(G_i^- - e_i^+/2)_+,\quad
u_i=\min(\sqrt2,G_i^++e_i^+/2)
\]
包围。结合式(3)，
\[
-\mathcal F'(\lambda)\in
\left[\sum_i\frac{q_i l_i^2}{1+\lambda q_i/2},\;
      \sum_iq_i u_i^2\right]. \tag{7}
\]
端点继续向外计算。若左端是零，就尚未数值证明非零导数下界。Newton 可作为提案，但可靠符号判定依赖式(5)。

## 4. 有限预算与一个不搜索的可行化步骤

明确采用零初始化 \(v^{(0)}=0\)。\(\lambda=0\) 时直接取 \(v=0\)，不使用带零底数的迭代次数表达。对固定正 lambda，局部函数强凸常数 \(m_i=1/q_i\)、光滑常数
\(M_i=1/q_i+\lambda/2\)。步长 \(1/M_i\) 的梯度下降是收缩：
\[
\|v^{(k)}-v_i(\lambda)\|
\le\left(\frac{\lambda q_i}{2+\lambda q_i}\right)^k
       \sqrt2\lambda q_i. \tag{8}
\]
证明使用更新映射 Jacobian 的特征值位于
\([0,1-m_i/M_i]\)，以及零点的初始残差界。
给定正目标误差，即可从式(8)算出有限步数；用 lambda_hi 的 M 和初始误差则对整个外层区间统一有效。这个步数可能很大，有限不等于高效。实际实现应预设预算，不能完成时报告未决；不能把未完成内层当成精确外层 oracle。

还可用已验证的 Slater 点 \(\bar v\) 作一次确定的凸插值。
设 \(\bar L^+\le\alpha/2\)，选择预设余量 \(\xi>0\)，使
\(\beta_0=\alpha-\xi>\bar L^+\)。
对任意保存点 \(\tilde v\) 及其 loss 上界 \(\tilde L^+\)，若
\(\tilde L^+\le\beta_0\) 取 t=0；否则取
\[
t=\frac{\tilde L^+-\beta_0}{\tilde L^+-\bar L^+}\in(0,1),\qquad
v^{\rm mix}=(1-t)\tilde v+t\bar v .
\]
凸性保证 \(L(v^{\rm mix})\le\beta_0\)，无需线搜索或新模型数据。

若实际保存的二进制点 \(\hat v\) 是对该精确有理混合点的舍入，精确解码差值并向上计算
\[
e_{\rm store}\ge\sqrt2\sum_i\|\hat v_i-v_i^{\rm mix}\|.
\]
仅当 \(e_{\rm store}\le\xi\) 才得到 \(L(\hat v)\le\alpha\)。
这样 \(E(\hat v)\) 可按所声明有理 q 精确计算，结合式(6)形成有效可行上界与下界差。实际 F32 模型安装、gate 乘法或 GEMM 的额外误差仍需另包围/实测，不会由系数文件的舍入界自动消失。

## 5. 原概率阈值与有限精度条件

上述公式先对声明为精确常数的 alpha 成立。若要求的是
\(\rho\) 与 \(\alpha_{\rm true}=-\log\rho\)，先求
\([\alpha^-,\alpha^+]\) 并固定 rho 的精确解释。
可行检查使用 loss 上界 \(\le\alpha^-\)，式(6)使用扣项
\(\lambda\alpha^+\)。外层只有
\(\mathcal F^+\le\alpha^-\) 或 \(\mathcal F^->\alpha^+\) 才确认符号。
Slater 使用 \(\bar L^+\le\alpha^-/2\)，高端使用
\(4\bar E/\alpha^-\)。不能把舍入后的 log 阈值与原概率边界混同。

实际保证要求数据、标签、可写列与完整分母冻结；exp/log 输入转换和端点运算全部覆盖；残差、loss、能量来自同一返回向量；owner 的误差和归约误差进入式(5)(6)；精度、指数范围、迭代和墙钟都有预设上限。普通 F64 值不能直接替代这些区间。安装到 F32 执行层还要另外包围 normalizer、gate、GEMM 与输出存储误差。

当 K=V 且 V>=2 时，取 \(p_0=0\)、移除冻结项，式(1)–(8)、Slater 与区间论证仍成立。能量项使 Hessian 正定，虽 softmax 有共同平移自由度；精确 KKT 还给 \(\sum_jv_j=0\)。前文依赖有限 f 的单 C 括区间不能直接搬用，但本文件的梯度/残差路线不依赖它。

28 个可写列配一个保存 F64 bucket 可以定义明确的缓存 surrogate；没有有效 bucket 区间就不能称为精确真实全词表保证。所有 50304 列可写时，单个桶无法保留逐列差异，必须取得对应完整父 logits。已保存 logits 可按源身份读取，无需凭桶伪造缺失列，也不必在已有缓存存在时重复模型前向。

## 6. dense 系数改变后，固定支持风险界可以怎样复用

对任意完整 logit 增量 d、任意真实标签 t，令父概率为 p。恒等式
\[
\Delta\ell_t=\log\sum_jp_j e^{d_j}-d_t
\]
与 \(\min d\le\log\sum_jp_je^{d_j}\le\max d\) 给出
\[
|\Delta\ell_t|\le\operatorname{osc}(d):=\max_jd_j-\min_jd_j. \tag{9}
\]
所以概率风险需要的是完整输出振幅，不只是 target 增量。该不等式也覆盖真实标签在可写集合外的情形。

假设固定 cell 支持两两不相交，半径平方为 \(r_i^2\)，中心平方范数为
\(\rho_i=\|c_i\|^2\)，实数 gate 是
\(\phi_i(h)=(1-\|h-c_i\|^2/r_i^2)_+^2\)。
实际声明的正归一化常数为 \(q_i^{\rm impl}\)。
在支持内写 \(x=\|h-c_i\|/r_i\in[0,1]\)，则
\[
\left|\phi_i(h)\frac{h^\top c_i}{q_i^{\rm impl}}\right|
\le\frac{\rho_i+r_i^2/4}{q_i^{\rm impl}}=:C_i. \tag{10}
\]
证明：Cauchy–Schwarz 给 \(|h^\top c_i|\le\rho_i+r_ix\sqrt{\rho_i}\)；
Young 不等式给 \(r_ix\sqrt{\rho_i}\le\rho_i x^2+r_i^2/4\)。
再用 \((1-x^2)^2(1+x^2)\le1\) 与 \((1-x^2)^2\le1\) 即得。
这是足够界，不声称为最紧振幅。

若只写 K 个坐标，令 \(Jv_i\) 包含其余冻结坐标的零增量。
结合(9)(10)，固定 dense 场有
\[
|\Delta\ell_t(h)|
\le G_{\rm dense}\mathbf1_A(h),\qquad
G_{\rm dense}=\max_i C_i\operatorname{osc}(Jv_i),\quad
A=\bigcup_i\operatorname{supp}^{\circ}\phi_i . \tag{11}
\]
有冻结类时 \(\operatorname{osc}(Jv_i)=\operatorname{osc}(0,v_{i1},\ldots,v_{iK})\)；
全词表可写时只需 \(\operatorname{osc}(v_i)\)。
负的投影比例不影响振幅式，因为用了绝对值。
不能把已经验证给旧 scalar candidate 的常数 17 直接转给任意 dense 向量。
native 版本还必须把 gate、分母重算、比例、输出舍入和支持判断的误差加入实际振幅界，
并使用真正执行 zero-bypass 的支持事件；式(10)本身只适用于上述实数模型。

### 对同一固定支持的统一结论

冻结 backbone、支持事件 A 与分布 \(\mu\)。考虑任意一族函数 \(\mathcal C\)，
它们都在 A 外实际保持原输出，且 A 内都满足同一个经验证上界
\(\operatorname{osc}(\Delta z)\le G\)。则逐点同时有
\[
\sup_{F\in\mathcal C}|\Delta\ell_F(h,t)|\le G\mathbf1_A(h),
\quad
\sup_{F\in\mathcal C}\mathbb E_\mu|\Delta\ell_F|\le G\pi,\quad
\pi=\Pr_\mu(h\in A). \tag{12}
\]
因此任何有效的支持概率上置信界事件 \(\{\pi\le U\}\) 同时控制整个族；
不需按 dense 参数个数作联合界。甚至在看过同一支持抽样后选择系数，
只要 A 事先固定且所选函数仍满足统一 G，式(12)仍在同一个置信事件上成立。
这是逐点统一包络的直接推论，不是对任意数据依赖模型的泛化定理。

该复用不允许依据抽样移动中心、改变半径、增添支持、改变 backbone 或目标分布。
teacher-forced 隐状态的分布也不能直接代替更新后自由生成前缀的分布。
分布式 owner 可以分别证明局部振幅不超过统一 G，再取不相交支持上的最大值；
全局路径概率、最小能量、版本一致性和归属完整性仍需独立协调。

## 7. 可关闭的有限问题与剩余目标

上述推导给出有限凸端点的 O(K) 逆乘、显式 Slater 高端、内层到外层误差包围、
可验证下界与一次确定的可行化。它没有执行真实 33×50304 dense 拟合，
没有把旧标量候选换成向量候选，也没有证明前向模型或分布式全网络训练提速。

完整旧 teacher logits 的可用性须单独通过源字节、标签、hidden、原型及可写列身份检查。
如果身份一致，后续真实完整词表缓存问题不需要新增模型观察；仍须保存/绑定全 logits，
而不能从一个 frozen bucket 反求逐列值。实验实现应区分：精确有理输入定义的实数问题、
普通 F64 近似求解、经区间包围的端点结论、实际 F32 模型观测。这四层不能互相代替。
