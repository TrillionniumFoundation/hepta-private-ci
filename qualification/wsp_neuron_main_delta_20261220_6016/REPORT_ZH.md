# Hepta Neuron 最新 main 对 WSP 的实际增量

本次只读静态审阅比较 `430f7da79585611adc14e192c1c349aa822f37ee` 与 2026-12-20 读取到的 main `9b849ab60cb26677831b3fcac409317093e9585e`，后者 tree 为 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。结论是：新增的 Cell population、Sequence Reader 接入与原执行事实恢复，为权重发布后的运行一致性提供了可用基础；当前新增接口并未实现实际 BP4 的 85→48→4 F32 表示修复，也没有提供全局 NDU 最优编辑或端到端收益的证据。本次没有编译、运行新增测试或部署代码。

## 完整树比较

根目录只有 `codex-rs` 与 `scripts` 的 tree 变化；`research`、`experiments`、`qualification`、`docs` 的整个 tree 与基线相同。`codex-rs` 内变化的六个 crate 是 `hepta-agentd`、`hepta-automation`、`hepta-infer-core`、`hepta-infer-worker-host`、`hepta-neuron`、`hepta-supervisor`。完整子树相同意味着被比较版本下的文件内容相同，不表示运行环境、外部模型或端到端行为相同。

| 与科学问题直接相关的 crate | 树比较 |
|---|---|
| hepta-neuron | 有变化，见下文 |
| hepta-ndu | 相同，`ac84a4ddbb1a9ee73ec76bf587846dd18079ab32` |
| hepta-bellman-operator | 相同，`e8818b43bca8d5302fd8d26e76fd4a10d2973119` |
| hepta-objective | 相同，`970822134cca0cfe4dee8d4932b925313eb5b078` |
| hepta-plasticity | 相同，`ef802b37b812618faa59f2e690659f916fbef7d2` |
| hepta-intelligence | 相同，`b8ce735cbdc9455fb19d9ad8bcd81d77780c894d` |
| hepta-runtime | 相同，`7cd35a81429c2ca4d65d03290b3478da0af5dafc` |

在 `hepta-neuron` 的完整递归树中，只有两个旧文件修改：`lib.rs` 增加导出，`metrics.rs` 增加读取原执行事实的能力；另有八个新源码/测试文件。旧数值算子没有改动。本审阅完整阅读新 CellPopulation、staged lifecycle、CLI 的 main/models/store，以及两个旧文件的完整差异。测试文件核对了已增加的测试名称，但未执行或宣称通过。

来源：[固定 main 提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9b849ab60cb26677831b3fcac409317093e9585e)、[基线提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/430f7da79585611adc14e192c1c349aa822f37ee)。机器可读完整 tree 差异与获取到的源码哈希另存。

## 可用于 WSP 的运行语义

`CellPopulationRunV1` 把完整、同一 agent/run/principal 的 Cell 表和版本向量绑定到一个运行。新参数表只对新运行可见；正在进行的运行保持原完整表。原操作已经完成时返回原 receipt；恢复路径读取原执行事实，不重新计算。这是后续 WSP 候选发布的重要约束：候选通过质量门后发布一个完整的新 cohort，让新运行采用它，不能把正在执行的运行中途切成混合权重版本。

新 staged 流程把 preparation、admission、dispatch 前的真实队列时间采样和 dispatch 后的记录分开。采样发生在实际数值调用边界，未知成本保持未知，不能在恢复时编造零或使用恢复时刻替代原采样。`NeuronRecordedExecutionV1` 保留执行摘要及它是否发生于原 dispatch intent 之后；该记录是读取事实，不是新的执行授权，也不是模型质量证明。

来源：[Cell population](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_population.rs)、[staged lifecycle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_population_staged.rs)、[metrics](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/metrics.rs)。

