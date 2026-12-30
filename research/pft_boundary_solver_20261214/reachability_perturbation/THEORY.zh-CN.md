# 从逐段算子误差到参数边界解误差

日期：2026-12-14。承接本轮 `CONTROL_REACHABILITY.zh-CN.md` 的有限耦合线性控制问题。本补充补齐一个条件：传播矩阵只能近似求得时，必须把误差带到最终边界解，不能只报告局部算子的精度。

下面给出明确条件与完整证明。推导使用经典的矩阵扰动、正交投影和强凸二次目标思想，不把这些公式称为新的普遍反演原理。这里所用各条界在下文自足证明，不依赖外部文献中未展示的定理。

## 1. 模型、坐标与误差的含义

真实系统为

\[
z_{k+1}=A_kz_k+\sum_j B_{k,j}u_{k,j},\quad k=0,\ldots,H-1,
\qquad y=Cz_H.
\]

维度、时序、初态、C、控制槽和目标均固定。所有矩阵都是同一真实线性系统的系数。已知近似 \(\widehat A_k,\widehat B_{k,j}\)，且有外部有效的算子 2 范数界

\[
\|A_k-\widehat A_k\|_2\le\alpha_k,
\quad \|B_{k,j}-\widehat B_{k,j}\|_2\le\beta_{k,j}. \tag{1}
\]

误差界可以来自严格区间计算或其他已证明来源。一个浮点计算出的差值、一个高精度比较余量或单个方向误差，不会自动成为 (1)。以下所有标量上界也必须精确或向外评估，才能成为机器结果的有效界。

控制成本矩阵 \(R\succ0\) 及终端误差矩阵 \(\Sigma\succ0\) 精确、共同已知。为便于按槽分布计算，假设 R 是对应的块对角矩阵。令

\[
w=R^{1/2}u,\quad W=R^{-1/2},\quad S=\Sigma^{-1},
\quad F=KW,\quad \widehat F=\widehat K W.
\]

这里 w 是代价白化后的控制坐标；它不自动等于模型的原始参数。若 z 中包括参数及 optimizer memory，实际参数终端须用指定的选择矩阵提取，见第 5 节。

## 2. 非交换传播：先取得整个 K 的误差

定义后向观测传播

\[
\Psi_k=C A_{H-1}\cdots A_k,\qquad\Psi_H=C,
\quad\widehat\Psi_k=C\widehat A_{H-1}\cdots\widehat A_k.
\]

原问题的控制槽矩阵和自由终端为

\[
K_{k,j}=\Psi_{k+1}B_{k,j},\quad y_{\rm free}=\Psi_0z_0,
\quad b=y_{\rm target}-y_{\rm free}.
\]

所有乘法顺序保留。设 \(a_k\ge\|\widehat A_k\|_2+\alpha_k\)、\(q_k\ge\|\widehat\Psi_k\|_2\)。从 \(d_H=0\) 递推

\[
\boxed{d_k=d_{k+1}a_k+q_{k+1}\alpha_k.} \tag{2}
\]

则 \(\|\Psi_k-\widehat\Psi_k\|_2\le d_k\)。证明使用恒等式

\[
\Psi_k-\widehat\Psi_k
=(\Psi_{k+1}-\widehat\Psi_{k+1})A_k
+\widehat\Psi_{k+1}(A_k-\widehat A_k).
\]

应用三角不等式与次乘性，再从 H 向前归纳即可。没有交换不同 A，也没有把它们替换成平均矩阵。等价的完整乘积恒等式是

\[
A_{t-1}\cdots A_s-\widehat A_{t-1}\cdots\widehat A_s
=\sum_{i=s}^{t-1}A_{t-1}\cdots A_{i+1}
(A_i-\widehat A_i)\widehat A_{i-1}\cdots\widehat A_s,
\]

空乘积为 I。它明确显示局部误差可以被上下游传播放大。

令 \(W_{k,j}=R_{k,j}^{-1/2}\)，并取
\(\widetilde\beta_{k,j}\ge\beta_{k,j}\|W_{k,j}\|_2\)、
\(v_{k,j}\ge\|\widehat B_{k,j}W_{k,j}\|_2\)。每个白化槽误差满足

