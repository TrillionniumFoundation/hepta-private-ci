# 参数场边界求解：扩散、因果信息与正常运行入口

本批保存两组已独立审阅的解析结果，以及 Colab 诊断的真实执行结论。各份作者冻结原件、peer 与实际回执保持独立身份。

## 扩散与有限误差预算

[`diffusion/FBSDE_TOLERANCE_AND_DIFFUSION_V1_ZH.md`](diffusion/FBSDE_TOLERANCE_AND_DIFFUSION_V1_ZH.md) 证明：已知线性观察 A、父参数、目标与确定扩散时，硬端点有有限控制能量，当且仅当目标可达且 ∫||A†AΣ(s)||F²/(T−s)ds 有限。固定正噪声下，有限误差预算由唯一有限罚参数取得精确最优成本。幂次退火 α>0 支持硬端点；自然伴随的平方可积终值另需 α>1/2。[完整 peer](diffusion_peer/INDEPENDENT_DIFFUSION_TOLERANCE_PEER_V1_ZH.md) 已核对这些条件。

并发提交 [4032855 的完整状态积分器证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/403285584b976d637be036025b6874f37d40e05d/research/pft_inverse_boundary_20261231_debb7f791085/theory/fbsde_hard_endpoint_v1/HARD_ENDPOINT_AND_NOISE_SCHEDULE_ZH.md) 给出相容的硬终点、显式误差前沿与离散末步噪声条件。root 已全文读取其224行及来源记录，本批保留全部并发文件；这些推导没有文献优先性主张。

## 不同 Cell 的因果可达性

[`causal_cells/CAUSAL_CELL_GRAMIAN_FBSDE_V1_ZH.md`](causal_cells/CAUSAL_CELL_GRAMIAN_FBSDE_V1_ZH.md) 证明不同 Cell 观测延迟下的精确条件。噪声时刻 s 对应的可见后剩余 Gramian 为

\[
\mathcal W(s)=\sum_i\int_{s+\delta_i}^{T}
K_i(t)M_i(t)^{-1}K_i(t)^\top dt.
\]

初始误差须在总 Gramian 的像空间中，每个噪声方向须在相应 𝓦(s) 的像空间中，且 ∫tr(Eᵀ𝓦†E) 有限。这些条件给出硬端点可达的充要判定和精确最小成本，允许中途变秩。共同延迟留下未观察末段噪声时，有不可消除的误差下界；控制能力同时按幂次减弱时，扩散须满足 α>β。

初稿的渐进可测性论证已补齐：有限罚控制的 L² 强极限和渐进子空间闭合给出合法代表，不额外假定完整伪逆乘子存在。[独立全文审阅](causal_cells_peer/INDEPENDENT_PEER_V1_ZH.md)、差分和历史均保存。原正文“待审”为冻结时状态，最终结论由单独 peer 记录。

这里的能量是给定的二次控制费用。自然语言 input/output 没有自动给出未知动力学、全部特征或历史权重的唯一辨识。真实 F32、原生 logits、greedy/KL、持出质量和多运营商净收益保持原验收门。

## 正常 Colab 入口的实际

| 记录 | 真实结果 |
|---|---|
| 过滤与模拟生命周期资格 | 8组、5 subtest通过；此资格不运行真实strace/SDK/模型 |
| 独立 kernel toy | 3条SIGKILL wait4，只向tracer发1个信号，无fallback；145 B SyntaxWarning保留 |
| 正常诊断V1 | failed/exit2，入口SHA失配；0tracer、0plan、0science |
| 正常诊断V1R1 | failed/exit2，入口大小/类型门拒绝；0tracer，marker=false |
| 正常诊断V1R2 | 外层succeeded/exit0，诊断completed；normal CLI exit2，NO_READY_ACCOUNT；16来源前后相同、32次读取完成，0execute/collect/model |

[V1R1/V1R2公开结果](filetrace_v1r1_v1r2/NORMAL_V1R2_RESULT.public.json) 保留各层终态、部分工作和未知成本。114个ENOENT候选是失败文件查找；actual_exception_type和actual_missing_module仍为null，lookup coverage=false。原plan的2418 B stdout只保留投影与SHA，没有持久原文。readiness_failures为空不证明账户通过，也不直接证明producer schema不兼容；普通候选blockers/capacity/profile状态尚未投影。

V1R2 operator本体user/system CPU为0.488679/0.070159 s，body wall为23.63872906001052 s。原tracer wait4为10.475093/1.184479 s；不同作用域不盲加成去重整树费用。[import-only与完整Backend的静态差异](colab_import_static/IMPORT_COVERAGE_REVIEW_V1_ZH.md) 保留各异常转换边界，不凭查找候选批量装包。

## 发布范围

数学部分新增模型、求解器、采样与云执行均为0；资格和诊断按实际分别登记。原科学源、profile、质量阈值和旧结果不变，旧UNKNOWN请求未被新终态关闭。完整私有证据已保存Library，公开白名单保持原字节。本批在最新父提交上追加，使用expected SHA与force=false，并核对差异和文件身份。科学模型实验、真实消费者与去中心化效率继续保留未完成状态。