`hepta-infer-core` 新增的 feature journal 在原 Assigned 请求下保存完整 request/runtime 与 terminal observation，并为未决 receipt 预留容量。读取时要求原请求完全匹配；没有 terminal receipt 的 intent 不代表未执行，也不能自动重跑。其 codec 由原数组、测量值与 runtime 重建 receipt，再核对保存的摘要。本次完整阅读了这两个新模块，以及 durable control、feature contract 和导出文件的全部差异。

来源：[feature journal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/neuron_feature_journal.rs)、[journal codec](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/neuron_feature_journal_codec.rs)。

## 当前数值模型不等于现有 BP4

新增 `hepta-cell-population` CLI 是有界 Q24 identity encoder 加 stateless affine head，输入维度与 head 数各限 1..64。实际 BP4 使用 85 输入、48 个 tanh 隐单元、4 个 F32 输出头。不能用该 CLI 的 affine 结果作为 BP4 的直接权重编辑验证，也不能把它的发布/恢复测试当作表示层修复实验。

Sequence Reader 接入同样保持一个明确但不同的数值模型。`CellSequenceReadoutV1` 固定 width 5..256 与一个 index，把原 scalar Reader 输出映射成 `drive = scalar * e_index`，prediction 全零。该投影有新的 head/runtime 身份，不是学习得到的完整多通道输出，更不能代替 BP4 的 3 个 Continuation Q、Belief、Call/Put 和状态表示。原 Reader 实际运行一次，再由这个预先声明的投影产生新 observation。

来源：[CLI models](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs)、[Cell sequence readout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs)。

`LoadedSequenceHeadV1` 读取至多 64 KiB 的 host 选定 artifact，校验同一组 bytes 后解析 query/key/value/local/bias 的 Q24 参数。`SequenceReaderRuntimeV1` 绑定本机可执行文件、源码指纹和 CPU Q24 ABI，不是跨机器数值等价证明。它们提供可复用的 artifact 与 runtime 绑定方式，但 BP4 仍需要自己的真实 tensor schema、F32/F64 运算约定、历史输入与 checkpoint 身份。

来源：[artifact loader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/sequence_reader_artifact_v1.rs)、[runtime binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/sequence_reader_runtime_v1.rs)。

## 集成边界与下一步

三个新增接口文档明确说明：source/artifact selection、原始 admitted sequence、NDU selection、reservation、Cell/Circuit lease、真正 issuer 及最终预算结算仍由外部真实 owner 提供。测试使用的 issuer/admission 是 fixture，同进程 drop/open 不等于独立 OS 重启，功能测试不等于 pocket4、Colab、Kaggle 或 HIA 模型的部署证据。本次只对这些文档和上述指定源码做了静态核对，没有扩大到所有新 worker-host 文件的完整审计。

来源：[staged Cell bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/CELL_SEQUENCE_BRIDGE_V1.md)、[feature grant](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/NEURON_FEATURE_GRANT_V2.md)、[async host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/SEQUENCE_READER_HOST_V2.md)。

对本任务的直接决策如下：

1. 用原 pub43 + mass33 + bank9 输入恢复 X85；保留原 2288 行身份、原数值平台约定，并逐字核对 baseline H。不能从 H49 反推一个任意 X85。
2. 用单隐单元的 86 维参数问题研究新的可行编辑，或明确变更标签/Belief 的科学问题。已证明不可行的固定 Q147 问题不再消耗求解预算。
3. 把质量门、全局根值/风险测量、已暴露与新未见数据的区分放在候选 artifact 发布之前。上述 journal 和版本向量负责运行一致性，不能替代质量判定。
4. 候选采用新的完整参数版本；失败回滚通过已有 owner 的显式版本选择实现。`reset_at_frontier` 是 source invalidation，保持同一参数表，不能被解释成权重回滚。
5. 86 维表示问题须定义新的 HIA 输入/证书 ABI 与资格验证；不能复用只支持原 Q147 的 KKT 接口并宣称维度或数值契约已获证明。

本次读取并校验了 26 个源码/文档内容对象，以及相应固定 Git blob 身份和完整树比较。所有工作都是已有源码和保存证据的读取、差异分析及归档；无模型、测试、优化器或部署执行。