\[
\boxed{e_{k,j}=d_{k+1}(v_{k,j}+\widetilde\beta_{k,j})
+q_{k+1}\widetilde\beta_{k,j},
\quad \|F_{k,j}-\widehat F_{k,j}\|_2\le e_{k,j}.} \tag{3}
\]

证明与 (2) 相同：先在真实 B 上乘传播误差，再加近似传播乘 B 的误差。横向拼接各槽后，对任意分块向量 x，
\(\|\Delta F x\|\le\sum e_{k,j}\|x_{k,j}\|\)，用 Cauchy–Schwarz 得

\[
\boxed{\|F-\widehat F\|_2\le
\varepsilon:=\sqrt{\sum_{k,j}e_{k,j}^2},\qquad
\|b-\widehat b\|_2\le\eta:=d_0\|z_0\|_2.} \tag{4}
\]

更大的有效上界也可以使用。若 C、初态、目标或成本本身不确定，须另外传播这些差值；不能直接继续使用 (4) 的原数值。

## 3. Soft 解：同时覆盖模型误差和数值求解残差

定义真实与近似目标

\[
J(w)=\tfrac12\|w\|^2+\tfrac12(Fw-b)^TS(Fw-b),
\quad\widehat J(w)=\tfrac12\|w\|^2+
\tfrac12(\widehat Fw-\widehat b)^TS(\widehat Fw-\widehat b).
\]

两者都有唯一极小点 \(w_*\)、\(\widehat w_*\)，因为

\[
H=I+F^TSF\succeq I,\qquad\widehat H=I+\widehat F^TS\widehat F\succeq I.
\]

不要求 F 满秩。令 \(\widetilde w\) 为实际返回的任意候选，并重算近似 normal residual

\[
\widehat r=\widetilde w+\widehat F^TS
(\widehat F\widetilde w-\widehat b),\quad
\|\widehat r\|_2\le\rho.
\]

再记 \(\widehat e=\widehat F\widetilde w-\widehat b\)、
\(f\ge\|\widehat F\|_2\)、\(s\ge\|S\|_2\)。由 (4) 构造

\[
d=\varepsilon\|\widetilde w\|_2+\eta,
\qquad
\boxed{\gamma=\rho+s\{\varepsilon\|\widehat e\|_2+(f+\varepsilon)d\}.} \tag{5}
\]

则真实梯度、白化参数误差与真实目标次优量满足

\[
\boxed{\|\nabla J(\widetilde w)\|_2\le\gamma,
\quad \|\widetilde w-w_*\|_2\le\gamma,
\quad0\le J(\widetilde w)-J(w_*)\le\gamma^2/2.} \tag{6}
\]

**证明。** 写 \(\Delta F=F-\widehat F\)、\(\Delta b=b-\widehat b\)、
\(\delta e=\Delta F\widetilde w-\Delta b\)，所以 \(\|\delta e\|\le d\)。直接展开得到

\[
\nabla J(\widetilde w)=\widehat r+
\Delta F^TS\widehat e+F^TS\delta e.
\]

三角不等式给第一项结论。由于 \(\nabla J(\widetilde w)=H(\widetilde w-w_*)\)
且 \(H\succeq I\)，其逆范数不超过 1，得到参数界。二次函数的精确等式

\[
J(\widetilde w)-J(w_*)=
\tfrac12\nabla J(\widetilde w)^T H^{-1}\nabla J(\widetilde w)
\]

给出目标界。若另有已验证的 \(H\succeq\mu I\)、\(\mu\ge1\)，参数界可改为 \(\gamma/\mu\)，目标界改为 \(\gamma^2/(2\mu)\)。本资格统一使用不依赖秩的 \(\mu=1\)。

原控制坐标满足

\[
\|\widetilde u-u_*\|_R=\|\widetilde w-w_*\|_2\le\gamma,
\quad\|\widetilde u-u_*\|_2\le\|R^{-1/2}\|_2\gamma. \tag{7}
\]

如果 R 的最小特征值很小，后一欧氏界可能很差；白化强凸性不会消除成本尺度本身的影响。

## 4. 真正的终端输出和目标值可以偏离名义值多少

真实终端目标残差为

\[
e=F\widetilde w-b=\widehat e+\delta e.
\]

因而

\[
\boxed{\|e-\widehat e\|_2\le d,
\qquad\|e\|_2\le\|\widehat e\|_2+d.} \tag{8}
\]

