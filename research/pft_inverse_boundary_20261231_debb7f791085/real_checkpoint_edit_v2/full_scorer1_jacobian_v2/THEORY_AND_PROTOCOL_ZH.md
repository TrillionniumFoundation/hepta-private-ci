# V2：平方根 Gram 子空间与失败谱诊断

V1 的一次实际执行保留原样：两个父的基点均通过，但六个 Schur/Gram 求解被负特征值门拒绝。V2 是独立后续版本；不是把负根剪成零然后沿用旧结论。

## 保留的信息与数值规则

完整336×336 Hadamard Gram仍为 G=(CCᵀ)⊙(UUᵀ)，保留 construction224、protection112以及所有交叉块。保留原阈值规则 max(1e-12·scale,64·eps·dimension·max(scale,cancellation_scale))。保护秩阈值取原 PP Gram；目标奇异值阈值取对应 Gram 阈值的平方根，并保留原相消 component scale。原负值门、1e-5基点/物理误差门、两项物理范数半径、固定目标与 labels 范围均不放宽。

新增联合 Gram 的谱截断会限制 trial space。它使用同一阈值规则，但不是“完整物理参数空间精确秩”的证据。显式报告丢弃的正特征值、联合重构误差以及保护 rank 与原规则的比对。这个限制可能丢掉真实小方向，不能把 trial target 失败推成全端口不可达。

另按原相减路线只计算一次参考谱，完整记录 PP 与旧 Schur 的 min/max eig、scale、阈值、正秩、是否会拒绝，明确定位 V1 数值失败。相减逆不产生候选系数；其 component scale 只用于保持原 rank gate。

## 求解路线

取保留联合特征对 G≈VΛVᵀ，令 F=VΛ¹ᐟ²。以 F 的 protection 行作 SVD，取按原阈值判定的右零空间 Z。令 M=F_T Z，对 M 作 SVD 并按原规则求固定等式目标 r 的最小 trial 坐标：

\[
y=M^{\dagger}r,\quad x=Zy,\quad
\gamma=V\Lambda^{-1/2}x,\quad
D=C^T\operatorname{diag}(\gamma)U.
\]

三空间使用各自正交物理 c 坐标。固定原 B 仍只实现旧四行，以 BδA 真正重构后核对。候选计算不形成768²宽的显式 Jacobian，也不经 GTT−GTPGPP†GPT 的相减求逆。

精确未截断情况下，JᵀVΛ⁻¹ᐟ² 是物理空间中的等距基；浮点与截断后只把它当 trial 参数化。报告 F Fᵀ 与原 G 重构残差、保护投影残差、Z正交残差、Gγ 与 Fx 差、trial norm 与实际物理 norm。最终质量判断总在原 U/C 上重算，不能用 Gram 内部残差代替。

## 点积舍入模型

在存储的 F64 U/C 上，令 γₘ=mu/(1−mu)，u为binary64单位舍入。每个d项点积用保守γ₂d与绝对乘积和作误差界，并加保守下溢项。绝对乘积和自身的点积误差也作上包络处理。

若两个内积的误差界为 eC/eU，最终 Hadamard 乘法的逐项误差用
eC·|Û|+eU·|Ĉ|+eC·eU+u/(1−u)·|G|。
报告其最大entry与Frobenius值（后者在理想界矩阵上也是谱范数上界）。

模型假设binary64最近舍入、无溢出；它描述存储系数的 Gram 构造，不包围 GELU/libm 或 F32 基点误差。界值本身以F64计算，不冒充严格区间包络，也不把它拿来放宽负值门。

## 解释与成本

旧四行/完整首层是矩阵放松，固定原 B 才有对应的实数 factor 实现。目标仍是固定 raise-correct-logit 等式，不是全部 margin inequalities 的优化。Taylor界与三个空间定义参见 V1 理论文档，公式和半径未变。

V2 单独一次 CPU≤60s、wall≤120s、AS≤2GiB、一线程/一核的本地fallback执行；主协调器已授权正常云资格未闭合时继续这个小规模数学诊断。原始模型/encoder不会运行。attempted/returned/validated及6个物理检查分别记录；V1与V2解析计算成本分别公开，不抵消或改写先前失败。

结果中的 retained trial pair gain 仅针对受限 trial space，不是完整物理端口的上界；无论数值通过与否，非线性接受、FP32后缀、action/保护质量、扩展profile与生产部署仍为未完成。
