# 固定三层 log 通道网络的有限编辑

## 本包回答的问题

本包把已冻结的 QVI log 通道算子接成三层真实前向网络，并实现一个受左右线性约束的 ridge 权重编辑。编辑仅发生在第一层的一个矩阵；后续层和已有 head 全部固定。它检验有限参数改动如何传播，以及何时能够同时保持每层风险、旧 head 和指定输入子空间。

这不是训练、泛化或速度比较。四例都是预先写定的数学构造，`train` 仅表示 ridge 拟合的 8 列输入，不是经验数据集。该构造不证明一般网络存在有用的保护零空间，也不声称保持全部首达、重置、renewal 或 spike 统计。

`log_chart.py` 使用已发布的稳定实现，SHA256 为 `fe063d7de888080de211a63a7e31e001482233b89c6ff52294ce0975450d081a`。本包不重跑其已有的 inverse、Lambert W 或有限差分资格。

## 1. 网络和有限传播恒等式

设

\[
F(z)=z+e^{-z}-1,\quad P(z)=(1+z)e^{-z},\quad
h(q)=\log F(e^q),\quad k(q)=\operatorname{logit}P(e^q).
\]

第一层输入为 \(x\)，后续层输入依次为上一层的 \([\xi;\eta]\)。\(\xi\) 是 log Call，\(\eta\) 是风险 logit。层号为 \(j=0,1,2\)：

\[
q_j=B_j x_j+b_j,\qquad v_j=D_j x_j+d_j,
\qquad \xi_j=h(q_j)-v_j,\quad \eta_j=k(q_j).
\]

只有 \(D_0\) 改变：\(D_0(t)=D_0-tR\)。第一层精确满足

\[
\Delta q_0=\Delta\eta_0=0,\qquad \Delta\xi_0=tRx.
\]

后续矩阵按 Call/risk 列分块，定义

\[
G_0=I,\qquad G_j=-D_{j,C}G_{j-1}\quad(j=1,2).
\]

如果

\[
B_{1,C}R=0,\qquad B_{2,C}G_1R=0,
\]

则归纳得到

\[
\boxed{\Delta q_j=\Delta\eta_j=0,\qquad
\Delta\xi_j=tG_jRx\quad(j=0,1,2).}
\]

证明没有对 \(t\) 作一阶近似。上一层风险不变、Call 增量为 \(tG_{j-1}Rx\) 时，下一层的 \(q\) 增量是 \(tB_{j,C}G_{j-1}Rx=0\)。非线性项 \(h(q_j)\) 不变，剩下的 \(-v_j\) 增量恰为 \(tG_jRx\)。这是精确实数矩阵条件下、对全部输入和有限 \(t\) 成立的代数恒等式。

程序实际重算每层 \(q_j\) 和非线性输出，不重用基线 \(q_j\) 强制相等。浮点 SVD、矩阵乘法和函数求值会留下残差；本次资格只核对全部预设输入和 5 个路径点，不能把小残差写成对全部输入的逐位恒等。

### 旧 head 和输入保护

旧 head 明确限定为固定的 log 通道线性读出：

\[
\ell=H_C\xi_2+H_P\eta_2+b_H.
\]

在风险已保持时，\(\Delta\ell=tH_CG_2Rx\)。把 \(H_CG_2\) 加入左约束即可保持旧 logits。这不涵盖 raw Call/risk 的非线性 head。

若 \(Q\) 的列正交且 \(RQ=0\)，任意 \(x\in\operatorname{span}(Q)\) 的第一层输出完全不变，继而完整网络路径和固定 head 都不变。这项保护不依赖风险左约束；第四个违反左约束的负对照仍保持 \(RQ=0\)，也必须通过受保护输入的完整路径检查。

## 2. 左右投影 ridge

令

\[
A_g=\begin{bmatrix}B_{1,C}\\B_{2,C}G_1\\H_CG_2\end{bmatrix},
\]

不保护旧 head 时省去最后一块。令 \(P_L\) 为 \(\ker A_g\) 上的正交投影，\(P_R=I-QQ^T\)。可行编辑满足 \(R=P_LRP_R\)。对给定输入 \(X\)、第一层 Call 目标增量 \(T\) 和 \(\gamma>0\)，求解

\[
\min_{R=P_LRP_R}\|RX-T\|_F^2+\gamma\|R\|_F^2.
\]

写 \(S=P_RX\)、\(T_L=P_LT\)，目标严格分解为

\[
\|RS-T_L\|_F^2+
\underbrace{\|(I-P_L)T\|_F^2}_{\text{保留的左侧不相容常数}}
+\gamma\|R\|_F^2.
\]

正 ridge 的唯一解为

\[
R_\gamma=T_LS^T(SS^T+\gamma I)^{-1}.
\]

它自动满足左右投影。等价 dual 式可在样本少于输入维度时使用；本面板固定 \(n=8>d=4\)，只覆盖 primal 分支。验收包括原始目标残差、含左常数的完整目标值、\(A_gR\)、\(RQ\)、双侧投影残差和投影正规方程。

即使单个神经元物理坐标可逆，左侧保护和右侧输入可达性仍可能使 \(T\) 不可实现。满列秩 \(A_g\) 直接给出 \(R=0\)。正确返回零解属于约束识别成功，不属于非平凡编辑成功。

### 数值 SVD 的边界

实现按 `rcond=1e-12` 构造保留 guard 模型的零空间，单独保存原始 \(A_gR\) 残差。被截去的非零奇异值不能当作原矩阵的精确零方向。

