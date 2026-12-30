# 概率读出的误差传递与编辑稳定性

以下推导补充冻结协议的解释，不改变实验参数、选模规则或门限。它们在精确实数运算下成立，不能替代浮点资格检查和留出评估。

## Brier 的 proper 性与 NLL 的关系

设给定隐藏状态的真实条件概率为 \(\pi\)，预测为严格正概率 \(p\)。条件 Brier 超额风险是

\[
\Delta_B=\|p-\pi\|_2^2,
\]

条件 NLL 超额风险是 \(\Delta_N=D_{\rm KL}(\pi\|p)\)。利用 \(\log t\le t-1\)，有

\[
D_{\rm KL}(\pi\|p)
\le\sum_k\pi_k\left(\frac{\pi_k}{p_k}-1\right)
=\sum_k\frac{(\pi_k-p_k)^2}{p_k}.
\]

本阶段 \(p_k\ge\alpha/K\)，因此

\[
0\le\Delta_N\le\frac K\alpha\Delta_B.
\]

对隐藏状态再取期望，得到同样的总体风险不等式。该结果连接两个指标，但常数可能很大：本阶段 \(K=256\)，\(\alpha=10^{-3}\) 时系数为 256,000。小幅 Brier 改善不能据此推断可用的 NLL 优势，更不能把经验训练误差直接当作真实条件概率误差。

若未平滑的预测恰好等于真实概率，即 \(q=\pi\)，则 \(p_\alpha=(1-\alpha)\pi+\alpha u\ge(1-\alpha)\pi\) 逐分量成立，由此得到更强的特例：

\[
D_{\rm KL}(\pi\|p_\alpha)\le-\log(1-\alpha).
\]

所以严格正平滑在 oracle 情况下的 NLL 代价有直接控制。真实有限特征回归还包含表示误差、估计误差和正则化偏差，不能套用这个特例宣称完成了条件概率学习。

## 解析幅度编辑的全局扰动界

令 \(P=I-\mathbf1\mathbf1^T/K\) 为输出类别方向的中心化投影，\(d=\log2305\)。本阶段编辑为

\[
T(W)=PW/d+u e_D^T.
\]

因为 \(P\) 是正交投影，对任意 \(\Delta W\) 有

\[
\|T(W+\Delta W)-T(W)\|_F
\le\|\Delta W\|_F/d.
\]

在相同隐藏坐标 \(h\) 上，欧氏 simplex 投影的非扩张性进一步给出

\[
\|p_\alpha(W+\Delta W;h)-p_\alpha(W;h)\|_2
\le\frac{1-\alpha}{d}\|h\|_2\|\Delta W\|_F.
\]

虽然支持集变化处通常不可微，这个 Lipschitz 界是全局的。再由 \(-\log p_y\) 在 \([\alpha/K,1]\) 上的导数绝对值至多 \(K/\alpha\)，得

\[
|\ell_y(W+\Delta W;h)-\ell_y(W;h)|
\le\frac{K(1-\alpha)}{\alpha d}\|h\|_2\|\Delta W\|_F.
\]

这说明编辑有明确的幅度稳定性，同时说明很小的平滑下 NLL 仍可能对低概率类别敏感。稳定性不等于语义正确性；这里的目标结构是已知的监督编码，证明没有从助手内部权重中提取知识。

## 正则化直接解的标签扰动界

固定特征矩阵 \(X\)，令 \(X_c=U\Sigma V^T\)。正则化非截距系数对标签矩阵的变化满足

\[
\Delta B_\lambda
=V\operatorname{diag}\!\left(\frac{s_j}{s_j^2+n\lambda}\right)U^T\Delta Y_c.
\]

当 \(\lambda>0\) 时，函数 \(s/(s^2+n\lambda)\) 在 \(s=\sqrt{n\lambda}\) 取得最大值 \(1/(2\sqrt{n\lambda})\)。中心化又是非扩张映射，因此

\[
\|\Delta B_\lambda\|_F\le\frac{\|\Delta Y\|_F}{2\sqrt{n\lambda}}.
\]

新输入 \(x\) 的截距也随标签均值变化，故完整原始分数的扰动满足

\[
\|\Delta f(x)\|_2
\le\left(\frac{\|x-\bar X\|_2}{2\sqrt{n\lambda}}
+\frac1{\sqrt n}\right)\|\Delta Y\|_F.
\]

无正则但固定保留秩时，可以用最小保留奇异值的倒数替代第一项中的正则化上界；跨越截断阈值改变保留秩不在该固定秩论断之内。这些界说明为什么需要报告奇异值、正则化和输入坐标，而不能把一次最小二乘求解称为所有神经参数的可辨识恢复。它们也只描述固定骨干下标签噪声如何传播，不保证未知分布上的模型质量。
