# 联合第一层与末行编辑的耦合预算上界

## 固定数学对象

固定实际提取的 encoder/LayerNorm 输入 $u_j$、第一层前四行预激活 $a_j$、完整 GELU 特征 $h_j$、父末行 $w$ 和父 logit $s_j$。研究以下**锚定实数后缀**：

$$
\Delta h_{j,S}=g(a_j+Eu_j)-g(a_j),\qquad
\Delta h_{j,S^c}=0,\qquad
s'_j=s_j+w_S^\top\Delta h_{j,S}+v^\top(h_j+\Delta h_j).
$$

这里 $S$ 为当前第一层可编辑的四行，$g(x)=x\Phi(x)$，$E$ 为有效第一层矩阵增量，$v$ 为末行增量。父输出在 $E=v=0$ 时严格保持。这是为实际储存特征建立的连续分析对象；原 Torch 程序的两次 LoRA linear、FP32 加法、GELU 实现和合并权重范数需要单独复核。

要求物理矩阵预算

$$\|E\|_F\le r_1,\quad\|v\|_2\le r_3,\quad
\|E\|_F^2+\|v\|_2^2\le R^2.$$

以下上界允许任意四行 $E$。固定 $B$、rank-two 因子布局或额外保护条件只会缩小可行集合，因此上界仍适用于这些受限编辑。没有把两个端口错误当成独立预算。

## 命题：两个选项之间的耦合上界

对正确选项 $y$ 和竞争选项 $k$，记 $\alpha=\|E\|_F$、$\beta=\|v\|_2$，以及

$$
s=\|u_y\|+\|u_k\|,\quad d=\|h_y-h_k\|,\quad
J=(w_S\odot g'(a_y))u_y^\top-(w_S\odot g'(a_k))u_k^\top.
$$

精确 GELU 满足 $\sup|g'|<1.13=:L$ 与 $\sup|g''|=\sqrt{2/\pi}<0.8=:M$。于是 margin 的改变量同时满足

$$
|\Delta(s_y-s_k)|\le L\|w_S\|s\alpha+d\beta+Ls\alpha\beta,
$$

以及更贴近父点的二阶界

$$
|\Delta(s_y-s_k)|\le
\|J\|_F\alpha+
\tfrac M2\|w_S\|_\infty(\|u_y\|^2+\|u_k\|^2)\alpha^2+
d\beta+Ls\alpha\beta.
$$

**证明。** 将 margin 差分拆为原末行对非线性特征变化的读出、末行增量对原特征差的读出、以及末行增量对非线性特征变化的交叉项。Lipschitz 性给出 $\|\Delta h_j\|\le L\alpha\|u_j\|$，Cauchy–Schwarz 随即得到第一式及交叉项上界。对每个 GELU 坐标以 $a_j$ 为中心作一次 Taylor 展开，其余项绝对值不超过 $M|(Eu_j)_i|^2/2$；乘以 $|w_i|$ 并求和，不超过 $M\|w_S\|_\infty\|Eu_j\|^2/2$。两个选项相减后的线性项是 $\langle E,J\rangle_F$。最后应用 $\|Eu_j\|\le\alpha\|u_j\|$，得到第二式。

该命题保留 $\alpha\beta$ 交叉项。例如标量情形 $a=h=w=0$、$u_y=1,u_k=0$，单独修改 $E$ 或 $v$ 都不改变输出；同时修改则产生 $v\,g(E)$。将两个神经元端口的单独效果相加，无法恢复这个联合效果。

## 联合预算的有限求值

对非负 $a,d$，线性部分的最大值

$$B(a,d)=\max_{0\le\alpha\le r_1,\;0\le\beta\le r_3,\;\alpha^2+\beta^2\le R^2}(a\alpha+d\beta)$$

可检查有限个候选：圆上的无约束支持点、两条上界边与圆/另一边的交点，以及两条坐标轴端点。线性目标沿每条可行直边单调；弧段内部驻点只有支持点，故该候选集合完备。

令 $\bar\alpha=\min(r_1,R)$、$\bar\beta=\min(r_3,R)$、$P=\min(\bar\alpha\bar\beta,R^2/2)$，则两个全预算上界为

$$U_L=B(L\|w_S\|s,d)+LsP,$$

$$U_T=B(\|J\|_F,d)+\tfrac M2\|w_S\|_\infty(\|u_y\|^2+\|u_k\|^2)\bar\alpha^2+LsP.$$

可以取 $U=\min(U_L,U_T)$。若目标 margin 需要增加超过 $U$，则上述实数端口在给定预算内无法达到该目标；这与候选优化器是否收敛无关。该条件未使用保护约束，因此不是充分可行性条件。

`joint_port_envelope.py` 用普通 F64 计算这些量，并记录预算分配候选与系数。当前没有实现向外舍入区间计算；数值比较不冒充机器验证的严格不等式。更不能由这个连续上界直接拒绝所有 FP32 程序：原 profile 约束的是实际合并 FP32 权重差，实际前向采用未合并的 LoRA 路径，两者尚需统一舍入分析。所有实际候选仍按原 profile 与完整 action 后缀复核。

## 对下一步研究的用途

该界区分三种来源：可直接改变末行的特征差 $d$、第一层在父点的真实敏感度 $J$、以及两个端口共同引入的交叉项。它可以在构造候选之前指出单一四行端口或给定预算为何缺乏足够作用量，也可以比较更大的、明确授权的编辑空间。它不支持仅凭 input/output 恢复整个未知参数场，也不将局部端口失败推广为整个模型无解。
