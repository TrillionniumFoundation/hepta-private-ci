# 原生非 SDD Gram 的整数合同变换入口

新增 HeadCongruenceMomentsV1，用有界整数下三角矩阵 C 核验原 Gram 的半正定性。其独立类型和摘要域保留与行构造统计、原 SDD 声明的区别；编译仍使用原 G、RHS、先验和 ridge 目标。

## 准入依据

要求 C 可逆，并精确计算 B=C G Cᵀ。若 B 的每行对角不少于其余元素绝对值之和，则 B 半正定，继而 G 半正定。允许零行和零 margin，因此能够接受一些真实奇异 Gram。

例如单行特征与 bias 为 (2Q,Q) 时，

\[
G=Q^2\begin{pmatrix}4&2\\2&1\end{pmatrix},\qquad
C=\begin{pmatrix}1&0\\-1&2\end{pmatrix},\qquad
CGC^\mathsf T=Q^2\operatorname{diag}(4,0).
\]

原 G 不满足 SDD，新变换满足弱 SDD。C 只用于准入，不改变特征坐标、模型参数或全局目标。

当前包含 bias 的维度至多 65、行数至多 65,536、C 的整数词绝对值至多 2²⁰。两次乘法的任意部分和分别小于 2⁹⁷ 与 2¹²³；接收门从对角预算逐项减去交叉项，避免先累加一个可能超过 i128 的完整绝对行和。

准入后继续有 H=G+nℓQI ≽ nℓQI。现有逐 action 误差上界 ceil(d·max|Hp−h|/(nℓQ))、实际 prior/objective 绑定及平方参数变化预算均保持原意。原 G 不再要求 SDD，其 residual 需要重新采用小于 2¹⁰⁴ 的一般幅度界；乘 d 后仍小于 2¹¹¹。

## 实现与资格状态

- [原生类型](../../../codex-rs/hepta-neuron/src/head_congruence_moments.rs)：全部声明约束、精确矩阵乘加、弱 SDD 门及独立摘要域。
- [共享求解器](../../../codex-rs/hepta-neuron/src/head_ridge.rs)：新增受检入口，原数值求解和误差公式保持不变。
- [四个新增 native 测试](../../../codex-rs/hepta-neuron/src/head_congruence_moments_tests.rs)：非 SDD 奇异/正定案例与行见证及闭式解比较、无效变换与不定矩阵拒绝、最大 profile 的取消和正常拒绝、原目标与精确参数预算。
- [完整理论](theory/THEORY.zh-CN.md)和[独立静态审阅](independent_static_review/REVIEW.zh-CN.md)已经完成；[预先确定的执行范围](theory/PROTOCOL.zh-CN.md)区分四个 native 测试和未执行的独立算术工作例。

本文件对应执行前源检查点，native 首次编译和测试仍待实际运行。NATIVE_SOURCE_MANIFEST.json 固定待执行源；后续实际输出应另存，不改写这一冻结记录。没有因源码存在就计入通过数。

## 明确的适用范围

该固定 C 家族并不完备。真实单行 (1,Q) 形成的 Gram 满足原幅度与格点条件，但任何当前二维有界下三角 C 都不能使它弱 SDD：变换后的第二分量幅度至少 Q−2²⁰，严格大于第一分量可取的最大幅度。失败表示当前见证不充分，不能据此判定原 G 不半正定。

提案者可以利用数值 Cholesky/LDL 等寻找 C；接收者只依赖精确整数验证。本版不提供自动搜索或合并不同 C 的快捷入口。数据来源、联合有限行可实现性和模型质量继续由各自的证据建立。

另一个仅验证正则化 H 正定的方案及其有预算 u128 乘除推导完整保存在独立附录中，没有混入本版 Gram-PSD 类型，也未登记为已实现或已执行。
