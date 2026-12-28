# 完整状态识别的有界误差与带噪实验条件

本节针对 `identify_dynamic.py` 的实际反演，不把无噪声恢复精度直接推广到噪声。以下界均是声明假设下的确定性界，不是实验置信区间。

## 状态误差如何放大

假设每个活动／队列概率分量的观测绝对误差不超过 \(\delta_x\)，边界误差不超过 \(\delta_b\)，外部输入和物理几何已知。每个真实活动质量 \(p_j\ge p_*>\delta_x\)，下行速率 \(d_j\le d_*\)，已知扩散上行速率为 \(\nu\)，节点数为 \(M\)。

尾部平衡重建的分子为

\[
N_j=\nu p_{j-1}\mathbf1_{j>0}
-\frac1{\Delta t}\sum_{k=j}^{M-1}(p'_k-p_k-r_kq_0),\qquad d_j=N_j/p_j.
\]

若 reset 权重非负且和为一，则每个分子满足

\[
|\widehat N_j-N_j|
\le\nu\delta_x+\frac{[2(M-j)+1]\delta_x}{\Delta t}.
\]

利用 \(\widehat p_j\ge p_*-\delta_x\) 与 \(N_j=d_jp_j\)，得到共同上界

\[
|\widehat d_j-d_j|
\le D_x:=\frac{[\nu+d_*+(2M+1)/\Delta t]\delta_x}{p_*-\delta_x}.
\]

这揭示了 \(1/\Delta t\) 和低占据质量的放大。时间网格更细并不会自动改善基于状态差分的反演。

令 \(w=v_{\max}-v_{\min}>0\)、\(\Delta_s=hD_x/w\)。若真实 sigmoid 值落在 \([s_*,1-s_*]\)，且 \(\Delta_s<s_*\)，则观测值仍在内部。令 \(\eta=s_*-\Delta_s\)，有

\[
|\operatorname{logit}\widehat s-\operatorname{logit}s|
\le \frac{\Delta_s}{\eta(1-\eta)}.
\]

若这个充分条件失败，就不能用该界支持 logit 反演；某次浮点估计恰好仍在区间内，并不能补上这一缺失。

## QVI 逆与回归设计误差

局部 QVI 满足 \(\epsilon_i\le B_i'\le1\)，因此

\[
|\mathcal C_i(\widehat b)-\mathcal C_i(b)|\le\delta_b/\epsilon_i.
\]

这里的观测误差界与具体浮点实现的额外计算误差是两项；实际程序若只提供 roundtrip 诊断，不能把它当作已证明的数值误差界。

局部 moment 的每一分量误差不超过 \(\|L_r\|_1\delta_x\)。对任一回归写

\[
y=A\theta,\quad\widehat A=A+E,\quad\widehat y=y+g.
\]

若 \(\widehat A\) 满列秩，精确最小二乘解满足

\[
\|\widehat\theta-\theta\|_2
\le\frac{\|g\|_2+\|E\|_2\|\theta\|_2}
{\sigma_{\min}(\widehat A)}.
\]

证明是 \(\widehat\theta-\theta=\widehat A^+(g-E\theta)\)。此式包含设计矩阵噪声，不能把带噪输入当成无噪声普通回归来宣称无偏或统计一致。

若共有 \(T\) 个时刻、单元有 \(k\) 个局部读出，则 boundary 回归可用

\[
\|g_B\|_2\le\sqrt T\,\delta_b/\epsilon_i,
\qquad
\|E_B\|_2\le\|E_B\|_F
\le\sqrt T\,\delta_x\sqrt{\sum_{r\in i}\|L_r\|_1^2}.
\]

rate 回归的行数是 \(TM\)，可用

\[
\|E_R\|_2\le\sqrt{TM}\sqrt{N\delta_b^2+
\delta_x^2\sum_{r\in i}\|L_r\|_1^2},
\quad
\|g_R\|_2\le\sqrt{TM}\frac{\Delta_s}{\eta(1-\eta)}.
\]

要把界变成可执行验收，还须规定参数范数先验、观测误差来源和可信上界，并控制 QVI 逆、logit、SVD 的计算误差。上述精确算术推导并未自动完成这些工程步骤。

## 下一阶段实验协议

1. 固定当前三单元模型、物理参数及训练／测试划分；与事件监督训练分开编号。
2. 对已保存的每个概率单纯形添加有界、零和扰动，保留正概率；对边界添加独立有界扰动，完整保存原始、带噪和差值数组。
3. 先用当前严格容差识别，记录拒绝比例和实际拒绝原因；不得将拒绝样本删除。
4. 若采用放宽残差的最小二乘或正则估计，作为新方法单独冻结协议；同时报告参数误差、独立 held-out 动态预测误差、设计条件数、保留约束、所有求解及验证成本。
5. 对数个噪声幅度报告上面的充分域条件是否成立；界不能支持的点明确保留为未覆盖，而不是把经验拟合成功改称理论保证。
6. 在形成带噪方法之前，本轮 30 参数无噪声恢复仅关闭完整状态、已知物理且可辨识的子问题。
