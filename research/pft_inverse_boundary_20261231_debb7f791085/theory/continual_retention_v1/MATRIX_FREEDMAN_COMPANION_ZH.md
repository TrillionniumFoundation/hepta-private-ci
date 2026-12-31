# 矩阵 Freedman 的非 IID 任意停止校准伴随推导

## 结论、来源与范围

固定特征 \(h_i\)、可预测权重 \(a_i\) 和支持界后，可直接对矩阵鞅使用 Freedman 定理，再对其方差尺度作预声明分桶。得到的单侧 PSD 上包络不经过球面覆盖，因而没有 \(d\log9\) 和算子转换因子 2。它控制的仍是历史条件分布的加权平均，不是未经约束的未来分布。

所用外部结果为 Joel A. Tropp，*Freedman's inequality for matrix martingales*，作者 [arXiv:1101.3039v1](https://arxiv.org/abs/1101.3039v1)，Theorem 1.2。实际读取了[作者 PDF](https://arxiv.org/pdf/1101.3039) 的 8 页全文及该定理所在页图像；工具提取的全文为 439 行。arXiv 记录给出的期刊信息为 *Electronic Communications in Probability* 16, 262–270 (2011)。本轮未能读取期刊 PDF，不声称逐页核过刊版；也未取得 PDF 原始字节，故不编造其 SHA。本文只引用该矩阵鞅定理，其余是针对本任务的适用条件、方差代理和分桶推导，不声明新颖性。

下面明确把矩阵 Freedman 作为已读的外部定理使用，不声称本文重新证明了其所依赖的 Lieb 迹指数定理。既有高斯混合稿的自含证明继续保留。本稿没有模型、数组解码、数值模拟、Gram 或新的科学执行。

## 1. 与历史条件矩阵完全相同的对象

令 \((\mathcal F_i)\) 为滤过，\(d\ge1\)，
\(h_i\in\mathbb R^d\) 为 \(\mathcal F_i\)-可测，且
\(\|h_i\|\le B\) 几乎处处。\(B\) 是在本阶段之前有效的支持上界，不能用样本最大值替代。先取 \(B>0\)，记 \(R=B^2\)。每个 \(a_i\in[0,1]\) 为 \(\mathcal F_{i-1}\)-可测。

定义
\[
Z_i=h_ih_i^\top,\qquad
\Sigma_i=\mathbb E[Z_i\mid\mathcal F_{i-1}],\qquad
D_i=a_i(\Sigma_i-Z_i),\qquad
M_n=\sum_{i\le n}D_i,
\tag{1}
\]
\[
A_n=\sum_{i\le n}a_i,\qquad
v_n=\frac{R^2}{4}\sum_{i\le n}a_i^2.
\tag{2}
\]
当 \(A_n>0\)，使用原稿同一组
\[
\widehat\Sigma_n=A_n^{-1}\sum_i a_iZ_i,\qquad
\overline\Sigma_n=A_n^{-1}\sum_i a_i\Sigma_i,\qquad
M_n=A_n(\overline\Sigma_n-\widehat\Sigma_n).
\tag{3}
\]

\(M_n\) 是初值零的自伴矩阵鞅。每个有限时刻可积，且
\[
-RI\preceq D_i\preceq RI,\qquad
\lambda_{\max}(D_i)\le R.
\tag{4}
\]
这来自 \(0\preceq Z_i,\Sigma_i\preceq RI\) 及 \(0\le a_i\le1\)，没有 IID、条件矩阵交换性或 owner 独立假设。

## 2. 随机、非交换条件矩阵的方差核对

定义真正的可预测二次变差矩阵
\[
\mathcal V_n=\sum_{i\le n}\mathbb E[D_i^2\mid\mathcal F_{i-1}].
\]
条件于过去，\(\Sigma_i\) 与 \(a_i\) 已知，展开平方并分别取条件期望：
\[
\mathbb E_{i-1}[D_i^2]
=a_i^2\{\mathbb E_{i-1}[Z_i^2]-\Sigma_i^2\}.
\tag{5}
\]
这一步不要求单个 \(Z_i\) 与 \(\Sigma_i\) 交换。两项交叉乘积的条件期望分别都是 \(\Sigma_i^2\)。

