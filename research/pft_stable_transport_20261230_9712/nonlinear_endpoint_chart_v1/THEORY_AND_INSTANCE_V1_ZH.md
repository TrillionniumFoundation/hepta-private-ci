# 非线性端点局部构造与二次算例 V1

## 对象与定理

固定实值输出映射 F、父参数 θ0、线性编辑映射 R，求
H(z)=F(θ0+Rz)−F(θ0)=d。已知输入/输出本身不指定这些对象，也不识别历史权重。

本轮只读核对了 hepta-papers 的 journal/jmlr 分支：
[02_framework.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/journal/jmlr/papers/LLM_theory/source/sections/02_framework.tex)，
Git blob 3c015f2b4511d16ec2c7b095cbe2481735e684db；
[05_feedback_control.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/journal/jmlr/papers/LLM_theory/source/sections/05_feedback_control.tex)，
Git blob c952d61f7c9bacc26e73f7d037de6c395a39e495。
前者指定参数、优化器记忆及采样上下文，后者建立指定干预基下的局部控制与残差成本。
本补充将确定的非线性输出端点写成局部收缩问题，未修改原论文。

在闭球 Bρ 的开邻域可微，z 与残差同维、使用相容范数，且

\[
\|I-DH(0)\|\le\beta<1,\quad
\|DH(x)-DH(y)\|\le\gamma\|x-y\|,\quad \delta\ge\|d\|,
\]
\[
\delta+\beta\rho+\gamma\rho^2/2\le\rho,\qquad q=\beta+\gamma\rho<1,
\]

则 T(z)=d+z−H(z) 自映射且收缩，有唯一 z*∈Bρ。
精确迭代按 q 的几何上界收敛，参数位移≤||R||ρ。
完整证明和范围反例见 NONLINEAR_ENDPOINT_STATIC_REVIEW_V1_ZH.md。

舍入误差 ||e_k||≤ε 时，半径条件须再加 ε。固定非零误差一般只给
ε/(1−q) 邻域；ε_k→0 才由误差卷积保证趋于精确解。
对任意球内点，

\[
\|z-z_*\|\le\frac{\|H(z)-d\|}{1-q}.
\]

前向有证明的误差 η 时分子加 η，包括基线 F 与本次 F 两项误差。
实际应用 R 的误差也须计入。本算例精确有理多项式求值使 η=0；
不能把这个事实迁移到普通浮点模型。

唯一性仅在 θ0+RBρ 内；不保证全参数最小范数、历史权重或任意 LLM 的导数界。
资格失败不等于目标不可达。这是标准收缩论证的工程实例，不主张新数学发现。

## 精确二次实现

维数限制 1 至 4，使用无穷范数：

\[
H_i(z)=\sum_j A_{ij}z_j+\sum_{j,k}Q_{ijk}z_jz_k.
\]

由完整系数计算

\[
\beta=\max_i\sum_j|\delta_{ij}-A_{ij}|,\qquad
\gamma=\max_i\sum_{j,k}|Q_{ijk}+Q_{ikj}|.
\]

Hessian 的全绝对和给出全域 Jacobian Lipschitz 上界，包含交叉项并消除反对称项。
不接受调用者另传较小 gamma。每步舍入至 2^(−b) 网格，精确有号中点到偶数，
ε=2^(−b−1)。残差未达标且舍入后不再变化时返回 quantization_stall；
预算耗尽不标为成功。

## 同一物理端点的两个坐标系

固定 θ0=0 与

\[
F(\theta)=
(\theta_1+\theta_3^2/4,\ \theta_2+\theta_1\theta_3/8).
\]

第一项为编辑目标、第二项为保护目标。仅要求终端第二输出接近零，
不声称每个中间迭代、未观测任务或完整模型均受保护。

\[
R_0=\begin{pmatrix}1&0\\0&1\\1/8&1/8\end{pmatrix},\quad
H_{0,1}=z_1+(z_1+z_2)^2/256,\quad
H_{0,2}=z_2+z_1(z_1+z_2)/64.
\]

固定目标 d=(1050881/16810000,0)。
制造解 z*0=(1/16,−1/16400)，对应
θ*=(1/16,−1/16400,8/1025)。
求解器无制造解入口，仅接收 A,Q,d 与半径、精度、预算；
独立参考直接计算三参数 F。这仍是合成资格算例。

另取 B=diag(3/4,7/8)、R1=R0 B、A1=B、Qi1=BᵀQi0B。
两个坐标系覆盖相同子空间，物理端点相同，参考 z*1=(1/12,−1/14350)。

| 坐标系 | beta | gamma | q（ρ=1/4） |
|---|---:|---:|---:|
| R0 | 0 | 1/16 | 1/64 |
| R1 | 1/4 | 39/1024 | 1063/4096 |

二者均满足 b=80 的不变球条件。目标残差10^(−18)，最多64次更新。
每一条后验误差界都与已知参考核对，单例迭代差不作为模型训练加速证据。

## 成本与范围

显式记录 Fraction 算术原语、前向、舍入、位数检查；整数比较、divmod、
循环、分配等由完整子进程 CPU/wall/RSS 覆盖，原语计数不是总机器指令数。
参考运算另列次数，失败与拒绝成本保留。

零 autograd 调用不表示无需导数信息：A、Q 已提供 JR 与曲率。
一般模型中 R 构造、导数界验证、全局前向及存储误差都有成本。
把 R 分给多个节点不会使非线性 F 自动可分离。
本次不读取 checkpoint，不运行 encoder、模型下载、物理网络或隐藏验证集。
有限资格只覆盖新对象，不重跑既有 point、interval、ledger 或 HIA 实验。

