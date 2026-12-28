# 正则化外积参数场的 sharp 全局界

日期：2026-12-14 UTC。本文是在 FIELD_REGULARITY.zh-CN.md 基础上的独立推导；不更改既有实验协议、候选或选择规则，也不主张文献上的首创性。以下均为精确实数命题，不是浮点区间证书。

## 1. 对象与结论

设 \(s:\mathbb R^d\to\mathbb R^m\) 满足 \(s(0)=0\)，并且在 Euclidean 范数下是 \(L\)-Lipschitz。对任意 \(\varepsilon>0\)，定义

\[
D_\varepsilon(h)=\frac{s(h)h^\top}{\|h\|^2+\varepsilon^2}.
\]

输入使用 Euclidean 范数；矩阵输出使用 Frobenius 范数。则

\[
\sup_h\|D_\varepsilon(h)\|_F\le L,\qquad
\sup_h\|D_\varepsilon(h)h-s(h)\|\le \frac{L\varepsilon}{2},
\]

且

\[
\boxed{\operatorname{Lip}(D_\varepsilon)
       \le \frac{L}{\sqrt2\,\varepsilon}.}
\]

当 \(d\ge2,m\ge2\) 时，最后的常数由一个线性 \(s\) 精确达到；当 \(d\ge2,m=1\) 时，它是可任意逼近的最优一致常数。标量输入 \(d=1\) 有更紧的 sharp 界：

\[
\boxed{\operatorname{Lip}(D_\varepsilon)
       \le \frac{3\sqrt3 L}{8\varepsilon}.}
\]

因此，旧文的 \(3L/(2\varepsilon)\) 上界仍正确，但不 sharp。输出维数不限；\(L\) 必须是整个向量映射的 Euclidean Lipschitz 常数。若只知道每个坐标或 \(\ell_\infty\) 输出的共同常数 \(L_\infty\)，一般应先使用 \(L\le\sqrt m L_\infty\)，不能直接遗漏维数因子。

## 2. 范数与边界残差

由 \(s(0)=0\) 得 \(\|s(h)\|\le Lr\)，其中 \(r=\|h\|\)。故

\[
\|D_\varepsilon(h)\|_F
=\frac{\|s(h)\|r}{r^2+\varepsilon^2}
\le \frac{Lr^2}{r^2+\varepsilon^2}\le L.
\]

另一方面，

\[
D_\varepsilon(h)h-s(h)
=-\frac{\varepsilon^2s(h)}{r^2+\varepsilon^2},
\]

所以

\[
\|D_\varepsilon(h)h-s(h)\|
\le L\frac{\varepsilon^2r}{r^2+\varepsilon^2}
\le \frac{L\varepsilon}{2}.
\]

最后一步是 \(r^2+\varepsilon^2\ge2\varepsilon r\)。选取任意单位向量 \(a\in\mathbb R^m,u\in\mathbb R^d\)，令 \(s(h)=L\langle u,h\rangle a\)，在 \(h=\varepsilon u\) 取到残差上界。因此残差常数对该函数类也是 sharp。

## 3. 不要求处处可微的全局 Lipschitz 证明

任取一个以弧长参数化的线段 \(h(t)=h_0+tv\)，其中 \(\|v\|=1\)。由于 \(s\) 是 Lipschitz，\(s\circ h\) 绝对连续且几乎处处可微。记

\[
a(t)=\frac{d}{dt}s(h(t)),\qquad \|a(t)\|\le L.
\]

分母严格为正，故 \(D_\varepsilon\circ h\) 也绝对连续。对几乎所有 \(r=\|h(t)\|>0\) 的时刻，设

\[
A=r^2+\varepsilon^2,\quad
u=h/r,\quad
c=\langle u,v\rangle,\quad
v_\perp=v-cu,\quad
q=\frac{\varepsilon^2-r^2}{A}.
\]

则 \(\|v_\perp\|^2=1-c^2\)，且

