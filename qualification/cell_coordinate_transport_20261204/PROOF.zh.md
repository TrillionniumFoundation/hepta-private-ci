# Cell 表示坐标运输：可无训练闭合的特例

## 结论和边界

若两个 Cell 的特征满足全域已知关系 `z_c = T z_l`，且 T 可逆，则可以不运行训练、直接运输读出权重、充分统计与正则度量，严格保持预测和 ridge 最优解。这是坐标改变的线性代数事实，不是学会任意 encoder 对齐，也不声称消除新表示学习的成本。有限配对样本上拟合 T，不能证明该关系在未来输入上成立。

本附录不修改生产 API。审查的 Hepta 源码为 `5a8aed26cdc7ccb720f7dd92c5cd54f808e2278a`。`cell_head_ridge_statistics_core.rs` 的 `fit` 给包括 bias 在内的全部 d+1 对角加 scalar `plan.ridge`，并给 RHS 加同一 parent prior。source-set 还检查共同 parent、binding 与目标。运输后的统计不能绕过这些检查伪装成原 source。

来源：[当前 ridge 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a8aed26cdc7ccb720f7dd92c5cd54f808e2278a/codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs)、[source-set](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a8aed26cdc7ccb720f7dd92c5cd54f808e2278a/codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs)。以下推导与反例为本附录自身的数学论证。

## 精确运输定理

令 z∈R^d 为列向量，W∈R^(c×d)，P 为对称正定正则度量。样本权重如存在须在两个坐标系保持一致。目标为

`L(W) = Σ_i ||W z_i − y_i||² + tr((W−W0) P (W−W0)^T)`。

定义 `S=Σ z_i z_i^T`、`B=Σ y_i z_i^T`。唯一最优解为

`W* = (B+W0 P)(S+P)^−1`。

给定可逆 T，定义：

| 量 | 新坐标中的值 |
| --- | --- |
| 特征 | `z'=Tz` |
| 权重与 parent | `W'=WT^−1`，`W0'=W0T^−1` |
| Gram | `S'=TST^T` |
| RHS | `B'=BT^T` |
| prior metric | `P'=TPT^T` |

于是 `W'z'=Wz`；令 D=W−W0，则 `D'=DT^−1`，有 `D'P'D'^T=DPD^T`。每个候选 W 的完整目标值都不变，不仅某一已知最优点不变。再代入闭式解：

`W*' = (B'+W0'P')(S'+P')^−1`

`= (B+W0P)T^T [T(S+P)T^T]^−1 = W*T^−1`。

这给出 exact arithmetic 下的完整等价。实际实现不应显式求逆；可复用分解并做受条件数约束的线性解算。

若多个来源 j 通过已验证的 T_j 映射到同一 canonical 坐标，则合并原始数据项：

`S_c=Σ_j T_j S_j T_j^T`，`B_c=Σ_j B_j T_j^T`。

canonical parent 与其 prior 只加入一次。必须继续保持 row provenance、去重、目标、时间权重、encoder 和映射版本。这个代数恒等式不证明来源独立、数据私密或用户收益。

## 最容易遗漏的条件：不能保持错误的各向同性 prior

当原 P=λI 时，新 P'=λTT^T。只有正交 T 才仍为相同 λI；一般非正交变换保留 λI 就改变了学习问题。

精确反例：两个样本 z1=(1,0)、z2=(0,1)，目标都为 1，W0=0，λ=1。原最优 W=(1/2,1/2)。令 T=diag(2,1)。正确新权重为 (1/4,1/2)，两个样本预测仍都是 1/2。

如果只搬运数据与 parent，却错误保留 λI，则 W_wrong=(2/5,1/2)，第一个样本预测变为 4/5。没有任何浮点误差或额外训练步骤，语义已经改变。

对生产 head 的含 bias 表示可用 `z_aug=[φ(x);1]`。仿射变换的 T 最后一行必须保持 `[0,…,0,1]`；平移也会引入 anisotropic prior 和交叉项。正交且保持该 bias 行的 T 不含平移。当前 scalar-ridge API 可直接保持相同目标的数学候选仅限适当的正交坐标变化，仍须通过新的身份／表示运输合同与数值资格；当前代码没有该 API。

## 近似对齐、序列化和动作保留

若实际新特征 `z'=Tz+e`，`||e||∞≤ε`，记数学上精确的 `W_c=WT^−1`。若计算 W_c 的第 a 行每个系数已有绝对误差上界 η_a，再冻结到 Q24；无溢出且使用最近舍入时，额外系数误差至多 q=2^−25。对旧侧数学线性 score Wz 与新侧实际 score：

`|score_new,a − score_old,a| ≤ ||W_c[a,:]||1 ε + (η_a+q) ||z'||1 + δ_new,a`。

δ_new,a 是相对于新冻结 head 与实际新特征的精确点积的执行误差；若 score_old 也指旧侧实际 native score，右侧还须加旧侧执行误差上界 δ_old,a。上述量必须另行验证，不能默认取零；q 本身仅覆盖最近量化，不覆盖求逆／线性解算。特征自身量化必须计入 e。用包含相应所有误差的总上界 E_a，若旧赢家 a 对任一合法竞争动作 b 的旧 margin 大于 `E_a+E_b`，同一合法动作集合下 argmax 严格保持；若只知道统一 E，则 margin>2E 足够。相等边界不提供严格保证。这是逐 score 的界，不自动证明后续非线性管线、threshold、完整 Circuit 或未来输入域。配套精确示例的 η_a、δ_old,a、δ_new,a 为零，是有理数模型检查，不是对生产执行的零误差假设。

病态 T 会放大 `||WT^−1||` 和数值误差，所以映射的条件数、误差域、head 范围和预算必须成为验收条件。即使权重运输是无训练的，估计或验证 T、重新编码、精确验证、部署依然有成本。Gram 变换对稠密 T 一般为 O(d³)，不能称为常数时间；置换或其他结构化 T 可更便宜。

## 验证与应用位置

`verify.py` 只使用 Python 标准库和 Fraction。它从原始样本独立重建两套统计、比较完整目标、检查 transformed minimizer 和探针预测；包含有 bias 的仿射变换、不同 Cell 坐标合并、错误 prior 的解析反例、重复 prior 的解析反例和量化 margin 界。无 solver 库、native、训练或 GPU 调用；这不是生产实现或真实用户实验。

适合的系统用途是为 Neural Circuit 的 latent ABI 提供一种明确可验证的坐标迁移 profile。纯格式或已知坐标变化不必触发重新训练；不符合证书的 encoder 更新进入重新蒸馏／训练与独立保留流程。HIA 可以执行和验证该 profile，但语言本身不证明 T 的语义关系。
