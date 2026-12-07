# 系统设计稿的独立只读复核

审阅输入：DECENTRALIZED_LEARNING_SYSTEM_REQUIREMENTS.zh-CN.md，SHA256 840542889e4e8de72fcb44cc38070af83809862a87a4266930f05cd31b6a9a2c。未修改该文稿，未执行训练、模型 forward 或 native 资格。以下结论针对该输入版本；root 后续修订应另保留身份。

## 总体结论

未见把建议的图调度、执行批处理、组织规则或 foundation model 整合误写为已经实现。正文明确区分采集闭环、模块网络和基础模型；概率有界、稳定、记忆与任务质量也没有混同。MOPD 的共享起点、异源教师消融及结果并非逐项继承全部教师优势的描述，与原文相符。

以下是具体应澄清之处，而不是要求追加实验。

## 1. MOPD 的最小访问条件

已亲读 [MOPD v1](https://arxiv.org/html/2606.30406v1) 的 3.1–3.3、4.2、4.4.1–4.4.2。

其 policy-gradient 实现按学生自身生成的 prefix，对学生实际采样 token 获取教师 log probability；top-k 实现则获取同一 prefix 下教师的 top-k token 及概率信息。二者都不要求传输完整词表分布。因此总述可以使用“token 分布蒸馏”，但接口条件应区分 sampled-token scoring、top-k 和 full-vocabulary 三种访问。

只有教师自己生成文本附带的 logprobs，不等于能够对学生指定 prefix/token 打分。字符串相同也不自动证明跨 tokenizer 的概率事件相同，需要共同 token 语义或明确对齐。学生本身还须提供可训练的 token 概率模型和相应更新能力；当前 14D 二动作 Cell head 不能直接承担该 autoregressive student 的角色。

文稿避免将论文的并行延迟隐藏当作零计算成本，这一边界正确。

## 2. 标量评分与动作纠正不能合并为一个能力

第二节表中“对学生轨迹可追加评分”建议拆清：

- 只有标量任务评分或偏好时，可定义结果优化或偏好目标。
- DAgger 类逐状态交互模仿还需要教师对学生到达状态提供动作标签或等价监督。

这是对可观测接口的条件区分，不是声称评分方法不能学到策略。建议把“追加评分→交互式模仿”的单一对应改成“评分与动作纠正分别支持不同更新方法”。

## 3. 64D / 256 行是具体训练器边界

已读取固定 common a29f43b78d28153f4a33b45578d19972d51ea17d 的：

- [cell_head_ridge.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a29f43b78d28153f4a33b45578d19972d51ea17d/codex-rs/hepta-neuron/src/cell_head_ridge.rs)，Git blob cf02e265626b5677796f86f569d16b6558987222；
- [cell_head_action_only_statistics.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a29f43b78d28153f4a33b45578d19972d51ea17d/codex-rs/hepta-neuron/src/cell_head_action_only_statistics.rs)，Git blob db4b79349547a3049780319ba4900cb9f7d67178。

validate_plan 限制非偏置 input_width≤64，实际增广宽度为 d+1≤65。1–256 行的限制位于 validate_samples_for_targets。建议不要把两个限制都归在 validate_plan 函数内，也不要把单次批次/统计对象的上限说成整个系统只能见到 256 个历史样本。

统计对象的完整 parent、binding、supervision、head_scope 都要匹配，合并须排除重复行并满足算术和总行数边界。其完整贡献相减不等于自动完成权限撤回或清除已发布模型的所有影响；原注释明确要求 host 另行授权、持久化撤回并使相关发布用途失效。

还应区分两条数值路径：逐样本 ridge 以 FP64 累加 Gram/RHS；action-only statistics 以 i128 Q48 积累矩再进入 FP64 求解。它们不保证逐次拟合后量化结果完全相同。receipt 中是 condition_estimate，建议将“真实的条件数、残差”写成“数值条件数估计与相对残差检查”，避免暗示严格条件数证书。

## 4. 网络批处理提案的身份边界

第 4.1 节明确是尚未实现优化，当前性、撤回、取消与外部效果前复核也保留了，因此没有把缓存许可冒充已有实现。

建议给未来进程内执行上下文再列出闭合绑定：冻结的 graph、节点/模型版本、来源和所有者集合、输入语义、调用次数与成本预算、有效时间及用途。只有这些共同条件能共享；某个 Cell 的许可不能自动授权另一个节点或跨版本调用。多个所有者不能原子读时，应继续保留文稿现有的限制说明和完整失败结果。

本次只审这一设计表述，没有重新审计新 Dense native 资格的全部性能分解，也没有将该提案称作实现通过。

## 5. 动态稳定与基础模型边界

第 4.2 节对单纯形、有界性、增量稳定和任务正确性的区分正确。建议补一句：分别稳定的版本不保证任意切换稳定，网络版本改变需要共同证书、受限切换规则或显式的状态迁移误差合同。

所引用 [Echo state networks are universal](https://arxiv.org/abs/1806.00797v2) 确为有界输入下 fading-memory 滤波器的一族 reservoir/线性读出逼近结果；文稿没有把它外推为固定小 HCSN 的普适推理或非衰减记忆能力，边界适当。

第 8 节要求未来跨域任务、开放生成、序列决策、适应、记忆保留与同预算基线，并明确不以模块数量宣布 foundation model，未见需撤回的过度声明。

## 复核范围

论文仅用于核机制与访问条件，不把其性能计为 Hepta 实测。当前“可以学习什么”仍由真实可见输入、训练器目标和独立未来评价决定。以上具体修改可在现有工作上完成，无需为本次文稿复核追加数值任务。
