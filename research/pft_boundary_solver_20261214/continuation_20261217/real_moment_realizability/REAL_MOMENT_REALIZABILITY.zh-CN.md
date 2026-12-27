# 带常数 bias 的 Gram / RHS 实数行可实现性

## 结论与适用范围

设样本数 \(n\ge1\)，增广维度 \(d\ge1\)，目标维度 \(q\ge0\)，常数 \(Q>0\)。给定实对称矩阵 \(G\in\mathbb R^{d\times d}\) 和 \(B\in\mathbb R^{q\times d}\)，最后一个坐标记为 \(b\)，并要求 \(G_{bb}=nQ^2\)。

存在 \(X\in\mathbb R^{n\times d}\)、\(Y\in\mathbb R^{n\times q}\)，同时满足
\[
X_{:b}=Q\mathbf1_n,\qquad X^\top X=G,\qquad Y^\top X=B
\]
的充要条件恰为
\[
\boxed{G\succeq0,\qquad \operatorname{rank}G\le n,\qquad
       \ker G\subseteq\ker B.}
\]

这里允许任意实数行，尚未要求整数 Q24 words、每行幅度界或真实来源。证明是标准有限维线性代数的应用；本文将其落实为本仓库数值边界的独立后继诊断，不主张一般线性代数定理的新颖性，也不修改已经冻结的 Rust PSD 入口。

## 一、必要性

由 \(G=X^\top X\) 得 \(G\succeq0\) 且 \(\operatorname{rank}G=\operatorname{rank}X\le n\)。对任意 \(v\)，
\[
v^\top Gv=\|Xv\|_2^2,
\]
故 \(\ker G=\ker X\)。若 \(v\in\ker G\)，则 \(Bv=Y^\top Xv=0\)。常数列同时给出 \(G_{bb}=\|Q\mathbf1_n\|_2^2=nQ^2\)。

仅检查 \(\operatorname{rank}B\le\operatorname{rank}G\) 不够；必须检查正确的零空间包含关系。

## 二、充分性：显式处理常数 bias

令 \(r=\operatorname{rank}G\le n\)。由谱分解可取 \(A\in\mathbb R^{r\times d}\) 使 \(A^\top A=G\)，再补零行得到 \(Z\in\mathbb R^{n\times d}\)。令 \(v=Z_{:b}\)、\(w=Q\mathbf1_n\)，则
\[
\|v\|_2^2=G_{bb}=nQ^2=\|w\|_2^2>0.
\]

若 \(v=w\)，取 \(O=I_n\)；否则取 Householder 正交矩阵
\[
O=I_n-2\frac{(v-w)(v-w)^\top}{\|v-w\|_2^2}.
\]
等范数给出 \(Ov=w\)。令 \(X=OZ\)，于是 \(X^\top X=G\)、\(X_{:b}=Q\mathbf1_n\)。

记 \(G^\dagger\) 为 Moore–Penrose 伪逆。零空间条件等价于 \(BG^\dagger G=B\)，因此
\[
Y_0=XG^\dagger B^\top
\quad\Longrightarrow\quad
Y_0^\top X=BG^\dagger G=B.
\]
至此，常数 bias、Gram 与 RHS 三项同时成立。

对固定的 \(X\)，全部解为
\[
Y=XG^\dagger B^\top+N,\qquad X^\top N=0.
\]
其中 \(Y_0\) 是 Frobenius 范数最小的解，
\[
\|Y_0\|_F^2=\operatorname{tr}(BG^\dagger B^\top).
\]
因此“存在某些行”既不确定真实行，也不恢复原始目标或模型权重。

## 三、等价的中心化构造

将 \(G\) 分成 feature 与 bias 块，令
\[
s=G_{fb}/Q,\qquad
S=G_{ff}-ss^\top/n.
\]
\(s\) 是各 feature 的行和。由于 \(G_{bb}=nQ^2>0\)，Schur 补给出
\[
G\succeq0\iff S\succeq0,\qquad
\operatorname{rank}G=1+\operatorname{rank}S.
\]
因此样本数条件等价于 \(\operatorname{rank}S\le n-1\)。

取 \(S=V^\top V\)，其中 \(V\) 有 \(r_c=\operatorname{rank}S\) 行；再取
\(U\in\mathbb R^{n\times r_c}\)，使 \(U^\top U=I\)、\(U^\top\mathbf1_n=0\)。
令
\[
F=\mathbf1_n s^\top/n+UV,\qquad X=[F,\ Q\mathbf1_n].
\]
直接相乘可得所需 \(G\)。当 \(n=1\) 时，正交补维数为零，因而 \(S\) 必须为零；这正是单行 Gram 只能秩一的要求。

## 四、复用现有精确 congruence 证明对象

已有 PSD 证明对象满足
\[
CGC^\top=D=\operatorname{diag}(D_1,\ldots,D_d),
\]
其中 \(C\) 可逆，\(D_i\ge0\)。这既适用于现有整数下三角证明对象，也适用于精确有理 LDL 基底。