这包含自由终端误差 \(\eta\)。只写 \(\Delta F\widetilde w\) 而忘记自由轨迹误差，除非初态传播精确，否则不够。

同一候选的控制代价相同，所以

\[
J(\widetilde w)-\widehat J(\widetilde w)
=\widehat e^TS\delta e+\tfrac12\delta e^TS\delta e,
\]

从而

\[
\boxed{|J(\widetilde w)-\widehat J(\widetilde w)|
\le V:=s(\|\widehat e\|_2d+d^2/2).} \tag{9}
\]

组合 (6) 后，真实最优值落在可报告区间

\[
\max\{0,\widehat J(\widetilde w)-V-\gamma^2/2\}
\le J(w_*)\le\widehat J(\widetilde w)+V. \tag{10}
\]

近似目标本身也有
\(0\le\widehat J(\widetilde w)-\widehat J(\widehat w_*)\le\rho^2/2\)。因此

\[
\boxed{-V-\gamma^2/2\le J(w_*)-\widehat J(\widehat w_*)
\le V+\rho^2/2.} \tag{11}
\]

这里既没有把线性求解 residual 置零，也没有把近似最优值直接等同真实最优值。

## 5. 控制选择如何转成实际参数终端

设 D 是从完整增广状态中提取目标参数坐标的已知线性映射。把第 2 节的 C 换成 D，可得到

\[
\theta_H(w)=\theta_{\rm free}+F_\theta w,
\qquad \widehat\theta_H(w)=\widehat\theta_{\rm free}+\widehat F_\theta w,
\]

以及 \(\varepsilon_\theta\ge\|F_\theta-\widehat F_\theta\|_2\)、
\(\eta_\theta\ge\|\theta_{\rm free}-\widehat\theta_{\rm free}\|_2\)。同一候选的真实参数与预测参数差满足

\[
\|\theta_H(\widetilde w)-\widehat\theta_H(\widetilde w)\|_2
\le\eta_\theta+\varepsilon_\theta\|\widetilde w\|_2. \tag{12}
\]

真实最优控制的参数终端则满足

\[
\|\theta_H(\widetilde w)-\theta_H(w_*)\|_2
\le(\|\widehat F_\theta\|_2+\varepsilon_\theta)\gamma. \tag{13}
\]

两式相加给预测参数终端与真实最优参数终端的总界。它选择的是上述已知动力学、成本和边界下的参数，不宣称恢复产生训练样本的唯一历史权重。

## 6. Hard 边界：满行秩间隙给稳定的条件

设 F 有 q 行、d 列且 q 不超过 d。如果已验证

\[
\sigma_{\min}(\widehat F)\ge\widehat\sigma>\varepsilon,
\qquad\sigma=\widehat\sigma-\varepsilon>0, \tag{14}
\]

则真实 F 满行秩且最小奇异值至少为 \(\sigma\)。这是对任意 v 使用
\(\|F^Tv\|\ge\|\widehat F^Tv\|-\|\Delta F^Tv\|\ge\sigma\|v\|\)
直接得到的，不需要对近零奇异值做浮点阈值判定。全部终端 b 都可达。

令近似与真实最小能量控制分别为

\[
\widehat w=\widehat F^T(\widehat F\widehat F^T)^{-1}\widehat b,
\qquad w=F^T(FF^T)^{-1}b.
\]

令 \(P=F^\dagger F\) 是真实行空间的正交投影。精确分解为

\[
w-\widehat w=F^\dagger(b-F\widehat w)-(I-P)\widehat w. \tag{15}
\]

右侧两项分别在真实行空间和其正交补，因此平方范数可以直接相加。又因
\(\widehat w=\widehat F^T\widehat\lambda\)、
\(\|\widehat\lambda\|\le\|\widehat b\|/\widehat\sigma^2\)，有

\[
\|(I-P)\widehat w\|
=\|(I-P)(\widehat F-F)^T\widehat\lambda\|
\le\varepsilon\|\widehat b\|/\widehat\sigma^2.
\]

结合 \(\|F^\dagger\|\le1/\sigma\) 与
\(\|b-F\widehat w\|\le\eta+\varepsilon\|\widehat w\|\)，得到

