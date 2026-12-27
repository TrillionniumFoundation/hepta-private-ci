# next64 独立复核器的静态交叉审阅

本次仅阅读源码及其固定数学核，未运行验证器，未读取新面板输入、任何实际验收输出或模型，也没有扩展测试。对下列版本未发现阻止冻结的具体公式或接口错误。

| 源文件 | SHA-256 |
| --- | --- |
| direct_nll_actual_v1/analysis/verify_results.py | 723b8a7bec27913c10961c5f93d1a1b3c2907e5a228a6c32fdfaa9e949847031 |
| direct_nll_actual_v1/analysis/bindings.py | a7bb6edf80c7fc70cc2d40695a3d6052913190ea77e7639939e5b318840eca35 |
| direct_nll_actual_v1/analysis/math_checks.py | a8cd2fc7ab45ea8e685f164e7d368bd5d61ccd08728141650d416c5e32c40dec |
| 复用独立数学核 fresh64/verify_actual_results.py | cfe4274167cd55ade14ce833f651ff588f33280633919c246ecd0bed73d0847b |

## 核对结果

候选顺序固定为 direct_nll、design951，primary 固定为 direct_nll。私有／公开结果比较先检查完整 arm 序列，避免 zip 忽略尾部。原 design951 与原归档更新比较；新候选的 shape、dtype、原始数组 SHA 同时联系密封清单、候选 NPZ 和固定 `actual_admission` 回执。父统计身份与 next64 未用于拟合的记录也单独核对。

六个实际面板为 teacher33、protection16、calibration64、transfer32、已暴露 fresh64 和新 next64。教师 labels 明确绑定原 targets，不能将路径指标套到另一套标签。冻结真标签继续使用原 token ID 与真标签 logit；完整冻结桶只用于配分函数与 KL 聚合。top1 平局由复用数学核按原词表最小 token ID 处理。

路径使用33项 NLL之和及严格原0.95门；面板使用各自均值，旧96行按64+32行共同归并。实际风险使用可写 logits 实际差，effective 风险使用保存父特征乘实际安装后的权重差；三个面板的归一化均为平方和除以2N。只有 old96 风险进入原风险门，exposed64 与 next64 的风险不替代它们的直接 NLL 门。

安装复算先将父 F32 行提升为 F64、加原 F64 更新，然后只舍入一次为 F32；核对 installed、effective 和恢复前 observed 行。完整父恢复 SHA、各臂和外层恢复阶段记录分别核对。没有把这些离线记录描述成重新读取运行时内存。

计数公式与固定执行源码一致。每个完整父／候选观察周期有240条质量面板 context，分15个 batch；教师占33次调用。若 greedy 实际执行 g 步，则每周期 backbone/head 调用均为 `48+g`，prompts 为 `273+g`，tokens 为 `35472+128g+g(g−1)/2`。完整执行时 started 与 completed 均使用该计数，并逐阶段核对。没有把上一实验的检查次数直接挪用为本次成绩。

next64 的固定 token starts、context／label 身份、内部重复与186条旧 context 对照均在输出证据上重算；token 数使用已有 `duplicate_check.corpus_tokens`，不依赖额外顶层别名。验证器不重新分词，也没有声称独立验证原始文本到 token 的映射。

公开 manifest 使用明确白名单并要求它覆盖所有公开 NPZ；源、输入、公开文件和公开 manifest 都有结束时的字节复查。失败门保留，执行完成、数值可重算程度和 primary 科学通过分别报告。

## 已明确保留的限制

紧凑父统计不包含全部冻结 logits。因此冻结词表逐字不变、未变化候选特征与完整恢复仍部分依赖已固定执行源码及其记录。若保存了完整实际 logits 以报告冻结列变化，复核器继续检查可重算的 NLL／top1／风险，并将不能从父摘要恢复的完整 KL／漂移列为限制；不会宣称所有面板指标均已完整重算。

本审阅只接受上述源码的静态数学与接口一致性，不是新 next64 的实际验收结果，也不是对候选成功、泛化或性能收益的预告。
