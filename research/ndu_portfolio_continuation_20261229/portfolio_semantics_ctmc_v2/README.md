# Portfolio semantics and finite CTMC control — reviewed V2

状态：**SOURCE_MATH_REVIEWED**。本目录发布有限模型的证明、固定依据源码和两轮独立审阅；本次出版没有执行新的数值资格、模型、训练或原生求根。

## 当前证明及审阅

当前正文为 [PORTFOLIO_SEMANTICS_AND_FINITE_CTMC_V2_ZH.md](source/PORTFOLIO_SEMANTICS_AND_FINITE_CTMC_V2_ZH.md)。独立增量审阅的 13 项数学检查通过，完整结果与限制见 [DELTA_REVIEW_V2.json](independent_review/DELTA_REVIEW_V2.json)。ROOT 已完整读取修订正文和独立报告并接受源码出版。

正文分别处理随机选择一条分支与同一实现上的联合组合，并为已声明的有限、可观察状态和有限动作的受控 CTMC 给出条件性结果。比较、反馈与不变区间结论均保留正文中的费用、单调性和收缩条件。

连续时间近似的策略界需要对同一完整策略族成立的误差控制。旧实现采用的固定计数总量仅作为那个实现的依据；本文没有把它提升为所有原生接口的统一要求。稀有转移舍入的反例与条件限定均保留。

## V1 历史与 V2 修订

[source/history_v1](source/history_v1) 保存完整 V1 正文、依据和独立审阅。V1 的范围修订请求保持原字节；V2 仅以新正文、精确补丁和后续审阅说明当前接受状态。

修订记录见 [REVISION_V2.json](source/REVISION_V2.json) 和 [REVISION_V2.patch](source/REVISION_V2.patch)。冻结正文或元数据中的旧 pending / SOURCE_ONLY 状态是写入当时的历史记录，未被追改为实际实验结果。

## 依据及可核验身份

[source/basis](source/basis) 中的三份代码是证明使用的固定依据快照。它们不覆盖当前仓库实现，也不单独赋予未测试依赖组合新的资格。

[SOURCE_FREEZE_V2.json](source/SOURCE_FREEZE_V2.json) 绑定作者冻结原件。[PUBLICATION_MANIFEST_V1.json](PUBLICATION_MANIFEST_V1.json) 列出本次所有公开正文、历史、代码、审阅与说明的字节数、SHA256 和 Git blob 身份。

## 实际范围

本包尚未识别自然 encoder 的状态误差、真实条件律、自然校准误差或完整物理费用，也没有新增自然多模态训练、质量收益或全局最优性的实际证据。现有实验、负结果和未知任务状态由各自的原始证据目录继续记录。

数学审阅、源码身份审阅和实际执行三者分别记录。本目录的接受状态属于前两项。