\[
\boxed{\|w-\widehat w\|_2^2\le
\left(\frac{\eta+\varepsilon\|\widehat w\|_2}{\sigma}\right)^2+
\left(\frac{\varepsilon\|\widehat b\|_2}{\widehat\sigma^2}\right)^2.} \tag{16}
\]

记右侧平方根为 B，则能量差绝对值不超过
\(\|\widehat w\|B+B^2/2\)。这是一个有间隙、明确控制空间的稳定选择界。

对任意名义候选 \(\widetilde w\)，还存在真实可行修正，其范数不超过

\[
\frac{\|\widehat F\widetilde w-\widehat b\|+
\varepsilon\|\widetilde w\|+\eta}{\sigma}. \tag{17}
\]

修正等于 \(F^\dagger(b-F\widetilde w)\)。若真实 F 尚未知，(17) 是存在性和成本界，不是已经可以执行该修正的算法。

## 7. 两个任意小的反例：秩和目标值域分别都需要条件

取任意有理 \(\delta>0\)。第一例为

\[
\widehat F=\begin{pmatrix}1&0\\0&0\end{pmatrix},\quad
F_\delta=\begin{pmatrix}1&0\\0&\delta\end{pmatrix},\quad
b=\widehat b=\binom01.
\]

扰动的秩为 1，算子范数为 \(\delta\)。近似系统不可达；真实系统可达，最小控制 \((0,1/\delta)\)，能量 \(1/(2\delta^2)\)。即使近似矩阵唯一非零奇异值为 1，且 \(\delta<1\)，也不能阻止秩增加。**秩亏矩阵的非零谱间隙不是满行秩条件 (14) 的替代。**

第二例保持秩不变：

\[
\widehat F=\binom10,\quad F_\delta=\binom1\delta,
\quad b=\widehat b=\binom10.
\]

两矩阵始终秩一，其非零奇异值至少为 1。名义目标用控制 1 达到；真实方程却同时要求 w=1 与 \(\delta w=0\)，因此不可达。单凭同秩和非零奇异值间隙，不能保证同一个 b 继续属于列空间。必须额外验证真实值域成员关系，或约束扰动保持相关值域及目标的一致性。

同一第二例采用 \(S=I\) 的 soft 目标时，近似解为 1/2，真实解为 \(1/(2+\delta^2)\)。它连续收敛到名义解，符合第 3 节无需秩条件的结论。该对比说明硬约束中不连续的是精确可达要求，不能靠把 residual 写成零来规避。

## 8. 何时局部 HCSN/JVP 界足以提供 (1)

只有所有矩阵列都来自同一线性算子和固定坐标，且第 i 列误差具有有效欧氏界 \(c_i\)，才可推得

\[
\|\Delta A\|_2\le\|\Delta A\|_F\le\sqrt{\sum_i c_i^2}.
\]

若只有若干指定 JVP 方向，就只知道该子空间上的作用。例：\(\Delta A=\operatorname{diag}(0,L)\) 在方向 \(e_1\) 上误差为零，但整个算子误差可以是任意 L。这阻止把一次局部精度报告直接作为整个 K 的误差。

已有 reward/JVP 区间参考能包围固定有限矩阵下的 action 和方向导数；它尚未证明完整网络每段的 \(A_k,B_{k,j}\) 及全部输入方向，更未评估状态遗漏和模型近似。若原网络非线性，(1) 只能界定局部线性模型的系数；候选实际端点还需要有效轨迹区域及非线性余项。仅有端点误差界通常也不够推出真实非线性目标的全局强凸性或全局最优参数误差。

此外，控制槽必须唯一归属并共同采用相同下游传播、成本、目标和参数坐标。式 (3)–(4) 可以按槽汇总误差，但它们不会解决不一致模型、网络通信成本或去中心化一致性。

## 9. 本轮可闭合的具体距离

在已知有限线性模型及有效局部算子界下，本文给出从逐段误差到整个 F、自由终端 b、soft 候选、实际参数终端及目标值的完整条件链。hard 满行秩间隙给稳定路径；两个显式反例精确指出哪些更弱条件不够。

本补充不把单个 prompt/output 变成已知完整参数动力学，也不把这些边界选择公式变成原 PFT backward utility 的参数反演公式。将局部精确算子接入真实训练模型、取得完整算子误差、验证有效域以及比较相同目标下的完整成本，仍须由后续系统实现和实验提供。
