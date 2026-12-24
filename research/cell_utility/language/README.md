# 独立客服语料上的主题识别

[Bitext 公开数据与许可](https://github.com/bitext/customer-support-llm-chatbot-training-dataset/tree/72ea2203180d14a416b579c657033ecd21e59a11)来自独立作者，包含自动生成的变体。只读取请求及评估标签，忽略回复。按[方案](PLAN.md)在读 CSV 前锁定[处理代码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c6309c4e5f832e439cd231340e7866d819b1f87b)，在评测前提交[八个模型摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/84de1168469019afbe0f5c998d8ba02289bd472d)。研究只输出追踪订单、取消订单、修改配送地址、其他或不确定这四个主题。用户询问取消政策不构成同意操作。

**两种表示都未通过 64 标签主检验。** 每个合并后的类别使用 64 个标签。宏召回提高，代价是更多无关请求进入三个目标主题。只猜其他也能得到 90.32% 普通准确率。

| 方法 | 每类标签 | 宏召回 | 总体准确率 | 其他主题误送 / 5,235 |
| --- | ---: | ---: | ---: | ---: |
| 总回答其他 | 0 | 25.00% | 90.32% | 0 |
| 原零售关键词 | 0 | 79.80% | 88.22% | 549 |
| 固定字符哈希 | 64 | 91.72% | 78.78% | 1,214 |
| TF-IDF 与 SVD | 64 | 93.90% | 86.71% | 756 |
| 固定字符哈希 | 256 | 93.54% | 83.09% | 968 |
| TF-IDF 与 SVD | 256 | 95.51% | 88.89% | 636 |

归一化去重后 23,581 个请求，按词集合模板划分。开发侧 15,664 项，评估侧 7,917 项。排除与开发集词集合 Jaccard 相似度达到 0.8 的请求后余 5,796 项。SVD 用到全部开发文本，哈希无需拟合词表。两者均为 64 维，真实 Rust 读出逐分数复核。训练样本只按开发标签和固定哈希顺序抽取。[完整矩阵](results.json)包括 4、16、64、256 四档。

64 标签 SVD 将 251 个新设配送地址请求中的 250 个归入修改地址，将 229 个更改订单请求中的 155 个归入追踪，又把 173 个追踪退款请求中的 70 个归入追踪订单。合并后“其他”有 24 种意图，模型接触到的相邻负例远少于正例。下游应在涉及状态变化时独立获取明确确认，不能直接执行建议。本实验没有接入数据库、生成参数或评价任务成功。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B -m language.intent "$CSV" | cmp - language/freeze.json
python3 -B -m language.intent "$CSV" "$BIN/replay" | cmp - language/results.json
python3 -B -m unittest language.test_intent
```
