# 多 token 边界的保护子空间读出构造：可达性、最小范数与实际生成

日期：2026-12-22。本文是已有冻结表示／直接读出工作的具体化，不主张首次 SVD 头构造或新的通用优化定理。此前 [matched_readout_training/README_ZH.md](../../../continuation_20261220/matched_readout_training/README_ZH.md) 已登记 Alice 的 9、17、33 token case、保护子空间消元及 SVD／真实 L-BFGS 对照；所读取源为 commit b4289a7a16c664519d00f005fd2f8836020f1f94、blob dbc0c1263056fa7088f9faba6594fc77d0f53c96。本文接续 [ONE_PAIR_BC_IDENTIFIABILITY_ZH.md](ONE_PAIR_BC_IDENTIFIABILITY_ZH.md)，补齐完整词表 margin、已知多 token solution 的 greedy 归纳、秩不足可行性及实际 F32 写入的条件。未运行新模型、拟合、检查器或读取新测试数据。

## 1. 已知的到底是什么

固定因果 backbone、tokenizer、解码规则与父输出头 W₀∈R^{m×d}。给定 prompt 和希望生成的序列 y₁,…,y_s，用 prompt 加上正确前缀 y₁,…,y_{t−1} 作 teacher forcing，取得下一 token 的 hidden h_t。记

\[
H=[h_1,\ldots,h_s]\in\mathbb R^{d\times s}.
\]

另将预先固定的保护 hidden 组成 P∈R^{d×p}，定义正交投影

\[
\Pi=I-PP^+,\qquad U=\Pi H.
\tag{1}
\]

输出头必须与输入 embedding 解耦；只改输出头，才能在精确模型中保持这些 hidden。当前实验使用固定 backbone 和唯一 output head；若头与 embedding 绑定而未先合法解耦，下述不变 hidden 假设不成立。固定的 head bias 可以并入基准 logits；本文改动的是 W。

已知 prompt／desired text 本身不提供 H。获得 H 仍要有选定 backbone，并支付真实 teacher-forcing 推理成本。结果是围绕这个已知父模型构造一个满足所选边界的新头，不是仅由文本恢复原始模型的全部权重。

## 2. 单个时点：完整词表 margin 的最小 logit 扰动

给定基准 logits a∈R^m、目标词 y 与 κ>0，考虑

\[
\min_{\delta\in\mathbb R^m}\frac12\|\delta\|_2^2
\quad\text{s.t.}\quad
a_y+\delta_y\ge a_j+\delta_j+\kappa\quad(j\ne y).
\tag{2}
\]

令目标词最终 logit 为 t=a_y+δ_y。固定 t 时，其他各坐标的最小改动是
δ_j=−(a_j+κ−t)_+。因此 t 是严格递增连续方程的唯一根：

\[
t-a_y=\sum_{j\ne y}(a_j+\kappa-t)_+,\qquad
\delta_y=t-a_y.
\tag{3}
\]

根位于 [a_y,max{a_y,max_{j≠y}(a_j+κ)}]。把 a_j+κ 排序，固定活跃集合 J 时
t=(a_y+Σ_{j∈J}(a_j+κ))/(1+|J|)，再检查活跃集合条件，得到有限 water-filling 算法。若父模型已经有要求的 margin，t=a_y、δ=0。

严格凸性保证唯一解。也可直接核对 KKT：λ_j=(a_j+κ−t)_+≥0、δ_j=−λ_j、δ_y=Σ_jλ_j，各活跃约束取等号，其余 λ_j=0。算法涉及全部词表；不能只提升目标行而把其他 50303 个词当作已自动处理。

对每个时点用 a_t=W₀h_t（加上固定 bias）求解式(2)，将扰动组成
D=[δ₁,…,δ_s]∈R^{m×s}。此时 D 是一个明确选择的 logit 端点，并非唯一可用的端点。

## 3. 固定 D 的精确可达性与最小头范数

要求头增量 A 同时满足

\[
AH=D,\qquad AP=0.
\tag{4}
\]

AP=0 等价于 A=AΠ，因此式(4)等价于 AU=D、A=AΠ。它有解当且仅当

\[
D=DU^+U
\quad\Longleftrightarrow\quad
\ker U\subseteq\ker D.
\tag{5}
\]

必要性来自 Uv=0⇒Dv=AUv=0。充分性由 A₀=DU⁺ 直接验证；U⁺Π=U⁺，故 A₀P=0。

若式(5)成立，全部解可写成

\[
A=DU^+ + K(\Pi-UU^+),\qquad K\in\mathbb R^{m\times d}.
\tag{6}
\]

因为 range(U)⊆range(Π)，Π−UU⁺ 是一个正交投影。式(6)两项在 Frobenius 内积下正交；由此得到唯一的最小范数解