正 ridge 使用完整 \(S\)，不截去其小奇异方向。`input_pseudoinverse`、`retained_input_row_residual` 仅是给定 cutoff 的诊断，不自动证明原始 \(S\) 的几何不可达。只有 `ridge=0` 分支使用输入 TSVD，本次不资格该分支，也不资格接近 cutoff 的数值几何。

## 3. 四个冻结案例为何不是空保护

层矩阵、head、输入和目标都写在 `protocol.json`。三层各 4 个单元，输入维度为 4。此构造的传播矩阵为

\[
G_1=\operatorname{diag}(1,1/2,-1/2,3/2),\qquad
G_2=\begin{bmatrix}
1&0&0&3/4\\0&1/2&0&0\\0&0&-1/2&0\\0&0&0&3/2
\end{bmatrix}.
\]

两块风险约束的行空间为 \(\operatorname{span}(e_1,e_2)\)。标准 head 新增 \(e_3\) 约束，扩展 head 再新增 \(e_4\)；四例的 guard 秩分别为 3、2、4、3。

| 案例 | 预设要求 | 必须保留的边界 |
| --- | --- | --- |
| `guarded_nontrivial` | 风险、旧 head、\(Q\) 共同保护，剩余 \(e_4\) 编辑方向把非零 Call 变化传过三层 | 每层真实变化与 \(tG_jRX\) 都须非零；不能只看 \(\|R\|>0\) |
| `risk_only_old_head_changes` | 去掉 head 约束，保持风险和 \(Q\)，实际旧 logits 须改变 | 证明旧 head 保护条件有作用 |
| `full_rank_guard_forces_zero` | 满列秩 guard，正确给出零编辑，保留完整目标残差 | 不是非平凡成功 |
| `out_of_guard_risk_drift` | 给解加预设违反 guard 的方向，后续层出现实际风险漂移 | 不把下游失效的 \(G\) 公式当真值，保留偏差且仍检验 \(Q\) 保护 |

标准 head 的 \(H_CG_2\ne0\)，并且它在仅风险保护的零空间上非零。正例没有使用零 head 或冗余约束制造通过。

拟合输入为 \(X=[e_1,-e_1,\ldots,e_4,-e_4]\)，\(Q=e_4\)，\(\gamma=1/4\)，目标为 \(T=MX\)。因此

\[
SS^T=\operatorname{diag}(2,2,2,0),\qquad
R_\gamma=\frac89P_LM\operatorname{diag}(1,1,1,0).
\]

资格使用这个独立解析矩阵参考，不再解第二次优化。标准正例唯一非零行为第四行 \((2/3,4/9,-2/9,0)\)；risk-only 例另保留第三行 \((4/9,-2/9,1/9,0)\)，使旧 head 在 \(x=e_1\) 的末端变化为 \(-2t/9\)。目标故意含无法同时满足左右保护的分量；ridge 也不要求零目标残差。

违反 guard 的固定矩阵为 \(E=\tfrac12e_1e_1^T\)。在 \(x=e_1\) 时，第一后续层首个 \(q\) 改变量为 \(t/8\)。因 \(h'(q)\in(1,2)\) 且 \(k'(q)=-1/\omega(e^q)<-1\)，非零预设路径点必有 Call 传播偏差和风险变化。它是预先构造的约束反例，不是运行后挑选的异常方向。

## 4. 执行与原始证据

源码静态审查、`SOURCE_FREEZE.json` 发布并获得 root 授权后才运行。冻结前仅 AST/compile，不调用 core、网络、SVD 或求解器。

范围为 4 次 guard 构造和 ridge 求解；每例 3 个输入集的基线，共 12 次真实前向；5 个路径点乘以 3 输入集乘以 4 例，共 60 次真实路径前向。另保存 60 组解析预测。`train` 有 8 列、`probe` 有 6 列、`protected` 有 5 列。非零有效编辑在 train/probe 的每个非零路径点，三层真实及预测 Call 变化都须超过 `1e-3`。

初始及逐路径参数、实际前向状态、完整求解返回、解析预测、目标残差、失败和偏差分别写入不可覆盖的分片。NPZ 禁止 object 数组。文件名采用小写标识，语义参数键可保留 `B/D/Q`。逐路径和初始权重作前后 hash 比对；冻结源码在科学调用前后绑定。最终 manifest 列出之前所有分片；最终 summary 再绑定该 manifest。

成本分栏包括 guard、ridge、网络前向、预测、代数检查和 I/O，其余框架开销单列。异常与未完成案例导致失败，独立案例可以继续，不重试同一点。summary 前后时间快照明确区分；不把 I/O 优化或微型例子的墙钟当作训练加速。

预计运行形式为：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B qualify_multilayer_edit.py \
  --output NEW_CREATE_ONLY_DIRECTORY \
  --source-commit PUBLISHED_40_HEX_COMMIT \
  --manifest-sha256 FROZEN_64_HEX_MANIFEST_HASH
```

这里不填伪造提交或预报通过数。本文件是冻结准备，不是科学结果。

## 5. 未闭合的范围

保持全部层风险的这种有限编辑，末端只增加 \(G_2Rx\) 的输入线性项，不改变原有风险非线性特征基。更宽的可编辑空间能否学习新特征、端到端标签任务、泛化和相对 BP 的训练成本，需要另立问题与对照。

固定 \(z=e^q\) 可保持这里的 SmoothRisk 和特定固定折现的首达量，但改变 Call 的物理嵌入可同时改变 \(\lambda\)、重置参数及 renewal 分母，不能推成完整 spike 分布或长期活动率不变。多处权重同时更新、非固定 head、物理时间演化和浮点范围外输入也不在本次资格内。