由于 \(Z_i^2=\|h_i\|^2Z_i\preceq RZ_i\)，
\[
0\preceq\mathbb E_{i-1}[D_i^2]
\preceq a_i^2(R\Sigma_i-\Sigma_i^2)
\preceq a_i^2\frac{R^2}{4}I.
\tag{6}
\]
最后一步只对同一个自伴矩阵 \(\Sigma_i\) 作谱函数演算：
其特征值 \(s\in[0,R]\) 满足 \(Rs-s^2\le R^2/4\)。
因而
\[
0\preceq\mathcal V_n\preceq v_n I,\qquad
\|\mathcal V_n\|_{\rm op}\le v_n.
\tag{7}
\]
这里的 \(v_n\) 可以随机，恰与高斯混合路线的代理相同。并未把固定-N IID 定理替换几个符号后用于随机 \(\Sigma_i\)。

## 3. 使用的外部尾界及正确阈值

上述作者版本 Theorem 1.2 对满足式 (4) 的矩阵鞅给出：对固定确定的 \(t\ge0,s>0\)，
\[
\Pr\{\exists n\ge0:
\lambda_{\max}(M_n)\ge t,\
\|\mathcal V_n\|_{\rm op}\le s\}
\le
d\exp\!\left\{-\frac{t^2}{2(s+Rt/3)}\right\}.
\tag{8}
\]
该式本身已经覆盖全部时刻，但 \(t,s\) 是预先给定的阈值，不能在观测后免费把 \(s\) 换成随机 \(v_n\)。

给定失败预算 \(\alpha_j\)，设 \(\ell_j=\log(d/\alpha_j)>0\)。
满足式 (8) 右端不超过 \(\alpha_j\) 的精确二次方程正根为
\[
t(s,\ell_j)=\frac{R\ell_j}{3}
+\sqrt{2s\ell_j+\left(\frac{R\ell_j}{3}\right)^2}.
\tag{9}
\]
它满足 \(t^2=2\ell_j(s+Rt/3)\)。较松但合法的表达是
\(\sqrt{2s\ell_j}+2R\ell_j/3\)。
只写 \(\sqrt{2s\ell_j}+R\ell_j/3\) 一般不足以反解这里的尾界。

## 4. 预声明方差分桶与统一 PSD 结论

本阶段观察之前固定
\[
\alpha_F\in(0,1),\qquad \rho_F>0,\qquad \eta>1.
\]
\(\rho_F\) 与 \(v_n\) 同量纲；它是分桶尺度，不是一个观测后可任调的参数。定义
\[
s_j=\rho_F\eta^j,\qquad
\alpha_j=\frac{\alpha_F}{(j+1)(j+2)},\qquad
\ell_j=\log\frac{d(j+1)(j+2)}{\alpha_F},\qquad j=0,1,\ldots .
\tag{10}
\]
失败预算可望远镜求和：
\(\sum_{j\ge0}\alpha_j=\alpha_F\)。

精确定义桶索引：
\(j(v)=0\) 当 \(0\le v\le\rho_F\)；
对 \(j\ge1\)，若
\(\rho_F\eta^{j-1}<v\le\rho_F\eta^j\)，则 \(j(v)=j\)。
在边界相等处归入较小的那个闭右端桶，不需要任何浮点 log 来定义该数学对象。

令
\[
t_j=\frac{R\ell_j}{3}
+\sqrt{2s_j\ell_j+(R\ell_j/3)^2},
\]
\[
\boxed{\quad
\varepsilon_n^F=
\min\left\{R,\frac{t_{j(v_n)}}{A_n}\right\},
\qquad
C_n^F=\widehat\Sigma_n+\varepsilon_n^F I ,
\quad A_n>0.
\quad}
\tag{11}
\]

