# 固定单步可行性恢复：推导与执行边界

本目录是独立的新实验协议。旧 SLSQP 的失败、严格设计门和 admission=false 完整保留。
本步骤在源码发布后才允许执行一次；准备阶段仅运行合成小维检查。

## 1. 唯一输入和问题

固定失败更新为 `direct_nll_diagnostic_v1/run_v1/CANDIDATES.npz` 的
`direct_nll_update`，原始 F64 C 序字节 SHA 为
`7ba24541129eb5e6306abf81f7692c7ed0dba95651873c8c8ba2022f5f5ac386`。
父统计沿用已暴露的相同面板；原 design951 仅作为原值不变的比较臂输出。
旧失败回执中的两非负乘子原样保留，不在本步骤重新估计。

令 \(P\in\mathbb R^{16\times128}\)、\(R\in\mathbb R^{96\times128}\)，

\[
N\in\mathbb R^{128\times16},\qquad [P;R]N=0,
\qquad B=N^\top N\in\mathbb R^{16\times16}.
\]

完整 33 步路径损失 \(L\) 是条件 NLL 的和；已暴露 64 行的 \(D\) 是
相对父模型 NLL 变化的均值。两者均从完整冻结词表的质量压缩重算，
并使用已冻结提交 `282d9799007c698a9235dbcac9ec54f8bc2117e5`
中的 `fit.values_gradient` 和 `fit.measure`。
64 行中的 44 个冻结真标签只改变线性目标项，不改变下述曲率上界。

设计限额仍为 \(\alpha=-\log .951\)、\(d=.009\)。固定内余量

\[
\epsilon=10^{-6},\qquad
b=\begin{bmatrix}\alpha-\epsilon-L(U_0)\\d-\epsilon-D(U_0)\end{bmatrix}.
\]

原科学验收 .95/.01 以及保护和旧风险门也不改变。

## 2. 一次最小增量范数修正

令 \(g_L=\nabla L(U_0)\)、\(g_D=\nabla D(U_0)\)，

\[
A_i=N^\top g_i\in\mathbb R^{16\times28},\quad
K_{ij}=\langle A_i,B^{-1}A_j\rangle_F,\quad
a=K^{-1}b,
\]

\[
\Delta Z=B^{-1}(a_LA_L+a_DA_D),\qquad
\Delta U=N\Delta Z,\qquad U_1=U_0+\Delta U.
\]

这解出的是

\[
\min_{\Delta Z}\frac12\|N\Delta Z\|_F^2
\quad\text{满足}\quad
\langle A_L,\Delta Z\rangle=b_L,
\quad\langle A_D,\Delta Z\rangle=b_D.
\]

从拉格朗日驻点 \(B\Delta Z=a_LA_L+a_DA_D\) 代回两约束即得上述
2×2 系统。这里 \(B\) 是 16×16 矩阵，对 28 个输出列共同左乘；
若将 \(\Delta Z\) 按行展开，对应完整度量为 \(B\otimes I_{28}\)。
实现不需要构造这个 448×448 矩阵。

所最小化的是修正增量的能量，不能据此声称修复后总能量最优。
实现同时记录 \(\tfrac12\|\Delta U\|_F^2\)、\(\langle U_0,\Delta U\rangle_F\)
和 \(\tfrac12\|U_1\|_F^2\)。
对 \(N\) 的数值秩、\(B\) 与 \(K\) 的正定性进行检查；失败立即保留失败，
不加 jitter、不切换方法、不搜索步长、不重试。

## 3. 两个全局曲率上界

一行 softmax 的完整协方差为 \(\operatorname{diag}(p)-pp^\top\)。
其第 \(i\) 行绝对和为 \(2p_i(1-p_i)\le1/2\)，所以由 Gershgorin 界，
谱范数不超过 \(1/2\)。只更新 28 列时取主子矩阵仍满足同一界。
冻结词表质量可作为第 29 个固定 logit，故没有丢失分母耦合。

令 \(H\) 为 33 行路径特征、\(S\) 为已暴露 64 行特征。Taylor 积分余项给出

\[
L(U_0+\Delta U)\le L_0+\langle g_L,\Delta U\rangle_F
 +\tfrac14\|H\Delta U\|_F^2,
\]

\[
D(U_0+\Delta U)\le D_0+\langle g_D,\Delta U\rangle_F
 +\frac1{4\cdot64}\|S\Delta U\|_F^2.
\]

实现直接计算原坐标内积，不假定浮点两线性等式精确成立。
F64 相加产生保存候选后，重新取实际差
\(\widehat{\Delta U}=U_{1,\mathrm{saved}}-U_0\)，
两个 Taylor 式的线性项和二次项都使用这个实际差。
同时保存请求修正、实际差、二者最大舍入差及各自的原坐标线性残差。
对请求修正和保存候选实际差均要求
\(\|r\|_\infty\le10^{-8}\max(\|b\|_\infty,10^{-12})\)；
这是一项代数完整性门，不改变科学门限。
同时记录约化坐标两约束残差、两上界及实测值。
这些上界公式在精确算术下成立；本次 F64 求值和谱诊断不声称区间证明。

## 4. 固定联合入场条件和失败保留

只有上述代数完整性门通过，两 Taylor 上界分别不超过 \(\alpha,d\)，实测 F64 通过严格设计门，
F64 通过全部原缓存门，且一次 F32 安装预测通过全部原缓存门，
执行完整并且源码/输入身份未变化时，才输出原结构的
`actual_admission.all_cached_joint_gates_passed=true`。

每个面板继续保存逐行 ΔNLL、绝对变化、forward KL、top1 和父配分函数
分组误差。压缩统计保留可写 logits 和完整冻结质量，能够独立复算。
输出绑定修复后更新的原始字节 SHA；design951 比较臂逐字节保持原值。
发生异常时输出失败回执，保留已经生成的文件，不启动第二次尝试。

该步骤使用已暴露数据；即使全部缓存门通过，也只表示已暴露 160 行上的
一次可行性恢复。没有新模型调用、next64 读取、未见质量结论或总能量最优性结论。