\[
A_* =DU^+,\qquad
\|A_*\|_F^2=\operatorname{tr}\!\left[D(U^\top U)^+D^\top\right].
\tag{7}
\]

当 U 满列秩时，任意 D 都可达，且

\[
A_*=D(U^\top U)^{-1}U^\top.
\tag{8}
\]

数值实现宜直接使用 SVD 伪逆，避免显式形成并求逆 UᵀU 后把条件数平方。这里“最小”严格限定为满足已选 D 和保护等式的头增量范数。

## 4. 序列长度、秩不足和病态性

任意 D 均可达需要 rank(U)=s，所以必要的维数条件是
s≤d−rank(P)。这个维数不等式本身不保证 U 满列秩；还须检查投影后的各目标 hidden。

若 s>rank(U)，并不能直接判定整个 margin 任务不可行，只是任意 D 不再可达。例如：

- U 的两列相同，则必须 D 的两列也相同；同一个目标词、相容的边界仍可能实现。
- 若 U₃=U₁+U₂，则必须 D₃=D₁+D₂。分别进行 water filling 不保证这个关系。
- 如果两个完整 hidden 本来相同，父基准 logits 也相同，两个时点却要求不同目标词同时具有正 margin，则不论选择怎样的头都不可能满足这两个要求。

一般 rank-deficient 的 margin 可行性应检查“存在 D 满足全部 margin 不等式和式(5)”。拒绝 rank-deficient 的样本，是当前直接算法的充分条件入场规则，不是普遍不可解定理。

对非零 U 和可达 D，

\[
\frac{\|D\|_F}{\sigma_{\max}(U)}
\le \|A_*\|_F
\le\frac{\|D\|_F}{\sigma_{\min}^{+}(U)}.
\tag{9}
\]

σmin⁺ 表示最小非零奇异值；U=0 时仅 D=0 可达。小奇异值会放大头变化和误差。只有条件数还不够：U 的全部奇异值同时很小也会需要很大的 A。因此数值 rank 阈值应相对于原 H 的尺度和 U 的尺度共同设置，而不能仅相对于极小 U 自己的最大奇异值。

当前冻结实现用 max(‖H‖₂,‖U‖₂) 作参考，relative SVD threshold 为 1e−10，另要求 cond(U)≤1e8，并检查 F64 目标／保护最大绝对残差≤1e−8。这些是预登记的数值验收条件，不是对真实数值秩或向外舍入误差的形式证明。应保存原始 hidden、奇异值、尺度、秩判定、A、D 和实际残差；不能在失败后重选容易样本。

## 5. 为什么逐列 water filling 不是联合最优头解

式(2)分别最小化各列 ‖δ_t‖²；式(7)中的真正头能量却由 (UᵀU)⁺ 耦合各时点。除非有额外的特殊几何关系，两种度量不同。

在完整 margin 可行集上求全局最小头变化，应解

\[
\min_{A:\ AP=0}\frac12\|A\|_F^2
\quad\text{s.t.}\quad
(e_{y_t}-e_j)^\top(W_0H+AH)_{:t}\ge\kappa,
\quad \forall t,\ j\ne y_t.
\tag{10}
\]

这是一个凸二次规划，非空时有唯一最小 A。等价地可以对满足式(5)的 D 优化式(7)的能量，并施加 margin 约束。逐列 water filling 加伪逆给出的是一条可复现的可行构造；它解决所选端点 D 的最小范数等式问题，不自动求解式(10)。

## 6. Teacher forcing 如何保证实际 greedy 序列

先在精确、确定的因果模型中讨论。假设对每一个正确前缀，修改后的目标 logit 严格高于所有其他词，margin 至少 κ>0。

第一步使用给定 prompt，argmax 必然为 y₁。若此前 t−1 个生成词已经是正确的 y₁,…,y_{t−1}，则当前前缀与 teacher forcing 完全相同；因果 backbone 给出同一个 h_t，严格 margin 保证下一词为 y_t。归纳得到完整的 s token greedy solution。

条件包含固定 tokenizer、prompt、backbone、确定性推理、同样的 positional／attention 语义与解码规则。若系统遇到 EOS 会提前终止，协议必须明确该停止行为；当前固定 8 步、无 early-EOS 停止。该结论只针对确定 greedy，不表示随机采样以概率 1 生成目标文本。目标序列的条件对数概率仍应另报 Σ_t log p(y_t|正确前缀)。

## 7. F32 写入和短前缀重新推理的误差条件