**定理。** 在式 (1)–(7) 的前提下，以至少 \(1-\alpha_F\) 的概率，对所有有限 \(n\) 且 \(A_n>0\)，同时有
\[
\overline\Sigma_n\preceq C_n^F.
\tag{12}
\]

**证明。** 对每个固定 \(j\)，将确定的 \(s_j,t_j\) 代入式 (8)，得到
\[
\Pr\{\exists n:
\lambda_{\max}(M_n)\ge t_j,\
\|\mathcal V_n\|_{\rm op}\le s_j\}\le\alpha_j.
\]
对全部非负整数 \(j\) 作可数并集，失败概率至多 \(\alpha_F\)。
在其补事件内，任取有限 \(n\)。令 \(j=j(v_n)\)，则
\(\|\mathcal V_n\|_{\rm op}\le v_n\le s_j\)，所以
\(\lambda_{\max}(M_n)<t_j\)。归一化后给出 \(t_j/A_n\) 的单侧 PSD 上界；另有确定性
\(\overline\Sigma_n-\widehat\Sigma_n\preceq RI\)，故 cap 成立。证毕。

选择桶是预先定义边界函数的一部分，不是根据当前结果重新优化固定-\(s\) 尾界。\(v_n\) 随历史变化没有问题。矩阵不交换也没有问题，因为原定理已是矩阵鞅定理。

式 (12) 是单侧结论，足够风险上包络。它不声称
\(\|\overline\Sigma_n-\widehat\Sigma_n\|_{\rm op}\le\varepsilon_n^F\)。
若另需双侧，可对 \(M_n\) 和 \(-M_n\) 分配两份失败预算；本问题也满足负侧增量界。不能把单侧 \(d\) 系数无代价写成双侧算子范数结论。

若 \(B=0\)，二阶矩为零，直接给零界。若 \(A_n=0\)，保留未归一化结论，不计算式 (11)。全时刻事件适用于任意几乎处处有限、且 \(A_\tau>0\) 的停止时刻；没有自动授予无限停止时刻的极限结论。

## 5. 自适应编辑、风险传递与两路线合用

在式 (12) 的同一事件内，对任意矩阵 \(W\) 同时有
\[
\operatorname{tr}(W\overline\Sigma_nW^\top)
\le\operatorname{tr}(WC_n^FW^\top).
\tag{13}
\]
因此可代入已观测后选出的 \(W_n\)。如使用 outside 行度量
\(Q_k=I-\mathbf1\mathbf1^\top/(k+1)\)，则对固定温度及原稿的 untied head 条件，
\[
\overline{\mathcal R}_n(W_n)
\le
\frac{\operatorname{tr}(Q_kW_nC_n^FW_n^\top)}{4\tau^2}.
\tag{14}
\]
这里仍采用原稿“固定最终矩阵，再对历史条件核积分”的语义。它不是包含尚未确定随机 \(W_n\) 的逐步条件期望。

如同时保留高斯混合的上包络，必须先固定
\(\alpha_G>0,\alpha_F>0,\alpha_G+\alpha_F\le\alpha\)。
分别用这些预算构造 \(\varepsilon_n^G,\varepsilon_n^F\)，联合事件上可用
\[
\overline\Sigma_n\preceq
\widehat\Sigma_n+
\min\{\varepsilon_n^G,\varepsilon_n^F\}I
\quad\text{对全部 }n,
\tag{15}
\]
总失败概率至多 \(\alpha\)。不能两条路线各使用完整 \(\alpha\)，再将它们的最小值声称仍有 \(1-\alpha\) 保证。式 (15) 仍只合并单侧上包络。