\[
\frac{d}{dt}\frac{h}{A}
=\frac{v_\perp+qcu}{A}.
\]

记 \(w=v_\perp+qcu\)。乘积法则给出

\[
D_\varepsilon'
=\frac{a h^\top+s(h)w^\top}{A}.
\]

利用 Frobenius 内积
\(\langle a h^\top,s w^\top\rangle_F
=\langle a,s\rangle\langle h,w\rangle\)，以及
\(\|a\|\le L,\|s\|\le Lr,\langle h,w\rangle=rqc\)，得到

\[
\begin{aligned}
\|D_\varepsilon'\|_F^2
&\le \frac{L^2r^2}{A^2}
 \left(1+\|w\|^2+2|qc|\right)\\
&=\frac{L^2r^2}{A^2}
 \left[2-(1-q^2)c^2+2|q||c|\right].
\end{aligned}
\]

又有 \(r^2/A^2=(1-q^2)/(4\varepsilon^2)\)。令
\(b=(1-q^2)|c|\)，则关键恒等式为

\[
(1-q^2)\left[2-(1-q^2)c^2+2|q||c|\right]
=2-q^2-(b-|q|)^2\le2.
\]

于是几乎处处

\[
\|D_\varepsilon'\|_F\le L/(\sqrt2\,\varepsilon).
\]

非退化线段至多在一个参数值通过 \(h=0\)，不影响几乎处处积分；退化线段结论显然。由绝对连续性沿任意线段积分，即得全空间 Lipschitz 界。此证明不依赖“处处可微”假设，也不需要把 Rademacher 的全空间零测集错误地限制到任意特定直线。

## 4. \(d\ge2\) 常数的 sharpness

### 4.1 \(m\ge2\)：精确达到

令 \(s(h)=L(h_1,h_2,0,\ldots)\)，它是 \(L\)-Lipschitz 且 \(s(0)=0\)。在
\(h=\varepsilon e_1\) 沿 \(v=e_2\) 的方向上，

\[
D_\varepsilon'
=\frac{L}{2\varepsilon}
 (e_2 e_1^\top+e_1 e_2^\top),
\]

其中左右空间的基向量分别属于输出与输入空间。两个外积在 Frobenius 内积下正交，故导数范数为
\(L/(\sqrt2\,\varepsilon)\)。结合上界，常数精确达到。

### 4.2 \(m=1\)：任意逼近

取 \(0<\eta<\varepsilon\)，定义标量函数

\[
s_\eta(h)
=L\max\{0,\min(\|h\|,\varepsilon-\eta+h_2)\}.
\]

Euclidean 范数函数与仿射函数 \(h\mapsto\varepsilon-\eta+h_2\) 都是 1-Lipschitz；标量 min/max 保留共同的 Lipschitz 上界。因此 \(s_\eta\) 是 \(L\)-Lipschitz，且 \(s_\eta(0)=0\)。