数学可达性与实际浮点推理分开验收。令构造所用基准列为 a_used，计算得到的增量为 A，存入模型的头为
W32=W₀+A+E。令实际短前缀 hidden 为 h+δh，head 计算剩余误差为
e_fp=z_actual−W32(h+δh)，固定 bias 可在两侧一起加入。则恒等式是

\[
z_{\rm actual}-(a_{\rm used}+D_{:t})
=(W_0h-a_{\rm used})+(Ah-D_{:t})
+Eh+W_{32}\delta h+e_{\rm fp}.
\tag{11}
\]

这里四类偏差都不能省掉：基准 logits 与 F64 W₀h 的差、构造等式残差、实际写入舍入，以及完整 teacher-forcing 序列与较短前缀计算的 hidden／运算误差。

可用以下充分上界：

\[
\varepsilon_t =
\|W_0h-a_{\rm used}\|_\infty+\|Ah-D_{:t}\|_\infty
+\|E\|_{\max}\|h\|_1
+\max_v\|(W_{32})_{v:}\|_2\,\|\delta h\|_2
+\|e_{\rm fp}\|_\infty.
\tag{12}
\]

若所选 logit 端点的实际 margin 为 m_t，部署后的 margin 至少 m_t−2ε_t；因此 m_t>2ε_t 是保留唯一 argmax 的充分条件。精确构造中 m_t≥κ，可用 2ε_t<κ。若 water-filling 本身只有有限精度，应直接使用所测 m_t 或显式扣除它的 margin 残差。

F64 计算这些项并不自动构成严格的 interval bound，Torch 具体内核也不能无条件套用某个理想串行 dot-product 舍入定理。因果模型在实数中不受后续 token 影响，不代表不同输入长度的 F32 kernel 必须逐 bit 产生相同 hidden。当前实际 8 步 greedy rollout 是对这一有限案例的直接观测，不能用 teacher-forcing 的 F64 方程代替它。

## 8. 保护集合与未见任务的区别

在精确模型中 A_*P=0 保留这 p 个 hidden 的所有词表 logits。实际部署中，对保护列 p，头变化包含 AP 的残差、Ep、hidden 重算差和两次 head 运算差。只有当原 argmax 的 margin 大于两倍总 logit 误差时，才可从误差上界推出 argmax 不变；否则应直接检查实际结果。

保护 32 个预定 hidden 不是保护全部前缀、整篇文章或所有未来任务。对一般未见 h，

\[
\|A_*h\|_2
=\|DU^+\Pi h\|_2
\le \|D\|_2\,\|\Pi h\|_2/\sigma_{\min}^{+}(U).
\tag{13}
\]

这只给变化幅度，没有质量改善的符号保证；小奇异值反而提示放大风险。模型全部非 head 持久张量的身份不变是实现完整性证据，也不能替代新任务的 NLL、KL、argmax 或尾部风险观测。

当前冻结实验预定保护 16 篇文章的两个位置（共 32 hidden），使用一个新的训练文章构造 8 token 边界，另有 16 篇固定新测试文章。所有选择、旧文章排除、SHA 与 64-token 前缀排重先冻结；PATCH_COMMIT 保存头增量及身份后才读取新测试。任一 rank、保护、greedy 或测试门失败，都保存原失败，不自动重抽或修改 κ。

## 9. 最小能量场的存在不识别历史权重

若选择人工控制系统 dW/dt=u、已知 W(0)=W₀、时域 τ>0，则到给定终点 W₀+A 的最小动能为

\[
\inf\frac12\int_0^\tau\|u(t)\|_F^2\,dt
=\frac{\|A\|_F^2}{2\tau},
\]

由 Cauchy–Schwarz 取等，当且仅当 u(t)=A/τ 几乎处处。结合式(7)就得到满足所选 D／保护等式的最小能量直线路径。它是明确选择的参数积分器；没有识别真实 SGD／Adam 的状态、噪声协方差或历史轨迹。

即使这个选定的最小范数解唯一，也不是未知原模型由一对 prompt／solution 唯一确定。唯一性来自固定 backbone、可改参数子空间、父模型、保护集、margin 端点和范数规则。离开这些选择，文本只给输出行为约束，会有大量不同权重或不同表示实现它；一般的不可辨识性和已知起点的条件解必须分别陈述。

## 10. 本轮证据边界

本文为代数推导与实现条件说明。直接边界代码已冻结于 commit 32877576a8668ae05707b631dd6c2804777cfb28；这里只审阅 source，不预报实验成功。与早期 Alice／SVD 工作相比，本轮计划新增的证据是：新的 WikiText 文章、完整词表 margin 端点、原生 F32 head 实际写入、完整 8-step greedy、固定保护以及新文章的平均／尾部检查。只有真实保存的结果才能说明这些门是否达到，不能把可达性证明写成泛化或计算效率已经闭合。
