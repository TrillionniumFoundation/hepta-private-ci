# 结构化 WSP 对 Hepta Neuron 的适用性审查

**可借鉴的是“语义参数字典→确定性编译→独立验证”的结构；两篇均不能证明 GPT 已能普遍修复已训练模型的内部电路。** 本轮只读 arXiv v1、作者项目及固定代码，不运行模型、不下载权重。以下成绩是作者报告，未由本轮复现。

## 1. iWSP：可解释构造，仍有数据拟合

《Interpretable weight-space programming builds transparent transformers and brain encoding models》（2026-11-13）主要从零编写可解释特征和小型 Transformer：`write_weights()` 写常量、注意力电路或查找表，再利用可见评估反馈修订。它组合 LLM 已知算法与领域算子，不是从任意已训练权重自动恢复语义。[C1] [S1]

**无 BP 的范围必须拆开。** 脑编码模型的特征提取器由 Agent 编写，但固定评估器仍用真实响应拟合 ridge。作者 `encoding.py` 明确以 SVD 计算 `S/(S²+alpha²)`，在训练集上交叉验证选择逐 voxel 正则项。因此是“无梯度的特征构造＋监督闭式读出”，不能称全流程没有拟合；跨数据集迁移也会在新受试者数据上重新拟合读出。[C2] [P1]

作者报告 13 项算法任务的 26 个 Opus 运行全部达到隐藏集 100%，每项隐藏集含 2,000 个新例；这是有限任务分布测试。NSD 早期视觉皮层相关性为 0.443，最佳可解释基线为 0.400。200 词描述后的重建测试增加可解释性证据，不构成电路等价证明。[P1] [S1]

对 Hepta 特别有价值的是其删除特征后重拟合读出的消融：相关特征会共享解释量，相关性贡献不能直接当作独有必要性。论文也明确仍依赖浅层已知算子，神经科学结果缺少因果干预；约 17,500 美元为 API 标价估计且不含模型执行与 ridge 算力，不能把无 BP 等同低总成本。[P1]

## 2. 无 Transformer WSP：把已知事实写入可寻址字典

《Weight-Space Programming Doesn't Need Transformers》（2026-11-17）让三个已预训练的 frontier writer 看到 10 道 ARC 例题，从随机初始化写权重或自行设计结构。其内容来自 writer 的既有知识；跨代仍以 862 道验证题的分数选父模型，每代两个运行，因此不是没有数据反馈的发现。[P2] [C3]

作者的固定关联记忆实现使用 `concept/idf/A/row_ids/row_w/mix` 参数字典：取问题的 16 个最强概念，读 120 个概念对的哈希行，再加一阶矩阵读出。前向过程由固定张量运算完成；这是真实可实现的结构范式。[C4]

公开第五代 Opus 结果为 3,530 题准确率 **54.4334%**，其中 ARC-Challenge 仅 **37.7897%**。[R2] 删行试验支持有限局部性，但改词表会影响更多回答；另一个 Transformer 构建器因共享随机流，删一行竟改变约 38% 回答。强预训练 checkpoint 的编辑基本不增益，UltraBERT-380M 在两个 writer 下由 63.7% 降至 33.1%/33.2%。所以“能写新字典”与“能修已有表征”必须分开。[P2]

17 倍速度优势限于 RTX 3090、小规模概念集、输入已编码上 GPU 的测量；不能外推为 Hepta 端到端加速。目标模型的无 BP 也未消除 writer 的预训练知识，不能把其与从零 BP 的比较称为等知识预算胜出。[P2]

## 3. 对 Hepta 的具体推论

以下是本轮研究设计判断，尚无新增收益证据：

- 为 state、First-Passage/Reset、Call/Put、Belief 和 Continuation Q 建立显式语义键，绑定张量位置、单位、合法域和数学不变量；先证明键与实际前向一致，再允许编辑。有限状态宜直接索引，避免哈希碰撞。
- 编译器保持行号、词典及随机种子稳定，输出可追溯参数差分；一行删除不得重新编号全部状态。已有解析算子适合作为固定基底，新增可解释残差/控制读出作为受限候选族。
- 分别测“不重拟合的模块删除”和“删除后在同一训练集重拟合”，区分当前依赖与替代能力；闭式读出仍须与同 X/y/λ 的 BP 比较。
- 语义局部、参数局部都不保证轨迹局部。Reset、双通道切换和 Continuation Q 会改变后续路径，必须通过冻结的逐日 NDU 全局评估及回滚门；不能用单步分数或词表式局部性代替端到端收益。

这些论文支持优先构造和审计可解释控制层，未关闭实际 checkpoint 修复或市场外推 blocker；不改变本轮冻结候选、预算和数据阶段。

## 精确一手来源

论文均为 v1。代码固定为 iWSP `28ce33c495097c635143c1840e47b208a27ff84a`、无 Transformer WSP `c3324efa7e8aeec9ff7b7303094799b67a20793b`。代码只读审查范围为下列文件；未审计作者全部运行日志。

[P1]: https://arxiv.org/html/2611.18114v1
[P2]: https://arxiv.org/html/2611.22055v1
[S1]: https://csinva.io/weight-space-programming-autoresearch/
[C1]: https://github.com/csinva/weight-space-programming-autoresearch/blob/28ce33c495097c635143c1840e47b208a27ff84a/experiments/evolve-neuro/interpretable_transformer.py
[C2]: https://github.com/csinva/weight-space-programming-autoresearch/blob/28ce33c495097c635143c1840e47b208a27ff84a/experiments/evolve-neuro/src/encoding.py
[C3]: https://github.com/effl-lab/Weight-Space-Programming/blob/c3324efa7e8aeec9ff7b7303094799b67a20793b/prompts/free-arc_gen1.md
[C4]: https://github.com/effl-lab/Weight-Space-Programming/blob/c3324efa7e8aeec9ff7b7303094799b67a20793b/wsp/given_archs/memory/mem_assoc2.py
[R2]: https://github.com/effl-lab/Weight-Space-Programming/blob/c3324efa7e8aeec9ff7b7303094799b67a20793b/models/opus/free5-arc_blind_K0_r1/result.json