在 \(h=\varepsilon e_1\) 的邻域，内层 min 严格选择仿射分支、外层 max 严格选择正分支，故沿 \(e_2\) 有
\(s_\eta=L(\varepsilon-\eta)\)、\(s_\eta'=L\)。此时

\[
\|D_\varepsilon'\|_F
=\frac{L}{2\varepsilon^2}
  \sqrt{\varepsilon^2+(\varepsilon-\eta)^2}
\longrightarrow \frac{L}{\sqrt2\,\varepsilon}
\quad(\eta\downarrow0).
\]

所以对整个标量输出函数类，任何更小的一致常数均不成立。这里证明的是可逼近的 sharp 上确界，不声称上述固定 \(\eta>0\) 的例子精确达到它。

## 5. 标量输入 \(d=1\) 的改进

在 \(r>0\) 的一维线段上，\(|c|=1\)。令 \(z=|q|\in[0,1)\)，上一节导数平方界的无量纲因子变为

\[
(1-q^2)\left[2-(1-q^2)+2|q|\right]
=(1-z)(1+z)^3.
\]

其导数为 \(2(1+z)^2(1-2z)\)，最大值在 \(z=1/2\) 取得，等于 \(27/16\)。因此

\[
\|D_\varepsilon'\|_F^2
\le \frac{27L^2}{64\varepsilon^2}.
\]

选任意输出单位向量 \(a\)，令 \(s(h)=Lha\)。则

\[
D_\varepsilon(h)=L\frac{h^2}{h^2+\varepsilon^2}a,
\qquad
\|D_\varepsilon'(h)\|
=\frac{2L|h|\varepsilon^2}{(h^2+\varepsilon^2)^2}.
\]

在 \(|h|=\varepsilon/\sqrt3\) 达到 \(3\sqrt3 L/(8\varepsilon)\)，所以一维常数也 sharp。

## 6. 该构造族的稳定性与拟合折衷

对于 \(d\ge2\)，若希望用同一 \(\varepsilon\) 对所有满足假设的 \(s\) 同时保证

\[
\sup_h\|D_\varepsilon(h)h-s(h)\|\le\delta,\qquad
\operatorname{Lip}(D_\varepsilon)\le K,
\]

则此构造族的 sharp 一致界给出

\[
\frac{L}{\sqrt2 K}\le\varepsilon\le\frac{2\delta}{L},
\qquad
\boxed{\delta K\ge\frac{L^2}{2\sqrt2}}.
\]

这里假设 \(L,\delta,K>0\)；\(L=0\) 时映射恒为零。该条件是选择这一正则化外积族、并要求对整个 \(L\)-Lipschitz 函数类作统一最坏情形保证时的可行条件。两个 sharp 例子可以是不同的 \(s\)，因为保证必须对所有 \(s\) 成立。它不是任意权重编辑算法的下界，也不是每一个具体 \(s\) 的必要限制。某个具体 \(s\) 可能具有更好的常数甚至恒为零。

标量输入 \(d=1\) 时，相应一致条件改为
\(\delta K\ge3\sqrt3 L^2/16\)。

## 7. 对当前实验的实际含义

1. FIELD_REGULARITY.zh-CN.md 讨论的连续向量修正 \(s\)，在满足全局 Euclidean Lipschitz 与零点锚定时，可用上述上界选择正则化量。
2. 新定理没有追加任何测试集观察，也未调节已冻结候选。是否改善生成准确率仍需独立预声明实验。
3. R3 的 token-choice 硬门控在一般边界处并不连续。若在某个非零 \(h_0\) 上，门控两侧的 \(s\) 跳变为 \(s_0\ne0\)，则 \(D_\varepsilon\) 的跳变仍为
   \[
   s_0h_0^\top/(\|h_0\|^2+\varepsilon^2),
   \]
   因而只正则化分母不会使它变成 Lipschitz 映射。本文不能替硬门控补一个不存在的连续性假设。
4. 连续性、条件数和点态输出拟合并不证明端点观测唯一识别全层权重；也不保证校准通过、未知模板泛化、全成本速度优势或真正的多节点非线性训练收敛。
5. 所有范数恒等式和 sharpness 例子均在精确实数模型下成立。F32/F64 实现还要独立检查舍入、溢出、下溢和分支边界。

## 8. 审阅状态

独立解析审阅已通过：沿任意线段的绝对连续性、平方配方、两种输入维度的 sharp 常数及限定于本构造族的 uniform 条件均已核对。审阅文件 FIELD_REGULARITY_SHARP_REVIEW.zh-CN.md 绑定审阅前源 SHA256 f710eb3bd978850adedbd9d9dabd09a821e290dd8201d624f5bffd0f7a91fbc9；本次仅更新审阅状态，未改上述证明。审阅还给出了标量输出下单个非光滑函数达到全局 Lipschitz 半范数的增强构造。旧的正确但较松上界保留为历史文件，不覆盖原实验。

