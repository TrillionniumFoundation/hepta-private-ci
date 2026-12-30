# 共同迭代数的首次截断强化：独立纸面补充

绑定：作者最终稿 aa7acb2f35a74c48f6967e1b75e46d6db494c536。此补充不修改该稿，原弱界继续有效。只做纸面证明，未执行算法、矩阵或检查器。

## 结论

沿用原稿全部条件，所有非空层使用同一个整数 n≥1，反 fuel 逐层算法实际产生的残差满足
\[
\sum_k\|r_k\|_1\le\bar\kappa^n.
\]
于是
\[
\|\lambda-\widehat\lambda\|_1\le C_K\bar\kappa^n,\qquad
\|DJ-\widehat\lambda^\top b\|_*
\le B_bC_K\bar\kappa^n.
\]
这是精确非负算法的强化；浮点/近似 block action 仍须核真实残差。

## 1. 与算法完全一致的首次截断展开

从总质量1的非负初始分布 ν 出发，将矩阵 A 解释为带自然吸收的路径权重核。每次进入某个 fuel 层，将该层 Flow 转移计数设为0。

Flow 边按 A 的系数传播，且计数加1。到达第 n 次 Flow 转移的目标时，立即人工终止：目标节点尚未被计入访问，也不会继续执行其 Reset 或 Stop。把这笔终止质量记入该目标坐标的残差。Reset 只有一个单位边，严格下降 fuel，并将新层计数设为0。Stop 或行缺失质量自然终止。

层 k 内计数为0至 n−1的访问质量恰为
\[
u_k+B_ku_k+\cdots+B_k^{n-1}u_k=\widehat\lambda_k.
\]
仅这些未截断的 Reset 访问被散射到较低层，因此其注入质量恰为原算法的
\[
u_k=\nu_k+\sum_{\ell>k}A_{\ell k}^\top\widehat\lambda_\ell.
\]
第 n 条 Flow 边的人工终止质量恰为 \(B_k^nu_k=r_k\)。

所以各 r_k 对应同一次全局路径展开中的互斥“首次人工截断”前缀；不是把每层在未截断精确高层入流下的独立试验相加。一次截断前缀至少包含 n 条全局 Flow 转移，可能还包含更高层的 Flow 与 Reset。

## 2. 归一化 Flow 核的直接证明

先取 \(0<\bar\kappa<1\)。把每个 Flow 行全部边系数除以 \(\bar\kappa\)，Reset 的单位边和 Stop 的零行保持不变，得到核 \(\widetilde A\)。Flow 行和仍≤1，其余行也≤1，所以这是另一个 substochastic 核。

对同一个首次截断前缀 h，设其包含 m(h) 条 Flow 边，原核与新核的路径权重满足
\[
w_A(h)=\bar\kappa^{m(h)}w_{\widetilde A}(h).
\]
人工截断前缀有 \(m(h)\ge n\)，故
\[
w_A(h)\le\bar\kappa^n w_{\widetilde A}(h).
\]

这些前缀互斥且不会彼此延长；在新核下其总质量≤1。也可直接从有限截断树的质量不增加说明此点：Reset 至多 K 次，每个已进入层在第 n 条 Flow 边处截断，因而没有截断树中的无限路径。

逐前缀相加得到
\[
\sum_k\|r_k\|_1
=\sum_{h\ {\rm first\ cut}} w_A(h)
\le\bar\kappa^n
\sum_{h\ {\rm first\ cut}}w_{\widetilde A}(h)
\le\bar\kappa^n.
\]

当 \(\bar\kappa=0\)，所有 Flow 边为零，各对角块 B_k=0，残差为零，强化同样成立。全 Stop、纯 Reset 和空 Flow 都包含在此情形或直接零残差情形中。

## 3. 尾界、紧性与边界

将此残差界代入原稿已经证明的
\(\|\lambda-\widehat\lambda\|_1\le C_K\|r\|_1\)
及参数对偶范数界，即得结论。无额外模型或数值假设。

残差界在 K=0、一个系数为 \(\bar\kappa\) 的 Flow 自环、ν=1 时达到等号 \(r=\bar\kappa^n\)，因此不能对全体合格图统一把该因子改小。

关键条件是同一个 n、非负总质量1、同层 Flow、严格降 fuel 的单位 Reset，以及只传播未截断路径。带符号 ν、使用每层各自的精确高层入流、截断后继续传播、或浮点近似残差，都不能直接援用此证明。这里的路径核是矩阵权重的证明工具，不声称实施了真实物理采样或有任何新的运行数据。

结论：强化在声明域内成立，可作为独立推论；不追溯修改已绑定的 aa7ac 作者原件，也不改变其未执行状态。
