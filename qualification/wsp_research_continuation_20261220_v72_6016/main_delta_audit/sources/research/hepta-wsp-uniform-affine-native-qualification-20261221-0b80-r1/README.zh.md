# 无训练统一仿射支持修复：一次 HIA 原生资格与严格能力边界

## 本次完成了什么

本包记录一个确定性的整数权重变换及其一次原生功能资格。原始 7×7 读出矩阵是列随机的 F32 dyadic 网格 \(T=m/M\)，\(M=2^{23}\)。变换为

\[
S=(1-7/M)T+(1/M)\mathbf1\mathbf1^\top,\qquad
n(m)=M+(M-7)m,\quad S_{ij}=n(m_{ij})/2^{46}.
\]

本次只执行已批准的 HIA 标量函数：输入一个 u32 网格分子，返回上述 u64 分子；输入大于 \(M\) 返回无歧义 sentinel \(2^{46}\)。没有运行新的模型、编码器、PRICE/ACT 尾部、概率矩阵读出、Actor、DP 或优化器，也没有改生产参数。原 512 个已保存输入上的新 F64 读出比较仍只有草案，未执行。

一次 context、一次 import、一次 emit、两次 verify（分别检查 Core 与原生工件）和一次 evaluate 均以原固定 request key 完成。没有未知结果后换 key 重跑，没有放宽输入或证明子集。编译器的 encoding_check 按已发现合同会同源重导出进行字节比对；“一次 emit”指一次显式工具请求，不抹掉这项内部重导出成本。

## 保存的实际证据

| 项目 | 结果 |
|---|---|
| 源码 | 33 个 Core 操作，一个函数，一个 block，无外部效果 |
| 输入 | 13 个边界例 + 原矩阵 49 个实际网格分子，共 62 例，不去重 |
| 实际执行 | 两臂各 62 次 native 和 62 次 VM，即 124 native + 124 VM |
| 返回值核对 | 248 个实际保存返回值逐项等于冻结期望，0 差异 |
| VM 资源 | 共 4,340 步，0 allocation |
| 原生 ELF | 13,736 B；SHA-256 8377fc9190b902308718d1e1bdf0a39fb2f3e54ee25d692143b4ea16faac2664 |
| Core identity | e8047cb4531e13dc984e20d404d1cd1a35feec00524d569387fc9f412784e46e |
| 证明 | Core admission、同 Core identity、encoding_check、实际 object/ELF 的独立 lowering_refinement 均 proved |
| 独立 SMT 义务 | 调用合同非空 SAT；内存界、SysV 状态、终止覆盖、返回/abort 与调用者字节四项 UNSAT |
| 评价 | 同工件双臂，artifact_bytes 相等，outcome=unchanged；没有速度优化或能力提升结论 |
| 发布/采纳 | 未调用 adopt；生产状态未改 |

源码、原始工具请求、accepted 身份、durable 终态、完整工件、五个原始 SMT 查询、完整证明范围、实际 native/VM 返回、全部成本账本和逐文件 manifest 均保存。文件恢复及打包只读原保存数据，没有重跑任何资格或神经实验。

## 为什么这个修改有用，又为什么不能提高现有准确率

令 \(\epsilon=1/M\)、\(\alpha=1-7\epsilon>0\)。对任意非负、总和正的原始输入向量 \(r\)，

\[
Sr=\alpha Tr+\epsilon(\mathbf1^\top r)\mathbf1.
\]

因此在理想实数语义中，全部类别的次序、并列和最小索引 argmax 对所有输入保持相同。每个输出类别取得至少 \(\epsilon\) 的概率；旧矩阵完全为零的 class 0 行变成全 \(\epsilon\) 行。原来 8 个 class 0 样本的理想 NLL 从无穷变为 \(23\ln 2\)，但它们仍被错分。原理想 train32 的 13/32 与已曝光 480 的 115/480 因而不能由这项修改提高。这是数学推论，绝不是新跑出的准确率。

每个新权重是以 \(2^{46}\) 为分母的精确 binary64 数；其非负列的任意部分和分子不超过 \(2^{46}<2^{53}\)，所以标准 F64 加法的列和也精确为字级 1。这个特殊结论不外推到乘法、点积或最终归一化的输出和。实际重新计算 \(S P_f\) 可能与把旧已舍入输出再作仿射变换不同，必须由另行冻结的保存输入比较来检查。PRICE argmax 保持也不保证使用熵、最大概率和矩等特征的 ACT 保持。

这是一个新的 F64 读出表示，不是原 F32 网格族、LoRA 合并半径或原神经模型预算内的编辑。细致的范数、NLL、Brier 锐界及旧精确优化间隙如何使用，见 preparation/MATHEMATICS_AND_NUMERIC_SCOPE.zh.md。完整支持只保证有限 NLL；没有分布外准确率、收益或 NDU 保证。

## 真实成本及其口径

全部实际 native 调用内部计时之和为 197,293 ns；native 子进程墙时为 188,732,846 ns；VM 墙时为 924,278,631 ns；本次 evaluate 至报告的墙时为 1,702,566,277 ns。context 内 evaluate 之前的四项工具耗时共 1,327,846,736 ns，包含 candidate、Core verify、emit 和 native verify。单次 FFI 调用计时很短，不适合据此宣称性能提升，且双臂程序完全相同。

原 full_cost_ledger 含 2,434 条历史请求记录，并非这 2,434 项都由本事件引起。原账本中的 221,151,265,826 ns 未归属 discovery/artifact/read 时间不能全部分配给本事件。外部模型 token、推理时间、部分发现成本仍未知，full_search_cost_complete=false，net_optimization_benefit_proved=false。完整账本保留原字；摘要单列本 context 的事件，未以未知填零。

## 证明范围与既有失败

独立 native 证明针对这一个确切 Core/object/final ELF、一个 unsigned scalar acyclic 函数，并依赖保存的 Core/x86/ELF 模型、检查器/求解器、调用者栈及加载器假设。有限 62 例不是全域证明的来源。encoding_check 是同实现的重导出核对；独立 lowering_refinement 另有保存的五项 SMT 义务。没有证明整个 Runtime、矩阵组装或交易模型正确。

原 Pocket4 552 行 / 1,104 尾部事件继续保留 FAILED_CPU_BOUNDARY_AND_CHILD_NOOP；本资格不修复它，也没有重跑。原 480 行始终是已曝光历史数据。本包附上此前单纯形两臂负结果的保存输出诊断与数学修正说明，原完整科学包仍按 INPUT_DEPENDENCIES.json 中的 Library 身份绑定。未重新拟合、调正则或换迭代次数。

## 文件入口

- preparation/：已在 Git commit cbbcbe6d5fa59527e1b80cd704088623d38f8fd7 完整读回的准备稿、原 draft、独立静审、源码/工作负载/合同。
- native/ROOT_APPROVAL.json：根批准记录；原 draft 未改写。
- native/QUALIFICATION_SUMMARY.json：本次核对结论和明确限制。
- native/ACTUAL_RETURN_COMPARISON.json：逐例四份真实返回与冻结期望。
- native/artifacts/：完整原始 retained 数据和二进制；其中旧构建回执标记 emitted_not_executed 是构建时状态，之后的评价另见 evaluation_receipt。
- native/requests/、native/worker_reports/、native/durable/：唯一请求链和终态。
- previous_diagnosis/：已发布的保存输出分析及只含推导的全支持修正说明。
- MANIFEST.json：全部逻辑文件 SHA-256 和字节数；没有大模型。
