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

执行前源检查点 `a06881fde377c0fd875db6b84f28ab9e2830dd12` 已在 ROG 的隔离 checkout 实际运行 `just test -p codex-hepta-neuron`，原日志为 **338 tests run: 338 passed, 0 skipped**，包含四个新测试的实际 PASS。原始归档的 23 个成员按长度、SHA 与执行前 Git blob 全部核对，独立证据读回另完成 105 项比较；这些读取比较不是新增测试数。

随后实际 `just fix -p codex-hepta-neuron` 和 scoped `just fmt` 均退出 0，之后没有重测。审阅并合入的补丁只改变测试排版、等价 closure block 与 lib 导出排序；生产 congruence 模块与 ridge 模块前后逐字节相同。原始 `NATIVE_SOURCE_MANIFEST.json` 仍固定实际测试前源码；前后源码、补丁和执行阶段身份另存于[完整原生记录](../validation/native_congruence/README.zh-CN.md)，并附[独立实际审阅](independent_actual_review/ACTUAL_NATIVE_REVIEW.zh-CN.md)与[root 原件读回](../validation/native_congruence/ROOT_ARTIFACT_READBACK.json)。没有重写冻结身份或把排版后文件冒称为实际测试前字节。

测试外层命令用时 13.829074 秒，nextest 自身总结为 6.795 秒；fix 为 8.408998 秒、fmt 为 0.158958 秒。这些属于 crate 验证时间，不能作为模型训练或网络效率测量。

## 明确的适用范围

该固定 C 家族并不完备。真实单行 (1,Q) 形成的 Gram 满足原幅度与格点条件，但任何当前二维有界下三角 C 都不能使它弱 SDD：变换后的第二分量幅度至少 Q−2²⁰，严格大于第一分量可取的最大幅度。失败表示当前见证不充分，不能据此判定原 G 不半正定。

提案者可以利用数值 Cholesky/LDL 等寻找 C；接收者只依赖精确整数验证。本版不提供自动搜索或合并不同 C 的快捷入口。数据来源、联合有限行可实现性和模型质量继续由各自的证据建立。

另一个仅验证正则化 H 正定的方案及其有预算 u128 乘除推导完整保存在独立附录中，没有混入本版 Gram-PSD 类型，也未登记为已实现或已执行。