由 \(G=C^{-1}DC^{-\top}\)，可立即读出
\[
\operatorname{rank}G=\#\{i:D_i>0\}.
\]
若 \(D_i=0\)，则
\[
G C_i^\top=C^{-1}De_i=0.
\]
这些 \(C_i^\top\) 线性独立，数量恰好等于零空间维数，故构成 \(\ker G\) 的一组基。因此第三项条件等价于有限个精确检查：
\[
\boxed{D_i=0\ \Longrightarrow\ B C_i^\top=0.}
\]

每一个失败的检查都会给出具体向量 \(v=C_i^\top\)，满足 \(Gv=0\) 但 \(Bv\ne0\)。这是可独立核验的不相容证据。只验 \(CGC^\top=D\) 不会自动验过 RHS；两者必须分开陈述。

本次附带的 Python 诊断只使用标准库整数与 Fraction。它可自行做精确消元，也可接收 \(C,D\)，先验证下三角可逆、非负对角和完整等式，再检查秩、bias、RHS。一个错误证明对象属于输入证明对象无效，不能直接据此判定原矩阵非 PSD。诊断返回“实数可实现”不代表有界整数可实现。

## 五、PSD 准入之后仍可不存在原始行

下列例子的其他元数据可按现有 profile 填写；矩阵量级、bias moment 和各项粗幅度界均可满足。它们说明 PSD 准入的数学范围，不把此前明确限定的 PSD 验证错误地描述为真实性证明。

### 例 1：样本数不足

取 \(n=1\)、
\[
G=\begin{pmatrix}Q^2&0\\0&Q^2\end{pmatrix},\qquad B=(0,0).
\]
\(C=I,D=G\) 是很小的合法 PSD 证明对象，且 \(G_{bb}=Q^2\)。但 \(\operatorname{rank}G=2>1\)，不可能由一行形成。更直接地说，feature 与常数 bias 的内积为零迫使唯一 feature 为零，无法同时使其平方为 \(Q^2\)。

### 例 2：RHS 不属于可达行空间

取 \(n=1\)、
\[
G=\begin{pmatrix}0&0\\0&Q^2\end{pmatrix},\qquad B=(1,0).
\]
PSD、秩和 bias 均满足，但 \(Ge_1=0\)、\(Be_1=1\)。feature 平方和为零迫使所有 feature 为零，故不论目标 \(Y\) 是何值，都不可能产生 RHS 第一项 1。

### 例 3：实数可实现，整数 feature 不可实现

取 \(n=2\)、
\[
G=\begin{pmatrix}1&0\\0&2Q^2\end{pmatrix},\qquad B=(0,0).
\]
三项充要条件全满足，实数 feature 可取 \(1/\sqrt2,-1/\sqrt2\)。若要求整数 feature words，则行和为零迫使两行是 \(a,-a\)，平方和为 \(2a^2\)，不可能等于 1。

一般整数 feature 的必要条件为
\[
G_{jb}/Q\in\mathbb Z,\qquad
G_{jj}\equiv G_{jb}/Q\pmod2,
\]
因为每个整数的平方与自身同奇偶。这些仍只是必要条件。

### 例 4：整数 feature 可以实现，但整数目标不可以

取 \(n=2\)、
\[
G=\begin{pmatrix}2&0\\0&2Q^2\end{pmatrix},\qquad B=(1,0).
\]
整数 feature 只能为 \(1,-1\) 或交换顺序。目标必须满足 \(y_1+y_2=0\)、\(y_1-y_2=1\)，故只能为 \(1/2,-1/2\)，不能是整数。该例连 feature 奇偶条件和 RHS bias 的 \(Q\) 整除条件也满足，说明联合格点约束更强。

若还要求每个目标 word 满足 \(|Y_{ia}|\le T\)，则对每个 action 必须有
\[
B_aG^\dagger B_a^\top\le nT^2.
\]
这来自最小范数解，不是充分的逐行幅度条件。整数格点、有界行、样本来源真实性各自仍有剩余义务。

## 六、交付状态与后继用途

本附录闭合的是“允许任意实数行时的完整代数判据”这一明确子问题，并给出与现有证明对象兼容的精确诊断。它不改变冻结 Rust，不能据此声称已部署行可实现性 gate、所有样本真实、隐私成立、LLM 效果提高或总训练成本降低。

真实归档激活本身已有显式 \(X,Y\)，其行可实现性可由原始数组重算验证；此诊断主要补充只提供矩的外部输入，区分 PSD、有限样本数、RHS 相容性三层义务。通过这些代数检查之后，数据来源仍需要独立验证。

执行环境恢复后，新增标准库 Python 诊断已实际运行 14/14 个 unittest，失败与错误均为零；其中枚举了 250 组有显式行来源的 Gram/RHS，并检查增广维度 65 的低秩可实现例与样本数不足反例。完整输出、实际 Python 版本、源码 SHA256 与 Git blob SHA1 固定在 PYTHON_TEST_RECEIPT.json。测试还核验了原空间负二次型见证、RHS 零空间反例、外部 congruence 等式和无效证明对象拒绝。这个执行回执只证明该诊断的这些测试通过，不扩展为整数格点完整性或新的原生端到端运行。