\(\rho_F,\eta\) 若也要按数据选择，需预声明可数候选及相应预算，或另证明同时有效的参数混合；不是免费调参。阶段更换 body/basis 或支持条件时，同样需要条件于新阶段起点的证明及阶段预算。固定主体下只改变累计头编辑，则原统一事件已覆盖所有 \(W_n\)，不因每次查看或改头重新收费。

下一轮真实风险仍需独立保证
\(\Sigma_n^+\preceq\overline\Sigma_n+D_n\)
或其他有效分布桥接，再把 \(C_n^F+D_n\) 用作上包络；该漂移保证若有失败概率，需另行相加。更多历史、任意停止或更好的维数因子都不能自动观察到过去未覆盖的未来方向。

## 6. 维数、时间代价与实际实现边界

若 \(a_i=1\)，取预声明 \(\rho_F=R^2/4\)，则
\(v_n=R^2n/4\)。
对 \(n\ge1\)，其桶上端满足 \(s_{j(v_n)}\le\eta v_n\)，且
\[
\ell_{j(v_n)}
=\log(d/\alpha_F)+
\log\{(j(v_n)+1)(j(v_n)+2)\}.
\]
由式 (9) 的合法较松上界可得
\[
\frac{\varepsilon_n^F}{R}
\le
\min\left\{1,\
\sqrt{\frac{\eta\ell_{j(v_n)}}{2n}}
+\frac{2\ell_{j(v_n)}}{3n}
\right\}.
\tag{16}
\]
固定 \(\eta>1\) 时，\(j(v_n)\) 按 \(\log n\) 增长。因此这里的复杂度项为
\(\log(d/\alpha_F)+O_\eta(1+\log\log(n+e))\)，
而不是球面覆盖的 \(d\log9\)。这是一条所给充分界的阶说明，不是最优样本复杂度或必要下界。

该式含线性 \(\ell/n\) 项、分桶松弛与分桶预算；不能声称任意参数、任意样本数都逐点优于 Gaussian 公式。小样本时仍可能只达到确定性 cap \(R\)。未经实际校准采样合同，不把这个推导转换成现有比较集的总体保证。

边界只需维护 \(A_n\) 和 \(\sum_i a_i^2\)，不需要知道不可观测的 \(\Sigma_i\) 或构造球面 net。若真正显式维护完整 \(\widehat\Sigma_n\)，每条样本仍需更新 \(d(d+1)/2\) 个对称上三角位置并保存 \(O(d^2)\) 状态；具体乘加、传输和解码成本依实现而定。低秩或算子表示可另设计，但不能删除跨参数块交叉项或把近似几何说成精确物理正交。

数值实现必须向外包围式 (9)–(11) 的 log、开方、加法与除法，并确定所选桶上端确实不小于真实 \(v_n\)。直接对浮点 log 取 ceil，未经边界误差控制，不等于已经实现了本文的精确分桶。统计量若另有算子误差上界 \(\zeta_n\)，应使用
\[
\widetilde\Sigma_n+(\varepsilon_n^F+\zeta_n)I.
\]
支持界 \(R\) 及计算 cap 也必须有效。本文没有提供或运行有向浮点内核，不能登记为已通过原生数值资格。

## 7. 交付状态

- 已完成：原非 IID 合同上的矩阵鞅匹配、非交换方差推导、预声明分桶、单侧 PSD 上界、自适应矩阵语义和联合预算规则。
- 已实际阅读：作者 arXiv v1 全文及 Theorem 1.2 页面；未读刊版 PDF，未逐页复核其余引用文献。
- 未执行：模型、前向、训练、Gram、模拟、数值资格或新云任务，全部为零。
- 尚需独立工作：真实可预测校准流与支持来源、未来分布桥接、有向数值实现和成本资格。原 fixed-N IID、原质量门、旧实验来源和 UNKNOWN 请求均未变更。

因此这关闭的是“随机条件矩阵下可用的一条标准矩阵鞅推导”缺口。它不关闭全参数逆问题的可识别性、未见任务的实测保持、跨 owner 成本或 HIA 全路径效率。
